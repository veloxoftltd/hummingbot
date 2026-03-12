"""
FundingRateV1 - Single-Exchange Spot-Perpetual Funding Rate Arbitrage Controller

Captures funding rate payments (market-neutral income) by:
1. Going SHORT perpetual when rate is positive (longs pay shorts)
2. Hedging with LONG spot position (delta-neutral)
3. Exiting shortly after funding payment is received

Per CONTEXT.md decisions:
- Exchange scope: Single exchange (Binance) - spot-perpetual arbitrage
- Minimum rate threshold: 0.01% per 8h to enter position
- Entry window: 30-60 minutes before funding settlement
- Hedging: Yes, use spot hedge for delta-neutral arbitrage

Per RESEARCH.md Pitfall 1:
- Enter 45-60 min early (not exactly 1 hour) to avoid timing drift
"""
from decimal import Decimal
from typing import Dict, Optional, Tuple

from pydantic import BaseModel, Field

from hummingbot.core.data_type.common import OrderType, TradeType
from hummingbot.strategy_v2.executors.position_executor.data_types import (
    PositionExecutorConfig,
    TripleBarrierConfig,
)


class FundingRateV1Config(BaseModel):
    """Configuration for FundingRateV1 controller.

    Implements spot-perpetual funding rate arbitrage on single exchange.
    """

    controller_name: str = "funding_rate_v1"
    controller_type: str = "portfolio_management"

    # Connectors
    perp_connector: str = Field(
        default="binance_perpetual",
        description="Perpetual connector for funding positions"
    )
    spot_connector: str = Field(
        default="binance",
        description="Spot connector for hedge positions"
    )

    # Rate threshold - 0.01% per 8h per CONTEXT.md
    min_funding_rate: Decimal = Field(
        default=Decimal("0.0001"),
        description="Minimum funding rate to enter (0.0001 = 0.01% per 8h)"
    )

    # Entry window - 30-60 minutes before funding per CONTEXT.md
    entry_window_start: int = Field(
        default=60 * 60,
        description="Seconds before funding to start entry window (60 min)"
    )
    entry_window_end: int = Field(
        default=30 * 60,
        description="Seconds before funding to end entry window (30 min)"
    )

    # Exit timing - shortly after funding payment
    exit_delay: int = Field(
        default=60,
        description="Seconds after funding to exit position (1 min)"
    )

    # Position sizing
    position_size_quote: Decimal = Field(
        default=Decimal("500"),
        description="Position size in quote currency per symbol"
    )

    # Leverage for perpetual positions
    leverage: int = Field(
        default=10,
        description="Leverage for perpetual positions"
    )


class FundingRateV1Controller:
    """
    Funding Rate Arbitrage Controller for single-exchange spot-perpetual.

    Strategy:
    1. Monitor funding rate for configured symbols
    2. When rate >= 0.01% and within entry window (30-60 min before funding):
       - If rate positive: SHORT perp (receive funding) + LONG spot (hedge)
       - If rate negative: LONG perp (receive funding) + SHORT spot (hedge)
    3. Exit shortly after funding payment received

    The hedge creates delta-neutral position, capturing funding payment as profit.
    """

    def __init__(self, config: FundingRateV1Config):
        """Initialize the funding rate controller.

        Args:
            config: Controller configuration
        """
        self.config = config

        # Track active funding positions
        self.active_positions: Dict[str, Dict] = {}

        # Track funding opportunities for status display
        self.funding_opportunities: Dict[str, Dict] = {}

    def is_rate_profitable(self, funding_info) -> bool:
        """Check if funding rate meets minimum threshold.

        Uses absolute value to handle both positive and negative rates.

        Args:
            funding_info: FundingInfo object with rate property

        Returns:
            True if abs(rate) >= min_funding_rate
        """
        rate = funding_info.rate
        return abs(rate) >= self.config.min_funding_rate

    def is_in_entry_window(self, funding_info, current_timestamp: int) -> bool:
        """Check if current time is within entry window before funding.

        Entry window is 30-60 minutes before funding (per CONTEXT.md).

        Args:
            funding_info: FundingInfo object with next_funding_utc_timestamp
            current_timestamp: Current Unix timestamp in seconds

        Returns:
            True if entry_window_end <= time_to_funding <= entry_window_start
        """
        time_to_funding = funding_info.next_funding_utc_timestamp - current_timestamp

        return (
            self.config.entry_window_end <= time_to_funding <= self.config.entry_window_start
        )

    def should_enter_funding_position(self, funding_info, current_timestamp: int) -> bool:
        """Check if we should enter a funding rate position.

        Combines rate threshold and timing checks.

        Args:
            funding_info: FundingInfo object
            current_timestamp: Current Unix timestamp in seconds

        Returns:
            True if rate is profitable AND we're in entry window
        """
        return (
            self.is_rate_profitable(funding_info) and
            self.is_in_entry_window(funding_info, current_timestamp)
        )

    def get_funding_direction(self, funding_info) -> TradeType:
        """Determine perpetual position side to receive funding payment.

        - Positive rate: longs pay shorts -> go SHORT perpetual to receive
        - Negative rate: shorts pay longs -> go LONG perpetual to receive

        Args:
            funding_info: FundingInfo object with rate property

        Returns:
            TradeType.SELL for positive rate, TradeType.BUY for negative rate
        """
        if funding_info.rate > 0:
            return TradeType.SELL  # Short perp to receive funding
        else:
            return TradeType.BUY  # Long perp to receive funding

    def create_hedge_pair(
        self,
        trading_pair: str,
        amount: Decimal,
        perp_side: TradeType,
        current_timestamp: int,
    ) -> Tuple[PositionExecutorConfig, PositionExecutorConfig]:
        """Create hedged position pair (perpetual + spot).

        Creates delta-neutral position:
        - Perpetual: position in direction to receive funding
        - Spot: opposite position to hedge directional exposure

        Args:
            trading_pair: Trading pair (e.g., "LINK-USDT")
            amount: Position size in base currency
            perp_side: Perpetual position side (from get_funding_direction)
            current_timestamp: Current Unix timestamp in seconds

        Returns:
            Tuple of (perp_config, spot_config) PositionExecutorConfigs
        """
        # Determine opposite side for spot hedge
        spot_side = TradeType.BUY if perp_side == TradeType.SELL else TradeType.SELL

        # Create perpetual position config
        perp_config = PositionExecutorConfig(
            timestamp=current_timestamp,
            connector_name=self.config.perp_connector,
            trading_pair=trading_pair,
            side=perp_side,
            amount=amount,
            leverage=self.config.leverage,
            triple_barrier_config=TripleBarrierConfig(
                open_order_type=OrderType.MARKET,  # Market for guaranteed fill
            ),
        )

        # Create spot hedge position config
        spot_config = PositionExecutorConfig(
            timestamp=current_timestamp,
            connector_name=self.config.spot_connector,
            trading_pair=trading_pair,
            side=spot_side,
            amount=amount,
            leverage=1,  # Spot has no leverage
            triple_barrier_config=TripleBarrierConfig(
                open_order_type=OrderType.MARKET,
            ),
        )

        return perp_config, spot_config

    def should_exit_position(
        self,
        current_timestamp: int,
        entry_timestamp: int,
        last_funding_timestamp: int,
    ) -> bool:
        """Check if position should be exited after funding.

        Exit condition: current time > last_funding + exit_delay

        Args:
            current_timestamp: Current Unix timestamp in seconds
            entry_timestamp: When position was entered
            last_funding_timestamp: When last funding payment occurred

        Returns:
            True if should exit (funding received + delay passed)
        """
        # Must be after funding + delay
        exit_threshold = last_funding_timestamp + self.config.exit_delay
        return current_timestamp >= exit_threshold

    def format_status(self) -> str:
        """Format controller status for display.

        Returns:
            Status string with funding opportunities and active positions
        """
        lines = []

        lines.append("=" * 50)
        lines.append("FundingRateV1 Controller Status")
        lines.append("=" * 50)

        # Config summary
        lines.append(f"Min Rate: {float(self.config.min_funding_rate) * 100:.4f}%")
        lines.append(f"Entry Window: {self.config.entry_window_end // 60}-{self.config.entry_window_start // 60} min before funding")
        lines.append(f"Exit Delay: {self.config.exit_delay}s after funding")
        lines.append("")

        # Active positions
        lines.append("Active Positions:")
        if self.active_positions:
            for symbol, pos in self.active_positions.items():
                lines.append(f"  {symbol}: {pos.get('side', 'N/A')}")
        else:
            lines.append("  None")

        return "\n".join(lines)
