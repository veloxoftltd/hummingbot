"""
Multi-Timeframe Confluence Strategy - Hyperliquid MAINNET

Live trading with real funds - small size for testing ($10/trade, 3x leverage).
Deposit ~$50-100 USDC on Hyperliquid to start.

OPTIMIZED: 60-day walk-forward validated configuration
Top 7 profitable pairs sorted by Sharpe ratio:
  1. APT  +45.6% (Sharpe 0.85) ⭐ Best performer
  2. BTC  +2.0%  (Sharpe 0.67) - Most consistent
  3. SEI  +12.6% (Sharpe 0.59) - Best risk/reward
  4. ARB  +11.3% (Sharpe 0.53)
  5. NEAR +10.8% (Sharpe 0.42)
  6. ETH  +8.0%  (Sharpe 0.23)
  7. FIL  +20.0% (Sharpe 0.22)

Configuration (optimized from 60-day backtest):
- Entry: 15m timeframe
- Trend: 4h timeframe
- Direction: 1d timeframe
- Stop Loss: 4%
- Take Profit: 8%
- ADX Threshold: 15 (more trades in mild trends)

Uses 2-of-3 indicator confluence (RSI + MACD + BB)

Portfolio Stats (60-day backtest):
- Avg PnL per pair: +15.8%
- Avg Sharpe: 0.50
- Worst MaxDD: 25.8%
"""
import os
from decimal import Decimal
from typing import Dict, List

import pandas_ta as ta  # noqa: F401
from pydantic import Field, field_validator

from hummingbot.connector.connector_base import ConnectorBase
from hummingbot.core.clock import Clock
from hummingbot.core.data_type.common import OrderType, PositionMode, PriceType, TradeType
from hummingbot.data_feed.candles_feed.candles_factory import CandlesConfig
from hummingbot.strategy.strategy_v2_base import StrategyV2Base, StrategyV2ConfigBase
from hummingbot.strategy_v2.executors.position_executor.data_types import PositionExecutorConfig, TripleBarrierConfig
from hummingbot.strategy_v2.models.executor_actions import CreateExecutorAction, StopExecutorAction


class MTFHyperliquidConfig(StrategyV2ConfigBase):
    """Configuration for MTF Confluence on Hyperliquid."""

    script_file_name: str = os.path.basename(__file__)
    markets: Dict[str, List[str]] = {}
    candles_config: List[CandlesConfig] = []
    controllers_config: List[str] = []

    # Hyperliquid MAINNET - live trading with real funds
    exchange: str = Field(default="hyperliquid_perpetual")
    candles_exchange: str = Field(default="hyperliquid_perpetual")

    # Top 3 performers by risk-adjusted returns
    # APT: +45.6%, Sharpe 0.85 | SEI: +12.6%, Sharpe 0.59 | ARB: +11.3%, Sharpe 0.53
    trading_pairs: List[str] = Field(
        default=["APT-USD", "SEI-USD", "ARB-USD"]
    )
    # Conservative: APT + BTC + SEI (top 3 Sharpe, lowest risk)
    # Balanced: APT + BTC + SEI + ARB + NEAR (5 pairs)
    # Aggressive: Add ETH-USD, FIL-USD (7 pairs total)

    # AVOID: Meme coins (PEPE, WIF, DOGE) lost 25-60% in backtest
    # AVOID: High volatility (SUI, AVAX, OP) - poor Sharpe ratios

    # Conservative MTF settings (best from backtest)
    entry_interval: str = Field(default="15m", description="Entry timeframe")
    trend_interval: str = Field(default="4h", description="Trend confirmation")
    direction_interval: str = Field(default="1d", description="Direction confirmation")
    candles_length: int = Field(default=200, gt=0)

    # Position sizing ($200 account, balanced risk)
    order_amount_quote: Decimal = Field(default=Decimal("20"), gt=0, description="Quote amount per trade")
    leverage: int = Field(default=3, gt=0)  # Conservative leverage
    position_mode: PositionMode = Field(default=PositionMode.ONEWAY)
    max_positions_per_pair: int = Field(default=1, description="Max concurrent positions per pair")

    # Indicator settings (optimized from backtest)
    adx_length: int = Field(default=14)
    adx_threshold: float = Field(default=15.0, description="ADX > this = trending (lower = more trades)")

    rsi_length: int = Field(default=14)
    rsi_oversold: float = Field(default=35.0)  # Relaxed from 30 for more entries
    rsi_overbought: float = Field(default=65.0)  # Relaxed from 70 for more entries

    bb_length: int = Field(default=20)
    bb_std: float = Field(default=2.0)

    macd_fast: int = Field(default=12)
    macd_slow: int = Field(default=26)
    macd_signal: int = Field(default=9)

    ema_fast: int = Field(default=50)
    ema_slow: int = Field(default=200)

    # Confluence requirement
    min_indicators_agree: int = Field(default=2, description="2-of-3 rule")

    # Risk management (optimized from 60-day backtest)
    stop_loss: Decimal = Field(default=Decimal("0.04"), gt=0, description="4% stop loss")
    take_profit: Decimal = Field(default=Decimal("0.08"), gt=0, description="8% take profit")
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


class MTFHyperliquid(StrategyV2Base):
    """
    Multi-Timeframe Confluence Strategy on Hyperliquid.

    Decentralized exchange - no geo-restrictions.
    """

    markets = {"hyperliquid_perpetual": {"APT-USD"}}
    account_config_set = False

    def __init__(self, connectors: Dict[str, ConnectorBase], config: MTFHyperliquidConfig = None):
        if config is None:
            config = MTFHyperliquidConfig()

        # Set up markets
        self.markets = {config.exchange: set(config.trading_pairs)}

        # Set up candles for each pair and timeframe
        if len(config.candles_config) == 0:
            for pair in config.trading_pairs:
                # Entry timeframe (15m)
                config.candles_config.append(CandlesConfig(
                    connector=config.candles_exchange,
                    trading_pair=pair,
                    interval=config.entry_interval,
                    max_records=config.candles_length
                ))
                # Trend timeframe (4h)
                config.candles_config.append(CandlesConfig(
                    connector=config.candles_exchange,
                    trading_pair=pair,
                    interval=config.trend_interval,
                    max_records=100
                ))
                # Direction timeframe (1d)
                config.candles_config.append(CandlesConfig(
                    connector=config.candles_exchange,
                    trading_pair=pair,
                    interval=config.direction_interval,
                    max_records=50
                ))

        super().__init__(connectors, config)
        self.config = config

        # Track signals per pair
        self.signals: Dict[str, dict] = {pair: {} for pair in config.trading_pairs}

    @classmethod
    def init_markets(cls, config: MTFHyperliquidConfig):
        cls.markets = {config.exchange: set(config.trading_pairs)}

    def start(self, clock: Clock, timestamp: float) -> None:
        self._last_timestamp = timestamp
        self.apply_initial_setting()

    def create_actions_proposal(self) -> List[CreateExecutorAction]:
        create_actions = []

        for pair in self.config.trading_pairs:
            signal = self.get_signal(pair)

            if signal == 0:
                continue

            # Check existing positions
            active_longs, active_shorts = self.get_active_executors_by_side(
                self.config.exchange, pair
            )

            # Respect max positions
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
        """Close positions that go against new signals."""
        stop_actions = []

        for pair in self.config.trading_pairs:
            signal = self.signals.get(pair, {}).get('signal', 0)
            active_longs, active_shorts = self.get_active_executors_by_side(
                self.config.exchange, pair
            )

            # Close longs if signal turns bearish
            if signal == -1 and len(active_longs) > 0:
                stop_actions.extend([
                    StopExecutorAction(executor_id=e.id) for e in active_longs
                ])
            # Close shorts if signal turns bullish
            elif signal == 1 and len(active_shorts) > 0:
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

    def get_signal(self, pair: str) -> int:
        """
        Multi-timeframe confluence signal.

        Returns:
            1 = LONG, -1 = SHORT, 0 = NO SIGNAL
        """
        try:
            # Get candles for each timeframe
            df_entry = self.market_data_provider.get_candles_df(
                self.config.candles_exchange, pair, self.config.entry_interval, self.config.candles_length
            )
            df_trend = self.market_data_provider.get_candles_df(
                self.config.candles_exchange, pair, self.config.trend_interval, 100
            )
            df_direction = self.market_data_provider.get_candles_df(
                self.config.candles_exchange, pair, self.config.direction_interval, 50
            )

            if df_entry is None or df_trend is None or df_direction is None:
                return 0
            if len(df_entry) < 50 or len(df_trend) < 20 or len(df_direction) < 10:
                return 0

            # 1. DIRECTION (1D): EMA crossover for overall bias
            df_direction['ema_fast'] = ta.ema(df_direction['close'], length=self.config.ema_fast)
            df_direction['ema_slow'] = ta.ema(df_direction['close'], length=self.config.ema_slow)

            if df_direction['ema_fast'].iloc[-1] is None or df_direction['ema_slow'].iloc[-1] is None:
                direction_bias = 0
            elif df_direction['ema_fast'].iloc[-1] > df_direction['ema_slow'].iloc[-1]:
                direction_bias = 1  # Bullish
            else:
                direction_bias = -1  # Bearish

            # 2. TREND (4H): ADX for trend strength
            adx_df = ta.adx(
                df_trend['high'], df_trend['low'], df_trend['close'],
                length=self.config.adx_length)
            adx_col = f'ADX_{self.config.adx_length}'

            if adx_col not in adx_df.columns or adx_df[adx_col].iloc[-1] is None:
                is_trending = False
            else:
                is_trending = adx_df[adx_col].iloc[-1] > self.config.adx_threshold

            # Only trade in trending markets
            if not is_trending:
                self.signals[pair] = {'signal': 0, 'reason': 'ranging'}
                return 0

            # 3. ENTRY (15m): 2-of-3 confluence
            # Calculate indicators
            df_entry['rsi'] = ta.rsi(df_entry['close'], length=self.config.rsi_length)

            bb = ta.bbands(df_entry['close'], length=self.config.bb_length, std=self.config.bb_std)
            if bb is not None:
                # Find BB columns dynamically
                bb_cols = bb.columns.tolist()
                bb_lower_col = [c for c in bb_cols if c.startswith('BBL_')]
                bb_upper_col = [c for c in bb_cols if c.startswith('BBU_')]
                if bb_lower_col and bb_upper_col:
                    df_entry['bb_lower'] = bb[bb_lower_col[0]]
                    df_entry['bb_upper'] = bb[bb_upper_col[0]]

            macd = ta.macd(
                df_entry['close'], fast=self.config.macd_fast,
                slow=self.config.macd_slow, signal=self.config.macd_signal)
            if macd is not None:
                macd_col = f'MACD_{self.config.macd_fast}_{self.config.macd_slow}_{self.config.macd_signal}'
                signal_col = f'MACDs_{self.config.macd_fast}_{self.config.macd_slow}_{self.config.macd_signal}'
                df_entry['macd'] = macd[macd_col]
                df_entry['macd_signal'] = macd[signal_col]

            # Count bullish/bearish signals
            bullish_count = 0
            bearish_count = 0

            latest = df_entry.iloc[-1]

            # RSI signal
            if 'rsi' in latest and latest['rsi'] is not None:
                if latest['rsi'] < self.config.rsi_oversold:
                    bullish_count += 1
                elif latest['rsi'] > self.config.rsi_overbought:
                    bearish_count += 1

            # BB signal
            if 'bb_lower' in latest and latest['bb_lower'] is not None:
                if latest['close'] <= latest['bb_lower']:
                    bullish_count += 1
                elif latest['close'] >= latest['bb_upper']:
                    bearish_count += 1

            # MACD signal
            if 'macd' in latest and latest['macd'] is not None and latest['macd_signal'] is not None:
                if latest['macd'] > latest['macd_signal']:
                    bullish_count += 1
                else:
                    bearish_count += 1

            # Generate signal based on confluence + direction
            signal = 0
            if bullish_count >= self.config.min_indicators_agree and direction_bias == 1:
                signal = 1
            elif bearish_count >= self.config.min_indicators_agree and direction_bias == -1:
                signal = -1

            self.signals[pair] = {
                'signal': signal,
                'direction_bias': direction_bias,
                'is_trending': is_trending,
                'bullish_count': bullish_count,
                'bearish_count': bearish_count,
                'rsi': latest.get('rsi'),
                'adx': adx_df[adx_col].iloc[-1] if adx_col in adx_df.columns else None
            }

            return signal

        except Exception as e:
            self.logger().error(f"Error getting signal for {pair}: {e}")
            return 0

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

        lines = [
            "",
            "  *** MTF Confluence - HYPERLIQUID MAINNET (Live Trading) ***",
            f"  Timeframes: {self.config.entry_interval} entry | {self.config.trend_interval} trend | {self.config.direction_interval} direction",
            f"  Pairs: {len(self.config.trading_pairs)} | Amount: ${self.config.order_amount_quote} | Leverage: {self.config.leverage}x",
            ""
        ]

        # Balances
        balance_df = self.get_balance_df()
        lines.extend(["  Balances:"] + ["    " + line for line in balance_df.to_string(index=False).split("\n")])

        # Signals per pair
        lines.append("\n  Pair Signals:")
        for pair in self.config.trading_pairs:
            sig_data = self.signals.get(pair, {})
            signal = sig_data.get('signal', 0)
            signal_str = "LONG" if signal == 1 else "SHORT" if signal == -1 else "FLAT"
            direction = sig_data.get('direction_bias', 0)
            dir_str = "UP" if direction == 1 else "DOWN" if direction == -1 else "-"
            trending = "TREND" if sig_data.get('is_trending') else "RANGE"
            adx = sig_data.get('adx')
            adx_str = f"{adx:.1f}" if adx else "-"

            lines.append(f"    {pair:<12} | {signal_str:<5} | Dir: {dir_str:<4} | {trending:<5} | ADX: {adx_str}")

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
