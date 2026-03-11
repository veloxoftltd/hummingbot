# External Integrations

**Analysis Date:** 2026-03-11

## APIs & External Services

**Exchange Connectors (50+):**

*Spot Markets (28 exchanges):*
- Binance, Coinbase Advanced Trade, Kraken, KuCoin, Gate.io, Bybit, OKX, HTX (Huobi), Bitget, Bitmart, Bitstamp, BTC Markets, BingX, Foxbit, MEXC, NDAX, Ascend EX, Derive, Dexalot, Hyperliquid, Injective V2, Cube, Vertex, XRPL, Paper Trade (simulated)

*Perpetual/Derivatives (11 exchanges):*
- Binance Perpetual, Bybit Perpetual, Gate.io Perpetual, Hyperliquid Perpetual, Bitget Perpetual, Bitmart Perpetual, KuCoin Perpetual, Derive Perpetual, OKX Perpetual, Injective V2 Perpetual, dYdX V4 Perpetual

**Authentication:**
- Each connector implements exchange-specific API key/secret authentication
- Pattern: `{exchange}_auth.py` files in each connector directory
- Methods: `rest_authenticate()`, `ws_authenticate()` in `AuthBase` subclasses
- Example: `hummingbot/connector/derivative/binance_perpetual/binance_perpetual_auth.py`

**Data Sources:**
- SDK/Client: Exchange REST APIs and WebSocket streams
- Order book data from exchange APIs
- Candle/OHLCV data via exchange endpoints
- User balance, position, and order status streams

## Data Storage

**Databases:**
- SQLite (default, via SQLAlchemy)
  - Connection: `hummingbot/model/sql_connection_manager.py`
  - Database file: `~/hummingbot/data/hummingbot_trades.sqlite`
  - ORM: SQLAlchemy 1.4.49+
  - Client: SQLAlchemy `sessionmaker`, `Query`, `Session`

**Database Models:**
- Trade fills: `hummingbot/model/trade_fill.py` - Complete trade history
- Positions: `hummingbot/model/position.py` - Active positions
- Orders: `hummingbot/model/order.py` - Order records
- Executors: `hummingbot/model/executors.py` - Strategy executor state
- Controllers: `hummingbot/model/controllers.py` - Controller state
- Market data: `hummingbot/model/market_data.py` - Price/volume data
- Market state: `hummingbot/model/market_state.py` - Order book snapshots
- Funding payments: `hummingbot/model/funding_payment.py` - Perpetual funding
- Inventory costs: `hummingbot/model/inventory_cost.py` - Cost basis tracking
- Range positions: `hummingbot/model/range_position_*.py` - Liquidity pool positions
- Metadata: `hummingbot/model/metadata.py` - Schema versioning

**File Storage:**
- Local filesystem only (no cloud storage integration)
- Config files: `conf/` directory
- Logs: `logs/` directory
- Data: `data/` directory
- Scripts: `scripts/` directory
- Controllers: `controllers/` directory

**Caching:**
- cachetools 5.3.1+ - In-memory caching
- API response caching for rate limiting

## Authentication & Identity

**Auth Providers:**
- Custom per-exchange implementation
- No OAuth or third-party auth
- API Key + Secret authentication (most exchanges)
- Ethereum wallet signature authentication:
  - Used by: Hyperliquid, Derive, Dexalot
  - Libraries: eth-account, Web3.py, EIP-712

**Encryption:**
- Configuration password encryption via `hummingbot/client/config/config_crypt.py`
- Symmetric encryption for stored secrets in config files

**Webhook Authentication:**
- MQTT bridge support with optional authentication
- Config: `MQTTBridgeConfigMap` in `client_config_map.py`
- Port: 1883 (MQTT default)

## Monitoring & Observability

**Error Tracking:**
- None detected in code (internal error handling only)
- Exception logs via HummingbotLogger

**Logs:**
- Python logging via `hummingbot.logger.HummingbotLogger`
- File-based: `logs/` directory
- Docker JSON logging: max 10MB per file, 5 file rotation
- Log levels: DEBUG, INFO, WARNING, ERROR
- Gateway logs: `gateway-files/logs/` (separate from Hummingbot)

**Event System:**
- Publish-Subscribe pattern via `hummingbot/core/pubsub.pyx`
- Key events: OrderFilled, OrderCreated, OrderCancelled, BuyOrderCreatedEvent, SellOrderCreatedEvent
- Event listener base class: `hummingbot/core/event/event_listener.pyx`
- Event reporter: `hummingbot/core/event/event_reporter.pyx`
- Event logger: `hummingbot/core/event/event_logger.pyx`

**Metrics:**
- Connector metrics collector: `hummingbot/connector/connector_metrics_collector.py`
- Trade volume metrics tracking

## CI/CD & Deployment

**Hosting:**
- Docker (primary containerization)
- Docker Compose (multi-service orchestration)
- Configurable via `.compose.env` for profile management

**CI Pipeline:**
- None detected in repository (likely GitHub Actions, not in codebase)
- Pre-commit hooks: configured in `setup/` via Makefile
- Testing: `coverage run -m pytest` (configured in Makefile)
- Build: Multi-stage Docker build (builder → release)

**Deployment:**
- Docker container with conda environment
- Hummingbot service: port 15888 (via network_mode: host)
- Gateway service (optional): port 15888 (separate container)
- Configuration via environment variables
- Volume mounts: conf/, logs/, data/, certs/, scripts/, controllers/

## Environment Configuration

**Required Environment Variables:**
- `GATEWAY_CONF_FOLDER` - Gateway configuration directory (optional)
- `GATEWAY_LOGS_FOLDER` - Gateway logs directory (optional)
- `GATEWAY_PASSPHRASE` - Gateway authentication password
- `DEV` - Development mode flag (true/false)
- `CONFIG_PASSWORD` - Password for encrypting strategy config
- `CONFIG_FILE_NAME` - Initial config file to load
- `SCRIPT_CONFIG` - Script-based strategy config
- `INSTALLATION_TYPE` - "docker" for Docker deployments

**Secrets Location:**
- `.env` file (not tracked in git)
- `conf/security/` directory (encrypted configs)
- Credentials stored encrypted in config YAML files
- Docker: Can pass via environment or config files

## Gateway Integration

**Gateway (Optional Middleware):**
- Separate Docker service: `hummingbot/gateway:latest`
- HTTP API: `http://localhost:15888` (default)
- Supported AMM DEX chains:
  - Ethereum, Avalanche, Polygon, Arbitrum, Optimism, Harmony, XRPL, Injective
- Connectors: Uniswap, SushiSwap, Pancake Swap, TraderJoe, etc.
- Configuration: `GatewayConfigMap` in `client_config_map.py`
- SSL support for secure connections
- MQTT bridge available for asynchronous communication

**Gateway HTTP Client:**
- Location: `hummingbot/core/gateway/gateway_http_client.py`
- Pattern: Singleton with shared aiohttp session
- Status monitoring: Online/Offline with polling
- Error handling: Gateway-specific error codes (network, rate limit, gas, etc.)
- Base URL configured via `GatewayConfigMap` (api_host, api_port, use_ssl)

## Webhook & Callbacks

**Incoming:**
- MQTT subscriber: Optional bridge for external signals
- No HTTP webhook endpoints detected

**Outgoing:**
- Exchange user stream WebSocket connections for order/balance updates
- No outbound webhooks detected

## Rate Oracle

**External Price Sources:**
- `hummingbot/core/rate_oracle/rate_oracle.py` - Centralized rate oracle
- Multiple rate sources via `RATE_ORACLE_SOURCES`
- Used for conversion rates between trading pairs
- Location: `hummingbot/core/rate_oracle/sources/`

## Web3 & Blockchain Integration

**Blockchain Support:**
- Ethereum/EVM chains via Web3.py
  - Contract interaction
  - Account management via eth-account
  - EIP-712 typed data signing
- XRP Ledger via xrpl-py
- Polkadot via scalecodec
- Injective Protocol via injective-py

**Wallet Integration:**
- Local key management (no hardware wallet support detected)
- Ethereum: Account private key → Web3 account
- Supported by: Hyperliquid, Derive, Dexalot, and other blockchain-based DEX connectors

---

*Integration audit: 2026-03-11*
