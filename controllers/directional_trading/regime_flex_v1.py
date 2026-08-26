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

IMPORTANT: Signal computation is vectorized for backtesting compatibility.
The features DataFrame contains signals for ALL historical rows, not just the latest.
"""
from decimal import Decimal
from typing import Dict, List, Optional

import pandas as pd
import pandas_ta as ta  # noqa: F401
from pydantic import Field, model_validator

from controllers.directional_trading.risk_utils import (
    ATRBarrierConfig,
    DrawdownMonitor,
    DrawdownState,
    calculate_atr_barriers,
    calculate_half_kelly,
)
from hummingbot.core.data_type.common import OrderType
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

    # Per-pair interval overrides (TF-01, Phase 13)
    per_pair_intervals: Dict[str, str] = Field(
        default_factory=dict,
        description="Per-pair interval overrides: {'LINK-USDT': '15m', 'BTC-USDT': '1h'}"
    )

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

    # Risk Management - ATR Barriers (RISK-01, RISK-02, RISK-05)
    atr_barrier_length: int = Field(
        default=14,
        description="ATR period for barrier calculation"
    )
    stop_loss_atr_mult: float = Field(
        default=2.0,
        description="Stop loss = N * ATR (per user decision: 2x ATR)"
    )
    take_profit_rr_ratio: float = Field(
        default=2.0,
        description="Take profit = stop_loss * ratio (2:1 R:R)"
    )
    trailing_delta_atr_mult: float = Field(
        default=1.5,
        description="Trailing delta = N * ATR (per user decision: 1.5x ATR)"
    )

    # Risk Management - Kelly Sizing (RISK-03)
    kelly_win_rate: float = Field(
        default=0.50,
        description="Historical win rate for Kelly (Phase 1 backtest: 50%)"
    )
    kelly_rr_ratio: float = Field(
        default=2.0,
        description="Risk/reward ratio for Kelly (2:1 per user decision)"
    )
    kelly_fraction: float = Field(
        default=0.5,
        description="Fraction of Kelly to use (0.5 = Half Kelly)"
    )

    # Risk Management - Drawdown (RISK-04)
    drawdown_alert_threshold: float = Field(
        default=0.10,
        description="Drawdown % to trigger warning (10%)"
    )
    drawdown_halt_threshold: float = Field(
        default=0.20,
        description="Drawdown % to halt trading (20%)"
    )
    drawdown_resume_threshold: float = Field(
        default=0.10,
        description="Drawdown % to resume trading (10%)"
    )

    # Order Execution (EXEC-01)
    entry_order_type: OrderType = Field(
        default=OrderType.LIMIT_MAKER,
        description="Order type for entries (LIMIT_MAKER for 0.02% maker fees)"
    )
    entry_timeout_seconds: int = Field(
        default=15,
        description="Seconds before unfilled LIMIT_MAKER converts to MARKET"
    )
    stop_loss_order_type: OrderType = Field(
        default=OrderType.MARKET,
        description="Order type for stop loss (MARKET for guaranteed fill)"
    )
    take_profit_order_type: OrderType = Field(
        default=OrderType.LIMIT,
        description="Order type for take profit (LIMIT at target price)"
    )

    @model_validator(mode="after")
    def set_candles_defaults(self):
        if self.candles_connector is None:
            self.candles_connector = self.connector_name
        if self.candles_trading_pair is None:
            self.candles_trading_pair = self.trading_pair
        return self

    def get_effective_interval(self, trading_pair: str) -> str:
        """Get interval for a specific pair, falling back to default.

        Per-pair intervals set by Phase 13 optimization take precedence.
        If pair not in per_pair_intervals, uses global interval field.

        Args:
            trading_pair: Trading pair symbol (e.g., "LINK-USDT")

        Returns:
            Interval string (e.g., "5m", "15m", "1h")
        """
        return self.per_pair_intervals.get(trading_pair, self.interval)


class RegimeFlexV1Controller(DirectionalTradingControllerBase):
    """
    Regime-Flexible Adaptive Trading Controller.

    Enhanced Strategy Logic (per Plan 01-03):
    1. Detect market regime using ADX (>25 = trending, <25 = ranging)
    2. In TRENDING regime: Use 2-of-3 confluence (RSI+MACD+BB) for signals
    3. In RANGING regime: Skip entirely (signal=0, per user decision)
    4. Position size adjusted by MTF filter (5m entry + 1h trend + 4h direction)

    IMPORTANT: Signal computation is VECTORIZED for backtesting compatibility.
    The features DataFrame contains signals for ALL historical rows.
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
            26 + 9,  # MACD slow + signal
        ) + 50  # Extra buffer

        # Set up candle config (entry timeframe only for vectorized backtesting)
        if len(self.config.candles_config) == 0:
            self.config.candles_config = [
                CandlesConfig(
                    connector=config.candles_connector,
                    trading_pair=config.candles_trading_pair,
                    interval=config.interval,
                    max_records=self.max_records
                ),
            ]
        super().__init__(config, *args, **kwargs)

        # Initialize risk management components (Phase 2)
        self.drawdown_monitor = DrawdownMonitor(
            alert_threshold=config.drawdown_alert_threshold,
            halt_threshold=config.drawdown_halt_threshold,
            resume_threshold=config.drawdown_resume_threshold,
        )

        # ATR barrier config (used in update_processed_data)
        self.atr_barrier_config = ATRBarrierConfig(
            atr_length=config.atr_barrier_length,
            stop_loss_atr_mult=config.stop_loss_atr_mult,
            take_profit_rr_ratio=config.take_profit_rr_ratio,
            trailing_delta_atr_mult=config.trailing_delta_atr_mult,
        )

        # Calculate Kelly fraction once (doesn't change during session)
        self.kelly_position_fraction = calculate_half_kelly(
            win_rate=config.kelly_win_rate,
            reward_risk_ratio=config.kelly_rr_ratio,
            kelly_fraction=config.kelly_fraction,
        )

        # Dashboard metrics (reset daily in live trading)
        self._daily_pnl = Decimal("0")
        self._trade_count_today = 0
        self._last_trade_date = None

    def get_triple_barrier_config(self):
        """
        Build TripleBarrierConfig with LIMIT_MAKER entries per EXEC-01.

        Per user decisions:
        - Entry: LIMIT_MAKER (0.02% fee vs 0.04% taker)
        - Stop loss: MARKET (guaranteed fill, critical for risk)
        - Take profit: LIMIT (at target price)
        - Entry timeout: 15 seconds before market fallback
        """
        from hummingbot.strategy_v2.executors.position_executor.data_types import TripleBarrierConfig

        # Get ATR barriers from processed_data
        stop_loss = self.processed_data.get("stop_loss")
        take_profit = self.processed_data.get("take_profit")
        trailing_config = self.processed_data.get("trailing_stop")

        # Build trailing stop if configured
        # trailing_config is already a TrailingStop object from calculate_atr_barriers()
        trailing_stop = None
        if trailing_config:
            trailing_stop = trailing_config  # Use directly, it's already a TrailingStop

        return TripleBarrierConfig(
            stop_loss=stop_loss,
            take_profit=take_profit,
            time_limit=self.config.entry_timeout_seconds,  # Entry timeout
            trailing_stop=trailing_stop,
            open_order_type=self.config.entry_order_type,
            take_profit_order_type=self.config.take_profit_order_type,
            stop_loss_order_type=self.config.stop_loss_order_type,
            time_limit_order_type=OrderType.MARKET,  # Fallback always market
        )

    async def update_processed_data(self):
        """Update processed data with VECTORIZED signal computation.

        CRITICAL: For backtesting, signals must be computed for ALL rows,
        not just the latest. The backtesting engine iterates through the
        features DataFrame and reads signal column for each row.

        Logic:
        1. Calculate all indicators for entire DataFrame
        2. Compute ADX regime mask (trending vs ranging)
        3. Compute vectorized RSI, MACD, BB signals
        4. Apply 2-of-3 confluence rule
        5. Set signal=0 where ranging (ADX < threshold)
        """
        df = self.market_data_provider.get_candles_df(
            connector_name=self.config.candles_connector,
            trading_pair=self.config.candles_trading_pair,
            interval=self.config.interval,
            max_records=self.max_records
        )

        if df is None or len(df) < 50:
            self.processed_data["signal"] = 0
            self.processed_data["features"] = pd.DataFrame()
            return

        # Make a copy to avoid modifying original
        df = df.copy()

        # ============ CALCULATE ALL INDICATORS ============
        # ADX for regime detection
        df.ta.adx(length=self.config.adx_length, append=True)
        adx_col = f"ADX_{self.config.adx_length}"

        # RSI
        df.ta.rsi(length=self.config.rsi_length, append=True)
        rsi_col = f"RSI_{self.config.rsi_length}"

        # MACD
        df.ta.macd(fast=12, slow=26, signal=9, append=True)
        macdh_col = "MACDh_12_26_9"

        # Bollinger Bands
        bb_std = float(self.config.bb_std)
        df.ta.bbands(length=self.config.bb_length, std=bb_std, append=True)
        # pandas-ta BBP column naming: BBP_{length}_{std}_{std}
        bbp_col = f"BBP_{self.config.bb_length}_{bb_std}_{bb_std}"

        # EMA for trend direction
        df.ta.ema(length=self.config.ema_filter, append=True)

        # ============ VECTORIZED REGIME DETECTION ============
        # Ranging: ADX < range_threshold -> signal = 0
        # Trending: ADX > trend_threshold -> use confluence
        is_ranging = df[adx_col] < self.config.adx_range_threshold
        is_trending = df[adx_col] > self.config.adx_trend_threshold

        # ============ VECTORIZED RSI SIGNAL ============
        # Bullish: RSI was below pullback threshold and is rising
        # Bearish: RSI was above (100 - threshold) and is falling
        rsi = df[rsi_col]
        rsi_prev = rsi.shift(1)
        threshold = self.config.rsi_pullback_threshold

        rsi_bullish = (rsi_prev < threshold) & (rsi > rsi_prev)
        rsi_bearish = (rsi_prev > (100 - threshold)) & (rsi < rsi_prev)

        df["rsi_signal"] = 0
        df.loc[rsi_bullish, "rsi_signal"] = 1
        df.loc[rsi_bearish, "rsi_signal"] = -1

        # ============ VECTORIZED MACD SIGNAL ============
        # Bullish: histogram crosses positive or accelerates positive
        # Bearish: histogram crosses negative or accelerates negative
        macdh = df[macdh_col]
        macdh_prev = macdh.shift(1)

        macd_cross_up = (macdh_prev <= 0) & (macdh > 0)
        macd_accel_up = (macdh > 0) & (macdh > macdh_prev)
        macd_cross_down = (macdh_prev >= 0) & (macdh < 0)
        macd_accel_down = (macdh < 0) & (macdh < macdh_prev)

        df["macd_signal"] = 0
        df.loc[macd_cross_up | macd_accel_up, "macd_signal"] = 1
        df.loc[macd_cross_down | macd_accel_down, "macd_signal"] = -1

        # ============ VECTORIZED BB SIGNAL ============
        # Bullish: BBP > 1.0 (above upper band) or BBP > 0.8
        # Bearish: BBP < 0.0 (below lower band) or BBP < 0.2
        bbp = df[bbp_col]

        bb_bullish = (bbp > 1.0) | (bbp > 0.8)
        bb_bearish = (bbp < 0.0) | (bbp < 0.2)

        df["bb_signal"] = 0
        df.loc[bb_bullish, "bb_signal"] = 1
        df.loc[bb_bearish, "bb_signal"] = -1

        # ============ 2-OF-3 CONFLUENCE RULE ============
        # Count bullish and bearish signals per row
        bullish_count = (
            (df["rsi_signal"] == 1).astype(int) +
            (df["macd_signal"] == 1).astype(int) +
            (df["bb_signal"] == 1).astype(int)
        )
        bearish_count = (
            (df["rsi_signal"] == -1).astype(int) +
            (df["macd_signal"] == -1).astype(int) +
            (df["bb_signal"] == -1).astype(int)
        )

        # Signal when 2+ indicators agree
        df["signal"] = 0
        df.loc[bullish_count >= 2, "signal"] = 1
        df.loc[bearish_count >= 2, "signal"] = -1

        # ============ APPLY REGIME FILTER ============
        # Zero out signals in ranging markets
        df.loc[is_ranging, "signal"] = 0

        # ============ REGIME COLUMN ============
        ema_col = f"EMA_{self.config.ema_filter}"
        df["regime"] = 0
        df.loc[is_trending & (df["close"] > df[ema_col]), "regime"] = 1  # Trending up
        df.loc[is_trending & (df["close"] <= df[ema_col]), "regime"] = -1  # Trending down

        # ============ CLEANUP NaN VALUES ============
        # Forward-fill interior gaps only. The bfill that used to follow this reached BACKWARD
        # in time, copying the first valid indicator value onto every warmup bar before it --
        # a look-ahead. Leading NaNs are left in place: the backtesting engine drops those rows
        # (backtesting_engine_base.prepare_market_data), and signal/regime are zero-filled just
        # below, so nothing downstream needs the fabricated values.
        for col in df.columns:
            if df[col].isna().any():
                df[col] = df[col].ffill()

        df["signal"] = df["signal"].fillna(0).astype(int)
        df["regime"] = df["regime"].fillna(0).astype(int)

        # ============ SET PROCESSED DATA ============
        # Current values for live trading
        self.processed_data["signal"] = int(df["signal"].iloc[-1])
        self.processed_data["regime"] = int(df["regime"].iloc[-1])
        self.processed_data["adx"] = float(df[adx_col].iloc[-1])
        self.processed_data["position_size_multiplier"] = 1.0

        # Full DataFrame for backtesting
        self.processed_data["features"] = df

        # ============ ATR BARRIERS (RISK-01, RISK-02, RISK-05) ============
        barriers = calculate_atr_barriers(df, self.atr_barrier_config)
        if barriers is not None:
            self.processed_data["stop_loss"] = barriers["stop_loss"]
            self.processed_data["take_profit"] = barriers["take_profit"]
            self.processed_data["trailing_stop"] = barriers["trailing_stop"]
            self.processed_data["atr"] = barriers["atr"]
        else:
            # Insufficient data for ATR, use conservative defaults
            self.processed_data["stop_loss"] = Decimal("0.02")  # 2%
            self.processed_data["take_profit"] = Decimal("0.04")  # 4%
            self.processed_data["trailing_stop"] = None
            self.processed_data["atr"] = None

        # ============ KELLY POSITION SIZING (RISK-03) ============
        # Stack Kelly with MTF multiplier from Phase 1
        mtf_multiplier = self.processed_data.get("position_size_multiplier", 1.0)
        self.processed_data["kelly_position_fraction"] = self.kelly_position_fraction
        self.processed_data["adjusted_position_multiplier"] = (
            self.kelly_position_fraction * mtf_multiplier
        )

        # ============ TRIPLE BARRIER CONFIG (EXEC-01) ============
        # Store triple barrier config for executor use
        self.processed_data["triple_barrier_config"] = self.get_triple_barrier_config()

    def format_status(self) -> str:
        """Display risk management dashboard.

        Shows per user decision:
        - Health indicator (green/yellow/red)
        - Current drawdown percentage
        - Peak equity
        - Daily PnL
        - Trade count today
        """
        lines = []

        # Health indicator based on drawdown state
        state = self.drawdown_monitor.state
        if state == DrawdownState.TRADING:
            health = "[GREEN] TRADING"
        elif state == DrawdownState.WARNING:
            health = "[YELLOW] WARNING"
        else:
            health = "[RED] HALTED"

        lines.append(f"Portfolio Health: {health}")
        lines.append(f"Current Drawdown: {float(self.drawdown_monitor.drawdown_pct) * 100:.2f}%")
        lines.append(f"Peak Equity: ${float(self.drawdown_monitor.peak_equity):,.2f}")
        lines.append(f"Daily PnL: ${float(self._daily_pnl):,.2f}")
        lines.append(f"Trade Count (today): {self._trade_count_today}")

        # Add signal info
        signal = self.processed_data.get("signal", 0)
        regime = self.processed_data.get("regime", 0)
        lines.append("")
        lines.append(f"Current Signal: {signal}")
        lines.append(f"Market Regime: {'TRENDING' if abs(regime) > 0 else 'RANGING'}")

        # Add risk parameters
        stop_loss = self.processed_data.get("stop_loss")
        take_profit = self.processed_data.get("take_profit")
        if stop_loss:
            lines.append("")
            lines.append(f"Stop Loss: {float(stop_loss) * 100:.2f}%")
            lines.append(f"Take Profit: {float(take_profit) * 100:.2f}%")
            lines.append(f"Position Size: {self.processed_data.get('adjusted_position_multiplier', 0) * 100:.1f}%")

        # Add order execution info (EXEC-01)
        lines.append("")
        lines.append(f"Entry Order Type: {self.config.entry_order_type}")
        lines.append(f"Entry Timeout: {self.config.entry_timeout_seconds}s")
        lines.append(f"Stop Loss Type: {self.config.stop_loss_order_type}")
        lines.append(f"Take Profit Type: {self.config.take_profit_order_type}")

        return "\n".join(lines)
