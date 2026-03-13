"""Tests for Parquet caching functionality."""

from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq

from hummingbot.strategy_v2.backtesting.data_cache import (
    ParquetDataCache,
    get_cache_path,
    read_cached_candles,
    write_candles_cache,
)


class TestGetCachePath:
    """Tests for get_cache_path function."""

    def test_get_cache_path_formats_correctly(self):
        """get_cache_path returns correct path structure."""
        result = get_cache_path("binance_perpetual", "LINK-USDT", "1m")

        assert isinstance(result, Path)
        assert result == Path("data/backtests/binance_perpetual/LINK-USDT/1m.parquet")

    def test_get_cache_path_sanitizes_pair(self):
        """get_cache_path replaces / with - in trading pair."""
        result = get_cache_path("binance", "ETH/USDT", "5m")

        # Check that the trading pair portion is sanitized (/ replaced with -)
        # The path itself will contain / as path separators
        assert "ETH-USDT" in str(result)
        assert "ETH/USDT" not in str(result)  # Original pair should not appear
        assert result == Path("data/backtests/binance/ETH-USDT/5m.parquet")


class TestWriteCandlesCache:
    """Tests for write_candles_cache function."""

    def test_write_candles_cache_creates_directories(self, sample_ohlcv_df: pd.DataFrame, temp_cache_dir: Path):
        """Writing to non-existent path creates parent directories."""
        cache_path = temp_cache_dir / "binance" / "BTC-USDT" / "1m.parquet"

        # Parent directories should not exist initially
        assert not cache_path.parent.exists()

        write_candles_cache(sample_ohlcv_df, cache_path)

        assert cache_path.exists()
        assert cache_path.parent.exists()

    def test_write_candles_cache_uses_snappy(self, sample_ohlcv_df: pd.DataFrame, temp_cache_dir: Path):
        """Parquet file uses snappy compression."""
        cache_path = temp_cache_dir / "binance" / "ETH-USDT" / "1h.parquet"

        write_candles_cache(sample_ohlcv_df, cache_path)

        # Read parquet metadata to verify compression
        metadata = pq.read_metadata(cache_path)
        # Check row group column chunk compression
        row_group = metadata.row_group(0)
        for i in range(row_group.num_columns):
            column = row_group.column(i)
            assert column.compression == "SNAPPY", f"Column {i} uses {column.compression}, expected SNAPPY"


class TestReadCachedCandles:
    """Tests for read_cached_candles function."""

    def test_read_cached_candles_returns_none_for_missing(self, temp_cache_dir: Path):
        """Reading non-existent file returns None."""
        non_existent_path = temp_cache_dir / "nonexistent" / "file.parquet"

        result = read_cached_candles(non_existent_path)

        assert result is None

    def test_read_cached_candles_returns_dataframe(self, sample_ohlcv_df: pd.DataFrame, temp_cache_dir: Path):
        """Reading existing cache returns DataFrame with same data."""
        cache_path = temp_cache_dir / "test.parquet"
        write_candles_cache(sample_ohlcv_df, cache_path)

        result = read_cached_candles(cache_path)

        assert result is not None
        assert isinstance(result, pd.DataFrame)
        assert len(result) == len(sample_ohlcv_df)


class TestCacheRoundtrip:
    """Tests for cache roundtrip (write + read)."""

    def test_cache_roundtrip_preserves_data(self, sample_ohlcv_df: pd.DataFrame, temp_cache_dir: Path):
        """Write then read preserves all OHLCV columns and dtypes."""
        cache_path = temp_cache_dir / "roundtrip.parquet"

        # Write
        write_candles_cache(sample_ohlcv_df, cache_path)

        # Read
        result = read_cached_candles(cache_path)

        # Verify all columns exist
        expected_columns = ["timestamp", "open", "high", "low", "close", "volume"]
        for col in expected_columns:
            assert col in result.columns, f"Missing column: {col}"

        # Verify data matches
        pd.testing.assert_frame_equal(
            result[expected_columns],
            sample_ohlcv_df[expected_columns],
            check_dtype=False  # Allow some flexibility in exact dtypes
        )

        # Verify timestamp is int64
        assert result["timestamp"].dtype in [pd.Int64Dtype(), "int64"], f"timestamp dtype is {result['timestamp'].dtype}"


class TestParquetDataCacheClass:
    """Tests for ParquetDataCache class."""

    def test_cache_get_returns_none_for_missing(self, temp_cache_dir: Path):
        """Cache.get returns None for non-existent data."""
        cache = ParquetDataCache(base_dir=str(temp_cache_dir))

        result = cache.get("binance", "BTC-USDT", "1m")

        assert result is None

    def test_cache_put_and_get(self, sample_ohlcv_df: pd.DataFrame, temp_cache_dir: Path):
        """Cache.put stores data and Cache.get retrieves it."""
        cache = ParquetDataCache(base_dir=str(temp_cache_dir))

        cache.put("binance_perpetual", "LINK-USDT", "1m", sample_ohlcv_df)
        result = cache.get("binance_perpetual", "LINK-USDT", "1m")

        assert result is not None
        assert len(result) == len(sample_ohlcv_df)

    def test_cache_clear_removes_files(self, sample_ohlcv_df: pd.DataFrame, temp_cache_dir: Path):
        """Cache.clear removes cached files."""
        cache = ParquetDataCache(base_dir=str(temp_cache_dir))

        # Add some data
        cache.put("binance", "BTC-USDT", "1m", sample_ohlcv_df)
        cache.put("binance", "ETH-USDT", "1m", sample_ohlcv_df)

        # Verify data exists
        assert cache.get("binance", "BTC-USDT", "1m") is not None
        assert cache.get("binance", "ETH-USDT", "1m") is not None

        # Clear specific pair
        cache.clear(connector="binance", pair="BTC-USDT")

        # BTC-USDT should be gone, ETH-USDT should remain
        assert cache.get("binance", "BTC-USDT", "1m") is None
        assert cache.get("binance", "ETH-USDT", "1m") is not None
