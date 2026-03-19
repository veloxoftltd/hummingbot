# Phase 13: Per-Pair Timeframe Optimization - Context

**Gathered:** 2026-03-19
**Status:** Ready for planning

<domain>
## Phase Boundary

Find the optimal entry timeframe (5m, 15m, or 1h) for each trading pair using walk-forward validation, then update RegimeFlexV1 configuration with per-pair interval settings. BTC-USDT is included in optimization if it passes validation criteria.

</domain>

<decisions>
## Implementation Decisions

### Timeframe Selection Method
- Pick the timeframe with the **highest Sharpe ratio** among those passing WFE >50%
- No additional gates beyond WFE >50% (existing 100+ trades requirement remains)
- **Minimum Sharpe >1.0** required to consider a timeframe viable
- Simple winner-take-all: no stability weighting or majority-vote complexity

### BTC-USDT Handling
- **Include BTC-USDT in optimization** alongside the 5 ALT pairs (LINK, ADA, DOT, XRP, DOGE)
- Add BTC to trading config **only if** it passes validation (Sharpe >1.0, WFE >50%)
- If BTC passes, same capital allocation ($500 per-symbol limit) as ALT pairs

### Output & Documentation
- Generate **JSON report + config update** (both)
- Report saved to `scripts/output/` (standard output location)
- Full metrics per pair: Sharpe, WFE, profit factor, max drawdown, trade count, all 3 timeframe comparisons
- Update RegimeFlexV1 config with per-pair intervals for pairs that pass

### Validation Failures
- **Exclude pairs** that fail all timeframes (no fallback to default 5m)
- Flag excluded pairs in report for quarterly re-evaluation
- **Minimum 3 pairs must pass** to proceed to Phase 14/15
- If <3 pairs pass, investigate why before continuing (don't proceed blindly)

### Claude's Discretion
- Report file naming and structure
- How to extend RegimeFlexV1Config for per-pair intervals (likely a dict field)
- Exact logging verbosity during optimization runs
- Whether to generate HTML visualization alongside JSON

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Existing Optimization Infrastructure
- `controllers/directional_trading/validation/optimizer.py` — WalkForwardOptimizer with Optuna TPE, WFE calculation
- `controllers/directional_trading/validation/walk_forward.py` — WalkForwardValidator with 63/14/13 split, 15% degradation threshold
- `controllers/directional_trading/regime_flex_v1.py` — Controller config with interval field (currently global, needs per-pair extension)

### Requirements
- `.planning/REQUIREMENTS.md` — TF-01 through TF-04 requirements for this phase
- `.planning/research/SUMMARY.md` §Phase 13 — Research findings on timeframe optimization approach

### Codebase Patterns
- `.planning/codebase/CONVENTIONS.md` — Naming, logging, type hints conventions
- `.planning/codebase/STACK.md` — Tech stack (Optuna, pandas-ta, SQLAlchemy)

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- **WalkForwardOptimizer** (`controllers/directional_trading/validation/optimizer.py`): Core optimization engine with Optuna TPE, WFE calculation. Wrap to iterate timeframes.
- **WalkForwardValidator** (`controllers/directional_trading/validation/walk_forward.py`): 63/14/13 day split validation. Use directly for each (pair, timeframe) combo.
- **RegimeFlexV1ControllerConfig**: Has `interval` field. Extend with per-pair override dict.
- **BacktestingEngineBase** (`hummingbot/strategy_v2/backtesting/`): Run backtests at configurable resolutions.

### Established Patterns
- Optuna TPE for parameter search (existing in optimizer.py)
- WFE threshold (>50%) for overfitting prevention (locked in existing code)
- JSON output for reports (consistent with existing tearsheet patterns)
- Pydantic config with Field defaults (see regime_flex_v1.py)

### Integration Points
- `RegimeFlexV1ControllerConfig` needs new `per_pair_intervals: Dict[str, str]` field
- Output goes to `scripts/output/` alongside existing backtest reports
- Results feed into Phase 14 (strategy comparison) and Phase 15 (testnet deployment)

</code_context>

<specifics>
## Specific Ideas

- Treat timeframe selection as parameter optimization where the "parameter" is the candle interval
- Run walk-forward validation across [5m, 15m, 1h] for each pair independently
- Per research: "Different assets have different volatility profiles requiring optimal timeframes"
- 6 pairs total to evaluate: LINK, ADA, DOT, XRP, DOGE + BTC (conditional)

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope.

</deferred>

---

*Phase: 13-per-pair-timeframe-optimization*
*Context gathered: 2026-03-19*
