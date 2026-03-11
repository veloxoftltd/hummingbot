"""
Validation package for strategy robustness testing.

Provides walk-forward validation to ensure strategies are not overfit
to historical data.
"""
from .walk_forward import (
    WalkForwardValidator,
    WindowResult,
    WalkForwardResult,
)

__all__ = [
    "WalkForwardValidator",
    "WindowResult",
    "WalkForwardResult",
]
