# Stack Research: Shadow Mode & Live Deployment (v1.2)

**Domain:** Trading system shadow mode and live deployment
**Researched:** 2026-03-16
**Confidence:** HIGH

## Executive Summary

Shadow mode and live deployment on Binance require **ZERO new library dependencies**. Hummingbot's existing infrastructure already provides:
- Paper trade exchange for spot markets (built-in)
- Binance Perpetual testnet connector (built-in, just swap domain)
- MQTT notifier system (built-in)
- Event logging (built-in)

The work is **configuration and wrapper code**, not new dependencies.

---

## v1.2 Stack Additions

### NONE REQUIRED for Core Functionality

The existing stack fully supports shadow mode and live deployment:

| Existing Technology | Version | Purpose | Status |
|---------------------|---------|---------|--------|
| Hummingbot | current | Paper trade, connectors, event system | Already installed |
| pandas-ta | >=0.4.71b | Technical indicators | Already installed |
| SQLAlchemy | >=1.4.49 | Trade logging to SQLite | Already installed |
| commlib-py | 0.11.5 | MQTT notifications | Already installed |

### Optional Enhancement: Telegram Notifications

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| python-telegram-bot | 21.x | Telegram alerts | If MQTT not sufficient for alerting |

**Rationale:** Hummingbot has NotifierBase but no built-in Telegram notifier. If real-time mobile alerts are needed, add this. Otherwise, MQTT logging is sufficient for monitoring.

**Installation (only if needed):**
```bash
pip install python-telegram-bot==21.0
```

## What's Already Built-In

### Shadow Mode Components

**Paper Trade Exchange:** `/hummingbot/connector/exchange/paper_trade/paper_trade_exchange.pyx`
- Simulates order execution on live order book data
- No real orders placed
- Built-in balance tracking
- Works with spot markets

**Limitation for Perpetuals:** The built-in `PaperTradeExchange` is for **spot** only. For perpetual shadow mode, you need a **thin wrapper** approach:

```python
# Shadow mode for perpetuals = controller that logs signals but doesn't execute
class ShadowModeController:
    def determine_executor_actions(self):
        actions = self._generate_signal_actions()  # Normal signal logic
        self._log_shadow_trade(actions)  # Log what WOULD happen
        return []  # Return empty to prevent execution
```

**Event Logger:** `/hummingbot/core/event/event_logger.pyx`
- Captures all order events
- Stores in memory with deque (recent 50 + all fills)
- Can persist to database via SQLAlchemy

### Live Deployment Components

**Binance Perpetual Testnet:**
```python
# Constants in binance_perpetual_constants.py
DOMAIN = "binance_perpetual"           # Production
TESTNET_DOMAIN = "binance_perpetual_testnet"  # Testnet

PERPETUAL_BASE_URL = "https://fapi.binance.com/fapi/"     # Production
TESTNET_BASE_URL = "https://testnet.binancefuture.com/fapi/"  # Testnet
```

**Switching testnet to mainnet:** Change connector name from `binance_perpetual_testnet` to `binance_perpetual` and update API credentials.

**MQTT Remote Interface:** `/hummingbot/remote_iface/mqtt.py`
- Real-time log streaming
- Remote commands (start/stop/status)
- Event notifications
- Status updates

**Kill Switch:** `/hummingbot/core/utils/kill_switch.py`
- `ActiveKillSwitch` stops trading at configured P&L threshold
- Already integrated with TradingCore

**NotifierBase:** `/hummingbot/notifier/notifier_base.py`
- Async message queue
- Extensible for custom notification backends
- Used by MQTT system

## Integration Points

### Shadow Mode Implementation

**Approach 1: Controller-Level Shadow (Recommended)**

Modify the existing controller to log signals without executing:

```python
class ShadowConfig(DirectionalTradingControllerConfigBase):
    shadow_mode: bool = Field(default=False, description="Log signals without execution")

class DirectionalController(DirectionalTradingControllerBase):
    def determine_executor_actions(self) -> List[ExecutorAction]:
        actions = self._calculate_actions()

        if self.config.shadow_mode:
            self._log_shadow_signals(actions)
            return []  # No execution

        return actions
```

**Approach 2: Exchange-Level Shadow**

Use paper trade connector with live data feed:
- Already exists for spot: `binance_paper_trade`
- For perpetuals: wrap `BinancePerpetualDerivative` with execution disabled

### Live Deployment Checklist

**Configuration changes only:**

1. **Connector switch:** `binance_perpetual_testnet` -> `binance_perpetual`
2. **API credentials:** Update in `conf/connectors/binance_perpetual.yml`
3. **Position mode:** Verify HEDGE vs ONEWAY matches account setting
4. **Kill switch:** Enable with appropriate threshold
5. **Allocation limits:** Verify $5k total, $500 per symbol

**No code changes required for basic live deployment.**

## What NOT to Add

| Avoid | Why | Use Instead |
|-------|-----|-------------|
| ccxt | Redundant - Hummingbot has native Binance connector | `BinancePerpetualDerivative` |
| pandas (additional) | Already included | Use existing |
| asyncpg/PostgreSQL | Overkill for single-bot deployment | SQLite (existing) |
| redis | Overkill for single-instance | In-memory + SQLite (existing) |
| fastapi | Not needed - Hummingbot has MQTT remote interface | MQTT |
| Custom logging framework | Hummingbot has logging built-in | `hummingbot.logger` |

## Version Compatibility

| Component | Tested With | Notes |
|-----------|-------------|-------|
| Python | 3.10.12+ | Required for Hummingbot |
| Binance API | v1/v2 | Perpetual endpoints supported |
| MQTT | commlib-py 0.11.5 | Specific version required |

## Architecture Notes

### Shadow Mode Data Flow

```
Live Market Data (Binance)
        |
        v
Candles/Order Book Data Provider
        |
        v
SignalConfluence Controller (existing v1.0)
        |
        v
[SHADOW MODE CHECK]
        |
        +-> If shadow: Log to SQLite + MQTT notification
        |
        +-> If live: Create ExecutorAction -> Executor -> Real Trade
```

### Live Deployment Data Flow

```
[Same as testnet, different endpoint]

binance_perpetual_testnet  ->  binance_perpetual
        |                             |
        v                             v
testnet.binancefuture.com      fapi.binance.com
```

## Shadow Mode Signal Logging Schema

Extend existing SQLAlchemy models:

```python
# Suggested schema - no new library needed
class ShadowSignal(Base):
    __tablename__ = "shadow_signals"

    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
    symbol = Column(String(20))
    signal = Column(Integer)  # 1=long, -1=short, 0=neutral
    indicator_rsi = Column(Integer)
    indicator_macd = Column(Integer)
    indicator_bb = Column(Integer)
    hypothetical_entry_price = Column(Float)
    hypothetical_position_size = Column(Float)
    regime = Column(String(10))  # "trending" or "ranging"
```

## Sources

- Hummingbot codebase analysis (HIGH confidence)
- `/hummingbot/connector/exchange/paper_trade/paper_trade_exchange.pyx` - Paper trade implementation
- `/hummingbot/connector/derivative/binance_perpetual/binance_perpetual_constants.py` - Testnet/mainnet URLs
- `/hummingbot/client/config/client_config_map.py` - Paper trade config (lines 196-228)
- `/hummingbot/notifier/notifier_base.py` - Notification system
- `/hummingbot/remote_iface/mqtt.py` - MQTT remote interface

---

## v1.1 Stack (Previously Researched - DO NOT RE-ADD)

The following was researched and added for v1.1 backtesting:

| Technology | Version | Purpose | Status |
|------------|---------|---------|--------|
| joblib | >=1.5.3 | Parallel execution | Added in v1.1 |
| pyarrow | >=23.0.1 | Parquet storage | Added in v1.1 |
| plotly | >=6.5.2 | Visualization | Added in v1.1 |
| quantstats | >=0.0.81 | Performance metrics | Added in v1.1 |

---

*Stack research for: v1.2 Shadow Mode & Live Deployment*
*Key finding: Zero new dependencies needed - configuration and wrapper code only*
*Researched: 2026-03-16*
