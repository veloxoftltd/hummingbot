# Requirements: Profitable Crypto Trading Bots

**Defined:** 2026-03-17
**Core Value:** Bots must execute profitable trades

## v1.3 Requirements

Requirements for Strategy Optimization & Testnet Validation. Each maps to roadmap phases.

### Timeframe Optimization

- [x] **TF-01**: User can run timeframe optimization for each trading pair (5m, 15m, 1h)
- [x] **TF-02**: System selects optimal timeframe per pair based on Sharpe ratio with WFE >50%
- [x] **TF-03**: BTC-USDT included only if profitable on optimal timeframe (Sharpe >1, PF >1.5)
- [x] **TF-04**: Optimization results documented with backtest evidence per pair

### Strategy Comparison

- [ ] **COMP-01**: User can compare directional vs grid vs funding rate strategies
- [ ] **COMP-02**: Comparison uses ROIC (Return on Invested Capital) for capital utilization
- [ ] **COMP-03**: Time-in-market normalization for fair cross-strategy comparison
- [ ] **COMP-04**: Strategy comparison report generated with per-strategy recommendations

### Testnet Deployment

- [ ] **DEPLOY-01**: Optimized configuration deployed to Binance testnet
- [ ] **DEPLOY-02**: Execution quality tracking (fill rate, slippage vs model)
- [ ] **DEPLOY-03**: Daily automated reports generated with key metrics
- [ ] **DEPLOY-04**: Continuous operation with drift detection alerts

## v1.2 Requirements (Complete)

### Shadow Mode

- [x] **SHADOW-01**: System can generate signals without executing trades (signal-only mode)
- [x] **SHADOW-02**: Trade decisions are logged with full context (timestamp, indicators, signal, sizing, risk barriers)
- [x] **SHADOW-03**: Shadow P&L is calculated from logged signals vs actual price movements

### Testnet Validation

- [x] **TEST-01**: System runs 2-week testnet validation with metrics tracking
- [x] **TEST-02**: Validation results show Sharpe >1.0, win rate >50%, drawdown <20%

### Live Deployment

- [x] **v1.2-DEPLOY-01**: Credentials can be swapped from testnet to mainnet
- [x] **v1.2-DEPLOY-02**: Pre-deployment check verifies sufficient mainnet balance
- [x] **v1.2-DEPLOY-03**: Kill switch halts trading at 20% drawdown on mainnet

## Future Requirements

Deferred to future release. Tracked but not in current roadmap.

### Advanced Optimization

- **ADV-01**: Parameter stability validation (reject fluctuation >30%)
- **ADV-02**: Majority-vote validation across multiple WFO windows
- **ADV-03**: Confidence-weighted timeframe selection
- **ADV-04**: PyPortfolioOpt integration for automatic capital allocation

### Production Monitoring

- **MON-01**: Prometheus metrics export
- **MON-02**: Grafana dashboard integration
- **MON-03**: Real-time alerting system

### Strategy Evolution

- **EVOLVE-01**: System auto-adjusts parameters based on live trading results
- **EVOLVE-02**: Periodic re-optimization runs using recent performance data
- **EVOLVE-03**: Strategy degradation detection triggers alerts

## Out of Scope

Explicitly excluded. Documented to prevent scope creep.

| Feature | Reason |
|---------|--------|
| Mainnet deployment | Testnet validation focus for v1.3; mainnet deferred |
| Automated strategy switching | Leads to curve-fitting per research |
| Continuous re-optimization | Leads to overfitting; lock WFO parameters |
| Tick-level simulation | OHLCV sufficient, tick data creates overfitting risk |
| WFO parameter tuning | Meta-overfitting risk; keep 63/14/13 split locked |
| Machine learning signals | Complexity without proportional value for v1 |

## Traceability

Which phases cover which requirements. Updated during roadmap creation.

| Requirement | Phase | Status |
|-------------|-------|--------|
| TF-01 | Phase 13 | Complete |
| TF-02 | Phase 13 | Complete |
| TF-03 | Phase 13 | Complete |
| TF-04 | Phase 13 | Complete |
| COMP-01 | Phase 14 | Pending |
| COMP-02 | Phase 14 | Pending |
| COMP-03 | Phase 14 | Pending |
| COMP-04 | Phase 14 | Pending |
| DEPLOY-01 | Phase 15 | Pending |
| DEPLOY-02 | Phase 15 | Pending |
| DEPLOY-03 | Phase 15 | Pending |
| DEPLOY-04 | Phase 15 | Pending |

**Coverage:**
- v1.3 requirements: 12 total
- Mapped to phases: 12
- Unmapped: 0

---
*Requirements defined: 2026-03-17*
*Last updated: 2026-03-20 after Phase 13 Plan 01 completion*
