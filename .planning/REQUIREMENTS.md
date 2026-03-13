# Requirements: Profitable Crypto Trading Bots

**Defined:** 2026-03-12
**Core Value:** Bots must execute profitable trades

## v1.1 Requirements

Requirements for comprehensive backtesting milestone. Each maps to roadmap phases.

### Core Comparison

- [ ] **COMP-01**: User can run backtest on any v1.0 strategy (directional, grid, funding rate)
- [ ] **COMP-02**: User can view equity curve visualization for each strategy
- [ ] **COMP-03**: User can compare strategies side-by-side on same historical data
- [ ] **COMP-04**: User can see regime labels (trending/ranging) on performance charts
- [ ] **COMP-05**: Historical data cached in Parquet format for fast re-runs

### Walk-Forward Optimization

- [ ] **WFO-01**: User can run parameter search with walk-forward validation
- [ ] **WFO-02**: System enforces WFE > 50% threshold for parameter acceptance
- [ ] **WFO-03**: System requires minimum 100 trades per validation window
- [ ] **WFO-04**: User can see IS vs OOS performance comparison

### Stress Testing

- [ ] **STRESS-01**: User can simulate 30% crash scenarios on strategies
- [ ] **STRESS-02**: User can simulate 2x/0.5x volatility conditions
- [ ] **STRESS-03**: User can run Monte Carlo with 1000+ randomized scenarios
- [ ] **STRESS-04**: System shows confidence intervals on performance metrics
- [ ] **STRESS-05**: Grid strategy tested for range breakout scenarios

### Reporting

- [ ] **REPORT-01**: User can generate HTML tear sheet with quantstats
- [ ] **REPORT-02**: Report includes 70+ performance metrics
- [ ] **REPORT-03**: Report shows regime-aware analysis (trending vs ranging periods)
- [ ] **REPORT-04**: User can export comparison results to markdown/HTML

## v1.2 Requirements (Deferred)

### Live Validation

- **LIVE-01**: 2-week testnet validation run
- **LIVE-02**: Live performance vs backtest comparison
- **LIVE-03**: Production deployment with real capital

## Out of Scope

| Feature | Reason |
|---------|--------|
| Tick-level simulation | OHLCV sufficient; tick data creates overfitting risk |
| Order book replay | Complexity without proportional value; adds look-ahead bias risk |
| Automated strategy generation | Leads to meta-overfitting; strategies should be human-designed |
| Real-time paper trading comparison | Belongs in v1.2 after backtesting validated |

## Traceability

Which phases cover which requirements. Updated during roadmap creation.

| Requirement | Phase | Status |
|-------------|-------|--------|
| COMP-01 | TBD | Pending |
| COMP-02 | TBD | Pending |
| COMP-03 | TBD | Pending |
| COMP-04 | TBD | Pending |
| COMP-05 | TBD | Pending |
| WFO-01 | TBD | Pending |
| WFO-02 | TBD | Pending |
| WFO-03 | TBD | Pending |
| WFO-04 | TBD | Pending |
| STRESS-01 | TBD | Pending |
| STRESS-02 | TBD | Pending |
| STRESS-03 | TBD | Pending |
| STRESS-04 | TBD | Pending |
| STRESS-05 | TBD | Pending |
| REPORT-01 | TBD | Pending |
| REPORT-02 | TBD | Pending |
| REPORT-03 | TBD | Pending |
| REPORT-04 | TBD | Pending |

**Coverage:**
- v1.1 requirements: 18 total
- Mapped to phases: 0
- Unmapped: 18

---
*Requirements defined: 2026-03-12*
*Last updated: 2026-03-12 after initial definition*
