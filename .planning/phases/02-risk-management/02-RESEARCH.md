# Phase 2: Risk Management - Research

**Researched:** 2026-03-11
**Domain:** Risk management for algorithmic trading (stop loss, trailing stops, position sizing, drawdown control)
**Confidence:** HIGH

## Summary

Phase 2 implements capital protection mechanisms for the trading bot using Hummingbot's V2 strategy framework. The existing codebase provides strong foundations: `TripleBarrierConfig` already supports stop loss, take profit, and trailing stop parameters; `PositionExecutor` handles position lifecycle with market order exits; and `pandas-ta` provides ATR calculation via `ta.atr()`. The implementation requires extending `RegimeFlexV1` to dynamically calculate ATR-based barriers, adding Kelly Criterion position sizing, creating a new portfolio drawdown monitor, and building a real-time dashboard.

The V2 framework's executor pattern is well-suited for this work. Key insight: the existing `new_instance_with_adjusted_volatility()` method in `TripleBarrierConfig` provides the exact volatility-scaling mechanism needed for ATR-based stops. Kelly sizing integrates naturally with the `position_size_multiplier` pattern established in Phase 1.

**Primary recommendation:** Implement ATR calculation in `update_processed_data()`, create a `KellySizer` utility class, add a `DrawdownMonitor` component, and extend `format_status()` for dashboard display. Use Half Kelly (50%) as specified, and persist peak equity via SQLite.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- ATR-based stop loss calculation (2x ATR below entry)
- Hard stop using market orders (immediate exit when price hits stop)
- Maximum risk per trade: 2% of portfolio
- Stop adjusts to volatility — tighter in calm markets, wider in volatile
- Fixed 2:1 risk-reward ratio (take profit = 2x stop loss distance)
- Trailing stop activates after position reaches 1:1 profit (1R)
- Trailing delta: 1.5x ATR behind price
- Take profit uses market orders (guaranteed exit at target)
- Trailing stop locks in profits while letting winners run
- Half Kelly sizing (50% of optimal Kelly fraction)
- Win rate and R:R estimated from backtest (50% win rate, 2:1 R:R per Phase 1 results)
- Kelly position size multiplied by MTF multiplier from Phase 1 (stacked)
- No artificial bounds — let Kelly determine position size freely
- Formula: Kelly% = (win_rate * rr - (1 - win_rate)) / rr, then halve it
- Drawdown calculated as peak-to-current equity (track all-time high)
- Alert threshold: 10% drawdown (warning notification)
- Stop threshold: 20% drawdown (halt all new trades)
- Resume threshold: 10% drawdown (auto-resume when drawdown recovers)
- No position reduction at intermediate levels — binary stop/go
- Display daily PnL, current drawdown percentage, trade count
- Visual indicator of portfolio health status (green/yellow/red)

### Claude's Discretion
- ATR period length (typically 14)
- Dashboard UI implementation details
- Exact logging and notification mechanism
- How to persist peak equity across restarts

### Deferred Ideas (OUT OF SCOPE)
None — discussion stayed within phase scope
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| RISK-01 | Bot enforces stop loss on all positions (1-2% max loss per trade) | ATR-based stop calculation with `TripleBarrierConfig.stop_loss`; 2x ATR distance ensures volatility-adjusted 1-2% max loss |
| RISK-02 | Bot sets take profit with minimum 2:1 risk-reward ratio | `TripleBarrierConfig.take_profit` = 2x stop_loss; market order execution via `take_profit_order_type` |
| RISK-03 | Bot uses adaptive position sizing (Kelly Criterion or Half Kelly) | Kelly formula: `(W*R - L)/R * 0.5`; integrates with MTF multiplier from Phase 1 |
| RISK-04 | Portfolio enforces max drawdown limit (20% for aggressive) | New `DrawdownMonitor` component tracks peak equity; halts trading at 20% drawdown |
| RISK-05 | Bot implements trailing stop loss (volatility-adjusted) | `TrailingStop(activation_price=1.0, trailing_delta=1.5*ATR)`; existing executor support |
| RISK-06 | Real-time monitoring shows daily PnL, drawdown, and trade count | `format_status()` override with colored health indicators |
</phase_requirements>

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| pandas-ta | (installed) | ATR calculation via `ta.atr()` | Already used in codebase (pmm_dynamic, regime_flex_v1); mature, well-tested |
| pydantic | v2 | Configuration validation | Project standard for all V2 configs |
| SQLAlchemy | (installed) | Peak equity persistence | Project database layer; already used for trade history |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| numpy | (installed) | Numerical calculations | Kelly formula, drawdown math |
| pandas | (installed) | DataFrame operations | ATR series, equity tracking |
| decimal | stdlib | Precise financial math | Position sizes, prices, percentages |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| pandas-ta ATR | Manual ATR calculation | pandas-ta is already imported and battle-tested; manual adds complexity |
| SQLite persistence | JSON file | SQLite provides ACID transactions, already in stack, handles concurrent access |
| format_status() | Separate dashboard | format_status() is the established Hummingbot pattern; consistent UX |

**Installation:**
No new packages required. All dependencies already in Hummingbot environment.

## Architecture Patterns

### Recommended Project Structure
```
controllers/directional_trading/
├── regime_flex_v1.py             # Extend with ATR-based barriers
├── risk_utils/
│   ├── __init__.py
│   ├── atr_calculator.py         # ATR calculation helper
│   ├── kelly_sizer.py            # Kelly Criterion sizing
│   └── drawdown_monitor.py       # Portfolio drawdown tracking
```

### Pattern 1: ATR-Based Dynamic Barriers
**What:** Calculate stop loss and take profit distances using ATR from current candle data
**When to use:** Every time a new position is opened
**Example:**
```python
# Source: Based on hummingbot/strategy_v2/executors/position_executor/data_types.py
# and pmm_dynamic.py NATR usage pattern

def calculate_atr_barriers(df: pd.DataFrame, atr_length: int = 14) -> dict:
    """Calculate ATR-based stop loss and take profit."""
    import pandas_ta as ta

    atr = ta.atr(df["high"], df["low"], df["close"], length=atr_length)
    current_atr = atr.iloc[-1]
    current_price = df["close"].iloc[-1]

    # Per user decision: 2x ATR for stop loss
    stop_loss_distance = 2.0 * current_atr / current_price
    # Per user decision: 2:1 R:R ratio
    take_profit_distance = 2.0 * stop_loss_distance
    # Per user decision: 1.5x ATR for trailing delta
    trailing_delta = 1.5 * current_atr / current_price

    return {
        "stop_loss": Decimal(str(stop_loss_distance)),
        "take_profit": Decimal(str(take_profit_distance)),
        "trailing_stop": TrailingStop(
            activation_price=Decimal(str(stop_loss_distance)),  # 1R profit
            trailing_delta=Decimal(str(trailing_delta))
        )
    }
```

### Pattern 2: Kelly Criterion Position Sizing
**What:** Calculate optimal position size based on win rate and risk-reward ratio
**When to use:** Before creating executor config
**Example:**
```python
# Source: Kelly formula from Wikipedia and trading literature

def calculate_half_kelly(win_rate: float, reward_risk_ratio: float) -> float:
    """Calculate Half Kelly fraction for position sizing.

    Formula: Kelly% = (W * R - L) / R where:
    - W = win rate (decimal)
    - L = loss rate (1 - W)
    - R = reward/risk ratio

    Returns Half Kelly (50% of full Kelly) for safety.
    """
    loss_rate = 1.0 - win_rate
    kelly_full = (win_rate * reward_risk_ratio - loss_rate) / reward_risk_ratio
    kelly_half = kelly_full * 0.5
    return max(0.0, kelly_half)  # Ensure non-negative

# Example with Phase 1 backtest results (50% win rate, 2:1 R:R):
# kelly_full = (0.5 * 2.0 - 0.5) / 2.0 = 0.25 = 25%
# kelly_half = 0.125 = 12.5%
```

### Pattern 3: Drawdown Monitor State Machine
**What:** Track peak equity and enforce trading halt at drawdown threshold
**When to use:** Every tick, before allowing new positions
**Example:**
```python
# Source: Standard drawdown calculation pattern

class DrawdownState(Enum):
    TRADING = "trading"      # Normal operation
    WARNING = "warning"      # 10% drawdown, alert only
    HALTED = "halted"        # 20% drawdown, no new trades

class DrawdownMonitor:
    def __init__(self, alert_threshold: float = 0.10, halt_threshold: float = 0.20,
                 resume_threshold: float = 0.10):
        self.peak_equity: Decimal = Decimal("0")
        self.alert_threshold = alert_threshold
        self.halt_threshold = halt_threshold
        self.resume_threshold = resume_threshold
        self.state = DrawdownState.TRADING

    def update(self, current_equity: Decimal) -> DrawdownState:
        """Update peak equity and return current state."""
        # Update peak if new high
        if current_equity > self.peak_equity:
            self.peak_equity = current_equity

        # Calculate drawdown
        if self.peak_equity > 0:
            drawdown = (self.peak_equity - current_equity) / self.peak_equity
        else:
            drawdown = Decimal("0")

        # State transitions (per user decision: binary stop/go)
        if self.state == DrawdownState.HALTED:
            # Resume only when drawdown recovers to resume_threshold
            if drawdown <= Decimal(str(self.resume_threshold)):
                self.state = DrawdownState.TRADING
        else:
            if drawdown >= Decimal(str(self.halt_threshold)):
                self.state = DrawdownState.HALTED
            elif drawdown >= Decimal(str(self.alert_threshold)):
                self.state = DrawdownState.WARNING
            else:
                self.state = DrawdownState.TRADING

        return self.state

    @property
    def drawdown_pct(self) -> Decimal:
        """Current drawdown as percentage."""
        if self.peak_equity > 0 and hasattr(self, '_last_equity'):
            return (self.peak_equity - self._last_equity) / self.peak_equity
        return Decimal("0")
```

### Pattern 4: Format Status Dashboard
**What:** Override `format_status()` to display risk metrics
**When to use:** When `status --live` command runs
**Example:**
```python
# Source: Based on scripts/basic/format_status_example.py

def format_status(self) -> str:
    """Display risk management dashboard."""
    lines = []

    # Health indicator (per user decision: green/yellow/red)
    state = self.drawdown_monitor.state
    if state == DrawdownState.TRADING:
        health = "[GREEN] TRADING"
    elif state == DrawdownState.WARNING:
        health = "[YELLOW] WARNING"
    else:
        health = "[RED] HALTED"

    lines.append(f"Portfolio Health: {health}")
    lines.append(f"Current Drawdown: {self.drawdown_monitor.drawdown_pct * 100:.2f}%")
    lines.append(f"Peak Equity: ${self.drawdown_monitor.peak_equity:.2f}")
    lines.append(f"Daily PnL: ${self.daily_pnl:.2f}")
    lines.append(f"Trade Count (today): {self.trade_count}")

    return "\n".join(lines)
```

### Anti-Patterns to Avoid
- **Hardcoded stop distances:** Don't use fixed percentage stops; ATR adapts to volatility
- **Full Kelly betting:** Always use Half Kelly or less; full Kelly is too aggressive
- **Ignoring slippage on stops:** Use market orders for guaranteed exit (already enforced by PositionExecutor)
- **Resetting peak equity on restart:** Must persist to SQLite to maintain accurate drawdown tracking
- **Blocking signals vs adjusting size:** Kelly/MTF multipliers adjust size; don't block valid signals

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| ATR calculation | Manual TR/ATR math | `pandas_ta.atr()` | Edge cases with gaps, proper EMA smoothing |
| Order execution | Direct exchange API | `PositionExecutor` | Handles retries, partial fills, failure recovery |
| Stop/TP management | Manual price monitoring | `TripleBarrierConfig` | Built-in barrier control, trailing stop support |
| Database persistence | Raw file I/O | SQLAlchemy models | ACID transactions, connection pooling |
| Status display | Print statements | `format_status()` | Integrates with Hummingbot CLI, live updates |

**Key insight:** Hummingbot's V2 framework already handles the hard parts of order management. Focus implementation effort on the risk calculation logic (ATR, Kelly), not order lifecycle.

## Common Pitfalls

### Pitfall 1: ATR Period Mismatch
**What goes wrong:** Using different ATR periods for stop calculation vs trailing stop
**Why it happens:** Copy-paste errors, unclear parameter naming
**How to avoid:** Single `atr_length` parameter used consistently across all calculations
**Warning signs:** Trailing stop triggers too early/late relative to initial stop

### Pitfall 2: Kelly Fraction > 1.0
**What goes wrong:** Position size exceeds 100% of portfolio (leveraged Kelly)
**Why it happens:** High win rate + high R:R produces Kelly > 1.0
**How to avoid:** Half Kelly caps at 50% of optimal; user decided "no artificial bounds" but Half Kelly naturally limits
**Warning signs:** Unusually large position sizes, single trade consuming entire margin

### Pitfall 3: Drawdown Hysteresis
**What goes wrong:** Rapid oscillation between HALTED and TRADING states
**Why it happens:** Resume threshold too close to halt threshold
**How to avoid:** User specified 10% resume vs 20% halt (good separation)
**Warning signs:** Log spam showing rapid state changes, orders being cancelled/recreated

### Pitfall 4: Peak Equity Loss on Restart
**What goes wrong:** Peak equity resets to 0, immediately shows 0% drawdown
**Why it happens:** No persistence, in-memory only
**How to avoid:** Store peak equity in SQLite; load on startup
**Warning signs:** After restart, drawdown shows 0% despite prior losses

### Pitfall 5: Stop Loss Distance > 2% Portfolio
**What goes wrong:** Single trade can lose more than 2% despite "2% max loss" rule
**Why it happens:** ATR-based stop not scaled to position size
**How to avoid:** Position size = (2% of portfolio) / (stop_loss_distance * entry_price)
**Warning signs:** Actual losses exceeding 2% of portfolio on single trades

### Pitfall 6: Trailing Stop Activating Immediately
**What goes wrong:** Trailing stop activates at entry, immediately trailing
**Why it happens:** activation_price set too low (should be 1R = stop_loss_distance)
**How to avoid:** `activation_price = stop_loss_distance` ensures 1:1 profit before trailing
**Warning signs:** Positions closed early with small profits, not letting winners run

## Code Examples

Verified patterns from official sources:

### ATR Calculation with pandas-ta
```python
# Source: pandas_ta documentation and pmm_dynamic.py pattern
import pandas_ta as ta

# In update_processed_data():
df = self.market_data_provider.get_candles_df(...)
atr = ta.atr(df["high"], df["low"], df["close"], length=self.config.atr_length)
self.processed_data["atr"] = float(atr.iloc[-1])
```

### TripleBarrierConfig with Trailing Stop
```python
# Source: hummingbot/strategy_v2/executors/position_executor/data_types.py
from hummingbot.strategy_v2.executors.position_executor.data_types import (
    TrailingStop, TripleBarrierConfig
)

config = TripleBarrierConfig(
    stop_loss=Decimal("0.02"),           # 2% stop loss
    take_profit=Decimal("0.04"),          # 4% take profit (2:1 R:R)
    time_limit=60 * 60,                   # 1 hour time limit
    trailing_stop=TrailingStop(
        activation_price=Decimal("0.02"), # Activate at 1R (2%)
        trailing_delta=Decimal("0.015")   # Trail by 1.5% (1.5x ATR equiv)
    ),
    open_order_type=OrderType.MARKET,
    take_profit_order_type=OrderType.MARKET,  # Per user decision
    stop_loss_order_type=OrderType.MARKET,    # Hard stop
    time_limit_order_type=OrderType.MARKET
)
```

### Position Size with Kelly + MTF Multiplier
```python
# Source: Phase 1 RegimeFlexV1 pattern, extended with Kelly

def calculate_position_size(self, price: Decimal) -> Decimal:
    """Calculate position size using Kelly * MTF multiplier."""
    # Base amount from config
    base_amount = self.config.total_amount_quote / price / Decimal(self.config.max_executors_per_side)

    # Kelly fraction (Half Kelly per user decision)
    kelly_fraction = self.calculate_half_kelly(
        win_rate=0.50,      # From Phase 1 backtest
        reward_risk_ratio=2.0  # 2:1 R:R
    )

    # MTF multiplier from Phase 1
    mtf_multiplier = self.processed_data.get("position_size_multiplier", 1.0)

    # Stack multipliers
    adjusted_amount = base_amount * Decimal(str(kelly_fraction)) * Decimal(str(mtf_multiplier))

    return adjusted_amount
```

### Drawdown Check Before Position Creation
```python
# Source: Standard risk management pattern

def create_actions_proposal(self) -> List[ExecutorAction]:
    """Create actions with drawdown check."""
    # Check drawdown state FIRST
    current_equity = self.get_current_equity()
    state = self.drawdown_monitor.update(current_equity)

    if state == DrawdownState.HALTED:
        self.logger().warning("Trading halted: 20% drawdown threshold reached")
        return []  # No new positions

    if state == DrawdownState.WARNING:
        self.logger().info("Warning: 10% drawdown threshold reached")

    # Continue with normal signal processing
    return super().create_actions_proposal()
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Fixed percentage stops | ATR-based volatility-adjusted stops | ~2020 | Better adaptation to market conditions |
| Full Kelly | Half/Quarter Kelly | Well-established | Reduces variance, similar long-term growth |
| Manual position management | PositionExecutor with TripleBarrier | Hummingbot V2 | Automated lifecycle, less code |
| Static spreads | NATR-based dynamic spreads | pmm_dynamic | Better market adaptation |

**Deprecated/outdated:**
- Fixed percentage stops: Replaced by ATR-based volatility-adjusted stops
- Manual trailing stop implementation: `PositionExecutor.control_trailing_stop()` handles this

## Open Questions

1. **Peak Equity Storage Location**
   - What we know: SQLAlchemy ORM available, SQLite database used for trade history
   - What's unclear: Best table/model to use, whether to create new table
   - Recommendation: Create simple `RiskState` table with columns: `id`, `peak_equity`, `updated_at`

2. **Multi-Asset Portfolio Equity**
   - What we know: Phase 2 focuses on single-asset directional trading
   - What's unclear: How to aggregate equity across multiple trading pairs
   - Recommendation: Track per-connector equity; sum for portfolio drawdown

3. **Backtest Integration for Drawdown**
   - What we know: Backtester calculates `max_drawdown_pct` in results
   - What's unclear: Whether drawdown monitor should affect backtest behavior
   - Recommendation: Skip drawdown halt in backtesting (compute metrics only, don't affect signals)

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest + pytest-asyncio |
| Config file | pyproject.toml (`[tool.pytest.ini_options]`) |
| Quick run command | `pytest test/controllers/directional_trading/ -x -q` |
| Full suite command | `make test` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| RISK-01 | ATR-based stop loss calculation | unit | `pytest test/controllers/directional_trading/test_atr_barriers.py::test_stop_loss_calculation -x` | No - Wave 0 |
| RISK-01 | Stop loss <= 2% of portfolio | unit | `pytest test/controllers/directional_trading/test_atr_barriers.py::test_max_loss_limit -x` | No - Wave 0 |
| RISK-02 | Take profit = 2x stop loss | unit | `pytest test/controllers/directional_trading/test_atr_barriers.py::test_risk_reward_ratio -x` | No - Wave 0 |
| RISK-03 | Half Kelly calculation | unit | `pytest test/controllers/directional_trading/test_kelly_sizer.py::test_half_kelly -x` | No - Wave 0 |
| RISK-03 | Kelly * MTF multiplier stacking | unit | `pytest test/controllers/directional_trading/test_kelly_sizer.py::test_multiplier_stacking -x` | No - Wave 0 |
| RISK-04 | Drawdown state transitions | unit | `pytest test/controllers/directional_trading/test_drawdown_monitor.py::test_state_transitions -x` | No - Wave 0 |
| RISK-04 | Trading halt at 20% drawdown | unit | `pytest test/controllers/directional_trading/test_drawdown_monitor.py::test_halt_threshold -x` | No - Wave 0 |
| RISK-05 | Trailing stop activation at 1R | unit | `pytest test/controllers/directional_trading/test_atr_barriers.py::test_trailing_activation -x` | No - Wave 0 |
| RISK-05 | Trailing delta = 1.5x ATR | unit | `pytest test/controllers/directional_trading/test_atr_barriers.py::test_trailing_delta -x` | No - Wave 0 |
| RISK-06 | Dashboard format_status output | unit | `pytest test/controllers/directional_trading/test_risk_dashboard.py::test_format_status -x` | No - Wave 0 |
| RISK-06 | Health indicator colors | unit | `pytest test/controllers/directional_trading/test_risk_dashboard.py::test_health_indicators -x` | No - Wave 0 |

### Sampling Rate
- **Per task commit:** `pytest test/controllers/directional_trading/ -x -q`
- **Per wave merge:** `make test`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `test/controllers/directional_trading/test_atr_barriers.py` — covers RISK-01, RISK-02, RISK-05
- [ ] `test/controllers/directional_trading/test_kelly_sizer.py` — covers RISK-03
- [ ] `test/controllers/directional_trading/test_drawdown_monitor.py` — covers RISK-04
- [ ] `test/controllers/directional_trading/test_risk_dashboard.py` — covers RISK-06
- [ ] Existing `conftest.py` has needed fixtures — no additional fixtures required

## Sources

### Primary (HIGH confidence)
- Hummingbot codebase: `hummingbot/strategy_v2/executors/position_executor/data_types.py` — TripleBarrierConfig, TrailingStop definitions
- Hummingbot codebase: `hummingbot/strategy_v2/executors/position_executor/position_executor.py` — control_trailing_stop(), control_stop_loss() implementation
- Hummingbot codebase: `controllers/market_making/pmm_dynamic.py` — NATR usage pattern with pandas-ta
- Hummingbot codebase: `hummingbot/strategy_v2/controllers/directional_trading_controller_base.py` — DirectionalTradingControllerConfigBase, triple_barrier_config property
- [Hummingbot Position Executor Documentation](https://hummingbot.org/v2-strategies/executors/positionexecutor/) — Triple Barrier Method

### Secondary (MEDIUM confidence)
- [pandas-ta ATR function](https://tradingstrategy.ai/docs/api/technical-analysis/volatility/help/pandas_ta.volatility.atr.html) — ATR API reference
- [Kelly Criterion Wikipedia](https://en.wikipedia.org/wiki/Kelly_criterion) — Half Kelly recommendation
- [PyQuant News Kelly Criterion](https://www.pyquantnews.com/the-pyquant-newsletter/use-kelly-criterion-optimal-position-sizing) — Python implementation
- [TrendSpider ATR Trailing Stops](https://trendspider.com/learning-center/atr-trailing-stops-a-guide-to-better-risk-management/) — ATR multiplier best practices
- [LuxAlgo ATR Stop Loss Strategies](https://www.luxalgo.com/blog/5-atr-stop-loss-strategies-for-risk-control/) — ATR-based risk control

### Tertiary (LOW confidence)
- None — all findings verified with primary or secondary sources

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all libraries already in codebase, patterns established
- Architecture: HIGH — extends existing V2 patterns (TripleBarrierConfig, DirectionalTradingControllerBase)
- Pitfalls: HIGH — derived from codebase analysis and established trading risk management literature

**Research date:** 2026-03-11
**Valid until:** 2026-04-11 (30 days — stable domain, no breaking changes expected)
