"""
Tests for CandleFetcher module.

Tests cover:
- Historical candle fetching with proper column structure
- Timestamp conversion (ms <-> seconds)
- Prefetch caching behavior
- Signal window slicing
- Graceful handling of empty ranges and errors
"""
from unittest.mock import AsyncMock, MagicMock, patch

import pandas as pd
import pytest


class TestCandleFetcherColumns:
    """Tests for candle DataFrame structure."""

    @pytest.mark.asyncio
    async def test_fetch_returns_dataframe_with_correct_columns(self):
        """Verify fetch_historical_candles returns DataFrame with required columns."""
        from controllers.portfolio_management.candle_fetcher import CandleFetcher

        # Mock the CandlesFactory and candles object
        mock_candles_df = pd.DataFrame({
            "timestamp": [1609459200, 1609459260, 1609459320],  # seconds
            "open": [100.0, 101.0, 102.0],
            "high": [101.0, 102.0, 103.0],
            "low": [99.0, 100.0, 101.0],
            "close": [100.5, 101.5, 102.5],
            "volume": [1000.0, 1100.0, 1200.0],
            "quote_asset_volume": [100000.0, 111000.0, 122400.0],
            "n_trades": [100, 110, 120],
            "taker_buy_base_volume": [500.0, 550.0, 600.0],
            "taker_buy_quote_volume": [50000.0, 55500.0, 61200.0],
        })

        mock_candle_instance = MagicMock()
        mock_candle_instance.get_historical_candles = AsyncMock(return_value=mock_candles_df)

        with patch(
            "controllers.portfolio_management.candle_fetcher.CandlesFactory.get_candle",
            return_value=mock_candle_instance
        ):
            fetcher = CandleFetcher(connector="binance_perpetual")
            await fetcher.prefetch_for_period(
                trading_pairs=["BTC-USDT"],
                start_ts=1609459200000,  # milliseconds
                end_ts=1609459320000,
            )

            df = fetcher.get_candles_for_signal(
                trading_pair="BTC-USDT",
                signal_ts=1609459200000,
                duration_minutes=3,
            )

            # Required columns
            required_columns = ["timestamp", "open", "high", "low", "close"]
            for col in required_columns:
                assert col in df.columns, f"Missing required column: {col}"


class TestCandleFetcherTimestamps:
    """Tests for timestamp handling."""

    @pytest.mark.asyncio
    async def test_timestamps_are_in_milliseconds(self):
        """Verify returned timestamps are in milliseconds (matching ShadowSignal convention)."""
        from controllers.portfolio_management.candle_fetcher import CandleFetcher

        # Mock candles with timestamps in seconds (as returned by candles infrastructure)
        mock_candles_df = pd.DataFrame({
            "timestamp": [1609459200, 1609459260],  # seconds
            "open": [100.0, 101.0],
            "high": [101.0, 102.0],
            "low": [99.0, 100.0],
            "close": [100.5, 101.5],
            "volume": [1000.0, 1100.0],
            "quote_asset_volume": [100000.0, 111000.0],
            "n_trades": [100, 110],
            "taker_buy_base_volume": [500.0, 550.0],
            "taker_buy_quote_volume": [50000.0, 55500.0],
        })

        mock_candle_instance = MagicMock()
        mock_candle_instance.get_historical_candles = AsyncMock(return_value=mock_candles_df)

        with patch(
            "controllers.portfolio_management.candle_fetcher.CandlesFactory.get_candle",
            return_value=mock_candle_instance
        ):
            fetcher = CandleFetcher(connector="binance_perpetual")
            await fetcher.prefetch_for_period(
                trading_pairs=["ETH-USDT"],
                start_ts=1609459200000,
                end_ts=1609459260000,
            )

            df = fetcher.get_candles_for_signal(
                trading_pair="ETH-USDT",
                signal_ts=1609459200000,
                duration_minutes=2,
            )

            # Timestamps should be in milliseconds
            assert not df.empty
            first_ts = df.iloc[0]["timestamp"]
            # Milliseconds should be >= 1e12
            assert first_ts >= 1e12, f"Timestamp {first_ts} is not in milliseconds"

    @pytest.mark.asyncio
    async def test_prefetch_converts_ms_to_seconds_for_api(self):
        """Verify prefetch correctly converts ms input to seconds for candles API."""
        from controllers.portfolio_management.candle_fetcher import CandleFetcher

        mock_candles_df = pd.DataFrame({
            "timestamp": [1609459200],
            "open": [100.0],
            "high": [101.0],
            "low": [99.0],
            "close": [100.5],
            "volume": [1000.0],
            "quote_asset_volume": [100000.0],
            "n_trades": [100],
            "taker_buy_base_volume": [500.0],
            "taker_buy_quote_volume": [50000.0],
        })

        mock_candle_instance = MagicMock()
        mock_candle_instance.get_historical_candles = AsyncMock(return_value=mock_candles_df)

        with patch(
            "controllers.portfolio_management.candle_fetcher.CandlesFactory.get_candle",
            return_value=mock_candle_instance
        ):
            fetcher = CandleFetcher(connector="binance_perpetual")
            await fetcher.prefetch_for_period(
                trading_pairs=["LINK-USDT"],
                start_ts=1609459200000,  # Input in ms
                end_ts=1609545600000,
            )

            # Verify the API was called with HistoricalCandlesConfig
            call_args = mock_candle_instance.get_historical_candles.call_args
            config = call_args[0][0]  # First positional arg is the config

            # Config start/end time should be in seconds
            assert config.start_time < 1e12, f"API received ms instead of seconds: {config.start_time}"
            assert config.end_time < 1e12, f"API received ms instead of seconds: {config.end_time}"


class TestCandleFetcherEdgeCases:
    """Tests for edge cases and error handling."""

    @pytest.mark.asyncio
    async def test_empty_date_range_returns_empty_dataframe(self):
        """Verify empty date range returns empty DataFrame gracefully."""
        from controllers.portfolio_management.candle_fetcher import CandleFetcher

        mock_candles_df = pd.DataFrame(columns=[
            "timestamp", "open", "high", "low", "close", "volume",
            "quote_asset_volume", "n_trades", "taker_buy_base_volume", "taker_buy_quote_volume"
        ])

        mock_candle_instance = MagicMock()
        mock_candle_instance.get_historical_candles = AsyncMock(return_value=mock_candles_df)

        with patch(
            "controllers.portfolio_management.candle_fetcher.CandlesFactory.get_candle",
            return_value=mock_candle_instance
        ):
            fetcher = CandleFetcher(connector="binance_perpetual")
            await fetcher.prefetch_for_period(
                trading_pairs=["SOL-USDT"],
                start_ts=1609459200000,
                end_ts=1609459200000,  # Same as start - empty range
            )

            df = fetcher.get_candles_for_signal(
                trading_pair="SOL-USDT",
                signal_ts=1609459200000,
                duration_minutes=1,
            )

            assert df.empty or len(df) == 0

    @pytest.mark.asyncio
    async def test_candles_sorted_by_timestamp_ascending(self):
        """Verify candles are sorted by timestamp in ascending order."""
        from controllers.portfolio_management.candle_fetcher import CandleFetcher

        # Mock unsorted candles
        mock_candles_df = pd.DataFrame({
            "timestamp": [1609459320, 1609459200, 1609459260],  # Unsorted
            "open": [102.0, 100.0, 101.0],
            "high": [103.0, 101.0, 102.0],
            "low": [101.0, 99.0, 100.0],
            "close": [102.5, 100.5, 101.5],
            "volume": [1200.0, 1000.0, 1100.0],
            "quote_asset_volume": [122400.0, 100000.0, 111000.0],
            "n_trades": [120, 100, 110],
            "taker_buy_base_volume": [600.0, 500.0, 550.0],
            "taker_buy_quote_volume": [61200.0, 50000.0, 55500.0],
        })

        mock_candle_instance = MagicMock()
        mock_candle_instance.get_historical_candles = AsyncMock(return_value=mock_candles_df)

        with patch(
            "controllers.portfolio_management.candle_fetcher.CandlesFactory.get_candle",
            return_value=mock_candle_instance
        ):
            fetcher = CandleFetcher(connector="binance_perpetual")
            await fetcher.prefetch_for_period(
                trading_pairs=["AVAX-USDT"],
                start_ts=1609459200000,
                end_ts=1609459320000,
            )

            df = fetcher.get_candles_for_signal(
                trading_pair="AVAX-USDT",
                signal_ts=1609459200000,
                duration_minutes=3,
            )

            # Verify sorted ascending
            timestamps = df["timestamp"].tolist()
            assert timestamps == sorted(timestamps), "Candles are not sorted by timestamp ascending"


class TestCandleFetcherCaching:
    """Tests for caching behavior."""

    @pytest.mark.asyncio
    async def test_prefetch_caches_candles_by_trading_pair(self):
        """Verify prefetch caches candles by trading pair for batch efficiency."""
        from controllers.portfolio_management.candle_fetcher import CandleFetcher

        mock_candles_df = pd.DataFrame({
            "timestamp": [1609459200, 1609459260],
            "open": [100.0, 101.0],
            "high": [101.0, 102.0],
            "low": [99.0, 100.0],
            "close": [100.5, 101.5],
            "volume": [1000.0, 1100.0],
            "quote_asset_volume": [100000.0, 111000.0],
            "n_trades": [100, 110],
            "taker_buy_base_volume": [500.0, 550.0],
            "taker_buy_quote_volume": [50000.0, 55500.0],
        })

        mock_candle_instance = MagicMock()
        mock_candle_instance.get_historical_candles = AsyncMock(return_value=mock_candles_df)

        with patch(
            "controllers.portfolio_management.candle_fetcher.CandlesFactory.get_candle",
            return_value=mock_candle_instance
        ):
            fetcher = CandleFetcher(connector="binance_perpetual")
            await fetcher.prefetch_for_period(
                trading_pairs=["BTC-USDT", "ETH-USDT"],
                start_ts=1609459200000,
                end_ts=1609459260000,
            )

            # Check cache has both pairs
            assert "BTC-USDT" in fetcher._cache
            assert "ETH-USDT" in fetcher._cache

            # Get_candles should use cache without additional API calls
            call_count_before = mock_candle_instance.get_historical_candles.call_count

            fetcher.get_candles_for_signal(
                trading_pair="BTC-USDT",
                signal_ts=1609459200000,
                duration_minutes=2,
            )

            # Should not have made additional API calls
            assert mock_candle_instance.get_historical_candles.call_count == call_count_before

    @pytest.mark.asyncio
    async def test_get_candles_for_signal_returns_slice_from_cache(self):
        """Verify get_candles_for_signal returns correct time window slice from cache."""
        from controllers.portfolio_management.candle_fetcher import CandleFetcher

        # 5 minutes of data
        mock_candles_df = pd.DataFrame({
            "timestamp": [1609459200, 1609459260, 1609459320, 1609459380, 1609459440],
            "open": [100.0, 101.0, 102.0, 103.0, 104.0],
            "high": [101.0, 102.0, 103.0, 104.0, 105.0],
            "low": [99.0, 100.0, 101.0, 102.0, 103.0],
            "close": [100.5, 101.5, 102.5, 103.5, 104.5],
            "volume": [1000.0, 1100.0, 1200.0, 1300.0, 1400.0],
            "quote_asset_volume": [100000.0, 111000.0, 122400.0, 133900.0, 145600.0],
            "n_trades": [100, 110, 120, 130, 140],
            "taker_buy_base_volume": [500.0, 550.0, 600.0, 650.0, 700.0],
            "taker_buy_quote_volume": [50000.0, 55500.0, 61200.0, 66950.0, 72800.0],
        })

        mock_candle_instance = MagicMock()
        mock_candle_instance.get_historical_candles = AsyncMock(return_value=mock_candles_df)

        with patch(
            "controllers.portfolio_management.candle_fetcher.CandlesFactory.get_candle",
            return_value=mock_candle_instance
        ):
            fetcher = CandleFetcher(connector="binance_perpetual")
            await fetcher.prefetch_for_period(
                trading_pairs=["DOT-USDT"],
                start_ts=1609459200000,
                end_ts=1609459440000,
            )

            # Request 3-minute window starting at minute 2 (1609459260000)
            df = fetcher.get_candles_for_signal(
                trading_pair="DOT-USDT",
                signal_ts=1609459260000,  # Start at minute 2
                duration_minutes=3,
            )

            # Should return 3 candles starting from signal timestamp
            assert len(df) == 3
            # First timestamp should match signal start (in ms)
            assert df.iloc[0]["timestamp"] == 1609459260000


class TestCandleFetcherNetworkErrors:
    """Tests for network error handling."""

    @pytest.mark.asyncio
    async def test_handles_network_error_gracefully(self):
        """Verify graceful handling when network error occurs."""
        from controllers.portfolio_management.candle_fetcher import CandleFetcher

        mock_candle_instance = MagicMock()
        mock_candle_instance.get_historical_candles = AsyncMock(
            side_effect=Exception("Network timeout")
        )

        with patch(
            "controllers.portfolio_management.candle_fetcher.CandlesFactory.get_candle",
            return_value=mock_candle_instance
        ):
            fetcher = CandleFetcher(connector="binance_perpetual")

            # Should not raise exception
            await fetcher.prefetch_for_period(
                trading_pairs=["ATOM-USDT"],
                start_ts=1609459200000,
                end_ts=1609459260000,
            )

            # Should return empty DataFrame
            df = fetcher.get_candles_for_signal(
                trading_pair="ATOM-USDT",
                signal_ts=1609459200000,
                duration_minutes=1,
            )

            assert df.empty or len(df) == 0

    @pytest.mark.asyncio
    async def test_handles_missing_trading_pair_gracefully(self):
        """Verify graceful handling when requesting uncached trading pair."""
        from controllers.portfolio_management.candle_fetcher import CandleFetcher

        fetcher = CandleFetcher(connector="binance_perpetual")

        # Request pair that was never prefetched
        df = fetcher.get_candles_for_signal(
            trading_pair="UNKNOWN-USDT",
            signal_ts=1609459200000,
            duration_minutes=1,
        )

        assert df.empty or len(df) == 0


class TestCandleFetcherIntegration:
    """Integration-style tests for full validation flow."""

    @pytest.mark.asyncio
    async def test_candle_fetcher_integration_with_shadow_validator(self):
        """Verify CandleFetcher integrates correctly with ShadowValidator pattern."""
        from controllers.portfolio_management.candle_fetcher import CandleFetcher

        # Simulate signals with different timestamps
        signals = [
            {"trading_pair": "BTC-USDT", "timestamp": 1609459200000},
            {"trading_pair": "BTC-USDT", "timestamp": 1609459260000},
            {"trading_pair": "ETH-USDT", "timestamp": 1609459200000},
        ]

        # Mock candles covering the full range
        mock_candles_df = pd.DataFrame({
            "timestamp": [1609459200, 1609459260, 1609459320, 1609459380],
            "open": [100.0, 101.0, 102.0, 103.0],
            "high": [101.0, 102.0, 103.0, 104.0],
            "low": [99.0, 100.0, 101.0, 102.0],
            "close": [100.5, 101.5, 102.5, 103.5],
            "volume": [1000.0, 1100.0, 1200.0, 1300.0],
            "quote_asset_volume": [100000.0, 111000.0, 122400.0, 133900.0],
            "n_trades": [100, 110, 120, 130],
            "taker_buy_base_volume": [500.0, 550.0, 600.0, 650.0],
            "taker_buy_quote_volume": [50000.0, 55500.0, 61200.0, 66950.0],
        })

        mock_candle_instance = MagicMock()
        mock_candle_instance.get_historical_candles = AsyncMock(return_value=mock_candles_df)

        with patch(
            "controllers.portfolio_management.candle_fetcher.CandlesFactory.get_candle",
            return_value=mock_candle_instance
        ):
            fetcher = CandleFetcher(connector="binance_perpetual")

            # Prefetch for all unique pairs
            unique_pairs = list(set(s["trading_pair"] for s in signals))
            await fetcher.prefetch_for_period(
                trading_pairs=unique_pairs,
                start_ts=1609459200000,
                end_ts=1609459380000,
            )

            # Verify each signal gets proper candles
            for signal in signals:
                df = fetcher.get_candles_for_signal(
                    trading_pair=signal["trading_pair"],
                    signal_ts=signal["timestamp"],
                    duration_minutes=3,
                )

                # Verify non-empty result
                assert not df.empty, f"Empty candles for {signal}"

                # Verify candles start at or after signal timestamp
                first_ts = df.iloc[0]["timestamp"]
                assert first_ts >= signal["timestamp"], (
                    f"First candle {first_ts} before signal {signal['timestamp']}"
                )

    @pytest.mark.asyncio
    async def test_handles_missing_candles_gracefully(self):
        """Verify graceful handling when candles unavailable for part of range."""
        from controllers.portfolio_management.candle_fetcher import CandleFetcher

        # Mock partial data - only 2 candles when 5 expected
        mock_candles_df = pd.DataFrame({
            "timestamp": [1609459200, 1609459260],
            "open": [100.0, 101.0],
            "high": [101.0, 102.0],
            "low": [99.0, 100.0],
            "close": [100.5, 101.5],
            "volume": [1000.0, 1100.0],
            "quote_asset_volume": [100000.0, 111000.0],
            "n_trades": [100, 110],
            "taker_buy_base_volume": [500.0, 550.0],
            "taker_buy_quote_volume": [50000.0, 55500.0],
        })

        mock_candle_instance = MagicMock()
        mock_candle_instance.get_historical_candles = AsyncMock(return_value=mock_candles_df)

        with patch(
            "controllers.portfolio_management.candle_fetcher.CandlesFactory.get_candle",
            return_value=mock_candle_instance
        ):
            fetcher = CandleFetcher(connector="binance_perpetual")
            await fetcher.prefetch_for_period(
                trading_pairs=["XRP-USDT"],
                start_ts=1609459200000,
                end_ts=1609459500000,  # Request 5 minutes of data
            )

            # Request window that extends beyond available data
            df = fetcher.get_candles_for_signal(
                trading_pair="XRP-USDT",
                signal_ts=1609459200000,
                duration_minutes=5,  # Request 5 minutes
            )

            # Should return available data without error
            assert len(df) == 2  # Only 2 candles available
            assert not df.empty

    @pytest.mark.asyncio
    async def test_pnl_calculator_receives_non_empty_dataframe(self):
        """Verify ShadowPnLCalculator receives non-empty DataFrame from CandleFetcher."""
        from controllers.portfolio_management.candle_fetcher import CandleFetcher
        from controllers.portfolio_management.shadow_pnl_calculator import ExitType, ShadowPnLCalculator

        # Mock candles that will trigger take profit
        mock_candles_df = pd.DataFrame({
            "timestamp": [1609459200, 1609459260, 1609459320, 1609459380, 1609459440],
            "open": [100.0, 101.0, 102.0, 103.0, 104.0],
            "high": [101.0, 102.0, 103.0, 105.5, 106.0],  # TP hit at candle 4
            "low": [99.0, 100.0, 101.0, 102.0, 103.0],
            "close": [100.5, 101.5, 102.5, 105.0, 105.5],
            "volume": [1000.0, 1100.0, 1200.0, 1300.0, 1400.0],
            "quote_asset_volume": [100000.0, 111000.0, 122400.0, 133900.0, 145600.0],
            "n_trades": [100, 110, 120, 130, 140],
            "taker_buy_base_volume": [500.0, 550.0, 600.0, 650.0, 700.0],
            "taker_buy_quote_volume": [50000.0, 55500.0, 61200.0, 66950.0, 72800.0],
        })

        mock_candle_instance = MagicMock()
        mock_candle_instance.get_historical_candles = AsyncMock(return_value=mock_candles_df)

        with patch(
            "controllers.portfolio_management.candle_fetcher.CandlesFactory.get_candle",
            return_value=mock_candle_instance
        ):
            fetcher = CandleFetcher(connector="binance_perpetual")
            await fetcher.prefetch_for_period(
                trading_pairs=["BTC-USDT"],
                start_ts=1609459200000,
                end_ts=1609459440000,
            )

            # Get candles for a signal
            df = fetcher.get_candles_for_signal(
                trading_pair="BTC-USDT",
                signal_ts=1609459200000,
                duration_minutes=5,
            )

            # Create a signal dict
            signal = {
                "id": "test-signal-1",
                "timestamp": 1609459200000,
                "signal_type": "long",
                "estimated_fill_price": 100.0,
                "stop_loss_price": 95.0,  # -5%
                "take_profit_price": 105.0,  # +5%
                "fill_probability": 0.9,
                "position_size_quote": 1000.0,
                "atr_value": 0.02,
            }

            # Calculate P&L - should NOT be STILL_OPEN since we have candle data
            calculator = ShadowPnLCalculator(time_limit_minutes=45)
            result = calculator.calculate_signal_pnl(
                signal=signal,
                exit_candles=df,
                funding_rates=[],
            )

            # Should have exited via take profit (high of 105.5 >= TP of 105.0)
            assert result.exit_type == ExitType.TAKE_PROFIT
            assert result.exit_price == 105.0
            assert result.raw_pnl > 0  # Profitable trade

    @pytest.mark.asyncio
    async def test_timestamp_alignment_between_signal_and_candles(self):
        """Verify candle timestamps align correctly with ShadowSignal timestamps (both in ms)."""
        from controllers.portfolio_management.candle_fetcher import CandleFetcher

        # Mock candles with timestamps in seconds (as API returns)
        mock_candles_df = pd.DataFrame({
            "timestamp": [1609459200, 1609459260, 1609459320],
            "open": [100.0, 101.0, 102.0],
            "high": [101.0, 102.0, 103.0],
            "low": [99.0, 100.0, 101.0],
            "close": [100.5, 101.5, 102.5],
            "volume": [1000.0, 1100.0, 1200.0],
            "quote_asset_volume": [100000.0, 111000.0, 122400.0],
            "n_trades": [100, 110, 120],
            "taker_buy_base_volume": [500.0, 550.0, 600.0],
            "taker_buy_quote_volume": [50000.0, 55500.0, 61200.0],
        })

        mock_candle_instance = MagicMock()
        mock_candle_instance.get_historical_candles = AsyncMock(return_value=mock_candles_df)

        with patch(
            "controllers.portfolio_management.candle_fetcher.CandlesFactory.get_candle",
            return_value=mock_candle_instance
        ):
            fetcher = CandleFetcher(connector="binance_perpetual")
            await fetcher.prefetch_for_period(
                trading_pairs=["ETH-USDT"],
                start_ts=1609459200000,  # Signal timestamp in ms
                end_ts=1609459320000,
            )

            # Signal timestamp in milliseconds (as ShadowSignal uses)
            signal_ts = 1609459200000

            df = fetcher.get_candles_for_signal(
                trading_pair="ETH-USDT",
                signal_ts=signal_ts,
                duration_minutes=3,
            )

            # First candle timestamp should exactly match signal timestamp
            assert df.iloc[0]["timestamp"] == signal_ts
            # All timestamps should be in milliseconds
            for ts in df["timestamp"]:
                assert ts >= 1e12, f"Timestamp {ts} not in milliseconds"

    @pytest.mark.asyncio
    async def test_prefetch_called_once_for_batch_processing(self):
        """Verify prefetch is called once and subsequent get_candles use cache."""
        from controllers.portfolio_management.candle_fetcher import CandleFetcher

        mock_candles_df = pd.DataFrame({
            "timestamp": [1609459200, 1609459260, 1609459320, 1609459380, 1609459440],
            "open": [100.0, 101.0, 102.0, 103.0, 104.0],
            "high": [101.0, 102.0, 103.0, 104.0, 105.0],
            "low": [99.0, 100.0, 101.0, 102.0, 103.0],
            "close": [100.5, 101.5, 102.5, 103.5, 104.5],
            "volume": [1000.0, 1100.0, 1200.0, 1300.0, 1400.0],
            "quote_asset_volume": [100000.0, 111000.0, 122400.0, 133900.0, 145600.0],
            "n_trades": [100, 110, 120, 130, 140],
            "taker_buy_base_volume": [500.0, 550.0, 600.0, 650.0, 700.0],
            "taker_buy_quote_volume": [50000.0, 55500.0, 61200.0, 66950.0, 72800.0],
        })

        mock_candle_instance = MagicMock()
        mock_candle_instance.get_historical_candles = AsyncMock(return_value=mock_candles_df)

        with patch(
            "controllers.portfolio_management.candle_fetcher.CandlesFactory.get_candle",
            return_value=mock_candle_instance
        ):
            fetcher = CandleFetcher(connector="binance_perpetual")

            # Prefetch once for the trading pair
            await fetcher.prefetch_for_period(
                trading_pairs=["LINK-USDT"],
                start_ts=1609459200000,
                end_ts=1609459440000,
            )

            api_calls_after_prefetch = mock_candle_instance.get_historical_candles.call_count

            # Simulate multiple signals getting candles (batch processing)
            for signal_ts in [1609459200000, 1609459260000, 1609459320000]:
                fetcher.get_candles_for_signal(
                    trading_pair="LINK-USDT",
                    signal_ts=signal_ts,
                    duration_minutes=2,
                )

            # API should NOT have been called again
            assert mock_candle_instance.get_historical_candles.call_count == api_calls_after_prefetch
