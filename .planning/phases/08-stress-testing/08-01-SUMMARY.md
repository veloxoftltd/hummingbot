---
phase: 08-stress-testing
plan: 01
subsystem: backtesting
tags: [ohlcv, dataframe, stress-testing, crash-simulation, volatility, pandas]

# Dependency graph
requires: []
provides:
  - OHLCV transformation functions for crash and volatility simulation
  - simulate_crash function for 30% price drop scenarios
  - scale_volatility function for 2x/0.5x range scaling
  - simulate_funding_spike for FundingRateV1 stress testing
affects: [08-02, 08-03, stress-test-report, monte-carlo]

# Tech tracking
tech-stack:
  added: []
  patterns: [ohlcv-transformation, dataframe-copy-on-modify]

key-files:
  created:
    - controllers/directional_trading/validation/stress_tester.py
    - test/controllers/directional_trading/test_stress_tester.py
  modified:
    - controllers/directional_trading/validation/__init__.py

key-decisions:
  - "Scale OHLC prices uniformly from crash_timestamp (not gradual decline)"
  - "Volume doubles during crash for realistic market dynamics"
  - "Volatility scaling preserves close price exactly, scales range around it"
  - "Open clamped to [low, high] range to ensure OHLC constraints"

patterns-established:
  - "DataFrame copy-on-modify: always df.copy() before transformations"
  - "OHLC constraint validation: high >= close >= low, open in [low, high]"
  - "Timestamp-based data partitioning for scenario injection"

requirements-completed: [STRESS-01, STRESS-02]

# Metrics
duration: 5min
completed: 2026-03-16
---

# Phase 8 Plan 1: Stress Tester Summary

**OHLCV transformation utilities for crash simulation (30% drop) and volatility scaling (2x/0.5x) with OHLC constraint preservation**

## Performance

- **Duration:** 5 min (286 seconds)
- **Started:** 2026-03-16T08:27:02Z
- **Completed:** 2026-03-16T08:31:48Z
- **Tasks:** 2
- **Files modified:** 3

## Accomplishments

- simulate_crash() scales OHLC prices by 0.7 from user-specified timestamp, doubles volume
- scale_volatility() expands/contracts high-low range around close price uniformly
- simulate_funding_spike() injects funding rate for FundingRateV1 arbitrage testing
- 10 comprehensive tests covering crash, volatility, and funding spike scenarios
- OHLC integrity constraints preserved (high >= low, open clamped to [low, high])

## Task Commits

Each task was committed atomically:

1. **Task 1: Create stress tester tests (TDD RED)** - `1f9dc474f` (test)
2. **Task 2: Implement stress_tester.py (TDD GREEN)** - `5ab744db1` (feat)

## Files Created/Modified

- `controllers/directional_trading/validation/stress_tester.py` - 156 lines, provides simulate_crash, scale_volatility, simulate_funding_spike functions
- `test/controllers/directional_trading/test_stress_tester.py` - 188 lines, 10 tests covering all three functions
- `controllers/directional_trading/validation/__init__.py` - Added exports for stress_tester functions

## Decisions Made

- Scale OHLC prices uniformly from crash_timestamp (instant regime shift) rather than gradual decline over multiple candles
- Volume doubles during crash per CONTEXT.md for realistic market dynamics
- Volatility scaling preserves close price exactly, scales high-low range symmetrically around it
- Open clamped to [low, high] range after volatility scaling to ensure OHLC constraints
- Default crash magnitude 30%, default volatility scale factor 2.0, default funding spike rate -0.1%

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

- Pre-commit isort hook fixed import ordering automatically - no manual intervention needed
- Test environment (conda) not available in shell context; verified functionality with system Python and manual functional tests

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Stress testing data transformation layer complete
- Ready for Plan 02 (Monte Carlo simulation) to use these transformations
- Functions can be integrated with BacktestingEngineBase for scenario testing
- Exports available via `from controllers.directional_trading.validation import simulate_crash, scale_volatility`

---
*Phase: 08-stress-testing*
*Completed: 2026-03-16*

## Self-Check: PASSED

- All created files verified to exist (stress_tester.py, test_stress_tester.py)
- All commits verified in git history (1f9dc474f, 5ab744db1)
