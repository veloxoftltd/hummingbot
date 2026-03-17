"""
ShadowModeOrchestrator - Wrapper for shadow mode signal logging.

Per CONTEXT.md and RESEARCH.md:
- Intercepts CreateExecutorAction in shadow mode
- Logs signal without executing real trades
- Passes through to real orchestrator in testnet/live modes
"""
import logging
from typing import TYPE_CHECKING, List, Literal, Optional

from controllers.portfolio_management.shadow_signal_recorder import ShadowSignalRecorder
from hummingbot.logger import HummingbotLogger
from hummingbot.strategy_v2.models.executor_actions import CreateExecutorAction, ExecutorAction

if TYPE_CHECKING:
    from hummingbot.strategy_v2.executors.executor_orchestrator import ExecutorOrchestrator


class ShadowModeOrchestrator:
    """
    Wraps ExecutorOrchestrator to log signals without execution in shadow mode.

    Per RESEARCH.md pattern:
    - In 'shadow' mode: intercept CreateExecutorAction, log signal, return
    - In 'testnet'/'live' mode: pass through to real orchestrator

    Usage:
        shadow_orchestrator = ShadowModeOrchestrator(
            executor_orchestrator=real_orchestrator,
            deployment_mode='shadow',
            shadow_recorder=recorder,
        )
        shadow_orchestrator.execute_action(action)  # Logs but doesn't execute
    """

    _logger: Optional[HummingbotLogger] = None

    @classmethod
    def logger(cls) -> HummingbotLogger:
        if cls._logger is None:
            cls._logger = logging.getLogger(__name__)
        return cls._logger

    def __init__(
        self,
        executor_orchestrator: "ExecutorOrchestrator",
        deployment_mode: Literal['shadow', 'testnet', 'live'],
        shadow_recorder: ShadowSignalRecorder,
    ):
        """Initialize the shadow mode orchestrator.

        Args:
            executor_orchestrator: Real ExecutorOrchestrator to wrap
            deployment_mode: 'shadow', 'testnet', or 'live'
            shadow_recorder: ShadowSignalRecorder for logging signals
        """
        self._orchestrator = executor_orchestrator
        self._deployment_mode = deployment_mode
        self._shadow_recorder = shadow_recorder

    @property
    def deployment_mode(self) -> str:
        """Get current deployment mode."""
        return self._deployment_mode

    def execute_action(self, action: ExecutorAction):
        """
        Execute action, intercepting CreateExecutorAction in shadow mode.

        In shadow mode:
        - CreateExecutorAction: Log signal, don't execute
        - Other actions: Pass through (for position tracking)

        In testnet/live mode:
        - All actions pass through to real orchestrator

        Args:
            action: ExecutorAction to execute (CreateExecutorAction, StopExecutorAction, etc.)
        """
        if self._deployment_mode == 'shadow' and isinstance(action, CreateExecutorAction):
            self._log_shadow_signal(action)
            self.logger().info(
                f"[SHADOW MODE] Signal logged for {action.executor_config.trading_pair} "
                f"(not executed)"
            )
            return

        # Pass through to real orchestrator
        self._orchestrator.execute_action(action)

    def execute_actions(self, actions: List[ExecutorAction]):
        """Execute a list of actions.

        Args:
            actions: List of ExecutorAction to execute
        """
        for action in actions:
            self.execute_action(action)

    def _log_shadow_signal(self, action: CreateExecutorAction):
        """
        Extract signal data from CreateExecutorAction and log it.

        Per CONTEXT.md: Log comprehensive data including indicators,
        MTF data, order book depth, regime, etc.

        Args:
            action: CreateExecutorAction containing executor config with signal data
        """
        config = action.executor_config
        controller_id = action.controller_id

        # Extract data from executor config
        # These fields depend on the executor type (PositionExecutor, DCAExecutor, etc.)
        trading_pair = getattr(config, 'trading_pair', 'UNKNOWN')
        side = getattr(config, 'side', None)
        signal_type = 'long' if side and side.name == 'BUY' else 'short'

        # Price data
        entry_price = getattr(config, 'entry_price', None)
        stop_loss = getattr(config, 'stop_loss', None)
        take_profit = getattr(config, 'take_profit', None)

        # Try to get triple barrier config if available
        triple_barrier = getattr(config, 'triple_barrier_config', None)
        if triple_barrier and not stop_loss:
            stop_loss = getattr(triple_barrier, 'stop_loss', None)
        if triple_barrier and not take_profit:
            take_profit = getattr(triple_barrier, 'take_profit', None)

        # Amount/sizing
        amount = getattr(config, 'amount', 0)

        # Signal metadata (may be in custom_info or controller context)
        custom_info = getattr(config, 'custom_info', {}) or {}

        # Extract indicator values if present
        indicators_raw = custom_info.get('indicators_raw', {})
        indicators_interpreted = custom_info.get('indicators_interpreted', {})
        mtf_data = custom_info.get('mtf_data', {})
        order_book_depth = custom_info.get('order_book_depth', {"bids": [], "asks": []})

        # Regime data
        adx_value = custom_info.get('adx_value', 0.0)
        atr_value = custom_info.get('atr_value', 0.0)
        regime = custom_info.get('regime', 'unknown')

        # Market prices (from custom_info or defaults)
        bid_price = custom_info.get('bid_price', entry_price or 0)
        ask_price = custom_info.get('ask_price', entry_price or 0)

        # Position sizing
        signal_strength = custom_info.get('signal_strength', 1.0)
        kelly_fraction = custom_info.get('kelly_fraction')
        mtf_multiplier = custom_info.get('mtf_multiplier')

        self._shadow_recorder.log_signal(
            controller_id=controller_id,
            trading_pair=trading_pair,
            signal_type=signal_type,
            signal_strength=signal_strength,
            entry_price=entry_price or 0,
            stop_loss_price=stop_loss or 0,
            take_profit_price=take_profit or 0,
            bid_price=bid_price,
            ask_price=ask_price,
            indicators_raw=indicators_raw,
            indicators_interpreted=indicators_interpreted,
            mtf_data=mtf_data,
            adx_value=adx_value,
            atr_value=atr_value,
            regime=regime,
            order_book_depth=order_book_depth,
            position_size_quote=float(amount),
            kelly_fraction=kelly_fraction,
            mtf_multiplier=mtf_multiplier,
        )
