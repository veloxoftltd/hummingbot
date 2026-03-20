"""
Validation package for strategy robustness testing.

Provides walk-forward validation, parameter sensitivity analysis,
parameter optimization, Monte Carlo stress testing, and per-pair timeframe
optimization to ensure strategies are not overfit to historical data and
can handle extreme conditions.
"""
from .monte_carlo import MonteCarloResult, MonteCarloSimulator
from .optimizer import OptimizationResult, TrialResult, WalkForwardOptimizer
from .report import ValidationReportGenerator
from .sensitivity import ParameterSensitivityAnalyzer, SensitivityResult
from .stress_tester import create_breakout_scenario, scale_volatility, simulate_crash, simulate_funding_spike
from .timeframe_optimizer import (
    PAIRS,
    TIMEFRAMES,
    PairOptimizationResult,
    TimeframeOptimizer,
    TimeframeResult,
    update_config_with_results,
    write_optimization_report,
)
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
    "MonteCarloSimulator",
    "MonteCarloResult",
    "simulate_crash",
    "scale_volatility",
    "simulate_funding_spike",
    "create_breakout_scenario",
    "TimeframeOptimizer",
    "TimeframeResult",
    "PairOptimizationResult",
    "TIMEFRAMES",
    "PAIRS",
    "write_optimization_report",
    "update_config_with_results",
]
