"""
Test LIMIT_MAKER entry configuration for EXEC-01.

TDD tests for RegimeFlexV1 LIMIT_MAKER entry orders with market fallback.

Per user decisions:
- Entry: LIMIT_MAKER (0.02% fee vs 0.04% taker)
- Stop loss: MARKET (guaranteed fill, critical for risk)
- Take profit: LIMIT (at target price)
- Entry timeout: 15 seconds before market fallback
"""
import pytest
from decimal import Decimal
from unittest.mock import MagicMock, patch

from hummingbot.core.data_type.common import OrderType


class TestLimitMakerConfig:
    """Test LIMIT_MAKER configuration parameters in RegimeFlexV1ControllerConfig."""

    def test_entry_order_type_default_is_limit_maker(self):
        """Config default entry_order_type should be LIMIT_MAKER."""
        from controllers.directional_trading.regime_flex_v1 import (
            RegimeFlexV1ControllerConfig,
        )

        config = RegimeFlexV1ControllerConfig(
            connector_name="binance_perpetual",
            trading_pair="ETH-USDT",
        )
        assert config.entry_order_type == "LIMIT_MAKER"

    def test_entry_timeout_default_is_15_seconds(self):
        """Config default entry_timeout_seconds should be 15."""
        from controllers.directional_trading.regime_flex_v1 import (
            RegimeFlexV1ControllerConfig,
        )

        config = RegimeFlexV1ControllerConfig(
            connector_name="binance_perpetual",
            trading_pair="ETH-USDT",
        )
        assert config.entry_timeout_seconds == 15

    def test_stop_loss_order_type_default_is_market(self):
        """Config default stop_loss_order_type should be MARKET."""
        from controllers.directional_trading.regime_flex_v1 import (
            RegimeFlexV1ControllerConfig,
        )

        config = RegimeFlexV1ControllerConfig(
            connector_name="binance_perpetual",
            trading_pair="ETH-USDT",
        )
        assert config.stop_loss_order_type == "MARKET"

    def test_take_profit_order_type_default_is_limit(self):
        """Config default take_profit_order_type should be LIMIT."""
        from controllers.directional_trading.regime_flex_v1 import (
            RegimeFlexV1ControllerConfig,
        )

        config = RegimeFlexV1ControllerConfig(
            connector_name="binance_perpetual",
            trading_pair="ETH-USDT",
        )
        assert config.take_profit_order_type == "LIMIT"


class TestTripleBarrierConfig:
    """Test TripleBarrierConfig generation with correct order types."""

    def _create_controller_with_mocks(self):
        """Create a controller with mocked dependencies."""
        try:
            from controllers.directional_trading.regime_flex_v1 import (
                RegimeFlexV1Controller,
                RegimeFlexV1ControllerConfig,
            )

            config = RegimeFlexV1ControllerConfig(
                connector_name="binance_perpetual",
                trading_pair="ETH-USDT",
            )

            # Create controller instance by bypassing normal __init__
            controller = object.__new__(RegimeFlexV1Controller)
            controller.config = config
            controller.processed_data = {
                "stop_loss": Decimal("0.02"),
                "take_profit": Decimal("0.04"),
                "trailing_stop": None,
            }
            return controller

        except ImportError:
            pytest.skip("Cython extensions not compiled")

    def test_get_triple_barrier_config_exists(self):
        """Controller should have get_triple_barrier_config method."""
        controller = self._create_controller_with_mocks()
        assert hasattr(controller, "get_triple_barrier_config")

    def test_triple_barrier_open_order_type_is_limit_maker(self):
        """TripleBarrierConfig.open_order_type should be LIMIT_MAKER."""
        controller = self._create_controller_with_mocks()
        barrier_config = controller.get_triple_barrier_config()
        assert barrier_config.open_order_type == OrderType.LIMIT_MAKER

    def test_triple_barrier_stop_loss_type_is_market(self):
        """TripleBarrierConfig.stop_loss_order_type should be MARKET."""
        controller = self._create_controller_with_mocks()
        barrier_config = controller.get_triple_barrier_config()
        assert barrier_config.stop_loss_order_type == OrderType.MARKET

    def test_triple_barrier_take_profit_type_is_limit(self):
        """TripleBarrierConfig.take_profit_order_type should be LIMIT."""
        controller = self._create_controller_with_mocks()
        barrier_config = controller.get_triple_barrier_config()
        assert barrier_config.take_profit_order_type == OrderType.LIMIT

    def test_triple_barrier_time_limit_is_entry_timeout(self):
        """TripleBarrierConfig.time_limit should match entry_timeout_seconds."""
        controller = self._create_controller_with_mocks()
        barrier_config = controller.get_triple_barrier_config()
        assert barrier_config.time_limit == 15

    def test_triple_barrier_time_limit_order_type_is_market(self):
        """TripleBarrierConfig.time_limit_order_type should be MARKET (fallback)."""
        controller = self._create_controller_with_mocks()
        barrier_config = controller.get_triple_barrier_config()
        assert barrier_config.time_limit_order_type == OrderType.MARKET
