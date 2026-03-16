# Phase 6: Core Comparison - Context

**Gathered:** 2026-03-13
**Status:** Ready for planning

<domain>
## Phase Boundary

Foundation for running and comparing backtests across all v1.0 strategies (directional/RegimeFlexV1, grid/GridTradingV1, funding rate/FundingRateV1) on identical historical data. Users can execute backtests, view equity curves with regime labels, compare strategies side-by-side, and historical data is cached in Parquet format for fast re-runs.

</domain>

<decisions>
## Implementation Decisions

### Data Caching Format
- Store cached data in `data/backtests/` directory (follows Hummingbot pattern, easy to find/delete)
- Organize by exchange/pair/interval: `data/backtests/binance_perpetual/LINK-USDT/1m.parquet`
- Manual cache invalidation only (user runs clear-cache or deletes files) for reproducibility
- Use pyarrow for Parquet read/write

### Strategy Comparison UI
- HTML report output with interactive plotly charts
- Display all 15+ metrics with expandable detail (not just top 3)
- Show regime breakdown (trending vs ranging performance) with ADX threshold 25
- Reports are shareable as standalone HTML files
- quantstats integration for professional metrics

### Equity Curve Generation
- Trade-based calculation: update equity on each trade close (matches BacktestingEngineBase cumulative_returns)
- Overlay drawdown periods and regime bands (ADX-based trending/ranging color coding)
- Optional hover markers for individual trades (clean by default, details on hover)
- Use plotly for interactive zoom and pan

### Grid Executor Simulation
- Fill logic: trigger when OHLCV high/low crosses grid level price (matches limit order behavior)
- Individual level tracking: track each grid level separately (granular inventory management)
- Breakout handling: stop and record loss when price exits grid range (critical for Phase 8 stress testing)
- New GridExecutorSimulator class extending ExecutorSimulatorBase pattern

### Claude's Discretion
- Parquet schema design and column types
- Exact plotly chart styling and color scheme
- Metric calculation details beyond what's in BacktestingEngineBase
- Cache file metadata format

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `BacktestingEngineBase` (hummingbot/strategy_v2/backtesting/backtesting_engine_base.py): Core simulation loop, already calculates cumulative_returns, sharpe_ratio, profit_factor, max_drawdown
- `BacktestingDataProvider` (hummingbot/strategy_v2/backtesting/backtesting_data_provider.py): Historical data fetching, needs caching layer added
- `PositionExecutorSimulator` and `DCAExecutorSimulator`: Existing simulators, pattern for GridExecutorSimulator
- `PortfolioBacktester` (controllers/portfolio_management/portfolio_backtest.py): Stub with calculate_sharpe_ratio and analyze_regime_distribution helpers
- `analyze_regime_distribution()`: Already implemented with ADX threshold support

### Established Patterns
- Executor simulators return `ExecutorSimulation` with `executor_simulation` DataFrame
- Controllers produce `ExecutorInfo` objects summarized by `summarize_results()`
- Pydantic configs for backtesting settings (PortfolioBacktestConfig)
- merge_asof with direction="backward" for timestamp alignment (prevents look-ahead bias)

### Integration Points
- `BacktestingDataProvider.initialize_candles_feed()` - hook for caching layer
- `BacktestingEngineBase.simulate_executor()` - add GridExecutorSimulator dispatch
- `summarize_results()` - extend with regime-aware metrics
- `scripts/` directory for comparison runner script

</code_context>

<specifics>
## Specific Ideas

- Research SUMMARY.md recommends pyarrow for 4x smaller files than CSV
- plotly for interactive HTML output (already in research recommendations)
- quantstats for 70+ built-in metrics and tear sheet generation
- Regime bands should use ADX 25 threshold (already established in v1.0)

</specifics>

<deferred>
## Deferred Ideas

None - discussion stayed within phase scope

</deferred>

---

*Phase: 06-core-comparison*
*Context gathered: 2026-03-13*
