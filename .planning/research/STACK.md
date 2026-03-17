# Stack Research: v1.3 Strategy Optimization & Testnet Validation

**Domain:** Crypto trading strategy optimization and continuous monitoring
**Researched:** 2026-03-17
**Confidence:** HIGH

## Context: Existing Stack (DO NOT ADD)

The following are already validated and in use. This research focuses ONLY on additions needed for v1.3 features.

**Already in place:**
- Python 3.10+, pandas-ta, SQLAlchemy, Hummingbot framework
- Optuna TPE for walk-forward optimization (`WalkForwardOptimizer`)
- Quantstats for tearsheet reports
- Parquet caching via `BacktestingDataProvider`
- `StrategyComparator` with `NormalizedBacktestResult` for cross-strategy comparison
- `ShadowPnLCalculator` with triple-barrier exit simulation
- `PersistentDrawdownMonitor` with file-based halt state
- `BacktestingEngineBase` with `GridExecutorSimulator`, `PositionExecutorSimulator`

## v1.3 Feature Requirements

| Feature | What's Needed | Stack Impact |
|---------|---------------|--------------|
| Per-pair optimal timeframe selection | Sharpe-based ranking across 5m/15m/1h | **No new deps** - extend existing `WalkForwardOptimizer` |
| Strategy comparison (directional vs grid vs funding) | Already implemented in `StrategyComparator` | **No new deps** - use existing |
| Multi-strategy portfolio allocation | Optimal capital allocation across strategies | **Consider: PyPortfolioOpt** |
| Continuous testnet monitoring | Health checks, metrics, alerts | **Consider: prometheus_client** |

## Recommended Stack Additions

### For Multi-Strategy Portfolio Allocation (OPTIONAL)

| Library | Version | Purpose | Why Recommended |
|---------|---------|---------|-----------------|
| PyPortfolioOpt | 1.5.5+ | Mean-variance optimization, HRP, Black-Litterman | Extends Optuna's per-strategy optimization to portfolio-level allocation. Modular design integrates with existing infrastructure. |

**Rationale:** While Optuna optimizes individual strategy parameters, PyPortfolioOpt handles capital allocation across multiple strategies using risk-adjusted metrics. It supports:
- Hierarchical Risk Parity (HRP) for uncorrelated strategy portfolios
- Max Sharpe allocation for correlated strategies
- Discrete allocation to convert percentages to actionable positions

**Integration point:** After `StrategyComparator.compare()` returns `NormalizedBacktestResult` list, use equity curves to compute covariance matrix and optimize allocation weights.

**Alternative considered:** Manual equal-weight allocation (simpler but suboptimal for risk management).

**When to add:** Only if portfolio has 3+ strategies with different risk profiles. For 1-2 strategies, equal weighting is sufficient.

### For Continuous Testnet Monitoring (OPTIONAL)

| Library | Version | Purpose | Why Recommended |
|---------|---------|---------|-----------------|
| prometheus_client | 0.24.1 | Metrics exposition for Grafana/Prometheus | Industry standard for trading bot monitoring. Freqtrade uses same stack. |

**Rationale:** Current `PersistentDrawdownMonitor` handles halt logic but lacks continuous metrics exposition. Prometheus enables:
- Real-time P&L tracking
- Trade frequency monitoring
- Latency percentiles (p50, p95, p99)
- Custom alerts via Grafana

**Integration point:** Expose `/metrics` endpoint from Hummingbot process. Key metrics:
```python
from prometheus_client import Counter, Gauge, Histogram

trades_total = Counter('hbot_trades_total', 'Total trades', ['strategy', 'symbol', 'side'])
pnl_quote = Gauge('hbot_pnl_quote', 'Current P&L in quote', ['strategy'])
order_latency = Histogram('hbot_order_latency_seconds', 'Order execution latency')
drawdown_pct = Gauge('hbot_drawdown_pct', 'Current drawdown percentage')
```

**Alternative considered:** File-based logging (already exists) - but lacks real-time dashboards.

**When to add:** Only for production testnet monitoring. Development/backtesting does not need this overhead.

## What NOT to Add

| Avoid | Why | Use Instead |
|-------|-----|-------------|
| VectorBT | Duplicates existing backtesting infrastructure; steep learning curve for team | Existing `BacktestingEngineBase` |
| bt (portfolio framework) | Designed for portfolio rebalancing, not strategy switching; overkill for regime-based allocation | Existing `StrategyComparator` + manual allocation |
| Backtrader | Event-driven like Hummingbot already is; no benefit | Existing Hummingbot V2 framework |
| QuantConnect LEAN | Cloud-focused, separate ecosystem | Existing local infrastructure |
| New Optuna version | Current version sufficient; upgrade path unclear | Keep existing Optuna |

## Per-Pair Timeframe Optimization: No New Dependencies

The existing stack fully supports this feature:

```python
# Pseudo-code using existing infrastructure
from controllers.directional_trading.validation.optimizer import WalkForwardOptimizer

async def find_optimal_timeframe(symbol: str, configs_by_tf: dict) -> str:
    """Find timeframe with best Sharpe for a given symbol."""
    results = {}
    for timeframe, config in configs_by_tf.items():
        # Use existing WalkForwardOptimizer
        optimizer = WalkForwardOptimizer(storage_path=":memory:")
        result = await optimizer.optimize(
            base_config=config,
            param_ranges={},  # No param search, just validate
            regime="trending",
            data_end=end_timestamp,
        )
        # Sharpe comes from backtest metrics
        results[timeframe] = result.best_oos_pf  # or calculate Sharpe

    return max(results, key=results.get)
```

**Key insight:** Timeframe selection is parameter optimization where the "parameter" is the candle interval. The existing `WalkForwardOptimizer` handles this without modification.

## Strategy Comparison: No New Dependencies

Already implemented in `controllers/portfolio_management/comparison_report.py`:

```python
from controllers.portfolio_management.comparison_report import (
    StrategyComparator,
    NormalizedBacktestResult,
    generate_comparison_report,
)

comparator = StrategyComparator(start=start_ts, end=end_ts)
results: List[NormalizedBacktestResult] = await comparator.compare([
    regime_flex_config,
    grid_config,
    funding_rate_config,
])
generate_comparison_report(results, Path("./comparison.html"))
```

The `NormalizedBacktestResult` dataclass provides standardized metrics across all strategy types:
- `net_pnl_quote`, `net_pnl_pct`
- `sharpe_ratio`, `max_drawdown_pct`
- `win_rate`, `profit_factor`
- `trending_pnl_pct`, `ranging_pnl_pct` (regime breakdown)

## Installation (If Adding Optional Dependencies)

```bash
# Multi-strategy portfolio allocation (optional)
pip install pyportfolioopt>=1.5.5

# Continuous testnet monitoring (optional)
pip install prometheus_client>=0.24.0
```

## Version Compatibility

| Package | Compatible With | Notes |
|---------|-----------------|-------|
| PyPortfolioOpt 1.5.5+ | pandas 2.x, numpy 2.x | Already in setup.py |
| prometheus_client 0.24.x | Python 3.9+ | No conflicts with existing stack |
| Optuna (existing) | SQLite storage | Already integrated |

## Stack Decision Summary

| v1.3 Feature | New Dependencies | Rationale |
|--------------|------------------|-----------|
| Per-pair timeframe optimization | **None** | Extend existing `WalkForwardOptimizer` |
| Strategy comparison | **None** | Already implemented in `StrategyComparator` |
| Multi-strategy allocation | **PyPortfolioOpt (optional)** | Only if 3+ strategies; otherwise equal-weight |
| Testnet monitoring | **prometheus_client (optional)** | Only for production deployment; dev can use logs |

**Recommendation:** Implement v1.3 with NO new dependencies first. Add PyPortfolioOpt and prometheus_client only when the simpler approach proves insufficient.

## Sources

- [Optuna 4.8.0 documentation](https://optuna.readthedocs.io/) - Verified current version
- [PyPortfolioOpt GitHub](https://github.com/PyPortfolio/PyPortfolioOpt) - Portfolio optimization patterns
- [prometheus_client PyPI](https://pypi.org/project/prometheus-client/) - Version 0.24.1 (Jan 2026)
- [VectorBT comparison](https://medium.com/@trading.dude/battle-tested-backtesters-comparing-vectorbt-zipline-and-backtrader-for-financial-strategy-dee33d33a9e0) - Why not to add
- [Freqtrade Grafana dashboard](https://github.com/thraizz/freqtrade-dashboard) - Prometheus pattern for trading bots
- [Multi-timeframe backtesting patterns](https://kernc.github.io/backtesting.py/doc/examples/Multiple%20Time%20Frames.html) - Standard approach
- Existing codebase: `controllers/directional_trading/validation/optimizer.py`, `controllers/portfolio_management/comparison_report.py`

---

## Historical Stack Research

### v1.2 Stack (2026-03-16)

**Finding:** Zero new dependencies needed for shadow mode and live deployment.

| Existing Technology | Purpose | Status |
|---------------------|---------|--------|
| Hummingbot | Paper trade, connectors, event system | Already installed |
| SQLAlchemy | Trade logging to SQLite | Already installed |
| commlib-py | MQTT notifications | Already installed |

### v1.1 Stack (Previously Researched)

| Technology | Version | Purpose |
|------------|---------|---------|
| joblib | >=1.5.3 | Parallel execution |
| pyarrow | >=23.0.1 | Parquet storage |
| plotly | >=6.5.2 | Visualization |
| quantstats | >=0.0.81 | Performance metrics |

---
*Stack research for: v1.3 Strategy Optimization & Testnet Validation*
*Key finding: Zero new dependencies required for core features; optional additions for monitoring and allocation*
*Researched: 2026-03-17*
