"""
Simple testnet script for RegimeFlexV1 - single pair version.
Based on working v2_directional_rsi.py pattern.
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


class RegimeFlexTestnetConfig(StrategyV2ConfigBase):
    script_file_name: str = os.path.basename(__file__)
    markets: Dict[str, List[str]] = {}
    candles_config: List[CandlesConfig] = []
    controllers_config: List[str] = []

    # Exchange - TESTNET
    exchange: str = Field(default="binance_perpetual_testnet")
    trading_pair: str = Field(default="BTC-USDT")

    # Candles from mainnet (testnet mirrors mainnet data anyway)
    candles_exchange: str = Field(default="binance_perpetual")
    candles_pair: str = Field(default="BTC-USDT")
    candles_interval: str = Field(default="1h")  # Optimized for BTC
    candles_length: int = Field(default=100, gt=0)

    # Position sizing
    order_amount_quote: Decimal = Field(default=Decimal("100"), gt=0)
    leverage: int = Field(default=5, gt=0)
    position_mode: PositionMode = Field(default="HEDGE")

    # Indicators
    adx_length: int = Field(default=14)
    adx_threshold: float = Field(default=25.0)
    rsi_length: int = Field(default=14)
    rsi_oversold: float = Field(default=30.0)
    rsi_overbought: float = Field(default=70.0)

    # Triple Barrier
    stop_loss: Decimal = Field(default=Decimal("0.02"), gt=0)
    take_profit: Decimal = Field(default=Decimal("0.04"), gt=0)
    time_limit: int = Field(default=60 * 60 * 4, gt=0)  # 4 hours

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
    def validate_position_mode(cls, v: str) -> PositionMode:
        if isinstance(v, PositionMode):
            return v
        if v.upper() in PositionMode.__members__:
            return PositionMode[v.upper()]
        raise ValueError(f"Invalid position mode: {v}")


class RegimeFlexTestnet(StrategyV2Base):
    """
    Simplified RegimeFlexV1 for testnet - single pair.
    Uses ADX for regime detection + RSI for signals.
    """

    # Pre-populate markets with defaults (required for script loading)
    markets = {"binance_perpetual_testnet": {"BTC-USDT"}}
    account_config_set = False

    @classmethod
    def init_markets(cls, config: RegimeFlexTestnetConfig):
        cls.markets = {config.exchange: {config.trading_pair}}

    def __init__(self, connectors: Dict[str, ConnectorBase], config: RegimeFlexTestnetConfig = None):
        if config is None:
            config = RegimeFlexTestnetConfig()
        if len(config.candles_config) == 0:
            config.candles_config.append(CandlesConfig(
                connector=config.candles_exchange,
                trading_pair=config.candles_pair,
                interval=config.candles_interval,
                max_records=config.candles_length + 50
            ))
        super().__init__(connectors, config)
        self.config = config
        self.current_signal = 0
        self.current_adx = None
        self.current_rsi = None

    def start(self, clock: Clock, timestamp: float) -> None:
        self._last_timestamp = timestamp
        self.apply_initial_setting()

    def create_actions_proposal(self) -> List[CreateExecutorAction]:
        create_actions = []
        signal = self.get_signal()

        active_longs, active_shorts = self.get_active_executors_by_side(
            self.config.exchange, self.config.trading_pair
        )

        if signal != 0:
            mid_price = self.market_data_provider.get_price_by_type(
                self.config.exchange,
                self.config.trading_pair,
                PriceType.MidPrice
            )

            if signal == 1 and len(active_longs) == 0:
                create_actions.append(CreateExecutorAction(
                    executor_config=PositionExecutorConfig(
                        timestamp=self.current_timestamp,
                        connector_name=self.config.exchange,
                        trading_pair=self.config.trading_pair,
                        side=TradeType.BUY,
                        entry_price=mid_price,
                        amount=self.config.order_amount_quote / mid_price,
                        triple_barrier_config=self.config.triple_barrier_config,
                        leverage=self.config.leverage
                    )
                ))
            elif signal == -1 and len(active_shorts) == 0:
                create_actions.append(CreateExecutorAction(
                    executor_config=PositionExecutorConfig(
                        timestamp=self.current_timestamp,
                        connector_name=self.config.exchange,
                        trading_pair=self.config.trading_pair,
                        side=TradeType.SELL,
                        entry_price=mid_price,
                        amount=self.config.order_amount_quote / mid_price,
                        triple_barrier_config=self.config.triple_barrier_config,
                        leverage=self.config.leverage
                    )
                ))

        return create_actions

    def stop_actions_proposal(self) -> List[StopExecutorAction]:
        stop_actions = []
        signal = self.current_signal

        active_longs, active_shorts = self.get_active_executors_by_side(
            self.config.exchange, self.config.trading_pair
        )

        if signal == -1 and len(active_longs) > 0:
            stop_actions.extend([StopExecutorAction(executor_id=e.id) for e in active_longs])
        elif signal == 1 and len(active_shorts) > 0:
            stop_actions.extend([StopExecutorAction(executor_id=e.id) for e in active_shorts])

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

    def get_signal(self) -> int:
        """
        Signal logic:
        - Only trade in trending regime (ADX > 25)
        - RSI < 30 = LONG (oversold)
        - RSI > 70 = SHORT (overbought)
        """
        candles = self.market_data_provider.get_candles_df(
            self.config.candles_exchange,
            self.config.candles_pair,
            self.config.candles_interval,
            self.config.candles_length
        )

        if candles is None or len(candles) < self.config.candles_length:
            return 0

        # Calculate ADX
        candles.ta.adx(length=self.config.adx_length, append=True)
        adx_col = f"ADX_{self.config.adx_length}"

        # Calculate RSI
        candles.ta.rsi(length=self.config.rsi_length, append=True)
        rsi_col = f"RSI_{self.config.rsi_length}"

        if adx_col not in candles.columns or rsi_col not in candles.columns:
            return 0

        self.current_adx = candles.iloc[-1][adx_col]
        self.current_rsi = candles.iloc[-1][rsi_col]

        # Only trade in trending markets
        if self.current_adx < self.config.adx_threshold:
            self.current_signal = 0
            return 0

        # RSI signals
        if self.current_rsi < self.config.rsi_oversold:
            self.current_signal = 1  # LONG
        elif self.current_rsi > self.config.rsi_overbought:
            self.current_signal = -1  # SHORT
        else:
            self.current_signal = 0

        return self.current_signal

    def apply_initial_setting(self):
        if not self.account_config_set:
            for connector_name, connector in self.connectors.items():
                if self.is_perpetual(connector_name):
                    connector.set_position_mode(self.config.position_mode)
                    connector.set_leverage(self.config.trading_pair, self.config.leverage)
            self.account_config_set = True

    def format_status(self) -> str:
        if not self.ready_to_trade:
            return "Market connectors are not ready."

        lines = [
            "",
            "  *** TESTNET - RegimeFlexV1 Simple ***",
            f"  Pair: {self.config.trading_pair} | TF: {self.config.candles_interval}",
            ""
        ]

        balance_df = self.get_balance_df()
        lines.extend(["  Balances:"] + ["    " + line for line in balance_df.to_string(index=False).split("\n")])

        # Indicators
        if self.current_adx is not None and self.current_rsi is not None:
            regime = "TRENDING" if self.current_adx >= self.config.adx_threshold else "RANGING"
            signal_str = "LONG" if self.current_signal == 1 else "SHORT" if self.current_signal == -1 else "FLAT"
            lines.extend([
                "",
                f"  ADX: {self.current_adx:.1f} ({regime})",
                f"  RSI: {self.current_rsi:.1f}",
                f"  Signal: {signal_str}",
            ])

        try:
            orders_df = self.active_orders_df()
            lines.extend(["", "  Active Orders:"] + ["    " + line for line in orders_df.to_string(index=False).split("\n")])
        except ValueError:
            lines.extend(["", "  No active orders."])

        return "\n".join(lines)
