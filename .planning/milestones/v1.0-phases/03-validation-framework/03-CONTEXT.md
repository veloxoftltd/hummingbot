# Phase 3: Validation Framework - Context

**Gathered:** 2026-03-11
**Status:** Ready for planning

<domain>
## Phase Boundary

Implement walk-forward optimization and out-of-sample testing to prove strategies are robust, not curve-fitted. Validation must pass before deployment to testnet (Phase 4). Parameter sensitivity testing identifies overfit thresholds.

</domain>

<decisions>
## Implementation Decisions

### Window Sizing
- Historical data period: 3 months (90 days)
- Split ratio: 70% train (63 days), 15% validate (14 days), 15% test (13 days)
- Walk-forward: Rolling windows advancing 1 week per iteration (~12 validations)
- Asset coverage: All 5 trading pairs (LINK, ADA, DOT, XRP, DOGE) for generalization

### Degradation Tolerance
- Primary metric: Profit Factor (captures both win rate and R:R)
- 15% threshold: Out-of-sample PF must be ≥85% of in-sample PF
- Profitability floor: Out-of-sample MUST also be profitable (PF > 1.0) — both conditions required
- Consistency measure: Median performance across all walk-forward windows must pass thresholds
- Failure handling: Block deployment to Phase 4, document issues — validation is a hard gate

### Sensitivity Testing
- Parameters to test: RSI pullback threshold, ADX regime threshold, Stop loss/Take profit ratios, MTF position multipliers
- Grid size: 5 values per parameter
- Robustness criteria: 3+ adjacent grid values must be profitable — proves parameter not overfit to exact value
- Execution order: Run sensitivity on full dataset first, then walk-forward on chosen parameters (separate, not combined)

### Report Format
- Output: Markdown report (03-VALIDATION-REPORT.md in .planning/phases/03-*)
- Contents: Pass/fail summary at top, walk-forward table (in-sample vs out-of-sample per window), sensitivity heatmaps, recommendation section
- Generation: Auto-generate after every validation run

### Claude's Discretion
- Exact parameter grid values (e.g., RSI: [40, 42, 45, 48, 50])
- Heatmap visualization implementation
- Report section formatting and layout
- How to aggregate results across multiple trading pairs

</decisions>

<specifics>
## Specific Ideas

- Current backtest shows 50.2% win rate vs 77% target — validation will reveal if this is robust or overfit
- Aggressive risk tolerance carries forward — accept higher variance if still profitable
- Validation checkpoint from STATE.md: Out-of-sample performance within 15% of in-sample

</specifics>

<code_context>
## Existing Code Insights

### Reusable Assets
- `BacktestingEngineBase`: Already supports `run_backtesting(start, end, ...)` — can be wrapped for walk-forward
- `backtest_regime_flex_v1.py`: Existing validation script with metrics extraction
- `summarize_results()`: Returns accuracy, profit_factor, sharpe_ratio, max_drawdown_pct

### Established Patterns
- Backtest returns dict with "results" (metrics), "executors" (trade list), "processed_data"
- Metrics calculated in `BacktestingEngineBase.summarize_results()` — consistent format
- 0.1% trade cost already enforced per SIG-03

### Integration Points
- New validation module wraps existing backtesting engine with walk-forward logic
- Report generation reads backtest results and formats markdown
- Sensitivity grid iterates over RegimeFlexV1ControllerConfig parameter variations
- Phase 4 deployment blocked by validation pass/fail status

</code_context>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 03-validation-framework*
*Context gathered: 2026-03-11*
