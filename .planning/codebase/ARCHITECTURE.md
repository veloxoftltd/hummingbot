# Architecture

**Analysis Date:** 2026-03-11

## Pattern Overview

**Overall:** Modular, event-driven trading framework with connector plugin architecture and pluggable strategy engines.

**Key Characteristics:**
- Connector-agnostic market access via plugin system
- Pub/Sub event system with weak references for market events
- Cython performance optimization for critical paths (clock, order books, connectors)
- Multiple strategy frameworks (legacy, script-based, V2 modular)
- AsyncIO-driven with NetworkIterator pattern for state management

## Layers

**Connector Layer (Exchange Integration):**
- Purpose: Abstract away exchange-specific implementations and provide unified market access
- Location: `hummingbot/connector/`
- Contains: Exchange connectors (50+), derivative connectors, gateway middleware
- Depends on: Core event system, data types, rate limiting
- Used by: Strategies, TradingCore, order tracking

**Core Trading Layer:**
- Purpose: Central trading engine, clock management, connector lifecycle
- Location: `hummingbot/core/trading_core.py`
- Contains: TradingCore (orchestrator), Clock (simulation/real-time), ConnectorManager, rate oracle
- Depends on: Connectors, strategies, SQLAlchemy models
- Used by: Client application, strategies

**Event System Layer:**
- Purpose: Publish-Subscribe mechanism for market events
- Location: `hummingbot/core/pubsub.pyx`, `hummingbot/core/event/`
- Contains: PubSub (weak-ref event bus), EventListener, MarketEvent/AccountEvent enums
- Depends on: Cython, weak references (C++), logging
- Used by: All connectors and strategies

**Strategy Layer (Legacy):**
- Purpose: Event-driven strategy execution with full lifecycle control
- Location: `hummingbot/strategy/`
- Contains: StrategyBase (Cython), specialized strategies (PMM, AMM arb, etc), OrderTracker
- Depends on: Connectors, event system, core trading
- Used by: TradingCore via strategy management

**Strategy Layer (Script):**
- Purpose: Simplified tick-based strategy interface for quick prototyping
- Location: `hummingbot/strategy/script_strategy_base.py`
- Contains: ScriptStrategyBase (Python), script config base classes
- Depends on: StrategyPyBase, connectors, core data types
- Used by: User-created scripts in `scripts/`

**Strategy V2 Layer (Modular):**
- Purpose: Decoupled controller + executor architecture for advanced strategies
- Location: `hummingbot/strategy_v2/`
- Contains: Controllers (decision logic), Executors (order management), Backtesting engine
- Depends on: Core models, connectors, backtesting data provider
- Used by: Advanced trading scripts, backtesting framework

**Data Type Layer:**
- Purpose: Core domain objects for orders, balances, trade fees
- Location: `hummingbot/core/data_type/`
- Contains: OrderBook (Cython), InFlightOrder, LimitOrder, TradeFee, OrderCandidate
- Depends on: Common enums (OrderType, TradeType), Decimal
- Used by: All layers

**Client/UI Layer:**
- Purpose: Command-line interface, configuration management, user interaction
- Location: `hummingbot/client/`
- Contains: HummingbotApplication, command handlers, settings, configuration system
- Depends on: Core trading, strategies, connectors
- Used by: User at CLI

**Persistence Layer:**
- Purpose: Database operations and trade record management
- Location: `hummingbot/model/`, `hummingbot/core/data_type/user_stream_tracker.py`
- Contains: SQLAlchemy models, TradeFill, MarketsRecorder
- Depends on: SQLConnectionManager, trade data types
- Used by: TradingCore, strategies

## Data Flow

**Order Placement Flow:**

1. Strategy calls `buy()` or `sell()` on connector
2. Strategy receives order_id (string)
3. Connector validates, creates InFlightOrder, enqueues to exchange API
4. Connector receives exchange_order_id confirmation
5. OrderFilled/BuyOrderCreated/SellOrderCreated events emitted
6. Connector adds to event log (for order_filled_balances, in_flight_asset_balances)
7. Strategies listen via c_add_listener() for MarketEvent enums
8. Strategy event handlers (c_did_complete_buy_order, etc) execute

**Event Lifecycle:**

1. Connector detects market event (order fill, cancellation, etc)
2. Connector calls `self.trigger_event(MarketEvent.OrderFilled, event_object)`
3. PubSub publishes to all registered listeners (stored as weak references)
4. EventListener.c_call() invoked for each listener
5. Strategy callbacks execute (c_did_fill_order, etc)
6. Logging/metrics collection happens via EventLogger/EventReporter

**Clock Cycle (Real-Time):**

1. Clock.tick() called (emits tick events)
2. All TimeIterators (connectors, strategies) receive tick() callback
3. NetworkIterator.c_tick() handles reconnection logic
4. Connector updates order books, balances via API throttler
5. Strategy.c_tick() runs custom logic
6. Next tick waits TICK_INTERVAL_LIMIT seconds

**Backtesting Flow (V2):**

1. BacktestingEngineBase loads historical OHLCV candles
2. BacktestingDataProvider iterates candles by timestamp
3. Position/DCA executor simulators receive candle updates
4. Order fills simulated at candle open/close prices
5. Results aggregated: net_pnl, accuracy, sharpe_ratio, max_drawdown

**State Management:**

- In-flight orders tracked by `order_id` in connector._in_flight_orders_snapshot
- Real-time balance updates available via connector balances (or calculated from fills)
- Event logs stored in connector.event_logs for post-analysis
- Trade fills persisted to SQLite via MarketsRecorder

## Key Abstractions

**ConnectorBase:**
- Purpose: Base interface for all market access
- Examples: `hummingbot/connector/connector_base.pyx`, `hummingbot/connector/exchange_base.pyx`
- Pattern: Cython for performance; subclasses implement exchange-specific REST/WS
- Core methods: place_order, cancel_order, ready property, balance queries
- Event registration: c_add_listener for MarketEvent enums

**ExchangeBase/ExchangePyBase:**
- Purpose: Spot market trading on CEX
- Pattern: ExchangeBase (Cython stub), ExchangePyBase (Python, REST)
- Responsibilities: Order book tracking, user stream updates, trading rules, fee schemas
- Subclasses: Binance, Coinbase, OKX, 40+ exchanges

**DerivativeBase/PerpetualDerivativePyBase:**
- Purpose: Futures/perpetual trading
- Pattern: Similar to exchange but with position mode, funding rates, leverage
- Subclasses: Binance Perpetual, Bybit, Hyperliquid, etc

**StrategyBase (Cython):**
- Purpose: Full event-driven strategy control
- Pattern: Inherits from StrategyPyBase, registers event listeners in __init__
- Event handlers: c_did_complete_buy_order, c_did_fill_order, c_did_fail_order, etc
- Usage: Pure Market Making, Avellaneda, XEMM (legacy)

**ScriptStrategyBase (Python):**
- Purpose: Simplified strategy for scripts
- Pattern: Tick-based (on_tick called every second), connects connectors via dict
- Entry point: on_tick() method override
- API: buy(), sell() methods with connector_name parameter
- Usage: Directional strategies, backtesting examples

**StrategyV2Base (Python):**
- Purpose: Modular controller + executor architecture
- Pattern: Decoupled - controllers decide, executors execute
- Components: RunnableBase (control loop), controllers (custom logic), executors (order lifecycle)
- Usage: Advanced strategies with complex order management

**OrderCandidate:**
- Purpose: Pending order representation before placement
- Fields: trading_pair, side (BUY/SELL), order_type, quantity, price, leverage (optional)
- Usage: Strategies propose candidates, then convert to LimitOrder/MarketOrder

**InFlightOrder:**
- Purpose: Track pending order state across fill events
- Properties: order_id, exchange_order_id, amount, executed_amount_base, price, fee
- Lifecycle: Created on placement, updated on fills, removed on completion
- Persistence: Stored in connector._in_flight_orders_snapshot

**OrderBook (Cython):**
- Purpose: Efficient bid/ask snapshot for market data
- Methods: update() (process diffs), get_price_for_volume(), snapshot()
- Performance: Cython for rapid updates on WebSocket

## Entry Points

**TradingCore.__main__:**
- Location: `hummingbot/core/trading_core.py` lines 52-120
- Triggers: Application startup
- Responsibilities: Initialize connectors, strategies, clock; manage lifecycle

**Strategy.start():**
- Location: `hummingbot/strategy/strategy_base.pyx`
- Triggers: On strategy start command
- Responsibilities: Add event listeners, initialize order tracking

**Connector.ready property:**
- Location: `hummingbot/connector/connector_base.pyx`
- Triggers: Clock.tick()
- Responsibilities: Check initialization status (order books loaded, user stream ready)

**Clock.tick():**
- Location: `hummingbot/core/clock.pyx`
- Triggers: TimerEventEmitter (every TICK_INTERVAL_LIMIT or async loop)
- Responsibilities: Notify all TimeIterators (connectors, strategies) of tick

**ScriptStrategyBase.tick():**
- Location: `hummingbot/strategy/script_strategy_base.py` line 61
- Triggers: Clock.tick()
- Responsibilities: Wait for connector ready, then call on_tick()

**RunnableBase.control_loop():**
- Location: `hummingbot/strategy_v2/runnable_base.py` line 61
- Triggers: start() method
- Responsibilities: Execute control_task() at update_interval, catch errors

## Error Handling

**Strategy:** Try/catch in event handlers, fail gracefully, log errors

**Connector API:** AsyncThrottler handles rate limits, timeout decorator, retry logic in web_assistant

**Order Placement:** OrderFailureEvent on error, MarketOrderFailureEvent for specific issues

**Event Processing:** PubSub.c_log_exception() catches listener errors, continues processing

**Patterns:**
- Async timeouts via `async_timeout.timeout()`
- Safe task creation via `safe_ensure_future()` (catches exceptions)
- Graceful degradation: Connector stays ready if single request fails

## Cross-Cutting Concerns

**Logging:** Structured logging via `hummingbot/logger/struct_logger.py`, per-module loggers

**Validation:**
- TradingRule (exchange minimums/maximums)
- OrderCandidate.validate() checks size, price bounds
- Budget checker prevents oversized orders

**Authentication:**
- ExchangeAuth implementations per connector
- API keys in ClientConfigAdapter (loaded from config files)
- Secrets passed to web_assistant_factory

**Rate Limiting:**
- AsyncThrottler with RateLimit definitions
- Per-connector rate limits configured
- Shared throttler pool via api_throttler module

**Performance Instrumentation:**
- PerformanceMetrics tracks profit/loss, trades, roi
- EventLogger records all events for analysis
- EventReporter sends metrics to configured sinks

---

*Architecture analysis: 2026-03-11*
