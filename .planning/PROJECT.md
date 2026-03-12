# Profitable Crypto Trading Bots

## What This Is

An automated crypto trading system built on Hummingbot that executes profitable trades using multi-indicator confluence signals, comprehensive risk management, and regime-adaptive multi-strategy portfolio coordination. Deployed on Binance Perpetuals testnet with 5 trading pairs.

## Core Value

**Bots must execute profitable trades.** Signal generation, position management, and risk controls all serve this single purpose.

## Current Milestone: v1.1 Comprehensive Backtesting

**Goal:** Build a complete backtesting pipeline that validates strategies, compares performance, optimizes parameters, and stress tests the portfolio before live deployment.

**Target features:**
- Validate all v1.0 strategies against historical data
- Compare directional vs grid vs funding rate performance
- Optimize parameters with walk-forward validation
- Stress test against market crashes and high volatility
- Generate clear performance reports

## v1.0 Shipped

**Shipped:** 2026-03-12
**Codebase:** ~25k lines Python, 140 files modified
**Tech Stack:** Hummingbot, Python 3.10+, pandas-ta, SQLAlchemy

**Components built:**
- SignalConfluence module (2-of-3 RSI+MACD+BB, 77% target win rate)
- MultiTimeframeFilter (5m entry + 1h + 4h trend confirmation)
- ATR-based risk barriers (stop loss, take profit, trailing stop)
- Kelly Criterion position sizing with Half Kelly default
- DrawdownMonitor state machine (20% halt, 10% resume)
- WalkForwardValidator (70/15/15 train/validate/test)
- ParameterSensitivityAnalyzer (grid search, robustness scoring)
- LIMIT_MAKER entry orders with market fallback
- Slippage tracker with 0.1% alert threshold
- GridTradingV1 controller (ADX < 25 activation)
- FundingRateV1 controller (spot-perpetual arbitrage)
- PortfolioManager meta-controller (strategy coordination)
- Testnet deployment scripts and daily summary reports

**Deployment:**
- 5 symbols: LINK, ADA, DOT, XRP, DOGE (Binance Perpetual testnet)
- Per-symbol limit: $500
- Total portfolio limit: $5,000
- Drawdown halt: 25%

## Requirements

### Validated

- ✓ Multi-indicator confluence (RSI+MACD+BB) — v1.0
- ✓ Multi-timeframe confirmation (5m+1h+4h) — v1.0
- ✓ Transaction cost modeling (0.1% per trade) — v1.0
- ✓ Signal calibration (>10 trades/week) — v1.0
- ✓ Stop loss on all positions (1-2% max) — v1.0
- ✓ Take profit with 2:1 R:R minimum — v1.0
- ✓ Kelly Criterion position sizing — v1.0
- ✓ Portfolio max drawdown limit (20%) — v1.0
- ✓ Trailing stop loss (ATR-based) — v1.0
- ✓ Real-time monitoring dashboard — v1.0
- ✓ Walk-forward optimization — v1.0
- ✓ Out-of-sample validation (<15% degradation) — v1.0
- ✓ Parameter sensitivity testing — v1.0
- ✓ Testnet deployment infrastructure — v1.0
- ✓ ADX regime detection — v1.0
- ✓ Regime-based strategy switching — v1.0
- ✓ Grid trading for ranging markets — v1.0
- ✓ Funding rate arbitrage — v1.0
- ✓ Multi-strategy portfolio coordination — v1.0
- ✓ Limit orders for fee reduction — v1.0
- ✓ Slippage tracking (<0.1% target) — v1.0
- ✓ DNS/connectivity resilience — v1.0

### Active

- [ ] Comprehensive backtesting pipeline for all v1.0 strategies
- [ ] Strategy comparison (directional vs grid vs funding rate)
- [ ] Parameter optimization with walk-forward validation
- [ ] Stress testing (crashes, high volatility scenarios)
- [ ] Performance reporting and visualization

### Deferred to v1.2

- [ ] 2-week testnet validation run
- [ ] Live performance vs backtest comparison
- [ ] Production deployment with real capital

### Out of Scope

- High-frequency trading (<1 minute timeframe) — latency constraints
- DeFi/AMM strategies — focus on CEX first
- Custom indicators from scratch — pandas-ta sufficient
- New exchange connectors — existing 50+ cover needs
- Mobile app — CLI/Docker sufficient

## Context

**Performance Targets:**
- Win rate: >50% (backtest shows 50.2%)
- Sharpe ratio: >1.0 for portfolio
- Max drawdown: <20% (enforced)
- Profit factor: >1.5

**Known Issues:**
- 77% RSI+MACD+BB win rate from Gate.io needs Binance validation
- Intermittent DNS connectivity in Docker (mitigated with backoff)

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| 2-of-3 indicator confluence | Balance signal quality vs frequency | ✓ Good — generates trades |
| Half Kelly position sizing | Reduce volatility vs full Kelly | ✓ Good — safer defaults |
| ADX 25 threshold for regime | Standard industry practice | ✓ Good — clear separation |
| 5m entry timeframe | User preference for scalping | ✓ Good — more opportunities |
| LIMIT_MAKER entries | 0.02% maker vs 0.04% taker | ✓ Good — fee reduction |
| Ranging skip vs mean-reversion | Simplicity, focus on trends | ✓ Good — avoided complexity |
| Binary drawdown halt | Simple state machine | ✓ Good — clear rules |

## Constraints

- **Exchange**: Binance (perpetuals + spot)
- **Framework**: Hummingbot (no rewrites)
- **Capital**: $1k-$10k deployment
- **Latency**: 1-minute minimum timeframe

---
*Last updated: 2026-03-12 after starting v1.1 milestone*
