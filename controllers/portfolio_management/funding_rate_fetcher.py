"""
Funding rate fetcher for Binance perpetual futures.

Fetches historical funding rates from Binance API for shadow mode P&L calculation.
Funding rates are charged/paid every 8 hours on perpetual futures positions.

Sign convention:
- Positive rate: longs pay shorts
- Negative rate: shorts pay longs
"""
from dataclasses import dataclass
from typing import List

import aiohttp


@dataclass
class FundingRate:
    """Funding rate data point from exchange.

    Attributes:
        symbol: Exchange symbol (e.g., "LINKUSDT")
        funding_rate: Rate as decimal (e.g., 0.0001 = 0.01%)
        funding_time: Timestamp in milliseconds when funding was applied
        mark_price: Mark price at time of funding
    """
    symbol: str
    funding_rate: float
    funding_time: int
    mark_price: float


def convert_trading_pair_to_symbol(trading_pair: str) -> str:
    """Convert Hummingbot trading pair to Binance symbol.

    Args:
        trading_pair: Hummingbot format (e.g., "LINK-USDT")

    Returns:
        Binance format (e.g., "LINKUSDT")
    """
    return trading_pair.replace("-", "")


async def fetch_historical_funding_rates(
    trading_pair: str,
    start_time: int,
    end_time: int,
    limit: int = 1000,
) -> List[FundingRate]:
    """Fetch historical funding rates from Binance Futures API.

    Args:
        trading_pair: Hummingbot format (e.g., "LINK-USDT")
        start_time: Start timestamp in milliseconds
        end_time: End timestamp in milliseconds
        limit: Maximum number of records to fetch (default 1000, max 1000)

    Returns:
        List of FundingRate objects within the time range

    Example:
        rates = await fetch_historical_funding_rates(
            trading_pair="LINK-USDT",
            start_time=1710590400000,
            end_time=1710676800000,
        )
        for rate in rates:
            print(f"{rate.symbol}: {rate.funding_rate:.4%}")
    """
    symbol = convert_trading_pair_to_symbol(trading_pair)
    url = "https://fapi.binance.com/fapi/v1/fundingRate"

    params = {
        "symbol": symbol,
        "startTime": start_time,
        "endTime": end_time,
        "limit": min(limit, 1000),  # Binance max is 1000
    }

    funding_rates = []

    async with aiohttp.ClientSession() as session:
        async with session.get(url, params=params) as response:
            if response.status != 200:
                # Return empty list on API error (graceful degradation)
                return []

            data = await response.json()

            for record in data:
                funding_rates.append(
                    FundingRate(
                        symbol=record["symbol"],
                        funding_rate=float(record["fundingRate"]),
                        funding_time=int(record["fundingTime"]),
                        mark_price=float(record.get("markPrice", 0.0)),
                    )
                )

    return funding_rates


def get_funding_cost_for_period(
    funding_rates: List[FundingRate],
    position_size: float,
    is_long: bool,
    start_time: int,
    end_time: int,
) -> float:
    """Calculate total funding cost for a holding period.

    Args:
        funding_rates: List of FundingRate objects
        position_size: Position size in quote currency
        is_long: True if long position, False if short
        start_time: Position entry timestamp in milliseconds
        end_time: Position exit timestamp in milliseconds

    Returns:
        Total funding cost (positive = paid, negative = received)

    Sign convention:
        - LONG with positive rate = PAYS (returns positive cost)
        - SHORT with positive rate = RECEIVES (returns negative cost)
        - LONG with negative rate = RECEIVES (returns negative cost)
        - SHORT with negative rate = PAYS (returns positive cost)
    """
    total_cost = 0.0

    for fr in funding_rates:
        # Only apply rates within holding period
        if start_time <= fr.funding_time <= end_time:
            if is_long:
                # Long pays positive rates
                total_cost += position_size * fr.funding_rate
            else:
                # Short receives positive rates (negative cost)
                total_cost -= position_size * fr.funding_rate

    return total_cost
