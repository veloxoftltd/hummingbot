# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-03-11)

**Core value:** Bots must execute profitable trades
**Current focus:** Phase 1 - Signal Optimization

## Current Position

Phase: 1 of 5 (Signal Optimization)
Plan: 4 of 5
Status: Ready for next plan
Last activity: 2026-03-11 — Completed 01-03-PLAN.md (Enhanced Controller Integration)

Progress: [████░░░░░░] 16%

## Performance Metrics

**Velocity:**
- Total plans completed: 4
- Average duration: 10 min
- Total execution time: 0.7 hours

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| 1. Signal Optimization | 4 | 42 min | 10.5 min |

**Recent Trend:**
- Last 5 plans: 01-00 (6 min), 01-01 (6 min), 01-02 (18 min), 01-03 (12 min)
- Trend: Stable

*Updated after each plan completion*

## Accumulated Context

### Decisions

Decisions are logged in PROJECT.md Key Decisions table.
Recent decisions affecting current work:

- Research-first approach: Don't guess — find what actually works
- Fix signals before adding strategies: Current bots don't trade; that's the first problem
- Aggressive risk tolerance: User wants maximum returns, willing to accept drawdowns
- pytest.skip() for TDD RED phase stubs
- Numpy seed 42 for reproducible test data
- RSI uses pullback threshold (45) for bounce detection, not traditional oversold (30)
- MACD signals on histogram direction change OR acceleration (not just crossover)
- 2-of-3 rule: signal generated when any 2 indicators agree
- Soft filter pattern: position size adjusted (0.25-1.0x) based on TF alignment, signal never blocked
- Used pandas ewm() for EMA instead of pandas_ta for portability and testability
- 5m entry timeframe (changed from 15m per user decision)
- Ranging markets skip entirely (signal=0) rather than mean-reversion

### Pending Todos

None yet.

### Blockers/Concerns

**Phase 1 Known Issues:**
- Current RegimeFlexV1 bots execute 0 trades due to overly strict RSI/BB signal conditions
- Intermittent DNS connectivity issues in Docker containers (may affect order execution)
- 77% RSI+MACD+BB win rate from single source (Gate.io) needs Binance-specific validation

**Validation Checkpoints:**
- After Phase 1: Backtest shows >50% win rate, >1.5 profit factor, <20% max drawdown, profitable after 0.1% costs
- After Phase 3: Out-of-sample performance within 15% of in-sample
- After Phase 4: Live testnet performance within 20% of backtest
- After Phase 5: Multi-strategy portfolio Sharpe ratio >1.0

## Session Continuity

Last session: 2026-03-11
Stopped at: Completed 01-03-PLAN.md (Enhanced Controller Integration)
Resume file: None
