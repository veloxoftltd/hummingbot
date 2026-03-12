"""Tests for testnet_runner YAML config generation."""
import os
import sys
import tempfile
import pytest
import yaml

# Ensure scripts directory is importable
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "scripts"))


class TestSaveConfigToYaml:
    """Tests for save_config_to_yaml function."""

    def test_saves_valid_yaml_file(self):
        """Test that config is saved as valid YAML."""
        from testnet_runner import save_config_to_yaml, create_bot_config

        config = create_bot_config("LINK-USDT")

        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = save_config_to_yaml(config, tmpdir)

            assert os.path.exists(filepath)
            assert filepath.endswith(".yml")

            with open(filepath, "r") as f:
                yaml_data = yaml.safe_load(f)

            assert yaml_data is not None
            assert isinstance(yaml_data, dict)

    def test_yaml_contains_controller_type(self):
        """Test that YAML has controller_type field required by v2_with_controllers."""
        from testnet_runner import save_config_to_yaml, create_bot_config

        config = create_bot_config("LINK-USDT")

        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = save_config_to_yaml(config, tmpdir)

            with open(filepath, "r") as f:
                yaml_data = yaml.safe_load(f)

            assert yaml_data["controller_type"] == "directional_trading"

    def test_yaml_contains_controller_name(self):
        """Test that YAML has controller_name field required by v2_with_controllers."""
        from testnet_runner import save_config_to_yaml, create_bot_config

        config = create_bot_config("LINK-USDT")

        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = save_config_to_yaml(config, tmpdir)

            with open(filepath, "r") as f:
                yaml_data = yaml.safe_load(f)

            assert yaml_data["controller_name"] == "regime_flex_v1"

    def test_yaml_contains_trading_pair(self):
        """Test that YAML contains correct trading pair."""
        from testnet_runner import save_config_to_yaml, create_bot_config

        config = create_bot_config("ADA-USDT")

        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = save_config_to_yaml(config, tmpdir)

            with open(filepath, "r") as f:
                yaml_data = yaml.safe_load(f)

            assert yaml_data["trading_pair"] == "ADA-USDT"
            assert yaml_data["connector_name"] == "binance_perpetual_testnet"

    def test_yaml_contains_all_config_fields(self):
        """Test that YAML contains all RegimeFlexV1ControllerConfig fields."""
        from testnet_runner import save_config_to_yaml, create_bot_config

        config = create_bot_config("DOT-USDT")

        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = save_config_to_yaml(config, tmpdir)

            with open(filepath, "r") as f:
                yaml_data = yaml.safe_load(f)

            # Required fields
            assert "entry_order_type" in yaml_data
            assert "entry_timeout_seconds" in yaml_data
            assert "stop_loss_order_type" in yaml_data
            assert "take_profit_order_type" in yaml_data
            assert "drawdown_halt_threshold" in yaml_data

    def test_filename_format(self):
        """Test that config filename follows expected pattern."""
        from testnet_runner import save_config_to_yaml, create_bot_config

        config = create_bot_config("XRP-USDT")

        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = save_config_to_yaml(config, tmpdir)

            # Should be regime_flex_v1_xrp_usdt.yml
            assert os.path.basename(filepath) == "regime_flex_v1_xrp_usdt.yml"

    def test_creates_output_directory(self):
        """Test that save_config_to_yaml creates directory if missing."""
        from testnet_runner import save_config_to_yaml, create_bot_config

        config = create_bot_config("DOGE-USDT")

        with tempfile.TemporaryDirectory() as tmpdir:
            nested_dir = os.path.join(tmpdir, "nested", "controllers")
            filepath = save_config_to_yaml(config, nested_dir)

            assert os.path.exists(nested_dir)
            assert os.path.exists(filepath)


class TestCreateBotConfig:
    """Tests for create_bot_config function."""

    def test_creates_config_with_limit_maker_entry(self):
        """Test that config uses LIMIT_MAKER per user decision."""
        from testnet_runner import create_bot_config

        config = create_bot_config("LINK-USDT")

        assert config.entry_order_type == "LIMIT_MAKER"

    def test_creates_config_with_correct_drawdown_halt(self):
        """Test that config uses 25% drawdown halt per user decision."""
        from testnet_runner import create_bot_config

        config = create_bot_config("LINK-USDT")

        assert config.drawdown_halt_threshold == 0.25
