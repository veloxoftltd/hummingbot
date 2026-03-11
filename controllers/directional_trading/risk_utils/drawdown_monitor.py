"""Drawdown monitoring and trading halt system.

Tracks portfolio drawdown and enforces trading limits based on user-defined
thresholds. Per user decisions:
- 10% drawdown: WARNING (alert only)
- 20% drawdown: HALTED (block new trades)
- Resume at <= 10% drawdown
- Binary stop/go (no intermediate position reduction)
"""
from decimal import Decimal
from enum import Enum
from typing import Optional


class DrawdownState(Enum):
    """States for drawdown monitor state machine."""

    TRADING = "trading"  # Normal operation, new trades allowed
    WARNING = "warning"  # Alert threshold crossed, trading continues
    HALTED = "halted"  # Halt threshold crossed, no new trades


class DrawdownMonitor:
    """Track portfolio drawdown and enforce trading limits.

    Per user decisions:
    - 10% drawdown: WARNING (alert only)
    - 20% drawdown: HALTED (block new trades)
    - Resume at <= 10% drawdown
    - Binary stop/go (no intermediate position reduction)

    Usage:
        monitor = DrawdownMonitor(initial_equity=Decimal("10000"))
        state = monitor.update(current_equity)
        if state == DrawdownState.HALTED:
            # Block new trades
            return []
    """

    def __init__(
        self,
        alert_threshold: float = 0.10,
        halt_threshold: float = 0.20,
        resume_threshold: float = 0.10,
        initial_equity: Optional[Decimal] = None,
    ):
        """Initialize drawdown monitor.

        Args:
            alert_threshold: Drawdown percentage to trigger WARNING (default 10%)
            halt_threshold: Drawdown percentage to trigger HALTED (default 20%)
            resume_threshold: Drawdown percentage to resume trading (default 10%)
            initial_equity: Starting portfolio equity (optional)
        """
        self.alert_threshold = Decimal(str(alert_threshold))
        self.halt_threshold = Decimal(str(halt_threshold))
        self.resume_threshold = Decimal(str(resume_threshold))
        self.peak_equity: Decimal = initial_equity if initial_equity is not None else Decimal("0")
        self._current_equity: Decimal = self.peak_equity
        self.state = DrawdownState.TRADING

    def update(self, current_equity: Decimal) -> DrawdownState:
        """Update with current equity and return new state.

        Args:
            current_equity: Current portfolio equity value

        Returns:
            Current DrawdownState after update
        """
        self._current_equity = Decimal(str(current_equity))

        # Update peak if new high
        if self._current_equity > self.peak_equity:
            self.peak_equity = self._current_equity

        # Calculate drawdown
        drawdown = self.drawdown_pct

        # State transitions (binary: TRADING/WARNING or HALTED)
        if self.state == DrawdownState.HALTED:
            # Only resume if drawdown recovers to resume_threshold
            if drawdown <= self.resume_threshold:
                self.state = DrawdownState.TRADING
        else:
            # From TRADING or WARNING
            if drawdown >= self.halt_threshold:
                self.state = DrawdownState.HALTED
            elif drawdown >= self.alert_threshold:
                self.state = DrawdownState.WARNING
            else:
                self.state = DrawdownState.TRADING

        return self.state

    @property
    def drawdown_pct(self) -> Decimal:
        """Current drawdown as decimal (0.10 = 10%).

        Returns:
            Drawdown percentage as Decimal (0 if peak is zero)
        """
        if self.peak_equity <= 0:
            return Decimal("0")
        return (self.peak_equity - self._current_equity) / self.peak_equity

    @property
    def is_trading_allowed(self) -> bool:
        """Check if new positions can be opened.

        Returns:
            True if state is not HALTED
        """
        return self.state != DrawdownState.HALTED
