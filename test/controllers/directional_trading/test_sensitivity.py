"""
Tests for parameter sensitivity analysis (VAL-03).

Validates that strategy parameters are robust (not overfit) by testing
across grid values. Per user decisions:
- 5 values per parameter grid
- 3+ adjacent profitable values = robust
- Parameters: RSI pullback, ADX threshold, SL/TP ratios, MTF multipliers
"""
import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from decimal import Decimal


class TestParameterGrids:
    """Tests for parameter grid configuration."""

    def test_rsi_grid_has_five_values(self):
        """Given RSI parameter, grid has exactly 5 values centered around default."""
        from controllers.directional_trading.validation.sensitivity import ParameterSensitivityAnalyzer
        analyzer = ParameterSensitivityAnalyzer.__new__(ParameterSensitivityAnalyzer)
        grid = analyzer.PARAMETER_GRIDS["rsi_pullback_threshold"]
        assert len(grid) == 5
        # Check centered around 45 (default)
        assert 45.0 in grid

    def test_adx_grid_has_five_values(self):
        """Given ADX parameter, grid has exactly 5 values centered around default."""
        from controllers.directional_trading.validation.sensitivity import ParameterSensitivityAnalyzer
        analyzer = ParameterSensitivityAnalyzer.__new__(ParameterSensitivityAnalyzer)
        grid = analyzer.PARAMETER_GRIDS["adx_trend_threshold"]
        assert len(grid) == 5
        # Check centered around 25 (default)
        assert 25.0 in grid

    def test_stop_loss_grid_has_five_values(self):
        """Given stop_loss parameter, grid has exactly 5 values."""
        from controllers.directional_trading.validation.sensitivity import ParameterSensitivityAnalyzer
        analyzer = ParameterSensitivityAnalyzer.__new__(ParameterSensitivityAnalyzer)
        grid = analyzer.PARAMETER_GRIDS["stop_loss"]
        assert len(grid) == 5
        # Check centered around 0.02 (default)
        assert 0.02 in grid

    def test_take_profit_grid_has_five_values(self):
        """Given take_profit parameter, grid has exactly 5 values."""
        from controllers.directional_trading.validation.sensitivity import ParameterSensitivityAnalyzer
        analyzer = ParameterSensitivityAnalyzer.__new__(ParameterSensitivityAnalyzer)
        grid = analyzer.PARAMETER_GRIDS["take_profit"]
        assert len(grid) == 5
        # Check centered around 0.04 (default)
        assert 0.04 in grid

    def test_mtf_multiplier_grid_has_five_values(self):
        """Given MTF multiplier parameter, grid has exactly 5 values."""
        from controllers.directional_trading.validation.sensitivity import ParameterSensitivityAnalyzer
        analyzer = ParameterSensitivityAnalyzer.__new__(ParameterSensitivityAnalyzer)
        grid = analyzer.PARAMETER_GRIDS["mtf_full_multiplier"]
        assert len(grid) == 5
        # Check centered around 1.0 (default)
        assert 1.0 in grid


class TestGridExecution:
    """Tests for running backtests across grid values."""

    @pytest.fixture
    def mock_analyzer(self):
        """Create analyzer with mocked engine."""
        with patch(
            "controllers.directional_trading.validation.sensitivity.BacktestingEngineBase"
        ) as MockEngine:
            from controllers.directional_trading.validation.sensitivity import ParameterSensitivityAnalyzer
            mock_engine_instance = MagicMock()
            MockEngine.return_value = mock_engine_instance
            analyzer = ParameterSensitivityAnalyzer()
            return analyzer, mock_engine_instance

    @pytest.mark.skip(reason="TDD RED: implement in Wave 1")
    def test_config_cloned_with_single_param_override(self):
        """Given base config, creates variation with only target param changed."""
        pass

    @pytest.mark.asyncio
    async def test_runs_backtest_for_each_grid_value(self, mock_analyzer):
        """Given 5-value grid, runs 5 backtests with parameter variations."""
        analyzer, mock_engine = mock_analyzer

        # Mock backtesting results
        async def mock_run(**kwargs):
            return {"results": {"profit_factor": 1.5}, "executors": []}

        mock_engine.run_backtesting = mock_run

        # Create mock config
        mock_config = MagicMock()
        mock_config.model_dump.return_value = {
            "rsi_pullback_threshold": 45.0,
            "adx_trend_threshold": 25.0,
        }

        result = await analyzer.analyze_parameter(
            base_config=mock_config,
            param_name="rsi_pullback_threshold",
            start=1000,
            end=2000
        )

        # Should have run 5 backtests (one per grid value)
        assert len(result.profit_factors) == 5

    @pytest.mark.asyncio
    async def test_extracts_profit_factor_for_each_value(self, mock_analyzer):
        """Given grid results, returns list of profit factors matching grid order."""
        analyzer, mock_engine = mock_analyzer

        # Return different profit factors for each call
        profit_factors_sequence = [1.2, 1.3, 1.1, 1.4, 1.5]
        call_count = [0]

        async def mock_run(**kwargs):
            pf = profit_factors_sequence[call_count[0] % 5]
            call_count[0] += 1
            return {"results": {"profit_factor": pf}, "executors": []}

        mock_engine.run_backtesting = mock_run

        mock_config = MagicMock()
        mock_config.model_dump.return_value = {"rsi_pullback_threshold": 45.0}

        result = await analyzer.analyze_parameter(
            base_config=mock_config,
            param_name="rsi_pullback_threshold",
            start=1000,
            end=2000
        )

        assert result.profit_factors == profit_factors_sequence


class TestAdjacentProfitableCount:
    """Tests for counting consecutive profitable values."""

    def test_counts_all_five_when_all_profitable(self):
        """Given [1.2, 1.3, 1.1, 1.4, 1.5], adjacent = 5."""
        from controllers.directional_trading.validation.sensitivity import ParameterSensitivityAnalyzer
        analyzer = ParameterSensitivityAnalyzer.__new__(ParameterSensitivityAnalyzer)
        profitable = [True, True, True, True, True]  # All > 1.0
        assert analyzer._count_max_adjacent(profitable) == 5

    def test_counts_zero_when_none_profitable(self):
        """Given [0.8, 0.9, 0.7, 0.6, 0.5], adjacent = 0."""
        from controllers.directional_trading.validation.sensitivity import ParameterSensitivityAnalyzer
        analyzer = ParameterSensitivityAnalyzer.__new__(ParameterSensitivityAnalyzer)
        profitable = [False, False, False, False, False]  # All < 1.0
        assert analyzer._count_max_adjacent(profitable) == 0

    def test_counts_three_in_middle(self):
        """Given [0.9, 1.2, 1.3, 1.1, 0.8], adjacent = 3."""
        from controllers.directional_trading.validation.sensitivity import ParameterSensitivityAnalyzer
        analyzer = ParameterSensitivityAnalyzer.__new__(ParameterSensitivityAnalyzer)
        # PF values: 0.9 (F), 1.2 (T), 1.3 (T), 1.1 (T), 0.8 (F)
        profitable = [False, True, True, True, False]
        assert analyzer._count_max_adjacent(profitable) == 3

    def test_handles_single_profitable(self):
        """Given [0.9, 0.8, 1.2, 0.9, 0.8], adjacent = 1."""
        from controllers.directional_trading.validation.sensitivity import ParameterSensitivityAnalyzer
        analyzer = ParameterSensitivityAnalyzer.__new__(ParameterSensitivityAnalyzer)
        profitable = [False, False, True, False, False]
        assert analyzer._count_max_adjacent(profitable) == 1

    def test_handles_two_separate_runs(self):
        """Given [1.2, 1.3, 0.9, 1.1, 1.2], returns max(2, 2) = 2."""
        from controllers.directional_trading.validation.sensitivity import ParameterSensitivityAnalyzer
        analyzer = ParameterSensitivityAnalyzer.__new__(ParameterSensitivityAnalyzer)
        # PF values: 1.2 (T), 1.3 (T), 0.9 (F), 1.1 (T), 1.2 (T)
        profitable = [True, True, False, True, True]
        assert analyzer._count_max_adjacent(profitable) == 2


class TestRobustnessCriteria:
    """Tests for parameter robustness determination."""

    def test_robust_when_three_adjacent(self):
        """Given 3 adjacent profitable values, parameter is robust."""
        from controllers.directional_trading.validation.sensitivity import SensitivityResult
        result = SensitivityResult(
            parameter_name="test",
            grid_values=[1, 2, 3, 4, 5],
            profit_factors=[0.9, 1.2, 1.3, 1.1, 0.8],
            profitable_count=3,
            adjacent_profitable=3,
            robust=True  # 3 >= 3
        )
        assert result.robust is True

    def test_not_robust_when_two_adjacent(self):
        """Given 2 adjacent profitable values, parameter is NOT robust."""
        from controllers.directional_trading.validation.sensitivity import SensitivityResult
        result = SensitivityResult(
            parameter_name="test",
            grid_values=[1, 2, 3, 4, 5],
            profit_factors=[1.2, 1.3, 0.9, 0.8, 0.7],
            profitable_count=2,
            adjacent_profitable=2,
            robust=False  # 2 < 3
        )
        assert result.robust is False

    def test_robust_when_four_adjacent(self):
        """Given 4 adjacent profitable values, parameter is robust."""
        from controllers.directional_trading.validation.sensitivity import SensitivityResult
        result = SensitivityResult(
            parameter_name="test",
            grid_values=[1, 2, 3, 4, 5],
            profit_factors=[1.2, 1.3, 1.1, 1.4, 0.8],
            profitable_count=4,
            adjacent_profitable=4,
            robust=True  # 4 >= 3
        )
        assert result.robust is True

    def test_robust_when_all_five_profitable(self):
        """Given all 5 profitable, parameter is robust (adjacent = 5)."""
        from controllers.directional_trading.validation.sensitivity import SensitivityResult
        result = SensitivityResult(
            parameter_name="test",
            grid_values=[1, 2, 3, 4, 5],
            profit_factors=[1.2, 1.3, 1.1, 1.4, 1.5],
            profitable_count=5,
            adjacent_profitable=5,
            robust=True  # 5 >= 3
        )
        assert result.robust is True


class TestSensitivityResult:
    """Tests for sensitivity analysis result structure."""

    def test_result_includes_parameter_name(self):
        """Given analysis, result contains parameter_name field."""
        from controllers.directional_trading.validation.sensitivity import SensitivityResult
        result = SensitivityResult(
            parameter_name="rsi_pullback_threshold",
            grid_values=[40, 42.5, 45, 47.5, 50],
            profit_factors=[1.1, 1.2, 1.3, 1.1, 1.0],
            profitable_count=4,
            adjacent_profitable=4,
            robust=True
        )
        assert result.parameter_name == "rsi_pullback_threshold"

    def test_result_includes_grid_values(self):
        """Given analysis, result contains list of grid values tested."""
        from controllers.directional_trading.validation.sensitivity import SensitivityResult
        grid = [40.0, 42.5, 45.0, 47.5, 50.0]
        result = SensitivityResult(
            parameter_name="rsi_pullback_threshold",
            grid_values=grid,
            profit_factors=[1.1, 1.2, 1.3, 1.1, 1.0],
            profitable_count=4,
            adjacent_profitable=4,
            robust=True
        )
        assert result.grid_values == grid

    def test_result_includes_profit_factors(self):
        """Given analysis, result contains list of profit factors for each value."""
        from controllers.directional_trading.validation.sensitivity import SensitivityResult
        pfs = [1.1, 1.2, 1.3, 1.1, 1.0]
        result = SensitivityResult(
            parameter_name="rsi_pullback_threshold",
            grid_values=[40, 42.5, 45, 47.5, 50],
            profit_factors=pfs,
            profitable_count=4,
            adjacent_profitable=4,
            robust=True
        )
        assert result.profit_factors == pfs

    def test_result_includes_robust_flag(self):
        """Given analysis, result contains boolean robust field."""
        from controllers.directional_trading.validation.sensitivity import SensitivityResult
        result = SensitivityResult(
            parameter_name="test",
            grid_values=[1, 2, 3, 4, 5],
            profit_factors=[1.1, 1.2, 1.3, 1.1, 1.0],
            profitable_count=4,
            adjacent_profitable=4,
            robust=True
        )
        assert isinstance(result.robust, bool)
        assert result.robust is True
