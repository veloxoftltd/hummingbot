# Phase 8: Stress Testing - Context

**Gathered:** 2026-03-13
**Status:** Ready for planning

<domain>
## Phase Boundary

Validate strategy robustness against extreme market conditions. Users can simulate crash scenarios, volatility shocks, and run Monte Carlo simulations across all v1.0 strategies (directional, grid, funding rate). Grid strategy specifically tested for range breakout scenarios. Results include 95% confidence intervals on performance metrics.

</domain>

<decisions>
## Implementation Decisions

### Crash Simulation Mechanics
- Sudden drop (flash crash style): 30% price drop in single candle or few candles
- User-specified timestamp for crash injection - test specific scenarios
- Scale all subsequent data: prices remain 30% lower permanently (regime shift simulation)
- Funding rate spike: simulate -0.1% funding rate during crash for FundingRateV1 testing

### Volatility Scaling Approach
- Scale OHLC range around close: double/halve the high-low range while preserving close price
- Uniform scaling: every candle scaled by same factor (2x or 0.5x)
- ATR adapts naturally: recalculates on scaled data, grid spacing auto-adjusts
- Volume scales proportionally: 2x volatility = 2x volume (realistic crash dynamics)

### Monte Carlo Randomization
- Trade sequence shuffling: shuffle order of completed trades, recalculate equity curve
- 5000 iterations default: higher precision confidence intervals
- Core metrics tracked: profit factor, Sharpe ratio, maximum drawdown (not full 15+ metrics)
- Multiprocessing enabled: parallel execution across CPU cores for 4-8x speedup

### Confidence Interval Presentation
- Shaded band visualization: 5th-95th percentile as shaded region around median equity curve
- Worst case callout: dedicated section showing 5th percentile metrics ("In 95% of scenarios, you do better than X")
- Metrics table format: "Median [5th - 95th]" e.g., "Sharpe: 1.2 [0.8 - 1.6]"
- Separate stress test report: new HTML report type (stress_test_report.html) - keeps comparison report clean

### Grid Strategy Breakout Testing
- Uses existing ADX > 30 breakout detection from GridTradingV1
- STRESS-05: simulate price exiting grid range, verify STOP_LOSS triggers correctly
- Test both upward and downward breakouts

### Claude's Discretion
- Exact numpy random seed handling for reproducibility
- Multiprocessing pool size (auto-detect cores or fixed)
- Plotly chart color scheme for shaded bands
- Progress bar update frequency during Monte Carlo

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `GridTradingV1`: ADX > 30 breakout detection already implemented, STOP_LOSS trigger on range exit
- `WalkForwardValidator`: Rolling window structure, can adapt for Monte Carlo windowing
- `BacktestingEngineBase`: Core backtest execution, trade list available for shuffling
- `optimization_report.py`: HTML report generation pattern with Plotly and inline CSS
- Phase 6 Parquet caching: fast data loading for repeated Monte Carlo runs

### Established Patterns
- ADX 25 threshold for regime classification (trending vs ranging)
- 0.1% trade cost (SIG-03)
- HTML reports with inline CSS (no external dependencies)
- Plotly for interactive visualization

### Integration Points
- New `stress_tester.py` module in `controllers/directional_trading/validation/`
- `scripts/stress_test_strategies.py` user-facing script (follows `compare_strategies.py` pattern)
- Output to `data/stress_tests/` directory
- Can read Parquet cached data from Phase 6

</code_context>

<specifics>
## Specific Ideas

- Flash crash simulation inspired by May 2021 BTC crash (-30% in hours)
- Trade shuffling tests if strategy success depends on specific trade sequence (path dependency)
- 5th percentile callout answers "What's the worst realistic outcome?"
- Multiprocessing with numpy random seeds per worker for reproducible parallel runs

</specifics>

<deferred>
## Deferred Ideas

None - discussion stayed within phase scope

</deferred>

---

*Phase: 08-stress-testing*
*Context gathered: 2026-03-13*
