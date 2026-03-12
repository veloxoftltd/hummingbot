"""
GridTradingV1 - Grid Trading Controller for Ranging Markets

Activates grid trading when ADX < 25 (ranging market) and exits when ADX > 30 (breakout).
Uses ATR-based dynamic grid spacing per RESEARCH.md Pattern 3.

Strategy Logic:
1. ADX < 25: Activate grid trading (ranging market)
2. ADX > 30: Exit all grid positions (breakout detected)
3. Grid spacing: 3-5 levels based on volatility (ATR/price ratio)
   - Low vol (<1%): 5 levels, 0.5*ATR spacing
   - Normal (1-2%): 4 levels, 0.75*ATR spacing
   - High vol (>2%): 3 levels, 1.0*ATR spacing

Uses existing GridExecutor from V2 framework (per user decision: don't hand-roll grid logic).
"""
from decimal import Decimal
from typing import Dict, List, Optional

import pandas as pd
import pandas_ta as ta  # noqa: F401
from pydantic import Field, model_validator

from hummingbot.core.data_type.common import OrderType, TradeType
from hummingbot.data_feed.candles_feed.data_types import CandlesConfig
from hummingbot.strategy_v2.controllers.directional_trading_controller_base import (
    DirectionalTradingControllerBase,
    DirectionalTradingControllerConfigBase,
)
from hummingbot.strategy_v2.executors.grid_executor.data_types import GridExecutorConfig
from hummingbot.strategy_v2.executors.position_executor.data_types import TripleBarrierConfig
from hummingbot.strategy_v2.models.executor_actions import (
    CreateExecutorAction,
    ExecutorAction,
    StopExecutorAction,
)


class GridTradingV1Config(DirectionalTradingControllerConfigBase):
    """Configuration for GridTradingV1 controller.

    Extends DirectionalTradingControllerConfigBase with grid-specific parameters.
    """

    controller_name: str = "grid_trading_v1"
    candles_config: List[CandlesConfig] = []
    candles_connector: Optional[str] = Field(default=None)
    candles_trading_pair: Optional[str] = Field(default=None)

    # Timeframe for candle data
    interval: str = Field(default="5m", description="Candle interval for ADX/ATR calculation")

    # ADX thresholds (per user decision from CONTEXT.md)
    adx_activation_threshold: float = Field(
        default=25.0,
        description="ADX below this activates grid trading (ranging market)"
    )
    adx_exit_threshold: float = Field(
        default=30.0,
        description="ADX above this triggers grid exit (breakout)"
    )

    # ATR parameters
    atr_length: int = Field(default=14, description="ATR indicator period")
    adx_length: int = Field(default=14, description="ADX indicator period")

    # Grid level limits (per user decision: 3-5 levels)
    min_grid_levels: int = Field(default=3, description="Minimum grid levels per side")
    max_grid_levels: int = Field(default=5, description="Maximum grid levels per side")

    # Position sizing (per user decision: $500 per symbol)
    total_amount_quote: Decimal = Field(
        default=Decimal("500"),
        description="Total quote amount for grid trading"
    )
    leverage: int = Field(default=10, description="Leverage for perpetual trading")

    # Order execution (per user decision: LIMIT_MAKER for fee optimization)
    order_type: str = Field(
        default="LIMIT_MAKER",
        description="Order type for grid entries (LIMIT_MAKER = 0.02% maker fee)"
    )

    # Risk management
    stop_loss_pct: Decimal = Field(
        default=Decimal("0.05"),
        description="Stop loss percentage (5%)"
    )
    take_profit_pct: Decimal = Field(
        default=Decimal("0.02"),
        description="Take profit per grid step (2%)"
    )
    time_limit_seconds: int = Field(
        default=14400,
        description="Time limit for grid executor (4 hours)"
    )

    @model_validator(mode="after")
    def set_candles_defaults(self):
        if self.candles_connector is None:
            self.candles_connector = self.connector_name
        if self.candles_trading_pair is None:
            self.candles_trading_pair = self.trading_pair
        return self


class GridTradingV1Controller(DirectionalTradingControllerBase):
    """
    Grid Trading Controller for Ranging Markets.

    Activates when ADX < 25, exits when ADX > 30 (breakout).
    Uses ATR-based dynamic spacing: 3-5 levels depending on volatility.
    """

    def __init__(self, config: GridTradingV1Config, *args, **kwargs):
        self.config = config

        # Calculate max records needed for indicators
        self.max_records = max(
            config.adx_length + 50,
            config.atr_length + 50,
        )

        # Set up candle config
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

        # Grid state tracking
        self._grid_active = False
        self._last_grid_params = None

    def is_active_regime(self, adx: float) -> bool:
        """Check if current regime is suitable for grid trading.

        Args:
            adx: Current ADX value

        Returns:
            True if ADX < activation threshold (ranging market)
        """
        return adx < self.config.adx_activation_threshold

    def should_exit_grid(self, adx: float) -> bool:
        """Check if grid should exit due to breakout.

        Args:
            adx: Current ADX value

        Returns:
            True if ADX > exit threshold (breakout detected)
        """
        return adx > self.config.adx_exit_threshold

    def calculate_grid_params(self, df: pd.DataFrame) -> Dict:
        """Calculate dynamic grid parameters based on ATR.

        Per RESEARCH.md Pattern 3:
        - Low vol (ATR/price < 1%): 5 levels, 0.5*ATR spacing
        - Normal (1-2%): 4 levels, 0.75*ATR spacing
        - High vol (>2%): 3 levels, 1.0*ATR spacing

        Args:
            df: DataFrame with OHLCV data and ATR_14 column

        Returns:
            Dict with num_levels, level_spacing, start_price, end_price
        """
        # Get ATR - use pre-calculated if available, otherwise calculate
        atr_col = f"ATR_{self.config.atr_length}"
        if atr_col in df.columns:
            atr = df[atr_col].iloc[-1]
        elif "ATR" in df.columns:
            # Support simple "ATR" column from test fixtures
            atr = df["ATR"].iloc[-1]
        else:
            atr_series = ta.atr(df["high"], df["low"], df["close"], length=self.config.atr_length)
            atr = atr_series.iloc[-1] if atr_series is not None else None

        if atr is None or pd.isna(atr):
            # Fallback to default values
            atr = df["close"].iloc[-1] * 0.01  # 1% of price

        mid_price = df["close"].iloc[-1]

        # Calculate volatility factor
        volatility_factor = atr / mid_price

        # Determine levels and spacing based on volatility
        if volatility_factor < 0.01:  # Low volatility (<1%)
            num_levels = 5
            level_spacing = atr * 0.5
        elif volatility_factor < 0.02:  # Normal volatility (1-2%)
            num_levels = 4
            level_spacing = atr * 0.75
        else:  # High volatility (>2%)
            num_levels = 3
            level_spacing = atr * 1.0

        # Ensure within configured bounds
        num_levels = max(self.config.min_grid_levels, min(self.config.max_grid_levels, num_levels))

        # Calculate grid boundaries
        start_price = mid_price - (num_levels * level_spacing)
        end_price = mid_price + (num_levels * level_spacing)

        return {
            "num_levels": num_levels,
            "level_spacing": level_spacing,
            "start_price": start_price,
            "end_price": end_price,
            "mid_price": mid_price,
            "atr": atr,
            "volatility_factor": volatility_factor,
        }

    def build_grid_executor_config(
        self,
        mid_price: Decimal,
        params: Dict
    ) -> GridExecutorConfig:
        """Build GridExecutorConfig from calculated parameters.

        Args:
            mid_price: Current mid price
            params: Grid parameters from calculate_grid_params()

        Returns:
            GridExecutorConfig ready for executor creation
        """
        # Map order type string to OrderType enum
        order_type_map = {
            "LIMIT": OrderType.LIMIT,
            "LIMIT_MAKER": OrderType.LIMIT_MAKER,
            "MARKET": OrderType.MARKET,
        }
        open_order_type = order_type_map.get(self.config.order_type, OrderType.LIMIT_MAKER)

        # Build triple barrier config
        triple_barrier_config = TripleBarrierConfig(
            stop_loss=self.config.stop_loss_pct,
            take_profit=self.config.take_profit_pct,
            time_limit=self.config.time_limit_seconds,
            open_order_type=open_order_type,
            take_profit_order_type=OrderType.LIMIT,
            stop_loss_order_type=OrderType.MARKET,
            time_limit_order_type=OrderType.MARKET,
        )

        # Calculate limit price (emergency exit price)
        limit_price = Decimal(str(params["start_price"])) * Decimal("0.95")

        return GridExecutorConfig(
            connector_name=self.config.connector_name,
            trading_pair=self.config.trading_pair,
            start_price=Decimal(str(params["start_price"])),
            end_price=Decimal(str(params["end_price"])),
            limit_price=limit_price,
            side=TradeType.BUY,  # Default to buy side
            total_amount_quote=self.config.total_amount_quote,
            min_spread_between_orders=Decimal(str(params["level_spacing"] / params["mid_price"])),
            max_open_orders=params["num_levels"],
            triple_barrier_config=triple_barrier_config,
            leverage=self.config.leverage,
        )

    async def update_processed_data(self):
        """Update processed data with ADX, ATR, and grid parameters.

        Calculates indicators and determines if grid should be active.
        """
        df = self.market_data_provider.get_candles_df(
            connector_name=self.config.candles_connector,
            trading_pair=self.config.candles_trading_pair,
            interval=self.config.interval,
            max_records=self.max_records
        )

        if df is None or len(df) < self.config.adx_length + 10:
            self.processed_data["signal"] = 0
            self.processed_data["features"] = pd.DataFrame()
            self.processed_data["grid_active"] = False
            return

        df = df.copy()

        # Calculate ADX
        df.ta.adx(length=self.config.adx_length, append=True)
        adx_col = f"ADX_{self.config.adx_length}"
        adx_value = df[adx_col].iloc[-1]

        # Calculate ATR
        df.ta.atr(length=self.config.atr_length, append=True)

        # Determine grid activity
        grid_active = self.is_active_regime(adx_value)
        should_exit = self.should_exit_grid(adx_value)

        # Calculate grid parameters if active
        grid_params = None
        if grid_active:
            grid_params = self.calculate_grid_params(df)
            self._last_grid_params = grid_params

        # Store in processed_data
        self.processed_data["signal"] = 0  # Grid trading doesn't use directional signals
        self.processed_data["adx"] = float(adx_value)
        self.processed_data["grid_active"] = grid_active
        self.processed_data["should_exit"] = should_exit
        self.processed_data["grid_params"] = grid_params
        self.processed_data["features"] = df

    def determine_executor_actions(self) -> List[ExecutorAction]:
        """Determine executor actions based on grid state.

        Returns:
            List of ExecutorAction:
            - StopExecutorAction for all grids if breakout detected
            - CreateExecutorAction if grid_active and no current executors
        """
        actions = []

        # Check for breakout exit condition
        should_exit = self.processed_data.get("should_exit", False)

        if should_exit:
            # Stop all active grid executors
            for executor_info in self.executors_info:
                if executor_info.is_active and executor_info.config.type == "grid_executor":
                    actions.append(
                        StopExecutorAction(
                            controller_id=self.config.id,
                            executor_id=executor_info.id
                        )
                    )
            return actions

        # Check if we should create new grid
        grid_active = self.processed_data.get("grid_active", False)
        grid_params = self.processed_data.get("grid_params")

        if grid_active and grid_params:
            # Check if we already have active grid executors
            active_grids = [
                e for e in self.executors_info
                if e.is_active and e.config.type == "grid_executor"
            ]

            if not active_grids:
                # Create new grid executor
                mid_price = Decimal(str(grid_params["mid_price"]))
                executor_config = self.build_grid_executor_config(mid_price, grid_params)

                actions.append(
                    CreateExecutorAction(
                        controller_id=self.config.id,
                        executor_config=executor_config
                    )
                )

        return actions

    def format_status(self) -> str:
        """Display grid trading status dashboard."""
        lines = []

        adx = self.processed_data.get("adx", 0)
        grid_active = self.processed_data.get("grid_active", False)
        should_exit = self.processed_data.get("should_exit", False)

        # Status header
        if should_exit:
            status = "[RED] BREAKOUT - EXITING"
        elif grid_active:
            status = "[GREEN] GRID ACTIVE"
        else:
            status = "[YELLOW] WAITING"

        lines.append(f"Grid Status: {status}")
        lines.append(f"ADX: {adx:.1f} (activate < {self.config.adx_activation_threshold}, exit > {self.config.adx_exit_threshold})")

        # Grid parameters if available
        params = self.processed_data.get("grid_params")
        if params:
            lines.append("")
            lines.append(f"Grid Levels: {params['num_levels']}")
            lines.append(f"Level Spacing: ${params['level_spacing']:.2f}")
            lines.append(f"Price Range: ${params['start_price']:.2f} - ${params['end_price']:.2f}")
            lines.append(f"Volatility Factor: {params['volatility_factor']*100:.2f}%")

        # Active executors
        active_grids = [
            e for e in self.executors_info
            if e.is_active and e.config.type == "grid_executor"
        ]
        lines.append("")
        lines.append(f"Active Grid Executors: {len(active_grids)}")

        return "\n".join(lines)
