"""
Validation package for strategy robustness testing.

Provides walk-forward validation, parameter sensitivity analysis,
and parameter optimization to ensure strategies are not overfit to historical data.
"""
from .optimizer import OptimizationResult, TrialResult, WalkForwardOptimizer
from .report import ValidationReportGenerator
from .sensitivity import ParameterSensitivityAnalyzer, SensitivityResult
from .walk_forward import WalkForwardResult, WalkForwardValidator, WindowResult

__all__ = [
    "WalkForwardValidator",
    "WindowResult",
    "WalkForwardResult",
    "ParameterSensitivityAnalyzer",
    "SensitivityResult",
    "WalkForwardOptimizer",
    "OptimizationResult",
    "TrialResult",
    "ValidationReportGenerator",
]
