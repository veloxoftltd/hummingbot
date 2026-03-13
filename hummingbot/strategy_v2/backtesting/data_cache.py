"""Parquet-based caching layer for historical candle data.

Provides fast access to previously-fetched OHLCV data, reducing API calls
during backtest re-runs. Uses snappy compression for efficient storage.

Cache structure: data/backtests/{connector}/{trading_pair}/{interval}.parquet
"""

import shutil
from pathlib import Path
from typing import Optional

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq


def get_cache_path(connector: str, trading_pair: str, interval: str, base_dir: str = "data/backtests") -> Path:
    """Generate cache file path for given connector/pair/interval.

    Args:
        connector: Exchange connector name (e.g., "binance_perpetual")
        trading_pair: Trading pair (e.g., "LINK-USDT" or "ETH/USDT")
        interval: Candle interval (e.g., "1m", "5m", "1h")
        base_dir: Base directory for cache files

    Returns:
        Path to the parquet cache file
    """
    # Sanitize trading pair: replace "/" with "-"
    safe_pair = trading_pair.replace("/", "-")

    return Path(base_dir) / connector / safe_pair / f"{interval}.parquet"


def read_cached_candles(cache_path: Path) -> Optional[pd.DataFrame]:
    """Read cached candle data from Parquet file.

    Args:
        cache_path: Path to the parquet file

    Returns:
        DataFrame with OHLCV data, or None if file doesn't exist
    """
    if not cache_path.exists():
        return None

    table = pq.read_table(cache_path)
    df = table.to_pandas()

    # Ensure timestamp is int64 (epoch milliseconds)
    if "timestamp" in df.columns:
        df["timestamp"] = df["timestamp"].astype("int64")

    return df


def write_candles_cache(df: pd.DataFrame, cache_path: Path) -> None:
    """Write candle data to Parquet cache file with snappy compression.

    Args:
        df: DataFrame with OHLCV data
        cache_path: Path to write the parquet file
    """
    # Create parent directories if they don't exist
    cache_path.parent.mkdir(parents=True, exist_ok=True)

    # Convert DataFrame to PyArrow table
    table = pa.Table.from_pandas(df)

    # Write with snappy compression
    pq.write_table(table, cache_path, compression="snappy")


class ParquetDataCache:
    """Parquet-based cache for historical candle data.

    Stores OHLCV data in Parquet format with snappy compression,
    organized by connector/trading_pair/interval.

    Example:
        cache = ParquetDataCache()
        cache.put("binance_perpetual", "LINK-USDT", "1m", ohlcv_df)
        df = cache.get("binance_perpetual", "LINK-USDT", "1m")
    """

    def __init__(self, base_dir: str = "data/backtests"):
        """Initialize cache with base directory.

        Args:
            base_dir: Base directory for cache files
        """
        self.base_dir = base_dir

    def get(self, connector: str, trading_pair: str, interval: str) -> Optional[pd.DataFrame]:
        """Retrieve cached candle data.

        Args:
            connector: Exchange connector name
            trading_pair: Trading pair
            interval: Candle interval

        Returns:
            DataFrame with OHLCV data, or None if not cached
        """
        cache_path = get_cache_path(connector, trading_pair, interval, self.base_dir)
        return read_cached_candles(cache_path)

    def put(self, connector: str, trading_pair: str, interval: str, df: pd.DataFrame) -> None:
        """Store candle data in cache.

        Args:
            connector: Exchange connector name
            trading_pair: Trading pair
            interval: Candle interval
            df: DataFrame with OHLCV data
        """
        cache_path = get_cache_path(connector, trading_pair, interval, self.base_dir)
        write_candles_cache(df, cache_path)

    def clear(self, connector: Optional[str] = None, pair: Optional[str] = None) -> None:
        """Delete cached files matching filters.

        Args:
            connector: If specified, only clear cache for this connector
            pair: If specified (with connector), only clear cache for this pair
        """
        base_path = Path(self.base_dir)

        if not base_path.exists():
            return

        if connector is None:
            # Clear all cache
            shutil.rmtree(base_path)
            return

        connector_path = base_path / connector
        if not connector_path.exists():
            return

        if pair is None:
            # Clear all cache for connector
            shutil.rmtree(connector_path)
            return

        # Clear cache for specific pair
        # Sanitize pair name
        safe_pair = pair.replace("/", "-")
        pair_path = connector_path / safe_pair
        if pair_path.exists():
            shutil.rmtree(pair_path)
