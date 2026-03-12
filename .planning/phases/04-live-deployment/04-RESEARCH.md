# Phase 4: Live Deployment - Research

**Researched:** 2026-03-12
**Domain:** Live trading deployment, order execution, connectivity resilience
**Confidence:** HIGH

## Summary

Phase 4 deploys the validated RegimeFlexV1 strategies to Binance Perpetual testnet for real-market execution. The primary challenges are: (1) implementing LIMIT_MAKER order types for fee optimization, (2) tracking slippage by persisting expected prices, (3) handling connectivity failures with exponential backoff, and (4) configuring Docker DNS for reliable execution.

The existing Hummingbot codebase provides strong foundations: BinancePerpetualDerivative already supports LIMIT_MAKER order types (line 120), the PositionExecutor handles LIMIT_MAKER entry/exit logic (lines 186, 282-290), and the TradeFill model can be extended with an expected_price column using the established db_migration pattern. The async_retry decorator exists but uses fixed intervals - enhancement for exponential backoff is required.

**Primary recommendation:** Extend the Order/TradeFill model to track expected_price, modify RegimeFlexV1 to use LIMIT_MAKER entries, add exponential backoff to connection handling, and configure Docker DNS fallback servers.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- Entry orders: Limit orders placed at best bid/ask (top of book)
- Use LIMIT_MAKER mode for pure maker orders (0.02% fee vs 0.04% taker)
- Unfilled limit orders: Convert to market order after 15-second timeout
- Stop loss exits: Market orders (guaranteed fill, critical for risk management)
- Take profit exits: Limit orders at target price
- If TP limit doesn't fill and price moves away: Reprice to new target
- Use reduce-only flag for all position closing orders
- Slippage calculation: Expected price (at order time) vs actual fill price
- Storage: Add expected_price column to SQLite TradeFill table
- Alert threshold: 0.1% per trade (EXEC-02 requirement)
- Alert delivery: Log warning only (WARNING level in console/logs)
- On connection drop: Cancel all open orders on reconnect, re-evaluate signals
- Reconnection strategy: 5 retries with exponential backoff (1s, 2s, 4s, 8s, 16s)
- After all retries fail: Halt bot with critical alert, require manual restart
- DNS fallback: Hardcode reliable DNS servers (8.8.8.8, 1.1.1.1) for Docker
- Symbols: LINK, ADA, DOT, XRP, DOGE (same as Phase 1-3 backtests)
- Capital allocation: $1,000 per bot ($5,000 total)
- Rollout: All 5 bots simultaneously
- Monitoring: Daily summary logs (trades, PnL, slippage, win rate vs backtest)
- Early halt trigger: Drawdown > 25% (investigate before continuing)
- Duration: Minimum 2 weeks, target 50+ trades

### Claude's Discretion
- Exact exponential backoff timing implementation
- Daily log format and aggregation method
- How to persist expected_price through order lifecycle
- Docker DNS configuration approach

### Deferred Ideas (OUT OF SCOPE)
None - discussion stayed within phase scope

</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| VAL-04 | Testnet deployment runs minimum 2 weeks before live capital | Binance testnet domain supported via TESTNET_DOMAIN constant; deployment scripts will configure domain="binance_perpetual_testnet" |
| EXEC-01 | Bot uses limit orders (maker) where possible for fee reduction | BinancePerpetualDerivative.supported_order_types() returns [LIMIT, MARKET, LIMIT_MAKER]; PositionExecutor already handles LIMIT_MAKER for open/take_profit |
| EXEC-02 | Order slippage tracked and optimized (<0.1% target) | TradeFill model can be extended with expected_price column; slippage = (fill_price - expected_price) / expected_price |
| EXEC-03 | DNS/connectivity issues don't prevent order execution | Docker dns option in docker-compose.yml; exponential backoff via enhanced async_retry decorator |

</phase_requirements>

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| hummingbot | existing | Trading framework | Project codebase, all connectors built-in |
| BinancePerpetualDerivative | existing | Binance testnet connector | Supports LIMIT_MAKER, testnet domain |
| PositionExecutor | existing | Order lifecycle management | Already handles triple barrier, LIMIT_MAKER |
| SQLAlchemy | existing | Database ORM | TradeFill model, db_migration pattern |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| asyncio | stdlib | Async operations | Connection retry logic, event handling |
| logging | stdlib | Slippage alerts | WARNING level per user decision |
| pandas | existing | Daily summary aggregation | Log formatting, trade analysis |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| SQLite expected_price column | In-memory dict | Column provides persistence across restarts, historical analysis |
| WARNING logging | External alerting | External adds complexity; logs sufficient for testnet |
| Docker dns option | resolv.conf editing | dns option is cleaner, docker-compose native |

**Installation:**
```bash
# No new dependencies - all functionality exists in codebase
# Testnet requires testnet API keys in connector config
```

## Architecture Patterns

### Recommended Project Structure
```
controllers/
  directional_trading/
    regime_flex_v1.py          # Existing - add LIMIT_MAKER entry logic

hummingbot/
  model/
    order.py                   # Add expected_price column
    trade_fill.py              # Add expected_price column
    db_migration/
      transformations.py       # Add migration for expected_price

  connector/
    derivative/
      binance_perpetual/
        binance_perpetual_derivative.py  # Existing - LIMIT_MAKER supported

  core/
    utils/
      async_retry.py           # Enhance with exponential backoff

  strategy_v2/
    executors/
      position_executor/
        position_executor.py   # Existing - LIMIT_MAKER handling

scripts/
  live_deployment/             # New - deployment scripts
    testnet_runner.py          # Bot launcher with testnet config
    daily_summary.py           # Daily log aggregation
```

### Pattern 1: Expected Price Tracking Through Order Lifecycle
**What:** Store expected price at order creation, compare with fill price at execution
**When to use:** Every order that needs slippage tracking
**Example:**
```python
# Source: Order model (order.py) - add expected_price column
class Order(HummingbotBase):
    # ... existing columns ...
    expected_price = Column(SqliteDecimal(6), nullable=True)

# At order creation (markets_recorder._did_create_order):
order_record: Order = Order(
    id=evt.order_id,
    # ... existing fields ...
    expected_price=Decimal(evt.price) if evt.price else None,  # NEW
)

# At fill (markets_recorder._did_fill_order):
# Slippage calculation done in monitoring script from TradeFill.price vs Order.expected_price
```

### Pattern 2: Exponential Backoff Decorator
**What:** Enhanced async_retry with exponential backoff timing
**When to use:** Connection retry, order placement retry
**Example:**
```python
# Source: async_retry.py enhancement
def async_retry_with_backoff(
    retry_count: int = 5,
    exception_types: List[Type[Exception]] = [Exception],
    base_interval: float = 1.0,  # 1s, 2s, 4s, 8s, 16s
    max_interval: float = 16.0,
    logger: logging.Logger = logging.getLogger("retry"),
):
    def decorator(fn):
        @functools.wraps(fn)
        async def retry(*args, **kwargs):
            for count in range(1, retry_count + 1):
                try:
                    return await fn(*args, **kwargs)
                except tuple(exception_types) as exc:
                    interval = min(base_interval * (2 ** (count - 1)), max_interval)
                    logger.warning(f"Retry {count}/{retry_count} after {interval}s: {exc}")
                    await asyncio.sleep(interval)
            raise AllTriesFailedException(f"All {retry_count} retries failed")
        return retry
    return decorator
```

### Pattern 3: LIMIT_MAKER Entry with Market Fallback
**What:** Place LIMIT_MAKER at best bid/ask, convert to MARKET after timeout
**When to use:** Entry orders (EXEC-01 requirement)
**Example:**
```python
# Source: PositionExecutor pattern (position_executor.py lines 186-194)
# Entry price handling for LIMIT_MAKER:
elif self.config.triple_barrier_config.open_order_type == OrderType.LIMIT_MAKER:
    if self.config.side == TradeType.BUY:
        best_bid = self.get_price(self.config.connector_name, self.config.trading_pair, PriceType.BestBid)
        return min(self.config.entry_price, best_bid)
    else:
        best_ask = self.get_price(self.config.connector_name, self.config.trading_pair, PriceType.BestAsk)
        return max(self.config.entry_price, best_ask)

# Timeout conversion (to implement):
# After 15s unfilled -> cancel and place MARKET order
```

### Pattern 4: Docker DNS Configuration
**What:** Explicit DNS servers in docker-compose.yml
**When to use:** Resolve Docker DNS issues (EXEC-03)
**Example:**
```yaml
# Source: docker-compose.yml enhancement
services:
  hummingbot:
    container_name: hummingbot
    image: hummingbot/hummingbot:latest
    dns:
      - 8.8.8.8
      - 1.1.1.1
    # ... existing volumes, logging config ...
```

### Anti-Patterns to Avoid
- **Using async_retry with fixed intervals for reconnection:** Causes thundering herd; use exponential backoff
- **Storing expected_price only in memory:** Lost on restart; use database column
- **Not canceling orders on reconnection:** Stale orders may fill at bad prices; cancel and re-evaluate
- **Using MARKET orders for entries:** Higher fees (0.04% vs 0.02%); LIMIT_MAKER preferred

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Order lifecycle tracking | Custom order tracker | PositionExecutor + TrackedOrder | Handles fills, cancels, failures, retries |
| Trade persistence | Custom file logging | TradeFill model + MarketsRecorder | SQL queries, indices, migration support |
| Testnet vs mainnet switching | Hardcoded URLs | domain parameter ("binance_perpetual_testnet") | Constants already defined in connector |
| Fee calculation | Manual percentage math | TradeFeeBase.fee_amount_in_token() | Handles fee assets, conversions |
| DB schema changes | Raw ALTER TABLE | db_migration transformations pattern | Versioned, reversible, tested |

**Key insight:** The Hummingbot codebase has mature patterns for all core deployment needs. The implementation work is primarily wiring existing components together, not building from scratch.

## Common Pitfalls

### Pitfall 1: LIMIT_MAKER Order Rejected as Taker
**What goes wrong:** LIMIT_MAKER placed at price that would immediately execute
**Why it happens:** Price moved between quote fetch and order placement
**How to avoid:** Use PositionExecutor pattern - min(entry_price, best_bid) for BUY, max(entry_price, best_ask) for SELL
**Warning signs:** OrderFailed events with "Post only order would immediately match" message

### Pitfall 2: Expected Price Lost on Partial Fills
**What goes wrong:** First fill captured, subsequent fills lose expected_price context
**Why it happens:** TradeFill records created per fill, not per order
**How to avoid:** Store expected_price on Order model, join to TradeFill via order_id
**Warning signs:** Slippage reports showing NULL for some trades

### Pitfall 3: Reconnection Leaves Orphan Orders
**What goes wrong:** Open orders remain on exchange after disconnect/reconnect
**Why it happens:** Bot doesn't know order state post-reconnect
**How to avoid:** On reconnect: (1) cancel all open orders via CANCEL_ALL_OPEN_ORDERS_URL, (2) wait for confirmations, (3) re-evaluate signals
**Warning signs:** Unexpected fills at old prices, position larger than expected

### Pitfall 4: Testnet Keys Used on Mainnet
**What goes wrong:** Testnet configuration deployed to production
**Why it happens:** Copy-paste error, missing domain parameter
**How to avoid:** Explicit domain="binance_perpetual_testnet" in all testnet configs; validate connector.name contains "testnet" before placing real orders
**Warning signs:** domain not set, URLs pointing to fapi.binance.com

### Pitfall 5: DNS Resolution Fails Silently
**What goes wrong:** Orders fail to place, bot appears to hang
**Why it happens:** Docker container can't resolve exchange hostnames
**How to avoid:** Explicit dns servers in docker-compose.yml; connection health checks with timeout
**Warning signs:** aiohttp.ClientConnectorError: Cannot connect to host

## Code Examples

Verified patterns from codebase:

### Testnet Domain Configuration
```python
# Source: binance_perpetual_constants.py (lines 8-15)
DOMAIN = EXCHANGE_NAME  # "binance_perpetual"
TESTNET_DOMAIN = "binance_perpetual_testnet"

PERPETUAL_BASE_URL = "https://fapi.binance.com/fapi/"
TESTNET_BASE_URL = "https://testnet.binancefuture.com/fapi/"

# Usage in connector instantiation:
connector = BinancePerpetualDerivative(
    domain="binance_perpetual_testnet",  # Use testnet
    # ... other params
)
```

### DB Migration Pattern for New Column
```python
# Source: transformations.py pattern (e.g., AddTradeFeeInQuote)
class AddExpectedPriceColumn(DatabaseTransformation):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

    def apply(self, db_handle: SQLConnectionManager) -> SQLConnectionManager:
        expected_price_column = Column("expected_price", SqliteDecimal(6), nullable=True)
        self.add_column(db_handle.engine, "Order", expected_price_column, dry_run=False)
        return db_handle

    @property
    def name(self):
        return "AddExpectedPriceColumn"

    @property
    def to_version(self):
        return 20260312  # YYYYMMDD format
```

### Slippage Calculation and Alert
```python
# Slippage tracking in fill handler
def calculate_slippage(expected_price: Decimal, fill_price: Decimal) -> Decimal:
    """Calculate slippage as percentage."""
    if expected_price == 0:
        return Decimal("0")
    return abs(fill_price - expected_price) / expected_price

# Alert threshold check (per EXEC-02)
SLIPPAGE_ALERT_THRESHOLD = Decimal("0.001")  # 0.1%

if slippage > SLIPPAGE_ALERT_THRESHOLD:
    self.logger().warning(
        f"High slippage detected: {slippage * 100:.3f}% "
        f"(expected={expected_price}, filled={fill_price})"
    )
```

### Cancel All Orders on Reconnect
```python
# Source: binance_perpetual_constants.py (line 37)
CANCEL_ALL_OPEN_ORDERS_URL = "v1/allOpenOrders"

# Usage pattern for reconnection:
async def _on_reconnect(self):
    """Cancel all open orders and re-evaluate signals."""
    for trading_pair in self._trading_pairs:
        symbol = await self.exchange_symbol_associated_to_pair(trading_pair)
        await self._api_delete(
            path_url=CONSTANTS.CANCEL_ALL_OPEN_ORDERS_URL,
            params={"symbol": symbol},
            is_auth_required=True
        )
    # Re-evaluate signals after cleanup
    await self.update_processed_data()
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Fixed retry interval | Exponential backoff | Best practice | Prevents thundering herd on reconnect |
| MARKET orders for all | LIMIT_MAKER + fallback | Fee optimization | 0.02% vs 0.04% per trade |
| Manual slippage logging | Database column + SQL queries | Phase 4 | Historical analysis, aggregation |

**Deprecated/outdated:**
- docker-compose v2 syntax: Use v3 services format (already in use)
- Single DNS reliance: Use multiple fallback DNS servers

## Open Questions

1. **Reduce-only flag availability**
   - What we know: Binance API supports reduceOnly parameter
   - What's unclear: Whether Hummingbot connector exposes this parameter
   - Recommendation: Check _place_order method; may need minor enhancement to pass reduceOnly=True for closing orders

2. **Position mode (one-way vs hedge)**
   - What we know: BinancePerpetualDerivative supports both ONEWAY and HEDGE modes
   - What's unclear: Which mode RegimeFlexV1 requires
   - Recommendation: Use ONEWAY (simpler); verify account is configured correctly

3. **Testnet balance acquisition**
   - What we know: Binance testnet requires separate registration
   - What's unclear: How to get testnet funds ($5,000 needed)
   - Recommendation: Binance testnet typically provides demo funds; document registration steps

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest + pytest-asyncio |
| Config file | pyproject.toml ([tool.pytest.ini_options]) |
| Quick run command | `pytest test/controllers/directional_trading/ -x -v` |
| Full suite command | `make test` |

### Phase Requirements -> Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| VAL-04 | Testnet deployment runs 2+ weeks | integration (manual monitoring) | N/A - operational test | N/A |
| EXEC-01 | LIMIT_MAKER orders for entries | unit | `pytest test/controllers/directional_trading/test_regime_flex_v1.py::test_limit_maker_entry -x` | Wave 0 |
| EXEC-02 | Slippage tracking <0.1% | unit | `pytest test/controllers/directional_trading/test_slippage_tracking.py -x` | Wave 0 |
| EXEC-03 | DNS/connectivity resilience | integration | `pytest test/hummingbot/core/utils/test_async_retry.py -x` | Partial (existing) |

### Sampling Rate
- **Per task commit:** `pytest test/controllers/directional_trading/ -x -v --tb=short`
- **Per wave merge:** `make test`
- **Phase gate:** Full suite green + 2 weeks testnet operation

### Wave 0 Gaps
- [ ] `test/controllers/directional_trading/test_slippage_tracking.py` - covers EXEC-02
- [ ] `test/controllers/directional_trading/test_limit_maker_entry.py` - covers EXEC-01
- [ ] `test/hummingbot/core/utils/test_exponential_backoff.py` - covers EXEC-03 enhancement

*(Existing test infrastructure covers unit tests; integration tests require live testnet)*

## Sources

### Primary (HIGH confidence)
- `/hummingbot/connector/derivative/binance_perpetual/binance_perpetual_derivative.py` - Order type support, _place_order implementation
- `/hummingbot/connector/derivative/binance_perpetual/binance_perpetual_constants.py` - API endpoints, testnet domain
- `/hummingbot/strategy_v2/executors/position_executor/position_executor.py` - LIMIT_MAKER handling, entry price logic
- `/hummingbot/model/trade_fill.py` - TradeFill schema, existing columns
- `/hummingbot/model/db_migration/transformations.py` - Migration pattern for new columns
- `/hummingbot/core/utils/async_retry.py` - Existing retry decorator
- `/hummingbot/connector/markets_recorder.py` - Order/fill event handling, TradeFill creation

### Secondary (MEDIUM confidence)
- `/docker-compose.yml` - Docker configuration structure
- `/hummingbot/core/data_type/in_flight_order.py` - Order state tracking, average_executed_price

### Tertiary (LOW confidence)
- Binance testnet fund acquisition process - requires verification with Binance docs
- reduceOnly parameter exposure in connector - requires code inspection

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH - all components exist in codebase, verified implementation patterns
- Architecture: HIGH - patterns extracted from existing code, verified working implementations
- Pitfalls: HIGH - documented based on codebase patterns and standard trading bot issues

**Research date:** 2026-03-12
**Valid until:** 2026-04-12 (stable codebase, Binance API mature)
