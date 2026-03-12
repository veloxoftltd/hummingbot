---
phase: 02-risk-management
plan: 01
subsystem: trading
tags: [atr, risk-management, trailing-stop, position-sizing, pandas-ta, pydantic]

# Dependency graph
requires:
  - phase: 01-signal-optimization
    provides: Signal confluence and MTF filter for directional trading
provides:
  - ATRBarrierConfig Pydantic model for configurable ATR parameters
  - calculate_atr_barriers() function returning TripleBarrierConfig-compatible values
  - risk_utils package structure for future Kelly sizing and drawdown modules
affects: [02-02-kelly-sizer, 02-05-controller-integration, regime_flex_v1]

# Tech tracking
tech-stack:
  added: []
  patterns: [ATR-based volatility scaling for risk parameters]

key-files:
  created:
    - controllers/directional_trading/risk_utils/__init__.py
    - controllers/directional_trading/risk_utils/atr_barriers.py
    - test/controllers/directional_trading/test_atr_barriers.py
  modified: []

key-decisions:
  - "Default ATR period 14 (industry standard)"
  - "Stop loss = 2x ATR / price as Decimal percentage"
  - "Take profit = 2x stop loss (2:1 R:R per user decision)"
  - "Trailing activation at 1R = stop_loss distance"
  - "Trailing delta = 1.5x ATR / price"

patterns-established:
  - "risk_utils package for modular risk management utilities"
  - "ATRBarrierConfig Pydantic model with configurable multipliers"
  - "Return None for edge cases (insufficient data, NaN) instead of raising"
  - "Raise ValueError only for clearly invalid inputs (zero price)"

requirements-completed: [RISK-01, RISK-02, RISK-05]

# Metrics
duration: 6min
completed: 2026-03-11
---

# Phase 02 Plan 01: ATR Barriers Summary

**ATR-based barrier calculations with 2x ATR stop loss, 2:1 R:R take profit, and 1.5x ATR trailing delta using pandas_ta**

## Performance

- **Duration:** 6 min
- **Started:** 2026-03-11T16:19:18Z
- **Completed:** 2026-03-11T16:24:52Z
- **Tasks:** 2
- **Files modified:** 3

## Accomplishments
- Created risk_utils package structure under controllers/directional_trading
- Implemented ATRBarrierConfig with user-specified multipliers (2x ATR stop, 2:1 R:R, 1.5x delta)
- Built calculate_atr_barriers() returning Decimal percentages for TripleBarrierConfig compatibility
- Achieved 11 passing tests covering all specified behaviors and edge cases

## Task Commits

Each task was committed atomically:

1. **Task 1: Create risk_utils package** - `6444fc3e7` (feat)
2. **Task 2: Implement ATR barriers (TDD)**
   - RED: `148a9a77e` (test) - Failing tests
   - GREEN: `b21f794a2` (feat) - Implementation making tests pass

**Plan metadata:** `0bde2a5af` (docs: complete plan)

## Files Created/Modified
- `controllers/directional_trading/risk_utils/__init__.py` - Package exports (ATRBarrierConfig, calculate_atr_barriers)
- `controllers/directional_trading/risk_utils/atr_barriers.py` - ATR barrier calculation with volatility-adaptive stops
- `test/controllers/directional_trading/test_atr_barriers.py` - 11 tests for all requirements and edge cases

## Decisions Made
- Used default ATR period of 14 (Claude's discretion per plan)
- Returns None for insufficient data/NaN (graceful failure) vs raising exception
- Raises ValueError only for zero price (invalid input that would cause division error)
- Added atr_length parameter override for flexibility while keeping ATRBarrierConfig for full control

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Handle None return from pandas_ta.atr()**
- **Found during:** Task 2 (GREEN phase)
- **Issue:** pandas_ta.atr() returns None when input data is all NaN, causing AttributeError on .iloc[-1]
- **Fix:** Added explicit None check for atr_series before accessing iloc
- **Files modified:** controllers/directional_trading/risk_utils/atr_barriers.py
- **Verification:** test_atr_nan_handling now passes
- **Committed in:** b21f794a2 (part of implementation commit)

---

**Total deviations:** 1 auto-fixed (blocking issue)
**Impact on plan:** Minor fix to handle edge case not anticipated in plan. No scope creep.

## Issues Encountered
None - plan executed as specified after handling the NaN edge case.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
- ATR barrier calculations ready for integration into RegimeFlexV1 controller
- risk_utils package structure ready for Kelly sizer (02-02) and drawdown monitor (02-03)
- calculate_atr_barriers() returns dict compatible with TripleBarrierConfig construction

## Self-Check: PASSED

All files exist and all commits verified:
- controllers/directional_trading/risk_utils/__init__.py - FOUND
- controllers/directional_trading/risk_utils/atr_barriers.py - FOUND
- test/controllers/directional_trading/test_atr_barriers.py - FOUND
- Commit 6444fc3e7 - FOUND
- Commit 148a9a77e - FOUND
- Commit b21f794a2 - FOUND

---
*Phase: 02-risk-management*
*Plan: 01*
*Completed: 2026-03-11*
