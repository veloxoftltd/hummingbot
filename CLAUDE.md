# CLAUDE.md

This file provides guidance for Claude Code (claude.ai/code) when working with the Hummingbot codebase.

## Project Overview

Hummingbot is an open-source framework for designing and deploying automated trading strategies (bots) across 140+ centralized and decentralized exchanges. It supports spot and perpetual trading across CLOB CEX, CLOB DEX, and AMM DEX exchanges.

## Technology Stack

- **Language**: Python 3.10.12+ with Cython for performance-critical sections
- **Package Manager**: Conda (primary) + Pip
- **Database**: SQLAlchemy ORM with SQLite
- **Testing**: pytest + pytest-asyncio + coverage
- **Key Libraries**: aiohttp, pandas, numpy, web3, pydantic v2

## Build & Development Commands

```bash
# Install conda environment and dependencies
make install

# Run the application
make run

# Run all tests with coverage
make test

# Run specific test file
pytest test/hummingbot/path/to/test.py

# Generate coverage report
make run_coverage
make report_coverage

# Docker operations
make build          # Build Docker image
make setup          # Interactive setup (ask about Gateway inclusion)
make deploy         # Start containers
make down           # Stop containers
```

## Project Structure

```
hummingbot/
├── hummingbot/                   # Main package
│   ├── client/                   # CLI interface and UI
│   ├── connector/                # Exchange connectors (50+)
│   │   ├── exchange/             # Spot market connectors
│   │   ├── derivative/           # Perpetual/futures connectors
│   │   └── gateway/              # AMM DEX middleware
│   ├── core/                     # Core trading functionality
│   │   ├── api_throttler/        # Rate limiting
│   │   ├── data_type/            # Order books, orders, etc.
│   │   └── event/                # Event system
│   ├── strategy/                 # Legacy trading strategies
│   └── strategy_v2/              # New strategy framework
│       ├── controllers/          # Strategy controllers
│       ├── executors/            # Order executors
│       └── backtesting/          # Backtesting engine
├── controllers/                  # Strategy controllers
├── scripts/                      # User scripts
├── test/                         # Tests (mirror source structure)
├── conf/                         # Configuration files
└── setup/                        # Build environment files
```

## Code Style Conventions

- **Line Length**: 120 characters (Flake8/Black)
- **Imports**: Sorted with isort
- **Type Hints**: Required for new code
- **Async**: Heavy asyncio usage for I/O operations

### Naming Conventions
- **Modules**: snake_case (`trading_core.py`)
- **Classes**: PascalCase (`ConnectorBase`)
- **Functions**: snake_case (`get_balance()`)
- **Constants**: UPPER_CASE (`s_decimal_0`)
- **Private**: `_leading_underscore`
- **Cython C-level methods**: `c_method_name()` prefix

### File Types
- `.pyx`: Cython implementation (performance-critical)
- `.pxd`: Cython declarations
- `.py`: Pure Python

## Architecture Patterns

### Connector Plugin System
- Base: `ConnectorBase` (Cython) in `connector/connector_base.pyx`
- Specialized: `ExchangeBase` (spot), `DerivativeBase` (perpetual)
- Each exchange implements required methods (place_order, cancel_order, etc.)

### Event-Driven System
- Publish-Subscribe pattern (`core/pubsub.pyx`)
- Key events: OrderFilled, OrderCreated, OrderCancelled
- EventListener base class for typed event handling

### Strategy Framework
- **Legacy**: `strategy_base.pyx` - Full event-based control
- **Script**: `script_strategy_base.py` - Simpler tick-based interface
- **V2**: `strategy_v2_base.py` - Modular controllers/executors

### Order Management
- `InFlightOrder`: Tracks pending orders
- `OrderTracker`: Manages filled/completed orders
- `OrderCandidate`: Potential orders before placement

## Trading Strategies

### Available Strategy Types

| Category | Strategies |
|----------|------------|
| **Market Making** | pure_market_making, avellaneda_market_making, perpetual_market_making, cross_exchange_market_making, liquidity_mining |
| **Arbitrage** | amm_arb, spot_perpetual_arbitrage, triangular_arbitrage (script), funding_rate_arb (V2) |
| **Directional** | v2_directional_rsi, MACD directional, buy_dip |
| **Execution** | TWAP, hedge |

### How to Choose the Right Strategy

**By Goal:**

| Goal | Best Strategy |
|------|---------------|
| Earn spread on single exchange | `pure_market_making` |
| Risk-free profit from price differences | `cross_exchange_market_making`, `amm_arb` |
| Follow market trends | `v2_directional_rsi`, MACD |
| Earn funding rate payments | `funding_rate_arb` |
| Execute large orders with minimal impact | `TWAP` |
| Earn liquidity mining rewards | `liquidity_mining` |

**By Risk Tolerance:**

| Risk Level | Strategies |
|------------|------------|
| **Low** | `cross_exchange_market_making` (hedged), `spot_perpetual_arbitrage` |
| **Medium** | `pure_market_making` with inventory skew, `avellaneda_market_making` |
| **High** | Directional strategies, `pure_market_making` without skew |

**By Capital:**

| Capital | Recommendation |
|---------|----------------|
| **Small (<$1k)** | `pure_market_making` on single pair, low order amounts |
| **Medium ($1k-$10k)** | Multi-level PMM, `liquidity_mining` |
| **Large (>$10k)** | `cross_exchange_market_making`, `avellaneda_market_making`, arbitrage |

**By Infrastructure:**

| Setup | Strategies |
|-------|------------|
| Single CEX account | `pure_market_making`, directional |
| Multiple CEX accounts | `cross_exchange_market_making`, `funding_rate_arb` |
| CEX + DEX (Gateway) | `amm_arb` |
| CEX + Perpetuals | `spot_perpetual_arbitrage` |

**Beginner Recommendation:**
Start with `pure_market_making` on a stable pair (ETH-USDT, BTC-USDT):
- Spreads: 0.5-1%
- Small order amounts
- Enable inventory skew
- Run for a few days, observe, then adjust

### Pure Market Making (PMM) - Detailed

The most commonly used strategy. Places buy orders below and sell orders above a reference price, capturing the spread as profit.

**How It Works:**
```
        SELL ORDER → reference_price × (1 + ask_spread)
              ↑
       [REFERENCE PRICE]  ← mid_price, best_bid, etc.
              ↓
         BUY ORDER → reference_price × (1 - bid_spread)
```

**Cycle (every `order_refresh_time` seconds):**
1. Calculate reference price
2. Create buy/sell order proposals at configured spreads
3. Apply modifiers (inventory skew, optimization, price bands)
4. Cancel stale orders
5. Place new orders
6. Wait for fills → repeat

**Core Parameters:**

| Parameter | Description | Example |
|-----------|-------------|---------|
| `bid_spread` | % below mid for buys | 1% = buy at $99 when mid is $100 |
| `ask_spread` | % above mid for sells | 1% = sell at $101 when mid is $100 |
| `order_amount` | Size per order | 0.1 ETH |
| `order_refresh_time` | Refresh interval | 15 seconds |

**Multi-Level Orders:**

| Parameter | Description |
|-----------|-------------|
| `order_levels` | Number of orders per side (e.g., 3) |
| `order_level_spread` | Spacing between levels (e.g., 0.5%) |
| `order_level_amount` | Size increment per level |

**Inventory Management:**

| Parameter | Description |
|-----------|-------------|
| `inventory_skew_enabled` | Turn on balancing |
| `inventory_target_base_pct` | Target ratio (50 = equal value in base/quote) |

Effect: If holding too much base asset → larger sells, smaller buys (and vice versa)

**Advanced Features:**

| Feature | Parameters | Use Case |
|---------|------------|----------|
| Hanging Orders | `hanging_orders_enabled` | Keep partial fills open |
| Order Optimization | `order_optimization_enabled` | Jump to top of order book |
| Ping Pong | `ping_pong_enabled` | Alternate buy/sell to stay neutral |
| Price Ceiling/Floor | `price_ceiling`, `price_floor` | Only buy below floor, sell above ceiling |
| Transaction Costs | `add_transaction_costs_to_orders` | Adjust prices for fees |

**Recommended Beginner Settings:**
```
bid_spread: 1.0
ask_spread: 1.0
order_amount: <small>
order_refresh_time: 30
order_levels: 1
inventory_skew_enabled: True
inventory_target_base_pct: 50
filled_order_delay: 60
```

**Risks:**
- Inventory drift (enable inventory skew)
- Fast market moves (orders fill at bad prices)
- Spread compression (low profit after fees)
- Capital lock-up (hanging orders tie up funds)

**Key Files:**
- `hummingbot/strategy/pure_market_making/pure_market_making.pyx` - Core logic
- `hummingbot/strategy/pure_market_making/pure_market_making_config_map.py` - Configuration
- `hummingbot/strategy/pure_market_making/inventory_skew_calculator.pyx` - Inventory balancing

### 1-Minute Chart Trading Strategies

For short-term/scalping on 1-minute candles, use the V2 directional strategies.

**Primary: V2 Directional RSI** (`scripts/v2_directional_rsi.py`)

How it works:
1. Fetches 1-minute candles from exchange
2. Calculates RSI indicator
3. LONG when RSI < 30 (oversold)
4. SHORT when RSI > 70 (overbought)
5. Triple barrier exit (stop loss, take profit, time limit)

Default configuration:
```
candles_interval: "1m"
candles_length: 60
rsi_low: 30
rsi_high: 70
stop_loss: 3%
take_profit: 1%
time_limit: 45 minutes
leverage: 10x
```

To run: `start --script v2_directional_rsi.py`

**Other 1-Minute Compatible Scripts:**

| Script | Indicator | Description |
|--------|-----------|-------------|
| `directional_strategy_macd_bb.py` | MACD + Bollinger Bands | Trend following with volatility |
| `directional_strategy_rsi_spot.py` | RSI | RSI for spot markets |
| `directional_strategy_bb_rsi_multi_timeframe.py` | BB + RSI | Multi-timeframe analysis |
| `directional_strategy_trend_follower.py` | EMA | Trend following |
| `macd_bb_directional_strategy.py` | MACD + BB | Combined signals |

All support configurable `candles_interval` - set to `"1m"` for 1-minute charts.

**Considerations for 1-Minute Trading:**

Pros:
- More trading opportunities
- Faster reaction to price moves

Cons:
- Higher fees (more trades)
- More noise/false signals
- Requires low-latency connection

Tips:
- Use on perpetuals with low fees
- Set conservative take_profit (0.5-1%)
- Always enable stop_loss
- Consider higher RSI thresholds (25/75) to reduce false signals

## Backtesting

Hummingbot supports backtesting strategies using historical candle data.

### Simple Backtesting (Script-Based)

**File:** `scripts/utility/backtest_mm_example.py`

Uses historical OHLCV candles to simulate market making:

```python
# Configure in the script:
exchange = "binance"
trading_pair = "ETH-USDT"
order_amount = 0.1
bid_spread_bps = 10    # 0.1%
ask_spread_bps = 10    # 0.1%
fee_bps = 10           # 0.1%
days = 7
interval = "1m"
```

To run:
```
start --script backtest_mm_example.py
status  # View results after completion
```

Results saved to CSV in data directory.

### V2 Backtesting Engine (Advanced)

**Location:** `hummingbot/strategy_v2/backtesting/`

Full backtesting framework for V2 controllers.

**Components:**
- `backtesting_engine_base.py` - Main engine
- `backtesting_data_provider.py` - Historical data provider
- `executors_simulator/position_executor_simulator.py` - Position simulation
- `executors_simulator/dca_executor_simulator.py` - DCA simulation

**Usage (Python/Jupyter):**
```python
from hummingbot.strategy_v2.backtesting.backtesting_engine_base import BacktestingEngineBase

engine = BacktestingEngineBase()
results = await engine.run_backtesting(
    controller_config=your_config,
    start=start_timestamp,
    end=end_timestamp,
    backtesting_resolution="1m",
    trade_cost=0.0006  # 0.06% fee
)

# Access results
print(results["results"])  # Performance metrics
print(results["executors"])  # Individual trade details
```

### Backtesting Metrics

| Metric | Description |
|--------|-------------|
| `net_pnl` | Total profit/loss percentage |
| `net_pnl_quote` | Total profit/loss in quote currency |
| `accuracy` | Win rate (profitable trades / total trades) |
| `sharpe_ratio` | Risk-adjusted return |
| `max_drawdown_pct` | Largest peak-to-trough decline |
| `profit_factor` | Gross profit / gross loss |
| `total_volume` | Total traded volume |
| `total_long` / `total_short` | Number of long/short positions |
| `accuracy_long` / `accuracy_short` | Win rate by side |

### Limitations

- Uses OHLCV candles (not tick data)
- Assumes fills at candle high/low prices
- No slippage simulation (only flat trade cost)
- Best suited for V2 controllers and directional strategies
- Market making backtests are simplified approximations

## Key Files

- `hummingbot/core/trading_core.py` - Core trading engine
- `hummingbot/connector/connector_base.pyx` - Base connector interface
- `hummingbot/strategy/strategy_base.pyx` - Base strategy class
- `hummingbot/strategy/script_strategy_base.py` - Simple strategy template
- `hummingbot/core/data_type/order_book.pyx` - Order book implementation
- `hummingbot/core/event/events.py` - Event definitions

## Testing Requirements

- **Minimum Coverage**: 80% for new code
- **Test Location**: `test/` directory, mirrors source structure
- **Base Class**: `IsolatedAsyncioWrapperTestCase` for async tests
- **Mocking**: Use `aioresponses` for HTTP, mock connectors for unit tests

## Git Workflow

- **Branch from**: `development` (not master)
- **Branch naming**: `feat/`, `fix/`, `refactor/`, `doc/`, `cleanup/`
- **Commit format**: `(prefix) description` (70 char max first line)
- **Always rebase** upstream changes before PR
