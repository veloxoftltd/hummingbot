"""
Walk-forward optimizer with Optuna TPE sampler (WFO-01, WFO-02, WFO-03).

Performs parameter optimization using walk-forward validation to prevent overfitting.
Uses Optuna's Tree-structured Parzen Estimator (TPE) for efficient search.

Requirements implemented:
- WFO-01: Optuna TPE sampler runs 100 trials for parameter search
- WFO-02: WFE calculation rejects parameters with WFE < 50%
- WFO-03: Windows with < 100 trades skipped, 3+ valid windows required
"""
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

import optuna
import pandas as pd
from optuna.samplers import TPESampler

from .walk_forward import WalkForwardResult, WalkForwardValidator, WindowResult


@dataclass
class TrialResult:
    """Result from a single optimization trial."""

    trial_number: int
    params: Dict[str, Any]
    wfe: float  # OOS_PF / IS_PF (Walk-Forward Efficiency)
    median_oos_pf: float
    valid_windows: int
    total_windows: int
    accepted: bool
    rejection_reason: Optional[str] = None


@dataclass
class OptimizationResult:
    """Aggregated optimization result."""

    strategy_name: str
    regime: str  # "trending" or "ranging"
    best_params: Dict[str, Any]
    best_wfe: float
    best_oos_pf: float
    total_trials: int
    accepted_trials: int
    rejected_trials: int
    trials: List[TrialResult]
    study_name: str


class WalkForwardOptimizer:
    """
    Walk-forward optimizer using Optuna TPE sampler.

    Implements WFO-01, WFO-02, WFO-03 requirements:
    - 100 trials with TPE sampler (configurable)
    - WFE threshold of 50% (OOS/IS performance ratio)
    - Minimum 100 trades per window, 3+ valid windows required

    Usage:
        optimizer = WalkForwardOptimizer(storage_path="optuna.db")
        result = await optimizer.optimize(
            base_config=config,
            param_ranges={"rsi_low": (20, 35, 1)},
            regime="trending",
            data_end=end_timestamp,
        )
    """

    def __init__(
        self,
        storage_path: str,
        validator: Optional[WalkForwardValidator] = None,
        n_trials: int = 100,
        wfe_threshold: float = 0.5,
        min_trades: int = 100,
        min_valid_windows: int = 3,
    ):
        """
        Initialize the optimizer.

        Args:
            storage_path: Path to SQLite database for Optuna study persistence.
                         Use ":memory:" for in-memory (non-persistent) storage.
            validator: Optional WalkForwardValidator instance. Created if not provided.
            n_trials: Number of optimization trials (default 100 per WFO-01).
            wfe_threshold: Minimum Walk-Forward Efficiency ratio (default 0.5 per WFO-02).
            min_trades: Minimum trades per window to be valid (default 100 per WFO-03).
            min_valid_windows: Minimum valid windows for acceptance (default 3 per WFO-03).
        """
        self.storage_path = storage_path
        self._validator = validator
        self.n_trials = n_trials
        self.wfe_threshold = wfe_threshold
        self.min_trades = min_trades
        self.min_valid_windows = min_valid_windows

    @property
    def validator(self) -> WalkForwardValidator:
        """Lazy load WalkForwardValidator."""
        if self._validator is None:
            self._validator = WalkForwardValidator()
        return self._validator

    def _get_sampler(self) -> TPESampler:
        """Create TPE sampler with recommended settings."""
        return TPESampler(
            n_startup_trials=10,
            n_ei_candidates=24,
            multivariate=True,
            seed=42,
        )

    def _get_storage(self) -> Optional[str]:
        """Get Optuna storage URL."""
        if self.storage_path == ":memory:":
            return None  # In-memory storage
        return f"sqlite:///{self.storage_path}"

    def _calculate_wfe(self, in_sample_pf: float, out_of_sample_pf: float) -> float:
        """
        Calculate Walk-Forward Efficiency.

        WFE = OOS_PF / IS_PF
        Higher values indicate better generalization.

        Args:
            in_sample_pf: In-sample profit factor.
            out_of_sample_pf: Out-of-sample profit factor.

        Returns:
            WFE ratio (0.0 if IS_PF is zero).
        """
        if in_sample_pf <= 0:
            return 0.0
        return out_of_sample_pf / in_sample_pf

    def _filter_valid_windows(self, windows: List[WindowResult]) -> List[WindowResult]:
        """
        Filter windows by minimum trade count (WFO-03).

        Args:
            windows: List of WindowResult from walk-forward validation.

        Returns:
            Windows with trade_count >= min_trades.
        """
        return [w for w in windows if w.trade_count >= self.min_trades]

    def _create_config_variant(
        self, base_config, params: Dict[str, Any]
    ):
        """
        Create a config variant with modified parameters.

        Handles Decimal conversion for Decimal-typed fields.

        Args:
            base_config: Base controller config.
            params: Parameter overrides.

        Returns:
            New config instance with modified parameters.
        """
        config_dict = base_config.model_dump()

        for param_name, value in params.items():
            # Check if the original field is Decimal type
            original_value = config_dict.get(param_name)
            if isinstance(original_value, Decimal):
                config_dict[param_name] = Decimal(str(value))
            else:
                config_dict[param_name] = value

        return type(base_config)(**config_dict)

    def _evaluate_wf_result(
        self,
        wf_result: WalkForwardResult,
        params: Dict[str, Any],
        trial_number: int,
    ) -> Tuple[float, TrialResult]:
        """
        Evaluate a walk-forward result and return score and TrialResult.

        Args:
            wf_result: Walk-forward validation result.
            params: Parameter values used.
            trial_number: Trial number for tracking.

        Returns:
            Tuple of (score, TrialResult). Score is -inf for rejected trials.
        """
        # Filter windows by trade count (WFO-03)
        valid_windows = self._filter_valid_windows(wf_result.windows)
        total_windows = len(wf_result.windows)
        n_valid = len(valid_windows)

        # Check minimum valid windows (WFO-03)
        if n_valid < self.min_valid_windows:
            reason = f"Insufficient valid windows ({n_valid} < {self.min_valid_windows})"
            return float("-inf"), TrialResult(
                trial_number=trial_number,
                params=params,
                wfe=0.0,
                median_oos_pf=0.0,
                valid_windows=n_valid,
                total_windows=total_windows,
                accepted=False,
                rejection_reason=reason,
            )

        # Calculate WFE from valid windows only
        valid_is_pfs = [w.in_sample_pf for w in valid_windows]
        valid_oos_pfs = [w.out_of_sample_pf for w in valid_windows]

        median_is_pf = float(pd.Series(valid_is_pfs).median())
        median_oos_pf = float(pd.Series(valid_oos_pfs).median())

        wfe = self._calculate_wfe(median_is_pf, median_oos_pf)

        # Check WFE threshold (WFO-02)
        if wfe < self.wfe_threshold:
            reason = f"WFE below {self.wfe_threshold * 100}% threshold ({wfe:.2%})"
            return float("-inf"), TrialResult(
                trial_number=trial_number,
                params=params,
                wfe=wfe,
                median_oos_pf=median_oos_pf,
                valid_windows=n_valid,
                total_windows=total_windows,
                accepted=False,
                rejection_reason=reason,
            )

        # Accepted trial
        return median_oos_pf, TrialResult(
            trial_number=trial_number,
            params=params,
            wfe=wfe,
            median_oos_pf=median_oos_pf,
            valid_windows=n_valid,
            total_windows=total_windows,
            accepted=True,
            rejection_reason=None,
        )

    async def optimize(
        self,
        base_config,
        param_ranges: Dict[str, Tuple[float, float, float]],
        regime: str,
        data_end: int,
        total_days: int = 90,
    ) -> OptimizationResult:
        """
        Run walk-forward optimization.

        Args:
            base_config: Base controller configuration.
            param_ranges: Parameter search space as {name: (min, max, step)}.
            regime: Market regime ("trending" or "ranging").
            data_end: End timestamp for data.
            total_days: Total days of data for validation.

        Returns:
            OptimizationResult with best parameters and trial history.
        """
        controller_name = base_config.controller_name
        study_name = f"{controller_name}_{regime}"

        # Create Optuna study
        storage = self._get_storage()
        study = optuna.create_study(
            study_name=study_name,
            storage=storage,
            sampler=self._get_sampler(),
            direction="maximize",  # Maximize median OOS profit factor
            load_if_exists=True,
        )

        # Store trial results for later analysis
        trial_results: List[TrialResult] = []

        # Run trials manually to handle async validation
        for trial_num in range(self.n_trials):
            trial = study.ask()

            # Sample parameters
            params = {}
            for param_name, (low, high, step) in param_ranges.items():
                if step >= 1.0 and float(low) == int(low) and float(high) == int(high):
                    # Integer parameter
                    params[param_name] = trial.suggest_int(
                        param_name, int(low), int(high), step=int(step)
                    )
                else:
                    # Float parameter
                    params[param_name] = trial.suggest_float(
                        param_name, low, high, step=step
                    )

            # Create config variant
            try:
                test_config = self._create_config_variant(base_config, params)
            except Exception as e:
                trial.set_user_attr("rejection_reason", f"Config creation failed: {e}")
                study.tell(trial, float("-inf"))
                trial_results.append(
                    TrialResult(
                        trial_number=trial_num,
                        params=params,
                        wfe=0.0,
                        median_oos_pf=0.0,
                        valid_windows=0,
                        total_windows=0,
                        accepted=False,
                        rejection_reason=f"Config creation failed: {e}",
                    )
                )
                continue

            # Run async walk-forward validation
            try:
                wf_result = await self.validator.validate(
                    config=test_config,
                    data_end=data_end,
                    total_days=total_days,
                )
            except Exception as e:
                trial.set_user_attr("rejection_reason", f"Validation failed: {e}")
                study.tell(trial, float("-inf"))
                trial_results.append(
                    TrialResult(
                        trial_number=trial_num,
                        params=params,
                        wfe=0.0,
                        median_oos_pf=0.0,
                        valid_windows=0,
                        total_windows=0,
                        accepted=False,
                        rejection_reason=f"Validation failed: {e}",
                    )
                )
                continue

            # Evaluate the result
            score, trial_result = self._evaluate_wf_result(wf_result, params, trial_num)

            if trial_result.rejection_reason:
                trial.set_user_attr("rejection_reason", trial_result.rejection_reason)
            else:
                trial.set_user_attr("wfe", trial_result.wfe)
                trial.set_user_attr("valid_windows", trial_result.valid_windows)

            study.tell(trial, score)
            trial_results.append(trial_result)

        # Process results
        accepted = [t for t in trial_results if t.accepted]
        rejected = [t for t in trial_results if not t.accepted]

        # Find best trial
        if accepted:
            best_trial = max(accepted, key=lambda t: t.median_oos_pf)
            best_params = best_trial.params
            best_wfe = best_trial.wfe
            best_oos_pf = best_trial.median_oos_pf
        else:
            best_params = {}
            best_wfe = 0.0
            best_oos_pf = 0.0

        return OptimizationResult(
            strategy_name=controller_name,
            regime=regime,
            best_params=best_params,
            best_wfe=best_wfe,
            best_oos_pf=best_oos_pf,
            total_trials=len(trial_results),
            accepted_trials=len(accepted),
            rejected_trials=len(rejected),
            trials=trial_results,
            study_name=study_name,
        )
