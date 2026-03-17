"""
CLI commands for trading state (halt/resume) management.

Provides:
- `resume trading`: Clear halt state and allow trading to resume
- `trading state`: Show current trading state (halted or trading)

Per CONTEXT.md:
- Halt state persists across restarts via trading_state.json
- Manual reset required via CLI command to clear halt
- System stays halted until explicit reset
- CLI reset command logs action with timestamp
"""
from typing import TYPE_CHECKING

from controllers.portfolio_management.trading_state import TradingState

if TYPE_CHECKING:
    from hummingbot.client.hummingbot_application import HummingbotApplication


class TradingStateCommand:
    """Mixin for trading state CLI commands."""

    def resume_trading(self: "HummingbotApplication"):
        """Clear halt state and allow trading to resume.

        Usage: resume trading

        Checks if trading is currently halted and if so, clears the halt state.
        Shows confirmation with previous halt reason, halt timestamp, and
        resumed timestamp.

        If trading is not halted, shows a message indicating no action is needed.
        """
        state = TradingState.load()

        if not state.halted:
            self.notify("Trading is not halted - no action needed.")
            return

        # Store previous state info for display
        previous_reason = state.halt_reason
        previous_timestamp = state.halt_timestamp

        # Clear the halt state
        new_state = TradingState.clear_halt()

        # Display confirmation per CONTEXT.md format
        self.notify("")
        self.notify("=" * 50)
        self.notify("[TRADING RESUMED]")
        self.notify("=" * 50)
        self.notify(f"Previous halt reason: {previous_reason}")
        self.notify(f"Halted at: {previous_timestamp}")
        self.notify(f"Resumed at: {new_state.resumed_timestamp}")
        self.notify("")
        self.notify("Trading is now allowed. Monitor drawdown carefully.")

    def trading_state(self: "HummingbotApplication"):
        """Show current trading state (halted or trading).

        Usage: trading state

        Displays the current state:
        - If halted: Shows [HALTED] indicator with reason, timestamp, and
          instructions to resume
        - If trading: Shows [TRADING] indicator and last resumed timestamp
          (if available)
        """
        state = TradingState.load()

        self.notify("")
        if state.halted:
            self.notify("[HALTED] Trading is currently stopped.")
            self.notify(f"  Reason: {state.halt_reason}")
            self.notify(f"  Since: {state.halt_timestamp}")
            self.notify("")
            self.notify("To resume: run 'resume trading'")
        else:
            self.notify("[TRADING] Trading is currently allowed.")
            if state.resumed_timestamp:
                self.notify(f"  Last resumed: {state.resumed_timestamp}")
