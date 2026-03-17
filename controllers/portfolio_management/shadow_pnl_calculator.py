"""
Shadow P&L Calculator for shadow mode signal validation.

Calculates theoretical profit/loss from shadow signals by simulating exits
using subsequent 1-minute candle data. Implements triple barrier exit logic
(stop loss, take profit, trailing stop, time limit).

Key features:
- Exit simulation using 1-minute bar granularity
- Fill probability weighting for P&L contribution
- Transaction costs: 0.02% maker entry, 0.04% taker exit
- Funding rate application for open positions
"""
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional, Union

import pandas as pd


class ExitType(Enum):
    """Exit type for shadow signal P&L calculation."""
    STOP_LOSS = "STOP_LOSS"
    TAKE_PROFIT = "TAKE_PROFIT"
    TRAILING_STOP = "TRAILING_STOP"
    TIME_LIMIT = "TIME_LIMIT"
    STILL_OPEN = "STILL_OPEN"


@dataclass
class ExitResult:
    """Result of exit simulation for a shadow signal.

    Attributes:
        exit_price: Price at which position exited
        exit_type: Type of exit (SL, TP, trailing, time limit, still open)
        exit_timestamp: Timestamp of exit in milliseconds
        holding_period_minutes: Duration position was held
    """
    exit_price: float
    exit_type: ExitType
    exit_timestamp: int
    holding_period_minutes: int


@dataclass
class ShadowPnLResult:
    """Complete P&L result for a shadow signal.

    Attributes:
        signal_id: Unique identifier for the signal
        raw_pnl: P&L before fill probability weighting (in quote currency)
        weighted_pnl: P&L after fill probability weighting and fees
        fill_probability: Probability the order would have filled
        exit_type: How the position exited
        exit_price: Price at exit
        exit_timestamp: Timestamp of exit in milliseconds
        holding_period_minutes: Duration position was held
        funding_cost: Total funding costs paid/received during hold
        entry_fee: Fee paid on entry (0.02% maker)
        exit_fee: Fee paid on exit (0.04% taker)
    """
    signal_id: str
    raw_pnl: float
    weighted_pnl: float
    fill_probability: float
    exit_type: ExitType
    exit_price: float
    exit_timestamp: int
    holding_period_minutes: int
    funding_cost: float
    entry_fee: float
    exit_fee: float


# Transaction cost constants (per CONTEXT.md)
MAKER_FEE_RATE = 0.0002  # 0.02% for limit maker entry
TAKER_FEE_RATE = 0.0004  # 0.04% for market/stop exit


class ShadowPnLCalculator:
    """Calculates P&L for shadow signals using exit simulation.

    Walks through 1-minute candles after signal entry to determine which
    triple barrier triggers first (stop loss, take profit, trailing stop,
    or time limit). Applies transaction costs and fill probability weighting.

    Args:
        time_limit_minutes: Maximum holding period before forced exit (None = no limit)
        trailing_stop_activation_pct: Profit % to activate trailing stop (None = disabled)
        trailing_stop_delta_pct: Distance below peak to trigger trailing stop

    Example:
        calculator = ShadowPnLCalculator(time_limit_minutes=45)
        result = calculator.calculate_signal_pnl(
            signal=shadow_signal_dict,
            exit_candles=candles_df,
            funding_rates=[]
        )
    """

    def __init__(
        self,
        time_limit_minutes: Optional[int] = 45,  # Default 45 min per CONTEXT.md
        trailing_stop_activation_pct: Optional[float] = None,
        trailing_stop_delta_pct: Optional[float] = None,
    ):
        self.time_limit_minutes = time_limit_minutes
        self.trailing_stop_activation_pct = trailing_stop_activation_pct
        self.trailing_stop_delta_pct = trailing_stop_delta_pct

    def _simulate_exit(
        self,
        signal: Dict[str, Any],
        candles: pd.DataFrame,
    ) -> ExitResult:
        """Simulate exit by walking through candles and checking barriers.

        Args:
            signal: Signal dict with entry_price, stop_loss_price, take_profit_price, signal_type
            candles: DataFrame with timestamp, open, high, low, close columns

        Returns:
            ExitResult with exit price, type, timestamp, and holding period
        """
        entry_price = signal["estimated_fill_price"]
        stop_loss_price = signal["stop_loss_price"]
        take_profit_price = signal["take_profit_price"]
        signal_type = signal["signal_type"]  # "long" or "short"
        signal_timestamp = signal["timestamp"]

        is_long = signal_type.lower() == "long"

        # Handle empty candles
        if candles.empty:
            return ExitResult(
                exit_price=entry_price,
                exit_type=ExitType.STILL_OPEN,
                exit_timestamp=signal_timestamp,
                holding_period_minutes=0
            )

        # Trailing stop state
        trailing_stop_active = False
        trailing_stop_level = None
        peak_pnl_pct = 0.0

        # Calculate time limit timestamp if set
        time_limit_ts = None
        if self.time_limit_minutes is not None:
            time_limit_ts = signal_timestamp + self.time_limit_minutes * 60 * 1000

        # Walk through each candle
        for _, candle in candles.iterrows():
            candle_ts = int(candle["timestamp"])
            candle_high = candle["high"]
            candle_low = candle["low"]
            candle_close = candle["close"]

            # Calculate minutes from entry
            minutes_held = (candle_ts - signal_timestamp) // (60 * 1000)

            # Calculate current P&L percentage for trailing stop logic
            if is_long:
                current_pnl_pct = (candle_high - entry_price) / entry_price
            else:
                current_pnl_pct = (entry_price - candle_low) / entry_price

            # Update trailing stop state
            # Track if we just activated this candle (can't trigger on same candle)
            just_activated = False
            if self.trailing_stop_activation_pct is not None and self.trailing_stop_delta_pct is not None:
                if current_pnl_pct > peak_pnl_pct:
                    peak_pnl_pct = current_pnl_pct

                # Activate trailing stop when profit exceeds activation threshold
                if peak_pnl_pct >= self.trailing_stop_activation_pct and not trailing_stop_active:
                    trailing_stop_active = True
                    just_activated = True

                # Update trailing stop level (always at peak - delta)
                if trailing_stop_active:
                    trailing_stop_level = peak_pnl_pct - self.trailing_stop_delta_pct

            # Check barriers in priority order (worst case first)

            # 1. Stop Loss
            if is_long:
                if candle_low <= stop_loss_price:
                    return ExitResult(
                        exit_price=stop_loss_price,
                        exit_type=ExitType.STOP_LOSS,
                        exit_timestamp=candle_ts,
                        holding_period_minutes=minutes_held
                    )
            else:  # short
                if candle_high >= stop_loss_price:
                    return ExitResult(
                        exit_price=stop_loss_price,
                        exit_type=ExitType.STOP_LOSS,
                        exit_timestamp=candle_ts,
                        holding_period_minutes=minutes_held
                    )

            # 2. Take Profit
            if is_long:
                if candle_high >= take_profit_price:
                    return ExitResult(
                        exit_price=take_profit_price,
                        exit_type=ExitType.TAKE_PROFIT,
                        exit_timestamp=candle_ts,
                        holding_period_minutes=minutes_held
                    )
            else:  # short
                if candle_low <= take_profit_price:
                    return ExitResult(
                        exit_price=take_profit_price,
                        exit_type=ExitType.TAKE_PROFIT,
                        exit_timestamp=candle_ts,
                        holding_period_minutes=minutes_held
                    )

            # 3. Trailing Stop (check current P&L vs trailing level)
            # Only check on candles AFTER activation (can't trigger on same candle)
            if trailing_stop_active and trailing_stop_level is not None and not just_activated:
                # For trailing stop, check if current P&L dropped below trailing level
                if is_long:
                    current_pnl_at_low = (candle_low - entry_price) / entry_price
                    if current_pnl_at_low <= trailing_stop_level:
                        # Exit at the trailing stop price level
                        trailing_exit_price = entry_price * (1 + trailing_stop_level)
                        return ExitResult(
                            exit_price=trailing_exit_price,
                            exit_type=ExitType.TRAILING_STOP,
                            exit_timestamp=candle_ts,
                            holding_period_minutes=minutes_held
                        )
                else:  # short
                    current_pnl_at_high = (entry_price - candle_high) / entry_price
                    if current_pnl_at_high <= trailing_stop_level:
                        trailing_exit_price = entry_price * (1 - trailing_stop_level)
                        return ExitResult(
                            exit_price=trailing_exit_price,
                            exit_type=ExitType.TRAILING_STOP,
                            exit_timestamp=candle_ts,
                            holding_period_minutes=minutes_held
                        )

            # 4. Time Limit
            if time_limit_ts is not None and candle_ts >= time_limit_ts:
                return ExitResult(
                    exit_price=candle_close,
                    exit_type=ExitType.TIME_LIMIT,
                    exit_timestamp=candle_ts,
                    holding_period_minutes=minutes_held
                )

        # No barrier hit - position still open
        last_candle = candles.iloc[-1]
        last_ts = int(last_candle["timestamp"])
        minutes_held = (last_ts - signal_timestamp) // (60 * 1000)

        return ExitResult(
            exit_price=last_candle["close"],
            exit_type=ExitType.STILL_OPEN,
            exit_timestamp=last_ts,
            holding_period_minutes=minutes_held
        )

    def _calculate_funding_cost(
        self,
        signal: Dict[str, Any],
        exit_timestamp: int,
        funding_rates: List[Any],
    ) -> float:
        """Calculate funding costs for the holding period.

        Args:
            signal: Signal dict with timestamp, signal_type, position_size_quote
            exit_timestamp: Exit timestamp in milliseconds
            funding_rates: List of FundingRate objects within the period

        Returns:
            Total funding cost (positive = paid, negative = received)
        """
        if not funding_rates:
            return 0.0

        signal_timestamp = signal["timestamp"]
        signal_type = signal["signal_type"]
        position_size = signal["position_size_quote"]
        is_long = signal_type.lower() == "long"

        total_funding = 0.0

        for fr in funding_rates:
            # Get funding time from object or dict
            if hasattr(fr, "funding_time"):
                funding_time = fr.funding_time
                rate = fr.funding_rate
            else:
                funding_time = fr.get("funding_time", 0)
                rate = fr.get("funding_rate", 0.0)

            # Only apply rates within holding period
            if signal_timestamp <= funding_time <= exit_timestamp:
                # Funding cost: position_size * rate
                # LONG with positive rate = PAYS (cost is positive)
                # SHORT with positive rate = RECEIVES (cost is negative)
                if is_long:
                    total_funding += position_size * rate
                else:
                    total_funding -= position_size * rate

        return total_funding

    def calculate_signal_pnl(
        self,
        signal: Union[Dict[str, Any], Any],
        exit_candles: pd.DataFrame,
        funding_rates: List[Any],
    ) -> ShadowPnLResult:
        """Calculate P&L for a shadow signal.

        Args:
            signal: ShadowSignal object or dict with required fields
            exit_candles: DataFrame with 1-minute candles after signal
            funding_rates: List of FundingRate objects for the period

        Returns:
            ShadowPnLResult with full P&L breakdown
        """
        # Convert signal to dict if it's an ORM object
        if not isinstance(signal, dict):
            signal = {
                "id": signal.id,
                "timestamp": signal.timestamp,
                "signal_type": signal.signal_type,
                "estimated_fill_price": signal.estimated_fill_price,
                "stop_loss_price": signal.stop_loss_price,
                "take_profit_price": signal.take_profit_price,
                "fill_probability": signal.fill_probability,
                "position_size_quote": signal.position_size_quote,
                "atr_value": signal.atr_value,
            }

        # Simulate exit
        exit_result = self._simulate_exit(signal, exit_candles)

        # Extract values
        entry_price = signal["estimated_fill_price"]
        exit_price = exit_result.exit_price
        position_size = signal["position_size_quote"]
        fill_probability = signal["fill_probability"]
        is_long = signal["signal_type"].lower() == "long"

        # Calculate raw P&L
        # raw_pnl = (exit_price - entry_price) / entry_price * side_multiplier * position_size
        side_multiplier = 1.0 if is_long else -1.0
        raw_pnl = ((exit_price - entry_price) / entry_price) * side_multiplier * position_size

        # Calculate transaction costs
        entry_fee = MAKER_FEE_RATE * position_size
        exit_fee = TAKER_FEE_RATE * position_size

        # Calculate funding cost
        funding_cost = self._calculate_funding_cost(
            signal,
            exit_result.exit_timestamp,
            funding_rates
        )

        # Calculate weighted P&L (after fees and funding)
        # weighted_pnl = (raw_pnl - entry_fee - exit_fee - funding_cost) * fill_probability
        net_pnl = raw_pnl - entry_fee - exit_fee - funding_cost
        weighted_pnl = net_pnl * fill_probability

        return ShadowPnLResult(
            signal_id=signal["id"],
            raw_pnl=raw_pnl,
            weighted_pnl=weighted_pnl,
            fill_probability=fill_probability,
            exit_type=exit_result.exit_type,
            exit_price=exit_price,
            exit_timestamp=exit_result.exit_timestamp,
            holding_period_minutes=exit_result.holding_period_minutes,
            funding_cost=funding_cost,
            entry_fee=entry_fee,
            exit_fee=exit_fee,
        )
