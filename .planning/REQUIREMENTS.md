# Requirements: Profitable Crypto Trading Bots

**Defined:** 2026-03-12
**Core Value:** Bots must execute profitable trades

## v1.1 Requirements

Requirements for comprehensive backtesting milestone. Each maps to roadmap phases.

### Core Comparison

- [x] **COMP-01**: User can run backtest on any v1.0 strategy (directional, grid, funding rate)
- [x] **COMP-02**: User can view equity curve visualization for each strategy
- [x] **COMP-03**: User can compare strategies side-by-side on same historical data
- [x] **COMP-04**: User can see regime labels (trending/ranging) on performance charts
- [x] **COMP-05**: Historical data cached in Parquet format for fast re-runs

### Walk-Forward Optimization

- [x] **WFO-01**: User can run parameter search with walk-forward validation
- [x] **WFO-02**: System enforces WFE > 50% threshold for parameter acceptance
- [x] **WFO-03**: System requires minimum 100 trades per validation window
- [x] **WFO-04**: User can see IS vs OOS performance comparison

### Stress Testing

- [x] **STRESS-01**: User can simulate 30% crash scenarios on strategies
- [x] **STRESS-02**: User can simulate 2x/0.5x volatility conditions
- [x] **STRESS-03**: User can run Monte Carlo with 1000+ randomized scenarios
- [x] **STRESS-04**: System shows confidence intervals on performance metrics
- [x] **STRESS-05**: Grid strategy tested for range breakout scenarios

### Reporting

- [x] **REPORT-01**: User can generate HTML tear sheet with quantstats
- [x] **REPORT-02**: Report includes 70+ performance metrics
- [x] **REPORT-03**: Report shows regime-aware analysis (trending vs ranging periods)
- [x] **REPORT-04**: User can export comparison results to markdown/HTML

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
| COMP-01 | Phase 6 | Complete |
| COMP-02 | Phase 6 | Complete |
| COMP-03 | Phase 6 | Complete |
| COMP-04 | Phase 6 | Complete |
| COMP-05 | Phase 6 | Complete |
| WFO-01 | Phase 7 | Complete |
| WFO-02 | Phase 7 | Complete |
| WFO-03 | Phase 7 | Complete |
| WFO-04 | Phase 7 | Complete |
| STRESS-01 | Phase 8 | Complete |
| STRESS-02 | Phase 8 | Complete |
| STRESS-03 | Phase 8 | Complete |
| STRESS-04 | Phase 8 | Complete |
| STRESS-05 | Phase 8 | Complete |
| REPORT-01 | Phase 9 | Complete |
| REPORT-02 | Phase 9 | Complete |
| REPORT-03 | Phase 9 | Complete |
| REPORT-04 | Phase 9 | Complete |

**Coverage:**
- v1.1 requirements: 18 total
- Mapped to phases: 18
- Unmapped: 0

---
*Requirements defined: 2026-03-12*
*Last updated: 2026-03-16 - all v1.1 requirements complete*
