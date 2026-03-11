"""
Validation package for strategy robustness testing.

Provides walk-forward validation and parameter sensitivity analysis
to ensure strategies are not overfit to historical data.
"""
from .walk_forward import (
    WalkForwardValidator,
    WindowResult,
    WalkForwardResult,
)
from .sensitivity import (
    ParameterSensitivityAnalyzer,
    SensitivityResult,
)

__all__ = [
    "WalkForwardValidator",
    "WindowResult",
    "WalkForwardResult",
    "ParameterSensitivityAnalyzer",
    "SensitivityResult",
]
