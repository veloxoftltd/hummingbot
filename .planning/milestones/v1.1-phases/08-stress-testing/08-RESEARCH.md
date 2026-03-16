# Phase 8: Stress Testing - Research

**Researched:** 2026-03-16
**Domain:** Monte Carlo simulation, crash/volatility scenarios, confidence intervals, multiprocessing
**Confidence:** HIGH

## Summary

Phase 8 implements stress testing capabilities to validate strategy robustness against extreme market conditions. This requires four components: (1) crash simulation that modifies OHLCV data to inject 30% price drops at user-specified timestamps, (2) volatility scaling that uniformly multiplies or divides candle ranges while preserving close prices, (3) Monte Carlo trade shuffling that randomizes completed trade sequences 5000+ times to test path dependency, and (4) confidence interval calculation with Plotly visualization showing 5th-95th percentile bands.

The existing BacktestingEngineBase and executor simulator infrastructure provides the trade execution foundation. Key challenges are: multiprocessing with correct numpy random seed handling (using SeedSequence per worker), efficient OHLCV manipulation preserving data integrity, and generating standalone HTML reports with shaded confidence bands using Plotly's `fill='toself'` technique.

**Primary recommendation:** Build a StressTester class following the WalkForwardValidator pattern, with data transformation methods (crash_simulation, volatility_scaling) that modify cached Parquet data, and a MonteCarloSimulator that uses multiprocessing.Pool with SeedSequence-based worker initialization for reproducible parallel execution. Generate stress_test_report.html separate from comparison reports.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- Sudden drop (flash crash style): 30% price drop in single candle or few candles
- User-specified timestamp for crash injection - test specific scenarios
- Scale all subsequent data: prices remain 30% lower permanently (regime shift simulation)
- Funding rate spike: simulate -0.1% funding rate during crash for FundingRateV1 testing
- Scale OHLC range around close: double/halve the high-low range while preserving close price
- Uniform scaling: every candle scaled by same factor (2x or 0.5x)
- ATR adapts naturally: recalculates on scaled data, grid spacing auto-adjusts
- Volume scales proportionally: 2x volatility = 2x volume (realistic crash dynamics)
- Trade sequence shuffling: shuffle order of completed trades, recalculate equity curve
- 5000 iterations default: higher precision confidence intervals
- Core metrics tracked: profit factor, Sharpe ratio, maximum drawdown (not full 15+ metrics)
- Multiprocessing enabled: parallel execution across CPU cores for 4-8x speedup
- Shaded band visualization: 5th-95th percentile as shaded region around median equity curve
- Worst case callout: dedicated section showing 5th percentile metrics ("In 95% of scenarios, you do better than X")
- Metrics table format: "Median [5th - 95th]" e.g., "Sharpe: 1.2 [0.8 - 1.6]"
- Separate stress test report: new HTML report type (stress_test_report.html) - keeps comparison report clean
- Uses existing ADX > 30 breakout detection from GridTradingV1
- STRESS-05: simulate price exiting grid range, verify STOP_LOSS triggers correctly
- Test both upward and downward breakouts

### Claude's Discretion
- Exact numpy random seed handling for reproducibility
- Multiprocessing pool size (auto-detect cores or fixed)
- Plotly chart color scheme for shaded bands
- Progress bar update frequency during Monte Carlo

### Deferred Ideas (OUT OF SCOPE)
None - discussion stayed within phase scope
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| STRESS-01 | User can simulate 30% crash scenarios on strategies | OHLCV transformation with crash_simulation() method; scale close/open/high/low by 0.7 from crash_timestamp onward |
| STRESS-02 | User can simulate 2x/0.5x volatility conditions | volatility_scaling() method: expand/contract high-low range around close price; volume scales proportionally |
| STRESS-03 | User can run Monte Carlo with 1000+ randomized scenarios | MonteCarloSimulator with trade shuffling; SeedSequence per worker for reproducible parallel execution |
| STRESS-04 | System shows confidence intervals on performance metrics | numpy.percentile for 5th/95th bounds; Plotly fill='toself' for shaded bands; "Median [5th - 95th]" format |
| STRESS-05 | Grid strategy tested for range breakout scenarios | GridExecutorSimulator already has breakout detection; StressTester creates breakout test data |
</phase_requirements>

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| numpy | 2.2.6+ (existing) | Monte Carlo, random shuffling, percentile calculation | Efficient array operations; SeedSequence for reproducible parallel RNG |
| multiprocessing | stdlib | Parallel Monte Carlo execution | Standard library; no dependencies; Pool for CPU-bound work |
| plotly | 6.5.2+ (existing) | Confidence interval visualization | fill='toself' for shaded bands; existing report pattern |
| pandas | 2.3.2+ (existing) | Data manipulation, trade shuffling | Already used throughout; efficient DataFrame operations |
| tqdm | existing | Progress bar for Monte Carlo | Already used in optimize_strategies.py |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pyarrow | 23.0.1+ (existing) | Read cached Parquet data | All data loading from Phase 6 cache |
| typing | stdlib | Type hints | All new code per CLAUDE.md |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| multiprocessing.Pool | concurrent.futures.ProcessPoolExecutor | Pool more explicit control; ProcessPoolExecutor cleaner API but less flexible |
| numpy shuffle | random.shuffle | numpy 10x faster for large arrays |
| Plotly fill | matplotlib fill_between | Plotly already in stack, HTML output easier |

**Installation:**
```bash
# All libraries already installed from Phase 6/7
# No additional dependencies needed
```

## Architecture Patterns

### Recommended Project Structure
```
controllers/
├── directional_trading/
│   └── validation/
│       ├── walk_forward.py          # Existing
│       ├── optimizer.py             # Existing
│       ├── stress_tester.py         # NEW - Core stress testing logic
│       └── monte_carlo.py           # NEW - Monte Carlo simulation engine
├── portfolio_management/
│   ├── comparison_report.py         # Existing
│   ├── optimization_report.py       # Existing
│   └── stress_test_report.py        # NEW - Stress test HTML report
scripts/
└── stress_test_strategies.py        # NEW - User-facing stress test script
data/
└── stress_tests/                    # NEW - Output directory
    └── {strategy}_{timestamp}.html
```

### Pattern 1: OHLCV Data Transformation (Crash Simulation)
**What:** Modify cached OHLCV data to simulate 30% crash at specified timestamp
**When to use:** STRESS-01 crash scenario testing
**Example:**
```python
# Source: CONTEXT.md decisions, OHLCV manipulation patterns
import pandas as pd
from decimal import Decimal

def simulate_crash(
    df: pd.DataFrame,
    crash_timestamp: int,
    crash_magnitude: float = 0.30,  # 30% drop
) -> pd.DataFrame:
    """Inject crash scenario into OHLCV data.

    Args:
        df: DataFrame with OHLCV data (timestamp index)
        crash_timestamp: Unix timestamp (ms) for crash injection
        crash_magnitude: Price drop as decimal (0.30 = 30% drop)

    Returns:
        Modified DataFrame with crash applied
    """
    df = df.copy()
    scale_factor = 1 - crash_magnitude

    # Scale all prices from crash_timestamp onward
    crash_mask = df.index >= crash_timestamp

    for col in ['open', 'high', 'low', 'close']:
        df.loc[crash_mask, col] = df.loc[crash_mask, col] * scale_factor

    # Volume spikes during crash (realistic)
    df.loc[crash_mask, 'volume'] = df.loc[crash_mask, 'volume'] * 2

    return df
```

### Pattern 2: Volatility Scaling (Range Expansion/Contraction)
**What:** Scale OHLC range around close price uniformly
**When to use:** STRESS-02 volatility scenario testing
**Example:**
```python
# Source: CONTEXT.md decisions
def scale_volatility(
    df: pd.DataFrame,
    scale_factor: float = 2.0,  # 2x = double volatility, 0.5x = halve
) -> pd.DataFrame:
    """Scale OHLC range around close price.

    Preserves close price, expands/contracts high-low range.
    ATR-based indicators will auto-adapt to scaled data.

    Args:
        df: DataFrame with OHLCV data
        scale_factor: Range multiplier (2.0 doubles, 0.5 halves)

    Returns:
        Modified DataFrame with scaled volatility
    """
    df = df.copy()

    for i in range(len(df)):
        close = df.iloc[i]['close']

        # Calculate original ranges from close
        high_range = df.iloc[i]['high'] - close
        low_range = close - df.iloc[i]['low']
        open_diff = df.iloc[i]['open'] - close

        # Scale ranges
        df.iloc[i, df.columns.get_loc('high')] = close + (high_range * scale_factor)
        df.iloc[i, df.columns.get_loc('low')] = close - (low_range * scale_factor)
        df.iloc[i, df.columns.get_loc('open')] = close + (open_diff * scale_factor)

        # Volume scales proportionally (per CONTEXT.md)
        df.iloc[i, df.columns.get_loc('volume')] = df.iloc[i]['volume'] * scale_factor

    return df
```

### Pattern 3: Monte Carlo Trade Shuffling with Multiprocessing
**What:** Shuffle trade sequence, recalculate equity curves in parallel
**When to use:** STRESS-03, STRESS-04 Monte Carlo confidence intervals
**Example:**
```python
# Source: NumPy parallel RNG docs, CONTEXT.md decisions
from multiprocessing import Pool, cpu_count
from numpy.random import default_rng, SeedSequence
import numpy as np

def monte_carlo_worker(args):
    """Single Monte Carlo iteration worker.

    Args:
        args: Tuple of (worker_id, root_seed, trades_array)

    Returns:
        Dict with shuffled equity curve metrics
    """
    worker_id, root_seed, trades = args

    # Create reproducible RNG for this worker
    rng = default_rng([worker_id, root_seed])

    # Shuffle trades
    shuffled_indices = rng.permutation(len(trades))
    shuffled_trades = trades[shuffled_indices]

    # Recalculate equity curve
    equity_curve = np.cumsum(shuffled_trades)

    # Calculate metrics
    returns = np.diff(equity_curve) / equity_curve[:-1]
    sharpe = np.mean(returns) / np.std(returns) * np.sqrt(252) if np.std(returns) > 0 else 0
    max_dd = np.min(equity_curve - np.maximum.accumulate(equity_curve))
    profit_factor = np.sum(shuffled_trades[shuffled_trades > 0]) / abs(np.sum(shuffled_trades[shuffled_trades < 0])) \
        if np.sum(shuffled_trades[shuffled_trades < 0]) != 0 else np.inf

    return {
        'equity_curve': equity_curve,
        'sharpe': sharpe,
        'max_drawdown': max_dd,
        'profit_factor': profit_factor,
    }

def run_monte_carlo(
    trades: np.ndarray,
    n_iterations: int = 5000,
    seed: int = 42,
) -> dict:
    """Run Monte Carlo simulation with parallel execution.

    Args:
        trades: Array of trade PnL values
        n_iterations: Number of Monte Carlo iterations (default 5000)
        seed: Root random seed for reproducibility

    Returns:
        Dict with percentile results for each metric
    """
    n_workers = cpu_count()

    # Prepare worker arguments
    args_list = [(i, seed, trades) for i in range(n_iterations)]

    with Pool(n_workers) as pool:
        results = pool.map(monte_carlo_worker, args_list)

    # Aggregate results
    sharpes = np.array([r['sharpe'] for r in results])
    max_dds = np.array([r['max_drawdown'] for r in results])
    profit_factors = np.array([r['profit_factor'] for r in results])

    return {
        'sharpe': {
            'median': np.median(sharpes),
            'p5': np.percentile(sharpes, 5),
            'p95': np.percentile(sharpes, 95),
        },
        'max_drawdown': {
            'median': np.median(max_dds),
            'p5': np.percentile(max_dds, 5),
            'p95': np.percentile(max_dds, 95),
        },
        'profit_factor': {
            'median': np.median(profit_factors),
            'p5': np.percentile(profit_factors, 5),
            'p95': np.percentile(profit_factors, 95),
        },
    }
```

### Pattern 4: Plotly Confidence Interval Visualization
**What:** Shaded band showing 5th-95th percentile equity curves
**When to use:** STRESS-04 visualization, stress_test_report.html
**Example:**
```python
# Source: Plotly continuous error bands docs, CONTEXT.md decisions
import plotly.graph_objects as go
import numpy as np

def create_confidence_band_chart(
    timestamps: np.ndarray,
    median_equity: np.ndarray,
    p5_equity: np.ndarray,
    p95_equity: np.ndarray,
) -> go.Figure:
    """Create equity curve with 5th-95th percentile confidence band.

    Args:
        timestamps: Array of timestamps
        median_equity: Median equity curve values
        p5_equity: 5th percentile equity curve values
        p95_equity: 95th percentile equity curve values

    Returns:
        Plotly Figure with shaded confidence band
    """
    fig = go.Figure()

    # Add confidence band (5th-95th percentile)
    fig.add_trace(go.Scatter(
        x=np.concatenate([timestamps, timestamps[::-1]]),
        y=np.concatenate([p95_equity, p5_equity[::-1]]),
        fill='toself',
        fillcolor='rgba(33, 150, 243, 0.15)',  # Light blue
        line=dict(color='rgba(255,255,255,0)'),  # Invisible border
        hoverinfo='skip',
        showlegend=True,
        name='5th-95th Percentile'
    ))

    # Add median equity curve
    fig.add_trace(go.Scatter(
        x=timestamps,
        y=median_equity,
        mode='lines',
        name='Median Equity',
        line=dict(color='#2196F3', width=2)
    ))

    # Add 5th percentile line (worst case)
    fig.add_trace(go.Scatter(
        x=timestamps,
        y=p5_equity,
        mode='lines',
        name='5th Percentile (Worst Case)',
        line=dict(color='#F44336', width=1, dash='dash')
    ))

    fig.update_layout(
        title='Monte Carlo Equity Curve with 95% Confidence Interval',
        xaxis_title='Time',
        yaxis_title='Equity',
        paper_bgcolor='#1a1a2e',
        plot_bgcolor='#16213e',
        font=dict(color='#eee'),
        legend=dict(x=0.02, y=0.98),
    )

    return fig
```

### Pattern 5: Grid Breakout Stress Test
**What:** Create test data that forces grid range breakout
**When to use:** STRESS-05 grid strategy breakout testing
**Example:**
```python
# Source: GridTradingV1, GridExecutorSimulator breakout logic
def create_breakout_scenario(
    df: pd.DataFrame,
    breakout_timestamp: int,
    breakout_direction: str = 'down',  # 'up' or 'down'
    breakout_magnitude: float = 0.10,  # 10% beyond range
) -> pd.DataFrame:
    """Create OHLCV data that triggers grid breakout.

    Tests that GridTradingV1 ADX > 30 breakout detection
    triggers STOP_LOSS correctly per CONTEXT.md.

    Args:
        df: Base OHLCV DataFrame
        breakout_timestamp: When breakout starts
        breakout_direction: 'up' for price spike, 'down' for crash
        breakout_magnitude: How far beyond range (0.10 = 10%)

    Returns:
        Modified DataFrame with breakout scenario
    """
    df = df.copy()

    # Get pre-breakout close for reference
    pre_breakout_close = df[df.index < breakout_timestamp]['close'].iloc[-1]

    # Calculate breakout target
    if breakout_direction == 'down':
        target_factor = 1 - breakout_magnitude
    else:
        target_factor = 1 + breakout_magnitude

    # Apply breakout (rapid move to target, then stay)
    breakout_mask = df.index >= breakout_timestamp

    df.loc[breakout_mask, 'close'] = pre_breakout_close * target_factor
    df.loc[breakout_mask, 'open'] = pre_breakout_close * target_factor
    df.loc[breakout_mask, 'high'] = pre_breakout_close * target_factor * 1.01
    df.loc[breakout_mask, 'low'] = pre_breakout_close * target_factor * 0.99

    return df
```

### Anti-Patterns to Avoid
- **Global random state in multiprocessing:** Never use `np.random.seed()` in parent then spawn workers. Use `SeedSequence` with worker IDs for reproducible parallel execution.
- **Modifying original cached data:** Always `df.copy()` before transformations. Never write modified data back to Parquet cache.
- **Calculating confidence intervals on raw trades:** Must shuffle COMPLETE trade sequences, not individual PnL values. Preserves trade dependencies.
- **Single-threaded Monte Carlo:** 5000 iterations single-threaded takes minutes. Always use multiprocessing.Pool for 4-8x speedup.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Parallel random numbers | per-worker `np.random.seed(worker_id)` | `default_rng(SeedSequence([worker_id, root_seed]))` | SeedSequence guarantees independent streams |
| Percentile calculation | custom sorting + index math | `np.percentile()` | Handles edge cases, interpolation |
| Confidence band rendering | manual SVG path construction | Plotly `fill='toself'` | Standard pattern, handles axis scaling |
| Progress tracking | print statements | tqdm | Already used in optimize_strategies.py |
| Trade PnL aggregation | manual loops | `np.cumsum()` | Vectorized, 100x faster |

**Key insight:** The Monte Carlo pattern is embarrassingly parallel - each iteration is independent. Use multiprocessing.Pool.map() with pre-distributed random seeds for linear scaling across CPU cores.

## Common Pitfalls

### Pitfall 1: Random Seed Replication Across Workers
**What goes wrong:** All workers generate identical "random" shuffles because they inherited parent's random state
**Why it happens:** multiprocessing.fork() copies parent's PRNG state to all children
**How to avoid:** Pass unique SeedSequence to each worker: `default_rng([worker_id, root_seed])`
**Warning signs:** All Monte Carlo iterations produce identical results; confidence interval width is zero

### Pitfall 2: Crash Simulation Breaking Indicator Calculations
**What goes wrong:** ADX, ATR, or other indicators produce NaN after crash due to unexpected price gaps
**Why it happens:** Indicators assume continuous price movement; 30% gap creates outliers
**How to avoid:** Apply crash as gradual decline over 3-5 candles, not single candle; or recalculate indicators after crash injection
**Warning signs:** Strategy produces no signals post-crash; indicators show NaN

### Pitfall 3: Volatility Scaling Creating Impossible OHLC
**What goes wrong:** Low becomes higher than high; open outside high-low range
**Why it happens:** Naive scaling around close doesn't preserve OHLC constraints
**How to avoid:** Scale high-close and close-low ranges separately; clamp open to [low, high]
**Warning signs:** Validation errors when passing data to backtester; fills at impossible prices

### Pitfall 4: Memory Exhaustion During Monte Carlo
**What goes wrong:** System runs out of memory storing 5000 full equity curves
**Why it happens:** Each equity curve can be thousands of points; 5000 * 10000 * 8 bytes = 400MB
**How to avoid:** Only store summary statistics (Sharpe, max DD, PF) per iteration, not full curves. Calculate percentile curves on-the-fly.
**Warning signs:** MemoryError; system swap thrashing; Python process killed

### Pitfall 5: Confidence Interval Misinterpretation
**What goes wrong:** User misunderstands "5th percentile" as worst-case absolute loss
**Why it happens:** Percentile is across shuffled sequences, not price scenarios
**How to avoid:** Clear labeling: "In 95% of random trade orderings, performance is better than X"
**Warning signs:** User confused about what Monte Carlo tests; requests "real crash scenario" testing (different from shuffle)

## Code Examples

Verified patterns from official sources:

### NumPy Parallel Random with SeedSequence
```python
# Source: numpy.org/doc/stable/reference/random/parallel.html
from numpy.random import default_rng, SeedSequence

def worker(root_seed, worker_id):
    """Worker with reproducible, independent random stream."""
    rng = default_rng([worker_id, root_seed])
    return rng.random(100)

root_seed = 0x8c3c010cb4754c905776bdac5ee7501
results = [worker(root_seed, i) for i in range(10)]
# Results are deterministic and independent across workers
```

### Plotly Confidence Band with fill='toself'
```python
# Source: plotly.com/python/continuous-error-bars/
import plotly.graph_objects as go
import numpy as np

x = np.arange(100)
upper = np.sin(x/10) + 0.5
lower = np.sin(x/10) - 0.5

fig = go.Figure()
fig.add_trace(go.Scatter(
    x=np.concatenate([x, x[::-1]]),  # x, then x reversed
    y=np.concatenate([upper, lower[::-1]]),  # upper, then lower reversed
    fill='toself',
    fillcolor='rgba(0,100,80,0.2)',
    line=dict(color='rgba(255,255,255,0)'),
    name='95% CI'
))
```

### Multiprocessing Pool with tqdm Progress
```python
# Source: existing optimize_strategies.py pattern
from multiprocessing import Pool, cpu_count
from tqdm import tqdm

def process_iteration(args):
    return args[0] ** 2

with Pool(cpu_count()) as pool:
    results = list(tqdm(
        pool.imap(process_iteration, range(5000)),
        total=5000,
        desc="Monte Carlo"
    ))
```

### Percentile Calculation
```python
# Source: NumPy docs
import numpy as np

data = np.random.randn(5000)
median = np.percentile(data, 50)
p5 = np.percentile(data, 5)
p95 = np.percentile(data, 95)

# Format: "Median [5th - 95th]"
formatted = f"Value: {median:.2f} [{p5:.2f} - {p95:.2f}]"
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Single-threaded Monte Carlo | multiprocessing.Pool | Standard practice | 4-8x speedup |
| np.random.seed per worker | SeedSequence | NumPy 1.17+ (2019) | Reproducible parallel RNG |
| Manual confidence bands | Plotly fill='toself' | Plotly 4.x+ (2020) | Clean, responsive visualization |
| Fixed 1000 iterations | 5000+ iterations | Industry consensus | Stable confidence intervals |

**Deprecated/outdated:**
- `np.random.RandomState`: Use `default_rng()` with `SeedSequence` for modern NumPy
- Threading for Monte Carlo: GIL prevents true parallelism; use multiprocessing
- Sequential iteration storage: Memory-inefficient; calculate statistics incrementally

## Open Questions

1. **Funding rate spike simulation for FundingRateV1**
   - What we know: CONTEXT.md specifies -0.1% funding rate during crash
   - What's unclear: FundingRateV1 data source for historical funding rates
   - Recommendation: Implement as separate data injection method; may need mock funding rate data

2. **Progress reporting granularity**
   - What we know: tqdm works well for sequential; multiprocessing.Pool.imap allows progress
   - What's unclear: Update frequency impact on performance (every iteration vs batched)
   - Recommendation: Update every 10-50 iterations to balance responsiveness and overhead

3. **Memory optimization for percentile equity curves**
   - What we know: Need percentile curves at each timestamp for visualization
   - What's unclear: Whether to store all curves then calculate, or calculate incrementally
   - Recommendation: Store only equity curve endpoints per iteration; calculate visual curves from subset (every 10th timestamp)

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest + pytest-asyncio |
| Config file | pytest.ini (existing) |
| Quick run command | `pytest test/controllers/directional_trading/test_stress_tester.py -x` |
| Full suite command | `make test` |

### Phase Requirements -> Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| STRESS-01 | 30% crash simulation on OHLCV data | unit | `pytest test/controllers/directional_trading/test_stress_tester.py::test_crash_simulation -x` | Wave 0 |
| STRESS-02 | 2x/0.5x volatility scaling | unit | `pytest test/controllers/directional_trading/test_stress_tester.py::test_volatility_scaling -x` | Wave 0 |
| STRESS-03 | Monte Carlo 1000+ iterations | integration | `pytest test/controllers/directional_trading/test_monte_carlo.py::test_parallel_execution -x` | Wave 0 |
| STRESS-04 | Confidence intervals on metrics | unit | `pytest test/controllers/directional_trading/test_monte_carlo.py::test_confidence_intervals -x` | Wave 0 |
| STRESS-05 | Grid breakout scenario testing | integration | `pytest test/controllers/portfolio_management/test_grid_trading_v1.py::test_breakout_stress -x` | Wave 0 |

### Sampling Rate
- **Per task commit:** `pytest test/controllers/directional_trading/test_stress_tester.py -x --tb=short`
- **Per wave merge:** `make test`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `test/controllers/directional_trading/test_stress_tester.py` - crash/volatility simulation tests
- [ ] `test/controllers/directional_trading/test_monte_carlo.py` - Monte Carlo parallel execution tests
- [ ] `test/controllers/portfolio_management/test_stress_test_report.py` - HTML report generation tests
- [ ] Update `test/controllers/portfolio_management/test_grid_trading_v1.py` - add breakout stress scenarios

## Sources

### Primary (HIGH confidence)
- Hummingbot codebase: BacktestingEngineBase, GridExecutorSimulator, WalkForwardValidator patterns
- [NumPy Parallel Random Generation](https://numpy.org/doc/stable/reference/random/parallel.html) - SeedSequence for reproducible parallel RNG
- [Plotly Continuous Error Bars](https://plotly.com/python/continuous-error-bars/) - fill='toself' technique for confidence bands
- [Multiprocessing Pool](https://docs.python.org/3/library/multiprocessing.html) - Standard library parallel execution

### Secondary (MEDIUM confidence)
- [Monte Carlo Simulations in Trading](https://quantproof.io/blog/monte-carlo-simulations-trading-strategy-validation) - Trade shuffling methodology
- [QuantifiedStrategies Monte Carlo Guide](https://www.quantifiedstrategies.com/how-to-do-a-monte-carlo-simulation-using-python/) - Iteration count recommendations
- [Parallel Monte Carlo using Python and NumPy](https://www.dmcdougall.co.uk/parallel-monte-carlo-using-python-and-numpy) - Multiprocessing patterns

### Tertiary (LOW confidence)
- [PythonForFinance Multi-threading](https://www.pythonforfinance.net/2019/04/19/multi-threading-trading-strategy-back-tests-and-monte-carlo-simulations-in-python/) - Performance benchmarks (older article)

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH - All libraries already in project; numpy/multiprocessing well-documented
- Architecture: HIGH - Follows existing WalkForwardValidator, optimization_report patterns
- Pitfalls: HIGH - NumPy parallel RNG pitfalls well-documented; existing codebase avoids them
- Monte Carlo methodology: HIGH - Trade shuffling is established technique with clear implementation

**Research date:** 2026-03-16
**Valid until:** 2026-04-16 (stable domain, 30 days reasonable)
