"""Tests for GridTradingV1Controller (STRAT-03).

Requirements covered:
- STRAT-03: Grid trading for ranging markets (ADX < 25)
- Activation based on regime detection
- ATR-based grid spacing (dynamic)
- Breakout exit when ADX rises above threshold
"""
from decimal import Decimal
from typing import Dict
from unittest.mock import MagicMock

import pandas as pd
import pytest

from controllers.portfolio_management.grid_trading_v1 import (
    GridTradingV1Controller,
    GridTradingV1Config,
)


class TestGridTradingV1ADXActivation:
    """Tests for ADX-based grid activation."""

    def test_adx_activation_below_threshold(
        self,
        ranging_candles_df: pd.DataFrame,
        sample_grid_config: Dict,
    ) -> None:
        """Grid trading activates when ADX < 25 (ranging market)."""
        config = GridTradingV1Config(
            connector_name="binance_perpetual",
            trading_pair="LINK-USDT",
            adx_activation_threshold=25.0,
        )
        controller = GridTradingV1Controller(config)

        # Get ADX value from test data (ranging market has ADX < 25)
        adx_value = ranging_candles_df["ADX"].iloc[-1]

        # Should be active when ADX < 25
        assert adx_value < 25.0, f"Test data ADX should be < 25, got {adx_value}"
        assert controller.is_active_regime(adx_value) is True

    def test_adx_activation_above_threshold(
        self,
        trending_candles_df: pd.DataFrame,
        sample_grid_config: Dict,
    ) -> None:
        """Grid trading does NOT activate when ADX > 25 (trending market)."""
        config = GridTradingV1Config(
            connector_name="binance_perpetual",
            trading_pair="LINK-USDT",
            adx_activation_threshold=25.0,
        )
        controller = GridTradingV1Controller(config)

        # Get ADX value from test data (trending market has ADX > 25)
        adx_value = trending_candles_df["ADX"].iloc[-1]

        # Should be inactive when ADX > 25
        assert adx_value > 25.0, f"Test data ADX should be > 25, got {adx_value}"
        assert controller.is_active_regime(adx_value) is False

    def test_adx_threshold_configurable(
        self,
        sample_candles_df: pd.DataFrame,
        sample_grid_config: Dict,
    ) -> None:
        """ADX threshold for activation should be configurable."""
        # Test with custom threshold
        config = GridTradingV1Config(
            connector_name="binance_perpetual",
            trading_pair="LINK-USDT",
            adx_activation_threshold=20.0,  # Custom threshold
        )
        controller = GridTradingV1Controller(config)

        # Verify custom threshold is applied
        assert config.adx_activation_threshold == 20.0

        # Test activation with custom threshold
        assert controller.is_active_regime(19.0) is True  # Below 20
        assert controller.is_active_regime(21.0) is False  # Above 20


class TestGridTradingV1ATRSpacing:
    """Tests for ATR-based dynamic grid spacing."""

    def test_atr_spacing_low_volatility(
        self,
        sample_candles_df: pd.DataFrame,
        sample_grid_config: Dict,
    ) -> None:
        """Grid uses 5 levels in low volatility (ATR/price < 1%)."""
        config = GridTradingV1Config(
            connector_name="binance_perpetual",
            trading_pair="LINK-USDT",
        )
        controller = GridTradingV1Controller(config)

        # Create low volatility DataFrame (ATR/price < 1%)
        df = sample_candles_df.copy()
        mid_price = df["close"].iloc[-1]
        # Set ATR to 0.5% of price (low volatility)
        df["ATR"] = mid_price * 0.005

        params = controller.calculate_grid_params(df)

        # Low volatility should produce 5 levels with 0.5*ATR spacing
        assert params["num_levels"] == 5
        atr = df["ATR"].iloc[-1]
        expected_spacing = atr * 0.5
        assert abs(params["level_spacing"] - expected_spacing) < 0.01

    def test_atr_spacing_high_volatility(
        self,
        sample_candles_df: pd.DataFrame,
        sample_grid_config: Dict,
    ) -> None:
        """Grid uses 3 levels in high volatility (ATR/price > 2%)."""
        config = GridTradingV1Config(
            connector_name="binance_perpetual",
            trading_pair="LINK-USDT",
        )
        controller = GridTradingV1Controller(config)

        # Create high volatility DataFrame (ATR/price > 2%)
        df = sample_candles_df.copy()
        mid_price = df["close"].iloc[-1]
        # Set ATR to 3% of price (high volatility)
        df["ATR"] = mid_price * 0.03

        params = controller.calculate_grid_params(df)

        # High volatility should produce 3 levels with 1.0*ATR spacing
        assert params["num_levels"] == 3
        atr = df["ATR"].iloc[-1]
        expected_spacing = atr * 1.0
        assert abs(params["level_spacing"] - expected_spacing) < 0.01

    def test_atr_spacing_medium_volatility(
        self,
        sample_candles_df: pd.DataFrame,
        sample_grid_config: Dict,
    ) -> None:
        """Grid uses 4 levels in medium volatility (1% < ATR/price < 2%)."""
        config = GridTradingV1Config(
            connector_name="binance_perpetual",
            trading_pair="LINK-USDT",
        )
        controller = GridTradingV1Controller(config)

        # Create medium volatility DataFrame (ATR/price between 1-2%)
        df = sample_candles_df.copy()
        mid_price = df["close"].iloc[-1]
        # Set ATR to 1.5% of price (medium volatility)
        df["ATR"] = mid_price * 0.015

        params = controller.calculate_grid_params(df)

        # Medium volatility should produce 4 levels with 0.75*ATR spacing
        assert params["num_levels"] == 4
        atr = df["ATR"].iloc[-1]
        expected_spacing = atr * 0.75
        assert abs(params["level_spacing"] - expected_spacing) < 0.01


class TestGridTradingV1BreakoutExit:
    """Tests for breakout detection and exit behavior."""

    def test_breakout_exit_adx_rising(
        self,
        trending_candles_df: pd.DataFrame,
        sample_grid_config: Dict,
    ) -> None:
        """Grid closes all positions when ADX rises above exit threshold."""
        from hummingbot.strategy_v2.models.executor_actions import StopExecutorAction

        config = GridTradingV1Config(
            connector_name="binance_perpetual",
            trading_pair="LINK-USDT",
            adx_exit_threshold=30.0,
        )
        controller = GridTradingV1Controller(config)

        # Mock active grid executors
        mock_executor_1 = MagicMock()
        mock_executor_1.id = "grid_executor_1"
        mock_executor_1.is_active = True
        mock_executor_1.config = MagicMock()
        mock_executor_1.config.type = "grid_executor"

        mock_executor_2 = MagicMock()
        mock_executor_2.id = "grid_executor_2"
        mock_executor_2.is_active = True
        mock_executor_2.config = MagicMock()
        mock_executor_2.config.type = "grid_executor"

        controller.executors_info = [mock_executor_1, mock_executor_2]

        # Set ADX above exit threshold
        controller.processed_data["adx"] = 35.0
        controller.processed_data["should_exit"] = True

        actions = controller.determine_executor_actions()

        # Should have 2 StopExecutorAction (one for each executor)
        stop_actions = [a for a in actions if isinstance(a, StopExecutorAction)]
        assert len(stop_actions) == 2

    def test_should_exit_grid_threshold(
        self,
        sample_candles_df: pd.DataFrame,
        sample_grid_config: Dict,
    ) -> None:
        """should_exit_grid() returns True when ADX > exit threshold."""
        config = GridTradingV1Config(
            connector_name="binance_perpetual",
            trading_pair="LINK-USDT",
            adx_exit_threshold=30.0,
        )
        controller = GridTradingV1Controller(config)

        # Test various ADX values against threshold
        assert controller.should_exit_grid(35.0) is True  # Above 30
        assert controller.should_exit_grid(30.1) is True  # Just above 30
        assert controller.should_exit_grid(30.0) is False  # At threshold
        assert controller.should_exit_grid(25.0) is False  # Below threshold


class TestGridTradingV1ExecutorIntegration:
    """Tests for GridExecutor integration."""

    def test_grid_executor_config_generation(
        self,
        sample_candles_df: pd.DataFrame,
        sample_grid_config: Dict,
    ) -> None:
        """Controller generates valid GridExecutorConfig."""
        from hummingbot.strategy_v2.executors.grid_executor.data_types import GridExecutorConfig

        config = GridTradingV1Config(
            connector_name="binance_perpetual",
            trading_pair="LINK-USDT",
            total_amount_quote=Decimal("500"),
            leverage=10,
        )
        controller = GridTradingV1Controller(config)

        # Calculate grid params
        params = controller.calculate_grid_params(sample_candles_df)
        mid_price = sample_candles_df["close"].iloc[-1]

        # Build executor config
        executor_config = controller.build_grid_executor_config(
            mid_price=Decimal(str(mid_price)),
            params=params
        )

        # Verify GridExecutorConfig is valid
        assert isinstance(executor_config, GridExecutorConfig)
        assert executor_config.connector_name == "binance_perpetual"
        assert executor_config.trading_pair == "LINK-USDT"
        assert executor_config.total_amount_quote == Decimal("500")
        assert executor_config.leverage == 10

        # Grid should span around mid_price
        assert executor_config.start_price < Decimal(str(mid_price))
        assert executor_config.end_price > Decimal(str(mid_price))

        # Max open orders should match num_levels
        assert executor_config.max_open_orders == params["num_levels"]

    def test_grid_executor_price_bounds(
        self,
        sample_candles_df: pd.DataFrame,
        sample_grid_config: Dict,
    ) -> None:
        """Grid boundaries derived from current price and ATR."""
        config = GridTradingV1Config(
            connector_name="binance_perpetual",
            trading_pair="LINK-USDT",
        )
        controller = GridTradingV1Controller(config)

        # Calculate grid params
        params = controller.calculate_grid_params(sample_candles_df)

        # Verify price bounds are ATR-based
        mid_price = params["mid_price"]
        num_levels = params["num_levels"]
        level_spacing = params["level_spacing"]

        # start_price should be mid_price - (num_levels * level_spacing)
        expected_start = mid_price - (num_levels * level_spacing)
        assert abs(params["start_price"] - expected_start) < 0.01

        # end_price should be mid_price + (num_levels * level_spacing)
        expected_end = mid_price + (num_levels * level_spacing)
        assert abs(params["end_price"] - expected_end) < 0.01
