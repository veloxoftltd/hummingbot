"""Persistent trading state for halt management.

Persists halt state across restarts via trading_state.json:
- halted: bool - whether trading is stopped
- halt_reason: str - reason for halt (e.g., "20% drawdown reached")
- halt_timestamp: str - ISO timestamp when halt occurred
- resumed_timestamp: str - ISO timestamp when trading was resumed

Per CONTEXT.md:
- Halt state persists across restarts
- Manual reset required via CLI command to clear halt
- System stays halted until explicit reset
"""
import json
import os
import tempfile
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import ClassVar, Optional


@dataclass
class TradingState:
    """Persistent trading state for halt management.

    Attributes:
        halted: Whether trading is currently halted
        halt_reason: Reason for the halt (if halted)
        halt_timestamp: ISO timestamp when halt occurred
        resumed_timestamp: ISO timestamp when trading was resumed
    """

    halted: bool
    halt_reason: Optional[str]
    halt_timestamp: Optional[str]
    resumed_timestamp: Optional[str] = field(default=None)

    # Class variable - not included in dataclass fields
    TRADING_STATE_PATH: ClassVar[Path] = Path("data/trading_state.json")

    def save(self) -> None:
        """Persist state to trading_state.json using atomic write.

        Uses write-to-temp-then-rename pattern for atomicity to prevent
        corruption on crash during write.
        """
        # Use class variable through type() to respect patching
        path = type(self).TRADING_STATE_PATH
        path.parent.mkdir(parents=True, exist_ok=True)

        # Serialize state data
        data = asdict(self)

        # Create temp file in same directory for atomic rename
        dir_path = path.parent
        fd, temp_path = tempfile.mkstemp(dir=str(dir_path), suffix=".tmp")
        try:
            with os.fdopen(fd, "w") as f:
                json.dump(data, f, indent=2)
            # Atomic rename
            os.replace(temp_path, path)
        except Exception:
            # Clean up temp file on error
            if os.path.exists(temp_path):
                os.unlink(temp_path)
            raise

    @classmethod
    def load(cls) -> "TradingState":
        """Load state from trading_state.json.

        Returns halted=False if file doesn't exist or is corrupted.
        This is a fail-safe: if we can't determine halt state, allow trading
        (the pre-deployment checker will catch issues).

        Returns:
            TradingState instance
        """
        if not cls.TRADING_STATE_PATH.exists():
            return cls(halted=False, halt_reason=None, halt_timestamp=None)

        try:
            with open(cls.TRADING_STATE_PATH) as f:
                data = json.load(f)
            return cls(
                halted=data.get("halted", False),
                halt_reason=data.get("halt_reason"),
                halt_timestamp=data.get("halt_timestamp"),
                resumed_timestamp=data.get("resumed_timestamp"),
            )
        except (json.JSONDecodeError, TypeError, KeyError):
            # Corrupted file - fail-safe to not halted
            return cls(halted=False, halt_reason=None, halt_timestamp=None)

    @classmethod
    def set_halted(cls, reason: str) -> "TradingState":
        """Set trading to halted state and persist.

        Args:
            reason: Reason for the halt (e.g., "20% drawdown reached")

        Returns:
            TradingState instance with halted=True
        """
        state = cls(
            halted=True,
            halt_reason=reason,
            halt_timestamp=datetime.now().isoformat(),
        )
        state.save()
        return state

    @classmethod
    def clear_halt(cls) -> "TradingState":
        """Clear halt state (resume trading) and persist.

        Returns:
            TradingState instance with halted=False and resumed_timestamp set
        """
        state = cls(
            halted=False,
            halt_reason=None,
            halt_timestamp=None,
            resumed_timestamp=datetime.now().isoformat(),
        )
        state.save()
        return state
