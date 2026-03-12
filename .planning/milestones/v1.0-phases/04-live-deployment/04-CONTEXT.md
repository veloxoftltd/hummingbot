# Phase 4: Live Deployment - Context

**Gathered:** 2026-03-11
**Status:** Ready for planning

<domain>
## Phase Boundary

Deploy validated RegimeFlexV1 strategies to Binance Perpetual testnet. Execute 50+ trades over 2 weeks. Track slippage and verify live performance within 20% of backtest expectations. Resolve DNS/connectivity issues for reliable execution.

</domain>

<decisions>
## Implementation Decisions

### Order Execution Strategy
- Entry orders: Limit orders placed at best bid/ask (top of book)
- Use LIMIT_MAKER mode for pure maker orders (0.02% fee vs 0.04% taker)
- Unfilled limit orders: Convert to market order after 15-second timeout
- Stop loss exits: Market orders (guaranteed fill, critical for risk management)
- Take profit exits: Limit orders at target price
- If TP limit doesn't fill and price moves away: Reprice to new target
- Use reduce-only flag for all position closing orders

### Slippage Tracking
- Slippage calculation: Expected price (at order time) vs actual fill price
- Storage: Add expected_price column to SQLite TradeFill table
- Alert threshold: 0.1% per trade (EXEC-02 requirement)
- Alert delivery: Log warning only (WARNING level in console/logs)

### Connectivity Resilience
- On connection drop: Cancel all open orders on reconnect, re-evaluate signals
- Reconnection strategy: 5 retries with exponential backoff (1s, 2s, 4s, 8s, 16s)
- After all retries fail: Halt bot with critical alert, require manual restart
- DNS fallback: Hardcode reliable DNS servers (8.8.8.8, 1.1.1.1) for Docker

### Testnet Deployment
- Symbols: LINK, ADA, DOT, XRP, DOGE (same as Phase 1-3 backtests)
- Capital allocation: $1,000 per bot ($5,000 total)
- Rollout: All 5 bots simultaneously
- Monitoring: Daily summary logs (trades, PnL, slippage, win rate vs backtest)
- Early halt trigger: Drawdown > 25% (investigate before continuing)
- Duration: Minimum 2 weeks, target 50+ trades

### Claude's Discretion
- Exact exponential backoff timing implementation
- Daily log format and aggregation method
- How to persist expected_price through order lifecycle
- Docker DNS configuration approach

</decisions>

<specifics>
## Specific Ideas

- Known issue: Intermittent DNS connectivity issues in Docker containers (from PROJECT.md)
- Validation checkpoint: Live testnet performance within 20% of backtest
- EXEC-01: Limit orders (maker) used where possible for fee reduction
- EXEC-02: Order slippage tracked and optimized to <0.1% per trade
- EXEC-03: DNS/connectivity issues resolved with no missed order executions

</specifics>

<code_context>
## Existing Code Insights

### Reusable Assets
- `BinancePerpetualDerivative`: Supports LIMIT, MARKET, LIMIT_MAKER order types (line 120)
- `async_retry` decorator: Existing retry logic with configurable count and interval
- `TripleBarrierConfig`: Stop loss already uses market orders (`market_order_on_stop_loss`)
- `TradeFill` model: SQLite table for trade persistence — can add expected_price column
- Real-time dashboard from Phase 2: `format_status()` pattern for metrics display

### Established Patterns
- Exponential backoff: `async_retry` uses fixed interval, needs enhancement for backoff
- Order lifecycle: InFlightOrder tracks pending → filled/cancelled states
- Event-driven fills: MarketEvent.OrderFilled triggers callbacks
- Position management: PositionExecutor handles entry/exit with barriers

### Integration Points
- Modify RegimeFlexV1 controller to use LIMIT_MAKER for entries
- Add slippage tracking to order fill event handler
- Configure DNS in Docker compose/environment
- Add daily summary generation to validation runner script

</code_context>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 04-live-deployment*
*Context gathered: 2026-03-11*
