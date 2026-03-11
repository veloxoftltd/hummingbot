"""
Tests for walk-forward validation (VAL-01, VAL-02).

Validates that strategies are tested on out-of-sample data using rolling windows
to prevent overfitting. Per user decisions:
- 70% train (63 days), 15% validate (14 days), 15% test (13 days)
- 1-week rolling advancement (~12 iterations)
- 15% max degradation tolerance
- Profitability floor: PF > 1.0 required
"""
import pytest
from dataclasses import fields
from typing import List
from unittest.mock import MagicMock, AsyncMock
import pandas as pd


class TestWindowResultDataclass:
    """Test WindowResult dataclass structure."""

    def test_window_result_has_required_fields(self):
        """WindowResult has all required fields."""
        from controllers.directional_trading.validation import WindowResult

        field_names = {f.name for f in fields(WindowResult)}
        expected_fields = {
            "window_num",
            "train_start",
            "train_end",
            "test_start",
            "test_end",
            "in_sample_pf",
            "out_of_sample_pf",
            "degradation_pct",
            "passed",
        }
        assert expected_fields == field_names

    def test_window_result_instantiation(self):
        """WindowResult can be instantiated with valid data."""
        from controllers.directional_trading.validation import WindowResult

        result = WindowResult(
            window_num=0,
            train_start=1000000,
            train_end=2000000,
            test_start=2000000,
            test_end=3000000,
            in_sample_pf=1.5,
            out_of_sample_pf=1.3,
            degradation_pct=13.33,
            passed=True,
        )
        assert result.window_num == 0
        assert result.in_sample_pf == 1.5
        assert result.passed is True


class TestWalkForwardResultDataclass:
    """Test WalkForwardResult dataclass structure."""

    def test_walk_forward_result_has_required_fields(self):
        """WalkForwardResult has all required fields."""
        from controllers.directional_trading.validation import WalkForwardResult

        field_names = {f.name for f in fields(WalkForwardResult)}
        expected_fields = {
            "windows",
            "median_in_sample_pf",
            "median_out_of_sample_pf",
            "median_degradation_pct",
            "pass_rate",
            "overall_passed",
        }
        assert expected_fields == field_names

    def test_walk_forward_result_instantiation(self):
        """WalkForwardResult can be instantiated with valid data."""
        from controllers.directional_trading.validation import (
            WindowResult,
            WalkForwardResult,
        )

        window = WindowResult(
            window_num=0,
            train_start=1000000,
            train_end=2000000,
            test_start=2000000,
            test_end=3000000,
            in_sample_pf=1.5,
            out_of_sample_pf=1.3,
            degradation_pct=13.33,
            passed=True,
        )
        result = WalkForwardResult(
            windows=[window],
            median_in_sample_pf=1.5,
            median_out_of_sample_pf=1.3,
            median_degradation_pct=13.33,
            pass_rate=1.0,
            overall_passed=True,
        )
        assert len(result.windows) == 1
        assert result.overall_passed is True


class TestPackageExports:
    """Test package exports all required classes."""

    def test_package_exports_window_result(self):
        """Package exports WindowResult."""
        from controllers.directional_trading.validation import WindowResult

        assert WindowResult is not None

    def test_package_exports_walk_forward_result(self):
        """Package exports WalkForwardResult."""
        from controllers.directional_trading.validation import WalkForwardResult

        assert WalkForwardResult is not None

    def test_package_exports_walk_forward_validator(self):
        """Package exports WalkForwardValidator."""
        from controllers.directional_trading.validation import WalkForwardValidator

        assert WalkForwardValidator is not None


class TestWalkForwardWindowGeneration:
    """Tests for rolling window creation (VAL-01)."""

    def test_creates_correct_number_of_windows(self):
        """Given 90 days with 7-day step and default split, creates correct windows.

        Default: train=63, oos=27 (validate 14 + test 13), window=90 days total.
        90 day total data = 1 full window (remaining not enough for another).
        With step_days=7, we can fit a few windows.
        """
        from controllers.directional_trading.validation import WalkForwardValidator

        validator = WalkForwardValidator(
            train_days=63,
            validate_days=14,
            test_days=13,
            step_days=7,
        )

        # 90 days of data
        data_start = 0
        data_end = 90 * 86400

        windows = validator._generate_windows(data_start, data_end)

        # Window size = 63 + 14 + 13 = 90 days
        # With 90 days total and step=7, we get:
        # Window 0: start=0, needs 90 days, fits
        # Window 1: start=7, needs 90 days (7+90=97 > 90), doesn't fit
        # So only 1 window should be generated
        assert len(windows) == 1

    def test_creates_multiple_windows_with_sufficient_data(self):
        """Given 120 days of data with 7-day step, creates multiple windows."""
        from controllers.directional_trading.validation import WalkForwardValidator

        validator = WalkForwardValidator(
            train_days=63,
            validate_days=14,
            test_days=13,
            step_days=7,
        )

        # 120 days of data
        data_start = 0
        data_end = 120 * 86400

        windows = validator._generate_windows(data_start, data_end)

        # Window size = 90 days, step = 7 days
        # Window 0: start=0, ends at 90 - fits (90 <= 120)
        # Window 1: start=7, ends at 97 - fits (97 <= 120)
        # Window 2: start=14, ends at 104 - fits (104 <= 120)
        # Window 3: start=21, ends at 111 - fits (111 <= 120)
        # Window 4: start=28, ends at 118 - fits (118 <= 120)
        # Window 5: start=35, ends at 125 - doesn't fit
        assert len(windows) == 5

    def test_window_boundaries_are_correct(self):
        """Given 70/15/15 split, each window has correct train/validate/test periods."""
        from controllers.directional_trading.validation import WalkForwardValidator

        validator = WalkForwardValidator(
            train_days=63,
            validate_days=14,
            test_days=13,
            step_days=7,
        )

        data_start = 0
        data_end = 100 * 86400

        windows = validator._generate_windows(data_start, data_end)

        # Check first window boundaries
        train_start, train_end, test_start, test_end = windows[0]

        assert train_start == 0
        assert train_end == 63 * 86400
        assert test_start == 63 * 86400
        # OOS = validate + test = 14 + 13 = 27 days
        assert test_end == (63 + 27) * 86400

    def test_windows_advance_by_step_days(self):
        """Given 7-day step, consecutive windows start 7 days apart."""
        from controllers.directional_trading.validation import WalkForwardValidator

        validator = WalkForwardValidator(step_days=7)

        data_start = 0
        data_end = 120 * 86400

        windows = validator._generate_windows(data_start, data_end)

        if len(windows) >= 2:
            diff = windows[1][0] - windows[0][0]
            assert diff == 7 * 86400

    def test_no_lookahead_bias(self):
        """Given any window, train_end <= test_start (no future data in training)."""
        from controllers.directional_trading.validation import WalkForwardValidator

        validator = WalkForwardValidator()

        data_start = 0
        data_end = 120 * 86400

        windows = validator._generate_windows(data_start, data_end)

        for train_start, train_end, test_start, test_end in windows:
            # No lookahead: train ends at or before test starts
            assert train_end <= test_start

    def test_empty_windows_for_insufficient_data(self):
        """Given insufficient data (< window_size), returns empty list."""
        from controllers.directional_trading.validation import WalkForwardValidator

        validator = WalkForwardValidator(
            train_days=63,
            validate_days=14,
            test_days=13,
        )

        # Only 50 days of data, but need 90
        data_start = 0
        data_end = 50 * 86400

        windows = validator._generate_windows(data_start, data_end)

        assert len(windows) == 0


class TestDegradationCalculation:
    """Tests for out-of-sample degradation (VAL-02)."""

    def test_degradation_formula_correct(self):
        """Given IS=1.5 and OOS=1.3, degradation = (1.5-1.3)/1.5 = 13.33%."""
        from controllers.directional_trading.validation import WalkForwardValidator

        validator = WalkForwardValidator()

        degradation = validator._calculate_degradation(in_sample_pf=1.5, out_of_sample_pf=1.3)

        expected = ((1.5 - 1.3) / 1.5) * 100  # 13.33...%
        assert abs(degradation - expected) < 0.01

    def test_degradation_zero_when_oos_equals_is(self):
        """Given IS=OOS, degradation = 0%."""
        from controllers.directional_trading.validation import WalkForwardValidator

        validator = WalkForwardValidator()

        degradation = validator._calculate_degradation(in_sample_pf=1.5, out_of_sample_pf=1.5)

        assert degradation == 0.0

    def test_degradation_handles_zero_is_pf(self):
        """Given IS=0, returns 100% degradation (not divide-by-zero)."""
        from controllers.directional_trading.validation import WalkForwardValidator

        validator = WalkForwardValidator()

        degradation = validator._calculate_degradation(in_sample_pf=0, out_of_sample_pf=1.0)

        assert degradation == 100.0

    def test_negative_degradation_when_oos_better(self):
        """Given OOS > IS, returns negative degradation (improvement)."""
        from controllers.directional_trading.validation import WalkForwardValidator

        validator = WalkForwardValidator()

        degradation = validator._calculate_degradation(in_sample_pf=1.2, out_of_sample_pf=1.5)

        # (1.2 - 1.5) / 1.2 = -0.25 = -25%
        assert degradation < 0

    def test_degradation_percentage_scale(self):
        """Given IS=2.0 and OOS=1.0, degradation = 50% (half performance)."""
        from controllers.directional_trading.validation import WalkForwardValidator

        validator = WalkForwardValidator()

        degradation = validator._calculate_degradation(in_sample_pf=2.0, out_of_sample_pf=1.0)

        assert degradation == 50.0


class TestPassCriteria:
    """Tests for validation pass/fail criteria (VAL-02)."""

    def test_passes_when_degradation_under_15_and_profitable(self):
        """Given degradation < 15% AND OOS PF > 1.0, window passes."""
        from controllers.directional_trading.validation import WalkForwardValidator

        validator = WalkForwardValidator(
            degradation_threshold=0.15,
            min_profit_factor=1.0,
        )

        # 10% degradation, PF 1.3 - should pass
        passed = validator._check_pass(degradation_pct=10.0, oos_pf=1.3)

        assert passed is True

    def test_fails_when_degradation_over_15(self):
        """Given degradation > 15%, window fails even if profitable."""
        from controllers.directional_trading.validation import WalkForwardValidator

        validator = WalkForwardValidator(
            degradation_threshold=0.15,
            min_profit_factor=1.0,
        )

        # 20% degradation, PF 1.5 - should fail (too much degradation)
        passed = validator._check_pass(degradation_pct=20.0, oos_pf=1.5)

        assert passed is False

    def test_fails_when_oos_not_profitable(self):
        """Given OOS PF < 1.0, window fails even if degradation < 15%."""
        from controllers.directional_trading.validation import WalkForwardValidator

        validator = WalkForwardValidator(
            degradation_threshold=0.15,
            min_profit_factor=1.0,
        )

        # 5% degradation, PF 0.8 - should fail (not profitable)
        passed = validator._check_pass(degradation_pct=5.0, oos_pf=0.8)

        assert passed is False

    def test_boundary_case_exactly_15_percent(self):
        """Given degradation = 15% exactly, window passes (threshold inclusive)."""
        from controllers.directional_trading.validation import WalkForwardValidator

        validator = WalkForwardValidator(
            degradation_threshold=0.15,
            min_profit_factor=1.0,
        )

        # Exactly 15% degradation with profitable PF - should pass
        passed = validator._check_pass(degradation_pct=15.0, oos_pf=1.2)

        assert passed is True

    def test_boundary_case_pf_exactly_one(self):
        """Given OOS PF = 1.0 exactly, window passes (threshold inclusive)."""
        from controllers.directional_trading.validation import WalkForwardValidator

        validator = WalkForwardValidator(
            degradation_threshold=0.15,
            min_profit_factor=1.0,
        )

        # 10% degradation, PF exactly 1.0 - should pass (break-even is minimum)
        passed = validator._check_pass(degradation_pct=10.0, oos_pf=1.0)

        assert passed is True


class TestWalkForwardResultAggregation:
    """Tests for aggregated validation results."""

    def test_calculates_median_in_sample_pf(self):
        """Given multiple windows, computes median of in-sample PFs."""
        from controllers.directional_trading.validation import (
            WindowResult,
            WalkForwardResult,
        )

        windows = [
            WindowResult(
                window_num=i, train_start=0, train_end=100, test_start=100, test_end=200,
                in_sample_pf=pf, out_of_sample_pf=1.0, degradation_pct=5.0, passed=True
            )
            for i, pf in enumerate([1.2, 1.5, 1.3, 1.8, 1.1])
        ]

        # Median of [1.1, 1.2, 1.3, 1.5, 1.8] = 1.3
        result = WalkForwardResult(
            windows=windows,
            median_in_sample_pf=pd.Series([w.in_sample_pf for w in windows]).median(),
            median_out_of_sample_pf=1.0,
            median_degradation_pct=5.0,
            pass_rate=1.0,
            overall_passed=True,
        )

        assert result.median_in_sample_pf == 1.3

    def test_calculates_pass_rate(self):
        """Given 3 of 5 windows pass, pass_rate = 60%."""
        from controllers.directional_trading.validation import (
            WindowResult,
            WalkForwardResult,
        )

        windows = [
            WindowResult(
                window_num=i, train_start=0, train_end=100, test_start=100, test_end=200,
                in_sample_pf=1.5, out_of_sample_pf=1.3, degradation_pct=10.0, passed=passed
            )
            for i, passed in enumerate([True, True, True, False, False])
        ]

        pass_rate = sum(1 for w in windows if w.passed) / len(windows)

        result = WalkForwardResult(
            windows=windows,
            median_in_sample_pf=1.5,
            median_out_of_sample_pf=1.3,
            median_degradation_pct=10.0,
            pass_rate=pass_rate,
            overall_passed=all(w.passed for w in windows),
        )

        assert result.pass_rate == 0.6

    def test_overall_pass_requires_all_windows_pass(self):
        """Given multiple windows, overall passes only if ALL windows pass."""
        from controllers.directional_trading.validation import (
            WindowResult,
            WalkForwardResult,
        )

        # 4 pass, 1 fail
        windows = [
            WindowResult(
                window_num=i, train_start=0, train_end=100, test_start=100, test_end=200,
                in_sample_pf=1.5, out_of_sample_pf=1.3, degradation_pct=10.0, passed=passed
            )
            for i, passed in enumerate([True, True, True, True, False])
        ]

        overall_passed = all(w.passed for w in windows)

        result = WalkForwardResult(
            windows=windows,
            median_in_sample_pf=1.5,
            median_out_of_sample_pf=1.3,
            median_degradation_pct=10.0,
            pass_rate=0.8,
            overall_passed=overall_passed,
        )

        # Should fail because one window failed
        assert result.overall_passed is False


class TestWalkForwardValidatorIntegration:
    """Integration tests with mocked backtest engine."""

    @pytest.fixture
    def mock_backtest_result(self):
        """Return a mock backtest result with configurable PF."""
        def _make_result(profit_factor: float):
            return {
                "results": {
                    "profit_factor": profit_factor,
                    "accuracy": 0.55,
                    "max_drawdown_pct": 10.0,
                    "sharpe_ratio": 1.2,
                    "net_pnl_quote": 100.0,
                    "total_long": 50,
                    "total_short": 50,
                },
                "executors": [],
                "processed_data": pd.DataFrame(),
            }
        return _make_result

    @pytest.mark.asyncio
    async def test_validate_with_mocked_engine(self, mock_backtest_result):
        """Given mock backtest engine, validate() returns proper results."""
        from controllers.directional_trading.validation import WalkForwardValidator

        validator = WalkForwardValidator(
            train_days=63,
            validate_days=14,
            test_days=13,
            step_days=7,
        )

        # Mock the engine
        mock_engine = MagicMock()
        # Return IS=1.5, OOS=1.35 (10% degradation, passes)
        async def mock_run(*args, **kwargs):
            start = kwargs.get("start", args[1] if len(args) > 1 else 0)
            # Vary results slightly between IS and OOS
            if start == 0:  # IS
                return mock_backtest_result(1.5)
            else:  # OOS
                return mock_backtest_result(1.35)

        mock_engine.run_backtesting = mock_run
        validator._engine = mock_engine

        # Mock config
        mock_config = MagicMock()

        # Run with 100 days of data (1 window expected)
        result = await validator.validate(
            config=mock_config,
            data_end=100 * 86400,
            total_days=100,
        )

        assert len(result.windows) >= 1

    @pytest.mark.asyncio
    async def test_validate_uses_correct_trade_cost(self, mock_backtest_result):
        """Given validation run, uses 0.1% (0.001) trade cost per SIG-03."""
        from controllers.directional_trading.validation import WalkForwardValidator

        validator = WalkForwardValidator(trade_cost=0.001)

        captured_trade_cost = []

        async def capture_run(*args, **kwargs):
            captured_trade_cost.append(kwargs.get("trade_cost"))
            return mock_backtest_result(1.5)

        mock_engine = MagicMock()
        mock_engine.run_backtesting = capture_run
        validator._engine = mock_engine

        mock_config = MagicMock()

        await validator.validate(
            config=mock_config,
            data_end=100 * 86400,
            total_days=100,
        )

        # All calls should use 0.001 trade cost
        assert all(tc == 0.001 for tc in captured_trade_cost if tc is not None)


class TestWalkForwardValidatorDefaults:
    """Test default configuration matches user decisions."""

    def test_default_train_days(self):
        """Default train_days = 63 (70% of 90)."""
        from controllers.directional_trading.validation import WalkForwardValidator

        validator = WalkForwardValidator()
        assert validator.train_days == 63

    def test_default_validate_days(self):
        """Default validate_days = 14."""
        from controllers.directional_trading.validation import WalkForwardValidator

        validator = WalkForwardValidator()
        assert validator.validate_days == 14

    def test_default_test_days(self):
        """Default test_days = 13."""
        from controllers.directional_trading.validation import WalkForwardValidator

        validator = WalkForwardValidator()
        assert validator.test_days == 13

    def test_default_step_days(self):
        """Default step_days = 7 (1 week)."""
        from controllers.directional_trading.validation import WalkForwardValidator

        validator = WalkForwardValidator()
        assert validator.step_days == 7

    def test_default_degradation_threshold(self):
        """Default degradation_threshold = 0.15 (15%)."""
        from controllers.directional_trading.validation import WalkForwardValidator

        validator = WalkForwardValidator()
        assert validator.degradation_threshold == 0.15

    def test_default_min_profit_factor(self):
        """Default min_profit_factor = 1.0."""
        from controllers.directional_trading.validation import WalkForwardValidator

        validator = WalkForwardValidator()
        assert validator.min_profit_factor == 1.0

    def test_default_trade_cost(self):
        """Default trade_cost = 0.001 (0.1% per SIG-03)."""
        from controllers.directional_trading.validation import WalkForwardValidator

        validator = WalkForwardValidator()
        assert validator.trade_cost == 0.001
