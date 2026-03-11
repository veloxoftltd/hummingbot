"""
Parameter sensitivity analysis for robustness testing (VAL-03).

Validates that strategy parameters are robust (not overfit) by testing
across grid values. A parameter is robust if 3+ adjacent values are
profitable, proving the strategy doesn't depend on exact parameter tuning.

User decisions (LOCKED):
- 5 values per parameter grid
- 3+ adjacent profitable values = robust
- Parameters: RSI pullback, ADX threshold, SL/TP ratios, MTF multipliers
- Trade cost: 0.1% per SIG-03
"""
from dataclasses import dataclass
from typing import List, Dict, Any, Optional
from decimal import Decimal


@dataclass
class SensitivityResult:
    """Result from parameter sensitivity analysis."""
    parameter_name: str
    grid_values: List[float]
    profit_factors: List[float]
    profitable_count: int
    adjacent_profitable: int
    robust: bool  # 3+ adjacent profitable values


class ParameterSensitivityAnalyzer:
    """Analyze parameter sensitivity for robustness.

    Tests each parameter across a grid of 5 values centered around the
    default value. A parameter is considered robust if 3 or more adjacent
    grid values result in profitable backtests (profit factor > 1.0).

    This prevents overfitting to exact parameter values - robust parameters
    work across a range of reasonable values, not just one magic number.
    """

    # Parameter grids - 5 values centered around defaults (Claude's discretion)
    PARAMETER_GRIDS: Dict[str, List[float]] = {
        "rsi_pullback_threshold": [40.0, 42.5, 45.0, 47.5, 50.0],
        "adx_trend_threshold": [22.0, 23.5, 25.0, 26.5, 28.0],
        "stop_loss": [0.015, 0.0175, 0.02, 0.0225, 0.025],  # Decimal values
        "take_profit": [0.03, 0.035, 0.04, 0.045, 0.05],    # Decimal values
        "mtf_full_multiplier": [0.8, 0.9, 1.0, 1.1, 1.2],
    }

    # Minimum adjacent profitable for robustness (per user decision)
    MIN_ADJACENT = 3

    def __init__(
        self,
        min_adjacent: int = 3,
        trade_cost: float = 0.001,  # 0.1% per SIG-03
        engine=None,  # Optional engine injection for testing
    ):
        """Initialize the sensitivity analyzer.

        Args:
            min_adjacent: Minimum consecutive profitable grid values for robustness.
            trade_cost: Transaction cost per trade (0.1% = 0.001).
            engine: Optional backtesting engine (for testing). If None, creates default.
        """
        self.min_adjacent = min_adjacent
        self.trade_cost = trade_cost
        if engine is not None:
            self.engine = engine
        else:
            # Import here to avoid circular imports
            from hummingbot.strategy_v2.backtesting.backtesting_engine_base import BacktestingEngineBase
            self.engine = BacktestingEngineBase()

    def get_grid(self, param_name: str) -> List[float]:
        """Get grid values for a parameter.

        Args:
            param_name: Name of the parameter to get grid for.

        Returns:
            List of 5 grid values centered around the default.

        Raises:
            ValueError: If parameter name is not recognized.
        """
        if param_name not in self.PARAMETER_GRIDS:
            raise ValueError(
                f"Unknown parameter: {param_name}. "
                f"Valid: {list(self.PARAMETER_GRIDS.keys())}"
            )
        return self.PARAMETER_GRIDS[param_name]

    def _count_max_adjacent(self, profitable: List[bool]) -> int:
        """Count maximum consecutive profitable values.

        Args:
            profitable: List of booleans indicating if each grid value was profitable.

        Returns:
            Maximum number of consecutive True values.
        """
        if not profitable:
            return 0
        max_count = 0
        current = 0
        for p in profitable:
            if p:
                current += 1
                max_count = max(max_count, current)
            else:
                current = 0
        return max_count

    def _is_profitable(self, pf: float) -> bool:
        """Check if profit factor indicates profitability.

        Args:
            pf: Profit factor value.

        Returns:
            True if profit factor > 1.0 (profitable).
        """
        return pf > 1.0

    async def analyze_parameter(
        self,
        base_config,  # ControllerConfigBase
        param_name: str,
        start: int,
        end: int,
    ) -> SensitivityResult:
        """Test single parameter across its grid values.

        Runs a backtest for each grid value, then analyzes the results
        to determine if the parameter is robust (3+ adjacent profitable).

        Args:
            base_config: Base controller configuration to clone and modify.
            param_name: Name of the parameter to test.
            start: Start timestamp for backtesting (Unix epoch).
            end: End timestamp for backtesting (Unix epoch).

        Returns:
            SensitivityResult with grid values, profit factors, and robustness flag.
        """
        grid = self.get_grid(param_name)
        profit_factors = []

        for value in grid:
            # Clone config and override parameter
            config_dict = base_config.model_dump()

            # Handle Decimal parameters
            if param_name in ("stop_loss", "take_profit"):
                config_dict[param_name] = Decimal(str(value))
            else:
                config_dict[param_name] = value

            # Reconstruct config with variation
            test_config = type(base_config)(**config_dict)

            result = await self.engine.run_backtesting(
                controller_config=test_config,
                start=start,
                end=end,
                backtesting_resolution="1m",
                trade_cost=self.trade_cost
            )
            profit_factors.append(result["results"].get("profit_factor", 0.0))

        # Analyze results
        profitable = [self._is_profitable(pf) for pf in profit_factors]
        adjacent = self._count_max_adjacent(profitable)

        return SensitivityResult(
            parameter_name=param_name,
            grid_values=grid,
            profit_factors=profit_factors,
            profitable_count=sum(profitable),
            adjacent_profitable=adjacent,
            robust=adjacent >= self.min_adjacent
        )

    async def analyze_all(
        self,
        base_config,
        start: int,
        end: int,
    ) -> List[SensitivityResult]:
        """Analyze all configured parameters.

        Args:
            base_config: Base controller configuration.
            start: Start timestamp for backtesting.
            end: End timestamp for backtesting.

        Returns:
            List of SensitivityResult, one per parameter.
        """
        results = []
        for param_name in self.PARAMETER_GRIDS.keys():
            result = await self.analyze_parameter(base_config, param_name, start, end)
            results.append(result)
        return results
