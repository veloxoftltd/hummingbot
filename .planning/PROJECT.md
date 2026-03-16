# Profitable Crypto Trading Bots

## What This Is

An automated crypto trading system built on Hummingbot that executes profitable trades using multi-indicator confluence signals, comprehensive risk management, regime-adaptive multi-strategy portfolio coordination, and a complete backtesting pipeline with walk-forward optimization and stress testing. Deployed on Binance Perpetuals testnet with 5 trading pairs.

## Core Value

**Bots must execute profitable trades.** Signal generation, position management, risk controls, and strategy validation all serve this single purpose.

## Current Milestone: v1.2 Testnet Validation & Live Deployment

**Goal:** Validate system performance on testnet, add shadow mode for live market validation, and deploy with real capital.

**Target features:**
- 2-week testnet validation run (hit Sharpe >1.0, win rate >50%, drawdown <20%)
- Shadow mode: signals on live data, log trades without execution
- Live deployment: swap testnet credentials for mainnet

## Current State

**v1.1 Shipped:** 2026-03-16
**Codebase:** ~47k lines Python, 233 files modified
**Tech Stack:** Hummingbot, Python 3.10+, pandas-ta, SQLAlchemy, Optuna, quantstats, Plotly

**Backtesting Pipeline (v1.1):**
- ParquetDataCache for fast historical data retrieval
- GridExecutorSimulator for grid strategy backtesting
- StrategyComparator with NormalizedBacktestResult for fair cross-strategy comparison
- WalkForwardOptimizer with Optuna TPE (WFE >50%, 100+ trades/window)
- MonteCarloSimulator with 1000+ scenarios and 95% confidence intervals
- StressTester with crash (30%) and volatility (2x/0.5x) simulation
- TearsheetReport with quantstats integration (70+ metrics)
- Regime-aware analysis (trending vs ranging via ADX 25)
- Multi-format export (HTML, Markdown, JSON)

**Trading System (v1.0):**
- SignalConfluence module (2-of-3 RSI+MACD+BB)
- MultiTimeframeFilter (5m entry + 1h + 4h confirmation)
- ATR-based risk barriers (stop loss, take profit, trailing stop)
- Kelly Criterion position sizing with Half Kelly default
- DrawdownMonitor state machine (20% halt)
- GridTradingV1 controller (ADX < 25 activation)
- FundingRateV1 controller (spot-perpetual arbitrage)
- PortfolioManager meta-controller (strategy coordination)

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
- ✓ Comprehensive backtesting for all v1.0 strategies — v1.1
- ✓ Strategy comparison (directional vs grid vs funding rate) — v1.1
- ✓ Parameter optimization with walk-forward validation — v1.1
- ✓ Stress testing (crashes, high volatility scenarios) — v1.1
- ✓ Performance reporting and visualization — v1.1

### Active

- [ ] 2-week testnet validation (Sharpe >1.0, win rate >50%, drawdown <20%)
- [ ] Shadow mode for live market validation
- [ ] Live deployment with real capital ($5k)

### Out of Scope

- High-frequency trading (<1 minute timeframe) — latency constraints
- DeFi/AMM strategies — focus on CEX first
- Custom indicators from scratch — pandas-ta sufficient
- New exchange connectors — existing 50+ cover needs
- Mobile app — CLI/Docker sufficient
- Tick-level simulation — OHLCV sufficient, tick data creates overfitting risk
- Order book replay — complexity without proportional value
- Automated strategy generation — leads to meta-overfitting

## Context

**Performance Targets:**
- Win rate: >50% (backtest shows 50.2%)
- Sharpe ratio: >1.0 for portfolio
- Max drawdown: <20% (enforced)
- Profit factor: >1.5

**Known Issues:**
- 77% RSI+MACD+BB win rate from Gate.io needs Binance validation
- Intermittent DNS connectivity in Docker (mitigated with backoff)
- Phase 9 CLI script for comprehensive reports is convenience gap (modules work via Python API)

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
| Parquet caching with Snappy | Balance speed vs storage | ✓ Good — fast re-runs |
| Optuna TPE sampler | Better than grid search for mixed params | ✓ Good — efficient search |
| WFE >50% threshold | Reject overfitted parameters | ✓ Good — prevents curve-fitting |
| 100+ trades per window | Statistical significance | ✓ Good — reliable validation |
| Monte Carlo with 1000 iterations | Balance precision vs compute | ✓ Good — stable confidence intervals |
| Quantstats for tearsheets | 70+ built-in metrics | ✓ Good — professional reports |
| periods_per_year=365 for crypto | 24/7 trading markets | ✓ Good — accurate annualization |

## Constraints

- **Exchange**: Binance (perpetuals + spot)
- **Framework**: Hummingbot (no rewrites)
- **Capital**: $1k-$10k deployment
- **Latency**: 1-minute minimum timeframe

---
*Last updated: 2026-03-16 after starting v1.2 milestone*
