# ⛔ EVERY ARTIFACT IN THIS DIRECTORY IS INVALID — DO NOT CITE

Established 2026-08-26. These files are preserved as a record of what was measured,
not as evidence of anything. No number in any of them survives scrutiny.

## Why

Each artifact is invalid for at least one of two independent reasons.

### 1. Look-ahead contamination in the multi-timeframe join

`controllers/directional_trading/ma_cross_mtf.py:161-166` joined higher-timeframe moving
averages onto the trading timeframe with `pd.merge_asof(..., direction="backward")` keyed on
`timestamp`. Candle timestamps are **open times** (Binance kline `row[0]`; Hyperliquid `"t"`,
with `"T"` the close). So a 15m bar opening at 10:00 received the MA of the 1h bar opening at
10:00 — a bar whose close does not exist until 11:00. Every bar carried up to a full HTF
interval of future information.

Reproduced numerically 2026-08-26. Causal gross alpha is **−8.13 bps/trade**. With entry
delayed until the generating HTF bar closes, forward returns are −2.9 to +0.9 bps at every
horizon from 15m to 8h, all |t| ≤ 1.75. There was never an edge.

The same bug class, independently, at `scripts/backtest_multi_timeframe.py:112,118`:
`resample('15min').ffill()` on open-time-indexed 1h and 4h frames leaks up to **four hours**
of future data onto each 15m bar.

### 2. Barrier mispricing in the backtest simulator

Every artifact here predates commit `f44b8003e`. Before that fix,
`position_executor_simulator.py` detected stop-loss and take-profit intrabar but booked the
PnL at the **bar close** rather than the barrier price, letting stops book better than their
level and take-profits book their overshoot. Both biases point the same way. Barrier exits are
11.7% of closes.

`scripts/backtest_multi_timeframe.py:162-175` has its own exit loop that detects barriers on
the close, so `f44b8003e` does not reach it. It is optimistic by the opposite mechanism.

## Additional reasons individual results do not mean what they claim

- **`ma_cross_killtest_20260825_*`** — the out-of-sample kill test. Freezing parameters and
  moving the window **cannot** detect a contaminated feature; the same leak was present in
  both windows. The headline +4.01% at `trade_cost` 0.0012 over 139 OOS days is void. BTC
  returned +11.63% over the identical window.
- **`ma_cross_validate_20260407_*`** — ran `days_back: 30` on the *same* window used for
  selection. A cross-sectional holdout, not out-of-sample in time. 24 crypto perps in one 30-day
  window correlate 0.7–0.9 to BTC, so "20 of 24 profitable" is closer to one observation than 24.
- **`ma_cross_backtest_20260406/0407_*`** — the selection sweeps (~900 runs) that chose the
  config, over a single 30-day window with `MIN_TRADES = 5`. ETH's Sharpe of 7.26 rests on
  10 trades.
- **All `*.json` headline PnL** — `AMOUNT_QUOTE = Decimal("1000")` is **per pair**. "+$1100
  across 24 pairs" is +$1100 on ~$24,000 of simultaneous notional at 3x leverage, i.e. about
  +4.6% over 30 days, not +110%.
- **All cost assumptions** — `hyperliquid_perpetual_utils.py:10-14` books `taker=0.00025`
  against a measured **4.32 bps**, and `maker=0` against a real **+1.5 bps you pay**. A
  3.6 bps/round-trip understatement sits inside every executor's accounting.

## The bar any replacement has to clear

Measured live 2026-08-26: at ~$5,000 on Hyperliquid, a T-bill/MMF pays **$17/month at zero
risk and zero hours**. Base maker is +1.5 bps you pay, not a rebate; the first rebate tier
needs $515M of maker volume per 14 days. Liquid spreads are one tick and below the 2.88 bps
maker round trip (BTC 0.13, SOL 0.10, ETH 0.41 bps).

## What to do instead

Do not re-run these scripts expecting different numbers. Fix the leak, then put any hypothesis
through the causality gate in `controllers/directional_trading/validation/` before measuring
anything else. Full analysis: `docs/designs/gate-first-rebuild-ma-cross-validation.md`.
