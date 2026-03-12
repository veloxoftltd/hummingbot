"""
Strategy Selector - Regime-to-Strategy Mapping Logic

Maps market conditions to the appropriate strategy type:
- DIRECTIONAL: Trending markets (ADX > 25)
- GRID: Ranging markets (ADX < 25)
- FUNDING: Profitable funding rate opportunity (rate >= 0.01%, in entry window)
- NONE: No valid strategy for current conditions

Per CONTEXT.md:
- ADX threshold: 25 (same as RegimeFlexV1)
- Funding rate threshold: 0.01% per 8h (0.0001 as decimal)
- Entry window: 30-60 minutes before funding settlement
"""
from decimal import Decimal
from enum import Enum
from typing import Optional


class StrategyType(Enum):
    """Available strategy types for portfolio management.

    Each symbol can have exactly one active strategy at a time.
    """

    DIRECTIONAL = "directional"
    GRID = "grid"
    FUNDING = "funding"
    NONE = "none"


# Strategy selection thresholds (per CONTEXT.md and RESEARCH.md)
ADX_TREND_THRESHOLD = 25.0
MIN_FUNDING_RATE = Decimal("0.0001")  # 0.01% per 8h
ENTRY_WINDOW_START = 60 * 60  # 60 minutes before funding
ENTRY_WINDOW_END = 30 * 60  # 30 minutes before funding


def _is_funding_opportunity(
    funding_info,
    current_timestamp: int,
) -> bool:
    """Check if there's a profitable funding rate opportunity.

    A funding opportunity exists when:
    1. Funding rate >= MIN_FUNDING_RATE (0.01% per 8h)
    2. Current time is within entry window (30-60 min before funding)

    Args:
        funding_info: FundingInfo object with rate and next_funding_utc_timestamp
        current_timestamp: Current Unix timestamp in seconds

    Returns:
        True if profitable funding opportunity exists
    """
    if funding_info is None:
        return False

    # Check rate threshold (use absolute value for both positive and negative rates)
    rate = funding_info.rate
    if abs(rate) < MIN_FUNDING_RATE:
        return False

    # Check entry window timing
    time_to_funding = funding_info.next_funding_utc_timestamp - current_timestamp

    return ENTRY_WINDOW_END <= time_to_funding <= ENTRY_WINDOW_START


def select_strategy_for_regime(
    adx: float,
    funding_info,
    current_timestamp: int,
) -> StrategyType:
    """Select the appropriate strategy based on market conditions.

    Priority order (per RESEARCH.md):
    1. FUNDING - If profitable funding opportunity exists (overrides regime)
    2. GRID - If ADX < 25 (ranging market)
    3. DIRECTIONAL - If ADX > 25 (trending market)
    4. NONE - Edge cases (should rarely happen)

    Args:
        adx: Current ADX value for the symbol
        funding_info: FundingInfo object (or None if no funding data)
        current_timestamp: Current Unix timestamp in seconds

    Returns:
        StrategyType indicating which strategy to use

    Examples:
        >>> select_strategy_for_regime(20.0, None, 1704067200)
        StrategyType.GRID

        >>> select_strategy_for_regime(30.0, None, 1704067200)
        StrategyType.DIRECTIONAL
    """
    # Priority 1: Check for funding opportunity (overrides regime-based selection)
    if _is_funding_opportunity(funding_info, current_timestamp):
        return StrategyType.FUNDING

    # Priority 2: Regime-based selection
    if adx < ADX_TREND_THRESHOLD:
        # Ranging market - use grid trading
        return StrategyType.GRID
    else:
        # Trending market - use directional trading
        return StrategyType.DIRECTIONAL


def get_strategy_priority() -> list:
    """Get the priority order for strategy selection.

    Returns:
        List of StrategyType in priority order (highest first)
    """
    return [
        StrategyType.FUNDING,
        StrategyType.DIRECTIONAL,
        StrategyType.GRID,
        StrategyType.NONE,
    ]
