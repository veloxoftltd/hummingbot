# Phase 2: Risk Management - Context

**Gathered:** 2026-03-11
**Status:** Ready for planning

<domain>
## Phase Boundary

Implement capital protection with robust position sizing and exit strategies. Every position must have stop loss and take profit. Position sizes adapt using Kelly Criterion. Portfolio enforces drawdown limits. Real-time monitoring shows PnL and risk metrics.

</domain>

<decisions>
## Implementation Decisions

### Stop Loss Strategy
- ATR-based stop loss calculation (2x ATR below entry)
- Hard stop using market orders (immediate exit when price hits stop)
- Maximum risk per trade: 2% of portfolio
- Stop adjusts to volatility — tighter in calm markets, wider in volatile

### Take Profit & Trailing
- Fixed 2:1 risk-reward ratio (take profit = 2x stop loss distance)
- Trailing stop activates after position reaches 1:1 profit (1R)
- Trailing delta: 1.5x ATR behind price
- Take profit uses market orders (guaranteed exit at target)
- Trailing stop locks in profits while letting winners run

### Position Sizing (Kelly Criterion)
- Half Kelly sizing (50% of optimal Kelly fraction)
- Win rate and R:R estimated from backtest (50% win rate, 2:1 R:R per Phase 1 results)
- Kelly position size multiplied by MTF multiplier from Phase 1 (stacked)
- No artificial bounds — let Kelly determine position size freely
- Formula: Kelly% = (win_rate * rr - (1 - win_rate)) / rr, then halve it

### Portfolio Drawdown Protection
- Drawdown calculated as peak-to-current equity (track all-time high)
- Alert threshold: 10% drawdown (warning notification)
- Stop threshold: 20% drawdown (halt all new trades)
- Resume threshold: 10% drawdown (auto-resume when drawdown recovers)
- No position reduction at intermediate levels — binary stop/go

### Real-time Dashboard
- Display daily PnL, current drawdown percentage, trade count
- Visual indicator of portfolio health status (green/yellow/red)
- Claude's discretion on exact implementation details

### Claude's Discretion
- ATR period length (typically 14)
- Dashboard UI implementation details
- Exact logging and notification mechanism
- How to persist peak equity across restarts

</decisions>

<specifics>
## Specific Ideas

- Aggressive risk tolerance — user willing to accept larger drawdowns for higher returns
- 2% per trade aligns with user's stated $1k-$10k capital range
- Trailing stop should complement, not replace, fixed TP
- Priority: Get risk controls working first, then tune

</specifics>

<code_context>
## Existing Code Insights

### Reusable Assets
- `TripleBarrierConfig`: Already has `stop_loss`, `take_profit`, `time_limit`, `trailing_stop` fields
- `TrailingStop`: Has `activation_price` and `trailing_delta` fields
- `PositionExecutor`: Handles position lifecycle with triple barrier exit
- `new_instance_with_adjusted_volatility()`: Can scale SL/TP by volatility factor
- MTF multiplier from Phase 1: `position_size_multiplier` field in RegimeFlexV1

### Established Patterns
- Triple barrier exit pattern already implemented in V2 executor framework
- Market orders for stop loss already enforced in `PositionExecutor.__init__`
- Volatility adjustment method exists but not currently used

### Integration Points
- `TripleBarrierConfig` values need to be dynamically calculated based on ATR
- Kelly sizing needs to integrate with RegimeFlexV1 controller
- Drawdown tracking needs new component (no existing implementation)
- Dashboard needs new component (no existing implementation)

</code_context>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 02-risk-management*
*Context gathered: 2026-03-11*
