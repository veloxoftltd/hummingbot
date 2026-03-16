# Phase 10: Shadow Mode Infrastructure - Context

**Gathered:** 2026-03-16
**Status:** Ready for planning

<domain>
## Phase Boundary

Build signal logging infrastructure without trade execution. System generates signals using live mainnet market data, logs comprehensive trade decisions with realistic fill modeling, but does not place real orders. Provides audit trail for later analysis and P&L calculation (Phase 11).

</domain>

<decisions>
## Implementation Decisions

### Signal Logging Schema
- Comprehensive logging: timestamp (ms precision), signal type, entry/stop/TP prices, bid/ask spread, order book depth (top 5), ATR, ADX regime, all indicator values
- Include both raw indicator values (RSI=42.3, MACD_hist=0.0023, BBP=0.85) AND interpreted signals (RSI=bullish)
- Capture multi-timeframe confirmation data: 5m entry signal plus 1h trend and 4h direction values
- Millisecond timestamp precision (e.g., 1710590400123) for latency analysis

### Slippage Modeling
- Volatility-adaptive slippage: 0.05% for majors (BTC, ETH), 0.1% for LINK/DOT/ADA, 0.2% for DOGE
- Simple LIMIT_MAKER fill probability model based on price vs bid/ask spread (closer to mid = higher fill chance)
- Log both ideal_fill_price and estimated_fill_price for comparison analysis
- Market orders (stop-loss exits) get full volatility-based slippage applied

### Shadow Mode Activation
- Config flag in strategy config: `deployment_mode: 'shadow' | 'testnet' | 'live'` in PortfolioManagerConfig
- Shadow mode uses mainnet data (not testnet) for realistic signal validation
- Switching to live mode requires explicit confirmation: config change AND --confirm-live flag at startup
- Clear visual indicator: '[SHADOW MODE]' shown in format_status output and log prefix

### Data Storage
- SQLite with new shadow_signals table (extend existing Hummingbot database, follows MarketsRecorder pattern)
- Keep shadow data indefinitely (no auto-deletion, storage is cheap)
- Basic CLI integration: 'shadow status' command showing recent signals count, win rate preview, last signal timestamp
- Full analysis done via pandas.read_sql in separate scripts

### Claude's Discretion
- Exact shadow_signals table schema design (following MarketsRecorder pattern)
- LIMIT_MAKER fill probability formula details
- Error handling for market data disconnections during shadow mode
- Log rotation or compaction strategies if needed in future

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `SignalConfluence`: Already has `get_signal_with_diagnostics()` returning raw indicator values - extend for logging
- `RegimeFlexV1`: Has MTF filter integration (5m+1h+4h) - capture these values in shadow logs
- `PortfolioManager`: Central coordinator - add deployment_mode config here
- `MarketsRecorder`: SQLAlchemy ORM pattern for trade logging - follow same pattern for shadow_signals

### Established Patterns
- Pydantic BaseModel for configuration (avoid Cython dependencies in tests)
- ExecutorOrchestrator for action handling - wrap with ShadowModeOrchestrator
- format_status() for CLI dashboards - add shadow mode indicator

### Integration Points
- ShadowModeOrchestrator wraps ExecutorOrchestrator, intercepts CreateExecutorActions
- Add deployment_mode to PortfolioManagerConfig
- Extend database schema with shadow_signals table
- Add 'shadow status' CLI command

</code_context>

<specifics>
## Specific Ideas

- Research flagged "unrealistic fill assumptions" as top pitfall causing 30-50% paper-to-live performance degradation - slippage model addresses this
- Log format should be identical structure for shadow and eventual live modes (per research recommendation)
- Binance mainnet API for data (fapi.binance.com) but no trading credentials needed in shadow mode

</specifics>

<deferred>
## Deferred Ideas

None - discussion stayed within phase scope

</deferred>

---

*Phase: 10-shadow-mode-infrastructure*
*Context gathered: 2026-03-16*
