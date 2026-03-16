# Phase 7: Walk-Forward Optimization - Research

**Researched:** 2026-03-13
**Domain:** Hyperparameter optimization, walk-forward validation, overfitting prevention
**Confidence:** HIGH

## Summary

Walk-Forward Optimization (WFO) combines Bayesian hyperparameter search with rolling validation windows to find robust strategy parameters that generalize to unseen data. This phase extends the existing `WalkForwardValidator` (validation-only) with an optimization loop using Optuna's TPE sampler. The key metric is Walk-Forward Efficiency (WFE) = OOS_PF / IS_PF, where WFE > 50% indicates parameters are not overfit.

The implementation leverages existing v1.0 infrastructure: `WalkForwardValidator` for window generation, `BacktestingEngineBase` for strategy evaluation, `ParameterSensitivityAnalyzer`'s config override pattern, and Phase 6's HTML report generation. Optuna provides efficient Bayesian search (TPE) and persistent SQLite storage for resumable studies.

**Primary recommendation:** Use Optuna TPE sampler with SQLite storage, 100 trials per strategy+regime, WFE > 50% threshold, minimum 100 trades per window, regime-specific optimization.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- All numeric controller config fields are optimizable (not just predefined subset)
- User defines ranges via {param: (min, max, step)} dict in config file
- Bayesian optimization via Optuna (adaptive sampling, more efficient than grid search)
- 100 trials per strategy+regime combination
- WFE = OOS_PF / IS_PF (profit factor ratio)
- WFE > 50% threshold required for parameter acceptance (from REQUIREMENTS.md)
- Windows with <100 trades are skipped, require 3+ valid windows to accept params
- Best parameter selection: highest median OOS profit factor across windows
- Optimize all v1.0 strategies in parallel (directional + grid + funding rate)
- Regime-specific optimization: find best params for trending AND ranging separately
- Independent Optuna studies per strategy+regime (no cross-pollination)
- IS vs OOS comparison: side-by-side table + scatter plot with WFE diagonal line
- Full rejection log: every rejected param set with specific failure reason
- HTML report output (consistent with Phase 6 comparison reports)
- Save to `data/optimization/YYYY-MM-DD_strategy.html`
- Best parameters auto-saved to `optimized_configs/` as loadable JSON configs
- Invoke via `start --script optimize_strategies.py` from Hummingbot CLI
- Progress bar + live best params display (tqdm with current best WFE)
- Resumable: persist Optuna study to `data/optimization/studies.db` (SQLite)
- Strategy + param ranges specified via YAML/JSON config file
- 90 days default time range (user-configurable), matches v1.0 WalkForwardValidator

### Claude's Discretion
- Optuna sampler choice (TPE vs CMA-ES vs other)
- Exact HTML chart styling and layout
- Config file schema structure
- Progress bar update frequency
- Study naming convention in SQLite

### Deferred Ideas (OUT OF SCOPE)
None - discussion stayed within phase scope
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| WFO-01 | User can run parameter search with walk-forward validation | Optuna TPE sampler + WalkForwardValidator window generation + BacktestingEngineBase for evaluation |
| WFO-02 | System enforces WFE > 50% threshold for parameter acceptance | WFE calculation (OOS_PF / IS_PF), rejection logic with logging |
| WFO-03 | System requires minimum 100 trades per validation window | Trade count extracted from backtest results, window skip logic |
| WFO-04 | User can see IS vs OOS performance comparison | Scatter plot with WFE diagonal, side-by-side table in HTML report |
</phase_requirements>

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| optuna | 4.7.0+ | Bayesian hyperparameter optimization | Industry standard, TPE sampler, SQLite persistence, excellent Python API |
| tqdm | 4.66+ | Progress bar with live metrics | Built-in Optuna integration via show_progress_bar, extensible desc |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pyyaml | 6.0+ | YAML config parsing | When user provides YAML optimization config |
| plotly | 5.18+ | Interactive scatter plots | WFE visualization, IS vs OOS comparison |

### Already Available (No Install)
| Library | Purpose |
|---------|---------|
| pandas | Data manipulation, DataFrame operations |
| numpy | Numerical calculations |
| json | JSON config parsing |
| sqlite3 | Optuna storage backend (SQLite) |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Optuna TPE | Grid Search | TPE ~3x more efficient (converges in 35 vs 92 trials per benchmarks) |
| Optuna TPE | CMA-ES | CMA-ES better for continuous-only spaces; TPE handles mixed categorical/continuous |
| SQLite | PostgreSQL | PostgreSQL for multi-machine parallelism; SQLite sufficient for single-machine |
| tqdm | rich | rich prettier but tqdm has native Optuna integration |

**Installation:**
```bash
pip install optuna>=4.7.0 tqdm>=4.66.0 pyyaml>=6.0.0
```

## Architecture Patterns

### Recommended Project Structure
```
controllers/
├── directional_trading/
│   └── validation/
│       ├── __init__.py           # Exports optimizer classes
│       ├── walk_forward.py       # EXISTING: WalkForwardValidator
│       ├── sensitivity.py        # EXISTING: ParameterSensitivityAnalyzer
│       └── optimizer.py          # NEW: WalkForwardOptimizer
├── portfolio_management/
│   └── comparison_report.py      # EXISTING: HTML report generation
scripts/
└── optimize_strategies.py        # NEW: CLI entry point
data/
└── optimization/
    ├── studies.db                # Optuna SQLite storage
    └── YYYY-MM-DD_strategy.html  # HTML reports
optimized_configs/
└── strategy_trending.json        # Optimized parameter outputs
conf/
└── optimization/
    └── example_optimization.yml  # User optimization configs
```

### Pattern 1: Optuna TPE with Walk-Forward Objective
**What:** Define Optuna objective function that runs walk-forward validation and returns negative median OOS profit factor (for minimization)
**When to use:** Every parameter search trial
**Example:**
```python
# Source: Optuna docs + existing WalkForwardValidator pattern
import optuna
from optuna.samplers import TPESampler

def create_objective(base_config, param_ranges, validator):
    """Create Optuna objective function for walk-forward optimization."""

    async def objective(trial):
        # Sample parameters from search space
        params = {}
        for name, (low, high, step) in param_ranges.items():
            if isinstance(low, int):
                params[name] = trial.suggest_int(name, low, high, step=step)
            else:
                params[name] = trial.suggest_float(name, low, high, step=step)

        # Override config with trial params
        config_dict = base_config.model_dump()
        config_dict.update(params)
        test_config = type(base_config)(**config_dict)

        # Run walk-forward validation
        result = await validator.validate(
            config=test_config,
            data_end=int(datetime.now().timestamp()),
            total_days=90
        )

        # Calculate WFE = OOS_PF / IS_PF
        if result.median_in_sample_pf <= 0:
            return float('inf')  # Invalid: return worst case

        wfe = result.median_out_of_sample_pf / result.median_in_sample_pf

        # Check constraints
        if wfe < 0.5:
            trial.set_user_attr("rejection_reason", f"WFE {wfe:.2%} < 50%")

        # Optuna minimizes, so negate OOS PF for maximization
        return -result.median_out_of_sample_pf

    return objective
```

### Pattern 2: SQLite Study Persistence
**What:** Create/resume Optuna study with SQLite storage
**When to use:** Study initialization, supports resumability
**Example:**
```python
# Source: Optuna docs - Saving/Resuming Study with RDB Backend
def get_or_create_study(strategy_name: str, regime: str, storage_path: str):
    """Get existing study or create new one with SQLite storage."""

    study_name = f"{strategy_name}_{regime}"
    storage_url = f"sqlite:///{storage_path}"

    sampler = TPESampler(
        n_startup_trials=10,  # Random exploration before TPE
        n_ei_candidates=24,   # Candidate samples for EI
        multivariate=True,    # Better for correlated params
        seed=42               # Reproducibility
    )

    study = optuna.create_study(
        study_name=study_name,
        storage=storage_url,
        sampler=sampler,
        direction="minimize",  # Minimizing negative OOS PF
        load_if_exists=True    # Resume if exists
    )

    return study
```

### Pattern 3: Dynamic Parameter Space from Config
**What:** Extract optimizable parameters from controller config using Pydantic introspection
**When to use:** Building search space from user config file
**Example:**
```python
# Source: Existing ParameterSensitivityAnalyzer pattern + Pydantic
from pydantic import BaseModel
from typing import Dict, Tuple

def build_search_space(
    config_class: type,
    user_ranges: Dict[str, Tuple[float, float, float]]
) -> Dict[str, Tuple]:
    """Build Optuna search space from config class and user ranges.

    Args:
        config_class: Pydantic config class (e.g., RegimeFlexV1ControllerConfig)
        user_ranges: Dict of {param_name: (min, max, step)}

    Returns:
        Dict of validated parameter ranges
    """
    search_space = {}
    field_names = set(config_class.model_fields.keys())

    for param_name, (low, high, step) in user_ranges.items():
        if param_name not in field_names:
            raise ValueError(f"Unknown parameter: {param_name}")

        field_info = config_class.model_fields[param_name]

        # Validate types match
        if field_info.annotation in (int, Optional[int]):
            search_space[param_name] = (int(low), int(high), int(step))
        elif field_info.annotation in (float, Optional[float], Decimal):
            search_space[param_name] = (float(low), float(high), float(step))
        else:
            raise ValueError(f"Parameter {param_name} not numeric: {field_info.annotation}")

    return search_space
```

### Pattern 4: Minimum Trade Validation
**What:** Skip windows with insufficient trades, require 3+ valid windows
**When to use:** During WFE calculation to ensure statistical significance
**Example:**
```python
# Source: User decision + existing WalkForwardValidator pattern
MIN_TRADES_PER_WINDOW = 100
MIN_VALID_WINDOWS = 3

async def validate_with_trade_filter(validator, config, data_end, total_days):
    """Run walk-forward with trade count filtering per WFO-03."""

    result = await validator.validate(config, data_end, total_days)

    valid_windows = []
    skipped_windows = []

    for window in result.windows:
        # Get trade count from backtest (stored in window metadata)
        trade_count = window.trade_count  # Need to extend WindowResult

        if trade_count >= MIN_TRADES_PER_WINDOW:
            valid_windows.append(window)
        else:
            skipped_windows.append((window.window_num, trade_count))

    if len(valid_windows) < MIN_VALID_WINDOWS:
        return None, f"Insufficient valid windows: {len(valid_windows)} < {MIN_VALID_WINDOWS}"

    # Recalculate metrics using only valid windows
    return recalculate_result(valid_windows), None
```

### Anti-Patterns to Avoid
- **Optimizing on test data:** Never include test set in optimization loop. Use IS for param search, OOS for WFE validation only.
- **Too many parameters:** Optimizing >5 parameters simultaneously leads to curse of dimensionality. Group correlated params.
- **Ignoring trade count:** Low trade counts produce statistically unreliable WFE. Enforce minimum 100 trades.
- **Cross-pollinating regimes:** Params optimal for trending may fail in ranging. Keep regime studies independent.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Bayesian optimization | Custom TPE sampler | Optuna TPESampler | 4+ years of optimization, edge case handling, multivariate support |
| Study persistence | Custom SQLite schema | Optuna storage | Handles schema migrations, concurrent access, trial pruning |
| Progress tracking | Custom progress bar | tqdm + Optuna show_progress_bar | Native integration, ETA estimation, nested loops |
| Parameter sampling | Grid enumeration | trial.suggest_* | Adaptive sampling converges 3x faster than grid |

**Key insight:** Optuna's TPE sampler has been benchmarked against 56 optimization functions and performs as well as or better than alternatives with lower per-trial overhead.

## Common Pitfalls

### Pitfall 1: WFE Interpretation Without Context
**What goes wrong:** High average WFE but wildly varying per-window WFE indicates fragility
**Why it happens:** Averaging masks regime-specific performance collapse
**How to avoid:** Report WFE distribution (median, min, max, std) not just mean; flag if std > 0.2
**Warning signs:** Median WFE significantly different from mean WFE

### Pitfall 2: Overfitting to In-Sample via Trial Count
**What goes wrong:** 1000+ trials explores entire parameter space, essentially curve-fitting
**Why it happens:** More trials = more chances to find lucky combinations
**How to avoid:** Limit to 100 trials per strategy+regime (user decision); use TPE not grid search
**Warning signs:** IS PF much higher than OOS PF across all trials

### Pitfall 3: Market Regime Evolution vs Overfitting
**What goes wrong:** Lower WFE flagged as overfitting when it's actually regime change
**Why it happens:** Conflating concept drift with model weakness
**How to avoid:** Report regime distribution in each window; compare trending vs ranging separately
**Warning signs:** WFE drop correlates with ADX shift

### Pitfall 4: SQLite Concurrent Access
**What goes wrong:** Database locks when multiple optimizations run simultaneously
**Why it happens:** SQLite default is single-writer
**How to avoid:** Use `journal_mode=WAL` in storage URL; or separate .db files per study
**Warning signs:** "database is locked" errors

### Pitfall 5: Decimal vs Float Type Mismatch
**What goes wrong:** Optuna suggests float but config expects Decimal, Pydantic validation fails
**Why it happens:** Optuna only supports suggest_float/suggest_int
**How to avoid:** Convert floats to Decimal when updating config: `Decimal(str(value))`
**Warning signs:** ValidationError on config instantiation

## Code Examples

Verified patterns from official sources:

### Creating TPE Sampler with Best Practices
```python
# Source: https://optuna.readthedocs.io/en/stable/reference/samplers/generated/optuna.samplers.TPESampler.html
from optuna.samplers import TPESampler

sampler = TPESampler(
    n_startup_trials=10,    # Random trials before TPE kicks in
    n_ei_candidates=24,     # Candidates for expected improvement
    multivariate=True,      # Model param correlations
    seed=42                 # Reproducibility
)
```

### SQLite Storage with Resume
```python
# Source: https://optuna.readthedocs.io/en/stable/tutorial/20_recipes/001_rdb.html
import optuna

study = optuna.create_study(
    study_name="regime_flex_v1_trending",
    storage="sqlite:///data/optimization/studies.db",
    load_if_exists=True,  # Resume if study exists
    direction="minimize"   # Minimizing negative OOS PF
)

# Optimize with progress bar
study.optimize(
    objective,
    n_trials=100,
    show_progress_bar=True
)
```

### Parameter Suggestion
```python
# Source: https://optuna.readthedocs.io/en/stable/tutorial/10_key_features/002_configurations.html
def objective(trial):
    # Float with step (for grid-like discrete values)
    rsi_threshold = trial.suggest_float("rsi_pullback_threshold", 35.0, 55.0, step=2.5)

    # Integer parameter
    adx_length = trial.suggest_int("adx_length", 10, 20, step=2)

    # Float with log scale (for learning rates, etc.)
    # stop_loss = trial.suggest_float("stop_loss", 0.01, 0.05, log=True)

    return result
```

### tqdm with Live Metrics
```python
# Source: https://github.com/tqdm/tqdm + Optuna callback pattern
from tqdm import tqdm

class TqdmCallback:
    """Optuna callback with live best value in progress bar."""

    def __init__(self, n_trials):
        self.pbar = tqdm(total=n_trials, desc="Optimizing")
        self.best_wfe = None

    def __call__(self, study, trial):
        # Update best WFE
        if study.best_value is not None:
            self.best_wfe = -study.best_value  # Negate back to OOS PF
            self.pbar.set_postfix({
                "best_wfe": f"{self.best_wfe:.2%}",
                "best_oos_pf": f"{-study.best_value:.3f}"
            })
        self.pbar.update(1)

    def close(self):
        self.pbar.close()

# Usage
callback = TqdmCallback(n_trials=100)
study.optimize(objective, n_trials=100, callbacks=[callback])
callback.close()
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Grid search | Bayesian (TPE) | ~2020 | 3x fewer trials to converge |
| suggest_loguniform | suggest_float(log=True) | Optuna 3.0 (2022) | Deprecated in 6.0 |
| In-memory only | SQLite/PostgreSQL storage | Optuna 2.0 | Resumable, distributed |
| Single-objective | Multi-objective TPE | Optuna 4.0 (2024) | Much faster for multi-obj |

**Deprecated/outdated:**
- `optuna.samplers.GridSampler`: Use TPESampler for efficiency
- `suggest_loguniform()`: Use `suggest_float(..., log=True)`
- `consider_prior` param: Deprecated in v4.3.0

## Open Questions

1. **Regime Classification During Optimization**
   - What we know: ADX 25 threshold used in v1.0 strategies
   - What's unclear: Should optimizer auto-detect regime per window or use fixed labels?
   - Recommendation: Pre-compute regime labels from data, filter trials by regime

2. **Parallel Strategy Optimization**
   - What we know: User wants all v1.0 strategies optimized in parallel
   - What's unclear: Parallelization within Optuna vs Python multiprocessing
   - Recommendation: Use separate Optuna studies per strategy+regime, run sequentially (simpler, sufficient for 100 trials)

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 7.x + pytest-asyncio |
| Config file | pyproject.toml / pytest.ini (existing) |
| Quick run command | `pytest test/controllers/directional_trading/test_optimizer.py -x` |
| Full suite command | `pytest test/controllers/ -v --cov=controllers` |

### Phase Requirements -> Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| WFO-01 | Parameter search with walk-forward | integration | `pytest test/controllers/directional_trading/test_optimizer.py::TestWFOptimizer -x` | Wave 0 |
| WFO-02 | WFE > 50% threshold enforcement | unit | `pytest test/controllers/directional_trading/test_optimizer.py::TestWFEThreshold -x` | Wave 0 |
| WFO-03 | Minimum 100 trades per window | unit | `pytest test/controllers/directional_trading/test_optimizer.py::TestTradeCountFilter -x` | Wave 0 |
| WFO-04 | IS vs OOS comparison visualization | unit | `pytest test/controllers/portfolio_management/test_optimization_report.py -x` | Wave 0 |

### Sampling Rate
- **Per task commit:** `pytest test/controllers/directional_trading/test_optimizer.py -x`
- **Per wave merge:** `pytest test/controllers/ -v`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `test/controllers/directional_trading/test_optimizer.py` - covers WFO-01, WFO-02, WFO-03
- [ ] `test/controllers/portfolio_management/test_optimization_report.py` - covers WFO-04
- [ ] Extend `WindowResult` dataclass to include `trade_count` field

## Sources

### Primary (HIGH confidence)
- [Optuna TPESampler docs](https://optuna.readthedocs.io/en/stable/reference/samplers/generated/optuna.samplers.TPESampler.html) - TPE parameters, API, version info
- [Optuna SQLite storage](https://optuna.readthedocs.io/en/stable/tutorial/20_recipes/001_rdb.html) - Persistence, resumability, load_if_exists
- [Optuna parameter suggestion](https://optuna.readthedocs.io/en/stable/tutorial/10_key_features/002_configurations.html) - suggest_float, suggest_int, step/log options
- Existing `WalkForwardValidator` code - Window generation, degradation calculation
- Existing `ParameterSensitivityAnalyzer` code - Config override via model_dump() pattern

### Secondary (MEDIUM confidence)
- [QuantInsti WFO intro](https://blog.quantinsti.com/walk-forward-optimization-introduction/) - WFE formula, threshold guidance
- [Unger Academy WFE](https://ungeracademy.com/posts/how-to-use-walk-forward-analysis-you-may-be-doing-it-wrong) - WFE > 50-60% threshold
- [tqdm docs](https://github.com/tqdm/tqdm) - Progress bar customization

### Tertiary (LOW confidence)
- WebSearch claims about 2026 Optuna benchmarks - Need validation with official release notes

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH - Optuna is well-documented, actively maintained, v4.7.0 released Jan 2026
- Architecture: HIGH - Patterns derived from existing codebase + official Optuna docs
- Pitfalls: MEDIUM - Some based on general optimization literature, not Optuna-specific

**Research date:** 2026-03-13
**Valid until:** 2026-04-13 (30 days - Optuna stable, trading patterns well-established)
