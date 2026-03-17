# Roadmap: Profitable Crypto Trading Bots

## Overview

v1.2 takes the complete trading system and backtesting pipeline (v1.0/v1.1) through production readiness. Shadow mode validates signals on live market data without risking capital, testnet runs prove system stability over 2 weeks, and live deployment swaps credentials with verified risk controls. Three phases: build signal logging, validate performance, deploy with safeguards.

## Milestones

- [x] **v1.0 Profitable Trading Bots** - Phases 1-5 (shipped 2026-03-12)
- [x] **v1.1 Comprehensive Backtesting** - Phases 6-9 (shipped 2026-03-16)
- [x] **v1.2 Testnet Validation & Live Deployment** - Phases 10-12 (shipped 2026-03-17)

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

### v1.2 Testnet Validation & Live Deployment (In Progress)

**Milestone Goal:** Validate system on testnet, add shadow mode for live market validation, deploy with real capital ($5k).

- [x] **Phase 10: Shadow Mode Infrastructure** - Signal logging without execution, trade decision audit trail (completed 2026-03-17)
- [x] **Phase 11: Shadow Validation** - Shadow P&L tracking, 2-week testnet validation with metrics (completed 2026-03-17)
- [x] **Phase 12: Live Deployment** - Credential swap, balance checks, kill switch verification (completed 2026-03-17)

## Phase Details

### Phase 10: Shadow Mode Infrastructure
**Goal**: System can generate and log trade signals without executing them
**Depends on**: Phase 9 (v1.1 complete)
**Requirements**: SHADOW-01, SHADOW-02
**Success Criteria** (what must be TRUE):
  1. User can enable shadow mode and see signals generated without orders placed
  2. Every trade decision is logged with timestamp, indicators, signal type, sizing, and risk barriers
  3. Shadow mode uses live market data (not historical replay)
  4. Logs are queryable for later analysis
**Plans**: 3 plans

Plans:
- [x] 10-01-PLAN.md — ShadowSignal ORM model and slippage/fill probability calculations (completed 2026-03-17)
- [x] 10-02-PLAN.md — ShadowModeOrchestrator wrapper, ShadowSignalRecorder, deployment_mode config (completed 2026-03-17)
- [x] 10-03-PLAN.md — CLI 'shadow status' command integration (completed 2026-03-17)

### Phase 11: Shadow Validation
**Goal**: Shadow mode tracks theoretical P&L and validates strategy performance
**Depends on**: Phase 10
**Requirements**: SHADOW-03, TEST-01, TEST-02
**Success Criteria** (what must be TRUE):
  1. Shadow P&L is calculated from logged signals vs actual subsequent price movements
  2. System runs 2-week testnet validation with continuous metrics tracking
  3. Validation report shows Sharpe ratio, win rate, and max drawdown
  4. Performance thresholds are verified (Sharpe >1.0, win rate >50%, drawdown <20%)
**Plans**: 3 plans

Plans:
- [x] 11-01-PLAN.md — Shadow P&L Calculator with exit simulation and funding rate integration (completed 2026-03-17)
- [x] 11-02-PLAN.md — Validation checkpoint, result JSON output, and orchestration (completed 2026-03-17)
- [x] 11-03-PLAN.md — Gap closure: Implement candle fetching for shadow validation (completed 2026-03-17)

### Phase 12: Live Deployment
**Goal**: System can safely deploy to mainnet with verified risk controls
**Depends on**: Phase 11
**Requirements**: DEPLOY-01, DEPLOY-02, DEPLOY-03
**Success Criteria** (what must be TRUE):
  1. User can swap credentials from testnet to mainnet via configuration
  2. Pre-deployment check verifies sufficient mainnet balance before trading
  3. Kill switch halts all trading when 20% drawdown is reached on mainnet
  4. System validates it is connected to expected environment (testnet vs mainnet)
**Plans**: 2 plans

Plans:
- [x] 12-01-PLAN.md — Pre-deployment infrastructure (credential loading, deployment checker, trading state persistence) (completed 2026-03-17)
- [x] 12-02-PLAN.md — CLI integration and status display (resume command, network indicator) (completed 2026-03-17)

## Progress

**Execution Order:** Phases execute in numeric order: 10 -> 11 -> 12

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
| 12. Live Deployment | v1.2 | Complete    | 2026-03-17 | 2026-03-17 |

---
*Roadmap created: 2026-03-13*
*Last updated: 2026-03-17 after v1.2 Milestone complete*
