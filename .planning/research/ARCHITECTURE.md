# Architecture Research: Profitable Crypto Trading Strategies

**Domain:** Crypto algorithmic trading systems
**Researched:** 2026-03-11
**Confidence:** HIGH (based on 2025-2026 research, academic papers, and industry best practices)

## Executive Summary

Profitable crypto trading systems in 2025-2026 are characterized by **regime-adaptive architectures** that switch between complementary strategy modes, **multi-timeframe confirmation** to reduce false signals, **robust risk management** with dynamic position sizing, and **portfolio-level diversification** across uncorrelated strategies. The single most critical finding: **no single strategy dominates all market conditions**. Systems that adapt to market regimes (trending vs ranging) significantly outperform static approaches.

Modern profitable architectures combine:
1. **Regime detection** (ADX, volatility measures, or ML-based classification)
2. **Strategy multiplexing** (trend-following + mean-reversion + grid/DCA)
3. **Multi-timeframe validation** (higher timeframes confirm lower timeframe signals)
4. **Dynamic risk management** (volatility-based position sizing, triple barrier exits)
5. **Execution optimization** (TWAP for large orders, low-latency infrastructure)

---

## v1.3 Strategy Optimization & Testnet Validation Architecture

**Updated:** 2026-03-17
**Focus:** Per-pair timeframe optimization, cross-strategy comparison, continuous testnet monitoring
**Confidence:** HIGH (based on existing codebase analysis)

### v1.3 Integration Summary

v1.3 adds three capabilities to the existing architecture: **per-pair timeframe optimization**, **cross-strategy backtesting comparison**, and **continuous testnet monitoring**. These features integrate naturally with existing components:

1. **Per-pair timeframe selection** extends RegimeFlexV1ControllerConfig with a per-symbol timeframe override mechanism, using the existing WalkForwardOptimizer to find optimal timeframes per trading pair.

2. **Cross-strategy comparison** leverages the existing StrategyComparator and NormalizedBacktestResult framework, extending it to support different strategy types (grid, funding rate) at different timeframes.

3. **Continuous testnet monitoring** builds on ShadowModeOrchestrator and ValidationResult, adding a persistent runner that collects metrics and auto-generates reports.

All new features are **additive** - no changes to core Hummingbot framework required.

### Existing Architecture Overview (v1.2)

```
+------------------------------------------------------------------+
|                     StrategyV2Base                                |
|  (Main orchestrator - manages controllers, executors, actions)    |
+------------------+------------------------+----------------------+
                   |                        |
                   v                        v
+------------------+-------+    +-----------+----------------------+
|  MarketDataProvider      |    |  ShadowModeOrchestrator          |
|  - Candle feeds          |    |  - Intercepts CreateExecutorAction|
|  - Price data            |    |  - Logs signals in shadow mode    |
+----------+---------------+    +-------------+--------------------+
           |                                  |
           v                                  v
+----------+---------------+    +-------------+--------------------+
| Controllers              |    | Executors                        |
| - RegimeFlexV1           |    | - PositionExecutor               |
| - GridTradingV1          |    | - GridExecutor                   |
| - FundingRateV1          |    | - DCAExecutor                    |
+----------+---------------+    +-------------+--------------------+
           |                                  |
           v                                  v
+----------+---------------+    +-------------+--------------------+
| Backtesting Layer        |    | Validation Layer                 |
| - BacktestingEngineBase  |    | - WalkForwardValidator           |
| - StrategyComparator     |    | - WalkForwardOptimizer           |
| - NormalizedBacktestResult|   | - ValidationResult               |
+--------------------------+    +----------------------------------+
```

### Current Component Responsibilities (v1.2 State)

| Component | Responsibility | File Location |
|-----------|----------------|---------------|
| RegimeFlexV1ControllerConfig | Strategy configuration with fixed interval | `controllers/directional_trading/regime_flex_v1.py` |
| StrategyComparator | Runs multiple strategies on same data, normalizes results | `controllers/portfolio_management/comparison_report.py` |
| WalkForwardOptimizer | Optuna TPE search with WFE validation | `controllers/directional_trading/validation/optimizer.py` |
| WalkForwardValidator | Rolling window backtesting for robustness | `controllers/directional_trading/validation/walk_forward.py` |
| ShadowModeOrchestrator | Intercepts execution for signal logging | `controllers/portfolio_management/shadow_mode_orchestrator.py` |
| ValidationResult | PASS/FAIL validation with recommendations | `controllers/portfolio_management/validation_result.py` |

### v1.3 New Component Overview

```
v1.3 New/Modified Components:

+----------------------------------+
|  NEW: TimeframeOptimizer         |  <-- Find optimal TF per pair
|  - optimize_timeframe()          |
|  - Uses WalkForwardOptimizer     |
+----------------------------------+
                 |
                 v
+----------------------------------+
|  MODIFIED: RegimeFlexV1Config    |  <-- Per-pair TF overrides
|  - per_pair_timeframes: Dict     |
|  - get_interval_for_pair()       |
+----------------------------------+
                 |
+----------------------------------+
|  EXTENDED: StrategyComparator    |  <-- Grid + FundingRate comparison
|  - compare_at_timeframe()        |
|  - Multi-strategy results        |
+----------------------------------+
                 |
+----------------------------------+
|  NEW: TestnetRunner              |  <-- Continuous monitoring
|  - run_continuous()              |
|  - MetricsCollector              |
|  - AutoReporter                  |
+----------------------------------+
```

### Feature 1: Per-Pair Timeframe Optimization

#### Integration Point: RegimeFlexV1ControllerConfig

The existing `RegimeFlexV1ControllerConfig` has a single `interval` field. v1.3 adds per-pair override support.

**Current Configuration:**
```python
class RegimeFlexV1ControllerConfig(DirectionalTradingControllerConfigBase):
    interval: str = Field(default="5m", description="Entry timeframe")
    # ... all pairs use same interval
```

**v1.3 Configuration Extension:**
```python
class RegimeFlexV1ControllerConfig(DirectionalTradingControllerConfigBase):
    interval: str = Field(default="5m", description="Default entry timeframe")

    per_pair_intervals: Dict[str, str] = Field(
        default_factory=dict,
        description="Per-pair timeframe overrides: {'LINK-USDT': '15m', 'ADA-USDT': '1h'}"
    )

    def get_effective_interval(self, trading_pair: str) -> str:
        """Return timeframe for specific pair, with fallback to default."""
        return self.per_pair_intervals.get(trading_pair, self.interval)
```

#### New Component: TimeframeOptimizer

Uses existing `WalkForwardOptimizer` to find optimal timeframe per symbol.

```
+----------------------------------+
|  TimeframeOptimizer              |
+----------------------------------+
|  Inputs:                         |
|  - base_config: RegimeFlexV1Config|
|  - trading_pairs: List[str]      |
|  - candidate_timeframes: List[str]|
|                                  |
|  Process:                        |
|  - For each (pair, timeframe):   |
|    - Run WalkForwardValidator    |
|    - Compute Sharpe ratio        |
|    - Select best per pair        |
|                                  |
|  Output:                         |
|  - Dict[pair, optimal_timeframe] |
+----------------------------------+
```

**Data Flow:**

```
Trading Pairs: [LINK-USDT, ADA-USDT, DOT-USDT, XRP-USDT, DOGE-USDT]
Candidate Timeframes: [5m, 15m, 1h]

                  For Each Pair
                       |
                       v
          +------------------------+
          | BacktestingEngineBase  |
          |  - run_backtesting()   |
          |  - at each timeframe   |
          +------------------------+
                       |
                       v
          +------------------------+
          | WalkForwardValidator   |
          |  - validate()          |
          |  - compute degradation |
          +------------------------+
                       |
                       v
          +------------------------+
          | Sharpe Comparison      |
          |  - Select highest      |
          |  - Record result       |
          +------------------------+
                       |
                       v
          +------------------------+
          | TimeframeSelectionResult|
          |  pair: str             |
          |  optimal_timeframe: str|
          |  sharpe_ratio: float   |
          |  degradation_pct: float|
          +------------------------+
```

#### Integration with Candles Config

RegimeFlexV1Controller builds candles config in `__init__`. This needs to use `get_effective_interval()`:

```python
# In RegimeFlexV1Controller.__init__
if len(self.config.candles_config) == 0:
    effective_interval = self.config.get_effective_interval(config.trading_pair)
    self.config.candles_config = [
        CandlesConfig(
            connector=config.candles_connector,
            trading_pair=config.candles_trading_pair,
            interval=effective_interval,  # Use per-pair interval
            max_records=self.max_records
        ),
    ]
```

### Feature 2: Cross-Strategy Backtesting Comparison

#### Integration Point: StrategyComparator

The existing `StrategyComparator` already supports multiple strategy types via `_detect_strategy_type()`. v1.3 extends it to run grid and funding rate strategies at different timeframes.

**Current Capabilities:**
- Runs BacktestingEngineBase for each config
- Normalizes results to NormalizedBacktestResult
- Detects strategy type from config (directional, grid, funding_rate)
- Generates HTML comparison reports

**v1.3 Extensions:**

```python
class StrategyComparator:
    async def compare_at_timeframes(
        self,
        configs: List[ControllerConfigBase],
        timeframes: List[str],
    ) -> Dict[str, List[NormalizedBacktestResult]]:
        """Run comparison across multiple timeframes.

        Returns:
            Dict mapping timeframe to list of results per strategy
        """
        results = {}
        for timeframe in timeframes:
            tf_configs = [self._with_timeframe(c, timeframe) for c in configs]
            results[timeframe] = await self.compare(tf_configs)
        return results
```

#### GridTradingV1 Backtesting Integration

GridTradingV1 already uses `GridExecutorSimulator` via BacktestingEngineBase. The integration is straightforward:

```
GridTradingV1Config
       |
       v
BacktestingEngineBase.run_backtesting()
       |
       v
GridExecutorSimulator.simulate()
       |
       v
NormalizedBacktestResult
```

**Key Fields to Compare:**
| Metric | Directional | Grid | Funding Rate |
|--------|-------------|------|--------------|
| net_pnl_pct | YES | YES | YES |
| sharpe_ratio | YES | YES | YES |
| max_drawdown_pct | YES | YES | YES |
| total_trades | YES | YES (orders) | YES (funding cycles) |
| win_rate | YES | YES (profitable grids) | YES (profitable arb) |

#### FundingRateV1 Backtesting

FundingRateV1 requires a custom simulator that models:
1. Entry 30-60 minutes before funding
2. Spot hedge execution
3. Funding payment receipt
4. Exit after funding

**New Component:**
```
+----------------------------------+
|  FundingRateExecutorSimulator    |
+----------------------------------+
|  simulate(df, config, trade_cost)|
|                                  |
|  Models:                         |
|  - Funding rate schedule (8h)    |
|  - Entry window detection        |
|  - Hedge slippage                |
|  - Funding payment calculation   |
|  - Exit timing                   |
+----------------------------------+
```

This integrates with BacktestingEngineBase by extending the executor type dispatch:

```python
# In BacktestingEngineBase.simulate_executor()
if isinstance(config, FundingRateExecutorConfig):
    return self.funding_rate_simulator.simulate(df, config, trade_cost)
```

### Feature 3: Continuous Testnet Monitoring

#### Integration Point: ShadowModeOrchestrator + ValidationResult

v1.3 adds continuous monitoring by building on existing components.

**Existing Flow (v1.2):**
```
Controller -> ShadowModeOrchestrator -> ShadowSignalRecorder -> Database
                                                                    |
                                                                    v
                                                            ShadowPnLCalculator
                                                                    |
                                                                    v
                                                            ValidationResult
```

**v1.3 Extended Flow:**
```
Controller -> ShadowModeOrchestrator -> ShadowSignalRecorder -> Database
                                                                    |
                                                                    v
                                    +-------------------------------+
                                    |  NEW: TestnetRunner            |
                                    |  - Runs continuously          |
                                    |  - Collects metrics hourly    |
                                    |  - Generates daily reports    |
                                    +-------------------------------+
                                                |
                                    +-----------+-----------+
                                    |                       |
                                    v                       v
                        +-----------------+     +-----------------+
                        | MetricsCollector|     | AutoReporter    |
                        | - PnL tracking  |     | - Daily HTML    |
                        | - Win rate      |     | - Alerts        |
                        | - Drawdown      |     | - Recommendations|
                        +-----------------+     +-----------------+
```

#### New Component: TestnetRunner

```python
@dataclass
class TestnetRunnerConfig:
    """Configuration for continuous testnet monitoring."""

    controller_configs: List[ControllerConfigBase]
    metrics_interval_seconds: int = 3600  # Hourly metrics collection
    report_interval_seconds: int = 86400  # Daily reports
    alert_thresholds: Dict[str, float] = field(default_factory=lambda: {
        "max_drawdown": 0.15,  # Alert at 15% drawdown
        "min_sharpe": 0.5,     # Alert if Sharpe drops below 0.5
    })


class TestnetRunner:
    """Continuous testnet monitoring with auto-reporting."""

    def __init__(
        self,
        config: TestnetRunnerConfig,
        shadow_orchestrator: ShadowModeOrchestrator,
        pnl_calculator: ShadowPnLCalculator,
    ):
        self.config = config
        self.orchestrator = shadow_orchestrator
        self.pnl_calculator = pnl_calculator
        self.metrics_collector = MetricsCollector()
        self.auto_reporter = AutoReporter()

    async def run_continuous(self):
        """Main loop for continuous monitoring."""
        while True:
            await self._collect_metrics()
            await self._check_alerts()
            await self._maybe_generate_report()
            await asyncio.sleep(self.config.metrics_interval_seconds)
```

#### MetricsCollector Integration

Leverages existing ValidationCheckpoint but aggregates over time:

```python
class MetricsCollector:
    """Collects and aggregates testnet metrics over time."""

    def collect_snapshot(self, signals: List[ShadowSignal]) -> MetricsSnapshot:
        """Compute current metrics snapshot."""
        # Uses existing ValidationCheckpoint logic
        checkpoint = ValidationCheckpoint.from_signals(signals)
        return MetricsSnapshot(
            timestamp=int(time.time() * 1000),
            sharpe_ratio=checkpoint.metrics.get("sharpe_ratio", 0.0),
            win_rate=checkpoint.metrics.get("win_rate", 0.0),
            max_drawdown=checkpoint.metrics.get("max_drawdown", 0.0),
            trade_count=checkpoint.trade_count,
            pnl_quote=checkpoint.metrics.get("total_pnl", 0.0),
        )
```

#### AutoReporter Integration

Extends existing report generation with scheduled execution:

```python
class AutoReporter:
    """Auto-generates reports on schedule."""

    def __init__(self, output_dir: Path):
        self.output_dir = output_dir
        self.last_report_time = 0

    def generate_daily_report(
        self,
        metrics_history: List[MetricsSnapshot],
        validation_result: ValidationResult,
    ) -> Path:
        """Generate daily HTML report using existing TearsheetReport patterns."""
        # Builds on existing report generation from v1.1
        report_path = self.output_dir / f"testnet_report_{date.today().isoformat()}.html"

        # Use quantstats for metrics visualization
        # Use existing validation_result.to_json() for structured data

        return report_path
```

### New vs Modified Components (v1.3)

#### New Files to Create

| File | Purpose | Dependencies |
|------|---------|--------------|
| `controllers/directional_trading/validation/timeframe_optimizer.py` | Per-pair timeframe selection | WalkForwardValidator, BacktestingEngineBase |
| `hummingbot/strategy_v2/backtesting/executors_simulator/funding_rate_simulator.py` | Funding rate backtesting | ExecutorSimulatorBase |
| `controllers/portfolio_management/testnet_runner.py` | Continuous monitoring | ShadowModeOrchestrator, ValidationResult |
| `controllers/portfolio_management/metrics_collector.py` | Metrics aggregation | ValidationCheckpoint |
| `controllers/portfolio_management/auto_reporter.py` | Scheduled reports | TearsheetReport patterns |

#### Files to Modify

| File | Modification | Risk |
|------|--------------|------|
| `controllers/directional_trading/regime_flex_v1.py` | Add per_pair_intervals field, get_effective_interval() method | LOW - additive |
| `controllers/portfolio_management/comparison_report.py` | Add compare_at_timeframes() method | LOW - additive |
| `hummingbot/strategy_v2/backtesting/backtesting_engine_base.py` | Add funding_rate_simulator dispatch | LOW - additive |

### Data Flow Changes (v1.3)

#### Per-Pair Timeframe Selection Flow

```
1. User Request: "Optimize timeframes for all pairs"
           |
           v
2. TimeframeOptimizer
   - For each pair in [LINK-USDT, ADA-USDT, DOT-USDT, XRP-USDT, DOGE-USDT]:
     - For each timeframe in [5m, 15m, 1h]:
           |
           v
3. BacktestingEngineBase.run_backtesting()
   - Returns: {executors, results, processed_data}
           |
           v
4. WalkForwardValidator.validate()
   - Returns: WalkForwardResult with degradation_pct
           |
           v
5. Select Best Timeframe per Pair
   - Criteria: Highest Sharpe with degradation < 15%
           |
           v
6. Output: Dict[pair, optimal_timeframe]
   {"LINK-USDT": "15m", "ADA-USDT": "1h", "DOT-USDT": "5m", ...}
           |
           v
7. Update RegimeFlexV1Config.per_pair_intervals
```

#### Cross-Strategy Comparison Flow

```
1. User Request: "Compare strategies at different timeframes"
           |
           v
2. StrategyComparator.compare_at_timeframes()
   - configs: [RegimeFlexV1Config, GridTradingV1Config, FundingRateV1Config]
   - timeframes: [5m, 15m, 1h]
           |
           v
3. For each (config, timeframe):
   - BacktestingEngineBase.run_backtesting()
   - Dispatch to appropriate simulator:
     - PositionExecutorSimulator (directional)
     - GridExecutorSimulator (grid)
     - FundingRateExecutorSimulator (funding rate) [NEW]
           |
           v
4. Normalize all results to NormalizedBacktestResult
           |
           v
5. Generate comparison report (HTML)
   - Per-timeframe tables
   - Regime breakdown
   - Best strategy per timeframe recommendation
```

#### Continuous Testnet Monitoring Flow

```
1. TestnetRunner.run_continuous() starts
           |
           +---> Every metrics_interval (1 hour):
           |           |
           |           v
           |     MetricsCollector.collect_snapshot()
           |           |
           |           v
           |     Check alert_thresholds
           |           |
           |           v
           |     Store metrics in memory/database
           |
           +---> Every report_interval (24 hours):
                       |
                       v
                 AutoReporter.generate_daily_report()
                       |
                       v
                 ValidationResult.from_checkpoint()
                       |
                       v
                 HTML report saved to output_dir
```

### Build Order Recommendation (v1.3)

Based on dependencies, build in this order:

#### Phase 1: Per-Pair Timeframe (Foundation)
1. **Modify RegimeFlexV1ControllerConfig** - Add per_pair_intervals field and get_effective_interval() method
2. **TimeframeOptimizer** - Use existing WalkForwardValidator to find optimal timeframes
3. **Integration test** - Verify per-pair intervals work in backtesting

#### Phase 2: Cross-Strategy Comparison (Depends on Phase 1)
4. **FundingRateExecutorSimulator** - Enable funding rate backtesting
5. **StrategyComparator.compare_at_timeframes()** - Multi-timeframe comparison
6. **Comparison report updates** - Add timeframe breakdown to HTML

#### Phase 3: Continuous Testnet Monitoring (Depends on Phase 1, 2)
7. **MetricsCollector** - Aggregate metrics over time
8. **AutoReporter** - Scheduled report generation
9. **TestnetRunner** - Continuous monitoring loop
10. **CLI integration** - Command to start continuous monitoring

### Anti-Patterns to Avoid (v1.3)

#### Anti-Pattern 1: Hardcoding Timeframe Selection

**What people do:** Hardcode "15m is best for LINK, 1h is best for ADA"

**Why it's wrong:** Market conditions change; what worked historically may not work now

**Do this instead:** Use walk-forward validation to objectively select timeframes, re-run periodically (monthly)

#### Anti-Pattern 2: Comparing Incompatible Metrics

**What people do:** Compare grid strategy "total orders" with directional "total trades"

**Why it's wrong:** Different strategy types have different success criteria

**Do this instead:** Normalize to common metrics (net_pnl_pct, sharpe_ratio, max_drawdown) before comparison

#### Anti-Pattern 3: Continuous Runner Without Alerting

**What people do:** Run testnet monitoring but only check reports manually

**Why it's wrong:** Issues go unnoticed; defeats purpose of continuous monitoring

**Do this instead:** Implement alert thresholds with notifications (log warnings at minimum)

### Scaling Considerations (v1.3)

| Scale | Architecture Adjustments |
|-------|--------------------------|
| 5 pairs, 3 timeframes | Current design sufficient, sequential backtesting OK |
| 20 pairs, 5 timeframes | Consider asyncio.gather for parallel backtesting |
| Continuous monitoring | Background process with scheduled reports |

#### Scaling Priorities

1. **First bottleneck:** Timeframe optimization compute time
   - Mitigation: Parallel backtesting with asyncio, limit timeframe candidates

2. **Second bottleneck:** Metrics collection frequency vs database writes
   - Mitigation: Batch writes, use in-memory aggregation, hourly persistence

### Integration Points Summary (v1.3)

#### Internal Boundaries

| Boundary | Communication | Notes |
|----------|---------------|-------|
| TimeframeOptimizer -> WalkForwardValidator | Direct method calls | Same pattern as WalkForwardOptimizer |
| StrategyComparator -> BacktestingEngineBase | Async backtest calls | Existing pattern |
| TestnetRunner -> ShadowModeOrchestrator | Wraps orchestrator | v1.2 pattern |
| MetricsCollector -> ValidationCheckpoint | Uses existing calculation | Reuses v1.2 logic |

#### External Services

| Service | Integration Pattern | Notes |
|---------|---------------------|-------|
| Binance Testnet | Existing connector | No changes needed |
| SQLite | Existing MarketsRecorder | Add metrics_history table |
| Filesystem | Report output | Use existing .planning/reports/ pattern |

---

## v1.2 Shadow Mode & Live Deployment Architecture

**Updated:** 2026-03-16
**Focus:** Integration of shadow mode (paper trading on live data) and live deployment with existing Hummingbot V2 framework
**Confidence:** HIGH (based on Hummingbot codebase analysis)

### Existing Architecture Overview

```
+------------------------------------------------------------------+
|                     StrategyV2Base                                |
|  (Main orchestrator - manages controllers, executors, actions)    |
+------------------+------------------------+----------------------+
                   |                        |
                   v                        v
+------------------+-------+    +-----------+----------------------+
|  MarketDataProvider      |    |  ExecutorOrchestrator            |
|  - Candle feeds          |    |  - Creates/stops executors       |
|  - Price data            |    |  - Performance tracking          |
|  - Order books           |    |  - Position management           |
+----------+---------------+    +-------------+--------------------+
           |                                  |
           v                                  v
+----------+---------------+    +-------------+--------------------+
| Controllers              |    | Executors                        |
| - DirectionalTrading     |    | - PositionExecutor               |
| - MarketMaking           |    | - GridExecutor                   |
| - PortfolioManager       |    | - DCAExecutor                    |
| - RegimeFlexV1           |    | - TWAPExecutor                   |
+----------+---------------+    +-------------+--------------------+
           |                                  |
           v                                  v
+----------+---------------+    +-------------+--------------------+
| actions_queue            |    | Connectors                       |
| (ExecutorActions)        |    | - binance_perpetual (live)       |
|                          |    | - PaperTradeExchange (simulated) |
+--------------------------+    +----------------------------------+
                                              |
                                              v
                                +-------------+--------------------+
                                | MarketsRecorder                  |
                                | - SQLite database                |
                                | - Order/trade logging            |
                                | - Executor persistence           |
                                +----------------------------------+
```

### Component Responsibilities (Current State)

| Component | Responsibility | Current Implementation |
|-----------|----------------|------------------------|
| StrategyV2Base | Orchestrates all strategy components | `hummingbot/strategy/strategy_v2_base.py` |
| MarketDataProvider | Provides market data to controllers | `hummingbot/data_feed/market_data_provider.py` |
| ExecutorOrchestrator | Manages executor lifecycle | `hummingbot/strategy_v2/executors/executor_orchestrator.py` |
| ControllerBase | Strategy logic and signal generation | `hummingbot/strategy_v2/controllers/controller_base.py` |
| ExecutorBase | Order execution and position management | `hummingbot/strategy_v2/executors/executor_base.py` |
| ConnectorBase | Exchange API interactions | `hummingbot/connector/connector_base.pyx` |
| PaperTradeExchange | Simulated order execution | `hummingbot/connector/exchange/paper_trade/paper_trade_exchange.pyx` |
| MarketsRecorder | Database persistence | `hummingbot/connector/markets_recorder.py` |

### Shadow Mode Architecture

#### What Shadow Mode Needs

Shadow mode runs the complete signal generation pipeline on live market data but does NOT execute real orders. Instead, it:
1. Logs all would-be trades with timestamps and prices
2. Simulates fills at market prices
3. Tracks theoretical P&L
4. Validates signals against live market conditions

#### Integration Pattern: ExecutorOrchestrator Wrapper

The cleanest integration point is wrapping `ExecutorOrchestrator.create_executor()`:

```
+------------------------------------------------------------------+
|                   ShadowModeOrchestrator                          |
|  (Wraps ExecutorOrchestrator)                                     |
+------------------------------------------------------------------+
|  mode: "shadow" | "live"                                          |
|                                                                   |
|  if mode == "shadow":                                             |
|    - Intercept CreateExecutorAction                               |
|    - Log signal details to shadow_signals table                   |
|    - Create simulated executor (no real orders)                   |
|    - Track theoretical P&L using live prices                      |
|  else:                                                            |
|    - Pass through to real ExecutorOrchestrator                    |
+------------------------------------------------------------------+
```

#### New Components Required for Shadow Mode

| Component | Purpose | Location |
|-----------|---------|----------|
| ShadowModeOrchestrator | Wraps ExecutorOrchestrator, intercepts actions | `controllers/portfolio_management/shadow_orchestrator.py` |
| ShadowSignal (DB model) | Stores would-be trades | `hummingbot/model/shadow_signal.py` |
| ShadowExecutorSimulator | Simulates fills without real orders | `hummingbot/strategy_v2/executors/shadow_executor.py` |
| ShadowReporter | Generates shadow mode reports | `controllers/portfolio_management/shadow_report.py` |

#### Data Flow: Shadow Mode

```
Live Market Data
       |
       v
+------+------+
| Controller  |  (unchanged - generates signals)
+------+------+
       |
       v
ExecutorActions (CreateExecutorAction)
       |
       v
+------+------+
| ShadowMode  |  --> if mode == "shadow"
| Orchestrator|         |
+------+------+         v
       |         +------+------+
       |         | Log signal  |
       |         | to database |
       |         +------+------+
       |                |
       v                v
+------+------+  +------+------+
| Real       |  | Shadow      |
| Executor   |  | Executor    |
| (live mode)|  | (simulated) |
+-------------+  +-------------+
```

#### Shadow Mode Database Schema

```sql
-- New table for shadow signals
CREATE TABLE shadow_signals (
    id TEXT PRIMARY KEY,
    timestamp INTEGER NOT NULL,
    controller_id TEXT NOT NULL,
    connector_name TEXT NOT NULL,
    trading_pair TEXT NOT NULL,
    signal_type TEXT NOT NULL,  -- 'LONG', 'SHORT', 'CLOSE'

    -- Signal details
    entry_price DECIMAL,
    stop_loss DECIMAL,
    take_profit DECIMAL,
    position_size DECIMAL,

    -- Market conditions at signal time
    market_price DECIMAL NOT NULL,
    spread DECIMAL,
    volatility DECIMAL,

    -- Theoretical execution
    simulated_fill_price DECIMAL,
    simulated_fill_time INTEGER,
    slippage_estimate DECIMAL,

    -- Theoretical outcome (updated on close)
    theoretical_pnl DECIMAL,
    theoretical_pnl_pct DECIMAL,
    close_reason TEXT,
    close_timestamp INTEGER,

    -- Metadata
    strategy_config TEXT,  -- JSON snapshot of config at signal time

    FOREIGN KEY (controller_id) REFERENCES controllers(id)
);

CREATE INDEX idx_shadow_timestamp ON shadow_signals(timestamp);
CREATE INDEX idx_shadow_controller ON shadow_signals(controller_id);
```

### Live Deployment Architecture

#### What Changes for Live Deployment

Live deployment requires:
1. Swap testnet credentials for mainnet
2. Verify all risk controls are active
3. Enable real order execution
4. Enhanced monitoring and alerting

#### Deployment Mode Configuration

```yaml
# conf/controllers/portfolio_manager.yml
deployment_mode: "live"  # "testnet" | "shadow" | "live"

# Mode-specific overrides
modes:
  testnet:
    connector_name: "binance_perpetual_testnet"
    per_symbol_limit_quote: 500
    total_portfolio_limit: 5000

  shadow:
    connector_name: "binance_perpetual"  # Real prices, no execution
    log_signals: true
    simulate_fills: true

  live:
    connector_name: "binance_perpetual"
    per_symbol_limit_quote: 500  # Start conservative
    total_portfolio_limit: 5000
    require_drawdown_monitor: true
    require_position_limits: true
```

#### Connector Swap Pattern

```python
# In StrategyV2Base or deployment script

def get_connector_for_mode(mode: str, base_connector: str) -> str:
    """Return appropriate connector based on deployment mode."""
    if mode == "testnet":
        return f"{base_connector}_testnet"
    elif mode == "shadow":
        # Shadow mode uses real connector for prices
        # but ShadowModeOrchestrator blocks execution
        return base_connector
    else:  # live
        return base_connector
```

#### Pre-Deployment Checklist System

```
+------------------------------------------------------------------+
|                   DeploymentValidator                             |
+------------------------------------------------------------------+
|  validate_for_live() -> ValidationResult                          |
|    - check_risk_controls_active()                                 |
|    - check_position_limits_configured()                           |
|    - check_drawdown_monitor_enabled()                             |
|    - check_credentials_valid()                                    |
|    - check_balance_sufficient()                                   |
|    - check_shadow_mode_results() (if available)                   |
+------------------------------------------------------------------+
```

### Integration Points

#### Existing Files to Modify

| File | Modification | Risk |
|------|--------------|------|
| `hummingbot/strategy/strategy_v2_base.py` | Add deployment_mode config, inject orchestrator | LOW - additive change |
| `hummingbot/connector/markets_recorder.py` | Add shadow_signals table support | LOW - new table |
| `controllers/portfolio_management/portfolio_manager.py` | Add mode-aware initialization | LOW - config-driven |

#### New Files to Create

| File | Purpose |
|------|---------|
| `controllers/portfolio_management/shadow_orchestrator.py` | Shadow mode execution wrapper |
| `controllers/portfolio_management/shadow_report.py` | Shadow mode analysis reports |
| `controllers/portfolio_management/deployment_validator.py` | Pre-deployment checks |
| `hummingbot/model/shadow_signal.py` | SQLAlchemy model for shadow signals |
| `conf/controllers/deployment_modes.yml` | Mode-specific configuration |

#### Internal Boundaries

| Boundary | Communication | Notes |
|----------|---------------|-------|
| Controller -> ShadowOrchestrator | ExecutorActions via queue | Same interface as ExecutorOrchestrator |
| ShadowOrchestrator -> Database | SQLAlchemy Session | Uses existing MarketsRecorder pattern |
| ShadowOrchestrator -> SimulatedExecutor | Direct method calls | Lightweight simulation |
| DeploymentValidator -> Config | YAML file reads | Pre-startup validation |

### Architectural Patterns for v1.2

#### Pattern 1: Orchestrator Wrapper (Shadow Mode)

**What:** Wrap ExecutorOrchestrator with mode-aware behavior
**When to use:** Adding new execution modes without changing core logic
**Trade-offs:**
- Pro: Core executor code unchanged
- Pro: Easy to disable/enable shadow mode
- Con: Additional abstraction layer

**Example:**
```python
class ShadowModeOrchestrator:
    def __init__(self,
                 real_orchestrator: ExecutorOrchestrator,
                 mode: str,
                 signal_recorder: ShadowSignalRecorder):
        self._real_orchestrator = real_orchestrator
        self._mode = mode
        self._signal_recorder = signal_recorder

    def execute_action(self, action: ExecutorAction):
        if self._mode == "shadow" and isinstance(action, CreateExecutorAction):
            # Log signal, don't execute
            self._signal_recorder.record(action)
            # Create simulated executor for tracking
            self._create_shadow_executor(action)
        else:
            self._real_orchestrator.execute_action(action)
```

#### Pattern 2: Configuration-Driven Deployment

**What:** Single codebase, mode selected via configuration
**When to use:** Multiple deployment environments (testnet, shadow, live)
**Trade-offs:**
- Pro: One code path, different behaviors
- Pro: Easy environment switching
- Con: Must test all modes

**Example:**
```python
class PortfolioManagerConfig:
    deployment_mode: Literal["testnet", "shadow", "live"] = "testnet"

    def get_effective_connector(self) -> str:
        if self.deployment_mode == "testnet":
            return f"{self.connector_name}_testnet"
        return self.connector_name
```

#### Pattern 3: Pre-Deployment Validation

**What:** Mandatory checks before live trading starts
**When to use:** Live deployment with real capital
**Trade-offs:**
- Pro: Catches configuration errors
- Pro: Documents requirements
- Con: Adds startup latency

**Example:**
```python
class DeploymentValidator:
    def validate_for_live(self, config: PortfolioManagerConfig) -> ValidationResult:
        errors = []
        warnings = []

        if not config.drawdown_halt_threshold:
            errors.append("Drawdown monitor must be configured for live")

        if config.per_symbol_limit_quote > Decimal("1000"):
            warnings.append("Consider smaller limits for initial live deployment")

        return ValidationResult(
            can_deploy=len(errors) == 0,
            errors=errors,
            warnings=warnings
        )
```

### Data Flow for v1.2

#### Signal Generation to Execution

```
[MarketDataProvider]
        |
        | candles, prices, order books
        v
[Controller.update_processed_data()]
        |
        | analyze signals (RSI, MACD, BB confluence)
        v
[Controller.determine_executor_actions()]
        |
        | List[ExecutorAction]
        v
[actions_queue]
        |
        v
[StrategyV2Base.listen_to_executor_actions()]
        |
        v
[ShadowModeOrchestrator] (NEW)
        |
        +---> [mode == "shadow"]
        |           |
        |           v
        |     [ShadowSignalRecorder.record()]
        |           |
        |           v
        |     [ShadowExecutor (simulated)]
        |
        +---> [mode != "shadow"]
                    |
                    v
              [ExecutorOrchestrator.execute_action()]
                    |
                    v
              [Real Executor -> Connector -> Exchange]
```

#### Shadow Mode Report Generation

```
[shadow_signals table]
        |
        v
[ShadowReporter.generate_report()]
        |
        +---> Signal statistics (count, win rate, avg P&L)
        +---> Comparison with backtest expectations
        +---> Slippage analysis (expected vs would-be)
        +---> Timing analysis (signal to theoretical fill)
        v
[Markdown/HTML report]
```

### Scaling Considerations for v1.2

| Scale | Architecture Adjustments |
|-------|--------------------------|
| Single symbol | Current architecture sufficient |
| 5 symbols (current) | Current architecture sufficient |
| 20+ symbols | Consider async signal processing |
| 100+ symbols | Would need horizontal scaling (out of scope) |

#### Scaling Priorities

1. **First bottleneck:** Database writes during high signal frequency
   - Mitigation: Batch writes, async logging

2. **Second bottleneck:** Market data latency with many symbols
   - Mitigation: Already handled by MarketDataProvider's parallel candle feeds

### Anti-Patterns for Shadow Mode & Live Deployment

#### Anti-Pattern 1: Direct Connector Swapping

**What people do:** Manually edit connector name in config for live deployment

**Why it's wrong:** Easy to forget, no validation, accidents happen

**Do this instead:** Use deployment_mode config with validation

#### Anti-Pattern 2: Disabling Risk Controls for Testing

**What people do:** Turn off drawdown limits to test edge cases

**Why it's wrong:** May accidentally deploy without protection

**Do this instead:** Use separate test configs, validate before live deployment

#### Anti-Pattern 3: Shadow Mode Without Market Price Comparison

**What people do:** Log signals without recording actual market conditions

**Why it's wrong:** Can't validate signal quality or detect slippage

**Do this instead:** Always capture market price, spread, volume at signal time

### Build Order Recommendation for v1.2

Based on dependencies, build in this order:

#### Phase 1: Shadow Mode Foundation
1. **ShadowSignal model** - Database schema for shadow signals
2. **ShadowSignalRecorder** - Records signals to database
3. **ShadowModeOrchestrator** - Wraps ExecutorOrchestrator

#### Phase 2: Shadow Execution (Depends on Phase 1)
4. **ShadowExecutorSimulator** - Simulates fills using live prices
5. **Integration with StrategyV2Base** - Wire up shadow orchestrator

#### Phase 3: Shadow Reporting (Depends on Phase 1, 2)
6. **ShadowReporter** - Generate analysis reports
7. **Comparison with backtest** - Expected vs actual signal metrics

#### Phase 4: Live Deployment (Depends on Phase 1-3)
8. **DeploymentValidator** - Pre-deployment checks
9. **Mode-aware configuration** - YAML-based mode switching
10. **Deployment script/documentation** - Testnet -> Shadow -> Live flow

### External Services for v1.2

| Service | Integration Pattern | Notes |
|---------|---------------------|-------|
| Binance Perpetual | ExchangePyBase connector | Existing, well-tested |
| Binance Testnet | Same connector, different API endpoint | URL swap in config |
| SQLite | SQLAlchemy ORM | Existing MarketsRecorder pattern |

---

## v1.1 Comprehensive Backtesting Architecture

**Updated:** 2026-03-12
**Focus:** Integration of comprehensive backtesting features with existing Hummingbot V2 framework

### Current Backtesting Architecture (v1.0)

```
                            Hummingbot V2 Strategy Framework
    +---------------------------------------------------------------------------+
    |                           Controller Layer                                 |
    |  +------------------+  +------------------+  +------------------+          |
    |  | RegimeFlexV1     |  | GridTradingV1    |  | FundingRateV1    |          |
    |  | (directional)    |  | (ranging mkts)   |  | (arb strategy)   |          |
    |  +--------+---------+  +--------+---------+  +--------+---------+          |
    |           |                     |                     |                    |
    |  +--------v---------+  +--------v---------+  +--------v---------+          |
    |  | Signal           |  | ATR Grid         |  | Funding Rate     |          |
    |  | Confluence       |  | Params           |  | Detection        |          |
    |  +--------+---------+  +------------------+  +------------------+          |
    +-----------|---------------------------------------------------------+------+
                |                                                         |
    +-----------v---------------------+         +-------------------------v------+
    |      Backtesting Layer          |         |      Validation Layer           |
    |  +---------------------------+  |         |  +---------------------------+  |
    |  | BacktestingEngineBase     |  |         |  | WalkForwardValidator      |  |
    |  |  - simulate_execution()   |  |         |  |  - validate() async       |  |
    |  |  - summarize_results()    |  |         |  |  - _generate_windows()    |  |
    |  +-------------+-------------+  |         |  +---------------------------+  |
    |               |                 |         |  +---------------------------+  |
    |  +------------v--------------+  |         |  | ParameterSensitivity      |  |
    |  | BacktestingDataProvider   |  |         |  |  - analyze_parameter()    |  |
    |  |  - get_candles_feed()     |  |         |  |  - analyze_all() async    |  |
    |  |  - initialize_trading_    |  |         |  +---------------------------+  |
    |  |    rules()                |  |         |  +---------------------------+  |
    |  +------------+--------------+  |         |  | ValidationReportGenerator |  |
    |               |                 |         |  |  - generate_report()      |  |
    |  +------------v--------------+  |         |  +---------------------------+  |
    |  | Executor Simulators       |  |         +----------------------------------+
    |  | +----------------------+  |  |
    |  | | PositionExecutor     |  |  |
    |  | | Simulator            |  |  |         +----------------------------------+
    |  | +----------------------+  |  |         |      Portfolio Layer             |
    |  | +----------------------+  |  |         |  +---------------------------+  |
    |  | | DCAExecutorSimulator |  |  |         |  | PortfolioBacktester       |  |
    |  | +----------------------+  |  |         |  |  - run_combined_backtest()|  |
    |  +---------------------------+  |         |  |  - _aggregate_results()   |  |
    +----------------------------------+         |  +---------------------------+  |
                                                 +----------------------------------+
```

### Component Responsibilities (Current State)

| Component | Responsibility | Current State |
|-----------|----------------|---------------|
| **BacktestingEngineBase** | Core backtest execution, controller simulation, result aggregation | Complete, supports Position/DCA executors |
| **BacktestingDataProvider** | Historical candle data, trading rules, price simulation | Complete, caches candles |
| **PositionExecutorSimulator** | Simulates directional trades with triple barrier exits | Complete |
| **DCAExecutorSimulator** | Simulates DCA ladder execution | Complete |
| **WalkForwardValidator** | Rolling window validation (70/15/15 split) | Complete for single strategy |
| **ParameterSensitivityAnalyzer** | Grid search robustness testing | Complete for single strategy |
| **ValidationReportGenerator** | Markdown report generation | Complete for single strategy |
| **PortfolioBacktester** | Multi-symbol combined backtesting | STUB - needs full implementation |

### New Components Required for v1.1

```
v1.1 Comprehensive Backtesting Components:

+----------------------------------+
|  NEW: StrategyComparator         |  <-- Compare directional vs grid vs funding
|  - compare_strategies()          |
|  - generate_comparison_report()  |
+----------------------------------+
                 |
+----------------------------------+
|  NEW: StressTester               |  <-- Market crash/volatility scenarios
|  - run_crash_scenario()          |
|  - run_high_volatility()         |
|  - synthetic_price_injection()   |
+----------------------------------+
                 |
+----------------------------------+
|  EXTEND: PortfolioBacktester     |  <-- From stub to full implementation
|  - run_combined_backtest()       |      using BacktestingEngineBase
|  - run_strategy_comparison()     |
|  - generate_portfolio_report()   |
+----------------------------------+
                 |
+----------------------------------+
|  NEW: BacktestReportGenerator    |  <-- Unified reporting
|  - generate_strategy_report()    |
|  - generate_comparison_report()  |
|  - generate_stress_report()      |
|  - export_to_csv/json/md         |
+----------------------------------+
```

### Data Flow for Comprehensive Backtesting

```
Historical Data Request
    |
    v
+-----------------------+
| BacktestingDataProvider|  --> Fetches/caches OHLCV candles
+-----------+-----------+
            |
            v
+-----------------------+      +----------------------+
| Controller Config     | ---> | StrategyComparator   |
| (RegimeFlexV1, Grid,  |      | - runs each strategy |
|  FundingRate)         |      | - same data window   |
+-----------+-----------+      +----------+-----------+
            |                             |
            v                             v
+-------------------------+    +-------------------------+
| BacktestingEngineBase   |    | Comparison Results      |
| (per-strategy backtest) |    | {strategy: metrics}     |
+------------+------------+    +------------+------------+
             |                              |
             v                              v
+-------------------------+    +-------------------------+
| WalkForwardValidator    |    | StressTester            |
| (robustness validation) |    | (synthetic scenarios)   |
+------------+------------+    +------------+------------+
             |                              |
             +-------------+----------------+
                           |
                           v
             +-------------------------+
             | BacktestReportGenerator |
             | - aggregates all results|
             | - generates reports     |
             +-------------------------+
```

### Recommended Project Structure for v1.1

```
controllers/
    directional_trading/
        validation/
            walk_forward.py           # EXISTS - WalkForwardValidator
            sensitivity.py            # EXISTS - ParameterSensitivityAnalyzer
            report.py                 # EXISTS - ValidationReportGenerator
    portfolio_management/
        portfolio_backtest.py         # EXISTS (STUB) - needs full implementation
        portfolio_manager.py          # EXISTS
        grid_trading_v1.py            # EXISTS
        funding_rate_v1.py            # EXISTS

hummingbot/strategy_v2/backtesting/
    backtesting_engine_base.py        # EXISTS - core engine
    backtesting_data_provider.py      # EXISTS - data provider
    executor_simulator_base.py        # EXISTS - base class
    executors_simulator/
        position_executor_simulator.py # EXISTS
        dca_executor_simulator.py     # EXISTS
        grid_executor_simulator.py    # NEW - for GridTradingV1
        funding_executor_simulator.py # NEW - for FundingRateV1

NEW DIRECTORY:
controllers/backtesting/             # NEW - comprehensive backtesting
    __init__.py
    strategy_comparator.py           # Compare strategies head-to-head
    stress_tester.py                 # Crash/volatility scenarios
    report_generator.py              # Unified reporting
    scenarios/
        __init__.py
        crash_scenarios.py           # Historical crash data/synthetic
        volatility_scenarios.py      # High/low volatility periods
    templates/
        strategy_report.md.j2        # Jinja2 report templates
        comparison_report.md.j2
        stress_report.md.j2
```

### Structure Rationale

- **controllers/backtesting/**: Separate from strategy_v2 because it orchestrates multiple strategies
- **scenarios/**: Encapsulates stress test data generation logic
- **templates/**: Jinja2 for rich markdown report generation
- **executor simulators**: Each strategy type needs appropriate simulation (grid differs from position)

### Architectural Patterns for v1.1

#### Pattern 1: Adapter Pattern for Strategy Types

**What:** Each strategy type (directional, grid, funding) has different executor types. Wrap them in a common interface for backtesting.

**When to use:** Strategy comparison requires uniform result format.

**Trade-offs:**
- Pro: Clean abstraction, easy to add new strategy types
- Con: Slight overhead, need to maintain adapter per strategy type

**Example:**
```python
class StrategyBacktestAdapter(ABC):
    """Adapter to normalize strategy backtesting interface."""

    @abstractmethod
    async def run_backtest(
        self,
        start: int,
        end: int,
        trade_cost: float
    ) -> BacktestResult:
        """Run backtest, return normalized results."""
        pass

    @abstractmethod
    def get_strategy_type(self) -> str:
        """Return strategy type identifier."""
        pass


class DirectionalAdapter(StrategyBacktestAdapter):
    """Adapter for directional strategies (RegimeFlexV1)."""

    def __init__(self, config: DirectionalTradingControllerConfigBase):
        self.engine = BacktestingEngineBase()
        self.config = config

    async def run_backtest(self, start, end, trade_cost):
        raw = await self.engine.run_backtesting(
            controller_config=self.config,
            start=start, end=end,
            backtesting_resolution="1m",
            trade_cost=trade_cost
        )
        return self._normalize_results(raw)


class GridAdapter(StrategyBacktestAdapter):
    """Adapter for grid strategies (GridTradingV1)."""
    # Similar implementation with grid-specific executor simulation
```

#### Pattern 2: Strategy Pattern for Stress Scenarios

**What:** Different stress test scenarios (crash, high vol, low vol) as interchangeable scenario objects.

**When to use:** Adding new stress scenarios without modifying StressTester.

**Trade-offs:**
- Pro: Open/closed principle, easy to add scenarios
- Con: More classes to maintain

**Example:**
```python
class StressScenario(ABC):
    """Base class for stress test scenarios."""

    @abstractmethod
    def name(self) -> str:
        pass

    @abstractmethod
    def apply_to_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """Transform price data to simulate scenario."""
        pass


class CrashScenario(StressScenario):
    """Simulate sudden price crash."""

    def __init__(self, drop_pct: float = 0.30, duration_hours: int = 4):
        self.drop_pct = drop_pct
        self.duration_hours = duration_hours

    def apply_to_data(self, df):
        # Inject synthetic crash into price data
        crash_mask = self._create_crash_window(df)
        df.loc[crash_mask, 'close'] *= (1 - self.drop_pct)
        # ... adjust high/low accordingly
        return df


class HighVolatilityScenario(StressScenario):
    """Simulate increased volatility period."""

    def __init__(self, volatility_mult: float = 2.0):
        self.volatility_mult = volatility_mult

    def apply_to_data(self, df):
        # Widen high-low range around close
        # ...
```

#### Pattern 3: Builder Pattern for Report Generation

**What:** Construct complex reports step-by-step from various data sources.

**When to use:** Reports combine strategy results, comparisons, stress tests, recommendations.

**Trade-offs:**
- Pro: Flexible composition, easy to add sections
- Con: More verbose than simple concatenation

**Example:**
```python
class BacktestReportBuilder:
    """Build comprehensive backtest reports."""

    def __init__(self, title: str):
        self.title = title
        self.sections = []

    def add_summary(self, results: Dict) -> 'BacktestReportBuilder':
        self.sections.append(SummarySection(results))
        return self

    def add_strategy_comparison(
        self,
        comparison: Dict
    ) -> 'BacktestReportBuilder':
        self.sections.append(ComparisonSection(comparison))
        return self

    def add_stress_results(
        self,
        stress_results: Dict
    ) -> 'BacktestReportBuilder':
        self.sections.append(StressSection(stress_results))
        return self

    def add_recommendations(self) -> 'BacktestReportBuilder':
        self.sections.append(RecommendationSection(self.sections))
        return self

    def build(self) -> str:
        """Generate final markdown report."""
        return "\n\n".join(s.render() for s in self.sections)
```

### Key Data Flows for v1.1

1. **Candle Data Flow:** BacktestingDataProvider fetches once, caches, all strategies use same data
2. **Result Normalization:** Each adapter converts raw executor results to BacktestResult dataclass
3. **Comparison Aggregation:** StrategyComparator collects per-strategy results, computes relative metrics
4. **Stress Data Injection:** StressTester clones original data, applies scenario, re-runs backtests

### Integration Points

#### External Services

| Service | Integration Pattern | Notes |
|---------|---------------------|-------|
| Exchange API (Binance) | BacktestingDataProvider.get_candles_feed() | Uses CandlesFactory, rate-limited |
| Filesystem | Report output to .planning/ | Markdown format |
| Hummingbot Scripts | Can run via `start --script` | See scripts/backtest_regime_flex_v1.py pattern |

#### Internal Boundaries

| Boundary | Communication | Notes |
|----------|---------------|-------|
| Controller <-> Backtesting | Controller config passed to engine | Config contains all strategy params |
| Backtesting <-> Validation | Results dict passed to validators | {executors, results, processed_data} |
| Validation <-> Reporting | WalkForwardResult, SensitivityResult dataclasses | Clean interfaces |
| Comparator <-> Adapters | Async backtest calls | Returns normalized BacktestResult |

### Build Order Recommendation for v1.1

Based on dependencies, build in this order:

#### Phase 1: Foundation (No New Deps)
1. **GridExecutorSimulator** - Extend executor_simulator_base for grid trades
2. **PortfolioBacktester Enhancement** - Full implementation using existing BacktestingEngineBase

#### Phase 2: Comparison (Depends on Phase 1)
3. **StrategyBacktestAdapter** - Base class + DirectionalAdapter
4. **GridAdapter** - Uses GridExecutorSimulator from Phase 1
5. **StrategyComparator** - Orchestrates adapters, produces comparison

#### Phase 3: Stress Testing (Depends on Phase 1)
6. **StressScenario Base + CrashScenario** - Synthetic data injection
7. **HighVolatilityScenario** - Additional scenario
8. **StressTester** - Runs strategies against scenarios

#### Phase 4: Reporting (Depends on Phase 2, 3)
9. **BacktestReportBuilder** - Composable report generation
10. **Report Sections** - Summary, Comparison, Stress, Recommendations
11. **CLI/Script Integration** - Entry point for running full backtest

### Scaling Considerations for Backtesting

| Scale | Architecture Adjustments |
|-------|--------------------------|
| 5 symbols, 90 days | Current design sufficient, single process |
| 20 symbols, 1 year | Add progress tracking, consider asyncio.gather for parallel |
| 50+ symbols, multi-year | Split into batches, use multiprocessing, consider database caching |

#### Scaling Priorities

1. **First bottleneck:** Candle data fetching (network I/O)
   - Fix: Cache to disk, reuse across runs

2. **Second bottleneck:** Executor simulation CPU
   - Fix: Numpy vectorization (already done for signals), parallel symbol processing

### Anti-Patterns for Backtesting

#### Anti-Pattern 1: Simulator Sprawl

**What people do:** Create new simulator class for every minor strategy variation

**Why it's wrong:** Code duplication, maintenance burden, inconsistent behavior

**Do this instead:** Use PositionExecutorSimulator with configuration, only add new simulators when executor mechanics fundamentally differ (grid levels vs single position)

#### Anti-Pattern 2: Data Refetching

**What people do:** Each strategy backtest fetches its own candle data

**Why it's wrong:** Wastes API calls, slows backtests, risks rate limiting

**Do this instead:** StrategyComparator prefetches all candles once, passes to adapters via shared BacktestingDataProvider

#### Anti-Pattern 3: Monolithic Report Generation

**What people do:** Single function that builds entire report string

**Why it's wrong:** Hard to customize, can't reuse sections, difficult to test

**Do this instead:** Builder pattern with composable sections, each section testable in isolation

---

## Strategy Patterns That Work

### 1. Regime-Adaptive Hybrid Systems (HIGHEST CONFIDENCE)

**What:** Dynamically switch between trend-following and mean-reversion based on detected market regime.

**Why it works:**
- Trend-following strategies get "chopped to pieces" in ranging markets (2011-2012 pattern)
- Mean-reversion strategies get "run over" in strong trends (2020-2021 pattern)
- Trend and mean-reversion are structurally negatively correlated, creating powerful diversification
- Academic research (RegimeNAS 2025) showed 80.3% MAE reduction vs baseline models
- Disabling regime detection caused 63.4% MAE increase, proving it's the "cornerstone of effectiveness"

**Implementation architecture:**

```
Market Data Feed
    |
Multi-Timeframe Feature Engineering
    |
Regime Classifier (ADX + Volatility + Trend Filters)
    |
    +-> TRENDING REGIME (ADX > 25)
    |   +-> Trend-Following Module
    |       - EMA crossovers (8/21/200)
    |       - SuperTrend confirmation
    |       - Momentum filters (RSI not overbought)
    |       - Multi-timeframe alignment
    |
    +-> RANGING REGIME (ADX < 20)
    |   +-> Mean-Reversion Module
    |       - Bollinger Bands (price at extremes)
    |       - RSI oversold/overbought
    |       - Volume confirmation
    |       - Price bounce/reversal patterns
    |
    +-> TRANSITION REGIME (ADX 20-25)
        +-> Conservative Mode
            - No new positions
            - Tighten stops on existing
            - Wait for regime clarity
```

**Key parameters (evidence-based):**
- ADX trending threshold: 25-40 (above 25 = trending, above 40 = very strong)
- ADX ranging threshold: <20 (weak trend, favor mean-reversion)
- Long-term filter: 200 EMA (trade direction aligned with macro trend)
- Transition zone: 20-25 ADX (reduce activity, uncertainty zone)

**Success criteria:**
- Win rate: 45-55% for trend-following, 65-75% for mean-reversion
- Combined Sharpe ratio improvement: 40-60% vs single-strategy
- Maximum drawdown reduction: 30-40% vs single-strategy
- Regime classification accuracy: >70%

**Sources:**
- [RegimeNAS: Regime-Aware Differentiable Architecture Search](https://arxiv.org/html/2508.11338v1)
- [Trend Following vs. Mean Reversion: Which Strategy Wins in 2026?](https://setup4alpha.substack.com/p/trend-following-vs-mean-reversion-in-2026)
- [Average Directional Index (ADX) Trading Systems](https://blog.traderspost.io/article/adx-indicator-trading-systems)

### 2. Grid Trading (Ranging Markets)

**What:** Place buy/sell orders at predetermined price intervals, profiting from volatility within a range.

**Why it works:**
- Generates "small consistent profits" in sideways markets
- Profitability depends on "amplitude of fluctuations"
- Works best when volatility is high but direction is uncertain
- No need for price prediction—just range estimation

**When to use:**
- ADX < 20 (weak trend)
- Bollinger Band width stable or increasing (volatility present)
- Price contained within identifiable range (support/resistance clear)
- Avoid during strong trends (ADX > 25)—losses accumulate

**Architecture:**

```
Grid Configuration:
- Upper bound: Resistance level or +2s from mean
- Lower bound: Support level or -2s from mean
- Grid spacing: 0.5-2% (tighter = more trades, higher fees)
- Order size: Position = Total Capital / (# of grid levels)

Execution:
1. Place buy orders at intervals below current price
2. Place sell orders at intervals above current price
3. When buy fills -> immediately place sell order 1 grid level higher
4. When sell fills -> immediately place buy order 1 grid level lower
5. Continuously maintain grid structure

Exit conditions:
- Price breaks range with volume confirmation -> close all, reassess
- ADX rises above 25 -> reduce grid density or pause
- Volatility collapse -> widen grid spacing or exit
```

**Success criteria:**
- Daily/weekly profit target: 0.1-0.5% of capital
- Maximum drawdown if trend breaks: <5% of capital
- Fee ratio: Trading fees should be <30% of gross profits

**Risk management:**
- Capital lockup: Grid requires funds at multiple levels
- Trending breakout: Price can escape range, leaving unfilled orders
- Set hard stops: If price moves >10% outside grid, cancel and reassess

**Sources:**
- [Grid Trading vs DCA: Which Crypto Bot Strategy Works Best](https://tradelink.pro/blog/grid-trading-vs-dca/)
- [DCA Bot vs Grid Bot: Key Differences & Best Use Cases](https://wundertrading.com/journal/en/learn/article/dca-bot-vs-grid-bot)

### 3. Dollar-Cost Averaging (DCA) Bots (Trending Markets)

**What:** Systematic accumulation at fixed intervals or triggered by price dips, then sell at profit targets.

**Why it works:**
- "Most reliable way to build a crypto position over time"
- Removes emotion from investing
- Smooths out volatility by spreading purchases
- Bitcoin DCA with $200/month delivered $119,300 profit over 7 years
- Sharpe ratio 1.45-1.85 (nearly double S&P 500's 0.85)

**When to use:**
- Strong uptrend (ADX > 25, price > 200 EMA)
- High conviction asset (BTC, ETH, major alts)
- Longer timeframe (weeks to months)
- Capital available for systematic deployment

**Architecture:**

```
DCA Strategy Types:

1. Time-Based DCA (Passive):
   - Fixed amount at fixed intervals (daily, weekly)
   - Ignores price action
   - Best for long-term accumulation

2. Price-Based DCA (Tactical):
   - Buy when price drops X% from recent high
   - Example: Buy $100 every time price drops 5%
   - More capital-efficient, waits for dips

3. Hybrid DCA:
   - Base allocation + bonus on dips
   - Example: $50/week + $100 when price <-10% from 7-day MA

Exit Strategy:
- Take-profit levels: 5%, 10%, 20% above average entry
- Partial exits: Sell 25% at each TP level
- Trailing stop: After TP1 hit, trail stop at breakeven + 2%
```

**Success criteria:**
- Profitable on 80%+ of completed DCA cycles
- Average holding time: 2-8 weeks
- Risk-reward ratio: Minimum 2:1 (TP at 2x the max drawdown tolerated)

**Sources:**
- [10 Profitable Crypto Trading Strategies for 2026](https://bravosresearch.com/blog/cryptocurrency/profitable-crypto-trading-strategies/)
- [DCA vs Grid Trading Bots: Which One is Better?](https://www.nadcab.com/blog/dca-bot-vs-grid-bot-comparison)

### 4. Multi-Timeframe Trend-Following

**What:** Enter trades only when multiple timeframes align in trend direction.

**Why it works:**
- "1-hour signals confirmed by 4-hour or daily timeframes show significantly higher win rates"
- Reduces false signals and whipsaws
- Professional traders watch longer timeframe for trend, shorter for entry timing
- Multi-timeframe confirmation is "crucial"

**Architecture:**

```
Triple Screen System (Alexander Elder):

Screen 1 - Weekly/Daily (Trend Identification)
- Determine macro trend with 50/200 EMA
- Above 200 EMA -> LONG bias only
- Below 200 EMA -> SHORT bias only

Screen 2 - 4H/1H (Momentum Confirmation)
- Confirm trend strength with ADX > 25
- Check MACD alignment with macro trend
- RSI not in extreme territory (30-70 range)

Screen 3 - 15m/5m (Entry Timing)
- Wait for pullback to key moving average
- Enter on first sign of resumption (candle close)
- SuperTrend flip in direction of macro trend

Timeframe Factor Rule:
- Primary timeframe -> 4-6x higher -> 4-6x higher again
- Example: 15m -> 1H (4x) -> 4H (4x)
- Example: 1H -> 4H (4x) -> Daily (6x)
```

**Success criteria:**
- Win rate improvement: 15-25% vs single timeframe
- Reduced trade frequency: 40-60% fewer signals (higher quality)
- Sharpe ratio improvement: 30-50%

**Sources:**
- [Multi-Timeframe Trading Bot Architecture Best Practices](https://www.cryptohopper.com/blog/the-advantages-of-using-multiple-time-frames-448)
- [Multi-Timeframe Algorithmic Trading Bots](https://knowledgecommons.lakeheadu.ca/bitstream/handle/2453/5042/RoyG2022m-1a.pdf)

---

## Risk Management Architecture

### Triple Barrier Exit Method (CRITICAL)

**What:** Set three exit conditions simultaneously: take-profit, stop-loss, and time-based expiration.

**Why it works:**
- Introduced by Marcos Lopez de Prado in "Advances in Financial Machine Learning"
- More realistic than fixed percentages
- Adjusts to market volatility
- Widely used in professional algorithmic trading
- "Adds realism to backtests by mimicking what would actually happen"

**Architecture:**

```
Entry at Price P:

Barrier 1 - Take Profit (Upper):
- Fixed: P x (1 + target_pct)
- Dynamic: P + (2 x ATR)

Barrier 2 - Stop Loss (Lower):
- Fixed: P x (1 - stop_pct)
- Dynamic: P - (1.5 x ATR)

Barrier 3 - Time Exit (Vertical):
- Maximum holding period (e.g., 24 hours, 72 hours)
- If neither TP nor SL hit -> exit at market
- Label as neutral (neither win nor loss)

Outcome:
- Whichever barrier is hit FIRST determines the exit
- TP hit -> Label = +1 (Win)
- SL hit -> Label = -1 (Loss)
- Time hit -> Label = 0 (Neutral, re-evaluate)
```

**Dynamic Barrier Adjustment:**

```python
def calculate_barriers(entry_price, atr, volatility_regime):
    if volatility_regime == "HIGH":
        # Wider barriers in volatile markets
        take_profit = entry_price + (3 * atr)
        stop_loss = entry_price - (2 * atr)
        time_limit = 48  # hours (longer in volatile markets)
    elif volatility_regime == "LOW":
        # Tighter barriers in calm markets
        take_profit = entry_price + (1.5 * atr)
        stop_loss = entry_price - (1 * atr)
        time_limit = 24  # hours
    else:  # MEDIUM
        take_profit = entry_price + (2 * atr)
        stop_loss = entry_price - (1.5 * atr)
        time_limit = 36  # hours

    return take_profit, stop_loss, time_limit
```

**Success Criteria:**
- TP hit rate: >45% (need to hit TP on nearly half of trades)
- SL hit rate: <45% (losses should be less frequent than wins)
- Time exit rate: <10% (most trades resolve before timeout)
- Average R:R on closed trades: >1.5:1

**Sources:**
- [Triple Barrier Method: Stop-Loss, Take-Profit, & Time-Exit](https://medium.com/@jpolec_72972/stop-loss-take-profit-triple-barrier-time-exit-advanced-strategies-for-backtesting-8b51836ec5a2)
- [Algorithmic crypto trading using triple barrier labeling](https://link.springer.com/article/10.1186/s40854-025-00866-w)
- [The Triple Barrier Labeling of Marco Lopez de Prado](https://www.newsletter.quantreo.com/p/the-triple-barrier-labeling-of-marco)

### Position Sizing Methods

#### Kelly Criterion (Advanced)

**Formula:** K% = W - [(1-W) / R]
- W = Win rate (decimal)
- R = Average win / Average loss

```
Example:
- Win rate: 55% (0.55)
- Avg win: $300
- Avg loss: $150
- R = 300/150 = 2

K% = 0.55 - [(1-0.55) / 2]
K% = 0.55 - [0.45 / 2]
K% = 0.55 - 0.225
K% = 0.325 = 32.5% of capital

Fractional Kelly (Recommended):
Half Kelly = 16.25%
Quarter Kelly = 8.1%
```

**Warning:**
- Full Kelly is extremely aggressive—most traders use Half or Quarter Kelly
- Requires accurate win rate and R:R estimates (difficult in crypto)
- Crypto markets have higher tail risk—use fractional Kelly
- "Assume tail risk is 2x estimated downside" in crypto

**Sources:**
- [Kelly Criterion for Crypto Traders: A Modern Approach](https://medium.com/@tmapendembe_28659/kelly-criterion-for-crypto-traders-a-modern-approach-to-volatile-markets-a0cda654caa9)
- [Position Sizing Strategies for Algo-Traders](https://medium.com/@jpolec_72972/position-sizing-strategies-for-algo-traders-a-comprehensive-guide-c9a8fc2443c8)

---

## Sources

### v1.3 Strategy Optimization & Testnet Validation
- Examined source files:
  - `/controllers/directional_trading/regime_flex_v1.py` - Controller config pattern
  - `/controllers/directional_trading/validation/walk_forward.py` - Validation pattern
  - `/controllers/directional_trading/validation/optimizer.py` - Optuna integration
  - `/controllers/portfolio_management/comparison_report.py` - Comparison framework
  - `/controllers/portfolio_management/shadow_mode_orchestrator.py` - Shadow mode pattern
  - `/controllers/portfolio_management/validation_result.py` - Validation output
  - `/hummingbot/strategy_v2/backtesting/backtesting_engine_base.py` - Core backtesting
  - `/hummingbot/strategy_v2/controllers/controller_base.py` - Config base classes

### Shadow Mode & Live Deployment (v1.2)
- Examined source files:
  - `/hummingbot/strategy/strategy_v2_base.py` - Core strategy orchestration
  - `/hummingbot/strategy_v2/executors/executor_orchestrator.py` - Executor management
  - `/hummingbot/connector/exchange/paper_trade/paper_trade_exchange.pyx` - Paper trading pattern
  - `/hummingbot/connector/markets_recorder.py` - Database persistence pattern
  - `/controllers/portfolio_management/portfolio_manager.py` - Multi-strategy coordination
  - `/hummingbot/data_feed/market_data_provider.py` - Market data access
  - `/docker-compose.yml` - Deployment configuration

### Backtesting Integration (v1.1)
- Examined source files:
  - `/hummingbot/strategy_v2/backtesting/backtesting_engine_base.py`
  - `/hummingbot/strategy_v2/backtesting/backtesting_data_provider.py`
  - `/hummingbot/strategy_v2/backtesting/executor_simulator_base.py`
  - `/hummingbot/strategy_v2/backtesting/executors_simulator/position_executor_simulator.py`
  - `/controllers/directional_trading/validation/walk_forward.py`
  - `/controllers/directional_trading/validation/sensitivity.py`
  - `/controllers/directional_trading/validation/report.py`
  - `/controllers/portfolio_management/portfolio_backtest.py`
  - `/controllers/portfolio_management/grid_trading_v1.py`
  - `/controllers/portfolio_management/funding_rate_v1.py`
  - `/controllers/directional_trading/regime_flex_v1.py`
  - `/scripts/backtest_regime_flex_v1.py`
- Hummingbot V2 Strategy Framework patterns
- Project context from `.planning/PROJECT.md`

### Strategy Patterns
- [10 Profitable Crypto Trading Strategies for 2026](https://bravosresearch.com/blog/cryptocurrency/profitable-crypto-trading-strategies/)
- [Most Profitable Crypto Trading Strategy: Top 7 in 2026](https://westafricatradehub.com/crypto/most-profitable-crypto-trading-strategy-for-2026-crypto-trading-strategies-explained/)
- [7 Best Crypto Trading Strategies for 2025](https://www.cmcmarkets.com/en/cryptocurrencies/7-crypto-trading-strategies)

### Grid vs DCA
- [DCA vs Grid Trading Bots: Which One is Better?](https://www.nadcab.com/blog/dca-bot-vs-grid-bot-comparison)
- [DCA Bot vs Grid Bot: Key Differences & Best Use Cases](https://wundertrading.com/journal/en/learn/article/dca-bot-vs-grid-bot)
- [Grid Trading vs DCA: Which Crypto Bot Strategy Works Best](https://tradelink.pro/blog/grid-trading-vs-dca/)

### Regime Detection & Adaptive Systems
- [RegimeNAS: Regime-Aware Differentiable Architecture Search](https://arxiv.org/html/2508.11338v1)
- [ADX Indicator Trading Systems](https://blog.traderspost.io/article/adx-indicator-trading-systems)

### Multi-Timeframe Analysis
- [The advantages of using multiple time frames](https://www.cryptohopper.com/blog/the-advantages-of-using-multiple-time-frames-448)
- [Multi-Timeframe Algorithmic Trading Bots](https://knowledgecommons.lakeheadu.ca/bitstream/handle/2453/5042/RoyG2022m-1a.pdf)

### Position Sizing & Risk Management
- [Position Sizing Strategies for Algo-Traders](https://medium.com/@jpolec_72972/position-sizing-strategies-for-algo-traders-a-comprehensive-guide-c9a8fc2443c8)
- [Kelly Criterion for Crypto Traders](https://medium.com/@tmapendembe_28659/kelly-criterion-for-crypto-traders-a-modern-approach-to-volatile-markets-a0cda654caa9)

### Triple Barrier Method
- [Stop-Loss, Take-Profit, Triple-Barrier & Time-Exit](https://medium.com/@jpolec_72972/stop-loss-take-profit-triple-barrier-time-exit-advanced-strategies-for-backtesting-8b51836ec5a2)
- [Algorithmic crypto trading using triple barrier labeling](https://link.springer.com/article/10.1186/s40854-025-00866-w)

### Backtesting & Walk-Forward Analysis
- [Walk-Forward Analysis vs Backtesting](https://surmount.ai/blogs/walk-forward-analysis-vs-backtesting-pros-cons-best-practices)
- [Understanding Walk Forward Optimization](https://runbot.io/understanding-walk-forward-optimization-a-key-technique-for-reducing-overfitting-in-backtests/)

---
*Architecture research for: Profitable Crypto Trading Strategies + Comprehensive Backtesting Pipeline + Shadow Mode & Live Deployment + Strategy Optimization & Testnet Validation*
*Initial research: 2026-03-11*
*Updated with v1.1 backtesting architecture: 2026-03-12*
*Updated with v1.2 shadow mode & live deployment: 2026-03-16*
*Updated with v1.3 strategy optimization & testnet validation: 2026-03-17*
