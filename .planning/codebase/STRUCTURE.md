# Codebase Structure

**Analysis Date:** 2026-03-11

## Directory Layout

```
hummingbot/
├── hummingbot/                   # Main Python package
│   ├── __init__.py               # Package initialization, logging setup, path helpers
│   ├── client/                   # CLI interface and application logic
│   ├── connector/                # Exchange connectors (50+ implementations)
│   │   ├── exchange/             # Spot market CEX connectors
│   │   ├── derivative/           # Perpetual/futures DEX connectors
│   │   └── gateway/              # DEX middleware (Uniswap, Pancakeswap, etc)
│   ├── core/                     # Core trading engine and utilities
│   │   ├── data_type/            # Order books, orders, trades, fees
│   │   ├── event/                # Pub/Sub, event listeners, event types
│   │   ├── api_throttler/        # Rate limiting for APIs
│   │   ├── gateway/              # Gateway HTTP client
│   │   ├── management/           # Life cycle management
│   │   ├── utils/                # Utilities (async, date, kill switch)
│   │   ├── web_assistant/        # REST/WS client with auth
│   │   ├── rate_oracle/          # Exchange rate pricing
│   │   ├── clock.pyx             # Simulation/real-time clock
│   │   ├── trading_core.py       # Central trading engine
│   │   ├── connector_manager.py  # Connector lifecycle
│   │   ├── pubsub.pyx            # Event pub/sub with weak refs
│   │   └── network_iterator.pyx  # Network state tracking
│   ├── strategy/                 # Legacy and script strategies
│   │   ├── pure_market_making/   # Pure Market Making strategy
│   │   ├── avellaneda_market_making/
│   │   ├── cross_exchange_market_making/
│   │   ├── amm_arb/
│   │   ├── liquidity_mining/
│   │   ├── strategy_base.pyx     # Base for all legacy strategies
│   │   ├── script_strategy_base.py # Base for script strategies
│   │   ├── order_tracker.pyx     # Track filled/completed orders
│   │   └── market_trading_pair_tuple.py # Strategy market reference
│   ├── strategy_v2/              # Modular strategy framework (V2)
│   │   ├── controllers/          # Decision logic implementations
│   │   ├── executors/            # Order execution (position, DCA, TWAP, etc)
│   │   ├── backtesting/          # Backtesting engine
│   │   ├── models/               # Data models, configs
│   │   ├── utils/                # V2 utilities
│   │   └── runnable_base.py      # Control loop base class
│   ├── model/                    # SQLAlchemy ORM models
│   │   ├── db_migration/         # Database migrations
│   │   ├── trade_fill.py         # Trade record model
│   │   ├── sql_connection_manager.py
│   │   └── [exchange]_order.py   # Exchange-specific order models
│   ├── logger/                   # Structured logging
│   ├── notifier/                 # Notification sinks (Telegram, Discord, etc)
│   ├── data_feed/                # Market data providers
│   ├── user/                     # User profile management
│   ├── remote_iface/             # Remote communication interfaces
│   ├── templates/                # UI templates (legacy)
│   └── exceptions.py             # Custom exceptions
│
├── controllers/                  # Strategy controllers (user scripts)
├── scripts/                      # Trading scripts (examples and user code)
│   ├── basic/                    # Basic example scripts
│   ├── community/                # Community-contributed scripts
│   ├── utility/                  # Utility scripts (backtest, analysis)
│   ├── v2_directional_rsi.py     # Directional trading script
│   ├── v2_funding_rate_arb.py    # Funding rate arbitrage script
│   ├── simple_pmm.py             # Simple market making
│   └── [user_scripts].py         # User-created strategy scripts
│
├── test/                         # Test suite (mirrors source structure)
│   ├── hummingbot/               # Test directory matching hummingbot/
│   │   ├── core/
│   │   ├── connector/
│   │   ├── strategy/
│   │   ├── strategy_v2/
│   │   └── [mirrors hummingbot/]
│   ├── isolated_asyncio_wrapper_test_case.py # Async test base
│   ├── logger_mixin_for_test.py
│   └── mock/                     # Mock objects and fixtures
│
├── conf/                         # User configuration files
│   ├── conf_*.yml                # Strategy configuration templates
│   ├── global_config_template.yml
│   └── [user_*.yml]              # User strategy configs
│
├── setup/                        # Build and environment setup
│   ├── common/
│   ├── windows/
│   └── mac/
│
├── bin/                          # Binary scripts (shell wrappers)
├── data/                         # Runtime data (logs, state, DB)
├── logs/                         # Application logs
├── certs/                        # SSL certificates
├── Makefile                      # Build commands (install, run, test)
├── setup.py                      # Python package setup
├── pyproject.toml                # Project metadata
├── docker-compose.yml            # Docker multi-container setup
├── Dockerfile                    # Docker image definition
├── .flake8                       # Linting config
└── .pre-commit-config.yaml       # Pre-commit hooks
```

## Directory Purposes

**hummingbot/:**
- Purpose: Main Python package namespace
- Contains: All core application code
- Key files: `__init__.py` (logging init, helpers), exceptions.py

**hummingbot/client/:**
- Purpose: User-facing CLI and application logic
- Contains: Command handlers, configuration management, settings, UI components
- Key files:
  - `hummingbot_application.py` - Main application class
  - `settings.py` - Strategy/connector registry
  - `command/` - Command implementations (start, stop, import, export)
  - `config/` - Configuration loading/validation
  - `tab/` - CLI tabs for different views
  - `ui/` - UI components (hummingbot_cli, prompts)

**hummingbot/connector/:**
- Purpose: Exchange integration layer
- Contains: 50+ exchange implementations, order book tracking, user streams
- Substructure:
  - `exchange/` - Spot market exchanges (Binance, Coinbase, OKX, etc)
  - `derivative/` - Perpetual markets (Binance Perpetual, Bybit, Hyperliquid, etc)
  - `gateway/` - AMM DEX access (Uniswap, Pancakeswap via middleware)
- Base files: `connector_base.pyx`, `exchange_base.pyx`, `derivative_base.py`
- Key patterns: REST API client per exchange, WebSocket user streams

**hummingbot/core/:**
- Purpose: Core trading engine, data structures, event system
- Contains: Clock, TradingCore, event pub/sub, order books, order tracking
- Key subdirectories:
  - `data_type/` - Order books, orders, trades, fees (mostly Cython for performance)
  - `event/` - Pub/Sub system, event listener pattern, event enums
  - `api_throttler/` - Rate limiting with AsyncThrottler
  - `web_assistant/` - Unified REST/WS client with auth
  - `utils/` - Async utilities, date/time helpers
- Core files: `trading_core.py` (orchestrator), `clock.pyx`, `pubsub.pyx`

**hummingbot/strategy/:**
- Purpose: Strategy implementations and base classes
- Contains: Legacy strategies (PMM, XEMM, AMM arb, etc), script base
- Structure per strategy: `[strategy_name]/` with config map, events, implementation
- Key base classes:
  - `strategy_base.pyx` - Event-driven legacy strategies
  - `strategy_py_base.pyx` - Pure Python strategy base
  - `script_strategy_base.py` - Simplified tick-based interface
- Utilities: `order_tracker.pyx` (track fills), inventory calculator

**hummingbot/strategy_v2/:**
- Purpose: Modular controller + executor architecture
- Contains: Controllers (decision), executors (orders), backtesting
- Subdirectories:
  - `controllers/` - Custom strategy logic (trend, RSI, grid, etc)
  - `executors/` - Order management (position, DCA, TWAP, grid, arbitrage, XEMM)
  - `backtesting/` - Historical testing with OHLCV data
  - `models/` - Pydantic config classes, enums
  - `utils/` - Distributions, encoders, order level builders
- Base class: `runnable_base.py` (control loop)

**hummingbot/model/:**
- Purpose: Database models and persistence
- Contains: SQLAlchemy ORM models, trade records, migrations
- Key files:
  - `trade_fill.py` - Historical trade record
  - `sql_connection_manager.py` - Database connection lifecycle
  - `db_migration/` - Alembic migrations
  - Per-exchange models: `binance_order.py`, `coinbase_order.py`, etc

**hummingbot/core/data_type/:**
- Purpose: Core domain objects for trading
- Contains: Order books, orders, trades, fees (Cython for performance)
- Key files:
  - `order_book.pyx` - Efficient bid/ask tracking
  - `limit_order.pyx` - Buy/sell order representation
  - `in_flight_order.py` - Pending order state
  - `order_candidate.py` - Proposed order before placement
  - `trade_fee.py` - Fee calculation and tracking
  - `common.py` - OrderType, TradeType, PositionAction enums

**hummingbot/core/event/:**
- Purpose: Event publish-subscribe system
- Contains: Pub/Sub, event listener pattern, event definitions
- Key files:
  - `pubsub.pyx` - High-performance pub/sub with weak references
  - `events.py` - Event dataclasses and enums (MarketEvent, AccountEvent)
  - `event_listener.pyx` - Base listener class
  - `event_logger.pyx` - Logs all events
  - `event_reporter.pyx` - Reports metrics

**controllers/:**
- Purpose: User-created strategy controllers (V2)
- Contains: Custom controller implementations
- Convention: `[strategy_name]_controller.py`

**scripts/:**
- Purpose: Trading scripts (examples and user code)
- Contains: Strategy scripts using ScriptStrategyBase or V2
- Subdirectories:
  - `basic/` - Beginner examples
  - `community/` - Community contributions
  - `utility/` - Backtesting, analysis, data download
- Naming: `[description].py` or `v2_[description].py` for V2 scripts

**test/:**
- Purpose: Comprehensive test suite
- Structure: Mirrors `hummingbot/` directory tree
- Key files:
  - `isolated_asyncio_wrapper_test_case.py` - Base class for async tests
  - `logger_mixin_for_test.py` - Logging during tests
  - `mock/` - Fixtures, mock connectors, mock responses

**conf/:**
- Purpose: Configuration templates and user configs
- Contains: YAML strategy configs, global settings
- Naming:
  - `conf_[strategy_name]_[exchange].yml` - Template
  - `strategy_[custom_name].yml` - User config

## Key File Locations

**Entry Points:**
- `hummingbot/core/trading_core.py` - Main TradingCore class
- `hummingbot/client/hummingbot_application.py` - CLI application
- `hummingbot/strategy/strategy_base.pyx` - Legacy strategy base
- `hummingbot/strategy/script_strategy_base.py` - Script strategy base
- `hummingbot/strategy_v2/runnable_base.py` - V2 control loop

**Configuration:**
- `hummingbot/client/settings.py` - Strategy/connector registry
- `hummingbot/client/config/` - Config loading/validation
- `conf/` - User configuration files

**Core Logic:**
- `hummingbot/core/trading_core.py` - Trading orchestrator
- `hummingbot/connector/connector_base.pyx` - Connector base interface
- `hummingbot/core/pubsub.pyx` - Event pub/sub
- `hummingbot/core/data_type/order_book.pyx` - Order book implementation
- `hummingbot/core/event/events.py` - Event definitions

**Testing:**
- `test/isolated_asyncio_wrapper_test_case.py` - Async test base class
- `test/hummingbot/` - Test suite mirrors source
- `test/mock/` - Mock objects and fixtures

**Utilities:**
- `hummingbot/core/utils/` - Date/time, async, kill switch, fee estimation
- `hummingbot/core/api_throttler/` - Rate limiting
- `hummingbot/core/web_assistant/` - REST/WS client
- `hummingbot/core/rate_oracle/` - Exchange rates

## Naming Conventions

**Files:**
- Module: `snake_case.py` (e.g., `trading_core.py`, `order_book.pyx`)
- Config: `conf_[strategy]_[exchange].yml`
- Test: `test_[module_name].py`
- Script: `[description].py` or `v2_[description].py`

**Directories:**
- Package: `snake_case/` (e.g., `pure_market_making/`, `data_type/`)
- Exchange: `snake_case/` (e.g., `binance/`, `coinbase_advanced_trade/`)
- Per-exchange: Named after exchange official name (lowercase, underscores)

**Cython Files:**
- Implementation: `.pyx` (compiled)
- Declaration: `.pxd` (header for C-level declarations)
- Pattern: `module_name.pyx` + `module_name.pxd`
- Example: `order_book.pyx` + `order_book.pxd`

**Class Names:**
- Strategy: `[StrategyName]Strategy` (e.g., `PureMarketMakingStrategy`)
- Connector: `[ExchangeName]` (e.g., `Binance`, `CoinbaseAdvancedTrade`)
- Base classes: `*Base` (e.g., `ConnectorBase`, `StrategyBase`)

**Constants:**
- File-level: `s_[name]` or `CONSTANT_NAME` (e.g., `s_decimal_0`, `TICK_INTERVAL_LIMIT`)

**Private Members:**
- Cython: `c_method_name()` for C-level methods
- Python: `_private_attribute`, `_private_method()`

## Where to Add New Code

**New Trading Strategy (Legacy Event-Based):**
- Strategy implementation: `hummingbot/strategy/[strategy_name]/[strategy_name].pyx`
- Configuration: `hummingbot/strategy/[strategy_name]/[strategy_name]_config_map.py`
- Tests: `test/hummingbot/strategy/[strategy_name]/`

**New Trading Script (Tick-Based):**
- Script: `scripts/[description].py` (inherits from ScriptStrategyBase)
- Config class (optional): Define ScriptConfigBase subclass in script
- Tests: `test/hummingbot/strategy/` (optional, or inline)

**New V2 Controller:**
- Controller: `controllers/[name]_controller.py` (or in `hummingbot/strategy_v2/controllers/`)
- Config: Pydantic BaseModel subclass in same file
- Executors: Reuse existing (position, DCA, TWAP) or create in `hummingbot/strategy_v2/executors/`

**New Exchange Connector:**
- Connector: `hummingbot/connector/exchange/[exchange_name]/`
- Structure:
  - `[exchange_name].py` - Main connector class
  - `[exchange_name]_constants.py` - Exchange-specific constants, rate limits
  - `[exchange_name]_utils.py` - URL builders, order validators
  - `[exchange_name]_auth.py` - API key authentication
  - `[exchange_name]_order_book.py` - Order book tracker
  - `[exchange_name]_api_order_book_data_source.py` - REST order book updates
  - `[exchange_name]_api_user_stream_data_source.py` - WebSocket user stream
  - `[exchange_name]_web_utils.py` - HTTP helper methods
- Tests: `test/hummingbot/connector/exchange/[exchange_name]/`

**New Utility/Helper:**
- Shared helpers: `hummingbot/core/utils/`
- Exchange-specific: `hummingbot/connector/utils.py`
- V2-specific: `hummingbot/strategy_v2/utils/`

**Configuration/Template:**
- Strategy template: `conf/conf_[strategy_name]_[exchange].yml`
- Global settings: Modify `hummingbot/client/settings.py` to register

**Tests:**
- Location: Mirror source structure in `test/hummingbot/`
- Base class: `IsolatedAsyncioWrapperTestCase` for async code
- Fixtures: `test/mock/` for reusable mocks
- Coverage minimum: 80% for new code

## Special Directories

**hummingbot/core/cpp/:**
- Purpose: C++ performance optimizations for Cython
- Generated: No (committed)
- Contains: PyRef.cpp for weak reference GC in pubsub

**hummingbot/templates/:**
- Purpose: Legacy UI templates
- Generated: No
- Committed: Yes (legacy, may be deprecated)

**data/:**
- Purpose: Runtime data directory
- Generated: Yes (created on first run)
- Committed: No (ignored in .gitignore)
- Contains: Logs, SQLite database, downloaded data

**logs/:**
- Purpose: Application log files
- Generated: Yes (created on startup)
- Committed: No

**certs/:**
- Purpose: SSL certificates for HTTPS
- Generated: No (user-provided if needed)
- Committed: No (in .gitignore)

**conf/:**
- Purpose: User configuration
- Generated: Partially (templates committed, user configs generated)
- Committed: Partially (templates yes, user configs no)

---

*Structure analysis: 2026-03-11*
