"""
RegimeFlexV1 - Regime-Flexible Adaptive Trading Strategy

Enhanced with 2-of-3 indicator confluence and multi-timeframe confirmation.

Strategy Logic (post-enhancement):
1. TRENDING regime (ADX > 25): Use 2-of-3 confluence (RSI+MACD+BB) for signals
2. RANGING regime (ADX < 25): Skip entirely (no signals)
3. Position size adjusted by multi-TF filter (5m entry + 1h trend + 4h direction)

Per user decisions:
- 5m entry timeframe (not 15m)
- Skip ranging markets entirely (don't trade both directions)
- Soft MTF filter (adjusts position size, doesn't block signals)
"""
from decimal import Decimal
from typing import Dict, List, Optional

import pandas_ta as ta  # noqa: F401
from pydantic import Field, model_validator

from hummingbot.data_feed.candles_feed.data_types import CandlesConfig
from hummingbot.strategy_v2.controllers.directional_trading_controller_base import (
    DirectionalTradingControllerBase,
    DirectionalTradingControllerConfigBase,
)

# Import confluence and MTF modules from Plan 01-01 and 01-02
from controllers.directional_trading.signal_confluence import SignalConfluence, ConfluenceConfig
from controllers.directional_trading.multi_tf_filter import MultiTimeframeFilter, TimeframeConfig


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

    Enhanced Strategy Logic (per Plan 01-03):
    1. Detect market regime using ADX (>25 = trending, <25 = ranging)
    2. In TRENDING regime: Use 2-of-3 confluence (RSI+MACD+BB) for signals
    3. In RANGING regime: Skip entirely (signal=0, per user decision)
    4. Position size adjusted by MTF filter (5m entry + 1h trend + 4h direction)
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

        # Initialize confluence module (per Plan 01-01)
        confluence_config = ConfluenceConfig(
            rsi_length=config.rsi_length,
            rsi_pullback_threshold=config.rsi_pullback_threshold,
            bb_length=config.bb_length,
            bb_std=float(config.bb_std),
        )
        self.confluence = SignalConfluence(confluence_config)

        # Initialize MTF filter (per Plan 01-02)
        mtf_config = TimeframeConfig(
            entry_interval=config.interval,
            trend_interval=config.trend_interval,
            direction_interval=config.direction_interval,
            full_multiplier=config.mtf_full_multiplier,
            one_disagree_multiplier=config.mtf_one_disagree,
            two_disagree_multiplier=config.mtf_two_disagree,
        )
        self.mtf_filter = MultiTimeframeFilter(mtf_config)

        # Set up multi-TF candle configs (entry + trend + direction)
        if len(self.config.candles_config) == 0:
            self.config.candles_config = [
                # Entry timeframe (5m)
                CandlesConfig(
                    connector=config.candles_connector,
                    trading_pair=config.candles_trading_pair,
                    interval=config.interval,
                    max_records=self.max_records
                ),
                # Trend timeframe (1h)
                CandlesConfig(
                    connector=config.candles_connector,
                    trading_pair=config.candles_trading_pair,
                    interval=config.trend_interval,
                    max_records=100
                ),
                # Direction timeframe (4h)
                CandlesConfig(
                    connector=config.candles_connector,
                    trading_pair=config.candles_trading_pair,
                    interval=config.direction_interval,
                    max_records=50
                ),
            ]
        super().__init__(config, *args, **kwargs)

    async def update_processed_data(self):
        """Update processed data with regime detection, confluence signals, and MTF position sizing.

        Enhanced logic (per Plan 01-03):
        1. Fetch candles for all 3 timeframes (entry/trend/direction)
        2. Detect regime using ADX
        3. In RANGING regime (ADX < 25): Skip entirely (signal=0)
        4. In TRENDING regime (ADX > 25): Use 2-of-3 confluence for signals
        5. Apply MTF soft filter to adjust position size
        """
        # Fetch candles for all timeframes
        entry_df = self.market_data_provider.get_candles_df(
            connector_name=self.config.candles_connector,
            trading_pair=self.config.candles_trading_pair,
            interval=self.config.interval,
            max_records=self.max_records
        )
        trend_df = self.market_data_provider.get_candles_df(
            connector_name=self.config.candles_connector,
            trading_pair=self.config.candles_trading_pair,
            interval=self.config.trend_interval,
            max_records=100
        )
        direction_df = self.market_data_provider.get_candles_df(
            connector_name=self.config.candles_connector,
            trading_pair=self.config.candles_trading_pair,
            interval=self.config.direction_interval,
            max_records=50
        )

        if entry_df is None or len(entry_df) < self.max_records - 10:
            # Not enough data
            self.processed_data["signal"] = 0
            self.processed_data["regime"] = 0
            self.processed_data["position_size_multiplier"] = 1.0
            self.processed_data["indicator_signals"] = {}
            self.processed_data["tf_signals"] = {}
            return

        # ============ REGIME DETECTION ============
        # ADX for trend strength
        entry_df.ta.adx(length=self.config.adx_length, append=True)
        adx_col = f"ADX_{self.config.adx_length}"
        current_adx = entry_df[adx_col].iloc[-1]

        # Classify regime using ADX thresholds
        is_trending = current_adx > self.config.adx_trend_threshold
        is_ranging = current_adx < self.config.adx_range_threshold

        # ============ RANGING REGIME: SKIP ENTIRELY ============
        # Per user decision: Don't trade in ranging markets
        if is_ranging:
            self.processed_data["signal"] = 0
            self.processed_data["regime"] = 0
            self.processed_data["regime_name"] = "RANGING_SKIP"
            self.processed_data["position_size_multiplier"] = 1.0
            self.processed_data["adx"] = current_adx
            self.processed_data["indicator_signals"] = {}
            self.processed_data["tf_signals"] = {}
            self._set_features(entry_df)
            return

        # ============ TRENDING REGIME: USE 2-OF-3 CONFLUENCE ============
        # Get signal from confluence module (RSI + MACD + BB with 2-of-3 rule)
        signal, indicator_signals = self.confluence.get_confluence_signal(
            entry_df.copy(), is_trending=True
        )

        # ============ APPLY MTF SOFT FILTER FOR POSITION SIZING ============
        multiplier = 1.0
        tf_signals: Dict[str, int] = {}

        if trend_df is not None and direction_df is not None and len(trend_df) > 20 and len(direction_df) > 10:
            signal, multiplier, tf_signals = self.mtf_filter.apply_filter(
                signal, trend_df, direction_df
            )
        else:
            tf_signals = {"entry": signal, "trend": 0, "direction": 0}

        # ============ DETERMINE REGIME DIRECTION ============
        entry_df.ta.ema(length=self.config.ema_filter, append=True)
        ema_filter_col = f"EMA_{self.config.ema_filter}"
        if entry_df["close"].iloc[-1] > entry_df[ema_filter_col].iloc[-1]:
            regime = 1  # Trending UP
            regime_name = "TRENDING_UP"
        else:
            regime = -1  # Trending DOWN
            regime_name = "TRENDING_DOWN"

        # ============ UPDATE PROCESSED DATA ============
        self.processed_data["signal"] = signal
        self.processed_data["regime"] = regime
        self.processed_data["regime_name"] = regime_name
        self.processed_data["position_size_multiplier"] = multiplier
        self.processed_data["adx"] = current_adx
        self.processed_data["indicator_signals"] = indicator_signals
        self.processed_data["tf_signals"] = tf_signals
        self._set_features(entry_df)

    def _set_features(self, df):
        """Set features DataFrame for backtesting, handling NaN cleanup.

        The backtesting engine's prepare_market_data() uses dropna() which
        removes ALL rows where ANY column is NaN. We need to clean up NaN
        values to prevent all rows being dropped.
        """
        # Forward-fill then back-fill indicator columns to handle warmup period NaN values
        for col in df.columns:
            if df[col].isna().any():
                df[col] = df[col].ffill().bfill()

        # Ensure signal column exists and is filled
        if "signal" not in df.columns:
            df["signal"] = 0
        df["signal"] = df["signal"].fillna(0)

        # Ensure regime column exists and is filled
        if "regime" not in df.columns:
            df["regime"] = 0
        df["regime"] = df["regime"].fillna(0)

        self.processed_data["features"] = df
