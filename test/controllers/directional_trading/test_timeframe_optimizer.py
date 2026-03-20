"""
Tests for TimeframeOptimizer (TF-01, TF-02, TF-03).

Validates per-pair timeframe optimization with overfitting prevention:
- Iterates 5m, 15m, 1h timeframes for each trading pair
- Selects highest Sharpe ratio among WFE >50% and Sharpe >1.0 candidates
- BTC-USDT requires additional PF >1.5 gate
"""
from dataclasses import fields
from unittest.mock import AsyncMock, MagicMock

import pytest


class TestTimeframeResultDataclass:
    """Test TimeframeResult dataclass structure."""

    def test_timeframe_result_has_required_fields(self):
        """TimeframeResult has all required fields."""
        from controllers.directional_trading.validation import TimeframeResult

        field_names = {f.name for f in fields(TimeframeResult)}
        expected_fields = {
            "pair",
            "interval",
            "sharpe_ratio",
            "wfe",
            "profit_factor",
            "max_drawdown_pct",
            "trade_count",
            "passed",
        }
        assert expected_fields == field_names

    def test_timeframe_result_instantiation(self):
        """TimeframeResult can be instantiated with valid data."""
        from controllers.directional_trading.validation import TimeframeResult

        result = TimeframeResult(
            pair="LINK-USDT",
            interval="15m",
            sharpe_ratio=1.5,
            wfe=0.65,
            profit_factor=1.8,
            max_drawdown_pct=12.5,
            trade_count=150,
            passed=True,
        )
        assert result.pair == "LINK-USDT"
        assert result.interval == "15m"
        assert result.sharpe_ratio == 1.5
        assert result.passed is True


class TestPairOptimizationResultDataclass:
    """Test PairOptimizationResult dataclass structure."""

    def test_pair_optimization_result_has_required_fields(self):
        """PairOptimizationResult has all required fields."""
        from controllers.directional_trading.validation import PairOptimizationResult

        field_names = {f.name for f in fields(PairOptimizationResult)}
        expected_fields = {
            "pair",
            "optimal_interval",
            "all_results",
            "included_in_config",
        }
        assert expected_fields == field_names

    def test_pair_optimization_result_instantiation(self):
        """PairOptimizationResult can be instantiated with valid data."""
        from controllers.directional_trading.validation import PairOptimizationResult, TimeframeResult

        tf_result = TimeframeResult(
            pair="LINK-USDT",
            interval="15m",
            sharpe_ratio=1.5,
            wfe=0.65,
            profit_factor=1.8,
            max_drawdown_pct=12.5,
            trade_count=150,
            passed=True,
        )
        result = PairOptimizationResult(
            pair="LINK-USDT",
            optimal_interval="15m",
            all_results=[tf_result],
            included_in_config=True,
        )
        assert result.pair == "LINK-USDT"
        assert result.optimal_interval == "15m"
        assert result.included_in_config is True


class TestTimeframeOptimizerConstants:
    """Test TimeframeOptimizer constants."""

    def test_timeframes_constant(self):
        """TIMEFRAMES constant equals expected values."""
        from controllers.directional_trading.validation import TIMEFRAMES

        assert TIMEFRAMES == ["5m", "15m", "1h"]

    def test_pairs_constant(self):
        """PAIRS constant contains expected trading pairs."""
        from controllers.directional_trading.validation import PAIRS

        expected = ["LINK-USDT", "ADA-USDT", "DOT-USDT", "XRP-USDT", "DOGE-USDT", "BTC-USDT"]
        assert PAIRS == expected


class TestTimeframeOptimizerIteration:
    """Tests for timeframe iteration (TF-01)."""

    @pytest.fixture
    def mock_wf_result(self):
        """Create a mock WalkForwardResult with configurable metrics."""
        def _make_result(
            median_sharpe_ratio: float = 1.2,
            median_in_sample_pf: float = 1.5,
            median_out_of_sample_pf: float = 1.2,
            median_degradation_pct: float = 10.0,
            pass_rate: float = 0.8,
            overall_passed: bool = True,
            trade_count: int = 150,
        ):
            from controllers.directional_trading.validation import WalkForwardResult, WindowResult

            window = WindowResult(
                window_num=0,
                train_start=0,
                train_end=63 * 86400,
                test_start=63 * 86400,
                test_end=90 * 86400,
                in_sample_pf=median_in_sample_pf,
                out_of_sample_pf=median_out_of_sample_pf,
                degradation_pct=median_degradation_pct,
                passed=overall_passed,
                trade_count=trade_count,
                sharpe_ratio=median_sharpe_ratio,
            )
            return WalkForwardResult(
                windows=[window],
                median_in_sample_pf=median_in_sample_pf,
                median_out_of_sample_pf=median_out_of_sample_pf,
                median_degradation_pct=median_degradation_pct,
                pass_rate=pass_rate,
                overall_passed=overall_passed,
                median_sharpe_ratio=median_sharpe_ratio,
            )
        return _make_result

    @pytest.fixture
    def mock_validator(self, mock_wf_result):
        """Create a mock WalkForwardValidator."""
        validator = MagicMock()
        validator.validate = AsyncMock(return_value=mock_wf_result())
        return validator

    @pytest.fixture
    def mock_config(self):
        """Create a mock controller config."""
        config = MagicMock()
        config.model_dump = MagicMock(return_value={
            "controller_name": "regime_flex_v1",
            "connector_name": "binance_perpetual",
            "trading_pair": "LINK-USDT",
            "interval": "5m",
            "candles_trading_pair": "LINK-USDT",
        })
        return config

    @pytest.mark.asyncio
    async def test_iterates_all_timeframes(self, mock_validator, mock_config, mock_wf_result):
        """TimeframeOptimizer.optimize_pair() calls validator for '5m', '15m', '1h'."""
        from controllers.directional_trading.validation import TimeframeOptimizer

        # Track which intervals were called
        captured_intervals = []

        async def capture_validate(config, data_end, total_days):
            captured_intervals.append(config.interval)
            return mock_wf_result()

        mock_validator.validate = AsyncMock(side_effect=capture_validate)

        optimizer = TimeframeOptimizer(validator=mock_validator)
        await optimizer.optimize_pair(
            base_config=mock_config,
            pair="LINK-USDT",
            data_end=100 * 86400,
            total_days=90,
        )

        assert captured_intervals == ["5m", "15m", "1h"]

    @pytest.mark.asyncio
    async def test_creates_config_variants(self, mock_validator, mock_config, mock_wf_result):
        """Each timeframe call uses config with correct interval value."""
        from controllers.directional_trading.validation import TimeframeOptimizer

        captured_configs = []

        async def capture_validate(config, data_end, total_days):
            captured_configs.append(config)
            return mock_wf_result()

        mock_validator.validate = AsyncMock(side_effect=capture_validate)

        optimizer = TimeframeOptimizer(validator=mock_validator)
        await optimizer.optimize_pair(
            base_config=mock_config,
            pair="LINK-USDT",
            data_end=100 * 86400,
            total_days=90,
        )

        # Verify each config has correct interval
        assert len(captured_configs) == 3
        intervals = [c.interval for c in captured_configs]
        assert intervals == ["5m", "15m", "1h"]


class TestTimeframeOptimizerSelection:
    """Tests for Sharpe-based selection with WFE filter (TF-02)."""

    @pytest.fixture
    def mock_config(self):
        """Create a mock controller config."""
        config = MagicMock()
        config.model_dump = MagicMock(return_value={
            "controller_name": "regime_flex_v1",
            "connector_name": "binance_perpetual",
            "trading_pair": "LINK-USDT",
            "interval": "5m",
            "candles_trading_pair": "LINK-USDT",
        })
        return config

    def _make_wf_result(
        self,
        median_sharpe_ratio: float,
        median_in_sample_pf: float,
        median_out_of_sample_pf: float,
        trade_count: int = 150,
    ):
        """Helper to create WalkForwardResult with given metrics."""
        from controllers.directional_trading.validation import WalkForwardResult, WindowResult

        median_degradation_pct = 10.0
        window = WindowResult(
            window_num=0,
            train_start=0,
            train_end=63 * 86400,
            test_start=63 * 86400,
            test_end=90 * 86400,
            in_sample_pf=median_in_sample_pf,
            out_of_sample_pf=median_out_of_sample_pf,
            degradation_pct=median_degradation_pct,
            passed=True,
            trade_count=trade_count,
            sharpe_ratio=median_sharpe_ratio,
        )
        return WalkForwardResult(
            windows=[window],
            median_in_sample_pf=median_in_sample_pf,
            median_out_of_sample_pf=median_out_of_sample_pf,
            median_degradation_pct=median_degradation_pct,
            pass_rate=1.0,
            overall_passed=True,
            median_sharpe_ratio=median_sharpe_ratio,
        )

    @pytest.mark.asyncio
    async def test_selects_by_sharpe(self, mock_config):
        """Given 3 results with different Sharpe, selects highest among passing."""
        from controllers.directional_trading.validation import TimeframeOptimizer

        mock_validator = MagicMock()

        # 5m: Sharpe 1.2, WFE 0.6 (passes)
        # 15m: Sharpe 1.8, WFE 0.7 (passes, highest Sharpe)
        # 1h: Sharpe 1.5, WFE 0.65 (passes)
        results = [
            self._make_wf_result(1.2, 1.5, 0.9),  # WFE = 0.9/1.5 = 0.6
            self._make_wf_result(1.8, 1.4, 0.98),  # WFE = 0.98/1.4 = 0.7
            self._make_wf_result(1.5, 1.5, 0.975),  # WFE = 0.975/1.5 = 0.65
        ]
        call_count = [0]

        async def mock_validate(config, data_end, total_days):
            result = results[call_count[0]]
            call_count[0] += 1
            return result

        mock_validator.validate = AsyncMock(side_effect=mock_validate)

        optimizer = TimeframeOptimizer(validator=mock_validator)
        result = await optimizer.optimize_pair(
            base_config=mock_config,
            pair="LINK-USDT",
            data_end=100 * 86400,
            total_days=90,
        )

        # Should select 15m (Sharpe 1.8)
        assert result.optimal_interval == "15m"
        assert result.included_in_config is True

    @pytest.mark.asyncio
    async def test_filters_by_wfe(self, mock_config):
        """Given WFE=0.4, 0.6, 0.7, excludes WFE=0.4 from selection."""
        from controllers.directional_trading.validation import TimeframeOptimizer

        mock_validator = MagicMock()

        # 5m: Sharpe 1.9, WFE 0.4 (FAILS - WFE too low, despite high Sharpe)
        # 15m: Sharpe 1.3, WFE 0.6 (passes)
        # 1h: Sharpe 1.2, WFE 0.7 (passes)
        results = [
            self._make_wf_result(1.9, 2.5, 1.0),  # WFE = 1.0/2.5 = 0.4
            self._make_wf_result(1.3, 1.5, 0.9),  # WFE = 0.9/1.5 = 0.6
            self._make_wf_result(1.2, 1.4, 0.98),  # WFE = 0.98/1.4 = 0.7
        ]
        call_count = [0]

        async def mock_validate(config, data_end, total_days):
            result = results[call_count[0]]
            call_count[0] += 1
            return result

        mock_validator.validate = AsyncMock(side_effect=mock_validate)

        optimizer = TimeframeOptimizer(validator=mock_validator)
        result = await optimizer.optimize_pair(
            base_config=mock_config,
            pair="LINK-USDT",
            data_end=100 * 86400,
            total_days=90,
        )

        # Should select 15m (Sharpe 1.3), NOT 5m (despite Sharpe 1.9) due to WFE filter
        assert result.optimal_interval == "15m"

    @pytest.mark.asyncio
    async def test_filters_by_sharpe(self, mock_config):
        """Given Sharpe=0.8, 1.2, 1.5, excludes Sharpe=0.8 from selection."""
        from controllers.directional_trading.validation import TimeframeOptimizer

        mock_validator = MagicMock()

        # 5m: Sharpe 0.8, WFE 0.8 (FAILS - Sharpe too low)
        # 15m: Sharpe 1.2, WFE 0.6 (passes)
        # 1h: Sharpe 1.5, WFE 0.55 (passes, highest among valid)
        results = [
            self._make_wf_result(0.8, 1.25, 1.0),  # WFE = 1.0/1.25 = 0.8
            self._make_wf_result(1.2, 1.5, 0.9),  # WFE = 0.9/1.5 = 0.6
            self._make_wf_result(1.5, 1.8, 1.0),  # WFE = 1.0/1.8 ~= 0.55
        ]
        call_count = [0]

        async def mock_validate(config, data_end, total_days):
            result = results[call_count[0]]
            call_count[0] += 1
            return result

        mock_validator.validate = AsyncMock(side_effect=mock_validate)

        optimizer = TimeframeOptimizer(validator=mock_validator)
        result = await optimizer.optimize_pair(
            base_config=mock_config,
            pair="LINK-USDT",
            data_end=100 * 86400,
            total_days=90,
        )

        # Should select 1h (Sharpe 1.5), NOT 5m (Sharpe 0.8 fails threshold)
        assert result.optimal_interval == "1h"

    @pytest.mark.asyncio
    async def test_sharpe_from_median_sharpe_ratio(self, mock_config):
        """Verify sharpe_ratio comes from WalkForwardResult.median_sharpe_ratio, not profit_factor."""
        from controllers.directional_trading.validation import TimeframeOptimizer

        mock_validator = MagicMock()

        # Create result where profit_factor != sharpe_ratio
        # median_sharpe_ratio=1.5, profit_factor (median_out_of_sample_pf)=2.0
        result = self._make_wf_result(
            median_sharpe_ratio=1.5,
            median_in_sample_pf=2.5,
            median_out_of_sample_pf=2.0,  # This is profit_factor
        )

        async def mock_validate(config, data_end, total_days):
            return result

        mock_validator.validate = AsyncMock(side_effect=mock_validate)

        optimizer = TimeframeOptimizer(validator=mock_validator)
        opt_result = await optimizer.optimize_pair(
            base_config=mock_config,
            pair="LINK-USDT",
            data_end=100 * 86400,
            total_days=90,
        )

        # Verify TimeframeResult.sharpe_ratio = 1.5 (from median_sharpe_ratio)
        # NOT 2.0 (from profit_factor)
        tf_result = opt_result.all_results[0]
        assert tf_result.sharpe_ratio == 1.5
        assert tf_result.profit_factor == 2.0  # This should be different


class TestBTCInclusionCriteria:
    """Tests for BTC-USDT special criteria (TF-03)."""

    @pytest.fixture
    def mock_config(self):
        """Create a mock controller config."""
        config = MagicMock()
        config.model_dump = MagicMock(return_value={
            "controller_name": "regime_flex_v1",
            "connector_name": "binance_perpetual",
            "trading_pair": "BTC-USDT",
            "interval": "5m",
            "candles_trading_pair": "BTC-USDT",
        })
        return config

    def _make_wf_result(
        self,
        median_sharpe_ratio: float,
        median_in_sample_pf: float,
        median_out_of_sample_pf: float,
        trade_count: int = 150,
    ):
        """Helper to create WalkForwardResult with given metrics."""
        from controllers.directional_trading.validation import WalkForwardResult, WindowResult

        median_degradation_pct = 10.0
        window = WindowResult(
            window_num=0,
            train_start=0,
            train_end=63 * 86400,
            test_start=63 * 86400,
            test_end=90 * 86400,
            in_sample_pf=median_in_sample_pf,
            out_of_sample_pf=median_out_of_sample_pf,
            degradation_pct=median_degradation_pct,
            passed=True,
            trade_count=trade_count,
            sharpe_ratio=median_sharpe_ratio,
        )
        return WalkForwardResult(
            windows=[window],
            median_in_sample_pf=median_in_sample_pf,
            median_out_of_sample_pf=median_out_of_sample_pf,
            median_degradation_pct=median_degradation_pct,
            pass_rate=1.0,
            overall_passed=True,
            median_sharpe_ratio=median_sharpe_ratio,
        )

    @pytest.mark.asyncio
    async def test_btc_inclusion_criteria(self, mock_config):
        """BTC-USDT passes only if Sharpe >1.0, WFE >50%."""
        from controllers.directional_trading.validation import TimeframeOptimizer

        mock_validator = MagicMock()

        # BTC with Sharpe 1.2, WFE >50%, PF 1.6 (all criteria met including BTC PF gate)
        result = self._make_wf_result(1.2, 1.5, 1.6)  # WFE = 1.6/1.5 > 1, PF = 1.6

        async def mock_validate(config, data_end, total_days):
            return result

        mock_validator.validate = AsyncMock(side_effect=mock_validate)

        optimizer = TimeframeOptimizer(validator=mock_validator)
        opt_result = await optimizer.optimize_pair(
            base_config=mock_config,
            pair="BTC-USDT",
            data_end=100 * 86400,
            total_days=90,
        )

        # BTC should pass with Sharpe 1.2, WFE >50%, PF 1.6 > 1.5
        assert opt_result.included_in_config is True

    @pytest.mark.asyncio
    async def test_btc_pf_gate(self, mock_config):
        """BTC-USDT requires profit_factor >1.5 in addition to standard gates."""
        from controllers.directional_trading.validation import TimeframeOptimizer

        mock_validator = MagicMock()

        # BTC with Sharpe 1.5, WFE 0.6, but PF 1.3 (below 1.5 gate)
        # All 3 timeframes have same low PF
        result = self._make_wf_result(1.5, 1.5, 1.3)  # WFE = 1.3/1.5 > 0.5, PF = 1.3 < 1.5

        async def mock_validate(config, data_end, total_days):
            return result

        mock_validator.validate = AsyncMock(side_effect=mock_validate)

        optimizer = TimeframeOptimizer(validator=mock_validator)
        opt_result = await optimizer.optimize_pair(
            base_config=mock_config,
            pair="BTC-USDT",
            data_end=100 * 86400,
            total_days=90,
        )

        # BTC should FAIL due to PF < 1.5 gate (even though Sharpe and WFE pass)
        assert opt_result.included_in_config is False
        assert opt_result.optimal_interval is None

    @pytest.mark.asyncio
    async def test_btc_pf_gate_selects_passing_timeframe(self, mock_config):
        """BTC selects timeframe that passes PF >1.5 gate."""
        from controllers.directional_trading.validation import TimeframeOptimizer

        mock_validator = MagicMock()

        # 5m: Sharpe 1.8, WFE 0.6, PF 1.3 (fails PF gate)
        # 15m: Sharpe 1.5, WFE 0.6, PF 1.6 (passes all gates)
        # 1h: Sharpe 1.6, WFE 0.6, PF 1.4 (fails PF gate)
        results = [
            self._make_wf_result(1.8, 1.5, 1.3),  # WFE = 0.87, PF = 1.3
            self._make_wf_result(1.5, 1.5, 1.6),  # WFE = 1.07, PF = 1.6
            self._make_wf_result(1.6, 1.5, 1.4),  # WFE = 0.93, PF = 1.4
        ]
        call_count = [0]

        async def mock_validate(config, data_end, total_days):
            result = results[call_count[0]]
            call_count[0] += 1
            return result

        mock_validator.validate = AsyncMock(side_effect=mock_validate)

        optimizer = TimeframeOptimizer(validator=mock_validator)
        opt_result = await optimizer.optimize_pair(
            base_config=mock_config,
            pair="BTC-USDT",
            data_end=100 * 86400,
            total_days=90,
        )

        # Should select 15m (only one passing PF gate for BTC)
        # Even though 5m has higher Sharpe 1.8
        assert opt_result.optimal_interval == "15m"
        assert opt_result.included_in_config is True


class TestFailureHandling:
    """Tests for handling pairs that fail all timeframes."""

    @pytest.fixture
    def mock_config(self):
        """Create a mock controller config."""
        config = MagicMock()
        config.model_dump = MagicMock(return_value={
            "controller_name": "regime_flex_v1",
            "connector_name": "binance_perpetual",
            "trading_pair": "LINK-USDT",
            "interval": "5m",
            "candles_trading_pair": "LINK-USDT",
        })
        return config

    def _make_wf_result(
        self,
        median_sharpe_ratio: float,
        median_in_sample_pf: float,
        median_out_of_sample_pf: float,
    ):
        """Helper to create WalkForwardResult with given metrics."""
        from controllers.directional_trading.validation import WalkForwardResult, WindowResult

        median_degradation_pct = 10.0
        window = WindowResult(
            window_num=0,
            train_start=0,
            train_end=63 * 86400,
            test_start=63 * 86400,
            test_end=90 * 86400,
            in_sample_pf=median_in_sample_pf,
            out_of_sample_pf=median_out_of_sample_pf,
            degradation_pct=median_degradation_pct,
            passed=False,
            trade_count=50,
            sharpe_ratio=median_sharpe_ratio,
        )
        return WalkForwardResult(
            windows=[window],
            median_in_sample_pf=median_in_sample_pf,
            median_out_of_sample_pf=median_out_of_sample_pf,
            median_degradation_pct=median_degradation_pct,
            pass_rate=0.0,
            overall_passed=False,
            median_sharpe_ratio=median_sharpe_ratio,
        )

    @pytest.mark.asyncio
    async def test_excludes_all_fail_pair(self, mock_config):
        """Pair with all timeframes failing returns optimal_interval=None."""
        from controllers.directional_trading.validation import TimeframeOptimizer

        mock_validator = MagicMock()

        # All timeframes fail: low Sharpe, low WFE
        results = [
            self._make_wf_result(0.5, 2.0, 0.8),  # Sharpe 0.5 < 1.0, WFE = 0.4
            self._make_wf_result(0.6, 2.0, 0.7),  # Sharpe 0.6 < 1.0, WFE = 0.35
            self._make_wf_result(0.7, 2.0, 0.6),  # Sharpe 0.7 < 1.0, WFE = 0.3
        ]
        call_count = [0]

        async def mock_validate(config, data_end, total_days):
            result = results[call_count[0]]
            call_count[0] += 1
            return result

        mock_validator.validate = AsyncMock(side_effect=mock_validate)

        optimizer = TimeframeOptimizer(validator=mock_validator)
        opt_result = await optimizer.optimize_pair(
            base_config=mock_config,
            pair="LINK-USDT",
            data_end=100 * 86400,
            total_days=90,
        )

        assert opt_result.optimal_interval is None
        assert opt_result.included_in_config is False
        assert len(opt_result.all_results) == 3  # All 3 timeframes documented

    @pytest.mark.asyncio
    async def test_all_results_populated_on_failure(self, mock_config):
        """Even on failure, all_results contains all 3 timeframe attempts."""
        from controllers.directional_trading.validation import TimeframeOptimizer

        mock_validator = MagicMock()

        # All fail
        result = self._make_wf_result(0.5, 2.0, 0.8)

        async def mock_validate(config, data_end, total_days):
            return result

        mock_validator.validate = AsyncMock(side_effect=mock_validate)

        optimizer = TimeframeOptimizer(validator=mock_validator)
        opt_result = await optimizer.optimize_pair(
            base_config=mock_config,
            pair="LINK-USDT",
            data_end=100 * 86400,
            total_days=90,
        )

        # Verify all 3 timeframes documented in all_results
        intervals = [r.interval for r in opt_result.all_results]
        assert intervals == ["5m", "15m", "1h"]


class TestPerPairIntervalsConfig:
    """Tests for RegimeFlexV1Config per_pair_intervals extension."""

    def test_per_pair_intervals_field_exists(self):
        """RegimeFlexV1ControllerConfig has per_pair_intervals field."""
        from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1ControllerConfig

        config = RegimeFlexV1ControllerConfig(
            connector_name="binance_perpetual",
            trading_pair="BTC-USDT",
        )
        assert hasattr(config, "per_pair_intervals")
        assert isinstance(config.per_pair_intervals, dict)

    def test_get_effective_interval_with_override(self):
        """get_effective_interval returns override when present."""
        from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1ControllerConfig

        config = RegimeFlexV1ControllerConfig(
            connector_name="binance_perpetual",
            trading_pair="BTC-USDT",
            interval="5m",
            per_pair_intervals={"LINK-USDT": "15m", "BTC-USDT": "1h"},
        )

        assert config.get_effective_interval("LINK-USDT") == "15m"
        assert config.get_effective_interval("BTC-USDT") == "1h"

    def test_get_effective_interval_falls_back_to_default(self):
        """get_effective_interval returns default interval when no override."""
        from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1ControllerConfig

        config = RegimeFlexV1ControllerConfig(
            connector_name="binance_perpetual",
            trading_pair="BTC-USDT",
            interval="5m",
            per_pair_intervals={"LINK-USDT": "15m"},
        )

        # ADA-USDT not in overrides, should get default
        assert config.get_effective_interval("ADA-USDT") == "5m"


class TestReportGeneration:
    """Tests for JSON report output (TF-04)."""

    @pytest.fixture
    def sample_results(self):
        """Create sample PairOptimizationResult list."""
        from controllers.directional_trading.validation import PairOptimizationResult, TimeframeResult

        return [
            PairOptimizationResult(
                pair="LINK-USDT",
                optimal_interval="15m",
                all_results=[
                    TimeframeResult(pair="LINK-USDT", interval="5m", sharpe_ratio=0.8, wfe=0.45, profit_factor=1.2,
                                    max_drawdown_pct=12.0, trade_count=150, passed=False),
                    TimeframeResult(pair="LINK-USDT", interval="15m", sharpe_ratio=1.5, wfe=0.65, profit_factor=1.8,
                                    max_drawdown_pct=8.0, trade_count=120, passed=True),
                    TimeframeResult(pair="LINK-USDT", interval="1h", sharpe_ratio=1.2, wfe=0.55, profit_factor=1.4,
                                    max_drawdown_pct=10.0, trade_count=80, passed=True),
                ],
                included_in_config=True,
            ),
            PairOptimizationResult(
                pair="BTC-USDT",
                optimal_interval=None,
                all_results=[
                    TimeframeResult(pair="BTC-USDT", interval="5m", sharpe_ratio=0.5, wfe=0.30, profit_factor=0.9,
                                    max_drawdown_pct=18.0, trade_count=200, passed=False),
                    TimeframeResult(pair="BTC-USDT", interval="15m", sharpe_ratio=0.7, wfe=0.40, profit_factor=1.0,
                                    max_drawdown_pct=15.0, trade_count=150, passed=False),
                    TimeframeResult(pair="BTC-USDT", interval="1h", sharpe_ratio=0.9, wfe=0.45, profit_factor=1.1,
                                    max_drawdown_pct=12.0, trade_count=100, passed=False),
                ],
                included_in_config=False,
            ),
        ]

    def test_json_report_output(self, sample_results, tmp_path):
        """write_optimization_report creates JSON file."""
        from controllers.directional_trading.validation import write_optimization_report

        output_path = write_optimization_report(sample_results, output_dir=tmp_path)

        assert output_path.exists()
        assert output_path.suffix == ".json"

    def test_report_contains_summary(self, sample_results, tmp_path):
        """Report has summary with totals."""
        import json

        from controllers.directional_trading.validation import write_optimization_report

        output_path = write_optimization_report(sample_results, output_dir=tmp_path)
        report = json.loads(output_path.read_text())

        assert "summary" in report
        assert report["summary"]["total_pairs"] == 2
        assert report["summary"]["passing_pairs"] == 1
        assert "BTC-USDT" in report["summary"]["excluded_pairs"]

    def test_report_contains_all_timeframes(self, sample_results, tmp_path):
        """Each pair has all 3 timeframe comparisons."""
        import json

        from controllers.directional_trading.validation import write_optimization_report

        output_path = write_optimization_report(sample_results, output_dir=tmp_path)
        report = json.loads(output_path.read_text())

        for pair_result in report["results"]:
            assert len(pair_result["timeframe_comparison"]) == 3

    def test_report_filename_format(self, sample_results, tmp_path):
        """Filename matches expected pattern."""
        import re

        from controllers.directional_trading.validation import write_optimization_report

        output_path = write_optimization_report(sample_results, output_dir=tmp_path)

        pattern = r"timeframe_optimization_\d{8}_\d{6}\.json"
        assert re.match(pattern, output_path.name)


class TestConfigUpdate:
    """Tests for config update with results."""

    def test_config_update(self):
        """update_config_with_results adds per_pair_intervals."""
        from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1ControllerConfig
        from controllers.directional_trading.validation import PairOptimizationResult, update_config_with_results

        config = RegimeFlexV1ControllerConfig(connector_name="binance_perpetual", trading_pair="LINK-USDT")
        results = [
            PairOptimizationResult(pair="LINK-USDT", optimal_interval="15m", all_results=[], included_in_config=True),
            PairOptimizationResult(pair="ADA-USDT", optimal_interval="1h", all_results=[], included_in_config=True),
        ]

        updated = update_config_with_results(config, results)

        assert updated.per_pair_intervals["LINK-USDT"] == "15m"
        assert updated.per_pair_intervals["ADA-USDT"] == "1h"

    def test_config_excludes_failed_pairs(self):
        """Failed pairs not in per_pair_intervals."""
        from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1ControllerConfig
        from controllers.directional_trading.validation import PairOptimizationResult, update_config_with_results

        config = RegimeFlexV1ControllerConfig(connector_name="binance_perpetual", trading_pair="LINK-USDT")
        results = [
            PairOptimizationResult(pair="LINK-USDT", optimal_interval="15m", all_results=[], included_in_config=True),
            PairOptimizationResult(pair="BTC-USDT", optimal_interval=None, all_results=[], included_in_config=False),
        ]

        updated = update_config_with_results(config, results)

        assert "LINK-USDT" in updated.per_pair_intervals
        assert "BTC-USDT" not in updated.per_pair_intervals
