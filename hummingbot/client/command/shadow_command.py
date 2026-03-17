"""
Shadow mode CLI command for signal status display.

Per CONTEXT.md:
- 'shadow status' command showing recent signals count, win rate preview, last signal timestamp
- Full analysis done via pandas.read_sql in separate scripts
"""
from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

if TYPE_CHECKING:
    from hummingbot.client.hummingbot_application import HummingbotApplication


class ShadowCommand:
    """Mixin for shadow mode CLI commands."""

    def shadow_status(self: "HummingbotApplication"):
        """
        Display shadow mode signal status.

        Shows:
        - Total signals logged
        - Recent signals breakdown (long/short)
        - Last signal timestamp
        - Suggestion for full analysis
        """
        # Check if strategy is running
        if not hasattr(self, 'trading_core') or self.trading_core.strategy is None:
            self.notify("No strategy running.")
            return

        strategy = self.trading_core.strategy

        # Get shadow recorder from strategy (may be on controller or orchestrator)
        shadow_recorder = None

        # Try to find shadow_recorder in strategy's orchestrator
        if hasattr(strategy, '_executor_orchestrator'):
            orchestrator = strategy._executor_orchestrator
            if hasattr(orchestrator, '_shadow_recorder'):
                shadow_recorder = orchestrator._shadow_recorder

        # Or check controllers directly
        if shadow_recorder is None and hasattr(strategy, 'controllers'):
            for controller in strategy.controllers.values():
                if hasattr(controller, '_shadow_recorder'):
                    shadow_recorder = controller._shadow_recorder
                    break

        if shadow_recorder is None:
            self.notify("Shadow mode not available for current strategy.")
            self.notify("Tip: Enable deployment_mode='shadow' in PortfolioManagerConfig")
            return

        # Get controller ID for queries
        controller_id = None
        if hasattr(strategy, 'controllers'):
            controller_ids = list(strategy.controllers.keys())
            if controller_ids:
                controller_id = controller_ids[0]

        if controller_id is None:
            self.notify("No active controller found.")
            return

        # Get stats
        total_signals = shadow_recorder.get_signal_count(controller_id)
        recent_signals = shadow_recorder.get_recent_signals(controller_id, limit=10)

        # Calculate breakdown
        long_count = 0
        short_count = 0
        last_signal_time: Optional[int] = None

        if recent_signals:
            long_count = sum(1 for s in recent_signals if s.signal_type == 'long')
            short_count = len(recent_signals) - long_count
            last_signal_time = recent_signals[0].timestamp

        # Format output
        lines: List[str] = [
            "=" * 50,
            "[SHADOW MODE] Signal Status",
            "=" * 50,
            "",
            f"Total Signals Logged: {total_signals}",
            "",
            "Recent Signals (last 10):",
            f"  - Long:  {long_count}",
            f"  - Short: {short_count}",
            "",
        ]

        if last_signal_time:
            # Convert millisecond timestamp to datetime
            dt = datetime.fromtimestamp(last_signal_time / 1000)
            lines.append(f"Last Signal: {dt.strftime('%Y-%m-%d %H:%M:%S')}")
        else:
            lines.append("Last Signal: No signals yet")

        lines.extend([
            "",
            "-" * 50,
            "Full analysis: Use pandas.read_sql on ShadowSignals table",
            "Example: pd.read_sql('SELECT * FROM ShadowSignals', engine)",
        ])

        self.notify("\n".join(lines))
