# Phase 7: Walk-Forward Optimization - Context

**Gathered:** 2026-03-13
**Status:** Ready for planning

<domain>
## Phase Boundary

Users can optimize strategy parameters with proper walk-forward validation that prevents overfitting. Parameter grid search with Bayesian optimization (Optuna), WFE > 50% rejection threshold, minimum 100 trades per validation window, and IS vs OOS performance comparison. Runs all v1.0 strategies (directional, grid, funding rate) with regime-specific optimization.

</domain>

<decisions>
## Implementation Decisions

### Parameter Search Space
- All numeric controller config fields are optimizable (not just predefined subset)
- User defines ranges via {param: (min, max, step)} dict in config file
- Bayesian optimization via Optuna (adaptive sampling, more efficient than grid search)
- 100 trials per strategy+regime combination

### Validation Mechanics
- WFE = OOS_PF / IS_PF (profit factor ratio)
- WFE > 50% threshold required for parameter acceptance (from REQUIREMENTS.md)
- Windows with <100 trades are skipped, require 3+ valid windows to accept params
- Best parameter selection: highest median OOS profit factor across windows
- Optimize all v1.0 strategies in parallel (directional + grid + funding rate)
- Regime-specific optimization: find best params for trending AND ranging separately
- Independent Optuna studies per strategy+regime (no cross-pollination)

### Output Format
- IS vs OOS comparison: side-by-side table + scatter plot with WFE diagonal line
- Full rejection log: every rejected param set with specific failure reason
- HTML report output (consistent with Phase 6 comparison reports)
- Save to `data/optimization/YYYY-MM-DD_strategy.html`
- Best parameters auto-saved to `optimized_configs/` as loadable JSON configs

### Runner Script
- Invoke via `start --script optimize_strategies.py` from Hummingbot CLI
- Progress bar + live best params display (tqdm with current best WFE)
- Resumable: persist Optuna study to `data/optimization/studies.db` (SQLite)
- Strategy + param ranges specified via YAML/JSON config file
- 90 days default time range (user-configurable), matches v1.0 WalkForwardValidator

### Claude's Discretion
- Optuna sampler choice (TPE vs CMA-ES vs other)
- Exact HTML chart styling and layout
- Config file schema structure
- Progress bar update frequency
- Study naming convention in SQLite

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `WalkForwardValidator` (controllers/directional_trading/validation/walk_forward.py): Rolling window generation, degradation calculation - pattern to extend
- `ParameterSensitivityAnalyzer` (controllers/directional_trading/validation/sensitivity.py): Grid testing pattern, param override via model_dump()
- `BacktestingEngineBase`: Core backtest execution with trade_cost parameter
- `StrategyComparator` (Phase 6): Identical time range enforcement for fair comparison
- `analyze_regime_distribution()`: ADX-based regime classification already implemented
- Parquet caching (Phase 6): Fast re-runs via `data/backtests/` cache

### Established Patterns
- 70/15/15 train/validate/test split (WalkForwardValidator constants)
- ADX 25 threshold for trending vs ranging classification
- 0.1% trade cost (SIG-03)
- Lazy BacktestingEngineBase import to avoid circular imports
- HTML reports with inline CSS (no external dependencies)

### Integration Points
- Extend WalkForwardValidator with optimization loop
- Reuse ParameterSensitivityAnalyzer's config override pattern
- Output to `data/optimization/` (new subdirectory)
- Config files in `conf/` or dedicated `optimization_configs/` directory

</code_context>

<specifics>
## Specific Ideas

- Use Optuna's TPE sampler (Tree-structured Parzen Estimator) as default - good balance of exploration/exploitation
- SQLite storage for Optuna enables `optuna-dashboard` visualization if user wants it
- Scatter plot should have x=IS profit factor, y=OOS profit factor, diagonal line at y=0.5x (WFE threshold)
- Config file should support both YAML and JSON for user preference
- Progress output should show: `Trial 42/100 | Best WFE: 0.72 | Best OOS PF: 1.34 | Params: {rsi_low: 28, ...}`

</specifics>

<deferred>
## Deferred Ideas

None - discussion stayed within phase scope

</deferred>

---

*Phase: 07-walk-forward-optimization*
*Context gathered: 2026-03-13*
