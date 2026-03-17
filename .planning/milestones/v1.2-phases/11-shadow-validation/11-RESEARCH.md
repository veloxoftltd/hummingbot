# Phase 11: Shadow Validation - Research

**Researched:** 2026-03-17
**Domain:** Shadow mode P&L calculation and validation framework
**Confidence:** HIGH

## Summary

Phase 11 implements theoretical P&L calculation from shadow signals logged in Phase 10, validates strategy performance over a 2-week testnet run, and produces a validation report gating live deployment. The phase builds heavily on existing infrastructure: `ShadowSignal` ORM model for signal data, `PositionExecutorSimulator` for triple barrier exit logic, `TearsheetReport` for quantstats integration, and `ParquetDataCache` for historical candle retrieval.

The core technical challenge is simulating realistic exits using 1-minute bars with fill probability weighting. This requires fetching subsequent price data after each signal timestamp, walking through bars to find which barrier (stop loss, take profit, time limit, or trailing stop) triggers first, then weighting the P&L by the signal's fill probability. Transaction costs (0.02% maker entry, 0.04% taker exit) and funding rates (8-hour Binance rates) must be applied to open positions.

**Primary recommendation:** Adapt `PositionExecutorSimulator` exit logic for shadow P&L, generate daily checkpoints during 14-day validation, output `validation_result.json` with pass/fail gate for Phase 12.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- **Exit determination:** Triple barrier with actual subsequent price data (stop loss, take profit, or time limit - whichever hits first)
- **Fill probability weighting:** P&L contribution = trade_pnl * fill_probability (a 50% fill probability trade counts half)
- **P&L timing:** Hybrid approach - batch for closed positions, near-real-time (5-minute lag) for open positions
- **Trailing stop simulation:** Full ATR-trailing simulation walking through price bars after entry
- **Bar granularity:** 1-minute bars for exit simulation (fine-grained, matches 5m entry timeframe)
- **Transaction costs:** Include 0.02% maker + 0.04% taker fees (entry uses maker, stop exits use taker)
- **Funding rates:** Include actual Binance 8-hour funding rates applied to open positions
- **Structure:** Continuous monitoring with daily checkpoints over 14-day rolling window
- **Checkpoint behavior:** Log metrics + alert if thresholds at risk (console notification)
- **Alert threshold:** 80% of target as warning (Sharpe <1.25, win rate <62.5%, drawdown >16%)
- **Minimum trades:** 50 trades required before metrics are considered valid
- **Format:** HTML with quantstats integration (reuse TearsheetReport from Phase 9)
- **Backtest comparison:** Side-by-side with degradation % (flag if >15% degradation)
- **Prominent metrics:** Profit factor + avg win/loss ratio beyond required Sharpe/WR/DD
- **Failure action:** Hard fail - block live deployment. Requires re-running validation after fixes
- **Threshold scope:** Portfolio level only (individual symbols can underperform if portfolio compensates)
- **Pass signal:** Write `validation_result.json` with pass/fail + metrics (Phase 12 checks this file)
- **Fail guidance:** Include actionable recommendations (e.g., "Win rate 45% - tighten entry filters or review DOGE")

### Claude's Discretion
- Exact recommendation text generation logic for failures
- Alert delivery mechanism (console vs file vs both)
- Rolling window edge cases (partial days at start/end)
- Caching strategy for 1-minute bars during simulation

### Deferred Ideas (OUT OF SCOPE)
None - discussion stayed within phase scope
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| SHADOW-03 | Shadow P&L is calculated from logged signals vs actual price movements | Exit simulation via triple barrier on 1-minute bars; fill probability weighting; funding rate application |
| TEST-01 | System runs 2-week testnet validation with metrics tracking | Daily checkpoint architecture; 14-day rolling window; minimum 50-trade threshold |
| TEST-02 | Validation results show Sharpe >1.0, win rate >50%, drawdown <20% | Quantstats metrics calculation; threshold comparison; validation_result.json output |
</phase_requirements>

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| SQLAlchemy | 2.0+ | ORM for ShadowSignal queries | Already used for MarketsRecorder pattern |
| pandas | 2.0+ | Signal DataFrame manipulation | Project standard for data operations |
| quantstats | 0.0.81+ | Sharpe, win rate, drawdown metrics | Already integrated in Phase 9 TearsheetReport |
| numpy | 1.24+ | Numerical calculations | Project standard |
| pydantic | 2.0+ | Configuration models | Project-wide pattern |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| aiohttp | 3.8+ | Async HTTP for Binance API | Fetching historical funding rates |
| pyarrow | 14+ | Parquet read/write | Using ParquetDataCache for candle caching |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| quantstats | empyrical | quantstats already integrated, has HTML reports |
| SQLAlchemy queries | Raw SQL | ORM pattern matches existing codebase |

**Installation:**
```bash
# Already installed via project dependencies
pip install quantstats pandas sqlalchemy pydantic aiohttp pyarrow
```

## Architecture Patterns

### Recommended Project Structure
```
controllers/
├── portfolio_management/
│   ├── shadow_pnl_calculator.py      # P&L calculation engine
│   ├── shadow_validator.py           # Validation orchestration
│   ├── validation_checkpoint.py      # Daily checkpoint logic
│   └── validation_report.py          # HTML report generation
└── directional_trading/
    └── validation/
        └── (existing: optimizer.py, walk_forward.py, monte_carlo.py)
```

### Pattern 1: Shadow P&L Calculator
**What:** Calculates theoretical P&L from shadow signals using subsequent price data
**When to use:** Processing each signal to determine exit and P&L
**Example:**
```python
# Source: Adapted from PositionExecutorSimulator pattern
class ShadowPnLCalculator:
    """Calculate theoretical P&L from shadow signals."""

    def __init__(
        self,
        data_cache: ParquetDataCache,
        connector: str = "binance_perpetual",
    ):
        self._cache = data_cache
        self._connector = connector

    def calculate_signal_pnl(
        self,
        signal: ShadowSignal,
        exit_candles: pd.DataFrame,  # 1-min bars after signal
        funding_rates: List[FundingRate],
    ) -> ShadowPnLResult:
        """Calculate P&L for a single signal.

        Args:
            signal: ShadowSignal from database
            exit_candles: 1-minute OHLCV after signal timestamp
            funding_rates: Binance 8-hour funding rates

        Returns:
            ShadowPnLResult with raw_pnl, weighted_pnl, exit_type, etc.
        """
        # Walk through candles to find exit condition
        exit_result = self._simulate_exit(
            entry_price=signal.estimated_fill_price,
            stop_loss_price=signal.stop_loss_price,
            take_profit_price=signal.take_profit_price,
            signal_type=signal.signal_type,
            atr_value=signal.atr_value,
            candles=exit_candles,
        )

        # Calculate raw P&L
        raw_pnl = self._calculate_raw_pnl(
            entry_price=signal.estimated_fill_price,
            exit_price=exit_result.exit_price,
            position_size=signal.position_size_quote,
            signal_type=signal.signal_type,
        )

        # Apply transaction costs
        entry_fee = signal.position_size_quote * 0.0002  # 0.02% maker
        exit_fee = signal.position_size_quote * 0.0004   # 0.04% taker
        raw_pnl -= (entry_fee + exit_fee)

        # Apply funding rates for open duration
        funding_cost = self._calculate_funding_cost(
            signal_timestamp=signal.timestamp,
            exit_timestamp=exit_result.exit_timestamp,
            position_size=signal.position_size_quote,
            signal_type=signal.signal_type,
            funding_rates=funding_rates,
        )
        raw_pnl -= funding_cost

        # Weight by fill probability
        weighted_pnl = raw_pnl * signal.fill_probability

        return ShadowPnLResult(
            signal_id=signal.id,
            raw_pnl=raw_pnl,
            weighted_pnl=weighted_pnl,
            fill_probability=signal.fill_probability,
            exit_type=exit_result.exit_type,
            exit_price=exit_result.exit_price,
            exit_timestamp=exit_result.exit_timestamp,
            holding_period_minutes=exit_result.holding_period_minutes,
            funding_cost=funding_cost,
        )
```

### Pattern 2: Validation Checkpoint
**What:** Daily checkpoint during 14-day validation run
**When to use:** Monitoring progress and detecting at-risk thresholds
**Example:**
```python
# Source: Project pattern from stress_test_report.py
class ValidationCheckpoint:
    """Daily validation checkpoint with alert detection."""

    # Thresholds from CONTEXT.md
    TARGET_SHARPE = 1.0
    TARGET_WIN_RATE = 0.50
    TARGET_MAX_DRAWDOWN = 0.20

    # Warning thresholds (80% of target)
    WARNING_SHARPE = 1.25      # Below this = warning
    WARNING_WIN_RATE = 0.625   # Below this = warning
    WARNING_DRAWDOWN = 0.16    # Above this = warning

    MIN_TRADES = 50

    def __init__(self, pnl_results: List[ShadowPnLResult]):
        self._results = pnl_results

    def run_checkpoint(self) -> CheckpointResult:
        """Run daily checkpoint and return results."""
        metrics = self._calculate_metrics()
        alerts = self._check_alerts(metrics)

        return CheckpointResult(
            timestamp=int(time.time() * 1000),
            trade_count=len(self._results),
            metrics=metrics,
            alerts=alerts,
            is_valid=len(self._results) >= self.MIN_TRADES,
        )

    def _check_alerts(self, metrics: Dict) -> List[str]:
        """Generate warning alerts for at-risk thresholds."""
        alerts = []

        if metrics["sharpe_ratio"] < self.WARNING_SHARPE:
            alerts.append(
                f"[SHADOW VALIDATION WARNING] Sharpe ratio {metrics['sharpe_ratio']:.2f} "
                f"approaching threshold {self.TARGET_SHARPE}"
            )

        if metrics["win_rate"] < self.WARNING_WIN_RATE:
            alerts.append(
                f"[SHADOW VALIDATION WARNING] Win rate {metrics['win_rate']:.1%} "
                f"approaching threshold {self.TARGET_WIN_RATE:.0%}"
            )

        if metrics["max_drawdown"] > self.WARNING_DRAWDOWN:
            alerts.append(
                f"[SHADOW VALIDATION WARNING] Max drawdown {metrics['max_drawdown']:.1%} "
                f"approaching threshold {self.TARGET_MAX_DRAWDOWN:.0%}"
            )

        return alerts
```

### Pattern 3: Validation Result JSON
**What:** Machine-readable output for Phase 12 deployment gating
**When to use:** Final validation result after 14-day run
**Example:**
```python
# Source: Project pattern from report_exporter.py
@dataclass
class ValidationResult:
    """Validation result for deployment gating."""

    status: Literal["PASS", "FAIL", "INSUFFICIENT_DATA"]
    timestamp: int  # milliseconds
    validation_period_days: int
    trade_count: int

    # Core metrics
    metrics: Dict[str, float]  # sharpe, win_rate, max_drawdown, profit_factor, etc.

    # Threshold comparison
    thresholds: Dict[str, Dict]  # {metric: {target, actual, passed}}

    # Failure guidance (only if FAIL)
    recommendations: List[str]

    # Backtest comparison (if available)
    backtest_comparison: Optional[Dict]  # {metric: {backtest, shadow, degradation_pct}}

    def to_json(self) -> str:
        """Export as JSON for Phase 12 consumption."""
        return json.dumps(asdict(self), indent=2, cls=DecimalEncoder)

    @classmethod
    def from_checkpoint(cls, checkpoint: CheckpointResult, backtest_metrics: Optional[Dict] = None):
        """Create from final checkpoint."""
        metrics = checkpoint.metrics

        # Determine pass/fail
        if checkpoint.trade_count < ValidationCheckpoint.MIN_TRADES:
            status = "INSUFFICIENT_DATA"
        elif (
            metrics["sharpe_ratio"] >= 1.0 and
            metrics["win_rate"] >= 0.50 and
            metrics["max_drawdown"] <= 0.20
        ):
            status = "PASS"
        else:
            status = "FAIL"

        # Generate recommendations for failures
        recommendations = []
        if metrics["sharpe_ratio"] < 1.0:
            recommendations.append(
                f"Sharpe {metrics['sharpe_ratio']:.2f} below 1.0 - "
                "reduce position sizes or tighten stop losses"
            )
        if metrics["win_rate"] < 0.50:
            recommendations.append(
                f"Win rate {metrics['win_rate']:.1%} below 50% - "
                "tighten entry filters or review underperforming symbols"
            )
        if metrics["max_drawdown"] > 0.20:
            recommendations.append(
                f"Max drawdown {metrics['max_drawdown']:.1%} exceeds 20% - "
                "reduce position sizing or add drawdown protection"
            )

        return cls(
            status=status,
            timestamp=checkpoint.timestamp,
            validation_period_days=14,
            trade_count=checkpoint.trade_count,
            metrics=metrics,
            thresholds={
                "sharpe_ratio": {
                    "target": 1.0,
                    "actual": metrics["sharpe_ratio"],
                    "passed": metrics["sharpe_ratio"] >= 1.0,
                },
                "win_rate": {
                    "target": 0.50,
                    "actual": metrics["win_rate"],
                    "passed": metrics["win_rate"] >= 0.50,
                },
                "max_drawdown": {
                    "target": 0.20,
                    "actual": metrics["max_drawdown"],
                    "passed": metrics["max_drawdown"] <= 0.20,
                },
            },
            recommendations=recommendations,
            backtest_comparison=None,  # Populated separately
        )
```

### Anti-Patterns to Avoid
- **Real-time P&L calculation per signal:** Batch process for efficiency; only near-real-time for open positions
- **Ignoring fill probability:** All P&L must be weighted by fill probability per CONTEXT.md
- **Hardcoded fee rates:** Use constants that can be updated (maker/taker fees vary by exchange tier)
- **Exit without trailing stop simulation:** Full ATR-trailing walk-through required per CONTEXT.md

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Triple barrier exit logic | Custom exit simulation | Adapt `PositionExecutorSimulator` | Complex trailing stop logic already implemented |
| Sharpe/win rate/drawdown | Manual calculation | `quantstats.stats.*` | 70+ metrics with proper annualization |
| HTML report generation | Template from scratch | Extend `TearsheetReport` | Quantstats integration already working |
| Candle data caching | Custom file I/O | `ParquetDataCache` | Snappy compression, proven pattern |
| JSON encoding | Basic json.dumps | `DecimalEncoder` | Handles Decimal, numpy, etc. |

**Key insight:** Phase 9-10 established all building blocks. The challenge is orchestrating them for shadow validation, not reinventing components.

## Common Pitfalls

### Pitfall 1: Timestamp Precision Mismatch
**What goes wrong:** ShadowSignal uses millisecond timestamps, but comparison with candle timestamps fails
**Why it happens:** Candle timestamps may be in seconds or different precision
**How to avoid:** Always normalize to milliseconds; use explicit conversion functions
**Warning signs:** Empty results when filtering candles by timestamp range

### Pitfall 2: Trailing Stop Simulation Skipping Bars
**What goes wrong:** Trailing stop triggers incorrectly or misses activation
**Why it happens:** Walking through bars without updating trailing stop state properly
**How to avoid:** Maintain trailing_stop_level state; update after each bar if price exceeds activation
**Warning signs:** P&L differs significantly from backtest despite same parameters

### Pitfall 3: Funding Rate Sign Convention
**What goes wrong:** Funding cost adds to P&L instead of subtracting (or vice versa)
**Why it happens:** Positive funding rate means longs pay shorts; sign depends on position direction
**How to avoid:** Document clearly: LONG position with positive rate = pay (subtract), SHORT = receive (add)
**Warning signs:** Shadow P&L systematically better/worse than expected by small consistent amount

### Pitfall 4: Insufficient Trade Count False Confidence
**What goes wrong:** Metrics look good but are statistically meaningless
**Why it happens:** 10-20 trades can have 80% win rate by chance
**How to avoid:** Enforce MIN_TRADES=50 before any metrics are considered valid; clearly mark insufficient data
**Warning signs:** High variance between daily checkpoints; small sample size

### Pitfall 5: Backtest Comparison Period Mismatch
**What goes wrong:** Shadow degradation % misleading
**Why it happens:** Comparing 14-day shadow run to 1-year backtest
**How to avoid:** Compare to same-period backtest metrics; document time period differences
**Warning signs:** Degradation always very high or very low regardless of actual performance

## Code Examples

Verified patterns from existing codebase:

### Fetching Shadow Signals from Database
```python
# Source: shadow_signal_recorder.py pattern
def get_signals_for_validation(
    sql_manager: SQLConnectionManager,
    controller_id: str,
    start_ts: int,
    end_ts: int,
) -> List[ShadowSignal]:
    """Get shadow signals in time range for validation."""
    with sql_manager.get_new_session() as session:
        return (
            session.query(ShadowSignal)
            .filter(ShadowSignal.controller_id == controller_id)
            .filter(ShadowSignal.timestamp >= start_ts)
            .filter(ShadowSignal.timestamp <= end_ts)
            .order_by(ShadowSignal.timestamp.asc())
            .all()
        )
```

### Exit Simulation Using 1-Minute Bars
```python
# Source: Adapted from position_executor_simulator.py
def simulate_exit(
    entry_price: float,
    stop_loss_pct: float,
    take_profit_pct: float,
    time_limit_minutes: int,
    signal_type: str,  # 'long' or 'short'
    trailing_stop_activation: Optional[float],
    trailing_stop_delta: Optional[float],
    candles: pd.DataFrame,  # 1-min OHLCV after entry
) -> ExitResult:
    """Walk through 1-minute bars to find exit condition."""

    side_multiplier = 1 if signal_type == 'long' else -1

    # Calculate barrier prices
    sl_price = entry_price * (1 - stop_loss_pct * side_multiplier)
    tp_price = entry_price * (1 + take_profit_pct * side_multiplier)

    trailing_stop_level = None

    for idx, row in candles.iterrows():
        current_pnl_pct = (row['close'] - entry_price) / entry_price * side_multiplier

        # Check stop loss (use low for long, high for short)
        if signal_type == 'long' and row['low'] <= sl_price:
            return ExitResult(exit_price=sl_price, exit_type='STOP_LOSS', exit_timestamp=row['timestamp'])
        if signal_type == 'short' and row['high'] >= sl_price:
            return ExitResult(exit_price=sl_price, exit_type='STOP_LOSS', exit_timestamp=row['timestamp'])

        # Check take profit
        if signal_type == 'long' and row['high'] >= tp_price:
            return ExitResult(exit_price=tp_price, exit_type='TAKE_PROFIT', exit_timestamp=row['timestamp'])
        if signal_type == 'short' and row['low'] <= tp_price:
            return ExitResult(exit_price=tp_price, exit_type='TAKE_PROFIT', exit_timestamp=row['timestamp'])

        # Update trailing stop if activated
        if trailing_stop_activation and current_pnl_pct >= trailing_stop_activation:
            new_ts_level = current_pnl_pct - trailing_stop_delta
            if trailing_stop_level is None or new_ts_level > trailing_stop_level:
                trailing_stop_level = new_ts_level

        # Check trailing stop
        if trailing_stop_level and current_pnl_pct < trailing_stop_level:
            exit_price = entry_price * (1 + trailing_stop_level * side_multiplier)
            return ExitResult(exit_price=exit_price, exit_type='TRAILING_STOP', exit_timestamp=row['timestamp'])

        # Check time limit
        holding_minutes = (row['timestamp'] - candles.iloc[0]['timestamp']) / (60 * 1000)
        if holding_minutes >= time_limit_minutes:
            return ExitResult(exit_price=row['close'], exit_type='TIME_LIMIT', exit_timestamp=row['timestamp'])

    # Still open (use last close)
    return ExitResult(
        exit_price=candles.iloc[-1]['close'],
        exit_type='STILL_OPEN',
        exit_timestamp=candles.iloc[-1]['timestamp'],
    )
```

### Fetching Historical Funding Rates
```python
# Source: Binance API documentation - GET /fapi/v1/fundingRate
async def fetch_historical_funding_rates(
    trading_pair: str,
    start_time: int,  # milliseconds
    end_time: int,    # milliseconds
    limit: int = 1000,
) -> List[Dict]:
    """Fetch historical funding rates from Binance.

    Endpoint: GET /fapi/v1/fundingRate
    Rate limit: Shares 500/5min/IP with fundingInfo

    Returns:
        List of {symbol, fundingRate, fundingTime, markPrice}
    """
    # Convert pair format: "LINK-USDT" -> "LINKUSDT"
    symbol = trading_pair.replace("-", "")

    params = {
        "symbol": symbol,
        "startTime": start_time,
        "endTime": end_time,
        "limit": limit,
    }

    async with aiohttp.ClientSession() as session:
        async with session.get(
            "https://fapi.binance.com/fapi/v1/fundingRate",
            params=params,
        ) as response:
            return await response.json()
```

### Calculating Metrics with Quantstats
```python
# Source: tearsheet_report.py pattern
def calculate_validation_metrics(pnl_series: pd.Series) -> Dict[str, float]:
    """Calculate validation metrics using quantstats.

    Args:
        pnl_series: Series of daily P&L values (index=date)

    Returns:
        Dict with sharpe_ratio, win_rate, max_drawdown, profit_factor, etc.
    """
    import quantstats as qs

    # Convert P&L to returns
    # Assume $1000 base capital
    base_capital = 1000.0
    returns = pnl_series / base_capital

    # Calculate metrics (periods_per_year=365 for crypto)
    sharpe = qs.stats.sharpe(returns, periods=365)
    win_rate = qs.stats.win_rate(returns)
    max_dd = qs.stats.max_drawdown(returns)
    profit_factor = qs.stats.profit_factor(returns)
    avg_win = qs.stats.avg_win(returns)
    avg_loss = qs.stats.avg_loss(returns)

    return {
        "sharpe_ratio": float(sharpe) if not np.isnan(sharpe) else 0.0,
        "win_rate": float(win_rate) if not np.isnan(win_rate) else 0.0,
        "max_drawdown": abs(float(max_dd)) if not np.isnan(max_dd) else 0.0,
        "profit_factor": float(profit_factor) if not np.isnan(profit_factor) else 0.0,
        "avg_win_loss_ratio": abs(avg_win / avg_loss) if avg_loss != 0 else 0.0,
    }
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Paper trading | Shadow mode with fill probability weighting | Phase 10-11 | More realistic P&L estimates |
| Single-run validation | 14-day continuous with daily checkpoints | v1.2 | Catches drift and regime changes |
| Binary pass/fail | Tiered thresholds with warnings | Phase 11 | Earlier intervention possible |

**Deprecated/outdated:**
- Simple paper trading without slippage: Replaced by fill probability model
- Hourly validation checks: Daily checkpoints provide sufficient granularity with lower overhead

## Open Questions

1. **1-Minute Bar Data Source**
   - What we know: ParquetDataCache exists; Binance API has /fapi/v1/klines
   - What's unclear: Should we pre-fetch all 1m bars or fetch on-demand per signal?
   - Recommendation: Pre-fetch for validation period (14 days * 1440 bars/day = ~20k bars per symbol); cache in parquet

2. **Concurrent Signal Handling**
   - What we know: Multiple signals may be open simultaneously
   - What's unclear: How to handle overlapping position P&L for portfolio metrics
   - Recommendation: Track each signal independently; aggregate weighted P&L for portfolio metrics

3. **Backtest Metrics Source**
   - What we know: Need same-period backtest for comparison
   - What's unclear: Where are historical backtest results stored? Report files only?
   - Recommendation: Run fresh backtest for comparison period, or parse most recent report JSON

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 7.x + pytest-asyncio |
| Config file | test/conftest.py (shared fixtures) |
| Quick run command | `pytest test/controllers/portfolio_management/test_shadow_pnl_calculator.py -x -v` |
| Full suite command | `pytest test/controllers/portfolio_management/ -v --cov=controllers/portfolio_management` |

### Phase Requirements to Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| SHADOW-03 | P&L calculated from signals + price | unit | `pytest test/controllers/portfolio_management/test_shadow_pnl_calculator.py -x` | Wave 0 |
| SHADOW-03 | Fill probability weighting applied | unit | `pytest test/controllers/portfolio_management/test_shadow_pnl_calculator.py::test_fill_probability_weighting -x` | Wave 0 |
| SHADOW-03 | Transaction costs deducted | unit | `pytest test/controllers/portfolio_management/test_shadow_pnl_calculator.py::test_transaction_costs -x` | Wave 0 |
| SHADOW-03 | Funding rates applied | unit | `pytest test/controllers/portfolio_management/test_shadow_pnl_calculator.py::test_funding_rate_application -x` | Wave 0 |
| TEST-01 | Daily checkpoint runs | unit | `pytest test/controllers/portfolio_management/test_validation_checkpoint.py -x` | Wave 0 |
| TEST-01 | Warning alerts generated | unit | `pytest test/controllers/portfolio_management/test_validation_checkpoint.py::test_warning_alerts -x` | Wave 0 |
| TEST-02 | Metrics threshold comparison | unit | `pytest test/controllers/portfolio_management/test_validation_result.py -x` | Wave 0 |
| TEST-02 | validation_result.json output | integration | `pytest test/controllers/portfolio_management/test_validation_result.py::test_json_output -x` | Wave 0 |

### Sampling Rate
- **Per task commit:** `pytest test/controllers/portfolio_management/test_shadow*.py -x -v`
- **Per wave merge:** `pytest test/controllers/portfolio_management/ -v`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `test/controllers/portfolio_management/test_shadow_pnl_calculator.py` - covers SHADOW-03
- [ ] `test/controllers/portfolio_management/test_validation_checkpoint.py` - covers TEST-01
- [ ] `test/controllers/portfolio_management/test_validation_result.py` - covers TEST-02
- [ ] Shared fixtures in existing `conftest.py` - extend with shadow signal fixtures

## Sources

### Primary (HIGH confidence)
- `hummingbot/model/shadow_signal.py` - ShadowSignal ORM schema (25+ fields)
- `hummingbot/strategy_v2/backtesting/executors_simulator/position_executor_simulator.py` - Triple barrier exit logic
- `controllers/portfolio_management/tearsheet_report.py` - Quantstats integration patterns
- `controllers/portfolio_management/slippage_model.py` - Fill probability calculation
- [Binance Funding Rate History API](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Get-Funding-Rate-History) - GET /fapi/v1/fundingRate endpoint

### Secondary (MEDIUM confidence)
- [quantstats GitHub](https://github.com/ranaroussi/quantstats) - Sharpe calculation with periods parameter
- `controllers/portfolio_management/report_exporter.py` - DecimalEncoder JSON pattern
- `controllers/portfolio_management/stress_test_report.py` - HTML report generation pattern

### Tertiary (LOW confidence)
- None - all findings verified with official docs or codebase

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH - All libraries already integrated in project
- Architecture: HIGH - Patterns directly from existing codebase (Phase 9-10)
- Pitfalls: HIGH - Based on actual implementation experience in prior phases

**Research date:** 2026-03-17
**Valid until:** 2026-04-17 (30 days - stable domain, well-defined scope)
