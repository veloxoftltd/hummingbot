"""Tests for PersistentDrawdownMonitor with halt state persistence.

Covers DEPLOY-03: Kill switch halts trading and persists across restarts.
"""
import json
from decimal import Decimal
from unittest.mock import patch

from controllers.directional_trading.risk_utils.drawdown_monitor import DrawdownState


class TestPersistentDrawdownMonitorInit:
    """Test initialization behavior with persisted state."""

    def test_loads_halted_state_on_init(self, tmp_path):
        """PersistentDrawdownMonitor.__init__ loads halted state from trading_state.json."""
        from controllers.portfolio_management.persistent_drawdown_monitor import PersistentDrawdownMonitor
        from controllers.portfolio_management.trading_state import TradingState

        # Create halted state file
        state_file = tmp_path / "trading_state.json"
        state_file.write_text(json.dumps({
            "halted": True,
            "halt_reason": "20% drawdown reached",
            "halt_timestamp": "2026-03-17T10:00:00",
        }))

        with patch.object(TradingState, "TRADING_STATE_PATH", state_file):
            monitor = PersistentDrawdownMonitor(initial_equity=Decimal("10000"))

        assert monitor.state == DrawdownState.HALTED
        assert monitor.is_trading_allowed is False

    def test_starts_trading_when_no_halted_state(self, tmp_path):
        """If trading_state.json is missing or shows halted=False, init sets TRADING state."""
        from controllers.portfolio_management.persistent_drawdown_monitor import PersistentDrawdownMonitor
        from controllers.portfolio_management.trading_state import TradingState

        # Non-existent file
        non_existent = tmp_path / "does_not_exist.json"

        with patch.object(TradingState, "TRADING_STATE_PATH", non_existent):
            monitor = PersistentDrawdownMonitor(initial_equity=Decimal("10000"))

        assert monitor.state == DrawdownState.TRADING
        assert monitor.is_trading_allowed is True

    def test_starts_trading_when_halted_false(self, tmp_path):
        """If trading_state.json shows halted=False, init sets TRADING state."""
        from controllers.portfolio_management.persistent_drawdown_monitor import PersistentDrawdownMonitor
        from controllers.portfolio_management.trading_state import TradingState

        state_file = tmp_path / "trading_state.json"
        state_file.write_text(json.dumps({
            "halted": False,
            "halt_reason": None,
            "halt_timestamp": None,
        }))

        with patch.object(TradingState, "TRADING_STATE_PATH", state_file):
            monitor = PersistentDrawdownMonitor(initial_equity=Decimal("10000"))

        assert monitor.state == DrawdownState.TRADING
        assert monitor.is_trading_allowed is True


class TestPersistentDrawdownMonitorUpdate:
    """Test update() behavior for state transitions and persistence."""

    def test_persists_halt_on_transition_to_halted(self, tmp_path):
        """update() persists halt state when transitioning from non-HALTED to HALTED."""
        from controllers.portfolio_management.persistent_drawdown_monitor import PersistentDrawdownMonitor
        from controllers.portfolio_management.trading_state import TradingState

        state_file = tmp_path / "trading_state.json"

        with patch.object(TradingState, "TRADING_STATE_PATH", state_file):
            monitor = PersistentDrawdownMonitor(initial_equity=Decimal("10000"))

            # Trigger 20% drawdown
            state = monitor.update(Decimal("8000"))

        assert state == DrawdownState.HALTED
        assert state_file.exists()

        saved_data = json.loads(state_file.read_text())
        assert saved_data["halted"] is True
        assert "20% drawdown reached" in saved_data["halt_reason"]
        assert "$8000" in saved_data["halt_reason"]

    def test_does_not_repersist_if_already_halted(self, tmp_path):
        """update() does not re-persist if already HALTED."""
        from controllers.portfolio_management.persistent_drawdown_monitor import PersistentDrawdownMonitor
        from controllers.portfolio_management.trading_state import TradingState

        state_file = tmp_path / "trading_state.json"
        # Pre-create halted state with specific timestamp
        original_timestamp = "2026-03-17T10:00:00"
        state_file.write_text(json.dumps({
            "halted": True,
            "halt_reason": "Original halt reason",
            "halt_timestamp": original_timestamp,
        }))

        with patch.object(TradingState, "TRADING_STATE_PATH", state_file):
            monitor = PersistentDrawdownMonitor(initial_equity=Decimal("10000"))
            assert monitor.state == DrawdownState.HALTED

            # Further update with more drawdown - should not change file
            monitor.update(Decimal("7000"))

        saved_data = json.loads(state_file.read_text())
        # Original timestamp preserved (not overwritten)
        assert saved_data["halt_timestamp"] == original_timestamp
        assert saved_data["halt_reason"] == "Original halt reason"


class TestPersistentDrawdownMonitorResume:
    """Test resuming after halt state is cleared."""

    def test_new_instance_allows_trading_after_clear_halt(self, tmp_path):
        """After TradingState.clear_halt(), new PersistentDrawdownMonitor allows trading."""
        from controllers.portfolio_management.persistent_drawdown_monitor import PersistentDrawdownMonitor
        from controllers.portfolio_management.trading_state import TradingState

        state_file = tmp_path / "trading_state.json"

        with patch.object(TradingState, "TRADING_STATE_PATH", state_file):
            # First, create halted state
            TradingState.set_halted("Test halt")

            # Verify it's halted
            monitor1 = PersistentDrawdownMonitor(initial_equity=Decimal("10000"))
            assert monitor1.state == DrawdownState.HALTED

            # Clear halt
            TradingState.clear_halt()

            # New instance should be able to trade
            monitor2 = PersistentDrawdownMonitor(initial_equity=Decimal("10000"))
            assert monitor2.state == DrawdownState.TRADING
            assert monitor2.is_trading_allowed is True


class TestWarningStateTransition:
    """Test WARNING state doesn't trigger persistence."""

    def test_warning_state_does_not_persist(self, tmp_path):
        """10% drawdown (WARNING) does not persist to file."""
        from controllers.portfolio_management.persistent_drawdown_monitor import PersistentDrawdownMonitor
        from controllers.portfolio_management.trading_state import TradingState

        state_file = tmp_path / "trading_state.json"

        with patch.object(TradingState, "TRADING_STATE_PATH", state_file):
            monitor = PersistentDrawdownMonitor(initial_equity=Decimal("10000"))

            # Trigger 10% drawdown (WARNING, not HALTED)
            state = monitor.update(Decimal("9000"))

        assert state == DrawdownState.WARNING
        # File should not exist (no halt persisted)
        assert not state_file.exists()
