"""
Multi-timeframe soft filter for position size adjustment.

Per user decision: Higher TF disagreement reduces position size, doesn't block entry.
- All TFs agree: 1.0x position
- 1 TF disagrees: 0.5x position
- 2 TFs disagree: 0.25x position (still enters, just smaller)

Timeframes: 5m entry + 1h trend + 4h direction
"""
from typing import Dict, Tuple

import pandas as pd
from pydantic import BaseModel, Field


class TimeframeConfig(BaseModel):
    """Configuration for multi-timeframe filter."""

    # Timeframe settings (per user decision: 5m entry + 1h trend + 4h direction)
    entry_interval: str = Field(default="5m", description="Entry timeframe")
    trend_interval: str = Field(default="1h", description="Trend confirmation timeframe")
    direction_interval: str = Field(default="4h", description="Direction confirmation timeframe")

    # EMA for trend detection
    trend_ema_length: int = Field(default=21, description="EMA length for trend detection")
    direction_ema_length: int = Field(default=50, description="EMA length for direction")

    # Position size adjustments (per user decision)
    full_multiplier: float = Field(default=1.0, description="Full size when all agree")
    one_disagree_multiplier: float = Field(default=0.5, description="Size when 1 TF disagrees")
    two_disagree_multiplier: float = Field(default=0.25, description="Size when 2 TFs disagree")


class MultiTimeframeFilter:
    """
    Soft filter that adjusts position size based on higher TF alignment.

    This is NOT a blocking filter - it always allows the signal through,
    but adjusts position size based on confirmation from higher timeframes.
    """

    def __init__(self, config: TimeframeConfig = None):
        self.config = config or TimeframeConfig()

    def _calculate_ema(self, series: pd.Series, length: int) -> pd.Series:
        """
        Calculate Exponential Moving Average.

        Uses the standard EMA formula:
        EMA = (Price * k) + (Previous EMA * (1 - k))
        where k = 2 / (length + 1)

        Args:
            series: Price series (typically close prices)
            length: EMA period

        Returns:
            Series with EMA values
        """
        return series.ewm(span=length, adjust=False).mean()

    def get_trend_direction(self, df: pd.DataFrame, ema_length: int) -> int:
        """
        Detect trend direction using EMA position.

        Args:
            df: DataFrame with OHLCV data
            ema_length: EMA period for trend detection

        Returns:
            1 (bullish), -1 (bearish), 0 (neutral/insufficient data)
        """
        if df is None or len(df) < ema_length:
            return 0

        ema_col = f"EMA_{ema_length}"

        # Calculate EMA if not present
        if ema_col not in df.columns:
            df = df.copy()
            df[ema_col] = self._calculate_ema(df["close"], ema_length)

        if ema_col not in df.columns:
            return 0

        current_close = df["close"].iloc[-1]
        ema_value = df[ema_col].iloc[-1]

        # Handle NaN EMA (insufficient data for warmup)
        if pd.isna(ema_value):
            return 0

        # Bullish: Price above EMA
        if current_close > ema_value:
            return 1

        # Bearish: Price below EMA
        if current_close < ema_value:
            return -1

        return 0

    def get_timeframe_signals(
        self,
        entry_df: pd.DataFrame,
        trend_df: pd.DataFrame,
        direction_df: pd.DataFrame
    ) -> Dict[str, int]:
        """
        Get trend signals from each timeframe.

        Args:
            entry_df: 5m candles DataFrame
            trend_df: 1h candles DataFrame
            direction_df: 4h candles DataFrame

        Returns:
            Dict with signals for each timeframe
        """
        return {
            "entry": self.get_trend_direction(entry_df, self.config.trend_ema_length),
            "trend": self.get_trend_direction(trend_df, self.config.trend_ema_length),
            "direction": self.get_trend_direction(direction_df, self.config.direction_ema_length)
        }

    def calculate_position_multiplier(
        self,
        entry_signal: int,
        trend_df: pd.DataFrame,
        direction_df: pd.DataFrame
    ) -> Tuple[float, Dict[str, int]]:
        """
        Calculate position size multiplier based on TF alignment.

        This is a SOFT filter - it never blocks, only adjusts size.

        Args:
            entry_signal: Signal from entry timeframe (1, -1, or 0)
            trend_df: 1h candles for trend confirmation
            direction_df: 4h candles for direction confirmation

        Returns:
            Tuple of (multiplier, tf_signals)
            - multiplier: Position size multiplier (0.25 to 1.0)
            - tf_signals: Dict showing each TF's signal
        """
        if entry_signal == 0:
            return 1.0, {"entry": 0, "trend": 0, "direction": 0}

        # Get higher TF signals
        trend_signal = self.get_trend_direction(trend_df, self.config.trend_ema_length)
        direction_signal = self.get_trend_direction(direction_df, self.config.direction_ema_length)

        tf_signals = {
            "entry": entry_signal,
            "trend": trend_signal,
            "direction": direction_signal
        }

        # Count disagreements (signal != entry_signal and signal != 0)
        disagreements = 0
        if trend_signal != 0 and trend_signal != entry_signal:
            disagreements += 1
        if direction_signal != 0 and direction_signal != entry_signal:
            disagreements += 1

        # Apply multiplier based on disagreements
        if disagreements == 0:
            multiplier = self.config.full_multiplier
        elif disagreements == 1:
            multiplier = self.config.one_disagree_multiplier
        else:  # 2 disagreements
            multiplier = self.config.two_disagree_multiplier

        return multiplier, tf_signals

    def apply_filter(
        self,
        signal: int,
        trend_df: pd.DataFrame,
        direction_df: pd.DataFrame
    ) -> Tuple[int, float, Dict[str, int]]:
        """
        Apply multi-TF filter to a signal.

        IMPORTANT: This is a SOFT filter. Signal is NEVER blocked.
        Position size is adjusted, not signal validity.

        Args:
            signal: Entry signal (1 for long, -1 for short, 0 for none)
            trend_df: 1h candles
            direction_df: 4h candles

        Returns:
            Tuple of (signal, multiplier, tf_signals)
            - signal: Same as input (never modified - soft filter)
            - multiplier: Position size multiplier
            - tf_signals: Dict showing TF alignment
        """
        if signal == 0:
            return 0, 1.0, {"entry": 0, "trend": 0, "direction": 0}

        multiplier, tf_signals = self.calculate_position_multiplier(
            signal, trend_df, direction_df
        )

        # Signal is NEVER blocked - this is a soft filter
        return signal, multiplier, tf_signals
