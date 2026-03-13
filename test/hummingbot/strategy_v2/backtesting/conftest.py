"""Shared test fixtures for backtesting tests."""

from pathlib import Path

import pandas as pd
import pytest


@pytest.fixture
def sample_ohlcv_df() -> pd.DataFrame:
    """Returns DataFrame with 100 rows of sample OHLCV data.

    Columns:
        - timestamp: int (epoch milliseconds)
        - open: float
        - high: float
        - low: float
        - close: float
        - volume: float
    """
    import numpy as np

    np.random.seed(42)  # Reproducible data
    n_rows = 100

    # Start at a specific timestamp (Jan 1, 2024 00:00:00 UTC in ms)
    base_timestamp = 1704067200000
    interval_ms = 60000  # 1 minute

    timestamps = [base_timestamp + i * interval_ms for i in range(n_rows)]

    # Generate realistic price data
    base_price = 100.0
    prices = [base_price]
    for _ in range(n_rows - 1):
        change = np.random.randn() * 0.5  # ~0.5% moves
        prices.append(prices[-1] * (1 + change / 100))

    opens = prices
    closes = [p * (1 + np.random.randn() * 0.2 / 100) for p in prices]
    highs = [max(o, c) * (1 + abs(np.random.randn() * 0.1 / 100)) for o, c in zip(opens, closes)]
    lows = [min(o, c) * (1 - abs(np.random.randn() * 0.1 / 100)) for o, c in zip(opens, closes)]
    volumes = [1000.0 + np.random.rand() * 1000 for _ in range(n_rows)]

    return pd.DataFrame({
        "timestamp": timestamps,
        "open": opens,
        "high": highs,
        "low": lows,
        "close": closes,
        "volume": volumes,
    })


@pytest.fixture
def temp_cache_dir(tmp_path: Path) -> Path:
    """Pytest tmp_path based fixture for isolated cache testing."""
    cache_dir = tmp_path / "backtests"
    cache_dir.mkdir(parents=True, exist_ok=True)
    return cache_dir
