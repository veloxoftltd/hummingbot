# Phase 3: Validation Framework - Research

**Researched:** 2026-03-11
**Domain:** Walk-forward optimization, out-of-sample testing, parameter sensitivity analysis
**Confidence:** HIGH

## Summary

This phase implements walk-forward optimization and sensitivity testing to validate that RegimeFlexV1 is robust rather than curve-fitted. The existing `BacktestingEngineBase` provides a solid foundation for running time-bounded backtests with `run_backtesting(start, end, ...)`, which can be wrapped with rolling window logic. The key insight is that walk-forward is NOT optimization in the ML sense (we're not tuning hyperparameters) - we're validating that fixed parameters perform consistently across unseen data periods.

User decisions constrain implementation: 70/15/15 split, 1-week rolling advancement, profit factor as primary metric with 15% degradation threshold, and sensitivity testing on 4 specific parameters (RSI pullback, ADX threshold, SL/TP ratios, MTF multipliers). The existing backtest script (`backtest_regime_flex_v1.py`) shows 50.2% win rate - validation will reveal if this is robust or overfit.

**Primary recommendation:** Build a `WalkForwardValidator` class that wraps BacktestingEngineBase with rolling window logic, outputting structured results for report generation. Sensitivity testing runs separately on the full dataset before walk-forward on chosen parameters.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- Historical data period: 3 months (90 days)
- Split ratio: 70% train (63 days), 15% validate (14 days), 15% test (13 days)
- Walk-forward: Rolling windows advancing 1 week per iteration (~12 validations)
- Asset coverage: All 5 trading pairs (LINK, ADA, DOT, XRP, DOGE) for generalization
- Primary metric: Profit Factor (captures both win rate and R:R)
- 15% threshold: Out-of-sample PF must be >=85% of in-sample PF
- Profitability floor: Out-of-sample MUST also be profitable (PF > 1.0) - both conditions required
- Consistency measure: Median performance across all walk-forward windows must pass thresholds
- Failure handling: Block deployment to Phase 4, document issues - validation is a hard gate
- Parameters to test: RSI pullback threshold, ADX regime threshold, Stop loss/Take profit ratios, MTF position multipliers
- Grid size: 5 values per parameter
- Robustness criteria: 3+ adjacent grid values must be profitable - proves parameter not overfit to exact value
- Execution order: Run sensitivity on full dataset first, then walk-forward on chosen parameters (separate, not combined)
- Output: Markdown report (03-VALIDATION-REPORT.md in .planning/phases/03-*)
- Contents: Pass/fail summary at top, walk-forward table (in-sample vs out-of-sample per window), sensitivity heatmaps, recommendation section
- Generation: Auto-generate after every validation run

### Claude's Discretion
- Exact parameter grid values (e.g., RSI: [40, 42, 45, 48, 50])
- Heatmap visualization implementation
- Report section formatting and layout
- How to aggregate results across multiple trading pairs

### Deferred Ideas (OUT OF SCOPE)
None - discussion stayed within phase scope
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| VAL-01 | All strategies validated with walk-forward optimization (not just backtesting) | WalkForwardValidator class wraps BacktestingEngineBase with rolling windows; ~12 iterations with 1-week advancement |
| VAL-02 | Out-of-sample performance within 15% of in-sample results | Comparison logic: OOS_PF >= 0.85 * IS_PF AND OOS_PF > 1.0; median across windows for consistency |
| VAL-03 | Parameter sensitivity testing shows robustness (not overfit) | Grid search over 4 parameters; 3+ adjacent profitable values = robust; heatmap visualization |
</phase_requirements>

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| pandas | >=2.0 | Data manipulation, time-windowing | Already used by BacktestingEngineBase |
| numpy | >=1.24 | Numeric operations, statistics | Already in project |
| BacktestingEngineBase | (internal) | Run backtests with start/end timestamps | Existing infrastructure - DO NOT rebuild |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| seaborn | >=0.12 | Heatmap visualization for sensitivity | Parameter grid results |
| matplotlib | >=3.7 | Plot generation, saving figures | Report embedded images |
| dataclasses | (stdlib) | Structured result objects | ValidationResult, WindowResult |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| seaborn heatmaps | plotly interactive | seaborn is simpler, markdown-compatible image output |
| Manual rolling windows | sklearn TimeSeriesSplit | sklearn requires fit/predict paradigm - doesn't match backtest API |

**Installation:**
```bash
# seaborn likely already available, verify:
pip show seaborn matplotlib
# If needed:
pip install seaborn matplotlib
```

## Architecture Patterns

### Recommended Project Structure
```
scripts/
├── validation/
│   ├── __init__.py
│   ├── walk_forward.py       # WalkForwardValidator class
│   ├── sensitivity.py        # ParameterSensitivityAnalyzer class
│   ├── report_generator.py   # ValidationReportGenerator class
│   └── run_validation.py     # CLI entry point
```

### Pattern 1: WalkForwardValidator Wrapping BacktestingEngineBase
**What:** A validator class that creates rolling time windows and runs BacktestingEngineBase on each
**When to use:** For VAL-01, VAL-02 implementation
**Example:**
```python
# Source: Derived from BacktestingEngineBase.run_backtesting() API
from dataclasses import dataclass
from typing import List
import pandas as pd

@dataclass
class WindowResult:
    """Result from a single walk-forward window."""
    window_num: int
    train_start: int  # Unix timestamp
    train_end: int
    test_start: int
    test_end: int
    in_sample_pf: float
    out_of_sample_pf: float
    degradation_pct: float
    passed: bool

@dataclass
class WalkForwardResult:
    """Aggregated walk-forward validation result."""
    windows: List[WindowResult]
    median_in_sample_pf: float
    median_out_of_sample_pf: float
    median_degradation_pct: float
    pass_rate: float  # % of windows that passed
    overall_passed: bool

class WalkForwardValidator:
    """Walk-forward optimization validator wrapping BacktestingEngineBase."""

    def __init__(
        self,
        train_days: int = 63,
        validate_days: int = 14,
        test_days: int = 13,
        step_days: int = 7,
        degradation_threshold: float = 0.15,
        min_profit_factor: float = 1.0,
    ):
        self.train_days = train_days
        self.validate_days = validate_days
        self.test_days = test_days
        self.step_days = step_days
        self.degradation_threshold = degradation_threshold
        self.min_profit_factor = min_profit_factor
        self.engine = BacktestingEngineBase()

    async def validate(
        self,
        config: ControllerConfigBase,
        data_end: int,  # Most recent timestamp
        total_days: int = 90,
    ) -> WalkForwardResult:
        """Run walk-forward validation across rolling windows."""
        windows = []
        window_size = self.train_days + self.validate_days + self.test_days
        data_start = data_end - (total_days * 86400)

        current_start = data_start
        window_num = 0

        while current_start + (window_size * 86400) <= data_end:
            # Define window boundaries
            train_start = current_start
            train_end = train_start + (self.train_days * 86400)
            test_start = train_end + (self.validate_days * 86400)
            test_end = test_start + (self.test_days * 86400)

            # Run in-sample (train period)
            is_result = await self.engine.run_backtesting(
                controller_config=config,
                start=train_start,
                end=train_end,
                trade_cost=0.001
            )
            is_pf = is_result["results"]["profit_factor"]

            # Run out-of-sample (test period)
            oos_result = await self.engine.run_backtesting(
                controller_config=config,
                start=test_start,
                end=test_end,
                trade_cost=0.001
            )
            oos_pf = oos_result["results"]["profit_factor"]

            # Calculate degradation
            degradation = (is_pf - oos_pf) / is_pf if is_pf > 0 else 1.0

            # Check pass criteria: <=15% degradation AND profitable
            passed = (
                degradation <= self.degradation_threshold and
                oos_pf >= self.min_profit_factor
            )

            windows.append(WindowResult(
                window_num=window_num,
                train_start=train_start,
                train_end=train_end,
                test_start=test_start,
                test_end=test_end,
                in_sample_pf=is_pf,
                out_of_sample_pf=oos_pf,
                degradation_pct=degradation * 100,
                passed=passed
            ))

            current_start += (self.step_days * 86400)
            window_num += 1

        # Aggregate results
        is_pfs = [w.in_sample_pf for w in windows]
        oos_pfs = [w.out_of_sample_pf for w in windows]

        return WalkForwardResult(
            windows=windows,
            median_in_sample_pf=float(pd.Series(is_pfs).median()),
            median_out_of_sample_pf=float(pd.Series(oos_pfs).median()),
            median_degradation_pct=float(pd.Series([w.degradation_pct for w in windows]).median()),
            pass_rate=sum(1 for w in windows if w.passed) / len(windows),
            overall_passed=all(w.passed for w in windows)  # Conservative: all must pass
        )
```

### Pattern 2: ParameterSensitivityAnalyzer with Grid Search
**What:** Grid search over parameter combinations, evaluating robustness via adjacent value profitability
**When to use:** For VAL-03 implementation
**Example:**
```python
# Source: Derived from RegimeFlexV1ControllerConfig parameters
import itertools
from typing import Dict, List, Any
import numpy as np

@dataclass
class SensitivityResult:
    """Result from parameter sensitivity analysis."""
    parameter_name: str
    grid_values: List[float]
    profit_factors: List[float]
    profitable_count: int
    adjacent_profitable: int
    robust: bool  # 3+ adjacent profitable values

class ParameterSensitivityAnalyzer:
    """Analyze parameter sensitivity for robustness."""

    PARAMETER_GRIDS = {
        "rsi_pullback_threshold": [40.0, 42.5, 45.0, 47.5, 50.0],
        "adx_trend_threshold": [22.0, 24.0, 25.0, 26.0, 28.0],
        "stop_loss_atr_mult": [1.5, 1.75, 2.0, 2.25, 2.5],
        "take_profit_rr_ratio": [1.5, 1.75, 2.0, 2.25, 2.5],
        "mtf_full_multiplier": [0.8, 0.9, 1.0, 1.1, 1.2],
    }

    def __init__(self, min_adjacent: int = 3):
        self.min_adjacent = min_adjacent
        self.engine = BacktestingEngineBase()

    async def analyze_parameter(
        self,
        base_config: ControllerConfigBase,
        param_name: str,
        start: int,
        end: int,
    ) -> SensitivityResult:
        """Test single parameter across its grid values."""
        grid = self.PARAMETER_GRIDS[param_name]
        profit_factors = []

        for value in grid:
            # Clone config and override parameter
            config_dict = base_config.model_dump()
            config_dict[param_name] = value
            test_config = type(base_config)(**config_dict)

            result = await self.engine.run_backtesting(
                controller_config=test_config,
                start=start,
                end=end,
                trade_cost=0.001
            )
            profit_factors.append(result["results"]["profit_factor"])

        # Count adjacent profitable values
        profitable = [pf > 1.0 for pf in profit_factors]
        max_adjacent = self._count_max_adjacent(profitable)

        return SensitivityResult(
            parameter_name=param_name,
            grid_values=grid,
            profit_factors=profit_factors,
            profitable_count=sum(profitable),
            adjacent_profitable=max_adjacent,
            robust=max_adjacent >= self.min_adjacent
        )

    def _count_max_adjacent(self, profitable: List[bool]) -> int:
        """Count maximum consecutive True values."""
        max_count = 0
        current = 0
        for p in profitable:
            if p:
                current += 1
                max_count = max(max_count, current)
            else:
                current = 0
        return max_count
```

### Pattern 3: Markdown Report Generator with Embedded Heatmaps
**What:** Generate validation report as markdown with base64-encoded heatmap images
**When to use:** For report output requirement
**Example:**
```python
# Source: seaborn.heatmap documentation + markdown conventions
import base64
from io import BytesIO
import seaborn as sns
import matplotlib.pyplot as plt

class ValidationReportGenerator:
    """Generate markdown validation report."""

    def generate_report(
        self,
        wf_result: WalkForwardResult,
        sensitivity_results: List[SensitivityResult],
        trading_pairs: List[str],
    ) -> str:
        """Generate complete validation report as markdown."""
        lines = [
            "# Validation Report: RegimeFlexV1",
            "",
            f"**Generated:** {datetime.now().isoformat()}",
            "",
            "## Pass/Fail Summary",
            "",
        ]

        # Overall verdict
        wf_passed = wf_result.overall_passed
        sens_passed = all(s.robust for s in sensitivity_results)
        overall = wf_passed and sens_passed

        status = "PASS" if overall else "FAIL"
        lines.append(f"**Overall Status: {status}**")
        lines.append("")
        lines.append(f"- Walk-Forward: {'PASS' if wf_passed else 'FAIL'}")
        lines.append(f"- Sensitivity: {'PASS' if sens_passed else 'FAIL'}")
        lines.append("")

        # Walk-forward table
        lines.extend(self._generate_wf_table(wf_result))

        # Sensitivity heatmaps
        lines.extend(self._generate_sensitivity_section(sensitivity_results))

        # Recommendations
        lines.extend(self._generate_recommendations(overall, wf_result, sensitivity_results))

        return "\n".join(lines)

    def _generate_wf_table(self, wf_result: WalkForwardResult) -> List[str]:
        """Generate walk-forward results table."""
        lines = [
            "## Walk-Forward Results",
            "",
            "| Window | Train Period | Test Period | In-Sample PF | Out-of-Sample PF | Degradation | Status |",
            "|--------|--------------|-------------|--------------|------------------|-------------|--------|",
        ]

        for w in wf_result.windows:
            train = f"{self._ts_to_date(w.train_start)} - {self._ts_to_date(w.train_end)}"
            test = f"{self._ts_to_date(w.test_start)} - {self._ts_to_date(w.test_end)}"
            status = "PASS" if w.passed else "FAIL"
            lines.append(
                f"| {w.window_num} | {train} | {test} | {w.in_sample_pf:.2f} | "
                f"{w.out_of_sample_pf:.2f} | {w.degradation_pct:.1f}% | {status} |"
            )

        lines.extend([
            "",
            f"**Median In-Sample PF:** {wf_result.median_in_sample_pf:.2f}",
            f"**Median Out-of-Sample PF:** {wf_result.median_out_of_sample_pf:.2f}",
            f"**Pass Rate:** {wf_result.pass_rate * 100:.1f}%",
            "",
        ])
        return lines

    def _generate_heatmap_image(self, param_name: str, values: List[float], pfs: List[float]) -> str:
        """Generate base64-encoded heatmap image."""
        fig, ax = plt.subplots(figsize=(8, 2))

        # Create single-row heatmap
        data = np.array([pfs])
        sns.heatmap(
            data,
            annot=True,
            fmt=".2f",
            cmap="RdYlGn",
            center=1.0,
            xticklabels=[f"{v:.1f}" for v in values],
            yticklabels=[param_name],
            ax=ax,
            cbar_kws={"label": "Profit Factor"}
        )
        ax.set_title(f"Sensitivity: {param_name}")

        # Save to base64
        buf = BytesIO()
        fig.savefig(buf, format="png", bbox_inches="tight", dpi=100)
        plt.close(fig)
        buf.seek(0)
        return base64.b64encode(buf.read()).decode("utf-8")
```

### Anti-Patterns to Avoid
- **Re-optimizing parameters during walk-forward:** This is validation, not optimization. Use fixed parameters from Phase 1/2.
- **Using validate period for testing:** Validate period is for tuning hyperparameters (not done here). Test period is pure out-of-sample.
- **Lookahead bias in window calculations:** Always calculate windows from past to future, never include future data in training.
- **Single trading pair validation:** Must test on all 5 pairs per user decision for generalization.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Backtest execution | Custom OHLCV simulation | BacktestingEngineBase | Already handles fills, costs, executor simulation |
| Timestamp arithmetic | Manual day calculations | `86400` seconds constant | Avoid timezone/DST complexity |
| Heatmap generation | Manual matplotlib code | seaborn.heatmap | Handles color scales, annotations, labels |
| Result serialization | Custom JSON encoding | dataclasses + model_dump() | Consistent with pydantic patterns |

**Key insight:** The hardest part (backtesting) is already solved. This phase wraps existing infrastructure with validation logic.

## Common Pitfalls

### Pitfall 1: Confusing Validation with Optimization
**What goes wrong:** Treating walk-forward as hyperparameter tuning (adjusting parameters per window)
**Why it happens:** Walk-forward "optimization" terminology is misleading - in ML it means tuning
**How to avoid:** Use fixed parameters throughout. We're VALIDATING that Phase 1/2 parameters are robust, not searching for new ones.
**Warning signs:** Code that updates config parameters between windows

### Pitfall 2: Degradation Calculation Divide-by-Zero
**What goes wrong:** In-sample profit factor = 0 causes division error
**Why it happens:** Windows with no trades or all losing trades
**How to avoid:** Return degradation = 1.0 (100%) when in-sample PF <= 0, auto-fail the window
**Warning signs:** ZeroDivisionError in validation runs

### Pitfall 3: Insufficient Data for Indicators
**What goes wrong:** Short windows don't have enough candles for indicator warmup
**Why it happens:** RSI/MACD/ADX need ~26-50 candles minimum
**How to avoid:** 63-day train period with 5m candles = 63*24*12 = ~18,144 candles (plenty)
**Warning signs:** NaN values in backtest results

### Pitfall 4: Interpreting Sensitivity Wrong
**What goes wrong:** Expecting ALL grid values to be profitable
**Why it happens:** Misunderstanding robustness criteria
**How to avoid:** Criteria is 3+ ADJACENT values profitable, not all 5. A parameter with values [unprofitable, profitable, profitable, profitable, unprofitable] PASSES.
**Warning signs:** Failing parameters that have a profitable central region

### Pitfall 5: Inconsistent Trade Cost
**What goes wrong:** Validation uses different trade cost than Phase 1 backtest
**Why it happens:** Hard-coded values in different files
**How to avoid:** Always use `trade_cost=0.001` (0.1%) per SIG-03 requirement
**Warning signs:** Validation results dramatically different from Phase 1

## Code Examples

Verified patterns from existing codebase:

### Running Backtest with Time Bounds (from BacktestingEngineBase)
```python
# Source: hummingbot/strategy_v2/backtesting/backtesting_engine_base.py
engine = BacktestingEngineBase()

# BacktestingEngineBase.run_backtesting signature:
results = await engine.run_backtesting(
    controller_config=config,  # RegimeFlexV1ControllerConfig
    start=1704067200,          # Unix timestamp (seconds)
    end=1706745600,            # Unix timestamp (seconds)
    backtesting_resolution="1m",
    trade_cost=0.001           # 0.1% per SIG-03
)

# Results structure
metrics = results["results"]  # Dict with profit_factor, accuracy, max_drawdown_pct, etc.
executors = results["executors"]  # List of ExecutorInfo
processed_data = results["processed_data"]  # Controller features DataFrame
```

### Extracting Profit Factor (from summarize_results)
```python
# Source: backtesting_engine_base.py lines 287-289
total_won = win_signals.loc[:, "net_pnl_quote"].sum()
total_loss = - loss_signals.loc[:, "net_pnl_quote"].sum()
profit_factor = total_won / total_loss if total_loss > 0 else 1

# Access via results dict
pf = results["results"]["profit_factor"]
```

### Creating Config Variations for Sensitivity (from RegimeFlexV1ControllerConfig)
```python
# Source: controllers/directional_trading/regime_flex_v1.py
from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1ControllerConfig

# Create base config
base_config = RegimeFlexV1ControllerConfig(
    controller_name="regime_flex_v1",
    connector_name="binance_perpetual",
    trading_pair="ETH-USDT",
    # ... other params from existing backtest script
)

# Create variation for sensitivity test
config_dict = base_config.model_dump()
config_dict["rsi_pullback_threshold"] = 42.0  # Override single param
varied_config = RegimeFlexV1ControllerConfig(**config_dict)
```

### Seaborn Heatmap for Parameter Grid
```python
# Source: seaborn.pydata.org/generated/seaborn.heatmap.html
import seaborn as sns
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np

# Create results matrix (parameters x assets)
results = pd.DataFrame({
    "LINK-USDT": [1.2, 1.3, 1.1, 1.4, 1.0],
    "ADA-USDT": [1.1, 1.2, 1.3, 1.1, 0.9],
    "DOT-USDT": [1.0, 1.1, 1.2, 1.3, 1.1],
}, index=[40, 42, 45, 48, 50])  # RSI values
results.index.name = "RSI Threshold"

plt.figure(figsize=(10, 6))
sns.heatmap(
    results,
    annot=True,
    fmt=".2f",
    cmap="RdYlGn",  # Red=bad, Yellow=neutral, Green=good
    center=1.0,     # Center colormap at break-even
    linewidths=0.5,
    cbar_kws={"label": "Profit Factor"}
)
plt.title("RSI Pullback Threshold Sensitivity")
plt.tight_layout()
plt.savefig("sensitivity_rsi.png", dpi=150)
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Single backtest validation | Walk-forward with rolling windows | Standard practice | Prevents curve-fitting, proves robustness |
| Fixed train/test split | Rolling windows with step advancement | Industry standard | Tests across multiple market conditions |
| Manual parameter selection | Grid search with robustness criteria | Best practice | Documents parameter sensitivity |

**Deprecated/outdated:**
- Single fixed-period backtests: Prone to overfitting to that specific period
- In-sample only metrics: Misleading without out-of-sample validation

## Open Questions

1. **Aggregation across trading pairs**
   - What we know: Must test all 5 pairs (LINK, ADA, DOT, XRP, DOGE) per user decision
   - What's unclear: How to aggregate into single pass/fail - AND (all must pass) or majority?
   - Recommendation: Use AND (conservative) - strategy must be robust across all pairs. If ANY pair fails, investigate before deployment.

2. **Validate period usage**
   - What we know: User defined 15% validate period in split
   - What's unclear: How to use it - the original WFO uses it for parameter tuning which we're NOT doing
   - Recommendation: Combine validate+test into 28-day out-of-sample period, or skip validate and use only train (70%) + test (30%). Clarify with user if needed during planning.

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest + pytest-asyncio |
| Config file | No pytest.ini - uses Makefile: `coverage run -m pytest` |
| Quick run command | `pytest test/controllers/directional_trading/ -x -v` |
| Full suite command | `make test` |

### Phase Requirements to Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| VAL-01 | Walk-forward creates rolling windows | unit | `pytest test/scripts/validation/test_walk_forward.py -x` | Wave 0 |
| VAL-01 | Walk-forward runs backtest per window | integration | `pytest test/scripts/validation/test_walk_forward.py::test_run_validation -x` | Wave 0 |
| VAL-02 | Degradation calculated correctly | unit | `pytest test/scripts/validation/test_walk_forward.py::test_degradation_calculation -x` | Wave 0 |
| VAL-02 | Pass criteria enforced (15% + PF>1.0) | unit | `pytest test/scripts/validation/test_walk_forward.py::test_pass_criteria -x` | Wave 0 |
| VAL-03 | Sensitivity grid runs all values | unit | `pytest test/scripts/validation/test_sensitivity.py::test_grid_values -x` | Wave 0 |
| VAL-03 | Adjacent profitable count correct | unit | `pytest test/scripts/validation/test_sensitivity.py::test_adjacent_count -x` | Wave 0 |
| VAL-03 | Robustness criteria (3+ adjacent) | unit | `pytest test/scripts/validation/test_sensitivity.py::test_robustness_criteria -x` | Wave 0 |

### Sampling Rate
- **Per task commit:** `pytest test/scripts/validation/ -x -v`
- **Per wave merge:** `make test`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `test/scripts/validation/__init__.py` - package init
- [ ] `test/scripts/validation/test_walk_forward.py` - covers VAL-01, VAL-02
- [ ] `test/scripts/validation/test_sensitivity.py` - covers VAL-03
- [ ] `test/scripts/validation/conftest.py` - shared fixtures (mock backtest results)
- [ ] `scripts/validation/__init__.py` - package init for source

## Sources

### Primary (HIGH confidence)
- hummingbot/strategy_v2/backtesting/backtesting_engine_base.py - Existing backtest API
- controllers/directional_trading/regime_flex_v1.py - Controller config parameters
- scripts/backtest_regime_flex_v1.py - Existing backtest script pattern
- seaborn official docs (seaborn.pydata.org) - Heatmap API

### Secondary (MEDIUM confidence)
- [GitHub TonyMa1/walk-forward-backtester](https://github.com/TonyMa1/walk-forward-backtester) - WFO patterns
- [QuantInsti WFO Tutorial](https://blog.quantinsti.com/walk-forward-optimization-introduction/) - WFO concepts
- [Build Alpha Robustness Testing](https://www.buildalpha.com/robustness-testing-guide/) - Sensitivity analysis patterns

### Tertiary (LOW confidence)
- None - all findings verified against primary sources

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH - using existing BacktestingEngineBase, seaborn well-documented
- Architecture: HIGH - wrapping existing infrastructure with clear patterns
- Pitfalls: HIGH - derived from BacktestingEngineBase code and common WFO mistakes

**Research date:** 2026-03-11
**Valid until:** 2026-04-11 (30 days - stable domain)
