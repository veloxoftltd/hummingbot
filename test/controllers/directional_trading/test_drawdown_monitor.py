"""Tests for DrawdownMonitor state machine (RISK-04).

Tests cover drawdown monitoring and trading halt system:
- Peak equity tracking
- Drawdown percentage calculation
- State transitions (TRADING -> WARNING -> HALTED)
- Resume from HALTED when recovered

User Decisions (from 02-CONTEXT.md):
- Drawdown = (peak_equity - current_equity) / peak_equity
- Alert threshold: 10% drawdown (WARNING state)
- Halt threshold: 20% drawdown (HALTED state - stop all new trades)
- Resume threshold: 10% drawdown (resume trading when recovered)
- Binary stop/go - no position reduction at intermediate levels
- Track all-time high equity (peak)
"""
import pytest
from decimal import Decimal

from controllers.directional_trading.risk_utils.drawdown_monitor import (
    DrawdownMonitor,
    DrawdownState,
)


class TestDrawdownStateInitialization:
    """Test DrawdownMonitor initial state (RISK-04)."""

    def test_initial_state_trading(self):
        """DrawdownMonitor starts in TRADING state."""
        monitor = DrawdownMonitor(initial_equity=Decimal("10000"))

        assert monitor.state == DrawdownState.TRADING
        assert monitor.peak_equity == Decimal("10000")
        assert monitor.drawdown_pct == Decimal("0")


class TestPeakEquityTracking:
    """Test peak equity tracking (RISK-04)."""

    def test_peak_equity_tracking_increase(self):
        """Peak equity updates when equity increases."""
        monitor = DrawdownMonitor(initial_equity=Decimal("10000"))

        monitor.update(Decimal("10500"))

        assert monitor.peak_equity == Decimal("10500")

    def test_peak_equity_no_update_on_decrease(self):
        """Peak equity does not decrease when equity drops."""
        monitor = DrawdownMonitor(initial_equity=Decimal("10500"))

        monitor.update(Decimal("10200"))

        assert monitor.peak_equity == Decimal("10500")

    def test_persistence_peak_equity(self):
        """Peak equity persists across multiple updates - stays at max."""
        monitor = DrawdownMonitor(initial_equity=Decimal("10000"))

        # Sequence: up, down, up, down
        for equity in [10500, 10200, 10800, 9500]:
            monitor.update(Decimal(str(equity)))

        assert monitor.peak_equity == Decimal("10800")


class TestDrawdownCalculation:
    """Test drawdown percentage calculation (RISK-04)."""

    def test_drawdown_calculation(self):
        """Drawdown = (peak - current) / peak."""
        monitor = DrawdownMonitor(initial_equity=Decimal("10000"))

        monitor.update(Decimal("9000"))

        # (10000 - 9000) / 10000 = 0.10
        assert monitor.drawdown_pct == Decimal("0.1")

    def test_drawdown_zero_at_peak(self):
        """Drawdown is 0% when at peak equity."""
        monitor = DrawdownMonitor(initial_equity=Decimal("10000"))

        assert monitor.drawdown_pct == Decimal("0")

    def test_drawdown_calculation_precision(self):
        """Drawdown calculation maintains precision with Decimal."""
        monitor = DrawdownMonitor(initial_equity=Decimal("1000"))

        monitor.update(Decimal("850"))

        # (1000 - 850) / 1000 = 0.15
        expected = Decimal("150") / Decimal("1000")
        assert monitor.drawdown_pct == expected


class TestDrawdownStateTransitions:
    """Test drawdown state machine transitions (RISK-04)."""

    def test_state_transition_to_warning(self):
        """Transition to WARNING at 10% drawdown."""
        monitor = DrawdownMonitor(initial_equity=Decimal("10000"))

        state = monitor.update(Decimal("9000"))  # 10% drawdown

        assert state == DrawdownState.WARNING
        assert monitor.state == DrawdownState.WARNING

    def test_state_stays_trading_below_10pct(self):
        """State remains TRADING below 10% drawdown."""
        monitor = DrawdownMonitor(initial_equity=Decimal("10000"))

        state = monitor.update(Decimal("9100"))  # 9% drawdown

        assert state == DrawdownState.TRADING

    def test_state_transition_to_halted(self):
        """Transition to HALTED at 20% drawdown."""
        monitor = DrawdownMonitor(initial_equity=Decimal("10000"))

        state = monitor.update(Decimal("8000"))  # 20% drawdown

        assert state == DrawdownState.HALTED
        assert monitor.state == DrawdownState.HALTED

    def test_no_intermediate_reduction(self):
        """No position reduction at intermediate levels (15%)."""
        monitor = DrawdownMonitor(initial_equity=Decimal("10000"))

        state = monitor.update(Decimal("8500"))  # 15% drawdown

        # At 15%, we're in WARNING - not HALTED
        # Binary stop/go - no intermediate position reduction
        assert state == DrawdownState.WARNING
        assert monitor.is_trading_allowed is True

    def test_resume_from_halted(self):
        """Resume when drawdown recovers to <= 10%."""
        monitor = DrawdownMonitor(initial_equity=Decimal("10000"))

        # First, get into HALTED state
        monitor.update(Decimal("8000"))  # 20% drawdown
        assert monitor.state == DrawdownState.HALTED

        # Recover to 9% drawdown (peak is still 10000)
        state = monitor.update(Decimal("9100"))

        assert state == DrawdownState.TRADING
        assert monitor.is_trading_allowed is True

    def test_halted_stays_halted_above_resume_threshold(self):
        """HALTED state persists until drawdown <= resume_threshold."""
        monitor = DrawdownMonitor(initial_equity=Decimal("10000"))

        # Get into HALTED
        monitor.update(Decimal("8000"))
        assert monitor.state == DrawdownState.HALTED

        # Recover to 12% drawdown - still above resume threshold (10%)
        state = monitor.update(Decimal("8800"))

        assert state == DrawdownState.HALTED
        assert monitor.is_trading_allowed is False


class TestHaltBehavior:
    """Test trading halt behavior (RISK-04)."""

    def test_halt_blocks_new_trades(self):
        """HALTED state blocks new trades via is_trading_allowed."""
        monitor = DrawdownMonitor(initial_equity=Decimal("10000"))

        monitor.update(Decimal("7500"))  # 25% drawdown

        assert monitor.state == DrawdownState.HALTED
        assert monitor.is_trading_allowed is False

    def test_warning_allows_trades(self):
        """WARNING state still allows new trades."""
        monitor = DrawdownMonitor(initial_equity=Decimal("10000"))

        monitor.update(Decimal("9000"))  # 10% drawdown

        assert monitor.state == DrawdownState.WARNING
        assert monitor.is_trading_allowed is True

    def test_trading_allows_trades(self):
        """TRADING state allows trades (base case)."""
        monitor = DrawdownMonitor(initial_equity=Decimal("10000"))

        assert monitor.state == DrawdownState.TRADING
        assert monitor.is_trading_allowed is True


class TestEdgeCases:
    """Test edge cases for DrawdownMonitor."""

    def test_zero_initial_equity(self):
        """Handle zero initial equity gracefully."""
        monitor = DrawdownMonitor(initial_equity=Decimal("0"))

        # With zero peak, drawdown calculation should return 0 (not divide by zero)
        assert monitor.drawdown_pct == Decimal("0")

    def test_default_thresholds(self):
        """Default thresholds match user decisions."""
        monitor = DrawdownMonitor(initial_equity=Decimal("10000"))

        assert monitor.alert_threshold == Decimal("0.1")  # 10%
        assert monitor.halt_threshold == Decimal("0.2")  # 20%
        assert monitor.resume_threshold == Decimal("0.1")  # 10%

    def test_custom_thresholds(self):
        """Custom thresholds are applied correctly."""
        monitor = DrawdownMonitor(
            initial_equity=Decimal("10000"),
            alert_threshold=0.05,  # 5%
            halt_threshold=0.15,  # 15%
            resume_threshold=0.05,  # 5%
        )

        # 10% drawdown should trigger HALTED with custom thresholds
        state = monitor.update(Decimal("8500"))  # 15% drawdown

        assert state == DrawdownState.HALTED

    def test_none_initial_equity(self):
        """Handle None initial equity - starts at zero."""
        monitor = DrawdownMonitor(initial_equity=None)

        assert monitor.peak_equity == Decimal("0")

        # First update establishes peak
        monitor.update(Decimal("10000"))
        assert monitor.peak_equity == Decimal("10000")
