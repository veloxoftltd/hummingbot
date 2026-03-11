"""ATR-based barrier calculations for stop loss, take profit, and trailing stop.

This module provides volatility-adaptive risk controls that scale with market conditions.
Tight stops in calm markets, wider stops in volatile markets.

User Decisions (from 02-CONTEXT.md):
- Stop loss: 2x ATR below entry price (as percentage)
- Take profit: 2:1 R:R (take profit = 2x stop loss distance)
- Trailing activation: After position reaches 1R profit
- Trailing delta: 1.5x ATR behind price
"""

from decimal import Decimal
from typing import Optional

import pandas as pd
import pandas_ta as ta  # noqa: F401
from pydantic import BaseModel

from hummingbot.strategy_v2.executors.position_executor.data_types import TrailingStop


class ATRBarrierConfig(BaseModel):
    """Configuration for ATR-based barrier calculations.

    Attributes:
        atr_length: ATR period length (default: 14)
        stop_loss_atr_mult: Multiplier for stop loss distance (default: 2.0 per user decision)
        take_profit_rr_ratio: Risk-reward ratio for take profit (default: 2.0 per user decision)
        trailing_delta_atr_mult: Multiplier for trailing stop delta (default: 1.5 per user decision)
    """

    atr_length: int = 14
    stop_loss_atr_mult: float = 2.0
    take_profit_rr_ratio: float = 2.0
    trailing_delta_atr_mult: float = 1.5


def calculate_atr_barriers(
    df: pd.DataFrame,
    config: Optional[ATRBarrierConfig] = None,
    atr_length: Optional[int] = None,
) -> Optional[dict]:
    """Calculate ATR-based stop loss, take profit, and trailing stop.

    Args:
        df: DataFrame with 'high', 'low', 'close' columns
        config: ATRBarrierConfig with calculation parameters (optional)
        atr_length: ATR period length, overrides config if provided (optional)

    Returns:
        Dictionary with:
            - stop_loss: Decimal percentage (e.g., 0.04 = 4%)
            - take_profit: Decimal percentage
            - trailing_stop: TrailingStop with activation_price and trailing_delta
            - atr: Float ATR value for debugging/logging
        Or None if insufficient data or ATR is NaN.

    Raises:
        ValueError: If price is zero (division by zero would occur)

    Example:
        >>> df = pd.DataFrame({"high": [...], "low": [...], "close": [...]})
        >>> result = calculate_atr_barriers(df)
        >>> print(result["stop_loss"])  # Decimal("0.04")
        >>> print(result["trailing_stop"].activation_price)  # Decimal("0.04")
    """
    # Use config or defaults
    if config is None:
        config = ATRBarrierConfig()

    # Allow atr_length override
    atr_period = atr_length if atr_length is not None else config.atr_length

    # Check for sufficient data
    if len(df) < atr_period:
        return None

    # Calculate ATR using pandas_ta
    atr_series = ta.atr(df["high"], df["low"], df["close"], length=atr_period)

    # Handle case where ATR calculation fails (returns None)
    if atr_series is None:
        return None

    # Get current ATR value (last row)
    current_atr = atr_series.iloc[-1]

    # Handle NaN ATR
    if pd.isna(current_atr):
        return None

    # Get current price (close of last row)
    current_price = df["close"].iloc[-1]

    # Handle zero price
    if current_price == 0 or pd.isna(current_price):
        raise ValueError("Cannot calculate barriers: price is zero or NaN")

    # Calculate distances as percentages per user decisions:
    # Stop loss = stop_loss_atr_mult * ATR / price
    stop_loss_pct = config.stop_loss_atr_mult * current_atr / current_price

    # Take profit = stop_loss * take_profit_rr_ratio (2:1 R:R)
    take_profit_pct = stop_loss_pct * config.take_profit_rr_ratio

    # Trailing activation = stop_loss (activate at 1R profit)
    trailing_activation_pct = stop_loss_pct

    # Trailing delta = trailing_delta_atr_mult * ATR / price
    trailing_delta_pct = config.trailing_delta_atr_mult * current_atr / current_price

    # Convert to Decimal for TripleBarrierConfig compatibility
    stop_loss = Decimal(str(stop_loss_pct))
    take_profit = Decimal(str(take_profit_pct))
    activation_price = Decimal(str(trailing_activation_pct))
    trailing_delta = Decimal(str(trailing_delta_pct))

    return {
        "stop_loss": stop_loss,
        "take_profit": take_profit,
        "trailing_stop": TrailingStop(
            activation_price=activation_price,
            trailing_delta=trailing_delta
        ),
        "atr": float(current_atr),  # For debugging/logging
    }
