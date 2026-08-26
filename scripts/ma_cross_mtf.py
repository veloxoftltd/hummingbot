"""
Moving Average Cross Strategy - Multi-Timeframe Option (MTF)

Ported from ChartArt's TradingView indicator/strategy.

Two moving averages cross with optional multi-timeframe MA calculation.
Supports SMA, EMA, WMA, and Linear Regression moving averages.

OPTIMIZED CONFIGURATION (from 30-day backtest sweep, 720+162+24 runs):
- MA Type:     WMA (Weighted Moving Average)
- Periods:     20 (short) / 50 (long)
- Trading TF:  15m
- MA TF:       1h (multi-timeframe enabled)
- Stop Loss:   2%
- Take Profit: 6%

Top 8 pairs by Sharpe (24-pair validation, all listed on Hyperliquid):
  ETH (7.26) | BNB (4.52) | BTC (2.85) | APT (2.26) | TRUMP (1.90) | ARB (1.87) | KAITO (1.56) | OP (1.48)

Backtest aggregate: 20/24 pairs profitable, +$1100 across 24 pairs on $1000 base, 60.6% win rate.

Signal Logic:
- BUY:  Short MA crosses above Long MA AND current close > previous close
- SELL: Short MA crosses below Long MA AND current close < previous close
"""
import os
from decimal import Decimal
from enum import IntEnum
from typing import Dict, List

import numpy as np
import pandas as pd
import pandas_ta as ta  # noqa: F401
from pydantic import Field, field_validator

from hummingbot.connector.connector_base import ConnectorBase
from hummingbot.core.clock import Clock
from hummingbot.core.data_type.common import OrderType, PositionMode, PriceType, TradeType
from hummingbot.data_feed.candles_feed.candles_factory import CandlesConfig
from hummingbot.strategy.strategy_v2_base import StrategyV2Base, StrategyV2ConfigBase
from hummingbot.strategy_v2.executors.position_executor.data_types import PositionExecutorConfig, TripleBarrierConfig
from hummingbot.strategy_v2.models.executor_actions import CreateExecutorAction, StopExecutorAction


class MAType(IntEnum):
    SMA = 1
    EMA = 2
    WMA = 3
    LINEAR = 4


class MACrossMTFConfig(StrategyV2ConfigBase):
    """Configuration for MA Cross MTF Strategy."""

    script_file_name: str = os.path.basename(__file__)
    markets: Dict[str, List[str]] = {}
    candles_config: List[CandlesConfig] = []
    controllers_config: List[str] = []

    # Exchange
    exchange: str = Field(default="hyperliquid_perpetual")
    candles_exchange: str = Field(default="hyperliquid_perpetual")

    # Trading pairs - top performers from 30-day backtest validation
    # (24 pairs tested, ranked by Sharpe ratio; all verified on Hyperliquid)
    trading_pairs: List[str] = Field(
        default=[
            "ETH-USD",     # Sharpe 7.26 | +6.1%  | 80% win
            "BNB-USD",     # Sharpe 4.52 | +4.6%  | 69% win
            "BTC-USD",     # Sharpe 2.85 | +6.4%  | 79% win
            "APT-USD",     # Sharpe 2.26 | +11.3% | 83% win
            "TRUMP-USD",   # Sharpe 1.90 | +18.2% | 75% win
            "ARB-USD",     # Sharpe 1.87 | +6.1%  | 62% win
            "OP-USD",      # Sharpe 1.48 | +10.5% | 73% win
            # KAITO-USD removed: Hyperliquid uses non-standard symbol format that
            # crashes Hummingbot's order book tracker (ValueError on full_symbol.split(':'))
        ]
    )

    # Timeframe settings (optimized from 30-day backtest sweep)
    trading_interval: str = Field(default="15m", description="Chart timeframe for signals and entries")
    use_mtf: bool = Field(default=True, description="Calculate MAs from a different (higher) timeframe")
    mtf_interval: str = Field(default="1h", description="Higher timeframe for MA calculation (when use_mtf=True)")
    candles_length: int = Field(default=200, gt=0, description="Number of candles to fetch")

    # Moving average settings (optimized: WMA 20/50 won the parameter sweep)
    ma_type: int = Field(default=3, ge=1, le=4, description="1=SMA, 2=EMA, 3=WMA, 4=Linear Regression")
    short_period: int = Field(default=20, gt=0, description="Short MA period")
    long_period: int = Field(default=50, gt=0, description="Long MA period")
    price_source: str = Field(default="close", description="Price source: close, hl2, hlc3, ohlc4")

    # Position sizing
    order_amount_quote: Decimal = Field(default=Decimal("20"), gt=0, description="Quote amount per trade")
    leverage: int = Field(default=3, gt=0)
    position_mode: PositionMode = Field(default=PositionMode.ONEWAY)
    max_positions_per_pair: int = Field(default=1, description="Max concurrent positions per pair")

    # Risk management (optimized from backtest: tight stop, moderate target)
    stop_loss: Decimal = Field(default=Decimal("0.02"), gt=0, description="2% stop loss")
    take_profit: Decimal = Field(default=Decimal("0.06"), gt=0, description="6% take profit")
    time_limit: int = Field(default=60 * 60 * 4, gt=0, description="4 hour time limit")

    @property
    def triple_barrier_config(self) -> TripleBarrierConfig:
        return TripleBarrierConfig(
            stop_loss=self.stop_loss,
            take_profit=self.take_profit,
            time_limit=self.time_limit,
            open_order_type=OrderType.MARKET,
            take_profit_order_type=OrderType.LIMIT,
            stop_loss_order_type=OrderType.MARKET,
            time_limit_order_type=OrderType.MARKET
        )

    @field_validator('position_mode', mode="before")
    @classmethod
    def validate_position_mode(cls, v) -> PositionMode:
        if isinstance(v, PositionMode):
            return v
        if isinstance(v, str) and v.upper() in PositionMode.__members__:
            return PositionMode[v.upper()]
        return PositionMode.ONEWAY


class MACrossMTF(StrategyV2Base):
    """
    Moving Average Cross Strategy with Multi-Timeframe Option.

    Enters long when fast MA crosses above slow MA (with price confirmation).
    Enters short when fast MA crosses below slow MA (with price confirmation).
    Closes positions on opposite signal.
    """

    markets = {"hyperliquid_perpetual": {"BTC-USD"}}
    account_config_set = False

    def __init__(self, connectors: Dict[str, ConnectorBase], config: MACrossMTFConfig = None):
        if config is None:
            config = MACrossMTFConfig()

        self.markets = {config.exchange: set(config.trading_pairs)}

        if len(config.candles_config) == 0:
            for pair in config.trading_pairs:
                # Trading timeframe candles (always needed for price confirmation)
                config.candles_config.append(CandlesConfig(
                    connector=config.candles_exchange,
                    trading_pair=pair,
                    interval=config.trading_interval,
                    max_records=config.candles_length
                ))
                # Higher timeframe candles (for MA calculation when MTF enabled)
                if config.use_mtf:
                    config.candles_config.append(CandlesConfig(
                        connector=config.candles_exchange,
                        trading_pair=pair,
                        interval=config.mtf_interval,
                        max_records=config.candles_length
                    ))

        super().__init__(connectors, config)
        self.config = config

        # Track state per pair
        self.signals: Dict[str, dict] = {pair: {} for pair in config.trading_pairs}

    @classmethod
    def init_markets(cls, config: MACrossMTFConfig):
        cls.markets = {config.exchange: set(config.trading_pairs)}

    def start(self, clock: Clock, timestamp: float) -> None:
        self._last_timestamp = timestamp
        self.apply_initial_setting()

    def _get_price_series(self, df: pd.DataFrame) -> pd.Series:
        """Get price series based on configured source (close, hl2, hlc3, ohlc4)."""
        source = self.config.price_source.lower()
        if source == "hl2":
            return (df['high'] + df['low']) / 2
        elif source == "hlc3":
            return (df['high'] + df['low'] + df['close']) / 3
        elif source == "ohlc4":
            return (df['open'] + df['high'] + df['low'] + df['close']) / 4
        else:
            return df['close']

    def _compute_ma(self, series: pd.Series, period: int) -> pd.Series:
        """Compute moving average based on configured type."""
        ma_type = MAType(self.config.ma_type)

        if ma_type == MAType.SMA:
            return ta.sma(series, length=period)
        elif ma_type == MAType.EMA:
            return ta.ema(series, length=period)
        elif ma_type == MAType.WMA:
            return ta.wma(series, length=period)
        elif ma_type == MAType.LINEAR:
            return self._linreg(series, period)
        return ta.ema(series, length=period)

    @staticmethod
    def _linreg(series: pd.Series, period: int) -> pd.Series:
        """Linear regression (equivalent to ta.linreg in Pine Script)."""
        result = pd.Series(np.nan, index=series.index)
        values = series.values
        for i in range(period - 1, len(values)):
            window = values[i - period + 1:i + 1]
            if np.any(np.isnan(window)):
                continue
            x = np.arange(period)
            coeffs = np.polyfit(x, window, 1)
            result.iloc[i] = coeffs[0] * (period - 1) + coeffs[1]
        return result

    def get_signal(self, pair: str) -> int:
        """
        MA Cross signal with price confirmation.

        Buy:  short MA crosses above long MA AND close > prev close
        Sell: short MA crosses below long MA AND close < prev close

        Returns: 1 = LONG, -1 = SHORT, 0 = NO SIGNAL
        """
        try:
            # Get trading timeframe candles (for price confirmation)
            df_trading = self.market_data_provider.get_candles_df(
                self.config.candles_exchange, pair,
                self.config.trading_interval, self.config.candles_length
            )

            if df_trading is None or len(df_trading) < self.config.long_period + 5:
                return 0

            # Determine which dataframe to use for MA calculation
            if self.config.use_mtf:
                df_ma = self.market_data_provider.get_candles_df(
                    self.config.candles_exchange, pair,
                    self.config.mtf_interval, self.config.candles_length
                )
                if df_ma is None or len(df_ma) < self.config.long_period + 5:
                    return 0
            else:
                df_ma = df_trading

            # Get price series and compute MAs
            price = self._get_price_series(df_ma)
            short_ma = self._compute_ma(price, self.config.short_period)
            long_ma = self._compute_ma(price, self.config.long_period)

            if short_ma is None or long_ma is None:
                return 0

            # Current and previous MA values
            short_now = short_ma.iloc[-1]
            short_prev = short_ma.iloc[-2]
            long_now = long_ma.iloc[-1]
            long_prev = long_ma.iloc[-2]

            if pd.isna(short_now) or pd.isna(short_prev) or pd.isna(long_now) or pd.isna(long_prev):
                return 0

            # Detect crossover/crossunder
            # Uptrend: short crosses above long (was below or equal, now above)
            uptrend = short_prev <= long_prev and short_now > long_now
            # Downtrend: short crosses below long (was above or equal, now below)
            downtrend = short_prev >= long_prev and short_now < long_now

            # Price confirmation from trading timeframe
            close_now = df_trading['close'].iloc[-1]
            close_prev = df_trading['close'].iloc[-2]

            # Trend direction (for status display even without cross)
            trending_up = short_now > long_now
            trending_down = short_now < long_now

            signal = 0
            reason = "no_cross"

            if uptrend and close_now > close_prev:
                signal = 1
                reason = "ma_cross_up"
            elif downtrend and close_now < close_prev:
                signal = -1
                reason = "ma_cross_down"

            # Store signal details
            ma_type_name = MAType(self.config.ma_type).name
            self.signals[pair] = {
                'signal': signal,
                'reason': reason,
                'short_ma': float(short_now),
                'long_ma': float(long_now),
                'ma_type': ma_type_name,
                'trending_up': trending_up,
                'trending_down': trending_down,
                'close': float(close_now),
                'close_prev': float(close_prev),
            }

            return signal

        except Exception as e:
            self.logger().error(f"Error getting signal for {pair}: {e}")
            return 0

    def create_actions_proposal(self) -> List[CreateExecutorAction]:
        create_actions = []

        for pair in self.config.trading_pairs:
            signal = self.get_signal(pair)

            if signal == 0:
                continue

            active_longs, active_shorts = self.get_active_executors_by_side(
                self.config.exchange, pair
            )

            total_positions = len(active_longs) + len(active_shorts)
            if total_positions >= self.config.max_positions_per_pair:
                continue

            mid_price = self.market_data_provider.get_price_by_type(
                self.config.exchange, pair, PriceType.MidPrice
            )

            if mid_price is None or mid_price <= 0:
                continue

            amount = self.config.order_amount_quote / mid_price

            if signal == 1 and len(active_longs) == 0:
                create_actions.append(CreateExecutorAction(
                    executor_config=PositionExecutorConfig(
                        timestamp=self.current_timestamp,
                        connector_name=self.config.exchange,
                        trading_pair=pair,
                        side=TradeType.BUY,
                        entry_price=mid_price,
                        amount=amount,
                        triple_barrier_config=self.config.triple_barrier_config,
                        leverage=self.config.leverage
                    )
                ))
            elif signal == -1 and len(active_shorts) == 0:
                create_actions.append(CreateExecutorAction(
                    executor_config=PositionExecutorConfig(
                        timestamp=self.current_timestamp,
                        connector_name=self.config.exchange,
                        trading_pair=pair,
                        side=TradeType.SELL,
                        entry_price=mid_price,
                        amount=amount,
                        triple_barrier_config=self.config.triple_barrier_config,
                        leverage=self.config.leverage
                    )
                ))

        return create_actions

    def stop_actions_proposal(self) -> List[StopExecutorAction]:
        """Close positions on opposite MA cross signal."""
        stop_actions = []

        for pair in self.config.trading_pairs:
            sig_data = self.signals.get(pair, {})
            trending_up = sig_data.get('trending_up', False)
            trending_down = sig_data.get('trending_down', False)

            active_longs, active_shorts = self.get_active_executors_by_side(
                self.config.exchange, pair
            )

            # Close longs when MA trend turns bearish
            if trending_down and len(active_longs) > 0:
                stop_actions.extend([
                    StopExecutorAction(executor_id=e.id) for e in active_longs
                ])
            # Close shorts when MA trend turns bullish
            if trending_up and len(active_shorts) > 0:
                stop_actions.extend([
                    StopExecutorAction(executor_id=e.id) for e in active_shorts
                ])

        return stop_actions

    def get_active_executors_by_side(self, connector_name: str, trading_pair: str):
        active_executors = self.filter_executors(
            executors=self.get_all_executors(),
            filter_func=lambda e: (
                e.connector_name == connector_name and
                e.trading_pair == trading_pair and
                e.is_active
            )
        )
        active_longs = [e for e in active_executors if e.side == TradeType.BUY]
        active_shorts = [e for e in active_executors if e.side == TradeType.SELL]
        return active_longs, active_shorts

    def apply_initial_setting(self):
        if not self.account_config_set:
            for connector_name, connector in self.connectors.items():
                if self.is_perpetual(connector_name):
                    connector.set_position_mode(self.config.position_mode)
                    for pair in self.config.trading_pairs:
                        connector.set_leverage(pair, self.config.leverage)
            self.account_config_set = True

    def format_status(self) -> str:
        if not self.ready_to_trade:
            return "Market connectors are not ready."

        ma_type_name = MAType(self.config.ma_type).name
        ma_interval = self.config.mtf_interval if self.config.use_mtf else self.config.trading_interval

        lines = [
            "",
            "  *** MA Cross Strategy (ChartArt) - Hyperliquid ***",
            f"  MA Type: {ma_type_name} | Short: {self.config.short_period} | Long: {self.config.long_period}",
            f"  Trading: {self.config.trading_interval} | MA Timeframe: {ma_interval} | MTF: {'ON' if self.config.use_mtf else 'OFF'}",
            f"  Pairs: {len(self.config.trading_pairs)} | Amount: ${self.config.order_amount_quote} | Leverage: {self.config.leverage}x",
            f"  SL: {self.config.stop_loss:.1%} | TP: {self.config.take_profit:.1%} | Time Limit: {self.config.time_limit // 3600}h",
            ""
        ]

        # Balances
        balance_df = self.get_balance_df()
        lines.extend(["  Balances:"] + ["    " + line for line in balance_df.to_string(index=False).split("\n")])

        # Signals per pair
        lines.append("\n  Pair Signals:")
        lines.append(f"    {'Pair':<12} | {'Signal':<6} | {'Trend':<5} | {'Short MA':>12} | {'Long MA':>12} | {'Close':>12}")
        lines.append(f"    {'-' * 75}")

        for pair in self.config.trading_pairs:
            sig_data = self.signals.get(pair, {})
            signal = sig_data.get('signal', 0)
            signal_str = "LONG" if signal == 1 else "SHORT" if signal == -1 else "FLAT"
            trending_up = sig_data.get('trending_up', False)
            trending_down = sig_data.get('trending_down', False)
            trend_str = "UP" if trending_up else "DOWN" if trending_down else "-"
            short_ma = sig_data.get('short_ma')
            long_ma = sig_data.get('long_ma')
            close = sig_data.get('close')
            short_str = f"{short_ma:,.2f}" if short_ma else "-"
            long_str = f"{long_ma:,.2f}" if long_ma else "-"
            close_str = f"{close:,.2f}" if close else "-"

            lines.append(f"    {pair:<12} | {signal_str:<6} | {trend_str:<5} | {short_str:>12} | {long_str:>12} | {close_str:>12}")

        # Active positions
        lines.append("\n  Active Positions:")
        total_positions = 0
        for pair in self.config.trading_pairs:
            longs, shorts = self.get_active_executors_by_side(self.config.exchange, pair)
            if longs or shorts:
                total_positions += len(longs) + len(shorts)
                lines.append(f"    {pair}: {len(longs)} LONG, {len(shorts)} SHORT")

        if total_positions == 0:
            lines.append("    No active positions")

        return "\n".join(lines)
