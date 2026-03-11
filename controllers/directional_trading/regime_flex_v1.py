"""
RegimeFlexV1 - Regime-Flexible Adaptive Trading Strategy

A hybrid strategy that dynamically switches between trend-following and mean-reversion
modes based on detected market regime:

1. TRENDING regime (ADX > threshold): Uses EMA crossover + SuperTrend confirmation
2. RANGING regime (ADX < threshold): Uses Bollinger Bands + RSI mean-reversion

This approach avoids:
- Trend-following whipsaws in ranging markets
- Mean-reversion "falling knife" in strong trends
"""
from decimal import Decimal
from typing import List, Optional

import pandas_ta as ta  # noqa: F401
from pydantic import Field, model_validator

from hummingbot.data_feed.candles_feed.data_types import CandlesConfig
from hummingbot.strategy_v2.controllers.directional_trading_controller_base import (
    DirectionalTradingControllerBase,
    DirectionalTradingControllerConfigBase,
)


class RegimeFlexV1ControllerConfig(DirectionalTradingControllerConfigBase):
    """Configuration for RegimeFlexV1 adaptive strategy.

    Enhanced with confluence and multi-timeframe parameters per Plan 01-03.
    """

    controller_name: str = "regime_flex_v1"
    candles_config: List[CandlesConfig] = []
    candles_connector: Optional[str] = Field(default=None)
    candles_trading_pair: Optional[str] = Field(default=None)

    # Entry timeframe - changed from 15m to 5m per user decision
    interval: str = Field(default="5m", description="Entry timeframe (5m per user decision)")

    # Multi-timeframe intervals (per user decision: 5m entry + 1h trend + 4h direction)
    trend_interval: str = Field(default="1h", description="Trend confirmation timeframe")
    direction_interval: str = Field(default="4h", description="Direction confirmation timeframe")

    # Regime Detection Parameters
    adx_length: int = Field(default=14, description="ADX indicator length")
    adx_trend_threshold: float = Field(
        default=25.0,
        description="ADX above this = trending market"
    )
    adx_range_threshold: float = Field(
        default=20.0,
        description="ADX below this = ranging market"
    )
    ema_filter: int = Field(
        default=200,
        description="Long-term trend filter EMA"
    )

    # Trend-Following Parameters (used in trending regime)
    ema_short: int = Field(default=8, description="Fast EMA for trend signals")
    ema_medium: int = Field(default=21, description="Medium EMA for trend signals")
    supertrend_length: int = Field(default=10, description="SuperTrend ATR length")
    supertrend_mult: Decimal = Field(
        default=Decimal("3.0"),
        description="SuperTrend ATR multiplier"
    )

    # Mean-Reversion Parameters (used in ranging regime)
    bb_length: int = Field(default=20, description="Bollinger Bands length")
    bb_std: Decimal = Field(default=Decimal("2.0"), description="Bollinger Bands std dev")
    bb_long_threshold: Decimal = Field(
        default=Decimal("0.1"),
        description="BBP below this triggers long (mean-reversion)"
    )
    bb_short_threshold: Decimal = Field(
        default=Decimal("0.9"),
        description="BBP above this triggers short (mean-reversion)"
    )
    rsi_length: int = Field(default=14, description="RSI length")
    rsi_oversold: float = Field(
        default=30.0,
        description="RSI below this confirms oversold"
    )
    rsi_overbought: float = Field(
        default=70.0,
        description="RSI above this confirms overbought"
    )

    # Confluence parameters (per Plan 01-01)
    rsi_pullback_threshold: float = Field(
        default=45.0,
        description="RSI dip threshold for pullback entry"
    )
    confluence_min_agree: int = Field(
        default=2,
        description="Minimum indicators to agree (2-of-3 rule)"
    )

    # Position size multipliers for MTF filter (per Plan 01-02)
    mtf_full_multiplier: float = Field(
        default=1.0,
        description="Position size when all TFs agree"
    )
    mtf_one_disagree: float = Field(
        default=0.5,
        description="Position size when 1 TF disagrees"
    )
    mtf_two_disagree: float = Field(
        default=0.25,
        description="Position size when 2 TFs disagree"
    )

    @model_validator(mode="after")
    def set_candles_defaults(self):
        if self.candles_connector is None:
            self.candles_connector = self.connector_name
        if self.candles_trading_pair is None:
            self.candles_trading_pair = self.trading_pair
        return self


class RegimeFlexV1Controller(DirectionalTradingControllerBase):
    """
    Regime-Flexible Adaptive Trading Controller.

    Strategy Logic:
    1. Detect market regime using ADX
    2. In TRENDING regime: Use EMA crossover + SuperTrend confirmation
    3. In RANGING regime: Use Bollinger Bands + RSI mean-reversion
    """

    def __init__(self, config: RegimeFlexV1ControllerConfig, *args, **kwargs):
        self.config = config

        # Calculate max records needed for all indicators
        self.max_records = max(
            config.adx_length + 10,
            config.ema_filter + 10,
            config.ema_short,
            config.ema_medium,
            config.supertrend_length + 10,
            config.bb_length + 10,
            config.rsi_length + 10,
        ) + 50  # Extra buffer

        if len(self.config.candles_config) == 0:
            self.config.candles_config = [CandlesConfig(
                connector=config.candles_connector,
                trading_pair=config.candles_trading_pair,
                interval=config.interval,
                max_records=self.max_records
            )]
        super().__init__(config, *args, **kwargs)

    async def update_processed_data(self):
        """Update processed data with regime detection and signals."""
        df = self.market_data_provider.get_candles_df(
            connector_name=self.config.candles_connector,
            trading_pair=self.config.candles_trading_pair,
            interval=self.config.interval,
            max_records=self.max_records
        )

        if df is None or len(df) < self.max_records - 10:
            # Not enough data
            self.processed_data["signal"] = 0
            self.processed_data["regime"] = 0
            return

        # ============ REGIME DETECTION ============
        # ADX for trend strength
        df.ta.adx(length=self.config.adx_length, append=True)
        adx_col = f"ADX_{self.config.adx_length}"

        # Long-term trend filter
        df.ta.ema(length=self.config.ema_filter, append=True)
        ema_filter_col = f"EMA_{self.config.ema_filter}"

        # Classify regime:
        # 1 = Trending UP, -1 = Trending DOWN, 0 = Ranging
        df["regime"] = 0  # Default: Ranging

        trending_up = (
            (df[adx_col] > self.config.adx_trend_threshold) &
            (df["close"] > df[ema_filter_col])
        )
        trending_down = (
            (df[adx_col] > self.config.adx_trend_threshold) &
            (df["close"] < df[ema_filter_col])
        )
        ranging = df[adx_col] < self.config.adx_range_threshold

        df.loc[trending_up, "regime"] = 1
        df.loc[trending_down, "regime"] = -1
        df.loc[ranging, "regime"] = 0

        # ============ TREND-FOLLOWING SIGNALS ============
        # Triple EMA
        df.ta.ema(length=self.config.ema_short, append=True)
        df.ta.ema(length=self.config.ema_medium, append=True)

        short_ema = df[f"EMA_{self.config.ema_short}"]
        medium_ema = df[f"EMA_{self.config.ema_medium}"]
        filter_ema = df[ema_filter_col]

        # SuperTrend for confirmation
        df.ta.supertrend(
            length=self.config.supertrend_length,
            multiplier=float(self.config.supertrend_mult),
            append=True
        )
        st_dir_col = f"SUPERTd_{self.config.supertrend_length}_{float(self.config.supertrend_mult)}"

        # Trend-following entry conditions
        tf_long = (
            (df["regime"] == 1) &
            (short_ema > medium_ema) &
            (medium_ema > filter_ema) &
            (df[st_dir_col] == 1)  # SuperTrend bullish
        )

        tf_short = (
            (df["regime"] == -1) &
            (short_ema < medium_ema) &
            (medium_ema < filter_ema) &
            (df[st_dir_col] == -1)  # SuperTrend bearish
        )

        # ============ MEAN-REVERSION SIGNALS ============
        # Bollinger Bands
        df.ta.bbands(
            length=self.config.bb_length,
            std=float(self.config.bb_std),
            append=True
        )
        # pandas_ta column naming: BBP_{length}_{std}_{std} (std appears twice)
        bbp_col = f"BBP_{self.config.bb_length}_{float(self.config.bb_std)}_{float(self.config.bb_std)}"
        if bbp_col not in df.columns:
            bbp_col = f"BBP_{self.config.bb_length}_{float(self.config.bb_std)}"

        # RSI for confirmation
        df.ta.rsi(length=self.config.rsi_length, append=True)
        rsi_col = f"RSI_{self.config.rsi_length}"

        # Mean-reversion entry conditions
        # Long: Price at lower BB + RSI oversold + price bouncing
        mr_long = (
            (df["regime"] == 0) &
            (df[bbp_col] < float(self.config.bb_long_threshold)) &
            (df[rsi_col] < self.config.rsi_oversold) &
            (df["close"] > df["close"].shift(1))  # Price bouncing up
        )

        # Short: Price at upper BB + RSI overbought + price reversing
        mr_short = (
            (df["regime"] == 0) &
            (df[bbp_col] > float(self.config.bb_short_threshold)) &
            (df[rsi_col] > self.config.rsi_overbought) &
            (df["close"] < df["close"].shift(1))  # Price reversing down
        )

        # ============ COMBINED SIGNAL ============
        df["signal"] = 0
        df.loc[tf_long | mr_long, "signal"] = 1
        df.loc[tf_short | mr_short, "signal"] = -1

        # ============ CLEAN UP NaN VALUES FOR BACKTESTING ============
        # The backtesting engine's prepare_market_data() uses dropna() which
        # removes ALL rows where ANY column is NaN. SuperTrend produces NaN
        # in SUPERTl/SUPERTs columns (only one band exists at a time).
        # We need to remove or fill these columns to prevent all rows being dropped.

        # Drop SuperTrend band columns (we only use direction column SUPERTd)
        st_prefix = f"SUPERT_{self.config.supertrend_length}_{float(self.config.supertrend_mult)}"
        st_l_col = f"SUPERTl_{self.config.supertrend_length}_{float(self.config.supertrend_mult)}"
        st_s_col = f"SUPERTs_{self.config.supertrend_length}_{float(self.config.supertrend_mult)}"
        cols_to_drop = [st_prefix, st_l_col, st_s_col]
        df = df.drop(columns=[c for c in cols_to_drop if c in df.columns], errors='ignore')

        # Forward-fill indicator columns to handle warmup period NaN values
        # Then back-fill any remaining NaN at the start
        indicator_cols = [adx_col, ema_filter_col, f"EMA_{self.config.ema_short}",
                         f"EMA_{self.config.ema_medium}", st_dir_col, bbp_col, rsi_col,
                         "ADXR_14_2", "DMP_14", "DMN_14"]
        for col in indicator_cols:
            if col in df.columns:
                df[col] = df[col].ffill().bfill()

        # Fill Bollinger Band columns
        bb_cols = [f"BBL_{self.config.bb_length}_{float(self.config.bb_std)}_{float(self.config.bb_std)}",
                   f"BBM_{self.config.bb_length}_{float(self.config.bb_std)}_{float(self.config.bb_std)}",
                   f"BBU_{self.config.bb_length}_{float(self.config.bb_std)}_{float(self.config.bb_std)}",
                   f"BBB_{self.config.bb_length}_{float(self.config.bb_std)}_{float(self.config.bb_std)}"]
        for col in bb_cols:
            if col in df.columns:
                df[col] = df[col].ffill().bfill()

        # Fill regime with 0 (ranging) for any NaN
        df["regime"] = df["regime"].fillna(0)

        # Fill signal with 0 for any NaN
        df["signal"] = df["signal"].fillna(0)

        # Update processed data
        self.processed_data["signal"] = df["signal"].iloc[-1]
        self.processed_data["regime"] = df["regime"].iloc[-1]
        self.processed_data["adx"] = df[adx_col].iloc[-1]
        self.processed_data["rsi"] = df[rsi_col].iloc[-1]
        self.processed_data["bbp"] = df[bbp_col].iloc[-1]
        self.processed_data["features"] = df

        # Store regime info for logging/debugging
        current_regime = df["regime"].iloc[-1]
        if current_regime == 1:
            self.processed_data["regime_name"] = "TRENDING_UP"
        elif current_regime == -1:
            self.processed_data["regime_name"] = "TRENDING_DOWN"
        else:
            self.processed_data["regime_name"] = "RANGING"
