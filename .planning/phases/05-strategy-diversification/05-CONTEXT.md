# Phase 5: Strategy Diversification - Context

**Gathered:** 2026-03-12
**Status:** Ready for planning

<domain>
## Phase Boundary

Multi-strategy portfolio with regime-appropriate strategies. Implement grid trading for ranging markets, funding rate arbitrage for market-neutral income, automatic strategy switching based on detected regime, and portfolio-level allocation rules. Target portfolio Sharpe ratio >1.0.

</domain>

<decisions>
## Implementation Decisions

### Grid Trading Approach
- Activation trigger: ADX < 25 (same threshold as RegimeFlexV1 ranging detection)
- Grid spacing: ATR-based dynamic spacing (tighter grids in low-vol, wider in high-vol)
- Grid levels: 3-5 levels per side (conservative, fits $1k per bot capital)
- Breakout handling: Close all positions + switch to directional strategy when ADX rises above 25
- Use existing GridExecutor from V2 framework

### Funding Rate Strategy
- Exchange scope: Single exchange (Binance) — spot-perpetual arbitrage
- Minimum rate threshold: 0.01% per 8h (~0.03% daily) to enter position
- Position management: Enter ~1h before funding settlement, exit shortly after (minimize directional exposure)
- Hedging: Yes, use spot hedge for delta-neutral arbitrage
- Reference implementation: v2_funding_rate_arb.py exists as starting point

### Strategy Switching Logic
- Concurrency model: Exclusive per symbol — each symbol runs ONE strategy at a time
- Transition behavior: Close existing positions before switching to new strategy (clean slate)
- Architecture: New portfolio manager component for central coordination
- Check frequency: Every 4 hours (aligns with trend timeframe, balances responsiveness vs stability)

### Portfolio Allocation
- Allocation method: Fixed percentage per strategy type
- Allocation split: Claude decides based on research (historical regime distribution analysis)
- Position limits: Per-symbol limits (e.g., max $500 per symbol regardless of strategy)
- Drawdown management: Aggregate 20% halt (existing Phase 2 behavior), resume at 10% recovery

### Claude's Discretion
- Optimal allocation percentages based on regime distribution research
- Grid order types (LIMIT vs LIMIT_MAKER for fee optimization)
- Funding rate position sizing within allocation limits
- Cooldown periods between strategy switches
- Portfolio manager internal architecture

</decisions>

<specifics>
## Specific Ideas

- Portfolio Sharpe ratio >1.0 with combined strategies (success criterion)
- RegimeFlexV1 already skips ranging markets (signal=0) — grid trading captures these opportunities
- Funding rate arbitrage provides income independent of market direction
- 5 symbols from Phase 1-4: LINK, ADA, DOT, XRP, DOGE
- $5k total capital ($1k per bot constraint from earlier phases)

</specifics>

<code_context>
## Existing Code Insights

### Reusable Assets
- `GridExecutor`: Complete grid executor in hummingbot/strategy_v2/executors/grid_executor/
- `v2_funding_rate_arb.py`: Reference implementation for funding rate arbitrage
- `DirectionalTradingControllerBase`: Pattern for custom controllers
- `MarketMakingControllerBase`: Alternative pattern if grid needs market-making approach
- ADX regime detection in RegimeFlexV1 (lines 200-230)
- ATR calculation from Phase 2 risk_utils

### Established Patterns
- Controller + Executor architecture from V2 framework
- Config-driven parameters with Field() defaults
- format_status() for dashboard display
- YAML configuration for v2_with_controllers.py deployment

### Integration Points
- Portfolio manager integrates with existing StrategyV2Base
- Grid controller uses same RegimeFlexV1 candle/indicator infrastructure
- Funding strategy uses connector.get_funding_info() API
- Daily summary script needs updates for multi-strategy reporting

</code_context>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 05-strategy-diversification*
*Context gathered: 2026-03-12*
