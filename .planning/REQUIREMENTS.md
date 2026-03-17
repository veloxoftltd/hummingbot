# Requirements: Profitable Crypto Trading Bots

**Defined:** 2026-03-16
**Core Value:** Bots must execute profitable trades

## v1.2 Requirements

Requirements for testnet validation, shadow mode, and live deployment.

### Shadow Mode

- [x] **SHADOW-01**: System can generate signals without executing trades (signal-only mode)
- [x] **SHADOW-02**: Trade decisions are logged with full context (timestamp, indicators, signal, sizing, risk barriers)
- [x] **SHADOW-03**: Shadow P&L is calculated from logged signals vs actual price movements

### Testnet Validation

- [x] **TEST-01**: System runs 2-week testnet validation with metrics tracking
- [x] **TEST-02**: Validation results show Sharpe >1.0, win rate >50%, drawdown <20%

### Live Deployment

- [x] **DEPLOY-01**: Credentials can be swapped from testnet to mainnet
- [x] **DEPLOY-02**: Pre-deployment check verifies sufficient mainnet balance
- [x] **DEPLOY-03**: Kill switch halts trading at 20% drawdown on mainnet

## Future Requirements

Deferred to v1.3+ milestones.

### Strategy Evolution

- **EVOLVE-01**: System auto-adjusts parameters based on live trading results
- **EVOLVE-02**: Periodic re-optimization runs using recent performance data
- **EVOLVE-03**: Strategy degradation detection triggers alerts

### Complex Strategy Support

- **COMPLEX-01**: Backtesting supports multi-indicator patterns beyond RSI+MACD+BB
- **COMPLEX-02**: Machine learning signals can be integrated into confluence
- **COMPLEX-03**: Strategy complexity does not degrade backtest performance

## Out of Scope

Explicitly excluded from v1.2.

| Feature | Reason |
|---------|--------|
| Automatic shadow-to-live promotion | Requires human review of results |
| Multi-exchange shadow mode | Complexity without proportional value |
| Real-time paper trading P&L display | Creates false confidence; paper != live |
| Auto-scaling position sizes | Requires proven profitability first |
| Side-by-side comparison dashboard | Nice to have, defer to v1.3 |

## Traceability

Which phases cover which requirements. Updated during roadmap creation.

| Requirement | Phase | Status |
|-------------|-------|--------|
| SHADOW-01 | Phase 10 | Complete (10-02) |
| SHADOW-02 | Phase 10 | Complete (10-01, 10-02) |
| SHADOW-03 | Phase 11 | Complete (11-01) |
| TEST-01 | Phase 11 | Complete (11-02) |
| TEST-02 | Phase 11 | Complete (11-02) |
| DEPLOY-01 | Phase 12 | Complete (12-01) |
| DEPLOY-02 | Phase 12 | Complete (12-01) |
| DEPLOY-03 | Phase 12 | Complete (12-01) |

**Coverage:**
- v1.2 requirements: 8 total
- Mapped to phases: 8
- Complete: 8
- Pending: 0

---
*Requirements defined: 2026-03-16*
*Last updated: 2026-03-17 after Phase 12 Plan 01 completion*
