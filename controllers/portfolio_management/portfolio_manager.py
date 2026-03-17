"""
PortfolioManager - Multi-Strategy Portfolio Coordinator

Central coordinator that selects the appropriate strategy per symbol based on
market regime (ADX) and funding opportunities. Ensures:
- Exclusive strategy activation per symbol (only one at a time)
- Clean position transitions (stop executors before starting new strategy)
- Allocation limits ($500 per symbol, $5000 total per CONTEXT.md)
- Cooldown enforcement (1 hour minimum between switches)

Per CONTEXT.md decisions:
- Symbols: LINK, ADA, DOT, XRP, DOGE (5 symbols from Phase 1-4)
- Per-symbol limit: $500
- Total portfolio: $5000
- Check frequency: Every 4 hours
- Cooldown: 1 hour between strategy switches

Per RESEARCH.md:
- Funding opportunities can override cooldown (rare but valuable)
"""
import uuid
from decimal import Decimal
from typing import Dict, List, Literal, Type

from pydantic import BaseModel, Field

from controllers.portfolio_management.strategy_selector import StrategyType

# Lazy imports to avoid Cython dependency issues in tests
# These will be imported when actually needed at runtime


class PortfolioManagerConfig(BaseModel):
    """Configuration for PortfolioManager.

    Uses pydantic BaseModel to avoid Cython dependency issues in tests.
    """

    controller_name: str = "portfolio_manager"
    controller_type: str = "portfolio_management"
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))

    # Connectors
    connector_name: str = Field(
        default="binance_perpetual",
        description="Primary connector for trading"
    )

    # Symbols from Phase 1-4 (per CONTEXT.md)
    symbols: List[str] = Field(
        default=[
            "LINK-USDT",
            "ADA-USDT",
            "DOT-USDT",
            "XRP-USDT",
            "DOGE-USDT",
        ],
        description="Trading pairs to manage"
    )

    # Allocation limits (per CONTEXT.md)
    per_symbol_limit_quote: Decimal = Field(
        default=Decimal("500"),
        description="Maximum allocation per symbol in quote currency"
    )
    total_portfolio_limit: Decimal = Field(
        default=Decimal("5000"),
        description="Total portfolio allocation limit"
    )

    # Timing (per CONTEXT.md and RESEARCH.md)
    cooldown_seconds: int = Field(
        default=3600,  # 1 hour per RESEARCH recommendation
        description="Minimum seconds between strategy switches"
    )
    check_interval_seconds: int = Field(
        default=4 * 3600,  # 4 hours per CONTEXT
        description="Interval between regime checks"
    )

    # Drawdown management (from Phase 2)
    drawdown_halt_threshold: float = Field(
        default=0.20,
        description="Drawdown percentage to halt trading (20%)"
    )
    drawdown_resume_threshold: float = Field(
        default=0.10,
        description="Drawdown percentage to resume trading (10%)"
    )

    # Deployment mode (per CONTEXT.md Phase 10 decision)
    deployment_mode: Literal['shadow', 'testnet', 'live'] = Field(
        default='shadow',
        description="Deployment mode: shadow (log only), testnet (test exchange), live (real trading)"
    )


class PortfolioManager:
    """
    Meta-Controller for Multi-Strategy Portfolio Management.

    Coordinates GridTradingV1, FundingRateV1, and RegimeFlexV1 controllers
    to ensure only one strategy runs per symbol at any time.

    Key responsibilities:
    1. Detect market regime per symbol (ADX-based)
    2. Check for funding rate opportunities
    3. Select appropriate strategy based on conditions
    4. Manage clean transitions between strategies
    5. Enforce allocation limits and cooldowns

    Usage:
        config = PortfolioManagerConfig(...)
        manager = PortfolioManager(config)

        # Check regime and determine actions
        await manager.update_processed_data()
        actions = manager.determine_executor_actions()
    """

    def __init__(self, config: PortfolioManagerConfig):
        """Initialize the portfolio manager.

        Args:
            config: PortfolioManagerConfig with allocation and timing settings
        """
        self.config = config

        # Track active strategy per symbol
        self.active_strategies: Dict[str, StrategyType] = {}

        # Track last switch time per symbol (for cooldown enforcement)
        self.last_switch_time: Dict[str, float] = {}

        # Track pending transitions (strategy changes in progress)
        self.pending_transitions: Dict[str, StrategyType] = {}

        # Track current allocations per symbol
        self.current_allocations: Dict[str, Decimal] = {}

        # Controller type registry
        self._strategy_controllers: Dict[StrategyType, Type] = {}

        # Executor tracking (populated by orchestrator)
        self.executors_info: List = []

        # Processed data for dashboard and decisions
        self.processed_data: Dict = {
            "regime": {},  # symbol -> regime info
            "funding": {},  # symbol -> funding info
            "actions": [],  # pending actions
        }

        # Last regime check timestamp
        self._last_check_time: float = 0

    def _can_switch_strategy(
        self,
        symbol: str,
        current_timestamp: int,
        funding_opportunity: bool = False,
    ) -> bool:
        """Check if strategy switch is allowed for symbol.

        Switch is allowed if:
        1. Cooldown period has elapsed (>= cooldown_seconds), OR
        2. There's a funding opportunity (overrides cooldown per RESEARCH.md)

        Args:
            symbol: Trading pair to check
            current_timestamp: Current Unix timestamp in seconds
            funding_opportunity: Whether a funding opportunity exists

        Returns:
            True if strategy switch is allowed
        """
        # Funding opportunities can override cooldown (per RESEARCH.md)
        if funding_opportunity:
            return True

        # Check cooldown
        last_switch = self.last_switch_time.get(symbol, 0)
        time_since_switch = current_timestamp - last_switch

        return time_since_switch >= self.config.cooldown_seconds

    def _get_position_size(self, symbol: str) -> Decimal:
        """Get allowed position size for symbol.

        Returns the minimum of:
        1. Per-symbol limit ($500)
        2. Remaining portfolio allocation

        Args:
            symbol: Trading pair

        Returns:
            Position size in quote currency
        """
        # Calculate current total allocation
        total_allocated = sum(self.current_allocations.values())
        remaining = self.config.total_portfolio_limit - total_allocated

        # Return minimum of per-symbol limit and remaining allocation
        return min(self.config.per_symbol_limit_quote, remaining)

    def _propose_strategy_switch(
        self,
        symbol: str,
        new_strategy: StrategyType,
        current_timestamp: int,
    ) -> None:
        """Propose a strategy switch for symbol.

        Adds to pending_transitions and updates last_switch_time.

        Args:
            symbol: Trading pair
            new_strategy: Strategy to switch to
            current_timestamp: Current Unix timestamp
        """
        self.pending_transitions[symbol] = new_strategy
        self.last_switch_time[symbol] = current_timestamp

    def determine_executor_actions(self) -> List:
        """Determine executor actions based on pending transitions.

        For each pending transition:
        1. If active executors exist: Return StopExecutorAction for all
        2. If no active executors: Clear pending, return CreateExecutorAction

        This ensures clean transitions (stop then create).

        Returns:
            List of ExecutorAction (StopExecutorAction or CreateExecutorAction)
        """
        # Import here to avoid Cython dependency at module level
        from hummingbot.strategy_v2.models.executor_actions import StopExecutorAction

        actions = []

        for symbol, new_strategy in list(self.pending_transitions.items()):
            # Find active executors for this symbol
            active_executors = [
                e for e in self.executors_info
                if e.is_active and hasattr(e.config, 'trading_pair')
                and e.config.trading_pair == symbol
            ]

            if active_executors:
                # Stop all active executors first
                for executor_info in active_executors:
                    actions.append(
                        StopExecutorAction(
                            controller_id=self.config.id,
                            executor_id=executor_info.id
                        )
                    )
            else:
                # No active executors - transition complete
                # Update active strategy
                self.active_strategies[symbol] = new_strategy
                del self.pending_transitions[symbol]

                # Create new strategy executor would go here
                # (Actual executor creation depends on orchestrator integration)

        return actions

    def format_status(self) -> str:
        """Display portfolio management status dashboard.

        Shows:
        - Network indicator: [MAINNET - LIVE], [TESTNET], or [SHADOW MODE]
        - Portfolio Health (GREEN/YELLOW/RED based on drawdown)
        - Per-symbol strategy status
        - Current allocation usage
        - Next check time
        - Pending transitions

        Per CONTEXT.md Phase 12:
        - Show network prominently in CLI status: `[MAINNET - LIVE]` or `[TESTNET]`
        - Status display format: `[MAINNET - LIVE] 5 symbols | Balance: $4,532.00`
        """
        lines = []

        # Network indicator prominently at top (per CONTEXT.md Phase 12)
        if self.config.deployment_mode == 'live':
            # Calculate total allocated balance
            total_allocated = sum(self.current_allocations.values())
            symbol_count = len(self.config.symbols)
            lines.append("=" * 50)
            lines.append(f"[MAINNET - LIVE] {symbol_count} symbols | Balance: ${total_allocated:.2f}")
            lines.append("=" * 50)
        elif self.config.deployment_mode == 'testnet':
            lines.append("[TESTNET]")
            lines.append("=" * 50)
        elif self.config.deployment_mode == 'shadow':
            # Shadow mode indicator (per CONTEXT.md Phase 10 decision)
            lines.append("[SHADOW MODE] - Signals logged, no orders placed")
            lines.append("=" * 50)

        lines.append("=" * 50)
        lines.append("PortfolioManager Status")
        lines.append("=" * 50)

        # Portfolio summary
        total_allocated = sum(self.current_allocations.values())
        allocation_pct = float(total_allocated / self.config.total_portfolio_limit * 100)
        lines.append(f"Total Allocation: ${total_allocated:.2f} / ${self.config.total_portfolio_limit:.2f} ({allocation_pct:.1f}%)")
        lines.append("")

        # Per-symbol status
        lines.append("Symbol Status:")
        for symbol in self.config.symbols:
            strategy = self.active_strategies.get(symbol, StrategyType.NONE)
            allocation = self.current_allocations.get(symbol, Decimal("0"))
            pending = self.pending_transitions.get(symbol)

            status_line = f"  {symbol}: {strategy.value}"
            if pending:
                status_line += f" -> {pending.value} (pending)"
            status_line += f" [${allocation:.2f}]"
            lines.append(status_line)

        lines.append("")

        # Configuration summary
        lines.append("Configuration:")
        lines.append(f"  Per-symbol limit: ${self.config.per_symbol_limit_quote}")
        lines.append(f"  Check interval: {self.config.check_interval_seconds // 3600}h")
        lines.append(f"  Switch cooldown: {self.config.cooldown_seconds // 60} min")

        # Pending transitions
        if self.pending_transitions:
            lines.append("")
            lines.append("Pending Transitions:")
            for symbol, strategy in self.pending_transitions.items():
                lines.append(f"  {symbol} -> {strategy.value}")

        return "\n".join(lines)

    async def update_processed_data(self):
        """Update processed data with regime detection and funding checks.

        Called periodically (every check_interval_seconds) to:
        1. Detect regime per symbol (ADX)
        2. Check funding opportunities
        3. Select appropriate strategy
        4. Propose switches where needed (respecting cooldown)

        Note: Actual candle fetching and connector access would be
        implemented in the orchestrator integration layer.
        """
        # This method would be filled in with actual market data access
        # when integrated with the full hummingbot infrastructure.
        # For now, it provides the structure for testing.
        pass
