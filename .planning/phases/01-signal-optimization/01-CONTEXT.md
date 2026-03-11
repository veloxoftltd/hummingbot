# Phase 1: Signal Optimization - Context

**Gathered:** 2026-03-11
**Status:** Ready for planning

<domain>
## Phase Boundary

Fix zero-trade problem in RegimeFlexV1 bots by implementing multi-indicator confluence and multi-timeframe confirmation. Bots must generate >10 trades/week per symbol with >50% win rate after transaction costs.

</domain>

<decisions>
## Implementation Decisions

### Indicator Thresholds
- RSI: Adaptive thresholds — tighter in trending (25/75), looser in ranging (20/80)
- Bollinger Bands: Band squeeze + breakout pattern — wait for low volatility squeeze then enter on breakout
- MACD: Standard histogram crossover confirmation

### Timeframe Configuration
- Entry timeframe: 5-minute candles (balance of signal frequency and quality)
- Higher TF confirmation: Soft filter — 4h/1D disagreement reduces position size, doesn't block entry
- Multi-timeframe: 5m entry + 1h trend + 4h direction

### Regime Behavior
- Trending (ADX >25): Pullback entries — wait for RSI dip in trend direction, enter on bounce
- Ranging (ADX <25): Skip entirely — no trades, wait for trend to develop
- ADX threshold: Keep existing 25 threshold for regime detection

### Trade Frequency & Confluence
- Target: ~10 trades/week per symbol with ~65% win rate
- Confluence rule: 2 of 3 indicators must agree (RSI + MACD + BB)
- Don't require all three — 2 agreeing with 3rd neutral/weak is valid signal

### Claude's Discretion
- Exact RSI dip threshold for pullback entries (e.g., RSI drops to 40-45 in uptrend)
- MACD histogram threshold values
- BB squeeze lookback period
- Position size reduction percentage when higher TF disagrees

</decisions>

<specifics>
## Specific Ideas

- Current problem: RegimeFlexV1 thresholds too strict, generating 0 trades
- Priority: Get signals flowing first, then tune for quality
- User has aggressive risk tolerance — prefer more signals over perfect signals

</specifics>

<code_context>
## Existing Code Insights

### Reusable Assets
- RegimeFlexV1 controller: `controllers/directional_trading/regime_flex_v1.py`
- pandas-ta library for indicators (RSI, MACD, BB, ADX already available)
- V2 executor framework for position management

### Established Patterns
- ADX regime detection already implemented (threshold=25)
- Triple barrier exit (stop loss, take profit, time limit) in place
- Candle fetching from exchange integrated

### Integration Points
- Modify signal generation in RegimeFlexV1 controller
- Update config parameters for indicator thresholds
- Bot instances in `hummingbot-api/bots/instances/`

</code_context>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 01-signal-optimization*
*Context gathered: 2026-03-11*
