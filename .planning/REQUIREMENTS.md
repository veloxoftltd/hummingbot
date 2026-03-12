# Requirements: Profitable Crypto Trading Bots

**Defined:** 2026-03-11
**Core Value:** Bots must execute profitable trades

## v1 Requirements

Requirements for profitable trading system. Each maps to roadmap phases.

### Signal Generation

- [x] **SIG-01**: Bot implements multi-indicator confluence (RSI + MACD + BB combination for 77% win rate)
- [x] **SIG-02**: Bot confirms signals across multiple timeframes (1h entry + 4h trend + 1D direction)
- [x] **SIG-03**: Backtest includes realistic transaction costs (0.1% minimum per trade)
- [x] **SIG-04**: Signal thresholds calibrated to generate >10 trades per week per bot

### Risk Management

- [x] **RISK-01**: Bot enforces stop loss on all positions (1-2% max loss per trade)
- [x] **RISK-02**: Bot sets take profit with minimum 2:1 risk-reward ratio
- [x] **RISK-03**: Bot uses adaptive position sizing (Kelly Criterion or Half Kelly)
- [x] **RISK-04**: Portfolio enforces max drawdown limit (20% for aggressive)
- [x] **RISK-05**: Bot implements trailing stop loss (volatility-adjusted)
- [x] **RISK-06**: Real-time monitoring shows daily PnL, drawdown, and trade count

### Validation

- [x] **VAL-01**: All strategies validated with walk-forward optimization (not just backtesting)
- [x] **VAL-02**: Out-of-sample performance within 15% of in-sample results
- [x] **VAL-03**: Parameter sensitivity testing shows robustness (not overfit)
- [x] **VAL-04**: Testnet deployment runs minimum 2 weeks before live capital

### Strategy Diversity

- [x] **STRAT-01**: Bot detects market regime using ADX (trending vs ranging)
- [x] **STRAT-02**: System switches strategies based on detected regime
- [x] **STRAT-03**: Grid trading controller for ranging markets (ADX < 25)
- [x] **STRAT-04**: Funding rate arbitrage for market-neutral income
- [x] **STRAT-05**: Multi-strategy portfolio with allocation rules

### Execution Quality

- [x] **EXEC-01**: Bot uses limit orders (maker) where possible for fee reduction
- [x] **EXEC-02**: Order slippage tracked and optimized (<0.1% target)
- [x] **EXEC-03**: DNS/connectivity issues don't prevent order execution

## v2 Requirements

Deferred to future release. Tracked but not in current roadmap.

### Advanced Features

- **ADV-01**: Twitter/Reddit sentiment analysis integration
- **ADV-02**: Smart order routing (TWAP/VWAP for large orders)
- **ADV-03**: Cross-exchange arbitrage opportunities
- **ADV-04**: Machine learning regime detection (HMM, Random Forest)
- **ADV-05**: Multi-asset correlation analysis

### Spot Markets

- **SPOT-01**: Spot trading strategies (not just perpetuals)
- **SPOT-02**: Spot-perpetual basis arbitrage

## Out of Scope

Explicitly excluded. Documented to prevent scope creep.

| Feature | Reason |
|---------|--------|
| High-frequency trading (<1 minute timeframe) | Latency constraints, infrastructure requirements |
| DeFi/AMM strategies | Focus on CEX first; complexity/risk |
| Custom indicators from scratch | pandas-ta library sufficient per research |
| New exchange connectors | Existing 50+ connectors cover needs |
| Mobile app | Web/CLI interface sufficient |

## Traceability

Which phases cover which requirements. Updated during roadmap creation.

| Requirement | Phase | Status |
|-------------|-------|--------|
| SIG-01 | Phase 1 | **Complete** |
| SIG-02 | Phase 1 | **Complete** |
| SIG-03 | Phase 1 | Complete |
| SIG-04 | Phase 1 | **Complete** |
| RISK-01 | Phase 2 | **Complete** |
| RISK-02 | Phase 2 | **Complete** |
| RISK-03 | Phase 2 | **Complete** |
| RISK-04 | Phase 2 | Complete |
| RISK-05 | Phase 2 | **Complete** |
| RISK-06 | Phase 2 | **Complete** |
| VAL-01 | Phase 3 | Complete |
| VAL-02 | Phase 3 | Complete |
| VAL-03 | Phase 3 | Complete |
| VAL-04 | Phase 4 | Complete |
| STRAT-01 | Phase 1 | **Complete** |
| STRAT-02 | Phase 1 | **Complete** |
| STRAT-03 | Phase 5 | **Complete** |
| STRAT-04 | Phase 5 | **Complete** |
| STRAT-05 | Phase 5 | **Complete** |
| EXEC-01 | Phase 4 | **Complete** |
| EXEC-02 | Phase 4 | Complete |
| EXEC-03 | Phase 4 | **Complete** |

**Coverage:**
- v1 requirements: 22 total
- Mapped to phases: 22
- Unmapped: 0 ✓

---
*Requirements defined: 2026-03-11*
*Last updated: 2026-03-12 after Plan 04-05*
