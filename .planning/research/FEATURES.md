# Feature Research: Shadow Mode & Live Deployment (v1.2)

**Domain:** Trading bot validation and production deployment
**Researched:** 2026-03-16
**Confidence:** HIGH

## Executive Summary

This research covers the v1.2 milestone features: shadow mode (signal logging without execution) and live deployment. The existing v1.0/v1.1 infrastructure provides a solid foundation with paper trading capabilities, signal generation, and testnet deployment already working. The gap is in creating a **signal-only mode** that logs trade decisions without executing, and establishing a **safe promotion path** from testnet to mainnet.

**Key Finding:** Hummingbot already has `PaperTradeExchange` infrastructure and separate testnet/mainnet connectors. Shadow mode requires intercepting signals before execution and logging decisions. Live deployment is primarily a configuration swap with pre-deployment verification.

## Existing Infrastructure (Already Built)

| Component | Location | Capability |
|-----------|----------|------------|
| `PaperTradeExchange` | `connector/exchange/paper_trade/` | Full paper trading with simulated fills |
| `SignalConfluence` | `controllers/directional_trading/signal_confluence.py` | 2-of-3 signal generation (RSI+MACD+BB) |
| `MultiTimeframeFilter` | `controllers/directional_trading/multi_tf_filter.py` | Position size multiplier (5m+1h+4h) |
| `DrawdownMonitor` | `controllers/directional_trading/risk_utils/` | Trading halt state machine (20% threshold) |
| `PortfolioManager` | `controllers/portfolio_management/portfolio_manager.py` | Multi-strategy coordination |
| `binance_perpetual_testnet` | `connector/derivative/binance_perpetual/` | Separate testnet API domain |
| `conf_client.yml` | `conf/conf_client.yml` | Paper trade config with balances |
| `portfolio_manager.yml` | `conf/controllers/portfolio_manager.yml` | Current testnet deployment config |

**Gap Analysis:** The infrastructure handles paper trading (simulated execution) and testnet trading (real execution on test funds). The v1.2 milestone needs: signal-only logging (no simulated fills), structured decision audit trail, shadow P&L calculation, and mainnet credential swap.

## Feature Landscape

### Table Stakes (Users Expect These)

Features users assume exist when deploying trading bots to production. Missing these = operational risk.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Signal logging without execution | Standard validation step before risking capital | LOW | Intercept signals, log decision, skip execution |
| Live data connectivity | Real market prices required for accurate validation | LOW | Already working via testnet; same data feeds |
| Trade decision audit trail | Regulatory and debugging necessity | LOW | Log timestamp, signal details, indicators, decision rationale |
| Performance metrics tracking | Compare shadow vs actual; validate strategy | LOW | Sharpe, win rate, drawdown - already have calculation code |
| Credential swap mechanism | Standard testnet-to-mainnet workflow | LOW | Hummingbot supports `binance_perpetual` vs `binance_perpetual_testnet` |
| Balance verification | Confirm sufficient funds before live | LOW | Exchange API calls; already in connector |
| Position limit enforcement | Risk management requirement | LOW | Already have $500/symbol and $5000 total limits |
| Emergency stop capability | Kill switch for live trading | LOW | Hummingbot has `kill_switch_mode` in conf_client.yml |

### Differentiators (Competitive Advantage)

Features that improve validation confidence and deployment safety beyond basics.

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| Side-by-side shadow comparison | Run shadow alongside testnet, compare trade decisions | MEDIUM | Validates signal generation matches execution |
| Slippage pre-analysis | Estimate live slippage from testnet fills | LOW | Already have slippage_tracker.py |
| Automatic shadow-to-live promotion | Graduate after N consecutive profitable days | MEDIUM | Reduces human error in deployment decisions |
| Live market latency monitoring | Track order book update delays | LOW | Important for timing-sensitive strategies |
| Multi-exchange shadow mode | Test on backup exchange simultaneously | MEDIUM | Fallback for exchange outages |
| Funding rate opportunity logging | Track missed funding arb in shadow mode | LOW | Validates FundingRateV1 controller timing |
| Regime switch logging | Track ADX transitions during shadow | LOW | Validates PortfolioManager regime detection |
| Position sizing validation | Compare recommended vs actual position sizes | LOW | Validates Kelly sizer behavior |

### Anti-Features (Commonly Requested, Often Problematic)

Features that seem good but create problems in shadow/live deployment.

| Feature | Why Requested | Why Problematic | Alternative |
|---------|---------------|-----------------|-------------|
| Automatic live deployment | Convenience | No human review of shadow results | Manual promotion with checklist |
| Real-time paper trading P&L | Gamification | Creates false confidence; paper != live | Focus on signal accuracy metrics |
| Shadow on multiple accounts | Parallel testing | Rate limit exhaustion; complexity | Sequential testing |
| Live trading without testnet | Speed to market | Skips validation; invites losses | Mandatory testnet phase |
| Partial live deployment | Cautious approach | Split monitoring burden; inconsistent data | All-or-nothing per symbol |
| Auto-scaling position sizes | Aggressive growth | Drawdown amplification | Manual position size updates |
| Secret credential auto-load | Convenience | Security risk; accidental mainnet | Explicit confirmation required |

## Feature Dependencies

```
[Shadow Mode Core]
    |--requires--> [Live data feed] (existing)
    |--requires--> [Signal generation] (existing: SignalConfluence, MultiTimeframeFilter)
    |--requires--> [Signal logging infrastructure] (new)

[Signal Logging]
    |--requires--> [Trade decision model] (new: signal + indicators + timestamp)
    |--enhances--> [Performance tracking] (existing: backtest metrics)

[Live Deployment]
    |--requires--> [Shadow Mode validation] (P/L and signal accuracy thresholds)
    |--requires--> [Credential swap] (testnet -> mainnet API keys)
    |--requires--> [Balance verification] (check mainnet funds)
    |--requires--> [Position limits] (existing: $500/symbol, $5000 total)

[Emergency Stop]
    |--conflicts--> [Auto-recovery] (halted state should stay halted)
    |--enhances--> [Live Deployment] (safety requirement)
```

### Dependency Notes

- **Shadow Mode requires Signal Generation:** Already have SignalConfluence and MultiTimeframeFilter from v1.0
- **Live Deployment requires Shadow Validation:** Must pass performance thresholds before mainnet
- **Emergency Stop conflicts with Auto-Recovery:** Once halted, require manual intervention to resume
- **Credential Swap is independent:** Just configuration change; no code dependency

## MVP Definition

### Launch With (v1.2 Shadow Mode)

Minimum viable shadow mode to validate strategy on live market data.

- [x] Live data feed connection (existing via testnet infrastructure)
- [ ] Signal-only mode (generate signals, log decisions, no execution)
- [ ] Trade decision logging (JSON format: timestamp, symbol, signal, indicators, decision)
- [ ] Performance metrics calculation (compare shadow signals to actual market moves)
- [ ] Shadow P&L tracking (what P&L would have been if signals were executed)

### Launch With (v1.2 Live Deployment)

Minimum viable live deployment to trade with real capital.

- [ ] Credential swap mechanism (testnet -> mainnet API keys)
- [ ] Pre-deployment balance check (verify sufficient USDT on mainnet)
- [ ] Position limit enforcement (already exists: $500/symbol, $5000 total)
- [ ] Kill switch activation (enable emergency stop capability)
- [ ] Manual deployment confirmation (explicit user action required)

### Add After Validation (v1.3+)

Features to add once core shadow/live is working.

- [ ] Side-by-side comparison dashboard (trigger: running both modes concurrently)
- [ ] Automatic shadow-to-live promotion (trigger: 7 consecutive profitable days)
- [ ] Multi-exchange fallback (trigger: exchange reliability concerns)
- [ ] Live latency monitoring (trigger: timing issues in production)

### Future Consideration (v2+)

Features to defer until system proves profitable in production.

- [ ] Auto-scaling positions (defer: requires proven profitability first)
- [ ] Additional exchange connectors (defer: Binance sufficient for initial deployment)
- [ ] Real-time alerting (defer: manual monitoring acceptable at $5k scale)

## Feature Prioritization Matrix

| Feature | User Value | Implementation Cost | Priority |
|---------|------------|---------------------|----------|
| Signal-only mode | HIGH | LOW | P1 |
| Trade decision logging | HIGH | LOW | P1 |
| Shadow P&L tracking | HIGH | LOW | P1 |
| Credential swap | HIGH | LOW | P1 |
| Balance verification | HIGH | LOW | P1 |
| Kill switch | HIGH | LOW | P1 |
| Performance comparison | MEDIUM | LOW | P2 |
| Regime switch logging | MEDIUM | LOW | P2 |
| Slippage pre-analysis | MEDIUM | LOW | P2 |
| Side-by-side comparison | MEDIUM | MEDIUM | P3 |
| Auto-promotion | LOW | MEDIUM | P3 |
| Multi-exchange shadow | LOW | MEDIUM | P3 |

**Priority key:**
- P1: Must have for v1.2 launch (shadow mode and live deployment)
- P2: Should have, add in v1.2 if time permits
- P3: Nice to have, defer to v1.3+

## Shadow Mode Detailed Requirements

### Signal Logging Schema

```python
class TradeDecision(BaseModel):
    """Schema for logged trade decisions in shadow mode."""
    timestamp: datetime
    symbol: str
    signal: int  # 1 = long, -1 = short, 0 = no signal
    confidence: float  # MTF filter multiplier

    # Indicator values for debugging
    rsi_value: float
    macd_value: float
    bbp_value: float
    adx_value: float

    # Regime context
    regime: str  # "trending" or "ranging"
    active_strategy: str  # "directional", "grid", "funding"

    # Position sizing
    kelly_fraction: float
    recommended_size_quote: Decimal

    # Risk barriers
    stop_loss_price: Decimal
    take_profit_price: Decimal
    trailing_delta: Decimal

    # Market context
    entry_price: Decimal
    bid_price: Decimal
    ask_price: Decimal
    spread_bps: float

    # Would-be execution
    would_enter: bool
    would_exit: bool
    exit_reason: Optional[str]  # "stop_loss", "take_profit", "trailing", "signal_change"
```

### Performance Comparison Metrics

| Metric | Shadow Mode | Live Mode | Action If Different |
|--------|-------------|-----------|---------------------|
| Signal count | Log | Actual trades | Should match |
| Win rate | Calculated | Actual | Within 5% tolerance |
| Average R:R | Calculated | Actual | Within 10% tolerance |
| Max drawdown | Calculated | Actual | Shadow should be close |
| Sharpe ratio | Calculated | Actual | Shadow should be higher (no slippage) |
| Slippage | 0 (assumed) | Measured | Track for adjustment |

### Shadow Mode Implementation Approach

Based on Hummingbot's architecture, shadow mode can be implemented by:

1. **ShadowModeController** - Wraps existing controllers (RegimeFlexV1, GridTradingV1, etc.)
2. Receives signals from wrapped controller
3. Logs decisions to SQLAlchemy/JSON
4. Calculates would-be P&L based on subsequent price movements
5. Never calls connector.buy() or connector.sell()

```python
class ShadowModeController:
    """Wrapper that logs signals without executing trades."""

    def __init__(self, wrapped_controller, db_session):
        self.wrapped = wrapped_controller
        self.db = db_session
        self.open_shadow_positions = {}  # symbol -> entry_price

    def on_signal(self, signal: TradeDecision):
        """Log signal and update shadow positions."""
        self.db.add(signal)

        if signal.would_enter:
            self.open_shadow_positions[signal.symbol] = signal.entry_price

        if signal.would_exit:
            entry = self.open_shadow_positions.pop(signal.symbol, None)
            if entry:
                pnl = (signal.entry_price - entry) * signal.signal
                self.db.add(ShadowPnL(symbol=signal.symbol, pnl=pnl))
```

## Live Deployment Checklist

### Pre-Deployment Verification

1. **Shadow Performance Validation**
   - [ ] 2+ weeks of shadow data collected
   - [ ] Win rate > 50% in shadow mode
   - [ ] Sharpe ratio > 1.0 calculated
   - [ ] Max drawdown < 20% in shadow
   - [ ] Signal frequency > 10/week/symbol

2. **Mainnet Account Setup**
   - [ ] Binance Perpetual mainnet account created
   - [ ] API key generated with trading permissions
   - [ ] IP whitelist configured (if applicable)
   - [ ] 2FA enabled on account
   - [ ] Initial deposit of $5,000+ USDT

3. **Configuration Swap**
   - [ ] Backup testnet configuration
   - [ ] Update connector from `binance_perpetual_testnet` to `binance_perpetual`
   - [ ] Verify new API credentials work (balance check)
   - [ ] Confirm position limits unchanged ($500/symbol, $5000 total)

4. **Risk Controls**
   - [ ] Kill switch enabled
   - [ ] Drawdown halt threshold set (20%)
   - [ ] Per-symbol limits enforced
   - [ ] Emergency contact procedures documented

5. **Monitoring Setup**
   - [ ] Log file rotation configured
   - [ ] Database backup scheduled
   - [ ] Health check endpoint (if applicable)
   - [ ] Human monitoring schedule established

### Deployment Sequence

1. Start in shadow mode on mainnet (signals only, no execution)
2. Run for 24 hours, verify signal generation matches testnet
3. Enable live execution with minimum position sizes
4. Monitor first 10 trades manually
5. Gradually increase to full position sizes over 3-5 days

### Credential Swap Details

Hummingbot uses separate connector configurations for testnet vs mainnet:

```yaml
# Testnet (current - conf/connectors/binance_perpetual_testnet.yml)
connector: binance_perpetual_testnet
binance_perpetual_testnet_api_key: <testnet_key>
binance_perpetual_testnet_api_secret: <testnet_secret>

# Mainnet (new - conf/connectors/binance_perpetual.yml)
connector: binance_perpetual
binance_perpetual_api_key: <mainnet_key>
binance_perpetual_api_secret: <mainnet_secret>
```

API endpoints automatically switch:
- Testnet: `https://testnet.binancefuture.com/fapi/`
- Mainnet: `https://fapi.binance.com/fapi/`

### Kill Switch Configuration

Already exists in `conf/conf_client.yml`:

```yaml
kill_switch_mode: {}
```

For v1.2, configure as:
```yaml
kill_switch_mode:
  kill_switch_enabled: true
  kill_switch_rate: -0.20  # Halt at 20% loss
```

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Shadow P&L not matching live | MEDIUM | HIGH | Account for slippage in shadow calculations |
| Credential confusion (testnet vs mainnet) | MEDIUM | CRITICAL | Explicit naming, confirmation prompts |
| Position limits bypassed | LOW | HIGH | Enforce in code, not just config |
| Emergency stop not triggered | LOW | CRITICAL | Test kill switch before going live |
| Data feed latency hiding losses | MEDIUM | MEDIUM | Monitor feed health separately |
| Rate limit exhaustion | LOW | MEDIUM | Already have 100% allocation, monitor usage |

## Sources

### Hummingbot Infrastructure
- Paper trade exchange: `/hummingbot/connector/exchange/paper_trade/paper_trade_exchange.pyx`
- Testnet vs mainnet: `/hummingbot/connector/derivative/binance_perpetual/binance_perpetual_constants.py`
- Configuration: `/conf/conf_client.yml` (paper_trade section)

### Industry Best Practices
- [Best Paper Trading Platforms For Algo Traders In 2026](https://blog.pickmytrade.io/best-paper-trading-platforms-algo-traders-2026/)
- [Testnet to Mainnet: The Checklist Every Developer Needs](https://future.forem.com/ribhavmodi/testnet-to-mainnet-the-checklist-every-developer-needs-before-deploying-real-money-1ipl)
- [Step-by-Step Crypto Trading Bot Development Guide (2026)](https://appinventiv.com/blog/crypto-trading-bot-development/)
- [I Spent 6 Months Building Trading Bots - What Actually Works](https://medium.com/@barronqasem/i-built-trading-bots-that-made-money-while-i-slept-heres-how-you-can-too-6a466ea0d184)
- [OpenZeppelin: Preparing for Mainnet](https://docs.openzeppelin.com/learn/preparing-for-mainnet)

---
*Feature research for: Shadow Mode & Live Deployment (v1.2)*
*Researched: 2026-03-16*
