"""Unit tests for stress testing utilities (STRESS-01, STRESS-02).

Tests cover crash simulation, volatility scaling, and funding spike injection
for strategy robustness validation against extreme market conditions.
"""

import numpy as np
import pandas as pd
import pytest

from controllers.directional_trading.validation.stress_tester import (
    scale_volatility,
    simulate_crash,
    simulate_funding_spike,
)


@pytest.fixture
def sample_ohlcv_df() -> pd.DataFrame:
    """Create sample OHLCV data with 100 candles.

    Uses np.random.seed(42) for reproducibility.
    Index is Unix milliseconds timestamps.
    """
    np.random.seed(42)

    n_candles = 100
    base_price = 100.0
    start_timestamp = 1700000000000  # Unix ms
    interval_ms = 60000  # 1 minute candles

    timestamps = [start_timestamp + i * interval_ms for i in range(n_candles)]

    # Generate realistic OHLCV data
    closes = base_price + np.cumsum(np.random.randn(n_candles) * 0.5)
    highs = closes + np.abs(np.random.randn(n_candles) * 0.3)
    lows = closes - np.abs(np.random.randn(n_candles) * 0.3)
    opens = lows + np.random.rand(n_candles) * (highs - lows)
    volumes = 1000 + np.random.rand(n_candles) * 500

    df = pd.DataFrame({
        'open': opens,
        'high': highs,
        'low': lows,
        'close': closes,
        'volume': volumes,
    }, index=timestamps)

    return df


class TestCrashSimulation:
    """Tests for simulate_crash() function."""

    def test_crash_simulation_scales_prices(self, sample_ohlcv_df: pd.DataFrame):
        """After crash_timestamp, all OHLC prices should be scaled by 0.7 (30% crash)."""
        df = sample_ohlcv_df
        crash_timestamp = df.index[50]  # Crash at middle of data

        result = simulate_crash(df, crash_timestamp, crash_magnitude=0.30)

        # Prices after crash should be 70% of original
        crash_mask = df.index >= crash_timestamp
        for col in ['open', 'high', 'low', 'close']:
            expected = df.loc[crash_mask, col] * 0.7
            actual = result.loc[crash_mask, col]
            np.testing.assert_array_almost_equal(actual.values, expected.values, decimal=6)

    def test_crash_simulation_preserves_pre_crash(self, sample_ohlcv_df: pd.DataFrame):
        """Prices before crash_timestamp should remain unchanged."""
        df = sample_ohlcv_df
        crash_timestamp = df.index[50]

        result = simulate_crash(df, crash_timestamp, crash_magnitude=0.30)

        # Prices before crash should be unchanged
        pre_crash_mask = df.index < crash_timestamp
        for col in ['open', 'high', 'low', 'close']:
            np.testing.assert_array_equal(
                result.loc[pre_crash_mask, col].values,
                df.loc[pre_crash_mask, col].values
            )

    def test_crash_simulation_volume_spike(self, sample_ohlcv_df: pd.DataFrame):
        """Volume should double after crash (realistic crash dynamics)."""
        df = sample_ohlcv_df
        crash_timestamp = df.index[50]

        result = simulate_crash(df, crash_timestamp, crash_magnitude=0.30)

        # Volume after crash should be 2x original
        crash_mask = df.index >= crash_timestamp
        expected_volume = df.loc[crash_mask, 'volume'] * 2
        actual_volume = result.loc[crash_mask, 'volume']
        np.testing.assert_array_almost_equal(actual_volume.values, expected_volume.values, decimal=6)

    def test_crash_simulation_ohlc_integrity(self, sample_ohlcv_df: pd.DataFrame):
        """OHLC constraints should be preserved: high >= close >= low."""
        df = sample_ohlcv_df
        crash_timestamp = df.index[50]

        result = simulate_crash(df, crash_timestamp, crash_magnitude=0.30)

        # Verify OHLC constraints
        assert (result['high'] >= result['low']).all(), "high should be >= low"
        assert (result['high'] >= result['close']).all(), "high should be >= close"
        assert (result['close'] >= result['low']).all(), "close should be >= low"
        assert not result[['open', 'high', 'low', 'close']].isna().any().any(), "No NaN values allowed"


class TestVolatilityScaling:
    """Tests for scale_volatility() function."""

    def test_volatility_scaling_2x_doubles_range(self, sample_ohlcv_df: pd.DataFrame):
        """2x scaling should double the high-low range."""
        df = sample_ohlcv_df
        original_range = df['high'] - df['low']

        result = scale_volatility(df, scale_factor=2.0)

        scaled_range = result['high'] - result['low']
        expected_range = original_range * 2.0
        np.testing.assert_array_almost_equal(scaled_range.values, expected_range.values, decimal=6)

    def test_volatility_scaling_05x_halves_range(self, sample_ohlcv_df: pd.DataFrame):
        """0.5x scaling should halve the high-low range."""
        df = sample_ohlcv_df
        original_range = df['high'] - df['low']

        result = scale_volatility(df, scale_factor=0.5)

        scaled_range = result['high'] - result['low']
        expected_range = original_range * 0.5
        np.testing.assert_array_almost_equal(scaled_range.values, expected_range.values, decimal=6)

    def test_volatility_scaling_preserves_close(self, sample_ohlcv_df: pd.DataFrame):
        """Close prices should remain unchanged after volatility scaling."""
        df = sample_ohlcv_df

        result = scale_volatility(df, scale_factor=2.0)

        np.testing.assert_array_equal(result['close'].values, df['close'].values)

    def test_volatility_scaling_volume_proportional(self, sample_ohlcv_df: pd.DataFrame):
        """Volume should scale with volatility factor (2x volatility = 2x volume)."""
        df = sample_ohlcv_df

        result = scale_volatility(df, scale_factor=2.0)

        expected_volume = df['volume'] * 2.0
        np.testing.assert_array_almost_equal(result['volume'].values, expected_volume.values, decimal=6)

    def test_volatility_scaling_ohlc_constraints(self, sample_ohlcv_df: pd.DataFrame):
        """Open should be clamped to [low, high] range after scaling."""
        df = sample_ohlcv_df

        result = scale_volatility(df, scale_factor=2.0)

        # Open must be within [low, high] range
        assert (result['open'] >= result['low']).all(), "open should be >= low"
        assert (result['open'] <= result['high']).all(), "open should be <= high"
        # Also verify high >= low
        assert (result['high'] >= result['low']).all(), "high should be >= low"


class TestFundingSpike:
    """Tests for simulate_funding_spike() function."""

    def test_funding_spike_injects_rate(self, sample_ohlcv_df: pd.DataFrame):
        """Funding rate should be set to -0.1% during crash period."""
        df = sample_ohlcv_df
        crash_timestamp = df.index[50]
        spike_rate = -0.001  # -0.1%

        result = simulate_funding_spike(df, crash_timestamp, spike_rate=spike_rate)

        # Funding rate column should exist
        assert 'funding_rate' in result.columns, "funding_rate column should be added"

        # Funding rate should be spike_rate from crash_timestamp onward
        crash_mask = result.index >= crash_timestamp
        assert (result.loc[crash_mask, 'funding_rate'] == spike_rate).all(), \
            "funding_rate should be spike_rate after crash"

        # Before crash, funding rate should be 0 (or default)
        pre_crash_mask = result.index < crash_timestamp
        assert (result.loc[pre_crash_mask, 'funding_rate'] == 0.0).all(), \
            "funding_rate should be 0 before crash"
