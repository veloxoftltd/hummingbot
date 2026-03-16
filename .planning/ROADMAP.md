# Roadmap: Profitable Crypto Trading Bots

## Milestones

- [x] **v1.0 Profitable Trading Bots** - Phases 1-5 (shipped 2026-03-12)
- [x] **v1.1 Comprehensive Backtesting** - Phases 6-9 (shipped 2026-03-16)

## Phases

<details>
<summary>v1.0 Profitable Trading Bots (Phases 1-5) - SHIPPED 2026-03-12</summary>

- [x] Phase 1: Signal Optimization (5/5 plans) - completed 2026-03-11
- [x] Phase 2: Risk Management (6/6 plans) - completed 2026-03-11
- [x] Phase 3: Validation Framework (4/4 plans) - completed 2026-03-11
- [x] Phase 4: Live Deployment (7/7 plans) - completed 2026-03-12
- [x] Phase 5: Strategy Diversification (5/5 plans) - completed 2026-03-12

See: `.planning/milestones/v1.0-ROADMAP.md` for full details.

</details>

### v1.1 Comprehensive Backtesting (In Progress)

**Milestone Goal:** Build a complete backtesting pipeline that validates strategies, compares performance, optimizes parameters, and stress tests the portfolio before live deployment.

- [x] **Phase 6: Core Comparison** - Foundation for running and comparing backtests across all v1.0 strategies (completed 2026-03-13)
- [x] **Phase 7: Walk-Forward Optimization** - Parameter search with proper validation and overfitting prevention (completed 2026-03-13)
- [x] **Phase 8: Stress Testing** - Crash scenarios, volatility simulation, and Monte Carlo validation (completed 2026-03-16)
- [x] **Phase 9: Comprehensive Reporting** - HTML tear sheets, performance metrics, and regime-aware analysis (completed 2026-03-16)

## Phase Details

### Phase 6: Core Comparison
**Goal**: Users can run and compare backtests for all v1.0 strategies on identical historical data
**Depends on**: Phase 5 (v1.0 complete)
**Requirements**: COMP-01, COMP-02, COMP-03, COMP-04, COMP-05
**Success Criteria** (what must be TRUE):
  1. User can execute backtest on directional (RegimeFlexV1), grid (GridTradingV1), and funding rate (FundingRateV1) strategies
  2. User can view equity curve and drawdown chart for any completed backtest
  3. User can compare two or more strategies side-by-side with normalized metrics on same historical period
  4. Historical candle data persists in Parquet format and does not refetch on subsequent runs
  5. Performance charts display regime labels (trending/ranging) derived from ADX
**Plans**: 4 plans

Plans:
- [x] 06-01-PLAN.md - Parquet data caching layer (COMP-05)
- [x] 06-02-PLAN.md - Grid executor simulator for backtesting (COMP-01)
- [x] 06-03-PLAN.md - Equity curve visualization with regime bands (COMP-02, COMP-04)
- [x] 06-04-PLAN.md - Strategy comparison framework and HTML reports (COMP-01, COMP-03)

### Phase 7: Walk-Forward Optimization
**Goal**: Users can optimize strategy parameters with proper walk-forward validation that prevents overfitting
**Depends on**: Phase 6
**Requirements**: WFO-01, WFO-02, WFO-03, WFO-04
**Success Criteria** (what must be TRUE):
  1. User can run parameter grid search that automatically applies 70/15/15 train/validate/test splits
  2. System rejects parameter sets with Walk-Forward Efficiency (WFE) below 50%
  3. System requires minimum 100 trades per validation window before accepting parameters
  4. User can view in-sample vs out-of-sample performance comparison for any parameter set
**Plans**: 3 plans

Plans:
- [x] 07-01-PLAN.md - Walk-forward optimizer core with Optuna TPE (WFO-01, WFO-02, WFO-03)
- [x] 07-02-PLAN.md - IS vs OOS visualization and HTML reports (WFO-04)
- [x] 07-03-PLAN.md - User-facing optimization script (WFO-01)

### Phase 8: Stress Testing
**Goal**: Users can validate strategy robustness against extreme market conditions
**Depends on**: Phase 7
**Requirements**: STRESS-01, STRESS-02, STRESS-03, STRESS-04, STRESS-05
**Success Criteria** (what must be TRUE):
  1. User can simulate 30% crash scenario and see how each strategy responds
  2. User can simulate 2x and 0.5x volatility conditions on any strategy backtest
  3. User can run 1000+ Monte Carlo iterations with randomized trade sequences
  4. Performance metrics include 95% confidence intervals from Monte Carlo results
  5. Grid strategy backtests include range breakout scenarios (price exits grid range)
**Plans**: 4 plans

Plans:
- [x] 08-01-PLAN.md - Stress testing core (crash/volatility simulation) (STRESS-01, STRESS-02)
- [x] 08-02-PLAN.md - Monte Carlo simulation engine (STRESS-03, STRESS-04)
- [x] 08-03-PLAN.md - User script with HTML report and grid breakout testing (STRESS-04, STRESS-05)
- [x] 08-04-PLAN.md - Gap closure: wire crash/volatility in CLI script (STRESS-01, STRESS-02)

### Phase 9: Comprehensive Reporting
**Goal**: Users can generate professional-grade reports that consolidate all backtesting results
**Depends on**: Phase 8
**Requirements**: REPORT-01, REPORT-02, REPORT-03, REPORT-04
**Success Criteria** (what must be TRUE):
  1. User can generate HTML tear sheet for any strategy using quantstats
  2. Report displays 70+ performance metrics including Sharpe, Sortino, max drawdown, profit factor
  3. Report includes regime-aware breakdown showing performance during trending vs ranging periods
  4. User can export strategy comparison and stress test results to markdown or HTML
**Plans**: 5 plans

Plans:
- [x] 09-00-PLAN.md - Wave 0: Test stubs for Nyquist compliance (REPORT-01, REPORT-02, REPORT-03, REPORT-04)
- [x] 09-01-PLAN.md - Quantstats tearsheet generation with 70+ metrics (REPORT-01, REPORT-02)
- [x] 09-02-PLAN.md - Multi-format export system (HTML/markdown/JSON) (REPORT-04)
- [x] 09-03-PLAN.md - Regime-aware analysis in tearsheets (REPORT-03)
- [x] 09-04-PLAN.md - Report index page with bidirectional linking (REPORT-04)

## Progress

**Execution Order:** Phases 6 -> 7 -> 8 -> 9

| Phase | Milestone | Plans Complete | Status | Completed |
|-------|-----------|----------------|--------|-----------|
| 1. Signal Optimization | v1.0 | 5/5 | Complete | 2026-03-11 |
| 2. Risk Management | v1.0 | 6/6 | Complete | 2026-03-11 |
| 3. Validation Framework | v1.0 | 4/4 | Complete | 2026-03-11 |
| 4. Live Deployment | v1.0 | 7/7 | Complete | 2026-03-12 |
| 5. Strategy Diversification | v1.0 | 5/5 | Complete | 2026-03-12 |
| 6. Core Comparison | v1.1 | 4/4 | Complete | 2026-03-13 |
| 7. Walk-Forward Optimization | v1.1 | 3/3 | Complete | 2026-03-13 |
| 8. Stress Testing | v1.1 | 4/4 | Complete | 2026-03-16 |
| 9. Comprehensive Reporting | 5/5 | Complete   | 2026-03-16 | 2026-03-16 |

---
*Roadmap created: 2026-03-13*
*Last updated: 2026-03-16*
*Milestone v1.1 Comprehensive Backtesting SHIPPED*
