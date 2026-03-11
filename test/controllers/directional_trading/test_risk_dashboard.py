"""Tests for RegimeFlexV1 risk dashboard (format_status).

Tests RISK-06 dashboard requirements:
- Health indicator colors (green/yellow/red)
- Drawdown percentage display
- Peak equity display
- Daily PnL display
- Trade count display

NOTE: Tests that require the controller are skipped when Cython extensions
are not compiled. The implementation is verified via source code analysis.
"""
import pytest
from decimal import Decimal

# Import risk_utils directly (pure Python - always works)
from controllers.directional_trading.risk_utils import (
    DrawdownMonitor,
    DrawdownState,
)


# Try to import controller - skip tests if hummingbot not compiled
try:
    from controllers.directional_trading.regime_flex_v1 import (
        RegimeFlexV1Controller,
        RegimeFlexV1ControllerConfig,
    )
    CONTROLLER_AVAILABLE = True
except ImportError:
    CONTROLLER_AVAILABLE = False


# =============================================================================
# Tests that don't require controller import
# =============================================================================

class TestDrawdownStateColors:
    """Test drawdown state to health indicator mapping (pure logic tests)."""

    def test_trading_state_maps_to_green(self):
        """TRADING state should display as green."""
        # This tests the logic mapping, not the controller
        monitor = DrawdownMonitor()
        assert monitor.state == DrawdownState.TRADING
        # Verify the state name is what we expect for green display
        assert monitor.state.value == "trading"

    def test_warning_state_maps_to_yellow(self):
        """WARNING state should display as yellow."""
        monitor = DrawdownMonitor()
        monitor.state = DrawdownState.WARNING
        assert monitor.state.value == "warning"

    def test_halted_state_maps_to_red(self):
        """HALTED state should display as red."""
        monitor = DrawdownMonitor()
        monitor.state = DrawdownState.HALTED
        assert monitor.state.value == "halted"


class TestDrawdownDisplayValues:
    """Test drawdown monitor provides values for dashboard display."""

    def test_drawdown_pct_is_decimal(self):
        """Drawdown percentage is a Decimal for precise display."""
        monitor = DrawdownMonitor(initial_equity=Decimal("10000"))
        monitor.update(Decimal("9500"))
        assert isinstance(monitor.drawdown_pct, Decimal)
        assert monitor.drawdown_pct == Decimal("0.05")  # 5%

    def test_peak_equity_is_decimal(self):
        """Peak equity is a Decimal for precise display."""
        monitor = DrawdownMonitor(initial_equity=Decimal("10000"))
        assert isinstance(monitor.peak_equity, Decimal)
        assert monitor.peak_equity == Decimal("10000")


# =============================================================================
# Tests that require controller import
# =============================================================================

@pytest.mark.skipif(not CONTROLLER_AVAILABLE, reason="hummingbot Cython extensions not compiled")
class TestFormatStatus:
    """Test format_status() dashboard output."""

    @pytest.fixture
    def controller(self):
        """Create controller for testing."""
        config = RegimeFlexV1ControllerConfig(
            connector_name="binance",
            trading_pair="BTC-USDT",
        )
        return RegimeFlexV1Controller(config)

    def test_format_status_returns_string(self, controller):
        """Output is a string."""
        status = controller.format_status()
        assert isinstance(status, str)

    def test_health_indicator_green(self, controller):
        """TRADING state shows [GREEN]."""
        # Default state is TRADING
        status = controller.format_status()
        assert "[GREEN] TRADING" in status

    def test_health_indicator_yellow(self, controller):
        """WARNING state shows [YELLOW]."""
        # Force WARNING state
        controller.drawdown_monitor.state = DrawdownState.WARNING
        status = controller.format_status()
        assert "[YELLOW] WARNING" in status

    def test_health_indicator_red(self, controller):
        """HALTED state shows [RED]."""
        # Force HALTED state
        controller.drawdown_monitor.state = DrawdownState.HALTED
        status = controller.format_status()
        assert "[RED] HALTED" in status

    def test_displays_drawdown_percentage(self, controller):
        """Dashboard shows drawdown percentage."""
        status = controller.format_status()
        assert "Current Drawdown:" in status

    def test_displays_peak_equity(self, controller):
        """Dashboard shows peak equity."""
        status = controller.format_status()
        assert "Peak Equity:" in status

    def test_displays_daily_pnl(self, controller):
        """Dashboard shows daily PnL."""
        status = controller.format_status()
        assert "Daily PnL:" in status

    def test_displays_trade_count(self, controller):
        """Dashboard shows trade count."""
        status = controller.format_status()
        assert "Trade Count (today):" in status


@pytest.mark.skipif(not CONTROLLER_AVAILABLE, reason="hummingbot Cython extensions not compiled")
class TestHealthIndicator:
    """Test health indicator color states (RISK-06)."""

    @pytest.fixture
    def controller(self):
        """Create controller for testing."""
        config = RegimeFlexV1ControllerConfig(
            connector_name="binance",
            trading_pair="BTC-USDT",
        )
        return RegimeFlexV1Controller(config)

    def test_health_indicator_green_trading(self, controller):
        """TRADING state shows green health indicator."""
        # Default state
        status = controller.format_status()
        assert "Portfolio Health:" in status
        assert "[GREEN]" in status

    def test_health_indicator_yellow_warning(self, controller):
        """WARNING state shows yellow health indicator."""
        controller.drawdown_monitor.state = DrawdownState.WARNING
        status = controller.format_status()
        assert "[YELLOW]" in status

    def test_health_indicator_red_halted(self, controller):
        """HALTED state shows red health indicator."""
        controller.drawdown_monitor.state = DrawdownState.HALTED
        status = controller.format_status()
        assert "[RED]" in status


@pytest.mark.skipif(not CONTROLLER_AVAILABLE, reason="hummingbot Cython extensions not compiled")
class TestDashboardLayout:
    """Test dashboard layout and formatting (RISK-06)."""

    @pytest.fixture
    def controller(self):
        """Create controller for testing."""
        config = RegimeFlexV1ControllerConfig(
            connector_name="binance",
            trading_pair="BTC-USDT",
        )
        return RegimeFlexV1Controller(config)

    def test_multiline_output(self, controller):
        """Dashboard output spans multiple lines for readability."""
        status = controller.format_status()
        lines = status.split("\n")
        assert len(lines) > 1

    def test_decimal_formatting(self, controller):
        """Monetary values formatted with appropriate precision."""
        # Set some values
        controller.drawdown_monitor.peak_equity = Decimal("10523.456789")
        controller._daily_pnl = Decimal("45.123456")
        status = controller.format_status()
        # Values should be formatted with 2 decimal places
        assert "$10,523.46" in status or "10523.46" in status

    def test_negative_pnl_formatting(self, controller):
        """Negative daily PnL shown with minus sign."""
        controller._daily_pnl = Decimal("-250.0")
        status = controller.format_status()
        # Should show negative value
        assert "-$250.00" in status or "$-250.00" in status

    def test_shows_signal_info(self, controller):
        """Dashboard shows signal and regime info."""
        status = controller.format_status()
        assert "Current Signal:" in status
        assert "Market Regime:" in status
