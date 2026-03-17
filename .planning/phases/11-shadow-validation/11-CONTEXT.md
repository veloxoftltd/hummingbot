# Phase 11: Shadow Validation - Context

**Gathered:** 2026-03-17
**Status:** Ready for planning

<domain>
## Phase Boundary

Calculate theoretical P&L from shadow signals logged in Phase 10 and validate strategy performance over a 2-week testnet run. Produce validation report with Sharpe ratio, win rate, and max drawdown. Gate live deployment on passing thresholds (Sharpe >1.0, win rate >50%, drawdown <20%).

</domain>

<decisions>
## Implementation Decisions

### P&L Calculation Logic
- **Exit determination:** Triple barrier with actual subsequent price data (stop loss, take profit, or time limit - whichever hits first)
- **Fill probability weighting:** P&L contribution = trade_pnl * fill_probability (a 50% fill probability trade counts half)
- **P&L timing:** Hybrid approach - batch for closed positions, near-real-time (5-minute lag) for open positions
- **Trailing stop simulation:** Full ATR-trailing simulation walking through price bars after entry
- **Bar granularity:** 1-minute bars for exit simulation (fine-grained, matches 5m entry timeframe)
- **Transaction costs:** Include 0.02% maker + 0.04% taker fees (entry uses maker, stop exits use taker)
- **Funding rates:** Include actual Binance 8-hour funding rates applied to open positions

### Validation Run Design
- **Structure:** Continuous monitoring with daily checkpoints over 14-day rolling window
- **Checkpoint behavior:** Log metrics + alert if thresholds at risk (console notification)
- **Alert threshold:** 80% of target as warning (Sharpe <1.25, win rate <62.5%, drawdown >16%)
- **Minimum trades:** 50 trades required before metrics are considered valid

### Report Format & Metrics
- **Format:** HTML with quantstats integration (reuse TearsheetReport from Phase 9)
- **Backtest comparison:** Side-by-side with degradation % (flag if >15% degradation)
- **Prominent metrics:** Profit factor + avg win/loss ratio beyond required Sharpe/WR/DD

### Threshold Handling
- **Failure action:** Hard fail - block live deployment. Requires re-running validation after fixes
- **Threshold scope:** Portfolio level only (individual symbols can underperform if portfolio compensates)
- **Pass signal:** Write `validation_result.json` with pass/fail + metrics (Phase 12 checks this file)
- **Fail guidance:** Include actionable recommendations (e.g., "Win rate 45% - tighten entry filters or review DOGE")

### Claude's Discretion
- Exact recommendation text generation logic for failures
- Alert delivery mechanism (console vs file vs both)
- Rolling window edge cases (partial days at start/end)
- Caching strategy for 1-minute bars during simulation

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `ShadowSignal`: ORM model from Phase 10 with all signal data (25+ fields)
- `slippage_model.py`: Tier-based slippage + fill probability calculations
- `TearsheetReport`: Quantstats integration with 70+ metrics from Phase 9
- `ParquetDataCache`: Historical candle retrieval for exit simulation
- `PositionExecutorSimulator`: Triple barrier exit logic from backtesting engine

### Established Patterns
- Pydantic BaseModel for configuration
- SQLAlchemy ORM for data persistence
- Quantstats for metrics calculation (periods_per_year=365 for crypto)

### Integration Points
- Read signals from ShadowSignals table
- Fetch 1-minute candles from Binance API for exit simulation
- Output validation_result.json for Phase 12 gating
- Extend existing CLI for validation commands

</code_context>

<specifics>
## Specific Ideas

- Reuse PositionExecutorSimulator's triple barrier logic for exit calculation
- validation_result.json structure should include: status, timestamp, metrics dict, threshold comparison, recommendations array
- Alert format: "[SHADOW VALIDATION WARNING] Sharpe ratio 1.15 approaching threshold 1.0"

</specifics>

<deferred>
## Deferred Ideas

None - discussion stayed within phase scope

</deferred>

---

*Phase: 11-shadow-validation*
*Context gathered: 2026-03-17*
