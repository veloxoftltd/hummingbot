"""Shared pytest fixtures for directional trading controller tests."""
import numpy as np
import pandas as pd
import pytest
from unittest.mock import MagicMock

# Set seed for reproducibility
np.random.seed(42)


def _generate_base_candles(n_candles: int = 500, start_price: float = 2000.0) -> pd.DataFrame:
    """Generate base OHLCV candle data with random walk price movement.

    Args:
        n_candles: Number of candles to generate
        start_price: Starting price for the series

    Returns:
        DataFrame with columns: timestamp, open, high, low, close, volume
    """
    # Start timestamp: 2024-01-01 00:00:00 UTC
    start_ts = 1704067200000  # milliseconds
    interval_ms = 5 * 60 * 1000  # 5-minute candles in milliseconds

    timestamps = [start_ts + i * interval_ms for i in range(n_candles)]

    # Generate random returns (~0.1% standard deviation)
    returns = np.random.normal(0, 0.001, n_candles)

    # Build close prices via random walk
    close_prices = [start_price]
    for r in returns[1:]:
        close_prices.append(close_prices[-1] * (1 + r))
    close_prices = np.array(close_prices)

    # Generate OHLC from close with realistic relationships
    # High is close + random positive offset
    # Low is close - random positive offset
    # Open is previous close with small gap
    high_offsets = np.abs(np.random.normal(0, 0.0005, n_candles)) * close_prices
    low_offsets = np.abs(np.random.normal(0, 0.0005, n_candles)) * close_prices

    highs = close_prices + high_offsets
    lows = close_prices - low_offsets

    # Opens: first candle starts at start_price, rest based on previous close
    opens = np.zeros(n_candles)
    opens[0] = start_price
    opens[1:] = close_prices[:-1] * (1 + np.random.normal(0, 0.0001, n_candles - 1))

    # Ensure high >= max(open, close) and low <= min(open, close)
    highs = np.maximum(highs, np.maximum(opens, close_prices))
    lows = np.minimum(lows, np.minimum(opens, close_prices))

    # Generate random volume between 100 and 1000
    volumes = np.random.uniform(100, 1000, n_candles)

    return pd.DataFrame({
        "timestamp": timestamps,
        "open": opens,
        "high": highs,
        "low": lows,
        "close": close_prices,
        "volume": volumes
    })


def _generate_trending_candles(n_candles: int = 500, start_price: float = 2000.0) -> pd.DataFrame:
    """Generate trending OHLCV data with ADX > 25 characteristics.

    Creates an upward trending market with:
    - Clear upward bias in close prices
    - Higher highs and higher lows pattern
    - Strong directional movement suitable for ADX > 25

    Args:
        n_candles: Number of candles to generate
        start_price: Starting price for the series

    Returns:
        DataFrame with columns: timestamp, open, high, low, close, volume
    """
    # Start timestamp: 2024-01-01 00:00:00 UTC
    start_ts = 1704067200000
    interval_ms = 5 * 60 * 1000

    timestamps = [start_ts + i * interval_ms for i in range(n_candles)]

    # Upward drift: ~0.05% per candle on average = strong trend
    drift = 0.0005
    # Lower volatility relative to drift for cleaner trend
    volatility = 0.0003

    returns = np.random.normal(drift, volatility, n_candles)

    # Build close prices
    close_prices = [start_price]
    for r in returns[1:]:
        close_prices.append(close_prices[-1] * (1 + r))
    close_prices = np.array(close_prices)

    # Trending market: higher highs pattern
    high_offsets = np.abs(np.random.normal(0, 0.001, n_candles)) * close_prices
    low_offsets = np.abs(np.random.normal(0, 0.0003, n_candles)) * close_prices

    highs = close_prices + high_offsets
    lows = close_prices - low_offsets

    opens = np.zeros(n_candles)
    opens[0] = start_price
    opens[1:] = close_prices[:-1] * (1 + np.random.normal(0.0001, 0.0001, n_candles - 1))

    highs = np.maximum(highs, np.maximum(opens, close_prices))
    lows = np.minimum(lows, np.minimum(opens, close_prices))

    # Higher volume on upward moves (trend confirmation)
    volumes = np.random.uniform(150, 1200, n_candles)

    return pd.DataFrame({
        "timestamp": timestamps,
        "open": opens,
        "high": highs,
        "low": lows,
        "close": close_prices,
        "volume": volumes
    })


def _generate_ranging_candles(n_candles: int = 500, mean_price: float = 2000.0) -> pd.DataFrame:
    """Generate ranging/sideways OHLCV data with ADX < 20 characteristics.

    Creates a mean-reverting market with:
    - Prices oscillating around mean_price
    - No clear trend direction
    - Lower directional movement suitable for ADX < 20

    Args:
        n_candles: Number of candles to generate
        mean_price: Mean price level for oscillation

    Returns:
        DataFrame with columns: timestamp, open, high, low, close, volume
    """
    # Start timestamp: 2024-01-01 00:00:00 UTC
    start_ts = 1704067200000
    interval_ms = 5 * 60 * 1000

    timestamps = [start_ts + i * interval_ms for i in range(n_candles)]

    # Mean-reverting process with no drift
    # Using Ornstein-Uhlenbeck-like process
    mean_reversion_strength = 0.1
    volatility = 0.001

    close_prices = [mean_price]
    for i in range(1, n_candles):
        # Pull toward mean
        reversion = mean_reversion_strength * (mean_price - close_prices[-1]) / mean_price
        noise = np.random.normal(0, volatility)
        new_price = close_prices[-1] * (1 + reversion + noise)
        close_prices.append(new_price)
    close_prices = np.array(close_prices)

    # Ranging market: similar high/low distances (no directional bias)
    high_offsets = np.abs(np.random.normal(0, 0.0004, n_candles)) * close_prices
    low_offsets = np.abs(np.random.normal(0, 0.0004, n_candles)) * close_prices

    highs = close_prices + high_offsets
    lows = close_prices - low_offsets

    opens = np.zeros(n_candles)
    opens[0] = mean_price
    opens[1:] = close_prices[:-1] * (1 + np.random.normal(0, 0.0001, n_candles - 1))

    highs = np.maximum(highs, np.maximum(opens, close_prices))
    lows = np.minimum(lows, np.minimum(opens, close_prices))

    # Lower, more uniform volume in ranging markets
    volumes = np.random.uniform(80, 600, n_candles)

    return pd.DataFrame({
        "timestamp": timestamps,
        "open": opens,
        "high": highs,
        "low": lows,
        "close": close_prices,
        "volume": volumes
    })


@pytest.fixture
def mock_candles_df() -> pd.DataFrame:
    """Returns a pandas DataFrame with realistic OHLCV data for 500 candles.

    - Columns: timestamp, open, high, low, close, volume
    - Timestamps: 5-minute intervals starting from 2024-01-01 00:00:00 UTC
    - Prices: Random walk starting at 2000 with ~0.1% moves
    - Volume: Random between 100-1000
    """
    np.random.seed(42)
    return _generate_base_candles(n_candles=500, start_price=2000.0)


@pytest.fixture
def mock_candles_df_trending() -> pd.DataFrame:
    """Returns trending OHLCV data with ADX > 25 characteristics.

    - Clear upward bias in close prices
    - Higher highs and higher lows pattern
    - Suitable for testing trend-following strategies
    """
    np.random.seed(42)
    return _generate_trending_candles(n_candles=500, start_price=2000.0)


@pytest.fixture
def mock_candles_df_ranging() -> pd.DataFrame:
    """Returns ranging OHLCV data with ADX < 20 characteristics.

    - Mean-reverting behavior around 2000
    - No clear trend direction
    - Suitable for testing range-bound strategies
    """
    np.random.seed(42)
    return _generate_ranging_candles(n_candles=500, mean_price=2000.0)


@pytest.fixture
def mock_market_data_provider() -> MagicMock:
    """Returns a MagicMock of MarketDataProvider.

    Use this fixture to mock market data provider behavior in controller tests.
    Configure return values as needed in individual tests.

    Note: Uses spec=None to avoid import errors when hummingbot isn't fully compiled.
    The actual MarketDataProvider spec will be used once tests are implemented.
    """
    # Avoid importing hummingbot modules that require Cython compilation
    # Tests using this fixture will skip in WAVE 0 anyway
    mock_provider = MagicMock()
    mock_provider.time = MagicMock(return_value=1704067200)  # 2024-01-01 00:00:00 UTC
    mock_provider.get_candles_df = MagicMock(return_value=None)
    return mock_provider
