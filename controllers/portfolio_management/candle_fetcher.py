"""
CandleFetcher module for historical candle retrieval.

Provides efficient candle fetching for shadow validation using the existing
hummingbot candles infrastructure. Supports pre-fetching and caching by
trading pair for batch efficiency.

Key features:
- Wraps CandlesFactory for connector-agnostic candle fetching
- Timestamp conversion (milliseconds <-> seconds) for ShadowSignal compatibility
- Caching by trading pair for batch processing
- Graceful error handling for network failures
"""
import logging
from typing import Dict, List

import pandas as pd

from hummingbot.data_feed.candles_feed.candles_factory import CandlesFactory
from hummingbot.data_feed.candles_feed.data_types import CandlesConfig, HistoricalCandlesConfig

logger = logging.getLogger(__name__)


class CandleFetcher:
    """Fetches and caches historical candles for shadow validation.

    Wraps the existing hummingbot candles infrastructure to provide:
    - Pre-fetching for multiple trading pairs
    - Caching by trading pair for efficient batch access
    - Timestamp conversion (ShadowSignal uses ms, candles API uses seconds)
    - Graceful error handling for network failures

    Args:
        connector: Exchange connector name (default: "binance_perpetual")
        interval: Candle interval (default: "1m" for shadow validation)

    Example:
        fetcher = CandleFetcher(connector="binance_perpetual")
        await fetcher.prefetch_for_period(
            trading_pairs=["BTC-USDT", "ETH-USDT"],
            start_ts=1609459200000,  # milliseconds
            end_ts=1609545600000,
        )
        candles = fetcher.get_candles_for_signal(
            trading_pair="BTC-USDT",
            signal_ts=1609459200000,
            duration_minutes=45,
        )
    """

    def __init__(
        self,
        connector: str = "binance_perpetual",
        interval: str = "1m",
    ):
        self.connector = connector
        self.interval = interval
        self._cache: Dict[str, pd.DataFrame] = {}

    async def prefetch_for_period(
        self,
        trading_pairs: List[str],
        start_ts: int,
        end_ts: int,
    ) -> None:
        """Pre-fetch candles for all trading pairs in the validation period.

        Fetches candles from start to end timestamp and caches them by trading pair.
        Timestamps are converted from milliseconds (ShadowSignal convention) to
        seconds (candles API convention).

        Args:
            trading_pairs: List of trading pairs to fetch (e.g., ["BTC-USDT", "ETH-USDT"])
            start_ts: Start timestamp in milliseconds
            end_ts: End timestamp in milliseconds
        """
        for pair in trading_pairs:
            try:
                logger.debug(f"Prefetching candles for {pair}")

                # Create candles config and fetcher
                candles_config = CandlesConfig(
                    connector=self.connector,
                    trading_pair=pair,
                    interval=self.interval,
                )
                candles_fetcher = CandlesFactory.get_candle(candles_config)

                # Convert timestamps from milliseconds to seconds
                start_time_seconds = int(start_ts / 1000)
                end_time_seconds = int(end_ts / 1000)

                # Create historical config
                historical_config = HistoricalCandlesConfig(
                    connector_name=self.connector,
                    trading_pair=pair,
                    interval=self.interval,
                    start_time=start_time_seconds,
                    end_time=end_time_seconds,
                )

                # Fetch candles
                candles_df = await candles_fetcher.get_historical_candles(historical_config)

                if candles_df is None or candles_df.empty:
                    logger.warning(f"No candles returned for {pair}")
                    self._cache[pair] = pd.DataFrame(
                        columns=["timestamp", "open", "high", "low", "close"]
                    )
                    continue

                # Convert timestamps from seconds to milliseconds for ShadowSignal compatibility
                candles_df = candles_df.copy()
                candles_df["timestamp"] = candles_df["timestamp"].astype(int) * 1000

                # Sort by timestamp ascending
                candles_df = candles_df.sort_values("timestamp").reset_index(drop=True)

                # Cache the processed candles
                self._cache[pair] = candles_df
                logger.debug(f"Cached {len(candles_df)} candles for {pair}")

            except Exception as e:
                logger.warning(f"Error fetching candles for {pair}: {e}")
                # Cache empty DataFrame on error for graceful handling
                self._cache[pair] = pd.DataFrame(
                    columns=["timestamp", "open", "high", "low", "close"]
                )

    def get_candles_for_signal(
        self,
        trading_pair: str,
        signal_ts: int,
        duration_minutes: int,
    ) -> pd.DataFrame:
        """Get cached candles for a signal's exit simulation window.

        Returns candles from signal_ts to signal_ts + duration_minutes from the cache.
        Timestamps in the returned DataFrame are in milliseconds.

        Args:
            trading_pair: Trading pair (e.g., "BTC-USDT")
            signal_ts: Signal timestamp in milliseconds
            duration_minutes: Duration of exit simulation window in minutes

        Returns:
            DataFrame with timestamp (ms), open, high, low, close columns.
            Returns empty DataFrame if trading pair not in cache or no candles in range.
        """
        # Check if trading pair is in cache
        if trading_pair not in self._cache:
            logger.debug(f"Trading pair {trading_pair} not in cache")
            return pd.DataFrame(columns=["timestamp", "open", "high", "low", "close"])

        cached_df = self._cache[trading_pair]

        if cached_df.empty:
            return pd.DataFrame(columns=["timestamp", "open", "high", "low", "close"])

        # Calculate end timestamp
        end_ts = signal_ts + duration_minutes * 60 * 1000  # Convert minutes to ms

        # Filter candles within the time window
        mask = (cached_df["timestamp"] >= signal_ts) & (cached_df["timestamp"] < end_ts)
        result_df = cached_df[mask].copy()

        # Ensure sorted by timestamp
        result_df = result_df.sort_values("timestamp").reset_index(drop=True)

        return result_df


async def fetch_historical_candles(
    trading_pair: str,
    start_ts: int,
    end_ts: int,
    connector: str = "binance_perpetual",
    interval: str = "1m",
) -> pd.DataFrame:
    """Convenience function to fetch historical candles for a single trading pair.

    Args:
        trading_pair: Trading pair (e.g., "BTC-USDT")
        start_ts: Start timestamp in milliseconds
        end_ts: End timestamp in milliseconds
        connector: Exchange connector name (default: "binance_perpetual")
        interval: Candle interval (default: "1m")

    Returns:
        DataFrame with timestamp (ms), open, high, low, close columns.
    """
    fetcher = CandleFetcher(connector=connector, interval=interval)
    await fetcher.prefetch_for_period(
        trading_pairs=[trading_pair],
        start_ts=start_ts,
        end_ts=end_ts,
    )
    return fetcher._cache.get(
        trading_pair,
        pd.DataFrame(columns=["timestamp", "open", "high", "low", "close"])
    )
