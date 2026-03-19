# Phase 13: Per-Pair Timeframe Optimization - Research

**Researched:** 2026-03-19
**Domain:** Walk-forward validation, timeframe optimization, backtesting
**Confidence:** HIGH

## Summary

Phase 13 implements per-pair timeframe optimization using the existing walk-forward validation infrastructure. The core task is to iterate over timeframes (5m, 15m, 1h) for each trading pair, run WalkForwardValidator on each combination, and select the timeframe with the highest Sharpe ratio among those passing WFE >50%. No new dependencies are required -- the existing WalkForwardOptimizer, WalkForwardValidator, and BacktestingEngineBase provide all necessary capabilities.

The implementation extends RegimeFlexV1ControllerConfig with a `per_pair_intervals: Dict[str, str]` field and a `get_effective_interval(pair)` method. A new TimeframeOptimizer class wraps the existing WalkForwardValidator to sweep timeframes per pair. Results are output as JSON to `scripts/output/` and used to update the controller config. BTC-USDT is included in optimization alongside the 5 ALT pairs, and is added to the trading config only if it passes validation criteria (Sharpe >1.0, WFE >50%).

**Primary recommendation:** Build TimeframeOptimizer as a thin wrapper around WalkForwardValidator that iterates timeframes, collects Sharpe ratios, and selects the winner per pair. Output both JSON report and config update. Exclude pairs that fail all timeframes rather than falling back to defaults.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- **Timeframe Selection Method:** Pick the timeframe with the highest Sharpe ratio among those passing WFE >50%
- **Minimum Sharpe Threshold:** Sharpe >1.0 required to consider a timeframe viable
- **Simple Selection:** Winner-take-all, no stability weighting or majority-vote complexity
- **BTC-USDT Handling:** Include BTC-USDT in optimization alongside 5 ALT pairs (LINK, ADA, DOT, XRP, DOGE)
- **BTC Inclusion Criteria:** Add BTC to trading config only if it passes validation (Sharpe >1.0, WFE >50%)
- **Capital Allocation:** Same $500 per-symbol limit for BTC as ALT pairs if it passes
- **Output Format:** Generate both JSON report and config update
- **Report Location:** Save to `scripts/output/` (standard output location)
- **Report Content:** Full metrics per pair -- Sharpe, WFE, profit factor, max drawdown, trade count, all 3 timeframe comparisons
- **Validation Failures:** Exclude pairs that fail all timeframes (no fallback to default 5m)
- **Excluded Pairs:** Flag excluded pairs in report for quarterly re-evaluation
- **Minimum Pairs Gate:** Minimum 3 pairs must pass to proceed to Phase 14/15
- **Failure Protocol:** If <3 pairs pass, investigate why before continuing

### Claude's Discretion
- Report file naming and structure
- How to extend RegimeFlexV1Config for per-pair intervals (likely a dict field)
- Exact logging verbosity during optimization runs
- Whether to generate HTML visualization alongside JSON

### Deferred Ideas (OUT OF SCOPE)
None -- discussion stayed within phase scope.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| TF-01 | User can run timeframe optimization for each trading pair (5m, 15m, 1h) | TimeframeOptimizer iterates TIMEFRAMES = ["5m", "15m", "1h"] for each pair using existing WalkForwardValidator |
| TF-02 | System selects optimal timeframe per pair based on Sharpe ratio with WFE >50% | Selection logic: filter by WFE >50%, then pick max Sharpe; use existing backtest metrics |
| TF-03 | BTC-USDT included only if profitable on optimal timeframe (Sharpe >1, PF >1.5) | Add BTC to PAIRS list; apply same validation as ALT pairs; extra PF >1.5 gate per user decision |
| TF-04 | Optimization results documented with backtest evidence per pair | JSON report to scripts/output/ with all metrics; config update to controller |
</phase_requirements>

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| WalkForwardValidator | existing | Per-window backtest validation | Already implements 63/14/13 day split, WFE >50% threshold |
| WalkForwardOptimizer | existing | Optuna TPE integration | Already implements 100 trials, WFE calculation |
| BacktestingEngineBase | existing | Run backtests at configurable resolutions | Already supports `backtesting_resolution` parameter |
| Pydantic | 2.x | Config field extension | Existing pattern in RegimeFlexV1ControllerConfig |
| quantstats | existing | Sharpe ratio calculation | Already used in tearsheet_report.py |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pandas | 2.x | DataFrame manipulation | Aggregating results across pairs/timeframes |
| json | stdlib | Report serialization | Writing optimization results to JSON |
| pathlib | stdlib | Path handling | Output directory management |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Simple iteration | Optuna grid search | Overkill for 3 discrete timeframes; Optuna better for continuous params |
| JSON report | HTML report | User decided JSON primary; HTML optional per Claude's discretion |
| Dict field for per-pair | Separate config files | Dict cleaner, matches existing pattern |

**Installation:**
```bash
# No new packages required - all dependencies exist
# Verify with:
conda activate hummingbot && python -c "import optuna, quantstats, pandas; print('OK')"
```

## Architecture Patterns

### Recommended Project Structure
```
controllers/
├── directional_trading/
│   ├── regime_flex_v1.py              # Extend with per_pair_intervals field
│   └── validation/
│       ├── __init__.py                # Add TimeframeOptimizer export
│       ├── optimizer.py               # Existing WalkForwardOptimizer
│       ├── walk_forward.py            # Existing WalkForwardValidator
│       └── timeframe_optimizer.py     # NEW: TimeframeOptimizer class
scripts/
├── output/
│   └── timeframe_optimization_{date}.json  # Optimization results
```

### Pattern 1: TimeframeOptimizer Wrapper
**What:** Thin wrapper that iterates timeframes per pair using existing validator
**When to use:** When extending existing optimization infrastructure
**Example:**
```python
# Source: Based on existing WalkForwardOptimizer pattern
from dataclasses import dataclass
from typing import Dict, List, Optional

TIMEFRAMES = ["5m", "15m", "1h"]
PAIRS = ["LINK-USDT", "ADA-USDT", "DOT-USDT", "XRP-USDT", "DOGE-USDT", "BTC-USDT"]

@dataclass
class TimeframeResult:
    """Result for a single (pair, timeframe) combination."""
    pair: str
    interval: str
    sharpe_ratio: float
    wfe: float
    profit_factor: float
    max_drawdown_pct: float
    trade_count: int
    passed: bool  # WFE >50% and Sharpe >1.0

@dataclass
class PairOptimizationResult:
    """Aggregated result for one pair across all timeframes."""
    pair: str
    optimal_interval: Optional[str]  # None if all timeframes failed
    all_results: List[TimeframeResult]
    included_in_config: bool  # True if pair passes validation

class TimeframeOptimizer:
    """Iterate timeframes per pair, select best by Sharpe ratio."""

    def __init__(
        self,
        validator: WalkForwardValidator,
        min_sharpe: float = 1.0,
        wfe_threshold: float = 0.5,
    ):
        self.validator = validator
        self.min_sharpe = min_sharpe
        self.wfe_threshold = wfe_threshold

    async def optimize_pair(
        self,
        base_config,
        pair: str,
        data_end: int,
        total_days: int = 90,
    ) -> PairOptimizationResult:
        """Run validation for all timeframes on one pair."""
        results = []

        for interval in TIMEFRAMES:
            # Create config variant with this interval
            config = self._create_config_with_interval(base_config, pair, interval)

            # Run walk-forward validation
            wf_result = await self.validator.validate(
                config=config,
                data_end=data_end,
                total_days=total_days,
            )

            # Extract metrics
            tf_result = self._extract_metrics(pair, interval, wf_result)
            results.append(tf_result)

        # Select best timeframe (highest Sharpe among passing)
        passing = [r for r in results if r.passed]
        if not passing:
            return PairOptimizationResult(
                pair=pair,
                optimal_interval=None,
                all_results=results,
                included_in_config=False,
            )

        best = max(passing, key=lambda r: r.sharpe_ratio)
        return PairOptimizationResult(
            pair=pair,
            optimal_interval=best.interval,
            all_results=results,
            included_in_config=True,
        )
```

### Pattern 2: Config Extension with Per-Pair Intervals
**What:** Add dict field to controller config for per-pair interval overrides
**When to use:** When different trading pairs need different settings
**Example:**
```python
# Source: Based on existing RegimeFlexV1ControllerConfig pattern
from pydantic import Field
from typing import Dict, Optional

class RegimeFlexV1ControllerConfig(DirectionalTradingControllerConfigBase):
    # ... existing fields ...

    # Per-pair interval overrides (TF-01, TF-02)
    per_pair_intervals: Dict[str, str] = Field(
        default_factory=dict,
        description="Per-pair interval overrides: {'LINK-USDT': '15m', 'BTC-USDT': '1h'}"
    )

    def get_effective_interval(self, trading_pair: str) -> str:
        """Get interval for a specific pair, falling back to default."""
        return self.per_pair_intervals.get(trading_pair, self.interval)
```

### Pattern 3: JSON Report Output
**What:** Structured JSON report with full metrics
**When to use:** Documenting optimization results for traceability
**Example:**
```python
# Source: Based on existing tearsheet_report.py patterns
import json
from pathlib import Path
from datetime import datetime

def write_optimization_report(
    results: List[PairOptimizationResult],
    output_dir: Path = Path("scripts/output"),
) -> Path:
    """Write JSON report with all optimization results."""
    output_dir.mkdir(parents=True, exist_ok=True)

    report = {
        "generated_at": datetime.utcnow().isoformat(),
        "summary": {
            "total_pairs": len(results),
            "passing_pairs": sum(1 for r in results if r.included_in_config),
            "excluded_pairs": [r.pair for r in results if not r.included_in_config],
        },
        "results": [
            {
                "pair": r.pair,
                "optimal_interval": r.optimal_interval,
                "included_in_config": r.included_in_config,
                "timeframe_comparison": [
                    {
                        "interval": tf.interval,
                        "sharpe_ratio": tf.sharpe_ratio,
                        "wfe": tf.wfe,
                        "profit_factor": tf.profit_factor,
                        "max_drawdown_pct": tf.max_drawdown_pct,
                        "trade_count": tf.trade_count,
                        "passed": tf.passed,
                    }
                    for tf in r.all_results
                ]
            }
            for r in results
        ],
    }

    filename = f"timeframe_optimization_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
    output_path = output_dir / filename
    output_path.write_text(json.dumps(report, indent=2))

    return output_path
```

### Anti-Patterns to Avoid
- **Modifying WalkForwardValidator internals:** Keep TimeframeOptimizer as a thin wrapper; don't touch the 63/14/13 split or WFE calculation
- **Hardcoding interval in backtest resolution:** Use the config's interval field, not backtesting_resolution (which controls simulation tick resolution)
- **Selecting by highest raw PF:** Use Sharpe ratio for risk-adjusted comparison, not raw profit factor
- **Silently falling back to default:** Exclude pairs that fail all timeframes; don't hide failures behind defaults

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Walk-forward validation | Custom sliding window backtester | WalkForwardValidator | Existing 63/14/13 split, WFE calculation, trade count filtering |
| Sharpe ratio calculation | Manual mean/std math | quantstats metrics or existing backtest results | Edge cases (annualization, frequency) already handled |
| Config serialization | Manual dict construction | Pydantic model_dump() | Type safety, validation, round-trip support |
| Optuna study management | Custom parameter search | WalkForwardOptimizer | TPE sampler, SQLite persistence, pruning |

**Key insight:** The existing validation infrastructure (WalkForwardValidator, WalkForwardOptimizer, BacktestingEngineBase) covers 90% of the work. TimeframeOptimizer is just a thin orchestration layer that iterates timeframes and aggregates results.

## Common Pitfalls

### Pitfall 1: Confusing interval vs backtesting_resolution
**What goes wrong:** Setting `backtesting_resolution="15m"` instead of config.interval
**Why it happens:** BacktestingEngineBase has both concepts; resolution is simulation tick frequency, interval is candle size
**How to avoid:** Always modify the controller config's `interval` field; leave `backtesting_resolution` at default "1m"
**Warning signs:** All timeframes produce identical results; backtest runs much slower than expected

### Pitfall 2: Per-Pair Selection Bias
**What goes wrong:** With 6 pairs and 3 timeframes, testing 18 combinations -- the "winning" combination may be lucky
**Why it happens:** Multiple hypothesis testing without adjustment
**How to avoid:** Require WFE >50% (existing threshold); require Sharpe >1.0 (meaningful edge); document all 3 timeframe results per pair for transparency
**Warning signs:** Every pair has a different optimal timeframe; in-sample Sharpe much higher than OOS

### Pitfall 3: Ignoring Trade Count
**What goes wrong:** Selecting a timeframe with Sharpe 2.0 but only 15 trades
**Why it happens:** Sharpe ratio misleading with small sample size
**How to avoid:** Existing WFO-03 requirement (min 100 trades per window) filters this; verify trade_count in results
**Warning signs:** High Sharpe with trade_count < 100; wildly different trade counts across timeframes

### Pitfall 4: Not Handling All-Fail Case
**What goes wrong:** Pair fails all 3 timeframes; code crashes or silently includes it
**Why it happens:** Happy path coding without failure handling
**How to avoid:** Explicitly check for `optimal_interval is None`; set `included_in_config=False`; add to excluded_pairs list
**Warning signs:** Config contains pairs with no valid interval; empty results dictionary

### Pitfall 5: BTC-USDT Special Case Forgotten
**What goes wrong:** BTC included without checking the extra PF >1.5 gate
**Why it happens:** TF-03 requirement has additional criteria beyond standard validation
**How to avoid:** After selecting optimal timeframe for BTC, apply additional check: `profit_factor >= 1.5`
**Warning signs:** BTC in config with PF 1.2; user decision ignored

## Code Examples

Verified patterns from official sources:

### Running Backtest with Specific Interval
```python
# Source: controllers/directional_trading/regime_flex_v1.py
# The interval field controls candle size used for signals
config = RegimeFlexV1ControllerConfig(
    controller_name="regime_flex_v1",
    connector_name="binance_perpetual",
    trading_pair="LINK-USDT",
    interval="15m",  # Change this to test different timeframes
    total_amount_quote=Decimal("500"),
)

# BacktestingEngineBase uses this interval via controller's candles_config
result = await engine.run_backtesting(
    controller_config=config,
    start=start_timestamp,
    end=end_timestamp,
    backtesting_resolution="1m",  # Keep at 1m for accuracy
    trade_cost=0.001,
)
```

### Extracting Sharpe from Backtest Result
```python
# Source: hummingbot/strategy_v2/backtesting/backtesting_engine_base.py
# The summarize_results method computes metrics including sharpe_ratio

result = await engine.run_backtesting(...)
sharpe = result["results"].get("sharpe_ratio", 0.0)
pf = result["results"].get("profit_factor", 0.0)
max_dd = result["results"].get("max_drawdown_pct", 0.0)
trade_count = result["results"].get("total_positions", 0)
```

### Using WalkForwardValidator
```python
# Source: controllers/directional_trading/validation/walk_forward.py
from controllers.directional_trading.validation import WalkForwardValidator, WalkForwardResult

validator = WalkForwardValidator(
    train_days=63,
    validate_days=14,
    test_days=13,
    step_days=7,
    degradation_threshold=0.15,
    min_profit_factor=1.0,
    trade_cost=0.001,
)

wf_result: WalkForwardResult = await validator.validate(
    config=controller_config,
    data_end=end_timestamp,
    total_days=90,
)

# WFE calculation: OOS_PF / IS_PF
wfe = wf_result.median_out_of_sample_pf / wf_result.median_in_sample_pf
passes_wfe = wfe >= 0.5
```

### Config Update with Per-Pair Intervals
```python
# Source: Based on existing Pydantic patterns
def update_config_with_results(
    config: RegimeFlexV1ControllerConfig,
    results: List[PairOptimizationResult],
) -> RegimeFlexV1ControllerConfig:
    """Update config with per-pair optimal intervals."""
    per_pair = {
        r.pair: r.optimal_interval
        for r in results
        if r.included_in_config and r.optimal_interval is not None
    }

    # Create new config with updated per_pair_intervals
    config_dict = config.model_dump()
    config_dict["per_pair_intervals"] = per_pair

    return RegimeFlexV1ControllerConfig(**config_dict)
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Fixed 5m for all pairs | Per-pair optimal timeframe | Phase 13 | Better risk-adjusted returns per asset |
| Manual timeframe testing | Automated sweep with WFE validation | Phase 13 | Systematic overfitting prevention |
| Global interval field | per_pair_intervals dict | Phase 13 | Cleaner config, explicit per-pair control |

**Deprecated/outdated:**
- Single global interval for all pairs: Still works as fallback, but per-pair overrides preferred after optimization

## Open Questions

1. **HTML visualization alongside JSON?**
   - What we know: User decided JSON primary; HTML optional per Claude's discretion
   - What's unclear: Whether tearsheet-style HTML adds value for timeframe comparison
   - Recommendation: Implement JSON first; defer HTML to Phase 13.x if stakeholder requests

2. **Report filename format?**
   - What we know: Output to scripts/output/; timestamp should be included
   - What's unclear: Whether to include strategy name, version, or other metadata in filename
   - Recommendation: Use `timeframe_optimization_{YYYYMMDD_HHMMSS}.json` for simplicity

3. **Minimum 3 pairs gate enforcement?**
   - What we know: If <3 pairs pass, investigate before continuing
   - What's unclear: How to enforce the "investigate" step (manual review vs automated check)
   - Recommendation: Log warning if <3 pairs; require manual confirmation before Phase 14

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 7.4.0+ with pytest-asyncio 0.16.0+ |
| Config file | pyproject.toml |
| Quick run command | `pytest test/controllers/directional_trading/ -x -q` |
| Full suite command | `pytest test/ --cov=controllers --cov-report=term-missing` |

### Phase Requirements to Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| TF-01 | Timeframe iteration across 5m/15m/1h | unit | `pytest test/controllers/directional_trading/test_timeframe_optimizer.py::test_iterates_all_timeframes -x` | Wave 0 |
| TF-01 | Config variant creation per timeframe | unit | `pytest test/controllers/directional_trading/test_timeframe_optimizer.py::test_creates_config_variants -x` | Wave 0 |
| TF-02 | Sharpe-based selection among passing | unit | `pytest test/controllers/directional_trading/test_timeframe_optimizer.py::test_selects_by_sharpe -x` | Wave 0 |
| TF-02 | WFE >50% filtering | unit | `pytest test/controllers/directional_trading/test_timeframe_optimizer.py::test_filters_by_wfe -x` | Wave 0 |
| TF-03 | BTC-USDT inclusion criteria | unit | `pytest test/controllers/directional_trading/test_timeframe_optimizer.py::test_btc_inclusion_criteria -x` | Wave 0 |
| TF-03 | BTC PF >1.5 additional gate | unit | `pytest test/controllers/directional_trading/test_timeframe_optimizer.py::test_btc_pf_gate -x` | Wave 0 |
| TF-04 | JSON report generation | unit | `pytest test/controllers/directional_trading/test_timeframe_optimizer.py::test_json_report_output -x` | Wave 0 |
| TF-04 | Config update with per_pair_intervals | unit | `pytest test/controllers/directional_trading/test_timeframe_optimizer.py::test_config_update -x` | Wave 0 |

### Sampling Rate
- **Per task commit:** `pytest test/controllers/directional_trading/test_timeframe_optimizer.py -x -q`
- **Per wave merge:** `pytest test/controllers/directional_trading/ --cov=controllers.directional_trading -q`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `test/controllers/directional_trading/test_timeframe_optimizer.py` -- covers TF-01, TF-02, TF-03, TF-04
- [ ] Fixture for mock WalkForwardValidator results with configurable Sharpe/WFE
- [ ] Integration test with real BacktestingEngineBase (optional, can mock for speed)

## Sources

### Primary (HIGH confidence)
- `controllers/directional_trading/validation/optimizer.py` -- WalkForwardOptimizer implementation, TPE sampler, WFE calculation
- `controllers/directional_trading/validation/walk_forward.py` -- WalkForwardValidator implementation, 63/14/13 split, degradation calculation
- `controllers/directional_trading/regime_flex_v1.py` -- Controller config pattern, interval field usage
- `hummingbot/strategy_v2/backtesting/backtesting_engine_base.py` -- Backtest execution, result structure
- `controllers/portfolio_management/tearsheet_report.py` -- JSON/HTML report patterns, quantstats usage

### Secondary (MEDIUM confidence)
- `.planning/research/SUMMARY.md` -- Project research on timeframe optimization approach
- `.planning/REQUIREMENTS.md` -- TF-01 through TF-04 requirements
- `test/controllers/directional_trading/test_optimizer.py` -- Test patterns for optimizer
- `test/controllers/directional_trading/test_walk_forward.py` -- Test patterns for validator

### Tertiary (LOW confidence)
None -- all findings verified from codebase analysis.

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH -- all components exist and are production-tested
- Architecture: HIGH -- patterns derived from existing codebase
- Pitfalls: HIGH -- based on observed code structure and user decisions
- Validation: HIGH -- test framework exists, patterns established

**Research date:** 2026-03-19
**Valid until:** 2026-04-19 (30 days -- stable infrastructure)
