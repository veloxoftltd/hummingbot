---
phase: 02-risk-management
plan: 02
subsystem: risk
tags: [kelly-criterion, position-sizing, pydantic, trading]

# Dependency graph
requires:
  - phase: 02-01
    provides: risk_utils package with ATR exports
  - phase: 01
    provides: MTF multiplier in processed_data['position_size_multiplier']
provides:
  - Kelly Criterion position sizing (calculate_half_kelly)
  - MTF multiplier stacking (calculate_position_size)
  - KellySizerConfig Pydantic model
affects: [02-03, 02-04, 03-optimization]

# Tech tracking
tech-stack:
  added: []
  patterns: [half-kelly-sizing, mtf-stacking]

key-files:
  created:
    - controllers/directional_trading/risk_utils/kelly_sizer.py
  modified:
    - controllers/directional_trading/risk_utils/__init__.py
    - test/controllers/directional_trading/test_kelly_sizer.py

key-decisions:
  - "Half Kelly (0.5x) as default fraction for reduced volatility"
  - "No artificial bounds - Kelly > 50% allowed per user decision"
  - "Negative edge returns 0 (never negative position)"
  - "Decimal output for precise financial calculations"

patterns-established:
  - "Kelly stacking: base_amount * kelly_fraction * mtf_multiplier"
  - "TDD: test stub -> failing tests -> implementation"

requirements-completed: [RISK-03]

# Metrics
duration: 3min
completed: 2026-03-11
---

# Phase 2 Plan 02: Kelly Sizer Summary

**Half Kelly position sizing with MTF multiplier stacking - Phase 1 params (50% win, 2:1 R:R) yield 12.5% position size**

## Performance

- **Duration:** 3 min
- **Started:** 2026-03-11T16:28:12Z
- **Completed:** 2026-03-11T16:31:10Z
- **Tasks:** 2
- **Files modified:** 3

## Accomplishments

- Implemented Kelly Criterion formula: Kelly% = (W*R - L) / R
- Half Kelly default (50% of full Kelly) for reduced volatility
- MTF multiplier stacking with Phase 1 confidence levels (1.0, 0.5, 0.25)
- KellySizerConfig Pydantic model with Phase 1 backtest defaults
- 12 comprehensive tests all passing

## Task Commits

Each task was committed atomically:

1. **Task 1: Implement Kelly sizer module (TDD)**
   - `af7af395e` (test): add failing tests for Kelly sizer
   - `6abedeb1f` (feat): implement Kelly sizer with Half Kelly and MTF stacking

2. **Task 2: Update risk_utils __init__.py with Kelly exports** - `22e8ddc13` (chore)

## Files Created/Modified

- `controllers/directional_trading/risk_utils/kelly_sizer.py` - Kelly Criterion calculator with Half Kelly and MTF stacking
- `controllers/directional_trading/risk_utils/__init__.py` - Added Kelly exports alongside ATR
- `test/controllers/directional_trading/test_kelly_sizer.py` - 12 tests covering calculations and configs

## Decisions Made

- **Half Kelly default:** 0.5x multiplier reduces volatility while maintaining edge
- **No artificial bounds:** Per user decision, Kelly > 0.5 is allowed (aggressive risk tolerance)
- **Negative edge handling:** Returns 0 instead of negative (no position when no edge)
- **Decimal precision:** calculate_position_size returns Decimal for financial accuracy

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Kelly sizer ready for integration with ATR barriers in Plan 02-03
- Position sizing can be stacked with MTF multiplier from regime_flex_v1
- All risk utilities (ATR + Kelly) exportable from risk_utils package

## Self-Check: PASSED

- FOUND: kelly_sizer.py
- FOUND: test_kelly_sizer.py
- FOUND: af7af395e (test commit)
- FOUND: 6abedeb1f (feat commit)
- FOUND: 22e8ddc13 (chore commit)

---
*Phase: 02-risk-management*
*Completed: 2026-03-11*
