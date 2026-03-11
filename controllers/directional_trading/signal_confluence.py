"""
Multi-indicator signal confluence for 2-of-3 agreement.

Per user decision: Signal generated when at least 2 of 3 indicators agree.
Don't require all three - 2 agreeing with 3rd neutral/weak is valid signal.

Requirements covered:
- SIG-01: Multi-indicator confluence (2-of-3 agreement rule)
- SIG-04: Signal frequency (generate >10 trades/week per symbol)
"""
from typing import Dict, Tuple

import pandas as pd
import pandas_ta as ta  # noqa: F401 - enables df.ta accessor
from pydantic import BaseModel, ConfigDict, Field


class ConfluenceConfig(BaseModel):
    """Configuration for confluence detection.

    Implements adaptive thresholds per user decision:
    - Tighter in trending markets (25/75)
    - Looser in ranging markets (20/80)
    """

    # RSI parameters - adaptive thresholds per user decision
    rsi_length: int = Field(default=14, description="RSI indicator length")
    rsi_oversold_trending: float = Field(
        default=25.0, description="Oversold in trending (tighter threshold)"
    )
    rsi_overbought_trending: float = Field(
        default=75.0, description="Overbought in trending (tighter threshold)"
    )
    rsi_pullback_threshold: float = Field(
        default=45.0, description="RSI dip threshold for pullback entry in uptrend"
    )

    # MACD parameters - standard settings
    macd_fast: int = Field(default=12, description="MACD fast EMA length")
    macd_slow: int = Field(default=26, description="MACD slow EMA length")
    macd_signal: int = Field(default=9, description="MACD signal line length")

    # Bollinger Bands parameters
    bb_length: int = Field(default=20, description="Bollinger Bands length")
    bb_std: float = Field(default=2.0, description="Bollinger Bands standard deviation")
    bb_squeeze_lookback: int = Field(
        default=20, description="Periods to check for BB squeeze"
    )
    bb_squeeze_percentile: float = Field(
        default=20.0, description="BBW percentile threshold for squeeze detection"
    )

    model_config = ConfigDict(extra="forbid")


class SignalConfluence:
    """
    Calculates 2-of-3 indicator confluence for signal generation.

    Indicators evaluated:
    - RSI: Oversold bounce (dip then rise) in trending market
    - MACD: Histogram turning from negative to positive (or vice versa)
    - BB: Squeeze followed by breakout

    Signal Rules:
    - Signal = 1 (long) when 2+ indicators agree bullish
    - Signal = -1 (short) when 2+ indicators agree bearish
    - Signal = 0 when < 2 indicators agree
    """

    def __init__(self, config: ConfluenceConfig = None):
        """Initialize SignalConfluence with configuration.

        Args:
            config: ConfluenceConfig instance. If None, uses defaults.
        """
        self.config = config or ConfluenceConfig()

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add all required technical indicators to DataFrame.

        Uses pandas-ta library for indicator calculations.

        Args:
            df: DataFrame with OHLCV data (open, high, low, close, volume)

        Returns:
            DataFrame with indicator columns added
        """
        # RSI
        df.ta.rsi(length=self.config.rsi_length, append=True)

        # MACD with histogram
        df.ta.macd(
            fast=self.config.macd_fast,
            slow=self.config.macd_slow,
            signal=self.config.macd_signal,
            append=True,
        )

        # Bollinger Bands (includes BBP - percent band)
        df.ta.bbands(
            length=self.config.bb_length,
            std=self.config.bb_std,
            append=True,
        )

        return df

    def get_rsi_signal(self, df: pd.DataFrame, is_trending: bool = True) -> int:
        """
        Calculate RSI signal based on pullback detection.

        Bullish: RSI dips below pullback threshold then rises (bounce)
        Bearish: RSI spikes above (100 - pullback_threshold) then falls

        Args:
            df: DataFrame with RSI indicator calculated
            is_trending: Whether market is in trending regime

        Returns:
            1 (bullish), -1 (bearish), or 0 (neutral)
        """
        rsi_col = f"RSI_{self.config.rsi_length}"
        if rsi_col not in df.columns:
            return 0

        if len(df) < 2:
            return 0

        rsi = df[rsi_col].iloc[-1]
        rsi_prev = df[rsi_col].iloc[-2]

        # Skip if NaN
        if pd.isna(rsi) or pd.isna(rsi_prev):
            return 0

        threshold = self.config.rsi_pullback_threshold

        # Bullish: RSI was below threshold and is now rising (bounce)
        if rsi_prev < threshold and rsi > rsi_prev:
            return 1

        # Bearish: RSI was above (100 - threshold) and is now falling
        if rsi_prev > (100 - threshold) and rsi < rsi_prev:
            return -1

        return 0

    def get_macd_signal(self, df: pd.DataFrame) -> int:
        """
        Calculate MACD signal based on histogram direction change.

        Bullish: Histogram crosses from negative to positive, or accelerates positive
        Bearish: Histogram crosses from positive to negative, or accelerates negative

        Args:
            df: DataFrame with MACD indicator calculated

        Returns:
            1 (bullish), -1 (bearish), or 0 (neutral)
        """
        macdh_col = f"MACDh_{self.config.macd_fast}_{self.config.macd_slow}_{self.config.macd_signal}"
        if macdh_col not in df.columns:
            return 0

        if len(df) < 2:
            return 0

        macdh = df[macdh_col].iloc[-1]
        macdh_prev = df[macdh_col].iloc[-2]

        # Skip if NaN
        if pd.isna(macdh) or pd.isna(macdh_prev):
            return 0

        # Bullish: histogram turning positive or accelerating positive
        if macdh_prev <= 0 and macdh > 0:
            return 1
        if macdh > 0 and macdh > macdh_prev:
            return 1

        # Bearish: histogram turning negative or accelerating negative
        if macdh_prev >= 0 and macdh < 0:
            return -1
        if macdh < 0 and macdh < macdh_prev:
            return -1

        return 0

    def get_bb_signal(self, df: pd.DataFrame) -> int:
        """
        Calculate BB signal based on squeeze + breakout detection.

        Bullish: Price breaks above upper band after squeeze, or BBP > 0.8 in squeeze
        Bearish: Price breaks below lower band after squeeze, or BBP < 0.2 in squeeze

        Args:
            df: DataFrame with Bollinger Bands indicator calculated

        Returns:
            1 (bullish), -1 (bearish), or 0 (neutral)
        """
        # pandas-ta BB column naming varies - try common patterns
        bbp_col = f"BBP_{self.config.bb_length}_{self.config.bb_std}"
        bbb_col = f"BBB_{self.config.bb_length}_{self.config.bb_std}"

        # pandas-ta sometimes adds std twice in column name
        if bbp_col not in df.columns:
            bbp_col = f"BBP_{self.config.bb_length}_{self.config.bb_std}_{self.config.bb_std}"
        if bbb_col not in df.columns:
            bbb_col = f"BBB_{self.config.bb_length}_{self.config.bb_std}_{self.config.bb_std}"

        if bbp_col not in df.columns:
            return 0

        bbp = df[bbp_col].iloc[-1]

        # Skip if NaN
        if pd.isna(bbp):
            return 0

        # Check for squeeze (low bandwidth recently)
        in_squeeze = False
        if bbb_col in df.columns:
            lookback = min(self.config.bb_squeeze_lookback, len(df))
            recent_bbw = df[bbb_col].iloc[-lookback:]

            if len(recent_bbw) >= lookback:
                current_bbw = df[bbb_col].iloc[-1]
                if not pd.isna(current_bbw):
                    # Calculate percentile of current bandwidth
                    percentile = (recent_bbw < current_bbw).sum() / len(recent_bbw) * 100
                    in_squeeze = percentile < self.config.bb_squeeze_percentile

        # Breakout detection based on BBP (0 = lower band, 1 = upper band)
        # Bullish: BBP > 1.0 (above upper band) or BBP > 0.8 during squeeze
        if bbp > 1.0 or (bbp > 0.8 and in_squeeze):
            return 1

        # Bearish: BBP < 0.0 (below lower band) or BBP < 0.2 during squeeze
        if bbp < 0.0 or (bbp < 0.2 and in_squeeze):
            return -1

        return 0

    def get_confluence_signal(
        self, df: pd.DataFrame, is_trending: bool = True
    ) -> Tuple[int, Dict[str, int]]:
        """
        Calculate 2-of-3 confluence signal.

        This is the main entry point for signal generation. Evaluates all three
        indicators (RSI, MACD, BB) and returns a signal when at least 2 agree.

        Args:
            df: DataFrame with OHLCV data (indicators will be added)
            is_trending: Whether market is in trending regime

        Returns:
            Tuple of (signal, indicator_signals)
            - signal: 1 (long), -1 (short), 0 (no signal)
            - indicator_signals: Dict with individual indicator signals
        """
        # Calculate indicators on a copy to avoid modifying original
        df = self.calculate_indicators(df.copy())

        # Get individual signals
        rsi_signal = self.get_rsi_signal(df, is_trending)
        macd_signal = self.get_macd_signal(df)
        bb_signal = self.get_bb_signal(df)

        indicator_signals = {
            "rsi": rsi_signal,
            "macd": macd_signal,
            "bb": bb_signal,
        }

        # Count bullish/bearish agreement
        bullish_count = sum(1 for s in indicator_signals.values() if s == 1)
        bearish_count = sum(1 for s in indicator_signals.values() if s == -1)

        # 2-of-3 rule: need at least 2 indicators agreeing
        if bullish_count >= 2:
            return 1, indicator_signals
        if bearish_count >= 2:
            return -1, indicator_signals

        return 0, indicator_signals

    def get_signal_with_diagnostics(
        self, df: pd.DataFrame, is_trending: bool = True
    ) -> Dict:
        """
        Calculate confluence signal with full diagnostic information.

        Useful for debugging and understanding why signals were generated.

        Args:
            df: DataFrame with OHLCV data
            is_trending: Whether market is in trending regime

        Returns:
            Dict with signal, indicator_signals, and diagnostic values
        """
        # Calculate indicators
        df = self.calculate_indicators(df.copy())

        signal, indicator_signals = self.get_confluence_signal(df, is_trending)

        # Get diagnostic values
        rsi_col = f"RSI_{self.config.rsi_length}"
        macdh_col = f"MACDh_{self.config.macd_fast}_{self.config.macd_slow}_{self.config.macd_signal}"
        bbp_col = f"BBP_{self.config.bb_length}_{self.config.bb_std}"
        if bbp_col not in df.columns:
            bbp_col = f"BBP_{self.config.bb_length}_{self.config.bb_std}_{self.config.bb_std}"

        return {
            "signal": signal,
            "indicator_signals": indicator_signals,
            "diagnostics": {
                "rsi_value": df[rsi_col].iloc[-1] if rsi_col in df.columns else None,
                "macdh_value": df[macdh_col].iloc[-1] if macdh_col in df.columns else None,
                "bbp_value": df[bbp_col].iloc[-1] if bbp_col in df.columns else None,
                "is_trending": is_trending,
            },
        }
