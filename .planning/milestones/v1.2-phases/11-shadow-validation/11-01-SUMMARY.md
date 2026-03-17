---
phase: 11-shadow-validation
plan: 01
subsystem: pnl-calculation
tags: [shadow-mode, pnl, funding-rates, backtesting, validation]

# Dependency graph
requires: [10-01]
provides:
  - ShadowPnLCalculator for shadow signal P&L calculation
  - FundingRate fetcher for Binance historical rates
  - Complete test coverage for exit simulation
affects: [11-02, 11-03]

# Tech tracking
tech-stack:
  added: []
  patterns: [triple-barrier-exit, funding-rate-sign-convention, fill-probability-weighting]

key-files:
  created:
    - controllers/portfolio_management/shadow_pnl_calculator.py
    - controllers/portfolio_management/funding_rate_fetcher.py
    - test/controllers/portfolio_management/test_shadow_pnl_calculator.py
  modified: []

key-decisions:
  - "Trailing stop only checks on subsequent candles (not same candle as activation)"
  - "SL takes priority over TP when both hit same candle (conservative assumption)"
  - "Funding cost sign: positive = paid by longs, negative = received by longs"

patterns-established:
  - "Exit simulation walks through 1-minute candles checking barriers in priority order"
  - "Transaction costs: 0.02% maker entry, 0.04% taker exit"
  - "Fill probability weights the entire net P&L (after fees and funding)"

requirements-completed: [SHADOW-03]

# Metrics
duration: 9min
completed: 2026-03-17
---

# Phase 11 Plan 01: Shadow P&L Calculator Summary

**P&L calculation engine for shadow signals with triple barrier exit simulation, funding rate integration, and fill probability weighting**

## Performance

- **Duration:** 9 min
- **Started:** 2026-03-17T09:22:55Z
- **Completed:** 2026-03-17T09:32:00Z
- **Tasks:** 2
- **Files created:** 3

## Accomplishments

- ShadowPnLCalculator class with complete triple barrier exit simulation
- ExitType enum covering all exit scenarios (SL, TP, trailing, time limit, still open)
- ExitResult and ShadowPnLResult dataclasses for structured output
- FundingRate dataclass and async fetcher for Binance historical rates
- Transaction cost modeling (0.02% maker entry, 0.04% taker exit)
- Fill probability weighting for realistic P&L contribution
- 29 passing tests covering all calculation scenarios

## Task Commits

Each task was committed atomically:

1. **Task 1: Create ShadowPnLCalculator with exit simulation** - `c3116558e` (feat - TDD)
2. **Task 2: Create funding rate fetcher and integration** - `558dd235f` (feat - TDD)

## Files Created

| File | Lines | Purpose |
|------|-------|---------|
| `controllers/portfolio_management/shadow_pnl_calculator.py` | 390 | P&L calculation with exit simulation |
| `controllers/portfolio_management/funding_rate_fetcher.py` | 141 | Binance funding rate fetching |
| `test/controllers/portfolio_management/test_shadow_pnl_calculator.py` | 963 | 29 tests for all scenarios |

## Decisions Made

1. **Trailing stop candle boundary** - Trailing stop only triggers on candles AFTER activation, not on the same candle. This prevents false triggers when activation and potential trigger happen in the same OHLC bar.

2. **Barrier priority order** - When multiple barriers hit on the same candle (e.g., volatile candle hits both SL and TP), SL takes priority as the conservative assumption.

3. **Funding cost sign convention** - Positive funding_cost means the position paid (cost), negative means received (credit). For longs: positive rate = pays. For shorts: positive rate = receives.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Fixed trailing stop same-candle trigger**
- **Found during:** Task 1 (trailing stop tests)
- **Issue:** Trailing stop was triggering on the same candle where it activated, causing false exits
- **Fix:** Added `just_activated` flag to skip trailing stop check on activation candle
- **Files modified:** controllers/portfolio_management/shadow_pnl_calculator.py
- **Committed in:** c3116558e (Task 1 commit)

**2. [Rule 1 - Bug] Fixed test data for short positions**
- **Found during:** Task 1 and Task 2 (short signal tests)
- **Issue:** Test signals inherited long-appropriate SL/TP values causing immediate exits
- **Fix:** Override SL/TP in test signals for shorts (SL above entry, TP below entry)
- **Files modified:** test/controllers/portfolio_management/test_shadow_pnl_calculator.py
- **Committed in:** c3116558e, 558dd235f

---

**Total deviations:** 2 auto-fixed (2 bugs)
**Impact on plan:** None - corrections ensure accurate test behavior and exit simulation logic.

## Test Coverage

| Test Class | Tests | Focus |
|------------|-------|-------|
| TestExitTypes | 1 | ExitType enum values |
| TestExitResult | 1 | ExitResult dataclass |
| TestShadowPnLResult | 1 | ShadowPnLResult dataclass |
| TestStopLossExit | 2 | Long and short SL triggers |
| TestTakeProfitExit | 2 | Long and short TP triggers |
| TestTimeLimitExit | 1 | Time limit exit |
| TestTrailingStopExit | 2 | Activation and trigger |
| TestStillOpenPosition | 1 | No barrier hit |
| TestPnLCalculation | 4 | Raw P&L calculation |
| TestTransactionCosts | 3 | Fee deduction |
| TestFillProbabilityWeighting | 2 | Probability weighting |
| TestBarrierPriority | 1 | SL vs TP priority |
| TestEmptyCandles | 1 | Edge case handling |
| TestFundingRateDataclass | 2 | FundingRate creation |
| TestFundingCostCalculation | 5 | Funding cost scenarios |

**Total: 29 tests**

## Key Exports

```python
# ShadowPnLCalculator
from controllers.portfolio_management.shadow_pnl_calculator import (
    ShadowPnLCalculator,
    ShadowPnLResult,
    ExitResult,
    ExitType,
)

# FundingRate fetcher
from controllers.portfolio_management.funding_rate_fetcher import (
    FundingRate,
    fetch_historical_funding_rates,
)
```

## Next Phase Readiness

- ShadowPnLCalculator ready for batch P&L aggregation (Plan 02)
- FundingRate fetcher ready for real Binance API integration
- All calculation logic tested and committed
- 29 tests passing, ready for integration testing

## Self-Check: PASSED

- [x] shadow_pnl_calculator.py exists (390 lines)
- [x] funding_rate_fetcher.py exists (141 lines)
- [x] test_shadow_pnl_calculator.py exists (963 lines)
- [x] Commit c3116558e found in git log
- [x] Commit 558dd235f found in git log
- [x] All 29 tests pass

---
*Phase: 11-shadow-validation*
*Completed: 2026-03-17*
