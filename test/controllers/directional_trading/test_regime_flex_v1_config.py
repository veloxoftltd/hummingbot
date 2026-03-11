"""Tests for RegimeFlexV1 risk management config and initialization.

NOTE: These tests require the full hummingbot environment with Cython extensions.
In environments without Cython compilation, tests are skipped automatically.
The implementation is verified via source code analysis in plan execution.
"""
import pytest
from decimal import Decimal

# Import risk_utils directly (pure Python - always works)
from controllers.directional_trading.risk_utils import (
    DrawdownMonitor,
    DrawdownState,
    ATRBarrierConfig,
    calculate_half_kelly,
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

class TestRiskUtilsIntegration:
    """Test risk utilities are correctly configured for RegimeFlexV1 integration."""

    def test_drawdown_monitor_default_thresholds(self):
        """DrawdownMonitor can be initialized with RegimeFlexV1 default values."""
        # These are the defaults from RegimeFlexV1ControllerConfig
        monitor = DrawdownMonitor(
            alert_threshold=0.10,  # 10% alert
            halt_threshold=0.20,   # 20% halt
            resume_threshold=0.10, # 10% resume
        )
        assert monitor.state == DrawdownState.TRADING
        assert monitor.is_trading_allowed

    def test_atr_barrier_config_defaults(self):
        """ATRBarrierConfig can be initialized with RegimeFlexV1 default values."""
        # These are the defaults from RegimeFlexV1ControllerConfig
        config = ATRBarrierConfig(
            atr_length=14,
            stop_loss_atr_mult=2.0,
            take_profit_rr_ratio=2.0,
            trailing_delta_atr_mult=1.5,
        )
        assert config.stop_loss_atr_mult == 2.0
        assert config.take_profit_rr_ratio == 2.0

    def test_kelly_fraction_with_defaults(self):
        """Kelly fraction = 12.5% with Phase 1 backtest params."""
        # RegimeFlexV1 defaults: win_rate=0.5, rr_ratio=2.0, kelly_fraction=0.5
        kelly = calculate_half_kelly(
            win_rate=0.50,
            reward_risk_ratio=2.0,
            kelly_fraction=0.5,
        )
        # Full Kelly = (0.5 * 2 - 0.5) / 2 = 0.25, Half Kelly = 0.125
        assert abs(kelly - 0.125) < 0.001


# =============================================================================
# Tests that require controller import
# =============================================================================

@pytest.mark.skipif(not CONTROLLER_AVAILABLE, reason="hummingbot Cython extensions not compiled")
class TestRiskConfig:
    """Test risk management configuration fields."""

    def test_config_has_atr_barrier_fields(self):
        """Config has ATR barrier parameters."""
        config = RegimeFlexV1ControllerConfig(
            connector_name="binance",
            trading_pair="BTC-USDT",
        )
        assert hasattr(config, "atr_barrier_length")
        assert hasattr(config, "stop_loss_atr_mult")
        assert hasattr(config, "take_profit_rr_ratio")
        assert hasattr(config, "trailing_delta_atr_mult")

    def test_config_has_kelly_fields(self):
        """Config has Kelly sizing parameters."""
        config = RegimeFlexV1ControllerConfig(
            connector_name="binance",
            trading_pair="BTC-USDT",
        )
        assert hasattr(config, "kelly_win_rate")
        assert hasattr(config, "kelly_rr_ratio")
        assert hasattr(config, "kelly_fraction")

    def test_config_has_drawdown_fields(self):
        """Config has drawdown threshold parameters."""
        config = RegimeFlexV1ControllerConfig(
            connector_name="binance",
            trading_pair="BTC-USDT",
        )
        assert hasattr(config, "drawdown_alert_threshold")
        assert hasattr(config, "drawdown_halt_threshold")
        assert hasattr(config, "drawdown_resume_threshold")

    def test_config_defaults_match_user_decisions(self):
        """Defaults match user decisions from CONTEXT.md."""
        config = RegimeFlexV1ControllerConfig(
            connector_name="binance",
            trading_pair="BTC-USDT",
        )
        # User decision: 2x ATR stop loss
        assert config.stop_loss_atr_mult == 2.0
        # User decision: 2:1 R:R ratio
        assert config.take_profit_rr_ratio == 2.0
        # User decision: Half Kelly (0.5)
        assert config.kelly_fraction == 0.5
        # User decision: 20% halt threshold
        assert config.drawdown_halt_threshold == 0.20


@pytest.mark.skipif(not CONTROLLER_AVAILABLE, reason="hummingbot Cython extensions not compiled")
class TestRiskInitialization:
    """Test risk component initialization in controller."""

    def test_controller_initializes_drawdown_monitor(self):
        """Controller has drawdown_monitor attribute."""
        config = RegimeFlexV1ControllerConfig(
            connector_name="binance",
            trading_pair="BTC-USDT",
        )
        controller = RegimeFlexV1Controller(config)
        assert hasattr(controller, "drawdown_monitor")
        assert isinstance(controller.drawdown_monitor, DrawdownMonitor)

    def test_controller_initializes_atr_config(self):
        """Controller has atr_barrier_config attribute."""
        config = RegimeFlexV1ControllerConfig(
            connector_name="binance",
            trading_pair="BTC-USDT",
        )
        controller = RegimeFlexV1Controller(config)
        assert hasattr(controller, "atr_barrier_config")
        assert isinstance(controller.atr_barrier_config, ATRBarrierConfig)

    def test_controller_calculates_kelly_fraction(self):
        """Kelly fraction = 12.5% with default params (50% win, 2:1 R:R, Half Kelly)."""
        config = RegimeFlexV1ControllerConfig(
            connector_name="binance",
            trading_pair="BTC-USDT",
            kelly_win_rate=0.50,
            kelly_rr_ratio=2.0,
            kelly_fraction=0.5,
        )
        controller = RegimeFlexV1Controller(config)
        # Full Kelly = (0.5 * 2 - 0.5) / 2 = 0.25, Half Kelly = 0.125
        assert abs(controller.kelly_position_fraction - 0.125) < 0.001
