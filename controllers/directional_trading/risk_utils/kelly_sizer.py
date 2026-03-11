"""Kelly Criterion position sizing for directional trading strategies.

Implements Half Kelly position sizing with MTF (Multi-Timeframe) multiplier stacking.
Based on Phase 1 backtest results and user decisions from 02-CONTEXT.md.

User Decisions:
- Half Kelly sizing (50% of optimal Kelly fraction) by default
- Win rate and R:R from backtest: 50% win rate, 2:1 R:R
- Kelly position size multiplied by MTF multiplier (stacked)
- No artificial bounds - let Kelly determine position size freely

Formula:
    Kelly% = (W * R - L) / R
    Where:
        W = win rate (decimal, e.g., 0.50)
        L = loss rate = 1 - W
        R = reward/risk ratio (e.g., 2.0 for 2:1)

    Half Kelly = Kelly% * 0.5
"""
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field


class KellySizerConfig(BaseModel):
    """Configuration for Kelly Criterion position sizing.

    Default values based on Phase 1 backtest results:
    - 50% win rate (conservative estimate)
    - 2:1 reward-to-risk ratio (per user decision)
    - Half Kelly (0.5 fraction) for reduced volatility
    """

    win_rate: float = Field(
        default=0.50,
        ge=0.0,
        le=1.0,
        description="Historical win rate (0.0 to 1.0)"
    )
    reward_risk_ratio: float = Field(
        default=2.0,
        gt=0.0,
        description="Average win / average loss (e.g., 2.0 for 2:1)"
    )
    kelly_fraction: float = Field(
        default=0.5,
        gt=0.0,
        le=1.0,
        description="Fraction of full Kelly to use (0.5 = Half Kelly)"
    )


def calculate_half_kelly(
    win_rate: float,
    reward_risk_ratio: float,
    kelly_fraction: float = 0.5
) -> float:
    """Calculate Kelly Criterion position size.

    Formula: Kelly% = (W * R - L) / R
    where W = win rate, L = loss rate (1-W), R = reward/risk ratio

    Args:
        win_rate: Historical win rate (0.0 to 1.0)
        reward_risk_ratio: Average win / average loss (e.g., 2.0 for 2:1)
        kelly_fraction: Fraction of full Kelly to use (0.5 = Half Kelly)

    Returns:
        Position size as fraction (e.g., 0.125 = 12.5% of portfolio)

    Examples:
        >>> calculate_half_kelly(0.5, 2.0)  # Phase 1 params
        0.125
        >>> calculate_half_kelly(0.6, 2.0)  # Higher win rate
        0.2
        >>> calculate_half_kelly(0.3, 2.0)  # Negative edge
        0.0

    Note:
        Per user decision: no artificial bounds on Kelly > 0.5,
        but we still use Half Kelly (0.5x) as the default fraction.
        Negative Kelly values return 0 (no position recommended).
    """
    loss_rate = 1.0 - win_rate
    full_kelly = (win_rate * reward_risk_ratio - loss_rate) / reward_risk_ratio
    adjusted_kelly = full_kelly * kelly_fraction

    # Per user decision: no artificial bounds, but never negative
    return max(0.0, adjusted_kelly)


def calculate_position_size(
    base_amount: Decimal,
    kelly_fraction: float,
    mtf_multiplier: float = 1.0
) -> Decimal:
    """Calculate final position size with Kelly and MTF multiplier stacking.

    Combines Kelly Criterion fraction with Multi-Timeframe confidence multiplier
    from Phase 1 (regime_flex_v1).

    Args:
        base_amount: Base position size or portfolio value (Decimal for precision)
        kelly_fraction: Kelly fraction (typically from calculate_half_kelly())
        mtf_multiplier: MTF confidence multiplier from Phase 1
            - 1.0: All timeframes align
            - 0.5: One timeframe disagrees
            - 0.25: Two timeframes disagree

    Returns:
        Final position size as Decimal (base_amount * kelly_fraction * mtf_multiplier)

    Examples:
        >>> calculate_position_size(Decimal("1000"), 0.125, 1.0)
        Decimal('125')
        >>> calculate_position_size(Decimal("1000"), 0.125, 0.5)
        Decimal('62.5')
    """
    # Use Decimal for precise financial calculations
    kelly_decimal = Decimal(str(kelly_fraction))
    mtf_decimal = Decimal(str(mtf_multiplier))

    return base_amount * kelly_decimal * mtf_decimal
