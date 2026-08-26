# Roadmap: Profitable Crypto Trading Bots

## Overview

Automated crypto trading system with complete backtesting pipeline, shadow mode validation, and live deployment infrastructure. Three milestones shipped: v1.0 (trading core), v1.1 (backtesting), v1.2 (production deployment). v1.3 extends with systematic optimization and continuous validation.

## Milestones

- [x] **v1.0 Profitable Trading Bots** - Phases 1-5 (shipped 2026-03-12)
- [x] **v1.1 Comprehensive Backtesting** - Phases 6-9 (shipped 2026-03-16)
- [x] **v1.2 Testnet Validation & Live Deployment** - Phases 10-12 (shipped 2026-03-17)
- [ ] **v1.3 Strategy Optimization & Testnet Validation** - Phases 13-15 (in progress)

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

<details>
<summary>v1.1 Comprehensive Backtesting (Phases 6-9) - SHIPPED 2026-03-16</summary>

- [x] Phase 6: Core Comparison (4/4 plans) - completed 2026-03-13
- [x] Phase 7: Walk-Forward Optimization (3/3 plans) - completed 2026-03-13
- [x] Phase 8: Stress Testing (4/4 plans) - completed 2026-03-16
- [x] Phase 9: Comprehensive Reporting (5/5 plans) - completed 2026-03-16

See: `.planning/milestones/v1.1-ROADMAP.md` for full details.

</details>

<details>
<summary>v1.2 Testnet Validation & Live Deployment (Phases 10-12) - SHIPPED 2026-03-17</summary>

- [x] Phase 10: Shadow Mode Infrastructure (3/3 plans) - completed 2026-03-17
- [x] Phase 11: Shadow Validation (3/3 plans) - completed 2026-03-17
- [x] Phase 12: Live Deployment (2/2 plans) - completed 2026-03-17

See: `.planning/milestones/v1.2-ROADMAP.md` for full details.

</details>

### v1.3 Strategy Optimization & Testnet Validation (⛔ HALTED 2026-08-26)

**Milestone Goal:** Optimize strategy parameters based on backtest findings and deploy to testnet for ongoing validation.

> ⛔ **This milestone is halted and Phases 14-15 are superseded.** The strategy it optimizes has
> no causal alpha (-8.13 bps/trade); the apparent edge was a look-ahead bug in the multi-timeframe
> join, fixed 2026-08-26. Re-run out-of-sample over 141 days and 24 pairs, it returns **-8.72%**
> at trade_cost 0.0012 against the +4.01% the contaminated run reported.
>
> Optimizing parameters for a strategy with no edge is not work worth sequencing, and Phase 15
> additionally targets Binance testnet while the actual work moved to Hyperliquid.
>
> See `docs/designs/gate-first-rebuild-ma-cross-validation.md`.

- [x] **Phase 13: Per-Pair Timeframe Optimization** - Find optimal 5m/15m/1h timeframe for each trading pair via walk-forward validation (completed 2026-03-20) — ⚠️ results void, selected through the contaminated feature
- [ ] ~~**Phase 14: Cross-Strategy Comparison**~~ — SUPERSEDED. Comparing strategies fairly is moot while none has cleared a causal test. Note `STATE.md` separately called this phase "funding-rate-integration"; the two files had drifted apart.
- [ ] ~~**Phase 15: Testnet Deployment & Monitoring**~~ — SUPERSEDED. There is nothing validated to deploy, and it targets the wrong venue.

**What replaced it (2026-08-26):** a causality gate at
`controllers/directional_trading/validation/causality.py`, which runs ahead of the whole
validation suite and separates NO_EDGE from LEAK_SUSPECTED. The seven pre-existing validation
modules contained zero look-ahead checks, which is why walk-forward, Monte Carlo, stress testing,
shadow mode and a frozen-parameter out-of-sample run all passed a strategy with no alpha.

## Phase Details

### Phase 13: Per-Pair Timeframe Optimization
**Goal**: Each trading pair runs on its optimal timeframe, selected by backtest evidence with overfitting prevention
**Depends on**: Phase 12 (v1.2 complete)
**Requirements**: TF-01, TF-02, TF-03, TF-04
**Success Criteria** (what must be TRUE):
  1. User can run timeframe optimization for any trading pair (5m, 15m, 1h options)
  2. System outputs optimal timeframe per pair with Sharpe ratio and WFE score
  3. BTC-USDT is included or excluded based on profitability criteria (Sharpe >1, PF >1.5)
  4. Optimization results are documented with backtest evidence for each pair
**Plans**: 2 plans

Plans:
- [x] 13-01-PLAN.md - Create TimeframeOptimizer and extend RegimeFlexV1Config
- [x] 13-02-PLAN.md - JSON report generation and optimization runner script

### Phase 14: Cross-Strategy Comparison
**Goal**: Users can compare directional, grid, and funding rate strategies fairly with normalized metrics
**Depends on**: Phase 13
**Requirements**: COMP-01, COMP-02, COMP-03, COMP-04
**Success Criteria** (what must be TRUE):
  1. User can run comparison of directional vs grid vs funding rate strategies
  2. Comparison uses ROIC (Return on Invested Capital) to account for capital utilization differences
  3. Time-in-market normalization makes cross-strategy Sharpe ratios comparable
  4. Strategy comparison report shows per-strategy recommendations by regime
**Plans**: TBD

Plans:
- [ ] 14-01: TBD
- [ ] 14-02: TBD
- [ ] 14-03: TBD

### Phase 15: Testnet Deployment & Monitoring
**Goal**: Optimized configuration runs continuously on Binance testnet with execution quality tracking and drift detection
**Depends on**: Phase 14
**Requirements**: DEPLOY-01, DEPLOY-02, DEPLOY-03, DEPLOY-04
**Success Criteria** (what must be TRUE):
  1. Optimized configuration is deployed and running on Binance testnet
  2. Execution quality metrics (fill rate, slippage vs model) are tracked per trade
  3. Daily automated reports are generated with key metrics (Sharpe, win rate, drawdown)
  4. Drift detection alerts fire when metrics deviate from validation baseline
  5. System runs continuously without manual intervention (handles restarts, connectivity)
**Plans**: TBD

Plans:
- [ ] 15-01: TBD
- [ ] 15-02: TBD
- [ ] 15-03: TBD

## Progress

**Execution Order:** Phases execute in numeric order: 13 -> 14 -> 15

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
| 9. Comprehensive Reporting | v1.1 | 5/5 | Complete | 2026-03-16 |
| 10. Shadow Mode Infrastructure | v1.2 | 3/3 | Complete | 2026-03-17 |
| 11. Shadow Validation | v1.2 | 3/3 | Complete | 2026-03-17 |
| 12. Live Deployment | v1.2 | 2/2 | Complete | 2026-03-17 |
| 13. Timeframe Optimization | v1.3 | Complete    | 2026-03-20 | 2026-03-20 |
| 14. Strategy Comparison | v1.3 | 0/TBD | Not started | - |
| 15. Testnet Deployment | v1.3 | 0/TBD | Not started | - |

---
*Roadmap created: 2026-03-13*
*Last updated: 2026-03-20 after Phase 13 completion*
