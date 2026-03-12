# Roadmap: Profitable Crypto Trading Bots

## Overview

Transform the existing RegimeFlexV1 bots from zero trade execution to consistent profitability through five phases: optimizing signals with proven multi-indicator confluence, implementing robust risk management, validating with walk-forward testing to prevent overfitting, deploying with small capital on testnet, and diversifying with regime-specific strategies. Each phase delivers observable improvements that compound toward the core goal: bots that execute profitable trades.

## Phases

**Phase Numbering:**
- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [x] **Phase 1: Signal Optimization** - Fix zero-trade problem with multi-indicator confluence and multi-timeframe confirmation (completed 2026-03-11)
- [x] **Phase 2: Risk Management** - Implement trailing stops, adaptive position sizing, and portfolio drawdown limits (completed 2026-03-11)
- [x] **Phase 3: Validation Framework** - Walk-forward optimization and out-of-sample testing to prevent curve-fitting (completed 2026-03-11)
- [x] **Phase 4: Live Deployment** - Deploy on testnet with small capital to validate real-world performance (completed 2026-03-12)
- [x] **Phase 5: Strategy Diversification** - Add regime-specific strategies (grid trading, funding arbitrage) (completed 2026-03-12)

## Phase Details

### Phase 1: Signal Optimization
**Goal**: RegimeFlexV1 bots generate profitable trade signals using 2-of-3 indicator confluence with multi-timeframe confirmation
**Depends on**: Nothing (first phase)
**Requirements**: SIG-01, SIG-02, SIG-03, SIG-04, STRAT-01, STRAT-02
**Success Criteria** (what must be TRUE):
  1. Bot generates >10 trades per week per symbol (vs current 0 trades)
  2. Backtest shows >50% win rate with 77% target from RSI+MACD+BB confluence
  3. Backtest remains profitable after 0.1% transaction costs per trade
  4. Multi-timeframe confirmation (5m entry + 1h trend + 4h direction) validates signals
  5. ADX regime detection correctly switches between trending and ranging modes
**Plans**: 5 plans in 4 waves

Plans:
- [x] 01-00-PLAN.md — Wave 0: Test infrastructure (stubs for TDD)
- [x] 01-01-PLAN.md — Wave 1: Signal confluence module (2-of-3 RSI+MACD+BB)
- [x] 01-02-PLAN.md — Wave 1: Multi-timeframe soft filter (position sizing)
- [x] 01-03-PLAN.md — Wave 2: Enhanced RegimeFlexV1 controller integration
- [x] 01-04-PLAN.md — Wave 3: Backtest validation with 0.1% transaction costs

### Phase 2: Risk Management
**Goal**: Bots protect capital with robust position sizing and exit strategies
**Depends on**: Phase 1
**Requirements**: RISK-01, RISK-02, RISK-03, RISK-04, RISK-05, RISK-06
**Success Criteria** (what must be TRUE):
  1. Every position has stop loss enforced (1-2% max loss per trade)
  2. Every position has take profit with minimum 2:1 risk-reward ratio
  3. Position sizes adapt using Kelly Criterion (Half Kelly for safety)
  4. Portfolio enforces 20% max drawdown limit with automatic position reduction
  5. Trailing stop loss adjusts dynamically based on volatility (ATR-based)
  6. Real-time dashboard shows daily PnL, current drawdown, and trade count
**Plans**: 6 plans in 5 waves

Plans:
- [x] 02-00-PLAN.md — Wave 0: TDD test stubs for all risk modules
- [x] 02-01-PLAN.md — Wave 1: ATR barriers (stop loss, take profit, trailing stop)
- [x] 02-02-PLAN.md — Wave 1: Kelly Criterion position sizing with MTF stacking
- [x] 02-03-PLAN.md — Wave 2: DrawdownMonitor state machine
- [x] 02-04-PLAN.md — Wave 4: Controller config and risk component initialization
- [x] 02-05-PLAN.md — Wave 5: Controller integration and real-time dashboard

### Phase 3: Validation Framework
**Goal**: Strategies proven robust through out-of-sample testing, not curve-fitted
**Depends on**: Phase 2
**Requirements**: VAL-01, VAL-02, VAL-03
**Success Criteria** (what must be TRUE):
  1. Walk-forward optimization implemented with rolling windows (70% train, 15% validate, 15% test)
  2. Out-of-sample performance within 15% of in-sample results (not >30% degradation)
  3. Parameter sensitivity testing shows strategy robust across reasonable threshold ranges
  4. Backtest validation report documents all test results with clear pass/fail criteria
**Plans**: 4 plans in 3 waves

Plans:
- [x] 03-00-PLAN.md — Wave 0: TDD test stubs for validation modules
- [x] 03-01-PLAN.md — Wave 1: WalkForwardValidator (rolling windows, degradation)
- [x] 03-02-PLAN.md — Wave 1: ParameterSensitivityAnalyzer (grid search, robustness)
- [x] 03-03-PLAN.md — Wave 2: Report generator and validation runner script

### Phase 4: Live Deployment
**Goal**: Bots execute profitably in real market conditions on testnet
**Depends on**: Phase 3
**Requirements**: VAL-04, EXEC-01, EXEC-02, EXEC-03
**Success Criteria** (what must be TRUE):
  1. Bots run on Binance Perpetual testnet for minimum 2 weeks (50+ trades target)
  2. Live performance within 20% of backtest expectations (accounting for slippage)
  3. Limit orders (maker) used where possible for fee reduction (0.02% vs 0.04% taker)
  4. Order slippage tracked and optimized to <0.1% per trade
  5. DNS/connectivity issues resolved with no missed order executions
**Plans**: 7 plans in 2 waves

Plans:
- [x] 04-00-PLAN.md — Wave 0: TDD test stubs for deployment modules (EXEC-01, EXEC-02, EXEC-03)
- [x] 04-01-PLAN.md — Wave 1: Expected price tracking and slippage alerting (EXEC-02)
- [x] 04-02-PLAN.md — Wave 1: LIMIT_MAKER entry orders with market fallback (EXEC-01)
- [x] 04-03-PLAN.md — Wave 1: Exponential backoff retry and Docker DNS config (EXEC-03)
- [x] 04-04-PLAN.md — Wave 2: Testnet deployment runner and daily summary (VAL-04)
- [x] 04-05-PLAN.md — Gap closure: YAML config generation for bot deployment (VAL-04)
- [x] 04-06-PLAN.md — Gap closure: Database loading for daily summary (VAL-04)

### Phase 5: Strategy Diversification
**Goal**: Multi-strategy portfolio with regime-appropriate strategies
**Depends on**: Phase 4
**Requirements**: STRAT-03, STRAT-04, STRAT-05
**Success Criteria** (what must be TRUE):
  1. Grid trading controller deployed for ranging markets (ADX <25)
  2. Funding rate arbitrage strategy captures market-neutral income
  3. System automatically switches strategies based on detected market regime
  4. Multi-strategy portfolio has allocation rules with position limits per strategy
  5. Portfolio Sharpe ratio >1.0 with combined strategies
**Plans**: 5 plans in 4 waves

Plans:
- [x] 05-00-PLAN.md — Wave 0: TDD test stubs for portfolio management modules
- [x] 05-01-PLAN.md — Wave 1: GridTradingV1 controller (ADX < 25, ATR spacing)
- [x] 05-02-PLAN.md — Wave 1: FundingRateV1 controller (spot-perpetual arbitrage)
- [x] 05-03-PLAN.md — Wave 2: PortfolioManager (strategy coordination, transitions)
- [x] 05-04-PLAN.md — Wave 3: Portfolio backtest and deployment configuration

## Progress

**Execution Order:**
Phases execute in numeric order: 1 -> 2 -> 3 -> 4 -> 5

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Signal Optimization | 5/5 | Complete   | 2026-03-11 |
| 2. Risk Management | 6/6 | Complete | 2026-03-11 |
| 3. Validation Framework | 4/4 | Complete   | 2026-03-11 |
| 4. Live Deployment | 7/7 | Complete | 2026-03-12 |
| 5. Strategy Diversification | 5/5 | Complete   | 2026-03-12 |
