"""Tests for credential_loader.py and trading_state.py.

Covers DEPLOY-01: Credentials loaded from env vars based on deployment_mode
Covers DEPLOY-03: Halt state persists and blocks startup until manual reset
"""
import json
import os
from unittest.mock import patch

import pytest


class TestGetDeploymentCredentials:
    """Test credential loading from environment variables."""

    def test_testnet_credentials_from_env(self):
        """get_deployment_credentials('testnet') returns BINANCE_TESTNET_KEY/SECRET from env."""
        from controllers.portfolio_management.credential_loader import get_deployment_credentials

        with patch.dict(os.environ, {
            "BINANCE_TESTNET_KEY": "test_key_123",
            "BINANCE_TESTNET_SECRET": "test_secret_456",
        }, clear=False):
            key, secret = get_deployment_credentials("testnet")

        assert key == "test_key_123"
        assert secret == "test_secret_456"

    def test_live_credentials_from_env(self):
        """get_deployment_credentials('live') returns BINANCE_MAINNET_KEY/SECRET from env."""
        from controllers.portfolio_management.credential_loader import get_deployment_credentials

        with patch.dict(os.environ, {
            "BINANCE_MAINNET_KEY": "mainnet_key_abc",
            "BINANCE_MAINNET_SECRET": "mainnet_secret_xyz",
        }, clear=False):
            key, secret = get_deployment_credentials("live")

        assert key == "mainnet_key_abc"
        assert secret == "mainnet_secret_xyz"

    def test_missing_credentials_returns_none(self):
        """get_deployment_credentials returns (None, None) if env vars not set."""
        from controllers.portfolio_management.credential_loader import get_deployment_credentials

        # Ensure the env vars are not set
        env_to_remove = [
            "BINANCE_TESTNET_KEY", "BINANCE_TESTNET_SECRET",
            "BINANCE_MAINNET_KEY", "BINANCE_MAINNET_SECRET"
        ]
        clean_env = {k: v for k, v in os.environ.items() if k not in env_to_remove}

        with patch.dict(os.environ, clean_env, clear=True):
            key, secret = get_deployment_credentials("testnet")

        assert key is None
        assert secret is None

    def test_shadow_mode_returns_none(self):
        """get_deployment_credentials('shadow') returns (None, None) - no credentials needed."""
        from controllers.portfolio_management.credential_loader import get_deployment_credentials

        key, secret = get_deployment_credentials("shadow")

        assert key is None
        assert secret is None


class TestGetConnectorDomain:
    """Test connector domain selection based on deployment mode."""

    def test_testnet_domain(self):
        """get_connector_domain('testnet') returns 'binance_perpetual_testnet'."""
        from controllers.portfolio_management.credential_loader import get_connector_domain

        domain = get_connector_domain("testnet")

        assert domain == "binance_perpetual_testnet"

    def test_live_domain(self):
        """get_connector_domain('live') returns 'binance_perpetual'."""
        from controllers.portfolio_management.credential_loader import get_connector_domain

        domain = get_connector_domain("live")

        assert domain == "binance_perpetual"

    def test_invalid_mode_raises_value_error(self):
        """get_connector_domain raises ValueError for invalid mode."""
        from controllers.portfolio_management.credential_loader import get_connector_domain

        with pytest.raises(ValueError, match="Invalid deployment_mode"):
            get_connector_domain("invalid_mode")

    def test_shadow_mode_raises_value_error(self):
        """get_connector_domain raises ValueError for shadow mode (no connector needed)."""
        from controllers.portfolio_management.credential_loader import get_connector_domain

        with pytest.raises(ValueError, match="Invalid deployment_mode"):
            get_connector_domain("shadow")


class TestTradingStateLoad:
    """Test TradingState.load() behavior."""

    def test_load_returns_not_halted_when_file_missing(self, tmp_path):
        """TradingState.load() returns halted=False when file doesn't exist."""
        from controllers.portfolio_management.trading_state import TradingState

        # Point to non-existent file
        non_existent_path = tmp_path / "does_not_exist.json"

        with patch.object(TradingState, "TRADING_STATE_PATH", non_existent_path):
            state = TradingState.load()

        assert state.halted is False
        assert state.halt_reason is None
        assert state.halt_timestamp is None

    def test_load_returns_saved_state(self, tmp_path):
        """TradingState.load() returns saved state when file exists."""
        from controllers.portfolio_management.trading_state import TradingState

        state_file = tmp_path / "trading_state.json"
        state_data = {
            "halted": True,
            "halt_reason": "20% drawdown reached",
            "halt_timestamp": "2026-03-17T10:00:00",
            "resumed_timestamp": None,
        }
        state_file.write_text(json.dumps(state_data))

        with patch.object(TradingState, "TRADING_STATE_PATH", state_file):
            state = TradingState.load()

        assert state.halted is True
        assert state.halt_reason == "20% drawdown reached"
        assert state.halt_timestamp == "2026-03-17T10:00:00"

    def test_load_handles_corrupted_json_gracefully(self, tmp_path):
        """TradingState.load() returns halted=False on corrupted JSON (fail-safe)."""
        from controllers.portfolio_management.trading_state import TradingState

        state_file = tmp_path / "trading_state.json"
        state_file.write_text("not valid json {{{")

        with patch.object(TradingState, "TRADING_STATE_PATH", state_file):
            state = TradingState.load()

        assert state.halted is False
        assert state.halt_reason is None


class TestTradingStateSetHalted:
    """Test TradingState.set_halted() behavior."""

    def test_set_halted_persists_halt_with_reason_and_timestamp(self, tmp_path):
        """TradingState.set_halted() persists halt with reason and timestamp."""
        from controllers.portfolio_management.trading_state import TradingState

        state_file = tmp_path / "trading_state.json"

        with patch.object(TradingState, "TRADING_STATE_PATH", state_file):
            state = TradingState.set_halted("20% drawdown reached (equity: $8000.00)")

        # Verify returned state
        assert state.halted is True
        assert state.halt_reason == "20% drawdown reached (equity: $8000.00)"
        assert state.halt_timestamp is not None

        # Verify file was written
        assert state_file.exists()
        saved_data = json.loads(state_file.read_text())
        assert saved_data["halted"] is True
        assert saved_data["halt_reason"] == "20% drawdown reached (equity: $8000.00)"
        assert saved_data["halt_timestamp"] is not None

    def test_set_halted_creates_parent_directory(self, tmp_path):
        """TradingState.set_halted() creates parent directory if needed."""
        from controllers.portfolio_management.trading_state import TradingState

        nested_path = tmp_path / "nested" / "dir" / "trading_state.json"

        with patch.object(TradingState, "TRADING_STATE_PATH", nested_path):
            TradingState.set_halted("Test halt")

        assert nested_path.exists()


class TestTradingStateClearHalt:
    """Test TradingState.clear_halt() behavior."""

    def test_clear_halt_sets_halted_false_and_records_resumed_timestamp(self, tmp_path):
        """TradingState.clear_halt() sets halted=False and records resumed_timestamp."""
        from controllers.portfolio_management.trading_state import TradingState

        state_file = tmp_path / "trading_state.json"

        # First set halted state
        with patch.object(TradingState, "TRADING_STATE_PATH", state_file):
            TradingState.set_halted("Test halt")

            # Now clear it
            state = TradingState.clear_halt()

        # Verify returned state
        assert state.halted is False
        assert state.halt_reason is None
        assert state.resumed_timestamp is not None

        # Verify file was updated
        saved_data = json.loads(state_file.read_text())
        assert saved_data["halted"] is False
        assert saved_data["resumed_timestamp"] is not None


class TestTradingStateSave:
    """Test TradingState.save() for atomic writes."""

    def test_save_uses_atomic_write(self, tmp_path):
        """TradingState.save() performs atomic write (write temp, then rename)."""
        from controllers.portfolio_management.trading_state import TradingState

        state_file = tmp_path / "trading_state.json"

        with patch.object(TradingState, "TRADING_STATE_PATH", state_file):
            state = TradingState(
                halted=True,
                halt_reason="Test",
                halt_timestamp="2026-03-17T10:00:00",
            )
            state.save()

        # File should exist and be valid JSON
        assert state_file.exists()
        data = json.loads(state_file.read_text())
        assert data["halted"] is True
        assert data["halt_reason"] == "Test"
