---
gsd_state_version: 1.0
milestone: v1.3
milestone_name: Strategy Optimization & Testnet Validation
status: blocked
stopped_at: v1.3 halted 2026-08-26 - the strategy it optimizes has no edge
last_updated: "2026-08-26T12:00:00.000Z"
progress:
  total_phases: 3
  completed_phases: 1
  total_plans: 2
  completed_plans: 2
---

# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-03-17)

**Core value:** Bots must execute profitable trades
**Current focus:** NONE — v1.3 is halted. See "Blockers/Concerns" below before planning anything.

> ⛔ **2026-08-26.** The MA Cross MTF strategy this milestone optimizes has **no causal alpha**
> (-8.13 bps/trade). Its apparent profitability was a look-ahead bug, since fixed. Phases 14 and
> 15 are superseded — both are premised on an edge that does not exist, and Phase 15 targets
> Binance testnet while the actual work moved to Hyperliquid.
> Read `docs/designs/gate-first-rebuild-ma-cross-validation.md` first; it opens with a status
> banner that supersedes the rest of the document.

## Current Position

Phase: 13 (per-pair-timeframe-optimization) — COMPLETE, but its results are void
Plan: 2 of 2 (All plans complete)

Phase 13 selected per-pair timeframes from backtests run through the contaminated feature, so
its conclusions do not survive. `scripts/output/timeframe_optimization_20260323_085425.json` is
listed in `scripts/output/CONTAMINATED.md`.

## Performance Metrics

**Velocity:**

- Total plans completed: 53 (27 v1.0 + 16 v1.1 + 8 v1.2 + 2 v1.3)
- Average duration: ~15 min (estimated from prior milestones)
- Total execution time: ~13 hours (v1.0 + v1.1 + v1.2)

**By Milestone:**

| Milestone | Phases | Plans | Duration |
|-----------|--------|-------|----------|
| v1.0 | 1-5 | 27 | 2 days |
| v1.1 | 6-9 | 16 | 4 days |
| v1.2 | 10-12 | 8 | 2 days |
| v1.3 | 13-15 | TBD | - |

## Accumulated Context

### Decisions

Key decisions archived in PROJECT.md.
Recent decisions affecting current work:

- [v1.3]: Sharpe ratio extracted from WalkForwardResult.median_sharpe_ratio (actual backtest metric)
- [v1.3]: BTC-USDT requires PF >1.5 in addition to standard Sharpe >1.0 and WFE >50% gates
- [v1.3]: TIMEFRAMES = ['5m', '15m', '1h'] for per-pair optimization
- [v1.3]: JSON report format: timeframe_optimization_YYYYMMDD_HHMMSS.json with gate_passed indicator
- [v1.2]: Signal-only shadow mode for live market validation
- [v1.2]: Environment variables for credential swapping (testnet/mainnet)
- [v1.2]: Atomic writes for halt state persistence
- [v1.1]: WFE >50% threshold to reject overfitted parameters
- [v1.1]: 100+ trades per window for statistical significance
- [v1.1]: Quantstats with periods_per_year=365 for crypto (24/7 trading)

### Pending Todos

See `TODOS.md` at the repository root — 7 items, 3 of them now done.

### Blockers/Concerns

- ⛔ **BLOCKING (2026-08-26): there is no edge to deploy.** Causal gross alpha is -8.13 bps/trade.
  The out-of-sample kill test, re-run on fixed code over 141 days and 24 pairs, returns **-8.72%**
  at trade_cost 0.0012 where the contaminated run reported +4.01%. 3 of 24 pairs profitable, not
  20 of 24. Artifact: `scripts/output/ma_cross_killtest_fixed_20260826_123428.csv`.
- ⛔ **The economics are closed at the intended capital.** At ~$5,000 on Hyperliquid a T-bill pays
  $17/month at zero risk. Base maker is +1.5 bps you PAY, not a rebate; the first rebate tier needs
  ~$515M of 14-day maker volume. Any active proposal must beat $17/month.
- The validation suite could not have caught this. A causality gate now runs ahead of it:
  `controllers/directional_trading/validation/causality.py`.
- Research flagged 30-50% performance degradation paper-to-live (mitigated with slippage buffers in Phase 10)

## Session Continuity

Last session: 2026-08-26
Stopped at: v1.3 halted — the strategy being optimized has no edge

Resume: **do NOT run `/gsd:execute-phase 14`.** That instruction predates the 2026-08-26 finding,
and it named a phase ("funding-rate-integration") that `ROADMAP.md` never contained — the two
files had drifted apart on top of both being wrong. Phases 14 and 15 are superseded.

Start instead by reading `docs/designs/gate-first-rebuild-ma-cross-validation.md`, then decide
whether there is a new milestone worth defining. There is no in-flight work to resume.

---
*v1.3 Milestone roadmap created 2026-03-17*
