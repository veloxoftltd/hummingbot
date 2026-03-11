# Profitable Crypto Trading Bots

## What This Is

A project to transform the existing Hummingbot trading infrastructure into a consistently profitable automated trading system. Currently running 5 RegimeFlexV1 bots on Binance Perpetuals with zero trade execution due to overly strict signal conditions. The goal is to research, implement, and deploy strategies that actually generate positive returns.

## Core Value

**Bots must execute profitable trades.** Signal generation, position management, and risk controls all serve this single purpose. A bot that doesn't trade is worthless; a bot that trades profitably is the goal.

## Requirements

### Validated

- ✓ Multi-exchange connector framework — existing (50+ exchanges)
- ✓ V2 strategy controller/executor architecture — existing
- ✓ RegimeFlexV1 adaptive strategy (ADX regime detection) — existing
- ✓ Docker deployment infrastructure — existing
- ✓ Technical indicators (EMA, RSI, BB, ADX, SuperTrend) — existing
- ✓ Backtesting engine — existing

### Active

- [ ] Strategies that generate trade signals in current market conditions
- [ ] Profitable signal accuracy (>50% win rate with favorable R:R)
- [ ] Multi-market support (perpetuals + spot)
- [ ] Research-backed parameter optimization
- [ ] Real-time performance monitoring
- [ ] Risk management (position sizing, max drawdown limits)

### Out of Scope

- Building new exchange connectors — use existing 50+
- High-frequency trading (<1s timeframes) — latency constraints
- DeFi/AMM strategies — focus on CEX perpetuals and spot first
- Custom indicators from scratch — leverage pandas-ta library

## Context

**Current State:**
- 5 bots running: LINK, ADA, DOT, XRP, DOGE (Binance Perpetual testnet)
- RegimeFlexV1 controller with ADX=25 threshold
- 0 trades executed due to strict BB/RSI signal conditions
- Intermittent DNS connectivity issues in Docker containers

**Capital & Risk:**
- $1k-$10k deployment capital
- Aggressive risk tolerance
- Timeline: profitable within weeks

**Research Sources:**
- Crypto trading bot discussions on X (Twitter)
- Hummingbot community strategies
- Academic papers on algorithmic trading
- Successful open-source bot configurations

**Technical Environment:**
- Hummingbot framework (Python 3.10+, Cython optimized)
- V2 strategy architecture with controllers/executors
- pandas-ta for technical indicators
- Docker deployment with SQLite state storage

## Constraints

- **Exchange**: Binance (perpetuals + spot) — existing API keys and infrastructure
- **Framework**: Hummingbot — leverage existing codebase, don't rewrite
- **Capital**: $1k-$10k — position sizing must respect capital limits
- **Latency**: 1-minute minimum timeframe — not HFT

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Aggressive risk tolerance | User wants maximum returns, willing to accept drawdowns | — Pending |
| Multiple markets (perps + spot) | Diversification and more opportunities | — Pending |
| Research-first approach | Don't guess — find what actually works | — Pending |
| Fix signals before adding strategies | Current bots don't trade; that's the first problem | — Pending |

---
*Last updated: 2026-03-11 after initialization*
