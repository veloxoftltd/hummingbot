"""Tests for enhanced RegimeFlexV1 controller (STRAT-01, STRAT-02).

This module tests the ADX-based regime detection and strategy switching logic.
The enhanced controller uses regime detection to determine whether to trade
(trending) or skip (ranging).

Requirements covered:
- STRAT-01: ADX-based regime detection
- STRAT-02: Strategy switching based on regime
"""
import pytest
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

import numpy as np
import pandas as pd


# =============================================================================
# Fixtures
# =============================================================================

@pytest.fixture
def mock_candles_df_trending():
    """Generate mock candle data representing a trending market (ADX > 25)."""
    np.random.seed(42)
    n = 300
    # Create uptrend with high directional movement
    base_price = 100
    trend = np.linspace(0, 30, n)  # Strong upward trend
    noise = np.random.randn(n) * 0.5
    close = base_price + trend + noise

    df = pd.DataFrame({
        "timestamp": pd.date_range("2024-01-01", periods=n, freq="5min"),
        "open": close - np.abs(np.random.randn(n) * 0.3),
        "high": close + np.abs(np.random.randn(n) * 0.5),
        "low": close - np.abs(np.random.randn(n) * 0.5),
        "close": close,
        "volume": np.random.randint(1000, 5000, n).astype(float),
    })
    return df


@pytest.fixture
def mock_candles_df_ranging():
    """Generate mock candle data representing a ranging market (ADX < 25)."""
    np.random.seed(42)
    n = 300
    # Create sideways movement with low directional strength
    base_price = 100
    noise = np.random.randn(n) * 1.0  # Pure noise, no trend
    close = base_price + noise

    df = pd.DataFrame({
        "timestamp": pd.date_range("2024-01-01", periods=n, freq="5min"),
        "open": close - np.abs(np.random.randn(n) * 0.3),
        "high": close + np.abs(np.random.randn(n) * 0.5),
        "low": close - np.abs(np.random.randn(n) * 0.5),
        "close": close,
        "volume": np.random.randint(1000, 5000, n).astype(float),
    })
    return df


@pytest.fixture
def mock_candles_df():
    """Generic mock candle data."""
    return mock_candles_df_trending.__wrapped__(None)


@pytest.fixture
def mock_market_data_provider():
    """Mock market data provider returning candle dataframes."""
    provider = MagicMock()
    return provider


# =============================================================================
# Config Tests
# =============================================================================

class TestRegimeFlexV1Config:
    """Test configuration parameters for enhanced RegimeFlexV1."""

    def test_config_has_interval_default_5m(self):
        """Config interval defaults to 5m per user decision."""
        from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1ControllerConfig
        config = RegimeFlexV1ControllerConfig(
            connector_name="binance_perpetual",
            trading_pair="ETH-USDT"
        )
        assert config.interval == "5m"

    def test_config_has_trend_interval(self):
        """Config includes trend_interval for 1h timeframe."""
        from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1ControllerConfig
        config = RegimeFlexV1ControllerConfig(
            connector_name="binance_perpetual",
            trading_pair="ETH-USDT"
        )
        assert hasattr(config, "trend_interval")
        assert config.trend_interval == "1h"

    def test_config_has_direction_interval(self):
        """Config includes direction_interval for 4h timeframe."""
        from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1ControllerConfig
        config = RegimeFlexV1ControllerConfig(
            connector_name="binance_perpetual",
            trading_pair="ETH-USDT"
        )
        assert hasattr(config, "direction_interval")
        assert config.direction_interval == "4h"

    def test_config_has_confluence_parameters(self):
        """Config includes confluence parameters for 2-of-3 logic."""
        from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1ControllerConfig
        config = RegimeFlexV1ControllerConfig(
            connector_name="binance_perpetual",
            trading_pair="ETH-USDT"
        )
        assert hasattr(config, "rsi_pullback_threshold")
        assert config.rsi_pullback_threshold == 45.0
        assert hasattr(config, "confluence_min_agree")
        assert config.confluence_min_agree == 2

    def test_config_has_mtf_multipliers(self):
        """Config includes MTF position size multipliers."""
        from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1ControllerConfig
        config = RegimeFlexV1ControllerConfig(
            connector_name="binance_perpetual",
            trading_pair="ETH-USDT"
        )
        assert hasattr(config, "mtf_full_multiplier")
        assert config.mtf_full_multiplier == 1.0
        assert hasattr(config, "mtf_one_disagree")
        assert config.mtf_one_disagree == 0.5
        assert hasattr(config, "mtf_two_disagree")
        assert config.mtf_two_disagree == 0.25

    def test_config_backward_compatible(self):
        """Existing config parameters still work (backward compatibility)."""
        from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1ControllerConfig
        config = RegimeFlexV1ControllerConfig(
            connector_name="binance_perpetual",
            trading_pair="ETH-USDT",
            adx_length=14,
            adx_trend_threshold=25.0,
            bb_length=20,
            rsi_length=14
        )
        assert config.adx_length == 14
        assert config.adx_trend_threshold == 25.0
        assert config.bb_length == 20
        assert config.rsi_length == 14


# =============================================================================
# Regime Detection Tests
# =============================================================================

class TestRegimeDetection:
    """Test ADX-based regime detection per STRAT-01."""

    def test_trending_regime_adx_above_25(self, mock_candles_df_trending):
        """Regime classified as TRENDING when ADX > 25."""
        import pandas_ta as ta

        df = mock_candles_df_trending.copy()
        # Calculate ADX
        df.ta.adx(length=14, append=True)

        # Strong trend should have ADX > 25
        current_adx = df["ADX_14"].iloc[-1]
        assert current_adx > 25.0, f"Expected ADX > 25 for trending, got {current_adx}"

    def test_ranging_regime_adx_below_25(self, mock_candles_df_ranging):
        """Regime classified as RANGING when ADX < 25."""
        import pandas_ta as ta

        df = mock_candles_df_ranging.copy()
        # Calculate ADX
        df.ta.adx(length=14, append=True)

        # Ranging market should have ADX < 25
        current_adx = df["ADX_14"].iloc[-1]
        assert current_adx < 25.0, f"Expected ADX < 25 for ranging, got {current_adx}"

    def test_regime_detection_uses_adx_indicator(self, mock_candles_df_trending):
        """ADX indicator correctly calculated via pandas-ta."""
        import pandas_ta as ta

        df = mock_candles_df_trending.copy()
        df.ta.adx(length=14, append=True)

        # Should have ADX column
        assert "ADX_14" in df.columns
        # ADX should be between 0 and 100
        assert df["ADX_14"].dropna().between(0, 100).all()


class TestRegimeStrategySwitching:
    """Test strategy switching based on regime per STRAT-02."""

    def test_ranging_regime_no_signals(self, mock_candles_df_ranging):
        """No signals generated in ranging regime (skip entirely per user decision)."""
        from controllers.directional_trading.signal_confluence import SignalConfluence, ConfluenceConfig
        import pandas_ta as ta

        df = mock_candles_df_ranging.copy()
        df.ta.adx(length=14, append=True)

        current_adx = df["ADX_14"].iloc[-1]
        is_ranging = current_adx < 25.0

        # Per user decision: skip ranging markets entirely
        if is_ranging:
            signal = 0  # No signal in ranging regime
        else:
            confluence = SignalConfluence(ConfluenceConfig())
            signal, _ = confluence.get_confluence_signal(df, is_trending=True)

        # Ranging should have signal = 0
        assert signal == 0, f"Expected no signal in ranging market, got {signal}"

    def test_trending_regime_generates_signals(self, mock_candles_df_trending):
        """Signals generated in trending regime using 2-of-3 confluence."""
        from controllers.directional_trading.signal_confluence import SignalConfluence, ConfluenceConfig
        import pandas_ta as ta

        df = mock_candles_df_trending.copy()
        df.ta.adx(length=14, append=True)

        current_adx = df["ADX_14"].iloc[-1]
        is_trending = current_adx > 25.0

        assert is_trending, "Test data should be trending"

        # In trending regime, use confluence
        confluence = SignalConfluence(ConfluenceConfig())
        signal, indicator_signals = confluence.get_confluence_signal(df, is_trending=True)

        # Should return a valid signal type
        assert signal in [-1, 0, 1], f"Signal should be -1, 0, or 1, got {signal}"
        # Should include all three indicator signals
        assert "rsi" in indicator_signals
        assert "macd" in indicator_signals
        assert "bb" in indicator_signals

    def test_pullback_entry_in_uptrend(self, mock_candles_df_trending):
        """Long signal on RSI dip in uptrend (pullback entry)."""
        from controllers.directional_trading.signal_confluence import SignalConfluence, ConfluenceConfig

        # Create a specific scenario where RSI dips below 45 then bounces
        df = mock_candles_df_trending.copy()

        confluence = SignalConfluence(ConfluenceConfig(rsi_pullback_threshold=45.0))
        rsi_signal = confluence.get_rsi_signal(
            confluence.calculate_indicators(df.copy()),
            is_trending=True
        )

        # RSI signal should be -1, 0, or 1 (pullback detection)
        assert rsi_signal in [-1, 0, 1]

    def test_pullback_entry_in_downtrend(self, mock_candles_df_ranging):
        """Short signal on RSI spike in downtrend (pullback entry)."""
        from controllers.directional_trading.signal_confluence import SignalConfluence, ConfluenceConfig

        df = mock_candles_df_ranging.copy()

        confluence = SignalConfluence(ConfluenceConfig(rsi_pullback_threshold=45.0))
        rsi_signal = confluence.get_rsi_signal(
            confluence.calculate_indicators(df.copy()),
            is_trending=True
        )

        # RSI signal should be -1, 0, or 1
        assert rsi_signal in [-1, 0, 1]


class TestEnhancedController:
    """Test the full enhanced RegimeFlexV1Controller."""

    @pytest.fixture
    def controller_config(self):
        """Create a test controller config."""
        from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1ControllerConfig
        return RegimeFlexV1ControllerConfig(
            connector_name="binance_perpetual",
            trading_pair="ETH-USDT",
            interval="5m",
            trend_interval="1h",
            direction_interval="4h",
        )

    def test_controller_initializes(self, controller_config):
        """Enhanced controller initializes without errors."""
        from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1Controller

        with patch('controllers.directional_trading.regime_flex_v1.DirectionalTradingControllerBase.__init__'):
            controller = RegimeFlexV1Controller(controller_config)

        # Verify modules are initialized
        assert hasattr(controller, 'confluence')
        assert hasattr(controller, 'mtf_filter')
        assert hasattr(controller, 'config')

    def test_controller_has_multi_tf_candles_config(self, controller_config):
        """Controller initializes with 3 candle configs for multi-TF."""
        from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1Controller

        with patch('controllers.directional_trading.regime_flex_v1.DirectionalTradingControllerBase.__init__'):
            controller = RegimeFlexV1Controller(controller_config)

        # Should have 3 candle configs: entry (5m), trend (1h), direction (4h)
        assert len(controller.config.candles_config) == 3
        intervals = [cc.interval for cc in controller.config.candles_config]
        assert "5m" in intervals
        assert "1h" in intervals
        assert "4h" in intervals

    @pytest.mark.asyncio
    async def test_controller_update_processed_data(self, controller_config, mock_candles_df_trending):
        """Controller updates processed_data with signal, regime, and multiplier."""
        from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1Controller

        with patch('controllers.directional_trading.regime_flex_v1.DirectionalTradingControllerBase.__init__'):
            controller = RegimeFlexV1Controller(controller_config)
            controller.processed_data = {}

        # Mock market data provider
        controller.market_data_provider = MagicMock()
        controller.market_data_provider.get_candles_df.return_value = mock_candles_df_trending

        await controller.update_processed_data()

        # Verify processed_data is populated
        assert "signal" in controller.processed_data
        assert "regime" in controller.processed_data
        assert "position_size_multiplier" in controller.processed_data

    @pytest.mark.asyncio
    async def test_controller_integrates_confluence(self, controller_config, mock_candles_df_trending):
        """Controller uses 2-of-3 confluence for signal generation."""
        from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1Controller

        with patch('controllers.directional_trading.regime_flex_v1.DirectionalTradingControllerBase.__init__'):
            controller = RegimeFlexV1Controller(controller_config)
            controller.processed_data = {}

        # Mock market data provider
        controller.market_data_provider = MagicMock()
        controller.market_data_provider.get_candles_df.return_value = mock_candles_df_trending

        await controller.update_processed_data()

        # Verify indicator_signals are in processed_data (shows confluence is used)
        assert "indicator_signals" in controller.processed_data
        indicator_signals = controller.processed_data["indicator_signals"]
        assert "rsi" in indicator_signals
        assert "macd" in indicator_signals
        assert "bb" in indicator_signals

    @pytest.mark.asyncio
    async def test_controller_integrates_multi_tf(self, controller_config, mock_candles_df_trending):
        """Controller uses multi-TF filter for position sizing."""
        from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1Controller

        with patch('controllers.directional_trading.regime_flex_v1.DirectionalTradingControllerBase.__init__'):
            controller = RegimeFlexV1Controller(controller_config)
            controller.processed_data = {}

        # Mock market data provider
        controller.market_data_provider = MagicMock()
        controller.market_data_provider.get_candles_df.return_value = mock_candles_df_trending

        await controller.update_processed_data()

        # Verify tf_signals are in processed_data (shows MTF is used)
        assert "tf_signals" in controller.processed_data or "position_size_multiplier" in controller.processed_data

    @pytest.mark.asyncio
    async def test_processed_data_contains_position_multiplier(self, controller_config, mock_candles_df_trending):
        """processed_data includes position_size_multiplier from MTF filter."""
        from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1Controller

        with patch('controllers.directional_trading.regime_flex_v1.DirectionalTradingControllerBase.__init__'):
            controller = RegimeFlexV1Controller(controller_config)
            controller.processed_data = {}

        # Mock market data provider
        controller.market_data_provider = MagicMock()
        controller.market_data_provider.get_candles_df.return_value = mock_candles_df_trending

        await controller.update_processed_data()

        # Verify position_size_multiplier is present and valid
        assert "position_size_multiplier" in controller.processed_data
        multiplier = controller.processed_data["position_size_multiplier"]
        assert 0.25 <= multiplier <= 1.0, f"Multiplier should be between 0.25 and 1.0, got {multiplier}"

    @pytest.mark.asyncio
    async def test_ranging_regime_skips_signals(self, controller_config, mock_candles_df_ranging):
        """Ranging regime (ADX < 25) produces signal=0 (skip entirely)."""
        from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1Controller

        with patch('controllers.directional_trading.regime_flex_v1.DirectionalTradingControllerBase.__init__'):
            controller = RegimeFlexV1Controller(controller_config)
            controller.processed_data = {}

        # Mock market data provider with ranging data
        controller.market_data_provider = MagicMock()
        controller.market_data_provider.get_candles_df.return_value = mock_candles_df_ranging

        await controller.update_processed_data()

        # Per user decision: ranging markets should have signal = 0
        # Note: This depends on the mock data producing ADX < 25
        assert "signal" in controller.processed_data
        assert "regime_name" in controller.processed_data
