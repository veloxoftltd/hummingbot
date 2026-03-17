"""DrawdownMonitor with persistent halt state.

Extends the existing DrawdownMonitor to persist halt state to trading_state.json,
ensuring that a 20% drawdown halt survives restarts.

Per CONTEXT.md:
- Kill switch at 20% drawdown halts new trades
- Halt state persists across restarts via trading_state.json
- Manual reset required via CLI command to clear halt
"""
from decimal import Decimal
from typing import Optional

from controllers.directional_trading.risk_utils.drawdown_monitor import DrawdownMonitor, DrawdownState
from controllers.portfolio_management.trading_state import TradingState


class PersistentDrawdownMonitor(DrawdownMonitor):
    """DrawdownMonitor with persistent halt state.

    Extends DrawdownMonitor to:
    1. Load halted state from trading_state.json on init
    2. Persist halt state when transitioning to HALTED
    3. Allow resume only after TradingState.clear_halt() is called

    Usage:
        monitor = PersistentDrawdownMonitor(initial_equity=Decimal("10000"))
        state = monitor.update(current_equity)
        if state == DrawdownState.HALTED:
            # Trading blocked - halt state persisted to disk
            pass
    """

    def __init__(
        self,
        alert_threshold: float = 0.10,
        halt_threshold: float = 0.20,
        resume_threshold: float = 0.10,
        initial_equity: Optional[Decimal] = None,
    ):
        """Initialize PersistentDrawdownMonitor.

        Loads halt state from trading_state.json on init. If the file shows
        halted=True, the monitor starts in HALTED state.

        Args:
            alert_threshold: Drawdown percentage to trigger WARNING (default 10%)
            halt_threshold: Drawdown percentage to trigger HALTED (default 20%)
            resume_threshold: Drawdown percentage to resume trading (default 10%)
            initial_equity: Starting portfolio equity (optional)
        """
        super().__init__(
            alert_threshold=alert_threshold,
            halt_threshold=halt_threshold,
            resume_threshold=resume_threshold,
            initial_equity=initial_equity,
        )

        # Check for persisted halt state on init
        saved_state = TradingState.load()
        if saved_state.halted:
            self.state = DrawdownState.HALTED

    def update(self, current_equity: Decimal) -> DrawdownState:
        """Update with current equity and persist halt if triggered.

        Calls parent update() method. If this causes a transition from
        non-HALTED to HALTED state, persists the halt to trading_state.json.

        Args:
            current_equity: Current portfolio equity value

        Returns:
            Current DrawdownState after update
        """
        old_state = self.state
        new_state = super().update(current_equity)

        # Persist on transition to HALTED (but not if already HALTED)
        if old_state != DrawdownState.HALTED and new_state == DrawdownState.HALTED:
            TradingState.set_halted(
                reason=f"20% drawdown reached (equity: ${current_equity:.2f})"
            )

        return new_state
