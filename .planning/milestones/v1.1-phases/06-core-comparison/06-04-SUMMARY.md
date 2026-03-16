---
phase: 06-core-comparison
plan: 04
subsystem: backtesting
tags: [comparison, quantstats, html-report, regime-breakdown, metrics]

# Dependency graph
requires:
  - phase: 06-01
    provides: Parquet data caching for fast backtest re-runs
  - phase: 06-02
    provides: GridExecutorSimulator for grid strategy backtesting
provides:
  - NormalizedBacktestResult dataclass for cross-strategy comparison
  - StrategyComparator class running backtests on identical time range
  - generate_comparison_report() creating standalone HTML reports
  - compare_strategies.py user-facing script
  - Regime breakdown (trending vs ranging) using ADX 25 threshold
affects: [07-optimization, 08-stress, reporting]

# Tech tracking
tech-stack:
  added: []
  patterns: [normalized-metrics, html-report-generation, regime-breakdown]

key-files:
  created:
    - controllers/portfolio_management/comparison_report.py
    - scripts/compare_strategies.py
    - test/hummingbot/strategy_v2/backtesting/test_strategy_comparison.py
  modified:
    - controllers/portfolio_management/__init__.py

key-decisions:
  - "Normalized metrics via dataclass with 14 fields for fair comparison"
  - "ADX 25 threshold for trending/ranging regime classification"
  - "Standalone HTML with inline CSS (no external dependencies)"
  - "Quantstats integration for Sortino/Calmar ratios"

patterns-established:
  - "NormalizedBacktestResult: Common format for comparing any strategy type"
  - "StrategyComparator: Ensures identical time range for fair comparison"

requirements-completed: [COMP-01, COMP-03]

# Metrics
duration: 8min
completed: 2026-03-13
---

# Phase 6 Plan 4: Strategy Comparison Summary

**Strategy comparison framework with NormalizedBacktestResult dataclass, StrategyComparator class, HTML report generation with quantstats integration, and compare_strategies.py script**

## Performance

- **Duration:** 8 min
- **Started:** 2026-03-13T07:35:51Z
- **Completed:** 2026-03-13T07:43:55Z
- **Tasks:** 3
- **Files modified:** 4

## Accomplishments
- NormalizedBacktestResult dataclass with 14 fields normalizing all strategy types
- StrategyComparator ensuring identical time ranges for fair comparison
- Regime breakdown using ADX threshold 25 (trending vs ranging)
- HTML comparison report with all 15+ metrics and quantstats integration
- compare_strategies.py script for user-facing backtest comparison
- 8 tests covering all comparison functionality

## Task Commits

Each task was committed atomically:

1. **Task 1: Create comparison tests (TDD RED)** - `a9acd11d6` (test)
2. **Task 2: Implement comparison_report.py** - `62454306e` (feat)
3. **Task 3: Create compare_strategies.py script** - `d52d09f0a` (feat)

## Files Created/Modified
- `controllers/portfolio_management/comparison_report.py` - NormalizedBacktestResult, StrategyComparator, generate_comparison_report (746 lines)
- `scripts/compare_strategies.py` - User-facing comparison script (201 lines)
- `test/hummingbot/strategy_v2/backtesting/test_strategy_comparison.py` - 8 tests for comparison functionality (332 lines)
- `controllers/portfolio_management/__init__.py` - Export comparison_report symbols

## Decisions Made
- **Normalized metrics via dataclass:** 14 fields covering core metrics, regime breakdown, and raw data for charting
- **ADX 25 threshold:** Standard threshold for classifying trades as trending (ADX >= 25) vs ranging
- **Standalone HTML:** Inline CSS with no external dependencies for shareable reports
- **Quantstats integration:** Sortino and Calmar ratios calculated from equity curve when available
- **Lazy BacktestingEngineBase import:** Prevents circular import issues in comparison_report.py

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Fixed mock patch path for lazy import**
- **Found during:** Task 2 (running tests after implementation)
- **Issue:** Tests tried to patch `BacktestingEngineBase` at comparison_report module level, but lazy import meant it wasn't there
- **Fix:** Changed patch target from `controllers.portfolio_management.comparison_report.BacktestingEngineBase` to `hummingbot.strategy_v2.backtesting.backtesting_engine_base.BacktestingEngineBase`
- **Files modified:** test/hummingbot/strategy_v2/backtesting/test_strategy_comparison.py
- **Verification:** All 8 tests pass
- **Committed in:** 62454306e (Task 2 commit)

**2. [Rule 1 - Bug] Fixed KeyError for missing drawdown column**
- **Found during:** Task 2 (test_html_contains_quantstats_metrics failing)
- **Issue:** _build_equity_chart assumed drawdown column always present, but test equity_curve only had timestamp and cumulative_returns
- **Fix:** Added column existence check before accessing drawdown
- **Files modified:** controllers/portfolio_management/comparison_report.py
- **Verification:** test_html_contains_quantstats_metrics passes
- **Committed in:** 62454306e (Task 2 commit)

---

**Total deviations:** 2 auto-fixed (1 blocking, 1 bug)
**Impact on plan:** Both fixes necessary for correct functionality. No scope creep.

## Issues Encountered
- Flake8 unused import warnings for `__init__.py` lazy imports - resolved with noqa comments
- Linter auto-fixed arithmetic operator spacing in compare_strategies.py

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
- Strategy comparison complete for all v1.0 strategies (directional, grid, funding rate)
- COMP-01 and COMP-03 requirements satisfied
- Ready for Phase 7 (Optimization) with comparison infrastructure in place
- HTML reports can be shared for team review

## Self-Check: PASSED

**Files verified:**
- FOUND: controllers/portfolio_management/comparison_report.py
- FOUND: scripts/compare_strategies.py
- FOUND: test/hummingbot/strategy_v2/backtesting/test_strategy_comparison.py

**Commits verified:**
- FOUND: a9acd11d6 (Task 1 - tests)
- FOUND: 62454306e (Task 2 - implementation)
- FOUND: d52d09f0a (Task 3 - script)

---
*Phase: 06-core-comparison*
*Plan: 04*
*Completed: 2026-03-13*
