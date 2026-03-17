# Phase 12: Live Deployment - Context

**Gathered:** 2026-03-17
**Status:** Ready for planning

<domain>
## Phase Boundary

Safe mainnet deployment with verified risk controls. System can swap credentials from testnet to mainnet, verify sufficient balance before trading, and halt all trading when 20% drawdown is reached. Gates deployment on passing shadow validation thresholds.

</domain>

<decisions>
## Implementation Decisions

### Credential Management
- Store API credentials in environment variables: `BINANCE_TESTNET_KEY`, `BINANCE_TESTNET_SECRET`, `BINANCE_MAINNET_KEY`, `BINANCE_MAINNET_SECRET`
- `deployment_mode` config selects credentials: 'testnet' → uses TESTNET vars, 'live' → uses MAINNET vars
- Single config change to switch environments (no separate credential_set config)
- Hard gate: refuse to start in 'live' mode unless `data/validation_result.json` shows PASS status
- Existing `--confirm-live` flag (from Phase 10) required for live mode startup

### Pre-deployment Checks
- Minimum $2,500 USDT balance required before allowing live trading (half of $5k portfolio limit)
- Fail if any open positions exist on mainnet — clean slate required
- Verify DrawdownMonitor is in TRADING state (not HALTED from previous session)
- Exit with clear error if any check fails — user must fix before retrying

### Kill Switch Behavior
- 20% drawdown triggers halt of new trades only — existing positions kept with their stop losses (per existing DrawdownMonitor design)
- Halt state persists across restarts via `data/trading_state.json` file with `{halted: bool, halt_reason, halt_timestamp}`
- Manual reset required via new CLI command: `reset halt` or `resume trading`
- System stays halted even after restart until explicit reset

### Environment Validation
- Verify connected to expected network by checking API base URL (testnet.binancefuture.com vs fapi.binance.com)
- Hard fail if `deployment_mode` doesn't match detected network — zero tolerance for mismatch
- Validation runs at startup only — assume network doesn't change mid-session
- Show network prominently in CLI status: `[MAINNET - LIVE]` or `[TESTNET]` at top of status display

### Claude's Discretion
- Exact environment variable naming conventions (BINANCE_* vs BINANCE_PERPETUAL_*)
- Error message formatting for pre-deployment check failures
- trading_state.json schema details beyond halted/halt_reason/halt_timestamp
- CLI command wording for reset (`reset halt` vs `resume trading` vs other)

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `DrawdownMonitor`: Already implements 10%/20% alert/halt thresholds with state machine (controllers/directional_trading/risk_utils/drawdown_monitor.py)
- `PortfolioManagerConfig`: Has `deployment_mode` field ('shadow' | 'testnet' | 'live') from Phase 10
- `ValidationResult`: Produces validation_result.json with PASS/FAIL status (controllers/portfolio_management/validation_result.py)
- `format_status()`: Already shows `[SHADOW MODE]` indicator — extend for network display

### Established Patterns
- Pydantic BaseModel for configuration
- JSON files in data/ directory for persistent state
- CLI commands through Hummingbot command infrastructure

### Integration Points
- Extend PortfolioManager initialization with pre-deployment checks
- Load validation_result.json during 'live' mode startup
- Persist DrawdownMonitor halt state to trading_state.json
- Add network indicator to format_status() output

</code_context>

<specifics>
## Specific Ideas

- Pre-deployment check order: (1) validation_result.json PASS, (2) environment network match, (3) balance check, (4) no open positions, (5) DrawdownMonitor state
- CLI reset command should log action with timestamp: "Trading resumed by user at 2026-03-17 14:30:00"
- Status display format: `[MAINNET - LIVE] 5 symbols | Balance: $4,532.00`

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 12-live-deployment*
*Context gathered: 2026-03-17*
