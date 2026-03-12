"""Shared pytest fixtures for portfolio management controller tests."""
from decimal import Decimal
from typing import Dict, List
from unittest.mock import MagicMock

import numpy as np
import pandas as pd
import pytest

# Set seed for reproducibility (per project convention)
np.random.seed(42)


class MockFundingInfo:
    """Mock FundingInfo for testing without Cython dependencies.

    Mirrors hummingbot.core.data_type.funding_info.FundingInfo interface.
    """

    def __init__(
        self,
        trading_pair: str = "ETH-USDT",
        rate: Decimal = Decimal("0.0002"),  # 0.02% per 8h
        next_funding_utc_timestamp: int = 1704069000,  # 30 min from base
        mark_price: Decimal = Decimal("100.01"),
        index_price: Decimal = Decimal("100.00"),
    ):
        self._trading_pair = trading_pair
        self._rate = rate
        self._next_funding_utc_timestamp = next_funding_utc_timestamp
        self._mark_price = mark_price
        self._index_price = index_price

    @property
    def trading_pair(self) -> str:
        return self._trading_pair

    @property
    def rate(self) -> Decimal:
        return self._rate

    @rate.setter
    def rate(self, value: Decimal):
        self._rate = value

    @property
    def next_funding_utc_timestamp(self) -> int:
        return self._next_funding_utc_timestamp

    @next_funding_utc_timestamp.setter
    def next_funding_utc_timestamp(self, value: int):
        self._next_funding_utc_timestamp = value

    @property
    def mark_price(self) -> Decimal:
        return self._mark_price

    @property
    def index_price(self) -> Decimal:
        return self._index_price


def _generate_candles_with_indicators(n_candles: int = 100, start_price: float = 100.0) -> pd.DataFrame:
    """Generate OHLCV candles with ADX, RSI, and ATR indicators.

    Args:
        n_candles: Number of candles to generate
        start_price: Starting price for the series

    Returns:
        DataFrame with columns: timestamp, open, high, low, close, volume, ADX, RSI, ATR
    """
    start_ts = 1704067200000  # 2024-01-01 00:00:00 UTC in milliseconds
    interval_ms = 5 * 60 * 1000  # 5-minute candles

    timestamps = [start_ts + i * interval_ms for i in range(n_candles)]

    # Generate random returns (~0.1% standard deviation)
    returns = np.random.normal(0, 0.001, n_candles)

    # Build close prices via random walk
    close_prices = [start_price]
    for r in returns[1:]:
        close_prices.append(close_prices[-1] * (1 + r))
    close_prices = np.array(close_prices)

    # Generate OHLC from close with realistic relationships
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

    # Generate indicator values
    # ADX: ranging market values (15-25) for grid trading tests
    adx_values = np.random.uniform(15, 25, n_candles)

    # RSI: neutral values (40-60) for grid trading
    rsi_values = np.random.uniform(40, 60, n_candles)

    # ATR: ~0.5% of price (for grid spacing calculations)
    atr_values = close_prices * 0.005 * np.random.uniform(0.8, 1.2, n_candles)

    return pd.DataFrame({
        "timestamp": timestamps,
        "open": opens,
        "high": highs,
        "low": lows,
        "close": close_prices,
        "volume": volumes,
        "ADX": adx_values,
        "RSI": rsi_values,
        "ATR": atr_values
    })


def _generate_ranging_candles_with_adx(
    n_candles: int = 200,
    mean_price: float = 15000.0,
    target_adx: float = 20.0
) -> pd.DataFrame:
    """Generate ranging OHLCV data with controllable ADX.

    Args:
        n_candles: Number of candles to generate
        mean_price: Mean price level for oscillation
        target_adx: Target ADX value (approximate)

    Returns:
        DataFrame with OHLCV and pre-calculated ADX, ATR columns
    """
    start_ts = 1704067200000
    interval_ms = 5 * 60 * 1000

    timestamps = [start_ts + i * interval_ms for i in range(n_candles)]

    # Mean-reverting process for ranging market
    mean_reversion_strength = 0.15
    volatility = 0.001

    close_prices = [mean_price]
    for i in range(1, n_candles):
        reversion = mean_reversion_strength * (mean_price - close_prices[-1]) / mean_price
        noise = np.random.normal(0, volatility)
        new_price = close_prices[-1] * (1 + reversion + noise)
        close_prices.append(new_price)
    close_prices = np.array(close_prices)

    # Small high/low offsets for ranging market
    high_offsets = np.abs(np.random.normal(0, 0.0004, n_candles)) * close_prices
    low_offsets = np.abs(np.random.normal(0, 0.0004, n_candles)) * close_prices

    highs = close_prices + high_offsets
    lows = close_prices - low_offsets

    opens = np.zeros(n_candles)
    opens[0] = mean_price
    opens[1:] = close_prices[:-1] * (1 + np.random.normal(0, 0.0001, n_candles - 1))

    highs = np.maximum(highs, np.maximum(opens, close_prices))
    lows = np.minimum(lows, np.minimum(opens, close_prices))

    volumes = np.random.uniform(80, 600, n_candles)

    df = pd.DataFrame({
        "timestamp": timestamps,
        "open": opens,
        "high": highs,
        "low": lows,
        "close": close_prices,
        "volume": volumes
    })

    # Add synthetic ADX and ATR columns (avoid pandas_ta import issues)
    df["ADX"] = np.random.uniform(15, 22, n_candles)  # Ranging: ADX < 25
    df["ATR"] = close_prices * 0.005 * np.random.uniform(0.8, 1.2, n_candles)

    return df


def _generate_trending_candles_with_adx(
    n_candles: int = 200,
    start_price: float = 15000.0
) -> pd.DataFrame:
    """Generate trending OHLCV data with ADX > 25.

    Args:
        n_candles: Number of candles to generate
        start_price: Starting price for the series

    Returns:
        DataFrame with OHLCV and pre-calculated ADX, ATR columns
    """
    start_ts = 1704067200000
    interval_ms = 5 * 60 * 1000

    timestamps = [start_ts + i * interval_ms for i in range(n_candles)]

    # Strong upward drift for trending market
    drift = 0.001
    volatility = 0.0004

    returns = np.random.normal(drift, volatility, n_candles)

    close_prices = [start_price]
    for r in returns[1:]:
        close_prices.append(close_prices[-1] * (1 + r))
    close_prices = np.array(close_prices)

    # Trending: higher highs
    high_offsets = np.abs(np.random.normal(0, 0.001, n_candles)) * close_prices
    low_offsets = np.abs(np.random.normal(0, 0.0003, n_candles)) * close_prices

    highs = close_prices + high_offsets
    lows = close_prices - low_offsets

    opens = np.zeros(n_candles)
    opens[0] = start_price
    opens[1:] = close_prices[:-1] * (1 + np.random.normal(0.0002, 0.0001, n_candles - 1))

    highs = np.maximum(highs, np.maximum(opens, close_prices))
    lows = np.minimum(lows, np.minimum(opens, close_prices))

    volumes = np.random.uniform(150, 1200, n_candles)

    df = pd.DataFrame({
        "timestamp": timestamps,
        "open": opens,
        "high": highs,
        "low": lows,
        "close": close_prices,
        "volume": volumes
    })

    # Add synthetic ADX and ATR columns (avoid pandas_ta import issues)
    df["ADX"] = np.random.uniform(28, 40, n_candles)  # Trending: ADX > 25
    df["ATR"] = close_prices * 0.008 * np.random.uniform(0.8, 1.2, n_candles)

    return df


# =============================================================================
# Required fixtures per plan (6+ fixtures)
# =============================================================================

@pytest.fixture
def sample_candles_df() -> pd.DataFrame:
    """Returns a DataFrame with OHLCV + ADX + RSI + ATR columns (100 rows).

    Suitable for testing grid trading, funding rate, and portfolio manager controllers.
    Uses numpy seed 42 for reproducibility.
    """
    np.random.seed(42)
    return _generate_candles_with_indicators(n_candles=100, start_price=100.0)


@pytest.fixture
def mock_connector() -> MagicMock:
    """Returns a mock ConnectorBase with get_funding_info() returning FundingInfo.

    The mock provides:
    - get_funding_info(): Returns a MockFundingInfo with rate=0.0002 (0.02%)
    - get_balance(): Returns Decimal("1000") for any asset
    - get_mid_price(): Returns Decimal("100") for any pair
    - name: "binance_perpetual"
    """
    mock = MagicMock()
    mock.name = "binance_perpetual"
    mock.get_balance = MagicMock(return_value=Decimal("1000"))
    mock.get_mid_price = MagicMock(return_value=Decimal("100"))
    mock.get_funding_info = MagicMock(return_value=MockFundingInfo())
    return mock


@pytest.fixture
def mock_funding_info() -> MockFundingInfo:
    """Returns a MockFundingInfo with rate=0.0002 (0.02%), next_funding 30 min.

    Provides all FundingInfo properties:
    - trading_pair: "ETH-USDT"
    - rate: Decimal("0.0002") (0.02% per 8h period)
    - index_price: Decimal("100.00")
    - mark_price: Decimal("100.01")
    - next_funding_utc_timestamp: 30 minutes from base time (1704069000)
    """
    return MockFundingInfo()


@pytest.fixture
def mock_spot_connector() -> MagicMock:
    """Returns a mock spot connector for hedge positions.

    The mock provides:
    - get_balance(): Returns Decimal("1000") for any asset
    - get_mid_price(): Returns Decimal("100") for any pair
    - name: "binance"
    - place_order(): Returns mock order ID
    - cancel_order(): Returns True
    """
    mock = MagicMock()
    mock.name = "binance"
    mock.get_balance = MagicMock(return_value=Decimal("1000"))
    mock.get_mid_price = MagicMock(return_value=Decimal("100"))
    mock.place_order = MagicMock(return_value="order_12345")
    mock.cancel_order = MagicMock(return_value=True)
    return mock


@pytest.fixture
def sample_grid_config() -> Dict:
    """Returns GridExecutorConfig-compatible dict with test values.

    Configuration suitable for grid trading in ranging markets:
    - connector_name: "binance_perpetual"
    - trading_pair: "ETH-USDT"
    - start_price: 95 (bottom of grid)
    - end_price: 105 (top of grid)
    - limit_price: 90 (stop-loss boundary)
    - total_amount_quote: 100 (USDT)
    - max_open_orders: 5
    """
    return {
        "connector_name": "binance_perpetual",
        "trading_pair": "ETH-USDT",
        "start_price": Decimal("95"),
        "end_price": Decimal("105"),
        "limit_price": Decimal("90"),
        "total_amount_quote": Decimal("100"),
        "min_spread_between_orders": Decimal("0.005"),  # 0.5%
        "min_order_amount_quote": Decimal("10"),
        "max_open_orders": 5,
        "leverage": 10,
    }


@pytest.fixture
def sample_portfolio_config() -> Dict:
    """Returns PortfolioManagerConfig-compatible dict with test symbols.

    Configuration for multi-strategy portfolio management:
    - symbols: ["LINK-USDT", "ADA-USDT", "DOT-USDT", "XRP-USDT", "DOGE-USDT"]
    - strategy_allocations: directional=40%, grid=30%, funding=30%
    - max_per_symbol: 200 USDT
    - check_interval: 4 hours (14400 seconds)
    """
    return {
        "connector_name": "binance_perpetual",
        "symbols": [
            "LINK-USDT",
            "ADA-USDT",
            "DOT-USDT",
            "XRP-USDT",
            "DOGE-USDT"
        ],
        "strategy_allocations": {
            "directional": Decimal("0.4"),  # 40%
            "grid": Decimal("0.3"),  # 30%
            "funding": Decimal("0.3"),  # 30%
        },
        "max_per_symbol": Decimal("200"),  # USDT
        "total_capital": Decimal("1000"),  # USDT
        "check_interval_seconds": 14400,  # 4 hours
        "switch_cooldown_seconds": 3600,  # 1 hour cooldown
    }


# =============================================================================
# Additional fixtures for specific test scenarios
# =============================================================================

@pytest.fixture
def ranging_candles_df() -> pd.DataFrame:
    """Returns ranging OHLCV data with ADX < 25 characteristics.

    - Mean-reverting behavior around 15000
    - Pre-calculated ADX and ATR columns
    - Suitable for testing grid trading activation
    """
    np.random.seed(42)
    return _generate_ranging_candles_with_adx(n_candles=200, mean_price=15000.0)


@pytest.fixture
def trending_candles_df() -> pd.DataFrame:
    """Returns trending OHLCV data with ADX > 25 characteristics.

    - Strong upward trend
    - Pre-calculated ADX and ATR columns
    - Suitable for testing grid trading deactivation
    """
    np.random.seed(42)
    return _generate_trending_candles_with_adx(n_candles=200, start_price=15000.0)


@pytest.fixture
def mock_market_data_provider() -> MagicMock:
    """Returns a MagicMock of MarketDataProvider.

    Configure return values as needed in individual tests.
    """
    mock_provider = MagicMock()
    mock_provider.time = MagicMock(return_value=1704067200)
    mock_provider.get_candles_df = MagicMock(return_value=None)
    return mock_provider


@pytest.fixture
def sample_portfolio_symbols() -> List[str]:
    """Returns list of test trading pairs for portfolio tests.

    Same 5 symbols used in Phase 1-4 testnet deployment:
    LINK, ADA, DOT, XRP, DOGE (all vs USDT)
    """
    return [
        "LINK-USDT",
        "ADA-USDT",
        "DOT-USDT",
        "XRP-USDT",
        "DOGE-USDT"
    ]
