"""
TESTNET version of RegimeFlexV1 with optimized per-pair timeframes.

Uses Binance Perpetual TESTNET - no real money at risk.

Get testnet API keys at: https://testnet.binancefuture.com/

Optimized timeframes from Phase 13:
- LINK-USDT: 1h (Sharpe 3.53)
- ADA-USDT: 15m (Sharpe 2.33)
- DOT-USDT: 15m (Sharpe 2.45)
- XRP-USDT: 1h (Sharpe 3.23)
- DOGE-USDT: 1h (Sharpe 4.79)
- BTC-USDT: 1h (Sharpe 2.94)

Usage:
    Via Hummingbot CLI:
        connect binance_perpetual_testnet
        start --script run_regime_flex_testnet.py
"""
import os
from decimal import Decimal
from typing import Dict, List

from pydantic import Field

from hummingbot.connector.connector_base import ConnectorBase
from hummingbot.core.clock import Clock
from hummingbot.core.data_type.common import OrderType, PositionMode, PriceType, TradeType
from hummingbot.data_feed.candles_feed.candles_factory import CandlesConfig
from hummingbot.strategy.strategy_v2_base import StrategyV2Base, StrategyV2ConfigBase
from hummingbot.strategy_v2.executors.position_executor.data_types import PositionExecutorConfig, TripleBarrierConfig
from hummingbot.strategy_v2.models.executor_actions import CreateExecutorAction, StopExecutorAction

try:
    from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1Controller, RegimeFlexV1ControllerConfig
except ImportError:
    import sys
    sys.path.insert(0, '.')
    from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1Controller, RegimeFlexV1ControllerConfig


# ============================================================================
# TESTNET CONFIGURATION
# ============================================================================
EXCHANGE = "binance_perpetual_testnet"  # TESTNET!
CANDLES_EXCHANGE = "binance_perpetual"   # Use mainnet for candles data

# Optimized intervals from Phase 13
OPTIMIZED_INTERVALS = {
    "LINK-USDT": "1h",
    "ADA-USDT": "15m",
    "DOT-USDT": "15m",
    "XRP-USDT": "1h",
    "DOGE-USDT": "1h",
    "BTC-USDT": "1h",
}

TRADING_PAIRS = list(OPTIMIZED_INTERVALS.keys())


class RegimeFlexTestnetConfig(StrategyV2ConfigBase):
    """Configuration for testnet RegimeFlexV1 multi-pair strategy."""

    script_file_name: str = os.path.basename(__file__)
    markets: Dict[str, List[str]] = {}
    candles_config: List[CandlesConfig] = []
    controllers_config: List[str] = []

    # TESTNET exchange
    exchange: str = Field(default=EXCHANGE)
    candles_exchange: str = Field(default=CANDLES_EXCHANGE)

    # Position sizing - smaller for testnet
    order_amount_quote: Decimal = Field(default=Decimal("100"), gt=0)  # $100 per pair
    leverage: int = Field(default=5, gt=0)  # Lower leverage for testing
    position_mode: PositionMode = Field(default=PositionMode.HEDGE)

    # Risk management
    stop_loss: Decimal = Field(default=Decimal("0.02"), gt=0)
    take_profit: Decimal = Field(default=Decimal("0.04"), gt=0)
    time_limit: int = Field(default=3600 * 4, gt=0)

    # Multi-timeframe settings
    trend_interval: str = Field(default="1h")
    direction_interval: str = Field(default="4h")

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


class RegimeFlexTestnet(StrategyV2Base):
    """
    TESTNET multi-pair RegimeFlexV1 strategy.

    Trades on Binance Perpetual TESTNET with fake money.
    Uses real mainnet candles for signal generation.
    """

    # Class attributes required by Hummingbot
    markets: Dict[str, set] = {}
    account_config_set = False

    @classmethod
    def init_markets(cls, config: RegimeFlexTestnetConfig):
        cls.markets = {config.exchange: set(TRADING_PAIRS)}

    def __init__(self, connectors: Dict[str, ConnectorBase], config: RegimeFlexTestnetConfig):
        # Create candles config for each pair
        if len(config.candles_config) == 0:
            for pair in TRADING_PAIRS:
                interval = OPTIMIZED_INTERVALS[pair]
                # Use MAINNET for candles (testnet has less data)
                config.candles_config.append(CandlesConfig(
                    connector=CANDLES_EXCHANGE,
                    trading_pair=pair,
                    interval=interval,
                    max_records=200
                ))
                config.candles_config.append(CandlesConfig(
                    connector=CANDLES_EXCHANGE,
                    trading_pair=pair,
                    interval=config.trend_interval,
                    max_records=100
                ))
                config.candles_config.append(CandlesConfig(
                    connector=CANDLES_EXCHANGE,
                    trading_pair=pair,
                    interval=config.direction_interval,
                    max_records=100
                ))

        super().__init__(connectors, config)
        self.config = config

        # Create controllers
        self.controllers: Dict[str, RegimeFlexV1Controller] = {}
        for pair in TRADING_PAIRS:
            controller_config = RegimeFlexV1ControllerConfig(
                connector_name=config.exchange,
                trading_pair=pair,
                total_amount_quote=config.order_amount_quote,
                leverage=config.leverage,
                interval=OPTIMIZED_INTERVALS[pair],
                per_pair_intervals=OPTIMIZED_INTERVALS,
                trend_interval=config.trend_interval,
                direction_interval=config.direction_interval,
                stop_loss=config.stop_loss,
                take_profit=config.take_profit,
                time_limit=config.time_limit,
            )
            self.controllers[pair] = RegimeFlexV1Controller(
                config=controller_config,
                market_data_provider=self.market_data_provider,
                actions_queue=self.actions_queue
            )

        self.signals: Dict[str, int] = {pair: 0 for pair in TRADING_PAIRS}

    def start(self, clock: Clock, timestamp: float) -> None:
        self._last_timestamp = timestamp
        self.apply_initial_setting()
        self.logger().info("=" * 50)
        self.logger().info("TESTNET MODE - No real money at risk")
        self.logger().info("=" * 50)

    def create_actions_proposal(self) -> List[CreateExecutorAction]:
        create_actions = []

        for pair in TRADING_PAIRS:
            signal = self.get_signal(pair)
            self.signals[pair] = signal

            active_longs, active_shorts = self.get_active_executors_by_side(
                self.config.exchange, pair
            )

            if signal != 0:
                mid_price = self.market_data_provider.get_price_by_type(
                    self.config.exchange, pair, PriceType.MidPrice
                )

                if signal == 1 and len(active_longs) == 0:
                    self.logger().info(f"[TESTNET] Opening LONG on {pair}")
                    create_actions.append(CreateExecutorAction(
                        executor_config=PositionExecutorConfig(
                            timestamp=self.current_timestamp,
                            connector_name=self.config.exchange,
                            trading_pair=pair,
                            side=TradeType.BUY,
                            entry_price=mid_price,
                            amount=self.config.order_amount_quote / mid_price,
                            triple_barrier_config=self.config.triple_barrier_config,
                            leverage=self.config.leverage
                        )
                    ))
                elif signal == -1 and len(active_shorts) == 0:
                    self.logger().info(f"[TESTNET] Opening SHORT on {pair}")
                    create_actions.append(CreateExecutorAction(
                        executor_config=PositionExecutorConfig(
                            timestamp=self.current_timestamp,
                            connector_name=self.config.exchange,
                            trading_pair=pair,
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

        for pair in TRADING_PAIRS:
            signal = self.signals.get(pair, 0)
            active_longs, active_shorts = self.get_active_executors_by_side(
                self.config.exchange, pair
            )

            if signal == -1 and len(active_longs) > 0:
                self.logger().info(f"[TESTNET] Closing LONG on {pair}")
                stop_actions.extend([
                    StopExecutorAction(executor_id=e.id) for e in active_longs
                ])
            elif signal == 1 and len(active_shorts) > 0:
                self.logger().info(f"[TESTNET] Closing SHORT on {pair}")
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
        """Get signal from controller."""
        controller = self.controllers.get(pair)
        if controller is None:
            return 0

        interval = OPTIMIZED_INTERVALS[pair]

        try:
            candles = self.market_data_provider.get_candles_df(
                CANDLES_EXCHANGE,  # Use mainnet for candles
                pair,
                interval,
                200
            )
            if candles is None or candles.empty:
                return 0

            features = controller.get_processed_data()
            if features is None or features.empty:
                return 0

            latest = features.iloc[-1]
            signal = latest.get("signal", 0)
            return int(signal)

        except Exception as e:
            self.logger().warning(f"Error getting signal for {pair}: {e}")
            return 0

    def apply_initial_setting(self):
        if not self.account_config_set:
            for connector_name, connector in self.connectors.items():
                if self.is_perpetual(connector_name):
                    connector.set_position_mode(self.config.position_mode)
                    for pair in TRADING_PAIRS:
                        connector.set_leverage(pair, self.config.leverage)
            self.account_config_set = True

    def format_status(self) -> str:
        if not self.ready_to_trade:
            return "Market connectors are not ready."

        lines = [
            "",
            "  *** TESTNET MODE - NO REAL MONEY ***",
            "  =====================================",
            "  RegimeFlexV1 Optimized Strategy",
            ""
        ]

        balance_df = self.get_balance_df()
        lines.extend(["  Balances (TESTNET):"] + ["    " + line for line in balance_df.to_string(index=False).split("\n")])

        lines.extend(["", "  Pair Status:"])
        for pair in TRADING_PAIRS:
            interval = OPTIMIZED_INTERVALS[pair]
            signal = self.signals.get(pair, 0)
            signal_str = "LONG" if signal == 1 else "SHORT" if signal == -1 else "FLAT"

            active_longs, active_shorts = self.get_active_executors_by_side(
                self.config.exchange, pair
            )
            positions = len(active_longs) + len(active_shorts)

            lines.append(f"    {pair:12} | {interval:3} | Signal: {signal_str:5} | Positions: {positions}")

        try:
            orders_df = self.active_orders_df()
            lines.extend(["", "  Active Orders:"] + ["    " + line for line in orders_df.to_string(index=False).split("\n")])
        except ValueError:
            lines.extend(["", "  No active orders."])

        return "\n".join(lines)


if __name__ == "__main__":
    print("=" * 60)
    print("RegimeFlexV1 TESTNET Strategy")
    print("=" * 60)
    print("\nThis runs on Binance Perpetual TESTNET - no real money!")
    print("\nStep 1: Get testnet API keys")
    print("  https://testnet.binancefuture.com/")
    print("\nStep 2: Start Hummingbot")
    print("  conda activate hummingbot")
    print("  ./bin/hummingbot.py")
    print("\nStep 3: Connect to testnet")
    print("  connect binance_perpetual_testnet")
    print("\nStep 4: Start the strategy")
    print("  start --script run_regime_flex_testnet.py")
    print("\nOptimized Timeframes:")
    for pair, interval in OPTIMIZED_INTERVALS.items():
        print(f"  {pair}: {interval}")
