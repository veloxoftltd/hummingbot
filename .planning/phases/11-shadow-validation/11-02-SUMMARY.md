---
phase: 11-shadow-validation
plan: 02
subsystem: Validation Framework
tags: [validation, metrics, checkpoint, deployment-gate, html-report]
dependency_graph:
  requires:
    - 11-01 (ShadowPnLCalculator, ShadowPnLResult)
    - shadow_signal ORM model
    - tearsheet_report.py patterns
  provides:
    - ValidationCheckpoint for daily metrics
    - ValidationResult with deployment gate
    - ShadowValidator orchestration
    - HTML validation report generator
  affects:
    - Phase 12 deployment gating (reads validation_result.json)
tech_stack:
  added: []
  patterns:
    - Dataclass for results and comparisons
    - Factory method for result creation
    - Quantstats integration for metrics
key_files:
  created:
    - controllers/portfolio_management/validation_checkpoint.py
    - controllers/portfolio_management/validation_result.py
    - controllers/portfolio_management/shadow_validator.py
    - controllers/portfolio_management/validation_report.py
    - test/controllers/portfolio_management/test_validation_checkpoint.py
    - test/controllers/portfolio_management/test_validation_result.py
  modified: []
decisions:
  - Warning thresholds at 80% of targets (Sharpe 1.25, win rate 62.5%, drawdown 16%)
  - INSUFFICIENT_DATA status takes priority over FAIL when trade_count < 50
  - Backtest degradation > 15% flagged with warning in comparison table
metrics:
  duration_minutes: 11
  completed_date: 2026-03-17
  tasks_completed: 4
  tests_added: 52
  files_created: 6
---

# Phase 11 Plan 02: Validation Framework Summary

Validation checkpoint and result framework with deployment gate JSON output and HTML report.

## What Was Built

### 1. ValidationCheckpoint (validation_checkpoint.py)
Daily checkpoint metric calculator from shadow P&L results.

**Key features:**
- Calculates Sharpe ratio annualized with sqrt(365) for crypto markets
- Win rate as count(weighted_pnl > 0) / total trades
- Max drawdown from cumulative P&L curve
- Profit factor and avg win/loss ratio

**Thresholds per CONTEXT.md:**
- TARGET_SHARPE = 1.0, WARNING = 1.25
- TARGET_WIN_RATE = 0.50, WARNING = 0.625
- TARGET_MAX_DRAWDOWN = 0.20, WARNING = 0.16
- MIN_TRADES = 50 for valid metrics

**Alert format:** `[SHADOW VALIDATION WARNING] {metric} {value} approaching threshold {target}`

### 2. ValidationResult (validation_result.py)
Final validation result with JSON output for Phase 12 deployment gating.

**Status determination:**
- PASS: Sharpe >= 1.0 AND win_rate >= 0.50 AND drawdown <= 0.20
- FAIL: Any threshold not met
- INSUFFICIENT_DATA: trade_count < 50 (priority over FAIL)

**Recommendations for failures:**
- Sharpe < 1.0: "reduce position sizes or tighten stop losses"
- Win rate < 50%: "tighten entry filters or review underperforming symbols"
- Drawdown > 20%: "reduce position sizing or add drawdown protection"

**JSON output structure:**
```json
{
  "status": "PASS|FAIL|INSUFFICIENT_DATA",
  "timestamp": 1710590400000,
  "validation_period_days": 14,
  "trade_count": 75,
  "metrics": {...},
  "thresholds": {...},
  "recommendations": [...],
  "backtest_comparison": {...}
}
```

### 3. ShadowValidator (shadow_validator.py)
Orchestration layer for complete validation flow.

**Pipeline:**
1. Fetch shadow signals from database by controller_id and time range
2. Pre-fetch funding rates for all trading pairs
3. Calculate P&L for each signal using ShadowPnLCalculator
4. Run checkpoint on all results
5. Return ValidationResult for deployment gating

**Features:**
- Caching for funding rates and candles
- Graceful error handling for individual signals
- Logging throughout validation flow

### 4. Validation Report (validation_report.py)
HTML validation report with quantstats integration.

**Components:**
- Status banner (green/red/yellow based on status)
- Metrics summary cards (Sharpe, win rate, drawdown, profit factor)
- Threshold comparison table (target vs actual with PASS/FAIL)
- Recommendations section for failed validations
- Backtest comparison table with degradation % (warns if >15%)
- Dark theme matching existing tearsheet reports

## Task Commits

| Task | Commit | Description |
|------|--------|-------------|
| 1 | 2805dc548 | ValidationCheckpoint with alert detection |
| 2 | 3dcefc65d | ValidationResult with JSON output and recommendations |
| 3 | a50115f5e | ShadowValidator orchestration |
| 4 | d6bc0abf1 | HTML validation report with quantstats |

## Test Coverage

**test_validation_checkpoint.py (27 tests):**
- CheckpointResult dataclass
- Threshold constants
- Sharpe ratio calculation (positive, negative, annualized)
- Win rate calculation (100%, 0%, 50%, zero pnl)
- Max drawdown calculation
- Profit factor calculation
- Warning alerts at 80% thresholds
- MIN_TRADES=50 enforcement
- run_checkpoint complete flow

**test_validation_result.py (25 tests):**
- ThresholdComparison dataclass
- ValidationResult dataclass
- Status determination (PASS, FAIL, INSUFFICIENT_DATA)
- Threshold comparisons for each metric
- Recommendation generation for failures
- JSON serialization (to_json, save)
- Backtest comparison with degradation %
- from_checkpoint factory method

## Deviations from Plan

None - plan executed exactly as written.

## Key Links Verified

| From | To | Via | Pattern |
|------|------|------|---------|
| validation_checkpoint.py | ShadowPnLResult | aggregates weighted_pnl | weighted_pnl extraction |
| validation_result.py | validation_result.json | save() method | to_json, save() |
| shadow_validator.py | ShadowPnLCalculator | calculate_signal_pnl | pnl_calculator.calculate_signal_pnl |
| validation_report.py | tearsheet_report.py | dark theme patterns | Same CSS variables (#16213e, #1a1a2e) |

## Requirements Satisfied

- TEST-01: Daily checkpoint with Sharpe, win rate, drawdown calculation
- TEST-02: Threshold verification with deployment gate (validation_result.json)
- Warning alerts at 80% of target thresholds
- Minimum 50 trades validation
- HTML validation report with quantstats integration
- Backtest comparison with degradation percentage

## Self-Check: PASSED

- [x] controllers/portfolio_management/validation_checkpoint.py exists (295 lines > 150 min)
- [x] controllers/portfolio_management/validation_result.py exists (282 lines > 150 min)
- [x] controllers/portfolio_management/shadow_validator.py exists (307 lines > 200 min)
- [x] controllers/portfolio_management/validation_report.py exists (525 lines > 100 min)
- [x] test/controllers/portfolio_management/test_validation_checkpoint.py exists (27 tests > 12 min)
- [x] test/controllers/portfolio_management/test_validation_result.py exists (25 tests > 10 min)
- [x] All 52 tests pass
- [x] All commits exist: 2805dc548, 3dcefc65d, a50115f5e, d6bc0abf1
