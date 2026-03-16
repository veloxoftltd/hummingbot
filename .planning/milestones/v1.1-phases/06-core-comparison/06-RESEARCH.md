# Phase 6: Core Comparison - Research

**Researched:** 2026-03-13
**Domain:** Backtesting comparison infrastructure, data caching, visualization
**Confidence:** HIGH

## Summary

Phase 6 establishes the foundation for comparing all v1.0 strategies (RegimeFlexV1/directional, GridTradingV1/grid, FundingRateV1/funding rate) on identical historical data. This requires four key components: (1) a Parquet-based historical data cache to prevent API refetching, (2) a GridExecutorSimulator to enable grid trading backtesting, (3) equity curve visualization with regime labels, and (4) a strategy comparison framework with normalized metrics.

The existing BacktestingEngineBase, BacktestingDataProvider, and executor simulators (PositionExecutorSimulator, DCAExecutorSimulator) provide solid foundations. Research confirms pyarrow for Parquet (4x smaller than CSV, columnar access), plotly for interactive HTML charts, and quantstats for professional metrics. The critical gap is the GridExecutorSimulator - the existing grid executor has complex level-tracking logic that must be accurately simulated.

**Primary recommendation:** Build GridExecutorSimulator following the DCAExecutorSimulator pattern (multi-level fill tracking), cache OHLCV data in Parquet with `data/backtests/{connector}/{pair}/{interval}.parquet` structure, and generate standalone HTML reports with plotly equity curves overlaid with ADX-based regime bands.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- Store cached data in `data/backtests/` directory (follows Hummingbot pattern, easy to find/delete)
- Organize by exchange/pair/interval: `data/backtests/binance_perpetual/LINK-USDT/1m.parquet`
- Manual cache invalidation only (user runs clear-cache or deletes files) for reproducibility
- Use pyarrow for Parquet read/write
- HTML report output with interactive plotly charts
- Display all 15+ metrics with expandable detail (not just top 3)
- Show regime breakdown (trending vs ranging performance) with ADX threshold 25
- Reports are shareable as standalone HTML files
- quantstats integration for professional metrics
- Trade-based calculation: update equity on each trade close (matches BacktestingEngineBase cumulative_returns)
- Overlay drawdown periods and regime bands (ADX-based trending/ranging color coding)
- Optional hover markers for individual trades (clean by default, details on hover)
- Use plotly for interactive zoom and pan
- Fill logic: trigger when OHLCV high/low crosses grid level price (matches limit order behavior)
- Individual level tracking: track each grid level separately (granular inventory management)
- Breakout handling: stop and record loss when price exits grid range (critical for Phase 8 stress testing)
- New GridExecutorSimulator class extending ExecutorSimulatorBase pattern

### Claude's Discretion
- Parquet schema design and column types
- Exact plotly chart styling and color scheme
- Metric calculation details beyond what's in BacktestingEngineBase
- Cache file metadata format

### Deferred Ideas (OUT OF SCOPE)
None - discussion stayed within phase scope
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| COMP-01 | User can run backtest on any v1.0 strategy (directional, grid, funding rate) | BacktestingEngineBase + GridExecutorSimulator + strategy adapters enable all three strategy types |
| COMP-02 | User can view equity curve visualization for each strategy | plotly go.Scatter with cumulative_returns from summarize_results() |
| COMP-03 | User can compare strategies side-by-side on same historical data | Parquet cache ensures identical data; normalized metrics enable comparison |
| COMP-04 | User can see regime labels (trending/ranging) on performance charts | ADX calculation + plotly fill regions for regime bands; analyze_regime_distribution() exists |
| COMP-05 | Historical data cached in Parquet format for fast re-runs | pyarrow with data/backtests/ structure; columnar access for efficient OHLCV queries |
</phase_requirements>

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| pyarrow | 23.0.1+ | Parquet read/write | Industry standard for columnar data; 4x smaller than CSV; native pandas integration |
| plotly | 6.5.2+ | Interactive charts | HTML output for sharing; financial chart support; zoom/pan; large dataset handling |
| quantstats | 0.0.81+ | Portfolio metrics | 70+ built-in metrics; HTML tear sheets; Monte Carlo integration; saves dev time |
| pandas | 2.3.2+ (existing) | Data manipulation | Already in stack; Parquet integration via to_parquet/read_parquet |
| pandas-ta | 0.4.71b+ (existing) | ADX calculation | Already used; ADX for regime detection |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| numpy | 2.2.6+ (existing) | Numerical ops | Cumulative returns, drawdown calculation |
| typing | stdlib | Type hints | All new code requires type hints per CLAUDE.md |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| pyarrow | fastparquet | pyarrow faster with parallelization, more features |
| plotly | matplotlib | matplotlib static only; plotly provides interactivity |
| plotly | altair | altair limited financial chart support |
| quantstats | custom metrics | quantstats saves weeks of dev time for 70+ metrics |

**Installation:**
```bash
pip install pyarrow>=23.0.1 plotly>=6.5.2 quantstats>=0.0.81
```

## Architecture Patterns

### Recommended Project Structure
```
hummingbot/
├── strategy_v2/
│   └── backtesting/
│       ├── backtesting_engine_base.py     # Existing - extend with grid dispatch
│       ├── backtesting_data_provider.py   # Existing - add caching layer
│       ├── executor_simulator_base.py     # Existing base class
│       └── executors_simulator/
│           ├── position_executor_simulator.py  # Existing
│           ├── dca_executor_simulator.py       # Existing
│           └── grid_executor_simulator.py      # NEW
├── data/
│   └── backtests/                         # NEW cache directory
│       ├── binance_perpetual/
│       │   └── LINK-USDT/
│       │       └── 1m.parquet
│       └── ...
└── ...
controllers/
├── portfolio_management/
│   ├── portfolio_backtest.py        # Existing stub - extend
│   └── comparison_report.py         # NEW
scripts/
└── compare_strategies.py            # NEW - user-facing comparison script
```

### Pattern 1: Parquet Caching Layer
**What:** Intercept BacktestingDataProvider.get_candles_feed() to check cache before API
**When to use:** Always - prevents refetching, enables offline backtesting
**Example:**
```python
# Source: Apache Arrow docs, CONTEXT.md decisions
import pyarrow as pa
import pyarrow.parquet as pq
from pathlib import Path

def get_cache_path(connector: str, trading_pair: str, interval: str) -> Path:
    """Generate cache file path following Hummingbot data/ convention."""
    # data/backtests/binance_perpetual/LINK-USDT/1m.parquet
    safe_pair = trading_pair.replace("/", "-")
    return Path("data/backtests") / connector / safe_pair / f"{interval}.parquet"

def read_cached_candles(cache_path: Path) -> Optional[pd.DataFrame]:
    """Read cached candles if file exists and covers time range."""
    if not cache_path.exists():
        return None
    return pq.read_table(cache_path).to_pandas()

def write_candles_cache(df: pd.DataFrame, cache_path: Path) -> None:
    """Write candles to Parquet with recommended settings."""
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    table = pa.Table.from_pandas(df)
    pq.write_table(table, cache_path, compression='snappy')
```

### Pattern 2: GridExecutorSimulator (Multi-Level Fill Tracking)
**What:** Simulate grid trading with individual level tracking
**When to use:** When backtesting GridTradingV1 or GridExecutorConfig
**Example:**
```python
# Source: DCAExecutorSimulator pattern, CONTEXT.md decisions
from hummingbot.strategy_v2.backtesting.executor_simulator_base import (
    ExecutorSimulation, ExecutorSimulatorBase
)
from hummingbot.strategy_v2.executors.grid_executor.data_types import (
    GridExecutorConfig, GridLevelStates
)

class GridExecutorSimulator(ExecutorSimulatorBase):
    """Grid trading simulator with level-by-level fill tracking."""

    def simulate(self, df: pd.DataFrame, config: GridExecutorConfig,
                 trade_cost: float) -> ExecutorSimulation:
        # Generate grid levels (matching GridExecutor._generate_grid_levels logic)
        grid_range = (config.end_price - config.start_price) / config.start_price
        n_levels = min(config.max_open_orders, int(grid_range / config.min_spread_between_orders))

        # For each candle, check which grid levels would fill
        # LIMIT BUY fills when low <= level_price (per CONTEXT.md)
        # LIMIT SELL fills when high >= level_price
        for level_price in grid_levels:
            if config.side == TradeType.BUY:
                fill_condition = df['low'] <= level_price
            else:
                fill_condition = df['high'] >= level_price
            # Track fill timestamp, calculate PnL per level

        # Breakout handling: if price exits grid range, stop and record loss
        breakout_condition = (
            (df['close'] < config.start_price) |
            (df['close'] > config.end_price)
        )
```

### Pattern 3: Equity Curve with Regime Bands
**What:** plotly chart with equity line and colored regime regions
**When to use:** COMP-02, COMP-04 visualization requirements
**Example:**
```python
# Source: plotly subplots docs, CONTEXT.md decisions
from plotly.subplots import make_subplots
import plotly.graph_objects as go

def create_equity_chart_with_regimes(
    equity_df: pd.DataFrame,
    regime_df: pd.DataFrame,  # Must have ADX_14 column
    adx_threshold: float = 25.0
) -> go.Figure:
    """Create equity curve with ADX-based regime color bands."""
    fig = make_subplots(
        rows=2, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.05,
        row_heights=[0.7, 0.3],
        subplot_titles=['Equity Curve', 'Drawdown']
    )

    # Equity curve
    fig.add_trace(
        go.Scatter(
            x=equity_df['timestamp'],
            y=equity_df['cumulative_returns'],
            name='Equity',
            line=dict(color='#2196F3', width=2)
        ),
        row=1, col=1
    )

    # Regime bands (green=trending ADX>=25, gray=ranging ADX<25)
    trending_mask = regime_df['ADX_14'] >= adx_threshold
    # Use fill regions for regime visualization

    # Drawdown subplot
    fig.add_trace(
        go.Scatter(
            x=equity_df['timestamp'],
            y=equity_df['drawdown'],
            fill='tozeroy',
            name='Drawdown',
            line=dict(color='#F44336')
        ),
        row=2, col=1
    )

    return fig
```

### Pattern 4: Strategy Comparison Adapter
**What:** Normalize different strategy types to common BacktestResult
**When to use:** COMP-03 side-by-side comparison
**Example:**
```python
# Source: Adapter pattern, existing summarize_results()
from dataclasses import dataclass
from typing import List, Dict, Any

@dataclass
class NormalizedBacktestResult:
    """Common result format for strategy comparison."""
    strategy_name: str
    strategy_type: str  # "directional", "grid", "funding_rate"
    # Core metrics (all strategies have these)
    net_pnl_quote: float
    net_pnl_pct: float
    sharpe_ratio: float
    max_drawdown_pct: float
    total_trades: int
    win_rate: float
    profit_factor: float
    # Regime breakdown
    trending_pnl_pct: float
    ranging_pnl_pct: float
    trending_trades: int
    ranging_trades: int
    # Raw data for charting
    equity_curve: pd.DataFrame
    trades: List[Dict[str, Any]]
```

### Anti-Patterns to Avoid
- **Fetching data during comparison:** Cache must be populated BEFORE comparison runs; comparison reads only from cache
- **Mixing time ranges:** All strategies in comparison MUST use identical start/end timestamps
- **Custom metric calculation:** Use BacktestingEngineBase.summarize_results() and quantstats; don't hand-roll Sharpe/drawdown
- **Hardcoded ADX threshold:** Use config parameter (default 25) so it can be adjusted

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Sharpe ratio calculation | Custom formula | quantstats.stats.sharpe() or existing summarize_results() | Edge cases (zero std, negative returns) already handled |
| Drawdown calculation | Custom peak tracking | numpy.maximum.accumulate pattern from BacktestingEngineBase | Vectorized, handles edge cases |
| Parquet I/O | Custom file handling | pyarrow.parquet.read_table/write_table | Compression, schema handling, corruption resilience |
| Grid level generation | Custom spacing | Port from GridExecutor._generate_grid_levels() | Complex min notional, quantization logic |
| Interactive charts | matplotlib + JS | plotly | Native interactivity, HTML export, financial charts |
| Regime detection | Custom ADX logic | pandas_ta.adx() + analyze_regime_distribution() | Already implemented, tested |

**Key insight:** The existing backtesting infrastructure handles most complexity. Focus on caching layer, grid simulation, and visualization - don't rebuild metrics or data handling.

## Common Pitfalls

### Pitfall 1: Look-Ahead Bias in Indicator Calculation
**What goes wrong:** ADX/ATR calculated on full DataFrame before iterating, future data leaks into signals
**Why it happens:** pandas-ta operates on entire DataFrame; easy to calculate once then reference
**How to avoid:** Use BacktestingDataProvider's existing pattern - merge_asof with direction="backward" (line 187-189 in backtesting_engine_base.py)
**Warning signs:** Win rate > 65% on directional strategies; perfect regime detection

### Pitfall 2: Grid Fill Assumption Mismatch
**What goes wrong:** Simulator assumes fills at exact level price; real grids have slippage, partial fills
**Why it happens:** OHLCV only provides high/low bounds, not actual execution prices
**How to avoid:** Fill at level price but add trade_cost; for stop-loss/breakout, assume fill at (price * 1.01) for longs
**Warning signs:** Grid strategy showing > 2% daily returns; no trades closed at loss

### Pitfall 3: Cache Invalidation Staleness
**What goes wrong:** Cached data becomes stale if exchange adds candles or corrects data
**Why it happens:** Manual invalidation means user must remember to clear cache
**How to avoid:** Include cache metadata (fetch timestamp, source version); warn if cache > 7 days old for recent data
**Warning signs:** Backtest results differ from fresh data run

### Pitfall 4: Parquet Schema Evolution
**What goes wrong:** Adding new columns (e.g., volume profile) breaks existing cache files
**Why it happens:** Parquet schema is strict by default
**How to avoid:** Define stable schema upfront; use nullable columns for future additions
**Warning signs:** FileNotFoundError or ArrowInvalid when reading old cache files

### Pitfall 5: quantstats Returns Format
**What goes wrong:** quantstats expects daily returns series; BacktestingEngineBase produces per-trade PnL
**Why it happens:** Different frequency assumptions between libraries
**How to avoid:** Resample per-trade equity to daily returns before passing to quantstats
**Warning signs:** quantstats metrics (Sharpe, Sortino) showing unrealistic values (> 5.0)

## Code Examples

Verified patterns from official sources:

### Parquet Read/Write with Pandas
```python
# Source: pandas.pydata.org/docs/reference/api/pandas.read_parquet.html
import pandas as pd

# Write with snappy compression (4x smaller than CSV)
df.to_parquet(
    'data/backtests/binance_perpetual/LINK-USDT/1m.parquet',
    engine='pyarrow',
    compression='snappy',
    index=False
)

# Read with column selection (efficient for OHLCV queries)
df = pd.read_parquet(
    path,
    engine='pyarrow',
    columns=['timestamp', 'open', 'high', 'low', 'close', 'volume']
)
```

### Plotly Subplots for Equity + Drawdown
```python
# Source: plotly.com/python/subplots/
from plotly.subplots import make_subplots
import plotly.graph_objects as go

fig = make_subplots(
    rows=2, cols=1,
    shared_xaxes=True,
    vertical_spacing=0.03,
    row_heights=[0.7, 0.3]
)

# Add equity curve (row 1)
fig.add_trace(
    go.Scatter(x=df.index, y=df['equity'], name='Equity'),
    row=1, col=1
)

# Add drawdown (row 2, filled)
fig.add_trace(
    go.Scatter(x=df.index, y=df['drawdown'], fill='tozeroy', name='Drawdown'),
    row=2, col=1
)

# Save as standalone HTML
fig.write_html('backtest_report.html', include_plotlyjs=True)
```

### quantstats HTML Report
```python
# Source: github.com/ranaroussi/quantstats
import quantstats as qs

# Convert per-trade PnL to daily returns
daily_returns = equity_series.resample('D').last().pct_change().dropna()

# Generate HTML tear sheet
qs.reports.html(
    daily_returns,
    benchmark=None,  # or benchmark returns series
    output='backtest_tearsheet.html',
    title='Strategy Backtest Report'
)
```

### Grid Level Fill Check
```python
# Source: GridExecutor logic, CONTEXT.md decision
def check_grid_level_fill(
    candle: pd.Series,
    level_price: Decimal,
    side: TradeType
) -> bool:
    """Check if grid level would fill based on candle high/low."""
    if side == TradeType.BUY:
        # LIMIT BUY fills when price drops to level
        return candle['low'] <= float(level_price)
    else:
        # LIMIT SELL fills when price rises to level
        return candle['high'] >= float(level_price)
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| CSV for historical data | Parquet with compression | 2023+ | 4x smaller files, 10x faster columnar queries |
| Matplotlib static charts | plotly interactive HTML | 2024+ | Shareable reports with zoom/pan |
| Custom metrics | quantstats library | 2022+ | 70+ validated metrics, saves weeks of dev time |
| Full DataFrame backtest | Incremental row iteration | Existing | Prevents look-ahead bias |

**Deprecated/outdated:**
- `fastparquet`: Still works but pyarrow has better ecosystem support
- Matplotlib for financial reports: Too much manual work for interactivity
- `backtrader`: Python 3.10+ compatibility issues, maintenance stalled

## Open Questions

1. **Parquet schema columns**
   - What we know: Need timestamp, OHLCV, optionally ADX/ATR for regime caching
   - What's unclear: Should we pre-compute ADX in cache or calculate on read?
   - Recommendation: Store raw OHLCV only; calculate indicators on read (more flexible, avoids schema changes)

2. **Cache metadata storage**
   - What we know: Need fetch timestamp, time range covered
   - What's unclear: Store in separate JSON or Parquet metadata?
   - Recommendation: Parquet metadata (pq.write_table with custom_metadata) keeps single file

3. **FundingRateV1 backtest simulation**
   - What we know: Needs funding rate data + spot hedge simulation
   - What's unclear: Where to get historical funding rate data?
   - Recommendation: FundingRateV1 may need separate data source; flag for Phase 6 implementation

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest + pytest-asyncio |
| Config file | pytest.ini (existing) |
| Quick run command | `pytest tests/hummingbot/strategy_v2/backtesting/ -x` |
| Full suite command | `make test` |

### Phase Requirements to Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| COMP-01 | Run backtest on directional/grid/funding | integration | `pytest test/hummingbot/strategy_v2/backtesting/test_strategy_comparison.py::test_all_strategy_types -x` | Wave 0 |
| COMP-02 | View equity curve visualization | unit | `pytest test/hummingbot/strategy_v2/backtesting/test_equity_chart.py -x` | Wave 0 |
| COMP-03 | Compare strategies side-by-side | integration | `pytest test/hummingbot/strategy_v2/backtesting/test_strategy_comparison.py::test_side_by_side -x` | Wave 0 |
| COMP-04 | Regime labels on charts | unit | `pytest test/hummingbot/strategy_v2/backtesting/test_equity_chart.py::test_regime_bands -x` | Wave 0 |
| COMP-05 | Parquet caching | unit | `pytest test/hummingbot/strategy_v2/backtesting/test_data_cache.py -x` | Wave 0 |

### Sampling Rate
- **Per task commit:** `pytest test/hummingbot/strategy_v2/backtesting/ -x --tb=short`
- **Per wave merge:** `make test`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `test/hummingbot/strategy_v2/backtesting/test_data_cache.py` - Parquet caching tests
- [ ] `test/hummingbot/strategy_v2/backtesting/test_grid_executor_simulator.py` - Grid simulation tests
- [ ] `test/hummingbot/strategy_v2/backtesting/test_equity_chart.py` - Visualization tests
- [ ] `test/hummingbot/strategy_v2/backtesting/test_strategy_comparison.py` - Comparison integration tests
- [ ] `test/hummingbot/strategy_v2/backtesting/conftest.py` - Shared fixtures (sample OHLCV data, mock strategies)

## Sources

### Primary (HIGH confidence)
- Hummingbot codebase: BacktestingEngineBase (lines 82-331), BacktestingDataProvider, executor_simulator_base.py
- Hummingbot codebase: GridExecutor and GridExecutorConfig data types
- Hummingbot codebase: RegimeFlexV1, GridTradingV1, FundingRateV1 controllers
- [Apache Arrow Parquet docs](https://arrow.apache.org/docs/python/parquet.html) - pyarrow best practices
- [pandas.read_parquet](https://pandas.pydata.org/docs/reference/api/pandas.read_parquet.html) - pandas integration
- [plotly subplots](https://plotly.com/python/subplots/) - Chart composition

### Secondary (MEDIUM confidence)
- [quantstats GitHub](https://github.com/ranaroussi/quantstats) - 70+ metrics, HTML reports
- [quantstats reports.py](https://github.com/ranaroussi/quantstats/blob/main/quantstats/reports.py) - Report generation patterns
- [plotly financial charts](https://plotly.com/python/financial-charts/) - Financial chart support
- Existing research: .planning/research/SUMMARY.md - v1.1 comprehensive backtesting research

### Tertiary (LOW confidence)
- [NautilusTrader Grid Trading](https://medium.com/@aulegabriel381/nautilustrader-grid-trading-strategy-full-backtesting-tutorial-in-python-9735cd3874cb) - Grid backtest patterns
- [HftBacktest](https://github.com/nkaz001/hftbacktest) - Limit order fill simulation concepts

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH - pyarrow, plotly, quantstats are industry standard with verified versions
- Architecture: HIGH - Patterns follow existing BacktestingEngineBase, executor simulator patterns
- Pitfalls: HIGH - Identified from academic research and existing codebase patterns
- Grid simulation: MEDIUM - GridExecutor logic complex; simulator may need iteration

**Research date:** 2026-03-13
**Valid until:** 2026-04-13 (stable domain, 30 days reasonable)
