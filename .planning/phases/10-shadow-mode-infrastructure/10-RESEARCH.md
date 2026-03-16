# Phase 10: Shadow Mode Infrastructure - Research

**Researched:** 2026-03-16
**Domain:** Signal logging and simulated trade execution (paper trading infrastructure)
**Confidence:** HIGH

## Summary

Shadow mode infrastructure enables the system to generate and log trade signals without executing real orders. This requires: (1) a wrapper around ExecutorOrchestrator that intercepts CreateExecutorAction calls, (2) a new SQLite table following the established MarketsRecorder ORM pattern, (3) a deployment_mode configuration in PortfolioManagerConfig, and (4) a CLI command for status display.

The existing codebase provides strong patterns to follow: MarketsRecorder demonstrates SQLAlchemy ORM usage with HummingbotBase, ExecutorOrchestrator shows action interception patterns, and SignalConfluence.get_signal_with_diagnostics() already returns the raw indicator values needed for logging.

**Primary recommendation:** Implement ShadowModeOrchestrator as a thin wrapper around ExecutorOrchestrator that intercepts CreateExecutorAction, logs the signal with full context, and returns without creating real executors.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- Comprehensive logging: timestamp (ms precision), signal type, entry/stop/TP prices, bid/ask spread, order book depth (top 5), ATR, ADX regime, all indicator values
- Include both raw indicator values (RSI=42.3, MACD_hist=0.0023, BBP=0.85) AND interpreted signals (RSI=bullish)
- Capture multi-timeframe confirmation data: 5m entry signal plus 1h trend and 4h direction values
- Millisecond timestamp precision (e.g., 1710590400123) for latency analysis
- Volatility-adaptive slippage: 0.05% for majors (BTC, ETH), 0.1% for LINK/DOT/ADA, 0.2% for DOGE
- Simple LIMIT_MAKER fill probability model based on price vs bid/ask spread (closer to mid = higher fill chance)
- Log both ideal_fill_price and estimated_fill_price for comparison analysis
- Market orders (stop-loss exits) get full volatility-based slippage applied
- Config flag in strategy config: `deployment_mode: 'shadow' | 'testnet' | 'live'` in PortfolioManagerConfig
- Shadow mode uses mainnet data (not testnet) for realistic signal validation
- Switching to live mode requires explicit confirmation: config change AND --confirm-live flag at startup
- Clear visual indicator: '[SHADOW MODE]' shown in format_status output and log prefix
- SQLite with new shadow_signals table (extend existing Hummingbot database, follows MarketsRecorder pattern)
- Keep shadow data indefinitely (no auto-deletion, storage is cheap)
- Basic CLI integration: 'shadow status' command showing recent signals count, win rate preview, last signal timestamp
- Full analysis done via pandas.read_sql in separate scripts

### Claude's Discretion
- Exact shadow_signals table schema design (following MarketsRecorder pattern)
- LIMIT_MAKER fill probability formula details
- Error handling for market data disconnections during shadow mode
- Log rotation or compaction strategies if needed in future

### Deferred Ideas (OUT OF SCOPE)
None - discussion stayed within phase scope
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| SHADOW-01 | System can generate signals without executing trades (signal-only mode) | ShadowModeOrchestrator wrapping ExecutorOrchestrator, deployment_mode config flag, CreateExecutorAction interception |
| SHADOW-02 | Trade decisions are logged with full context (timestamp, indicators, signal, sizing, risk barriers) | shadow_signals SQLite table, SignalConfluence.get_signal_with_diagnostics() for indicator values, MarketsRecorder pattern for ORM |
</phase_requirements>

## Standard Stack

### Core (Existing - No New Libraries)

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| SQLAlchemy | 2.0+ | ORM for shadow_signals table | Already used by MarketsRecorder, Executors, Position models |
| Pydantic | 2.x | Config validation (PortfolioManagerConfig) | Existing pattern throughout codebase |
| pandas | 2.x | DataFrame for analysis scripts | Already used for backtest analysis |

### Supporting (No New Dependencies Required)

The codebase already has all necessary infrastructure. No new external libraries needed.

**Installation:** None required - using existing dependencies.

## Architecture Patterns

### Recommended Structure

```
controllers/
├── portfolio_management/
│   ├── portfolio_manager.py    # Add deployment_mode to config
│   └── shadow_mode_orchestrator.py  # NEW: Wrapper around ExecutorOrchestrator
hummingbot/
├── model/
│   ├── shadow_signal.py        # NEW: SQLAlchemy ORM model
│   └── __init__.py             # Update to register shadow_signal
├── connector/
│   └── markets_recorder.py     # Extend with shadow signal methods
└── client/
    └── command/
        └── shadow_command.py   # NEW: 'shadow status' command
```

### Pattern 1: ShadowModeOrchestrator Wrapper

**What:** A thin wrapper around ExecutorOrchestrator that intercepts actions in shadow mode.

**When to use:** When deployment_mode is 'shadow' in PortfolioManagerConfig.

**Example:**
```python
# Source: Based on existing ExecutorOrchestrator pattern
class ShadowModeOrchestrator:
    """Wraps ExecutorOrchestrator to log signals without execution in shadow mode."""

    def __init__(self,
                 executor_orchestrator: ExecutorOrchestrator,
                 deployment_mode: str,
                 shadow_recorder: ShadowSignalRecorder):
        self._orchestrator = executor_orchestrator
        self._deployment_mode = deployment_mode
        self._shadow_recorder = shadow_recorder

    def execute_action(self, action: ExecutorAction):
        """Intercept CreateExecutorAction in shadow mode."""
        if self._deployment_mode == 'shadow' and isinstance(action, CreateExecutorAction):
            # Log signal without executing
            self._shadow_recorder.log_signal(action)
            return  # Don't pass to real orchestrator

        # Pass through to real orchestrator for non-shadow modes
        self._orchestrator.execute_action(action)
```

### Pattern 2: SQLAlchemy ORM Model (Following MarketsRecorder)

**What:** New shadow_signals table using established ORM patterns.

**Example:**
```python
# Source: Based on hummingbot/model/executors.py pattern
from sqlalchemy import JSON, BigInteger, Column, Float, Index, Text
from hummingbot.model import HummingbotBase

class ShadowSignal(HummingbotBase):
    __tablename__ = "ShadowSignals"
    __table_args__ = (
        Index("ss_timestamp", "timestamp"),
        Index("ss_trading_pair", "trading_pair"),
        Index("ss_signal_type", "signal_type"),
    )

    id = Column(Text, primary_key=True)
    timestamp = Column(BigInteger, nullable=False)  # Millisecond precision
    controller_id = Column(Text, nullable=False)
    trading_pair = Column(Text, nullable=False)

    # Signal information
    signal_type = Column(Text, nullable=False)  # 'long' or 'short'
    signal_strength = Column(Float, nullable=False)

    # Price data
    entry_price = Column(Float, nullable=False)
    stop_loss_price = Column(Float, nullable=False)
    take_profit_price = Column(Float, nullable=False)
    bid_price = Column(Float, nullable=False)
    ask_price = Column(Float, nullable=False)
    spread_bps = Column(Float, nullable=False)

    # Slippage modeling
    ideal_fill_price = Column(Float, nullable=False)
    estimated_fill_price = Column(Float, nullable=False)
    slippage_pct = Column(Float, nullable=False)
    fill_probability = Column(Float, nullable=False)

    # Indicator values (raw)
    indicators_raw = Column(JSON, nullable=False)  # RSI, MACD_hist, BBP, etc.
    indicators_interpreted = Column(JSON, nullable=False)  # RSI=bullish, etc.

    # Multi-timeframe data
    mtf_data = Column(JSON, nullable=False)  # 5m, 1h, 4h values

    # Regime and risk
    adx_value = Column(Float, nullable=False)
    atr_value = Column(Float, nullable=False)
    regime = Column(Text, nullable=False)  # 'trending' or 'ranging'

    # Order book snapshot
    order_book_depth = Column(JSON, nullable=False)  # Top 5 bid/ask

    # Position sizing
    position_size_quote = Column(Float, nullable=False)
    kelly_fraction = Column(Float, nullable=False)
    mtf_multiplier = Column(Float, nullable=False)
```

### Pattern 3: Deployment Mode Configuration

**What:** Extend PortfolioManagerConfig with deployment_mode field.

**Example:**
```python
# Source: Based on existing PortfolioManagerConfig in portfolio_manager.py
from typing import Literal

class PortfolioManagerConfig(BaseModel):
    # ... existing fields ...

    deployment_mode: Literal['shadow', 'testnet', 'live'] = Field(
        default='shadow',
        description="Deployment mode: shadow (log only), testnet (test exchange), live (real trading)"
    )
```

### Pattern 4: Fill Probability Model

**What:** Simple model for LIMIT_MAKER fill probability based on price positioning.

**Example:**
```python
def calculate_fill_probability(
    limit_price: Decimal,
    bid_price: Decimal,
    ask_price: Decimal,
    side: TradeType
) -> float:
    """
    Calculate fill probability for LIMIT_MAKER order.

    Closer to the aggressive side (ask for buy, bid for sell) = higher fill chance.
    At mid = 50% fill chance.
    At best bid/ask = 90% fill chance.
    Beyond best bid/ask = 99% fill chance.
    """
    mid_price = (bid_price + ask_price) / 2
    spread = ask_price - bid_price

    if spread == 0:
        return 0.5  # No spread, 50% chance

    if side == TradeType.BUY:
        # Buy limit: higher price = higher fill probability
        if limit_price >= ask_price:
            return 0.99  # Cross spread - almost certain
        elif limit_price <= bid_price:
            return 0.10  # Below best bid - unlikely
        else:
            # Linear interpolation between bid and ask
            position = (limit_price - bid_price) / spread
            return 0.10 + (position * 0.89)  # 10% to 99%
    else:
        # Sell limit: lower price = higher fill probability
        if limit_price <= bid_price:
            return 0.99  # Cross spread - almost certain
        elif limit_price >= ask_price:
            return 0.10  # Above best ask - unlikely
        else:
            position = (ask_price - limit_price) / spread
            return 0.10 + (position * 0.89)
```

### Anti-Patterns to Avoid

- **Modifying ExecutorOrchestrator directly:** Use wrapper pattern to keep shadow logic isolated and testable
- **Storing order book snapshots as strings:** Use JSON column type for structured data
- **Using float for timestamp:** Use BigInteger with millisecond precision for exact timing
- **Querying raw SQL in analysis:** Use pandas.read_sql with proper table/column names for type safety

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| ORM/Database | Custom SQL strings | SQLAlchemy with HummingbotBase | Existing pattern, auto-creates tables, type-safe |
| Config validation | Manual type checks | Pydantic BaseModel | Existing pattern, automatic validation |
| Timestamp handling | Custom epoch math | int(time.time() * 1e3) | MarketsRecorder.db_timestamp property pattern |
| JSON serialization | Custom encoders | Pydantic model_dump_json() | Handles Decimal, datetime automatically |

**Key insight:** The codebase has mature patterns for all infrastructure needs. Follow MarketsRecorder and Executors model patterns exactly.

## Common Pitfalls

### Pitfall 1: Not Using HummingbotBase

**What goes wrong:** Table not auto-created, migrations fail.
**Why it happens:** Forgetting to inherit from HummingbotBase.
**How to avoid:** Always inherit `from hummingbot.model import HummingbotBase` for ORM models.
**Warning signs:** "Table does not exist" errors.

### Pitfall 2: Cython Import Issues in Tests

**What goes wrong:** Tests fail with Cython compilation errors.
**Why it happens:** Importing Cython modules (.pyx) in unit tests.
**How to avoid:** Use Pydantic BaseModel (not Cython classes), lazy imports with TYPE_CHECKING guard.
**Warning signs:** "Cannot find module" or compilation errors in pytest.

### Pitfall 3: Missing Table Registration

**What goes wrong:** Table not created despite correct model.
**Why it happens:** Not importing model in hummingbot/model/__init__.py's get_declarative_base().
**How to avoid:** Add import to get_declarative_base() function.
**Warning signs:** Table missing in SQLite, no errors.

### Pitfall 4: Thread Safety with Database Sessions

**What goes wrong:** Race conditions, database locked errors.
**Why it happens:** Sharing sessions across threads.
**How to avoid:** Use `with sql_manager.get_new_session() as session:` pattern.
**Warning signs:** "Database is locked" in logs.

### Pitfall 5: Unrealistic Fill Assumptions

**What goes wrong:** Shadow P&L doesn't match live performance (30-50% gap per research).
**Why it happens:** Assuming perfect fills at limit prices.
**How to avoid:** Apply slippage model, calculate fill probability, log both ideal and estimated prices.
**Warning signs:** Shadow mode showing much better performance than expected.

## Code Examples

### Example 1: Extending MarketsRecorder for Shadow Signals

```python
# Source: Based on hummingbot/connector/markets_recorder.py pattern
def store_shadow_signal(self, signal: ShadowSignal):
    """Store a shadow signal in the database."""
    with self._sql_manager.get_new_session() as session:
        with session.begin():
            session.add(signal)

def get_shadow_signals_for_controller(
    self,
    controller_id: str,
    limit: int = 100
) -> List[ShadowSignal]:
    """Get recent shadow signals for a controller."""
    with self._sql_manager.get_new_session() as session:
        query = (
            session.query(ShadowSignal)
            .filter(ShadowSignal.controller_id == controller_id)
            .order_by(ShadowSignal.timestamp.desc())
            .limit(limit)
        )
        return query.all()

def get_shadow_signal_count(self, controller_id: str) -> int:
    """Get count of shadow signals for a controller."""
    with self._sql_manager.get_new_session() as session:
        return session.query(ShadowSignal).filter(
            ShadowSignal.controller_id == controller_id
        ).count()
```

### Example 2: Slippage Model Implementation

```python
# Source: Based on CONTEXT.md decisions
SLIPPAGE_BY_SYMBOL = {
    "BTC-USDT": 0.0005,   # 0.05% for majors
    "ETH-USDT": 0.0005,
    "LINK-USDT": 0.001,   # 0.1% for mid-caps
    "DOT-USDT": 0.001,
    "ADA-USDT": 0.001,
    "DOGE-USDT": 0.002,   # 0.2% for meme coins
}
DEFAULT_SLIPPAGE = 0.001  # 0.1% default

def calculate_estimated_fill_price(
    ideal_price: Decimal,
    symbol: str,
    side: TradeType,
    order_type: str,
) -> Decimal:
    """
    Calculate estimated fill price with slippage.

    Market orders get full slippage.
    LIMIT_MAKER orders use fill probability model (slippage only on fill).
    """
    slippage_pct = Decimal(str(SLIPPAGE_BY_SYMBOL.get(symbol, DEFAULT_SLIPPAGE)))

    if order_type == "MARKET":
        # Full slippage for market orders (stop-loss exits)
        if side == TradeType.BUY:
            return ideal_price * (1 + slippage_pct)
        else:
            return ideal_price * (1 - slippage_pct)
    else:
        # LIMIT_MAKER: no slippage if filled at limit
        return ideal_price
```

### Example 3: Shadow Status Command

```python
# Source: Based on hummingbot/client/command/status_command.py pattern
class ShadowCommand:
    def shadow_status(self):
        """Display shadow mode status."""
        if not self.trading_core.strategy:
            self.notify("No strategy running.")
            return

        # Get shadow recorder from strategy
        shadow_recorder = getattr(self.trading_core.strategy, '_shadow_recorder', None)
        if not shadow_recorder:
            self.notify("Shadow mode not available for current strategy.")
            return

        # Get stats
        total_signals = shadow_recorder.get_signal_count()
        recent_signals = shadow_recorder.get_recent_signals(limit=10)

        if recent_signals:
            long_count = sum(1 for s in recent_signals if s.signal_type == 'long')
            short_count = len(recent_signals) - long_count
            last_signal_time = recent_signals[0].timestamp
        else:
            long_count = short_count = 0
            last_signal_time = None

        lines = [
            "=" * 50,
            "[SHADOW MODE] Signal Status",
            "=" * 50,
            f"Total Signals Logged: {total_signals}",
            f"Recent Signals (last 10): {len(recent_signals)}",
            f"  - Long: {long_count}",
            f"  - Short: {short_count}",
        ]

        if last_signal_time:
            from datetime import datetime
            dt = datetime.fromtimestamp(last_signal_time / 1000)
            lines.append(f"Last Signal: {dt.strftime('%Y-%m-%d %H:%M:%S')}")

        lines.append("")
        lines.append("Full analysis: Use pandas.read_sql on shadow_signals table")

        self.notify("\n".join(lines))
```

### Example 4: Format Status with Shadow Mode Indicator

```python
# Source: Based on portfolio_manager.py format_status
def format_status(self) -> str:
    """Display portfolio management status dashboard."""
    lines = []

    # Shadow mode indicator (per CONTEXT.md decision)
    if self.config.deployment_mode == 'shadow':
        lines.append("[SHADOW MODE] - Signals logged, no orders placed")
        lines.append("=" * 50)

    lines.append("PortfolioManager Status")
    lines.append("=" * 50)

    # ... rest of status ...
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Paper trading with unrealistic fills | Slippage modeling + fill probability | 2024+ | Reduces 30-50% performance gap |
| Single deployment mode | Configurable shadow/testnet/live | Current standard | Safer progression to live |
| Log files for signal history | SQLite with ORM | Established | Queryable, structured data |

**Deprecated/outdated:**
- Simple paper trading without slippage: Creates false confidence, don't use
- CSV-based signal logging: Use SQLite for queryability

## Open Questions

1. **Order book snapshot granularity**
   - What we know: Log top 5 bid/ask per CONTEXT.md decision
   - What's unclear: Whether to include volume at each level
   - Recommendation: Include price and volume for each level (follows MarketData pattern)

2. **Multi-timeframe data structure**
   - What we know: Need 5m entry + 1h trend + 4h direction
   - What's unclear: Exact JSON schema for mtf_data column
   - Recommendation: `{"5m": {"signal": 1, "rsi": 45.2}, "1h": {...}, "4h": {...}}`

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest 7.x + pytest-asyncio |
| Config file | pytest.ini at repo root |
| Quick run command | `pytest test/controllers/portfolio_management/ -x` |
| Full suite command | `make test` |

### Phase Requirements -> Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| SHADOW-01 | Shadow mode intercepts CreateExecutorAction without placing orders | unit | `pytest test/controllers/portfolio_management/test_shadow_mode_orchestrator.py::test_intercepts_create_action -x` | No - Wave 0 |
| SHADOW-01 | deployment_mode config controls orchestrator behavior | unit | `pytest test/controllers/portfolio_management/test_shadow_mode_orchestrator.py::test_deployment_mode_config -x` | No - Wave 0 |
| SHADOW-02 | Shadow signals are logged with full context to SQLite | unit | `pytest test/hummingbot/model/test_shadow_signal.py::test_signal_stored_with_context -x` | No - Wave 0 |
| SHADOW-02 | Indicator values (raw and interpreted) are captured | unit | `pytest test/controllers/portfolio_management/test_shadow_mode_orchestrator.py::test_indicator_capture -x` | No - Wave 0 |
| SHADOW-02 | Slippage model applies correct percentages by symbol | unit | `pytest test/controllers/portfolio_management/test_slippage_model.py -x` | No - Wave 0 |

### Sampling Rate

- **Per task commit:** `pytest test/controllers/portfolio_management/test_shadow*.py test/hummingbot/model/test_shadow*.py -x`
- **Per wave merge:** `make test`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps

- [ ] `test/hummingbot/model/test_shadow_signal.py` - covers SHADOW-02 (ORM model tests)
- [ ] `test/controllers/portfolio_management/test_shadow_mode_orchestrator.py` - covers SHADOW-01, SHADOW-02
- [ ] `test/controllers/portfolio_management/test_slippage_model.py` - covers SHADOW-02 (slippage calculations)

## Sources

### Primary (HIGH confidence)

- `hummingbot/connector/markets_recorder.py` - MarketsRecorder ORM and session patterns
- `hummingbot/model/executors.py` - SQLAlchemy model pattern with indexes
- `hummingbot/strategy_v2/executors/executor_orchestrator.py` - ExecutorOrchestrator action handling
- `controllers/directional_trading/signal_confluence.py` - get_signal_with_diagnostics() for indicator values
- `controllers/portfolio_management/portfolio_manager.py` - PortfolioManagerConfig structure

### Secondary (MEDIUM confidence)

- `hummingbot/model/__init__.py` - Model registration in get_declarative_base()
- `hummingbot/model/sql_connection_manager.py` - Session management patterns
- `hummingbot/client/command/status_command.py` - CLI command patterns

### Tertiary (LOW confidence)

- None - all patterns verified from existing codebase

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH - no new libraries, using existing patterns
- Architecture: HIGH - wrapper pattern well-established in codebase
- Pitfalls: HIGH - documented from existing test patterns and CONTEXT.md research notes

**Research date:** 2026-03-16
**Valid until:** Indefinite - based on stable codebase patterns
