"""
Tests for walk-forward optimizer (WFO-01, WFO-02, WFO-03).

Validates Optuna TPE-based parameter optimization with:
- 100 trial optimization (WFO-01)
- WFE threshold enforcement at 50% (WFO-02)
- Minimum 100 trades per window, 3+ valid windows (WFO-03)
"""
from dataclasses import fields
from typing import Dict, Tuple
from unittest.mock import MagicMock

import pandas as pd
import pytest


class TestOptimizationResultDataclass:
    """Test OptimizationResult dataclass structure."""

    def test_optimization_result_has_required_fields(self):
        """OptimizationResult has all required fields."""
        from controllers.directional_trading.validation import OptimizationResult

        field_names = {f.name for f in fields(OptimizationResult)}
        expected_fields = {
            "strategy_name",
            "regime",
            "best_params",
            "best_wfe",
            "best_oos_pf",
            "total_trials",
            "accepted_trials",
            "rejected_trials",
            "trials",
            "study_name",
        }
        assert expected_fields == field_names

    def test_optimization_result_instantiation(self):
        """OptimizationResult can be instantiated with valid data."""
        from controllers.directional_trading.validation import OptimizationResult, TrialResult

        trial = TrialResult(
            trial_number=0,
            params={"rsi_low": 30},
            wfe=0.85,
            median_oos_pf=1.4,
            valid_windows=5,
            total_windows=5,
            accepted=True,
            rejection_reason=None,
        )
        result = OptimizationResult(
            strategy_name="regime_flex_v1",
            regime="trending",
            best_params={"rsi_low": 30},
            best_wfe=0.85,
            best_oos_pf=1.4,
            total_trials=100,
            accepted_trials=75,
            rejected_trials=25,
            trials=[trial],
            study_name="regime_flex_v1_trending",
        )
        assert result.strategy_name == "regime_flex_v1"
        assert result.best_wfe == 0.85


class TestTrialResultDataclass:
    """Test TrialResult dataclass structure."""

    def test_trial_result_has_required_fields(self):
        """TrialResult has all required fields."""
        from controllers.directional_trading.validation import TrialResult

        field_names = {f.name for f in fields(TrialResult)}
        expected_fields = {
            "trial_number",
            "params",
            "wfe",
            "median_oos_pf",
            "valid_windows",
            "total_windows",
            "accepted",
            "rejection_reason",
        }
        assert expected_fields == field_names

    def test_trial_result_rejected_with_reason(self):
        """TrialResult can store rejection reason."""
        from controllers.directional_trading.validation import TrialResult

        trial = TrialResult(
            trial_number=5,
            params={"rsi_low": 25},
            wfe=0.45,
            median_oos_pf=0.9,
            valid_windows=2,
            total_windows=5,
            accepted=False,
            rejection_reason="WFE below 50% threshold (0.45)",
        )
        assert trial.accepted is False
        assert "WFE below 50%" in trial.rejection_reason


class TestPackageExports:
    """Test package exports optimizer classes."""

    def test_package_exports_walk_forward_optimizer(self):
        """Package exports WalkForwardOptimizer."""
        from controllers.directional_trading.validation import WalkForwardOptimizer

        assert WalkForwardOptimizer is not None

    def test_package_exports_optimization_result(self):
        """Package exports OptimizationResult."""
        from controllers.directional_trading.validation import OptimizationResult

        assert OptimizationResult is not None

    def test_package_exports_trial_result(self):
        """Package exports TrialResult."""
        from controllers.directional_trading.validation import TrialResult

        assert TrialResult is not None


class TestWFOptimizer:
    """Tests for Optuna optimization integration (WFO-01)."""

    @pytest.fixture
    def mock_backtest_result(self):
        """Return a mock backtest result with configurable PF and trade count."""
        def _make_result(profit_factor: float, trade_count: int = 150):
            return {
                "results": {
                    "profit_factor": profit_factor,
                    "accuracy": 0.55,
                    "max_drawdown_pct": 10.0,
                    "sharpe_ratio": 1.2,
                    "net_pnl_quote": 100.0,
                    "total_long": trade_count // 2,
                    "total_short": trade_count // 2,
                    "total_positions": trade_count,
                },
                "executors": [],
                "processed_data": pd.DataFrame(),
            }
        return _make_result

    @pytest.fixture
    def sample_param_ranges(self) -> Dict[str, Tuple[float, float, float]]:
        """Sample parameter ranges for optimization."""
        return {
            "rsi_low": (20.0, 35.0, 1.0),  # (min, max, step)
            "rsi_high": (65.0, 80.0, 1.0),
            "atr_multiplier": (1.5, 3.0, 0.1),
        }

    @pytest.fixture
    def mock_config(self):
        """Create a mock controller config."""
        config = MagicMock()
        config.controller_name = "test_strategy"
        config.model_dump = MagicMock(return_value={
            "rsi_low": 30,
            "rsi_high": 70,
            "atr_multiplier": 2.0,
        })
        return config

    def test_optimizer_default_n_trials(self):
        """WalkForwardOptimizer defaults to 100 trials (WFO-01)."""
        from controllers.directional_trading.validation import WalkForwardOptimizer

        optimizer = WalkForwardOptimizer(storage_path="/tmp/test_opt.db")
        assert optimizer.n_trials == 100

    def test_optimizer_configurable_n_trials(self):
        """WalkForwardOptimizer n_trials is configurable."""
        from controllers.directional_trading.validation import WalkForwardOptimizer

        optimizer = WalkForwardOptimizer(storage_path="/tmp/test_opt.db", n_trials=50)
        assert optimizer.n_trials == 50

    @pytest.mark.asyncio
    async def test_optimize_runs_n_trials(self, mock_backtest_result, sample_param_ranges, mock_config):
        """optimize() runs Optuna study with specified number of trials (WFO-01)."""
        from controllers.directional_trading.validation import WalkForwardOptimizer

        optimizer = WalkForwardOptimizer(
            storage_path=":memory:",  # In-memory SQLite for testing
            n_trials=10,  # Small number for testing
        )

        # Mock the validator to return consistent results
        mock_validator = MagicMock()

        async def mock_validate(*args, **kwargs):
            from controllers.directional_trading.validation import WalkForwardResult, WindowResult

            # Create 5 passing windows
            windows = [
                WindowResult(
                    window_num=i,
                    train_start=i * 1000,
                    train_end=i * 1000 + 500,
                    test_start=i * 1000 + 500,
                    test_end=i * 1000 + 1000,
                    in_sample_pf=1.5,
                    out_of_sample_pf=1.3,
                    degradation_pct=13.3,
                    passed=True,
                    trade_count=150,
                )
                for i in range(5)
            ]
            return WalkForwardResult(
                windows=windows,
                median_in_sample_pf=1.5,
                median_out_of_sample_pf=1.3,
                median_degradation_pct=13.3,
                pass_rate=1.0,
                overall_passed=True,
            )

        mock_validator.validate = mock_validate
        optimizer._validator = mock_validator

        result = await optimizer.optimize(
            base_config=mock_config,
            param_ranges=sample_param_ranges,
            regime="trending",
            data_end=100 * 86400,
            total_days=90,
        )

        # Should have run 10 trials
        assert result.total_trials == 10

    @pytest.mark.asyncio
    async def test_optimize_returns_optimization_result(self, mock_backtest_result, sample_param_ranges, mock_config):
        """optimize() returns OptimizationResult with best_params."""
        from controllers.directional_trading.validation import OptimizationResult, WalkForwardOptimizer

        optimizer = WalkForwardOptimizer(
            storage_path=":memory:",
            n_trials=5,
        )

        # Mock the validator
        mock_validator = MagicMock()

        async def mock_validate(*args, **kwargs):
            from controllers.directional_trading.validation import WalkForwardResult, WindowResult
            windows = [
                WindowResult(
                    window_num=i,
                    train_start=i * 1000,
                    train_end=i * 1000 + 500,
                    test_start=i * 1000 + 500,
                    test_end=i * 1000 + 1000,
                    in_sample_pf=1.5,
                    out_of_sample_pf=1.3,
                    degradation_pct=13.3,
                    passed=True,
                    trade_count=150,
                )
                for i in range(5)
            ]
            return WalkForwardResult(
                windows=windows,
                median_in_sample_pf=1.5,
                median_out_of_sample_pf=1.3,
                median_degradation_pct=13.3,
                pass_rate=1.0,
                overall_passed=True,
            )

        mock_validator.validate = mock_validate
        optimizer._validator = mock_validator

        result = await optimizer.optimize(
            base_config=mock_config,
            param_ranges=sample_param_ranges,
            regime="trending",
            data_end=100 * 86400,
            total_days=90,
        )

        assert isinstance(result, OptimizationResult)
        assert result.best_params is not None
        assert "rsi_low" in result.best_params or len(result.best_params) > 0

    @pytest.mark.asyncio
    async def test_optimize_persists_study_to_sqlite(self, sample_param_ranges, mock_config, tmp_path):
        """optimize() persists study to SQLite for resumability."""
        from controllers.directional_trading.validation import WalkForwardOptimizer

        db_path = tmp_path / "test_study.db"
        optimizer = WalkForwardOptimizer(
            storage_path=str(db_path),
            n_trials=3,
        )

        # Mock the validator
        mock_validator = MagicMock()

        async def mock_validate(*args, **kwargs):
            from controllers.directional_trading.validation import WalkForwardResult, WindowResult
            windows = [
                WindowResult(
                    window_num=i,
                    train_start=i * 1000,
                    train_end=i * 1000 + 500,
                    test_start=i * 1000 + 500,
                    test_end=i * 1000 + 1000,
                    in_sample_pf=1.5,
                    out_of_sample_pf=1.3,
                    degradation_pct=13.3,
                    passed=True,
                    trade_count=150,
                )
                for i in range(5)
            ]
            return WalkForwardResult(
                windows=windows,
                median_in_sample_pf=1.5,
                median_out_of_sample_pf=1.3,
                median_degradation_pct=13.3,
                pass_rate=1.0,
                overall_passed=True,
            )

        mock_validator.validate = mock_validate
        optimizer._validator = mock_validator

        await optimizer.optimize(
            base_config=mock_config,
            param_ranges=sample_param_ranges,
            regime="trending",
            data_end=100 * 86400,
            total_days=90,
        )

        # Check that SQLite database was created
        assert db_path.exists()

    def test_optimizer_uses_tpe_sampler(self):
        """WalkForwardOptimizer uses Optuna TPESampler."""
        from controllers.directional_trading.validation import WalkForwardOptimizer

        optimizer = WalkForwardOptimizer(storage_path=":memory:")
        # The sampler configuration should be TPE with multivariate=True
        assert optimizer._get_sampler() is not None


class TestWFEThreshold:
    """Tests for Walk-Forward Efficiency threshold enforcement (WFO-02)."""

    @pytest.fixture
    def mock_config(self):
        """Create a mock controller config."""
        config = MagicMock()
        config.controller_name = "test_strategy"
        config.model_dump = MagicMock(return_value={
            "rsi_low": 30,
            "rsi_high": 70,
        })
        return config

    @pytest.fixture
    def sample_param_ranges(self) -> Dict[str, Tuple[float, float, float]]:
        """Sample parameter ranges."""
        return {
            "rsi_low": (25.0, 35.0, 1.0),
        }

    def test_optimizer_default_wfe_threshold(self):
        """WalkForwardOptimizer defaults to 50% WFE threshold."""
        from controllers.directional_trading.validation import WalkForwardOptimizer

        optimizer = WalkForwardOptimizer(storage_path=":memory:")
        assert optimizer.wfe_threshold == 0.5

    def test_wfe_calculation(self):
        """WFE calculated as OOS_PF / IS_PF."""
        from controllers.directional_trading.validation import WalkForwardOptimizer

        optimizer = WalkForwardOptimizer(storage_path=":memory:")
        # WFE = 1.2 / 2.0 = 0.6 (60%)
        wfe = optimizer._calculate_wfe(in_sample_pf=2.0, out_of_sample_pf=1.2)
        assert abs(wfe - 0.6) < 0.001

    def test_wfe_handles_zero_is_pf(self):
        """WFE returns 0 when IS PF is zero."""
        from controllers.directional_trading.validation import WalkForwardOptimizer

        optimizer = WalkForwardOptimizer(storage_path=":memory:")
        wfe = optimizer._calculate_wfe(in_sample_pf=0.0, out_of_sample_pf=1.2)
        assert wfe == 0.0

    @pytest.mark.asyncio
    async def test_parameters_with_low_wfe_rejected(self, mock_config, sample_param_ranges):
        """Parameters with WFE < 50% are rejected (WFO-02)."""
        from controllers.directional_trading.validation import WalkForwardOptimizer

        optimizer = WalkForwardOptimizer(
            storage_path=":memory:",
            n_trials=3,
            wfe_threshold=0.5,
        )

        # Mock validator to return low WFE (OOS much worse than IS)
        mock_validator = MagicMock()

        async def mock_validate(*args, **kwargs):
            from controllers.directional_trading.validation import WalkForwardResult, WindowResult

            # IS=2.0, OOS=0.8 -> WFE = 0.4 (40%) -> should reject
            windows = [
                WindowResult(
                    window_num=i,
                    train_start=i * 1000,
                    train_end=i * 1000 + 500,
                    test_start=i * 1000 + 500,
                    test_end=i * 1000 + 1000,
                    in_sample_pf=2.0,
                    out_of_sample_pf=0.8,
                    degradation_pct=60.0,
                    passed=False,
                    trade_count=150,
                )
                for i in range(5)
            ]
            return WalkForwardResult(
                windows=windows,
                median_in_sample_pf=2.0,
                median_out_of_sample_pf=0.8,
                median_degradation_pct=60.0,
                pass_rate=0.0,
                overall_passed=False,
            )

        mock_validator.validate = mock_validate
        optimizer._validator = mock_validator

        result = await optimizer.optimize(
            base_config=mock_config,
            param_ranges=sample_param_ranges,
            regime="trending",
            data_end=100 * 86400,
            total_days=90,
        )

        # All trials should be rejected due to low WFE
        assert result.rejected_trials == result.total_trials

    @pytest.mark.asyncio
    async def test_rejection_log_contains_reason(self, mock_config, sample_param_ranges):
        """rejection_log contains reason for each rejected trial."""
        from controllers.directional_trading.validation import WalkForwardOptimizer

        optimizer = WalkForwardOptimizer(
            storage_path=":memory:",
            n_trials=2,
            wfe_threshold=0.5,
        )

        # Mock validator to return low WFE
        mock_validator = MagicMock()

        async def mock_validate(*args, **kwargs):
            from controllers.directional_trading.validation import WalkForwardResult, WindowResult
            windows = [
                WindowResult(
                    window_num=i,
                    train_start=i * 1000,
                    train_end=i * 1000 + 500,
                    test_start=i * 1000 + 500,
                    test_end=i * 1000 + 1000,
                    in_sample_pf=2.0,
                    out_of_sample_pf=0.8,
                    degradation_pct=60.0,
                    passed=False,
                    trade_count=150,
                )
                for i in range(5)
            ]
            return WalkForwardResult(
                windows=windows,
                median_in_sample_pf=2.0,
                median_out_of_sample_pf=0.8,
                median_degradation_pct=60.0,
                pass_rate=0.0,
                overall_passed=False,
            )

        mock_validator.validate = mock_validate
        optimizer._validator = mock_validator

        result = await optimizer.optimize(
            base_config=mock_config,
            param_ranges=sample_param_ranges,
            regime="trending",
            data_end=100 * 86400,
            total_days=90,
        )

        # Check that rejected trials have rejection reasons
        rejected_trials = [t for t in result.trials if not t.accepted]
        assert len(rejected_trials) > 0
        for trial in rejected_trials:
            assert trial.rejection_reason is not None
            assert "WFE" in trial.rejection_reason or "threshold" in trial.rejection_reason.lower()


class TestTradeCountFilter:
    """Tests for trade count filtering (WFO-03)."""

    @pytest.fixture
    def mock_config(self):
        """Create a mock controller config."""
        config = MagicMock()
        config.controller_name = "test_strategy"
        config.model_dump = MagicMock(return_value={
            "rsi_low": 30,
        })
        return config

    @pytest.fixture
    def sample_param_ranges(self) -> Dict[str, Tuple[float, float, float]]:
        """Sample parameter ranges."""
        return {
            "rsi_low": (25.0, 35.0, 1.0),
        }

    def test_optimizer_default_min_trades(self):
        """WalkForwardOptimizer defaults to 100 minimum trades per window."""
        from controllers.directional_trading.validation import WalkForwardOptimizer

        optimizer = WalkForwardOptimizer(storage_path=":memory:")
        assert optimizer.min_trades == 100

    def test_optimizer_default_min_valid_windows(self):
        """WalkForwardOptimizer defaults to 3 minimum valid windows."""
        from controllers.directional_trading.validation import WalkForwardOptimizer

        optimizer = WalkForwardOptimizer(storage_path=":memory:")
        assert optimizer.min_valid_windows == 3

    @pytest.mark.asyncio
    async def test_windows_with_few_trades_skipped(self, mock_config, sample_param_ranges):
        """Windows with < 100 trades are skipped (WFO-03)."""
        from controllers.directional_trading.validation import WalkForwardOptimizer

        optimizer = WalkForwardOptimizer(
            storage_path=":memory:",
            n_trials=2,
            min_trades=100,
            min_valid_windows=3,
        )

        # Mock validator to return mixed trade counts
        mock_validator = MagicMock()

        async def mock_validate(*args, **kwargs):
            from controllers.directional_trading.validation import WalkForwardResult, WindowResult

            # 2 windows with enough trades, 3 with too few
            windows = [
                WindowResult(
                    window_num=0,
                    train_start=0,
                    train_end=500,
                    test_start=500,
                    test_end=1000,
                    in_sample_pf=1.5,
                    out_of_sample_pf=1.3,
                    degradation_pct=13.3,
                    passed=True,
                    trade_count=150,  # Enough
                ),
                WindowResult(
                    window_num=1,
                    train_start=1000,
                    train_end=1500,
                    test_start=1500,
                    test_end=2000,
                    in_sample_pf=1.5,
                    out_of_sample_pf=1.3,
                    degradation_pct=13.3,
                    passed=True,
                    trade_count=50,  # Too few - skipped
                ),
                WindowResult(
                    window_num=2,
                    train_start=2000,
                    train_end=2500,
                    test_start=2500,
                    test_end=3000,
                    in_sample_pf=1.5,
                    out_of_sample_pf=1.3,
                    degradation_pct=13.3,
                    passed=True,
                    trade_count=80,  # Too few - skipped
                ),
                WindowResult(
                    window_num=3,
                    train_start=3000,
                    train_end=3500,
                    test_start=3500,
                    test_end=4000,
                    in_sample_pf=1.5,
                    out_of_sample_pf=1.3,
                    degradation_pct=13.3,
                    passed=True,
                    trade_count=120,  # Enough
                ),
                WindowResult(
                    window_num=4,
                    train_start=4000,
                    train_end=4500,
                    test_start=4500,
                    test_end=5000,
                    in_sample_pf=1.5,
                    out_of_sample_pf=1.3,
                    degradation_pct=13.3,
                    passed=True,
                    trade_count=30,  # Too few - skipped
                ),
            ]
            return WalkForwardResult(
                windows=windows,
                median_in_sample_pf=1.5,
                median_out_of_sample_pf=1.3,
                median_degradation_pct=13.3,
                pass_rate=1.0,
                overall_passed=True,
            )

        mock_validator.validate = mock_validate
        optimizer._validator = mock_validator

        result = await optimizer.optimize(
            base_config=mock_config,
            param_ranges=sample_param_ranges,
            regime="trending",
            data_end=100 * 86400,
            total_days=90,
        )

        # Only 2 windows have >= 100 trades, so need 3+ -> all rejected
        # Check that trials track valid_windows correctly
        for trial in result.trials:
            assert trial.valid_windows == 2  # Only 2 windows pass trade filter
            assert trial.total_windows == 5

    @pytest.mark.asyncio
    async def test_require_three_valid_windows(self, mock_config, sample_param_ranges):
        """Require 3+ valid windows for parameter acceptance (WFO-03)."""
        from controllers.directional_trading.validation import WalkForwardOptimizer

        optimizer = WalkForwardOptimizer(
            storage_path=":memory:",
            n_trials=2,
            min_trades=100,
            min_valid_windows=3,
        )

        # Mock validator to return only 2 valid windows
        mock_validator = MagicMock()

        async def mock_validate(*args, **kwargs):
            from controllers.directional_trading.validation import WalkForwardResult, WindowResult
            windows = [
                WindowResult(
                    window_num=i,
                    train_start=i * 1000,
                    train_end=i * 1000 + 500,
                    test_start=i * 1000 + 500,
                    test_end=i * 1000 + 1000,
                    in_sample_pf=1.5,
                    out_of_sample_pf=1.3,
                    degradation_pct=13.3,
                    passed=True,
                    trade_count=150 if i < 2 else 50,  # Only first 2 have enough trades
                )
                for i in range(5)
            ]
            return WalkForwardResult(
                windows=windows,
                median_in_sample_pf=1.5,
                median_out_of_sample_pf=1.3,
                median_degradation_pct=13.3,
                pass_rate=1.0,
                overall_passed=True,
            )

        mock_validator.validate = mock_validate
        optimizer._validator = mock_validator

        result = await optimizer.optimize(
            base_config=mock_config,
            param_ranges=sample_param_ranges,
            regime="trending",
            data_end=100 * 86400,
            total_days=90,
        )

        # All trials should be rejected (only 2 valid windows, need 3)
        assert result.rejected_trials == result.total_trials
        for trial in result.trials:
            assert "valid windows" in trial.rejection_reason.lower() or "insufficient" in trial.rejection_reason.lower()


class TestRegimeOptimization:
    """Tests for regime-specific optimization."""

    @pytest.fixture
    def mock_config(self):
        """Create a mock controller config."""
        config = MagicMock()
        config.controller_name = "test_strategy"
        config.model_dump = MagicMock(return_value={
            "rsi_low": 30,
        })
        return config

    @pytest.fixture
    def sample_param_ranges(self) -> Dict[str, Tuple[float, float, float]]:
        """Sample parameter ranges."""
        return {
            "rsi_low": (25.0, 35.0, 1.0),
        }

    @pytest.mark.asyncio
    async def test_separate_studies_per_regime(self, mock_config, sample_param_ranges, tmp_path):
        """Separate Optuna studies for trending vs ranging regimes."""
        from controllers.directional_trading.validation import WalkForwardOptimizer

        db_path = tmp_path / "regime_studies.db"
        optimizer = WalkForwardOptimizer(
            storage_path=str(db_path),
            n_trials=2,
        )

        # Mock the validator
        mock_validator = MagicMock()

        async def mock_validate(*args, **kwargs):
            from controllers.directional_trading.validation import WalkForwardResult, WindowResult
            windows = [
                WindowResult(
                    window_num=i,
                    train_start=i * 1000,
                    train_end=i * 1000 + 500,
                    test_start=i * 1000 + 500,
                    test_end=i * 1000 + 1000,
                    in_sample_pf=1.5,
                    out_of_sample_pf=1.3,
                    degradation_pct=13.3,
                    passed=True,
                    trade_count=150,
                )
                for i in range(5)
            ]
            return WalkForwardResult(
                windows=windows,
                median_in_sample_pf=1.5,
                median_out_of_sample_pf=1.3,
                median_degradation_pct=13.3,
                pass_rate=1.0,
                overall_passed=True,
            )

        mock_validator.validate = mock_validate
        optimizer._validator = mock_validator

        # Run for trending regime
        trending_result = await optimizer.optimize(
            base_config=mock_config,
            param_ranges=sample_param_ranges,
            regime="trending",
            data_end=100 * 86400,
            total_days=90,
        )

        # Run for ranging regime
        ranging_result = await optimizer.optimize(
            base_config=mock_config,
            param_ranges=sample_param_ranges,
            regime="ranging",
            data_end=100 * 86400,
            total_days=90,
        )

        # Study names should be different
        assert trending_result.study_name != ranging_result.study_name
        assert "trending" in trending_result.study_name
        assert "ranging" in ranging_result.study_name

    @pytest.mark.asyncio
    async def test_study_name_format(self, mock_config, sample_param_ranges):
        """Study name format: {controller_name}_{regime}."""
        from controllers.directional_trading.validation import WalkForwardOptimizer

        optimizer = WalkForwardOptimizer(
            storage_path=":memory:",
            n_trials=1,
        )

        # Mock the validator
        mock_validator = MagicMock()

        async def mock_validate(*args, **kwargs):
            from controllers.directional_trading.validation import WalkForwardResult, WindowResult
            windows = [
                WindowResult(
                    window_num=i,
                    train_start=i * 1000,
                    train_end=i * 1000 + 500,
                    test_start=i * 1000 + 500,
                    test_end=i * 1000 + 1000,
                    in_sample_pf=1.5,
                    out_of_sample_pf=1.3,
                    degradation_pct=13.3,
                    passed=True,
                    trade_count=150,
                )
                for i in range(5)
            ]
            return WalkForwardResult(
                windows=windows,
                median_in_sample_pf=1.5,
                median_out_of_sample_pf=1.3,
                median_degradation_pct=13.3,
                pass_rate=1.0,
                overall_passed=True,
            )

        mock_validator.validate = mock_validate
        optimizer._validator = mock_validator

        result = await optimizer.optimize(
            base_config=mock_config,
            param_ranges=sample_param_ranges,
            regime="trending",
            data_end=100 * 86400,
            total_days=90,
        )

        # Check study name format
        assert result.study_name == "test_strategy_trending"


class TestBestParameterSelection:
    """Tests for selecting best parameters."""

    @pytest.fixture
    def mock_config(self):
        """Create a mock controller config."""
        config = MagicMock()
        config.controller_name = "test_strategy"
        config.model_dump = MagicMock(return_value={
            "rsi_low": 30,
        })
        return config

    @pytest.fixture
    def sample_param_ranges(self) -> Dict[str, Tuple[float, float, float]]:
        """Sample parameter ranges."""
        return {
            "rsi_low": (25.0, 35.0, 1.0),
        }

    @pytest.mark.asyncio
    async def test_best_params_by_median_oos_pf(self, mock_config, sample_param_ranges):
        """Best parameters selected by highest median OOS profit factor."""
        from controllers.directional_trading.validation import WalkForwardOptimizer

        optimizer = WalkForwardOptimizer(
            storage_path=":memory:",
            n_trials=5,
        )

        # Track called params to simulate different results
        call_count = [0]

        async def mock_validate(config, *args, **kwargs):
            from controllers.directional_trading.validation import WalkForwardResult, WindowResult
            call_count[0] += 1
            # Vary OOS PF based on call count
            oos_pf = 1.0 + 0.1 * call_count[0]
            windows = [
                WindowResult(
                    window_num=i,
                    train_start=i * 1000,
                    train_end=i * 1000 + 500,
                    test_start=i * 1000 + 500,
                    test_end=i * 1000 + 1000,
                    in_sample_pf=1.5,
                    out_of_sample_pf=oos_pf,
                    degradation_pct=(1.5 - oos_pf) / 1.5 * 100,
                    passed=True,
                    trade_count=150,
                )
                for i in range(5)
            ]
            return WalkForwardResult(
                windows=windows,
                median_in_sample_pf=1.5,
                median_out_of_sample_pf=oos_pf,
                median_degradation_pct=(1.5 - oos_pf) / 1.5 * 100,
                pass_rate=1.0,
                overall_passed=True,
            )

        mock_validator = MagicMock()
        mock_validator.validate = mock_validate
        optimizer._validator = mock_validator

        result = await optimizer.optimize(
            base_config=mock_config,
            param_ranges=sample_param_ranges,
            regime="trending",
            data_end=100 * 86400,
            total_days=90,
        )

        # Best params should have highest OOS PF
        assert result.best_oos_pf > 1.0
        # At least some trials should be accepted
        assert result.accepted_trials > 0
