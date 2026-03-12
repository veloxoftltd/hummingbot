"""
Portfolio Manager Runner - Deployment Script for Multi-Strategy Portfolio

Deployment script based on v2_with_controllers.py pattern.
Runs PortfolioManager to coordinate multiple trading strategies.

Usage:
    start --script portfolio_manager_runner.py

Configuration:
    Load from: conf/controllers/portfolio_manager.yml
    Or use built-in defaults for testnet deployment

Per CONTEXT.md:
- Symbols: LINK, ADA, DOT, XRP, DOGE
- Per-symbol limit: $500
- Total portfolio: $5000
- Check frequency: Every 4 hours
"""
import os
from decimal import Decimal
from typing import Dict, List, Optional, Set

from pydantic import Field

# Import portfolio management components
from controllers.portfolio_management import PortfolioManager, PortfolioManagerConfig
from hummingbot.connector.connector_base import ConnectorBase
from hummingbot.data_feed.candles_feed.data_types import CandlesConfig
from hummingbot.strategy.strategy_v2_base import StrategyV2Base, StrategyV2ConfigBase


class PortfolioManagerRunnerConfig(StrategyV2ConfigBase):
    """Configuration for portfolio manager deployment.

    Extends StrategyV2ConfigBase for v2_with_controllers.py compatibility.
    """

    script_file_name: str = os.path.basename(__file__)
    candles_config: List[CandlesConfig] = []
    markets: Dict[str, Set[str]] = {}

    # Portfolio configuration
    controller_name: str = Field(
        default="portfolio_manager_v1",
        description="Controller identifier"
    )
    controller_type: str = Field(
        default="portfolio_management",
        description="Controller type for v2_with_controllers.py"
    )

    # Symbols from Phase 4 testnet deployment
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

    # Connector configuration
    # Using paper_trade (no API keys needed)
    connector_name: str = Field(
        default="binance_paper_trade",
        description="Primary connector for perpetual trading"
    )
    spot_connector: Optional[str] = Field(
        default=None,  # Testnet doesn't have spot, disable for now
        description="Spot connector for funding rate arbitrage"
    )

    # Allocation limits (per CONTEXT.md)
    per_symbol_limit_quote: Decimal = Field(
        default=Decimal("500"),
        description="Maximum allocation per symbol ($500)"
    )
    total_portfolio_limit: Decimal = Field(
        default=Decimal("5000"),
        description="Total portfolio allocation limit ($5000)"
    )

    # Timing
    check_interval_seconds: int = Field(
        default=14400,  # 4 hours
        description="Interval between regime checks"
    )
    cooldown_seconds: int = Field(
        default=3600,  # 1 hour
        description="Cooldown between strategy switches"
    )

    # Risk management (Phase 2 values)
    drawdown_halt_threshold: float = Field(
        default=0.20,
        description="Drawdown percentage to halt trading (20%)"
    )
    drawdown_resume_threshold: float = Field(
        default=0.10,
        description="Drawdown percentage to resume trading (10%)"
    )
    leverage: int = Field(
        default=10,
        description="Leverage for perpetual positions"
    )

    # Grid trading defaults
    grid_adx_threshold: float = Field(
        default=25.0,
        description="ADX threshold for grid activation"
    )
    grid_min_levels: int = Field(
        default=3,
        description="Minimum grid levels"
    )
    grid_max_levels: int = Field(
        default=5,
        description="Maximum grid levels"
    )

    # Funding rate defaults
    min_funding_rate: float = Field(
        default=0.0001,  # 0.01%
        description="Minimum funding rate for opportunity"
    )
    funding_entry_window_start: int = Field(
        default=3600,  # 1 hour before
        description="Start of funding entry window (seconds before funding)"
    )
    funding_entry_window_end: int = Field(
        default=1800,  # 30 min before
        description="End of funding entry window (seconds before funding)"
    )


class PortfolioManagerRunner(StrategyV2Base):
    """
    Deployment script for multi-strategy portfolio management.

    Based on v2_with_controllers.py pattern. Runs PortfolioManager
    to coordinate GridTradingV1, FundingRateV1, and directional strategies.

    Features:
    - Regime-based strategy selection (ADX-based)
    - Funding rate opportunity detection
    - Per-symbol allocation limits
    - Cooldown enforcement between switches
    - Format status dashboard display
    """

    # Default markets - using binance_paper_trade (no API keys needed)
    markets = {
        "binance_paper_trade": {
            "LINK-USDT",
            "ADA-USDT",
            "DOT-USDT",
            "XRP-USDT",
            "DOGE-USDT",
        },
    }

    @classmethod
    def init_markets(cls, config: PortfolioManagerRunnerConfig):
        """Initialize markets for the strategy.

        Sets up which exchanges and trading pairs the bot will connect to.
        Required by Hummingbot before the strategy can start.
        """
        # Set up perpetual markets for all symbols
        cls.markets = {config.connector_name: set(config.symbols)}

        # Add spot markets if spot connector is configured (for funding rate arbitrage)
        if config.spot_connector:
            cls.markets[config.spot_connector] = set(config.symbols)

    def __init__(
        self,
        connectors: Dict[str, ConnectorBase],
        config: Optional[PortfolioManagerRunnerConfig] = None,
    ):
        """Initialize the portfolio manager runner.

        Args:
            connectors: Dict of connector name -> ConnectorBase
            config: PortfolioManagerRunnerConfig with settings (uses defaults if None)
        """
        # Create default config if none provided (when running without --conf)
        if config is None:
            config = PortfolioManagerRunnerConfig()
        super().__init__(connectors, config)
        self.config = config

        # Initialize portfolio manager
        portfolio_config = PortfolioManagerConfig(
            controller_name=config.controller_name,
            connector_name=config.connector_name,
            symbols=config.symbols,
            per_symbol_limit_quote=config.per_symbol_limit_quote,
            total_portfolio_limit=config.total_portfolio_limit,
            cooldown_seconds=config.cooldown_seconds,
            check_interval_seconds=config.check_interval_seconds,
            drawdown_halt_threshold=config.drawdown_halt_threshold,
            drawdown_resume_threshold=config.drawdown_resume_threshold,
        )
        self.portfolio_manager = PortfolioManager(portfolio_config)

        # Track last check time
        self._last_check_timestamp = 0

    def on_tick(self):
        """Called on each tick. Check for regime updates."""
        super().on_tick()

        # Check if enough time has passed since last regime check
        current_time = self.current_timestamp
        time_since_check = current_time - self._last_check_timestamp

        if time_since_check >= self.config.check_interval_seconds:
            self._last_check_timestamp = current_time
            # Update processed data would trigger regime checks
            # In a full implementation, this would call:
            # await self.portfolio_manager.update_processed_data()

    def format_status(self) -> str:
        """Display portfolio management status.

        Shows:
        - Portfolio Health
        - Strategy Status per symbol
        - Allocation usage
        - Configuration summary
        """
        lines = []

        # Header
        lines.append("")
        lines.append("=" * 60)
        lines.append("  PORTFOLIO MANAGER - Multi-Strategy Coordinator")
        lines.append("=" * 60)
        lines.append("")

        # Portfolio summary
        pm = self.portfolio_manager
        total_allocated = sum(pm.current_allocations.values())
        allocation_pct = float(total_allocated / pm.config.total_portfolio_limit * 100)

        lines.append("PORTFOLIO HEALTH")
        lines.append("-" * 40)
        lines.append(f"  Total Allocation: ${total_allocated:.2f} / ${pm.config.total_portfolio_limit:.2f}")
        lines.append(f"  Usage: {allocation_pct:.1f}%")
        lines.append("")

        # Per-symbol status
        lines.append("STRATEGY STATUS")
        lines.append("-" * 40)
        lines.append(f"  {'Symbol':<12} {'Strategy':<12} {'Allocation':<12} {'Pending'}")
        lines.append(f"  {'-' * 10:<12} {'-' * 10:<12} {'-' * 10:<12} {'-' * 8}")

        for symbol in pm.config.symbols:
            strategy = pm.active_strategies.get(symbol, None)
            strategy_name = strategy.value if strategy else "NONE"
            allocation = pm.current_allocations.get(symbol, Decimal("0"))
            pending = pm.pending_transitions.get(symbol)
            pending_str = f"-> {pending.value}" if pending else ""

            lines.append(f"  {symbol:<12} {strategy_name:<12} ${allocation:<10.2f} {pending_str}")

        lines.append("")

        # Configuration summary
        lines.append("CONFIGURATION")
        lines.append("-" * 40)
        lines.append(f"  Per-symbol limit: ${self.config.per_symbol_limit_quote}")
        lines.append(f"  Check interval: {self.config.check_interval_seconds // 3600}h")
        lines.append(f"  Switch cooldown: {self.config.cooldown_seconds // 60} min")
        lines.append(f"  Leverage: {self.config.leverage}x")
        lines.append(f"  Grid ADX threshold: {self.config.grid_adx_threshold}")
        lines.append(f"  Min funding rate: {self.config.min_funding_rate:.2%}")
        lines.append("")

        # Risk management
        lines.append("RISK MANAGEMENT")
        lines.append("-" * 40)
        lines.append(f"  Halt at drawdown: {self.config.drawdown_halt_threshold:.0%}")
        lines.append(f"  Resume at drawdown: {self.config.drawdown_resume_threshold:.0%}")
        lines.append("")

        return "\n".join(lines)

    def create_actions_proposal(self):
        """Get executor actions from portfolio manager."""
        return self.portfolio_manager.determine_executor_actions()

    def stop_actions_proposal(self):
        """Get stop actions from portfolio manager."""
        return []
