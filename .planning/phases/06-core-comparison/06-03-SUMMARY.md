---
phase: 06-core-comparison
plan: 03
subsystem: backtesting
tags: [plotly, visualization, equity-curve, drawdown, regime-detection, adx]

# Dependency graph
requires:
  - phase: 06-01
    provides: Backtesting data cache infrastructure
provides:
  - Equity curve visualization with plotly
  - Drawdown subplot visualization
  - ADX-based regime band overlays
  - Standalone HTML chart export
affects: [07-orchestrator, backtest-reports]

# Tech tracking
tech-stack:
  added: [plotly, narwhals]
  patterns: [make_subplots, vrect shapes for regime bands]

key-files:
  created:
    - hummingbot/strategy_v2/backtesting/visualization.py
    - test/hummingbot/strategy_v2/backtesting/test_visualization.py
  modified:
    - hummingbot/strategy_v2/backtesting/__init__.py

key-decisions:
  - "ADX threshold 25 for trending vs ranging regime classification"
  - "Light green (rgba 76,175,80,0.15) for trending, light gray (rgba 158,158,158,0.15) for ranging"
  - "Use vrect shapes layered below traces for regime bands"

patterns-established:
  - "Plotly make_subplots with 70/30 row height for equity/drawdown"
  - "Regime period identification via contiguous ADX threshold crossings"

requirements-completed: [COMP-02, COMP-04]

# Metrics
duration: 4min
completed: 2026-03-13
---

# Phase 6 Plan 3: Visualization Summary

**Plotly-based equity curve visualization with drawdown subplot and ADX regime bands, exportable as standalone HTML**

## Performance

- **Duration:** 4 min
- **Started:** 2026-03-13T07:35:49Z
- **Completed:** 2026-03-13T07:39:49Z
- **Tasks:** 3
- **Files modified:** 3

## Accomplishments

- Created `create_equity_chart()` function producing plotly Figure with equity curve and drawdown subplot
- Created `create_equity_chart_with_regimes()` adding ADX-based regime color bands (green for trending ADX>=25, gray for ranging)
- Created `save_chart_html()` for exporting interactive charts as standalone HTML with embedded plotly.js
- Added visualization exports to backtesting package `__init__.py`

## Task Commits

Each task was committed atomically:

1. **Task 1: Create visualization tests (TDD RED)** - `e77832ce3` (test)
2. **Task 2: Implement visualization module (TDD GREEN)** - `e57abb04a` (feat)
3. **Task 3: Update __init__.py exports** - `3582bf85c` (chore)

## Files Created/Modified

- `hummingbot/strategy_v2/backtesting/visualization.py` - Equity curve, drawdown, regime visualization functions
- `test/hummingbot/strategy_v2/backtesting/test_visualization.py` - 7 tests for visualization module
- `hummingbot/strategy_v2/backtesting/__init__.py` - Added visualization exports

## Decisions Made

- ADX threshold 25 separates trending (>=25) from ranging (<25) regimes
- Regime bands use subtle colors (15% opacity) so equity curve shows through
- Used `vrect` shapes with `layer="below"` for regime bands

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Installed missing plotly dependency**
- **Found during:** Task 1 (test collection)
- **Issue:** plotly not installed in hummingbot conda environment
- **Fix:** Ran `pip install plotly` (also installed narwhals dependency)
- **Files modified:** conda environment
- **Verification:** Tests collect successfully
- **Committed in:** Not committed (environment change)

---

**Total deviations:** 1 auto-fixed (1 blocking)
**Impact on plan:** Plotly installation required for visualization - expected dependency.

## Issues Encountered

None - plan executed as expected after plotly installation.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Visualization module ready for integration with portfolio comparison
- Charts can be generated from any DataFrame with timestamp/cumulative_returns/drawdown columns
- Regime bands require ADX_14 column in regime DataFrame

---
*Phase: 06-core-comparison*
*Completed: 2026-03-13*

## Self-Check: PASSED

All files and commits verified:
- FOUND: visualization.py
- FOUND: test_visualization.py
- FOUND: e77832ce3
- FOUND: e57abb04a
- FOUND: 3582bf85c
