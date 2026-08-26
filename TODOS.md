# TODOS

Created by /plan-eng-review on 2026-08-24. Items below were surfaced during the review of
`docs/designs/gate-first-rebuild-ma-cross-validation.md` and deliberately deferred out of
Day 1. Strike anything you disagree with.

**Updated 2026-08-26.** Three items are now DONE and two are ANSWERED; see the markers below.
The look-ahead bug is fixed, a causality gate is in `controllers/directional_trading/validation/`,
and the three Hyperliquid connector constants are corrected. The repository scans clean for
look-ahead patterns and a test keeps it that way.

## Backtesting

### Upstream the barrier-accounting fix to Hummingbot

**What:** Submit the `position_executor_simulator` stop-loss / take-profit pricing fix upstream.

**Why:** The bug is in `hummingbot/strategy_v2/backtesting/`, not in your code. Every Hummingbot
user running a triple-barrier backtest gets stop-losses booked at the bar close instead of the
barrier price, biasing results upward. Fixing it locally helps you; upstreaming helps everyone
and means you stop carrying a patch across rebases.

**Context:** `position_executor_simulator.py` builds `net_pnl_pct` from `returns_df['close'].pct_change()`,
then detects the stop with an intrabar condition (`df_filtered['low'] <= sl_price`) and truncates the
frame at that timestamp without ever rewriting the final row's PnL to the barrier price. Take-profit
fires on `net_pnl_pct > tp` and books the overshoot. Both biases point the same way. Hummingbot's
contributing guide wants branches off `development`, prefix `fix/`.

**Effort:** S
**Priority:** P2
**Depends on:** The local fix landing first (Day 1) - DONE, `f44b8003e`

**Bundle with it (added 2026-08-26):** `backtesting_engine_base.py:190` merges the controller's
features onto the backtesting candles on OPEN-time keys, which is causal only when
`backtesting_resolution` equals the controller's candle interval. The
`backtesting_resolution="1m"` DEFAULT silently breaks that for any controller on a slower
timeframe: intermediate bars inherit a signal that needed a close up to one full interval in the
future, and entries are simulated at those prices. Every caller in this repo passes the
resolution explicitly, so no result here is affected, but the default is wrong for everyone else.
Documented in place in `07c9413b4`; the fix (validate, or shift the features) is unbuilt.

### Migrate the remaining seven backtest scripts to the shared harness

**What:** Move `backtest_advanced`, `entry_params`, `hyperliquid_pairs`, `mtf_confluence`,
`multi_timeframe`, `optimized_multipair`, and `regime_flex_v1` onto `scripts/lib/backtest_harness.py`.

**Why:** Seven scripts each construct `BacktestingEngineBase` independently and each carries its own
cost assumptions. Any of them can produce a green number using the old optimistic model, and nothing
signals that. Decided at D8 to scope the harness migration to the two ma_cross scripts only, because
the other seven test strategies not under review and have no test coverage protecting a refactor.

**Context:** After Day 1 the harness will own the corrected cost model and the barrier fix. Until these
seven migrate, they are quietly wrong. Migration is mechanical once the harness exists.

**Effort:** M
**Priority:** P2
**Depends on:** `scripts/lib/backtest_harness.py` (decision 6A, conditional on the Day 1 verdict)

### Record native Hyperliquid 15m candles daily

**What:** A small recorder appending HL 15m candles to parquet on a schedule.

**Why:** Hyperliquid discards 15m candles older than ~55 days (measured 2026-08-24: 501 candles
returned at 52 days back, only 234 at 55 days). That is why Day 1 has to borrow Binance history.
Start recording now and in roughly four months the same test becomes reproducible on native venue
data, permanently.

**Context:** Offered as option 2C at D4; you chose 2B (Binance proxy) for speed. Costs near zero and
`ParquetDataCache` at `hummingbot/strategy_v2/backtesting/data_cache.py` already exists to hold it.
Roughly 50 lines plus a cron entry.

**Effort:** S
**Priority:** P3
**Depends on:** None

## Strategy

### Position sizing at real capital

**What:** Rework the sizing model for a $5,000 portfolio instead of the backtest's $1,000 per pair.

**Why:** Every backtest run uses `AMOUNT_QUOTE = Decimal("1000")` per pair. Across 24 pairs that is
$24,000 of notional. Your actual ceiling is $5,000, which is ~$208 per pair, and the April live fills
averaged $17. At $208 per pair, Hyperliquid minimum order sizes and per-coin lot rounding introduce
quantization error of the same order as the claimed ~33bps-per-trade edge. Either the pair count drops
to roughly five, or the backtest sizing is fiction.

**Context:** Surfaced by the outside voice (finding 1.11). Not addressed anywhere in the plan. Note
that `.planning/PROJECT.md` also records a $500 per-symbol limit, which conflicts with $1,000 per pair.

**Effort:** M
**Priority:** P1
**Depends on:** Day 1 verdict (irrelevant if the strategy is buried)

### ~~Confirm what the strategy actually is~~ - ANSWERED 2026-08-26

**What:** Record `close_type` in backtest output and check the distribution.

**Why:** `scripts/backtest_ma_cross_mtf.py:129` sets `time_limit=3600 * 4`. Reaching a 6% take-profit
on 15m bars inside four hours is close to unreachable, so most positions may be closing on the time
limit. If more than ~70% close as TIME_LIMIT, then "WMA 20/50 with 2% SL and 6% TP" is a mislabel:
it is really a four-hour hold after a crossover, and the SL/TP values the sweep selected are noise.

**Context:** Your backtest CSV currently records `trades, win_rate, pnl_pct, pnl_quote, sharpe,
profit_factor, max_drawdown, avg_trade_pnl` — no close-type column, so this cannot be answered from
existing output. Folded into Day 1, listed here so it is not lost if Day 1 is interrupted.

**ANSWER:** Measured on the fixed code over the 141-day out-of-sample window, BTC-USDT at
`trade_cost` 0.0012: **97.3% of positions close on TIME_LIMIT, 2.7% on stop-loss, and 0.0% on
take-profit.** The suspicion was right and then some. A 6% take-profit on 15m bars inside four
hours is not merely close to unreachable, it was never reached once. "WMA 20/50 with 2% SL and
6% TP" is a mislabel: it is a four-hour hold after a crossover, and the SL/TP values the sweep
selected are noise. `close_types`, `pct_time_limit`, `pct_stop_loss` and `pct_take_profit` are
now recorded in the backtest output.

**Effort:** S - done
**Priority:** P1
**Depends on:** None

## Infrastructure

### Reconcile .planning/ with reality

**What:** Retire or rewrite the v1.3 roadmap Phases 14-15.

**Why:** `.planning/ROADMAP.md` describes Phase 14 (cross-strategy comparison) and Phase 15 (testnet
deployment) on Binance testnet. The actual work on this branch is a Hyperliquid MA cross strategy.
`.planning/STATE.md` still says "Current focus: Phase 14 — funding-rate-integration (next)". Two
plans are running and they do not describe the same project.

**Context (updated 2026-08-26):** The deletion question is RESOLVED and was a false alarm. All 29
deleted files under `.planning/phases/10-12/` have byte-identical, already-tracked twins in
`.planning/milestones/v1.2-phases/`, so the working tree was holding the second half of a
completed archive move, not destroying the shadow-mode record. Committed as `7a1c4e021`.

Still open: `.planning/ROADMAP.md` describes Phase 14 (cross-strategy comparison) and Phase 15
(testnet deployment) on Binance testnet, and `.planning/STATE.md` still says "Current focus:
Phase 14 - funding-rate-integration (next)". Neither describes the work on this branch, and both
now sit downstream of a strategy that has been shown to have no edge.

**Effort:** S
**Priority:** P2
**Depends on:** None

### Conditional hardening work from this review

**What:** Decisions 1A, 3A, 4C, 5B, 6A, 7A, 8A, 9A from the 2026-08-24 eng review.

**Why:** All eight were agreed and are sound, but D13 resequenced them behind the Day 1 verdict. If the
strategy survives, the priority order is: 1A single-source refactor, then a two-week shadow run, then
4C gate wiring. If it does not survive, keep 9A (ParquetDataCache wiring) and the simulator fix, since
both help every future strategy, and drop the rest.

**Context:** Full rationale, file references, and effort estimates are in the GSTACK REVIEW REPORT at
the bottom of `docs/designs/gate-first-rebuild-ma-cross-validation.md`.

**Effort:** L
**Priority:** P2
**Depends on:** Day 1 verdict
