"""
Tests for optimize_strategies.py configuration parsing and validation.

Tests config parsing, parameter range conversion, Decimal handling,
and error cases for the walk-forward optimization script.
"""

import json
import tempfile
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest


class TestOptimizeStrategiesConfigParsing:
    """Tests for YAML and JSON config loading."""

    @pytest.fixture
    def script_instance(self):
        """Create script instance with mocked connector."""
        from scripts.optimize_strategies import OptimizeStrategiesScript

        with patch.object(OptimizeStrategiesScript, '__init__', lambda self, connectors: None):
            script = OptimizeStrategiesScript.__new__(OptimizeStrategiesScript)
            script._optimization_complete = False
            script._is_running = False
            script._config = None
            return script

    @pytest.fixture
    def example_yaml_path(self):
        """Path to example YAML config."""
        return Path("conf/optimization/example_optimization.yml")

    def test_load_yaml_config(self, script_instance, example_yaml_path):
        """Test loading YAML config parses correctly."""
        config = script_instance._load_config(str(example_yaml_path))

        # Check required keys
        assert "controller_type" in config
        assert "controller_name" in config
        assert "param_ranges" in config
        assert "n_trials" in config
        assert "regimes" in config

        # Check values
        assert config["controller_type"] == "directional_trading"
        assert config["controller_name"] == "regime_flex_v1"
        assert config["n_trials"] == 100
        assert "trending" in config["regimes"]
        assert "ranging" in config["regimes"]

    def test_load_json_config(self, script_instance):
        """Test loading JSON config parses correctly."""
        json_config = {
            "controller_type": "directional_trading",
            "controller_name": "test_controller",
            "n_trials": 50,
            "regimes": ["trending"],
            "param_ranges": {
                "rsi_low": [20, 40, 5]
            },
            "wfe_threshold": 0.5,
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(json_config, f)
            temp_path = f.name

        try:
            config = script_instance._load_config(temp_path)

            assert config["controller_type"] == "directional_trading"
            assert config["controller_name"] == "test_controller"
            assert config["n_trials"] == 50
            assert config["regimes"] == ["trending"]
            assert "rsi_low" in config["param_ranges"]
        finally:
            Path(temp_path).unlink()

    def test_param_ranges_parsing(self, script_instance):
        """Test [min, max, step] list conversion to tuple."""
        raw_ranges = {
            "rsi_low": [20.0, 40.0, 5.0],
            "stop_loss": [0.01, 0.05, 0.01],
            "integer_param": [1, 10, 1],
        }

        result = script_instance._parse_param_ranges(raw_ranges)

        # Check conversion to tuples
        assert result["rsi_low"] == (20.0, 40.0, 5.0)
        assert result["stop_loss"] == (0.01, 0.05, 0.01)
        assert result["integer_param"] == (1.0, 10.0, 1.0)

    def test_param_ranges_invalid_length(self, script_instance):
        """Test param_ranges with wrong number of values raises error."""
        raw_ranges = {
            "invalid_param": [20.0, 40.0],  # Missing step
        }

        with pytest.raises(ValueError) as exc_info:
            script_instance._parse_param_ranges(raw_ranges)

        assert "must have 3 values" in str(exc_info.value)
        assert "invalid_param" in str(exc_info.value)

    def test_missing_config_error(self, script_instance):
        """Test FileNotFoundError for missing config file."""
        with pytest.raises(FileNotFoundError) as exc_info:
            script_instance._load_config("nonexistent/config.yml")

        assert "Config file not found" in str(exc_info.value)

    def test_unsupported_format_error(self, script_instance):
        """Test ValueError for unsupported config format."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
            f.write("key=value")
            temp_path = f.name

        try:
            with pytest.raises(ValueError) as exc_info:
                script_instance._load_config(temp_path)

            assert "Unsupported config format" in str(exc_info.value)
        finally:
            Path(temp_path).unlink()


class TestParameterValidation:
    """Tests for parameter name validation against controller config."""

    @pytest.fixture
    def script_instance(self):
        """Create script instance with mocked connector."""
        from scripts.optimize_strategies import OptimizeStrategiesScript

        with patch.object(OptimizeStrategiesScript, '__init__', lambda self, connectors: None):
            script = OptimizeStrategiesScript.__new__(OptimizeStrategiesScript)
            script._optimization_complete = False
            script._is_running = False
            script._config = None
            return script

    def test_valid_param_names(self, script_instance):
        """Test validation passes for valid parameter names."""
        mock_config = MagicMock()
        mock_config.model_dump.return_value = {
            "controller_name": "test",
            "rsi_low": 30.0,
            "stop_loss": Decimal("0.02"),
        }

        param_ranges = {
            "rsi_low": (20.0, 40.0, 5.0),
            "stop_loss": (0.01, 0.05, 0.01),
        }

        # Should not raise
        script_instance._validate_param_names(mock_config, param_ranges)

    def test_invalid_param_names(self, script_instance):
        """Test validation raises ValueError for unknown parameters."""
        mock_config = MagicMock()
        mock_config.model_dump.return_value = {
            "controller_name": "test",
            "rsi_low": 30.0,
        }

        param_ranges = {
            "rsi_low": (20.0, 40.0, 5.0),
            "unknown_param": (0.01, 0.05, 0.01),  # Not in config
        }

        with pytest.raises(ValueError) as exc_info:
            script_instance._validate_param_names(mock_config, param_ranges)

        assert "Invalid parameter names" in str(exc_info.value)
        assert "unknown_param" in str(exc_info.value)


class TestDecimalConversion:
    """Tests for Decimal type handling in parameter saving."""

    @pytest.fixture
    def script_instance(self):
        """Create script instance with mocked connector."""
        from scripts.optimize_strategies import OptimizeStrategiesScript

        with patch.object(OptimizeStrategiesScript, '__init__', lambda self, connectors: None):
            script = OptimizeStrategiesScript.__new__(OptimizeStrategiesScript)
            script._optimization_complete = False
            script._is_running = False
            script._config = None
            return script

    def test_save_best_params_decimal_conversion(self, script_instance):
        """Test that Decimal values are converted to float for JSON."""
        mock_result = MagicMock()
        mock_result.strategy_name = "test_strategy"
        mock_result.regime = "trending"
        mock_result.best_params = {
            "stop_loss": Decimal("0.02"),
            "take_profit": Decimal("0.04"),
            "rsi_low": 30.0,  # Regular float
        }
        mock_result.best_wfe = 0.65
        mock_result.best_oos_pf = 1.25
        mock_result.total_trials = 100
        mock_result.accepted_trials = 42
        mock_result.study_name = "test_strategy_trending"

        with tempfile.TemporaryDirectory() as temp_dir:
            output_path = script_instance._save_best_params(
                mock_result, temp_dir, "test_strategy", "trending"
            )

            # Verify file was created
            assert output_path.exists()

            # Load and verify contents
            with open(output_path, 'r') as f:
                data = json.load(f)

            # Decimal values should be converted to float
            assert isinstance(data["best_params"]["stop_loss"], float)
            assert isinstance(data["best_params"]["take_profit"], float)
            assert data["best_params"]["stop_loss"] == 0.02
            assert data["best_params"]["take_profit"] == 0.04
            assert data["best_params"]["rsi_low"] == 30.0

            # Check metadata
            assert data["strategy_name"] == "test_strategy"
            assert data["regime"] == "trending"
            assert data["best_wfe"] == 0.65
            assert data["best_oos_pf"] == 1.25
            assert "timestamp" in data


class TestTqdmCallback:
    """Tests for the progress callback."""

    def test_tqdm_callback_creation(self):
        """Test TqdmCallback initializes correctly."""
        from scripts.optimize_strategies import TqdmCallback

        with patch('tqdm.tqdm') as mock_tqdm:
            mock_pbar = MagicMock()
            mock_tqdm.return_value = mock_pbar

            callback = TqdmCallback(100, "trending")

            mock_tqdm.assert_called_once_with(
                total=100, desc="Optimizing (trending)"
            )
            assert callback.best_wfe == 0.0
            assert callback.best_oos_pf == 0.0

    def test_tqdm_callback_update(self):
        """Test TqdmCallback updates progress on trial completion."""
        from scripts.optimize_strategies import TqdmCallback

        with patch('tqdm.tqdm') as mock_tqdm:
            mock_pbar = MagicMock()
            mock_tqdm.return_value = mock_pbar

            callback = TqdmCallback(100, "trending")

            # Simulate trial completion
            mock_study = MagicMock()
            mock_trial = MagicMock()
            mock_trial.user_attrs = {"wfe": 0.65}
            mock_trial.value = 1.3

            callback(mock_study, mock_trial)

            # Verify progress bar updated
            mock_pbar.update.assert_called_once_with(1)
            mock_pbar.set_postfix.assert_called()

            # Check best values updated
            assert callback.best_wfe == 0.65
            assert callback.best_oos_pf == 1.3
