"""Tests for multi-timeframe confirmation filter (SIG-02).

This module tests the soft filter that adjusts position size based on
higher timeframe alignment. The filter does NOT block signals, only
adjusts position sizing.

Requirements covered:
- SIG-02: Multi-timeframe confirmation as soft filter
"""
import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

from controllers.directional_trading.multi_tf_filter import (
    MultiTimeframeFilter,
    TimeframeConfig
)


def create_candle_df(direction: str, length: int = 100, ema_length: int = 21) -> pd.DataFrame:
    """
    Create a mock candle DataFrame with a clear trend direction.

    Args:
        direction: 'bullish', 'bearish', or 'neutral'
        length: number of candles
        ema_length: EMA period for proper trend establishment

    Returns:
        DataFrame with OHLCV data showing specified trend
    """
    base_price = 100.0
    dates = [datetime.now() - timedelta(hours=length - i) for i in range(length)]

    if direction == "bullish":
        # Clear uptrend: price consistently above EMA
        closes = [base_price + (i * 0.5) for i in range(length)]
    elif direction == "bearish":
        # Clear downtrend: price consistently below EMA
        closes = [base_price - (i * 0.5) for i in range(length)]
    else:  # neutral
        # Price oscillating around EMA
        closes = [base_price + (np.sin(i * 0.1) * 2) for i in range(length)]

    df = pd.DataFrame({
        "timestamp": dates,
        "open": [c - 0.1 for c in closes],
        "high": [c + 0.5 for c in closes],
        "low": [c - 0.5 for c in closes],
        "close": closes,
        "volume": [1000] * length
    })

    return df


class TestMultiTimeframeFilter:
    """Test soft filter that adjusts position size based on higher TF alignment."""

    @pytest.fixture
    def filter(self):
        """Create a filter with default config."""
        return MultiTimeframeFilter()

    @pytest.fixture
    def custom_filter(self):
        """Create a filter with custom multipliers."""
        config = TimeframeConfig(
            full_multiplier=1.0,
            one_disagree_multiplier=0.5,
            two_disagree_multiplier=0.25
        )
        return MultiTimeframeFilter(config)

    def test_full_position_when_all_tf_agree(self, filter):
        """Full position size (1.0x) when 5m, 1h, 4h all agree on direction."""
        entry_signal = 1  # bullish
        trend_df = create_candle_df("bullish")  # 1h bullish
        direction_df = create_candle_df("bullish")  # 4h bullish

        multiplier, tf_signals = filter.calculate_position_multiplier(
            entry_signal, trend_df, direction_df
        )

        assert multiplier == 1.0
        assert tf_signals["entry"] == 1
        assert tf_signals["trend"] == 1
        assert tf_signals["direction"] == 1

    def test_reduced_position_when_one_tf_disagrees(self, filter):
        """50% position size when 1 higher TF disagrees."""
        entry_signal = 1  # bullish
        trend_df = create_candle_df("bullish")  # 1h agrees
        direction_df = create_candle_df("bearish")  # 4h disagrees

        multiplier, tf_signals = filter.calculate_position_multiplier(
            entry_signal, trend_df, direction_df
        )

        assert multiplier == 0.5
        assert tf_signals["trend"] == 1  # agrees
        assert tf_signals["direction"] == -1  # disagrees

    def test_reduced_position_when_both_tf_disagree(self, filter):
        """25% position size when both higher TFs disagree."""
        entry_signal = 1  # bullish
        trend_df = create_candle_df("bearish")  # 1h disagrees
        direction_df = create_candle_df("bearish")  # 4h disagrees

        multiplier, tf_signals = filter.calculate_position_multiplier(
            entry_signal, trend_df, direction_df
        )

        assert multiplier == 0.25
        assert tf_signals["trend"] == -1  # disagrees
        assert tf_signals["direction"] == -1  # disagrees

    def test_signal_not_blocked_by_disagreement(self, filter):
        """Signal still generated even when higher TFs disagree (soft filter)."""
        entry_signal = 1  # bullish
        trend_df = create_candle_df("bearish")  # disagrees
        direction_df = create_candle_df("bearish")  # disagrees

        signal, multiplier, tf_signals = filter.apply_filter(
            entry_signal, trend_df, direction_df
        )

        # Signal is NOT blocked - this is the key test
        assert signal == entry_signal
        assert signal != 0
        # Multiplier is at minimum, but signal still passes
        assert multiplier == 0.25


class TestTimeframeTrendDetection:
    """Test trend detection on different timeframes."""

    @pytest.fixture
    def filter(self):
        """Create a filter with default config."""
        return MultiTimeframeFilter()

    def test_1h_trend_direction_bullish(self, filter):
        """1h timeframe correctly identifies bullish trend."""
        df = create_candle_df("bullish", length=100)
        direction = filter.get_trend_direction(df, ema_length=21)
        assert direction == 1  # bullish

    def test_4h_trend_direction_bullish(self, filter):
        """4h timeframe correctly identifies bullish trend direction."""
        # For 4h we use direction_ema_length (50) from config
        df = create_candle_df("bullish", length=100)
        direction = filter.get_trend_direction(df, ema_length=50)
        assert direction == 1  # bullish

    def test_trend_detection_uses_ema(self, filter):
        """Trend detection uses EMA position relative to price."""
        # Test bearish: price below EMA
        df = create_candle_df("bearish", length=100)
        direction = filter.get_trend_direction(df, ema_length=21)
        assert direction == -1  # bearish

        # Test with insufficient data (should return neutral)
        df_short = create_candle_df("bullish", length=5)
        direction = filter.get_trend_direction(df_short, ema_length=21)
        assert direction == 0  # neutral due to insufficient data


class TestPositionSizeMultiplier:
    """Test position size multiplier calculations."""

    @pytest.fixture
    def filter(self):
        """Create a filter with default config."""
        return MultiTimeframeFilter()

    def test_multiplier_range_valid(self, filter):
        """Position multiplier always between 0.25 and 1.0."""
        # Test all agree
        entry_signal = 1
        trend_df = create_candle_df("bullish")
        direction_df = create_candle_df("bullish")

        multiplier, _ = filter.calculate_position_multiplier(
            entry_signal, trend_df, direction_df
        )
        assert 0.25 <= multiplier <= 1.0

        # Test all disagree
        trend_df = create_candle_df("bearish")
        direction_df = create_candle_df("bearish")

        multiplier, _ = filter.calculate_position_multiplier(
            entry_signal, trend_df, direction_df
        )
        assert 0.25 <= multiplier <= 1.0
        assert multiplier == 0.25  # minimum at worst case

    def test_multiplier_with_entry_signal(self, filter):
        """Multiplier correctly applied to entry signal."""
        entry_signal = -1  # short signal
        trend_df = create_candle_df("bearish")  # agrees with short
        direction_df = create_candle_df("bearish")  # agrees with short

        signal, multiplier, tf_signals = filter.apply_filter(
            entry_signal, trend_df, direction_df
        )

        # All agree on short
        assert signal == -1
        assert multiplier == 1.0
        assert tf_signals["entry"] == -1
        assert tf_signals["trend"] == -1
        assert tf_signals["direction"] == -1


class TestTimeframeConfig:
    """Test suite for TimeframeConfig."""

    def test_default_config_values(self):
        """Test: Default config has expected values per user decision."""
        config = TimeframeConfig()

        # Timeframe settings (per user decision)
        assert config.entry_interval == "5m"
        assert config.trend_interval == "1h"
        assert config.direction_interval == "4h"

        # Position multipliers
        assert config.full_multiplier == 1.0
        assert config.one_disagree_multiplier == 0.5
        assert config.two_disagree_multiplier == 0.25

    def test_custom_config(self):
        """Test: Custom config values are applied."""
        config = TimeframeConfig(
            entry_interval="1m",
            trend_interval="15m",
            direction_interval="1h",
            full_multiplier=1.0,
            one_disagree_multiplier=0.6,
            two_disagree_multiplier=0.3
        )

        assert config.entry_interval == "1m"
        assert config.one_disagree_multiplier == 0.6
        assert config.two_disagree_multiplier == 0.3
