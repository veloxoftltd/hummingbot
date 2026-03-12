# Stack Research: Comprehensive Backtesting Pipeline

**Domain:** Trading Strategy Backtesting Infrastructure
**Researched:** 2026-03-12
**Confidence:** HIGH

## Executive Summary

This research identifies stack additions needed for v1.1 Comprehensive Backtesting. The existing Hummingbot codebase already includes solid foundations (pandas, numpy, pandas-ta, SQLAlchemy, BacktestingEngineBase). The focus is on NEW capabilities: parallel execution for speed, Parquet storage for historical data, Plotly for visualization, and QuantStats for reporting.

**Key Finding:** Most needed libraries integrate cleanly with the existing conda environment. No architectural changes required - these are additive capabilities.

## Existing Stack (DO NOT ADD)

These are already in `setup/environment.yml` - verified present:

| Technology | Version | Already Used For |
|------------|---------|------------------|
| pandas | >=2.3.2 | DataFrames, candle data |
| numpy | >=2.2.6 | Numerical operations |
| pandas-ta | >=0.4.71b | RSI, MACD, BB, ADX indicators |
| scipy | >=1.11.1 | Statistical functions |
| SQLAlchemy | >=1.4.49 | Database persistence |
| tqdm | >=4.67.1 | Progress bars |
| aiohttp | >=3.8.5 | Async HTTP |
| pydantic | >=2 | Config validation |

**Also already built in v1.0:**
- `BacktestingEngineBase` - core backtesting simulation
- `BacktestingDataProvider` - historical data fetching
- `WalkForwardValidator` - 70/15/15 validation splits
- `ParameterSensitivityAnalyzer` - grid search robustness
- `PortfolioBacktester` - multi-symbol aggregation

## Recommended Stack Additions

### 1. Parallel Execution: joblib

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| joblib | >=1.5.3 | Parallel backtest execution | Industry standard for embarrassingly parallel loops. Works with existing numpy/pandas. Loky backend bypasses GIL for 6-10x speedups on CPU-bound tasks. Already used by scikit-learn. |

**Why joblib over alternatives:**
- **Over multiprocessing:** Higher-level API, automatic memory mapping for large arrays, better error handling
- **Over Dask:** Simpler for single-machine parallelization (our use case). Dask adds overhead for <10k tasks. Joblib can use Dask backend later if needed.
- **Over Ray:** Overkill for local backtesting. Ray is for distributed computing.

**Integration points:**
- `ParameterSensitivityAnalyzer.analyze_all()` - parallelize grid search across parameters
- `WalkForwardValidator.validate()` - parallelize across rolling windows
- `PortfolioBacktester.run_combined_backtest()` - parallelize across symbols

**Usage pattern:**
```python
from joblib import Parallel, delayed

# Parallelize parameter grid search
results = Parallel(n_jobs=-1, backend='loky')(
    delayed(run_single_backtest)(config, param_value)
    for param_value in param_grid
)
```

### 2. Historical Data Storage: pyarrow

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| pyarrow | >=23.0.1 | Parquet file format for candle data | 4x smaller than CSV, faster than HDF5 with parallelization, native pandas integration, column-oriented (perfect for OHLCV queries), industry standard for analytics. |

**Why Parquet over alternatives:**
- **Over CSV:** 4x smaller, preserves types, much faster reads
- **Over HDF5:** Better parallelization, smaller files with compression, no lock issues
- **Over SQLite:** Better for analytical queries, columnar access patterns

**Integration points:**
- `BacktestingDataProvider` - cache downloaded candles locally
- New `HistoricalDataCache` class - store/retrieve by symbol/interval/date range

**Usage pattern:**
```python
import pyarrow.parquet as pq

# Save candles
df.to_parquet(f"data/candles/{symbol}_{interval}.parquet", compression='snappy')

# Load with column selection (efficient for OHLCV)
df = pd.read_parquet(path, columns=['timestamp', 'close', 'volume'])
```

### 3. Visualization: plotly

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| plotly | >=6.5.2 | Interactive backtest charts | Interactive HTML output, better than Matplotlib for dashboards, excellent for equity curves/drawdowns. Works in notebooks and standalone HTML. Handles large datasets well. |

**Why Plotly over alternatives:**
- **Over Matplotlib:** Interactive (zoom, hover), modern web-based, better for presentations
- **Over Bokeh:** More intuitive API, better documentation, wider adoption in finance
- **Over Dash:** Plotly is the core library; Dash is a web app framework (overkill for reports)

**Integration points:**
- New `BacktestReporter` class - generate equity curves, drawdown charts, trade distribution
- Monte Carlo visualization - confidence intervals, distribution plots

**Usage pattern:**
```python
import plotly.graph_objects as go

fig = go.Figure()
fig.add_trace(go.Scatter(x=df['timestamp'], y=df['cumulative_pnl'], name='Equity'))
fig.write_html('backtest_report.html')
```

### 4. Performance Reporting: quantstats

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| quantstats | >=0.0.81 | Portfolio analytics and tear sheets | 70+ built-in metrics, HTML reports, integrated Monte Carlo, standard in quant finance. Saves significant development time vs building custom metrics. |

**Why QuantStats:**
- Provides Sharpe, Sortino, Calmar, max drawdown, monthly returns, all in one call
- HTML tear sheet generation with single function
- Built-in Monte Carlo simulation for robustness
- Well-maintained (last release Jan 2026)

**Integration points:**
- `PortfolioBacktester.run_combined_backtest()` - generate tear sheets
- New `PerformanceReport` class - standardized reporting

**Usage pattern:**
```python
import quantstats as qs

# Generate full HTML report
qs.reports.html(returns, benchmark=None, output='backtest_tearsheet.html')

# Get specific metrics
sharpe = qs.stats.sharpe(returns)
max_dd = qs.stats.max_drawdown(returns)
```

## Installation

```bash
# Add to conda environment (setup/environment.yml)
# Under pip: section:

pip:
  - joblib>=1.5.3
  - pyarrow>=23.0.1
  - plotly>=6.5.2
  - quantstats>=0.0.81
```

Or install directly:
```bash
pip install joblib>=1.5.3 pyarrow>=23.0.1 plotly>=6.5.2 quantstats>=0.0.81
```

## What NOT to Add

| Avoid | Why | Use Instead |
|-------|-----|-------------|
| Dask | Overkill for single-machine. Adds 30% runtime overhead for DataFrame conversion. | joblib (can switch to Dask backend later) |
| VectorBT | Different paradigm (vectorized). Incompatible with Hummingbot's event-based BacktestingEngineBase. | Existing BacktestingEngineBase |
| Backtrader | Aging, Python 3.10+ compatibility issues, maintenance stalled. | Existing BacktestingEngineBase |
| PyFolio | Requires Jupyter, less maintained than QuantStats. | quantstats |
| Bokeh directly | Plotly has better API, QuantStats already handles Bokeh internally. | plotly |
| fastparquet | pyarrow is faster and more feature-complete. | pyarrow |

## Alternatives Considered

| Recommended | Alternative | When to Use Alternative |
|-------------|-------------|-------------------------|
| joblib | Dask | If scaling to cluster (>100 CPU cores) or out-of-memory data |
| pyarrow/Parquet | DuckDB | If need SQL queries on historical data |
| plotly | Matplotlib | If static images required (papers, publications) |
| quantstats | Custom metrics | If need specialized metrics not in QuantStats |

## Version Compatibility

| Package | Compatible With | Notes |
|---------|-----------------|-------|
| joblib 1.5.3 | Python 3.9+ | Uses loky 3.5.3, cloudpickle 3.1.1 |
| pyarrow 23.0.1 | Python 3.10-3.14 | Native pandas 3.0.1 support |
| plotly 6.5.2 | Python 3.8+ | Uses plotly.js 3.4.0 |
| quantstats 0.0.81 | Python 3.10+ | Requires pandas, numpy, scipy (all present) |

All packages compatible with project's Python >=3.10.12.

## Stress Testing Stack

For Monte Carlo and stress testing, the existing scipy + numpy stack is sufficient:

```python
import numpy as np
from scipy import stats

# Monte Carlo simulation using existing stack
def monte_carlo_simulation(returns: pd.Series, n_simulations: int = 1000) -> np.ndarray:
    """Shuffle returns to stress test strategy robustness."""
    simulated_drawdowns = []
    for _ in range(n_simulations):
        shuffled = np.random.permutation(returns.values)
        cumulative = np.cumsum(shuffled)
        peak = np.maximum.accumulate(cumulative)
        drawdown = np.min(cumulative - peak)
        simulated_drawdowns.append(drawdown)
    return np.array(simulated_drawdowns)
```

No additional libraries needed - scipy and numpy handle:
- Random permutations (bootstrap)
- Statistical distributions (normal, t, etc.)
- Confidence intervals
- VaR/CVaR calculations

## Integration Architecture

```
Existing Hummingbot Stack
       |
       v
+-------------------------------+
|  NEW: Historical Data Cache   |  <- pyarrow/Parquet
|  (data/candles/*.parquet)     |
+-------------------------------+
       |
       v
+-------------------------------+
|  BacktestingDataProvider      |  <- Reads Parquet cache
|  (existing, enhanced)         |
+-------------------------------+
       |
       v
+-------------------------------+
|  BacktestingEngineBase        |  <- Existing, unchanged
+-------------------------------+
       |
       v
+-------------------------------+
|  NEW: Parallel Executor       |  <- joblib
|  (WalkForward, Sensitivity)   |
+-------------------------------+
       |
       v
+-------------------------------+
|  NEW: BacktestReporter        |  <- quantstats + plotly
|  (tear sheets, charts)        |
+-------------------------------+
       |
       v
       HTML Reports + Parquet Results
```

## Sources

- [joblib 1.5.3 PyPI](https://pypi.org/project/joblib/) - Version verification
- [joblib Documentation](https://joblib.readthedocs.io/en/stable/parallel.html) - Usage patterns
- [pyarrow 23.0.1 Documentation](https://arrow.apache.org/docs/python/parquet.html) - Parquet integration
- [plotly 6.5.2 PyPI](https://pypi.org/project/plotly/) - Version verification
- [quantstats 0.0.81 PyPI](https://pypi.org/project/quantstats/) - Version verification
- [Speed Comparison - CSV, Feather, Pickle, HDF5, and Parquet](https://kimmonzon.com/csv-feather-pickle-hdf5-and-parquet/) - Storage format comparison
- [The Best Python Libraries for Parallel Processing](https://www.infoworld.com/article/2257768/the-best-python-libraries-for-parallel-processing.html) - Parallel library comparison
- [Python Roadmap 2026 for Traders](https://www.marketcalls.in/python/python-roadmap-2026-a-strategic-guide-for-traders-and-investors.html) - 2026 ecosystem overview

---
*Stack research for: v1.1 Comprehensive Backtesting*
*Researched: 2026-03-12*
