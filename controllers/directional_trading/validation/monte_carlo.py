"""Monte Carlo simulation engine for trade sequence shuffling.

Validates strategy robustness by testing path dependency - if strategy success
depends on specific trade ordering, Monte Carlo reveals it.

Example:
    >>> from controllers.directional_trading.validation.monte_carlo import MonteCarloSimulator
    >>> import numpy as np
    >>> trades = np.random.randn(200) * 0.02
    >>> sim = MonteCarloSimulator()
    >>> result = sim.run(trades, n_iterations=5000, seed=42)
    >>> print(f"Sharpe: {result.sharpe_median:.2f} [{result.sharpe_p5:.2f} - {result.sharpe_p95:.2f}]")
"""

from dataclasses import dataclass
from multiprocessing import Pool, cpu_count
from typing import Optional, Tuple

import numpy as np
from numpy.random import default_rng


@dataclass
class MonteCarloResult:
    """Results from Monte Carlo simulation.

    Contains percentile statistics (5th, 50th, 95th) for:
    - profit_factor: gross profit / gross loss
    - sharpe: risk-adjusted returns (annualized)
    - max_drawdown: largest peak-to-trough decline

    Also includes equity curve percentiles for visualization.
    """

    n_iterations: int

    # Profit Factor percentiles
    profit_factor_median: float
    profit_factor_p5: float
    profit_factor_p95: float

    # Sharpe Ratio percentiles
    sharpe_median: float
    sharpe_p5: float
    sharpe_p95: float

    # Max Drawdown percentiles (negative values, smaller = worse)
    max_drawdown_median: float
    max_drawdown_p5: float  # Best case (least negative)
    max_drawdown_p95: float  # Worst case (most negative)

    # Equity curve percentiles (for visualization)
    equity_curves_p5: np.ndarray  # 5th percentile equity curve
    equity_curves_p50: np.ndarray  # Median equity curve
    equity_curves_p95: np.ndarray  # 95th percentile equity curve


def _monte_carlo_worker(args: Tuple[int, int, np.ndarray]) -> dict:
    """Single Monte Carlo iteration worker.

    Args:
        args: Tuple of (worker_id, root_seed, trades_array)

    Returns:
        Dict with shuffled equity curve metrics and final equity
    """
    worker_id, root_seed, trades = args

    # Handle empty trades
    if len(trades) == 0:
        return {
            "sharpe": 0.0,
            "max_drawdown": 0.0,
            "profit_factor": 0.0,
            "final_equity": 0.0,
            "equity_curve": np.array([0.0]),
        }

    # Handle single trade
    if len(trades) == 1:
        equity = trades[0]
        pf = np.inf if trades[0] > 0 else 0.0
        return {
            "sharpe": 0.0,  # Can't calculate sharpe with 1 trade
            "max_drawdown": min(0.0, equity),
            "profit_factor": pf,
            "final_equity": equity,
            "equity_curve": np.array([equity]),
        }

    # Create reproducible RNG for this worker using SeedSequence pattern
    rng = default_rng([worker_id, root_seed])

    # Shuffle trades
    shuffled_indices = rng.permutation(len(trades))
    shuffled_trades = trades[shuffled_indices]

    # Calculate equity curve (cumulative PnL)
    equity_curve = np.cumsum(shuffled_trades)

    # Calculate Sharpe ratio
    # Using trade returns directly (not equity curve returns)
    returns = shuffled_trades
    if np.std(returns) > 0:
        sharpe = np.mean(returns) / np.std(returns) * np.sqrt(252)
    else:
        sharpe = 0.0

    # Calculate max drawdown
    running_max = np.maximum.accumulate(equity_curve)
    drawdowns = equity_curve - running_max
    max_drawdown = float(np.min(drawdowns))

    # Calculate profit factor
    profits = shuffled_trades[shuffled_trades > 0]
    losses = shuffled_trades[shuffled_trades < 0]

    if len(losses) > 0 and np.sum(losses) != 0:
        profit_factor = float(np.sum(profits) / abs(np.sum(losses)))
    elif len(profits) > 0:
        profit_factor = np.inf
    else:
        profit_factor = 0.0

    return {
        "sharpe": float(sharpe),
        "max_drawdown": max_drawdown,
        "profit_factor": profit_factor,
        "final_equity": float(equity_curve[-1]),
        "equity_curve": equity_curve,
    }


class MonteCarloSimulator:
    """Monte Carlo simulation engine with parallel execution.

    Shuffles trade sequences to test path dependency and calculates
    confidence intervals (5th-95th percentile) for key metrics.

    Args:
        n_workers: Number of parallel workers. Default: auto-detect CPU cores.
    """

    def __init__(self, n_workers: Optional[int] = None):
        """Initialize simulator.

        Args:
            n_workers: Number of parallel workers. None = auto-detect.
        """
        self.n_workers = n_workers if n_workers is not None else cpu_count()

    def run(
        self,
        trades: np.ndarray,
        n_iterations: int = 5000,
        seed: int = 42,
    ) -> MonteCarloResult:
        """Run Monte Carlo simulation with trade shuffling.

        Args:
            trades: Array of trade PnL values (positive/negative floats)
            n_iterations: Number of shuffle iterations (default 5000)
            seed: Root random seed for reproducibility

        Returns:
            MonteCarloResult with percentile statistics
        """
        # Ensure trades is numpy array
        trades = np.asarray(trades, dtype=np.float64)

        # Handle empty trades
        if len(trades) == 0:
            empty_curve = np.array([0.0])
            return MonteCarloResult(
                n_iterations=n_iterations,
                profit_factor_median=0.0,
                profit_factor_p5=0.0,
                profit_factor_p95=0.0,
                sharpe_median=0.0,
                sharpe_p5=0.0,
                sharpe_p95=0.0,
                max_drawdown_median=0.0,
                max_drawdown_p5=0.0,
                max_drawdown_p95=0.0,
                equity_curves_p5=empty_curve,
                equity_curves_p50=empty_curve,
                equity_curves_p95=empty_curve,
            )

        # Prepare worker arguments
        args_list = [(i, seed, trades) for i in range(n_iterations)]

        # Run iterations in parallel
        if self.n_workers == 1:
            # Serial execution for testing/debugging
            results = [_monte_carlo_worker(args) for args in args_list]
        else:
            with Pool(self.n_workers) as pool:
                results = pool.map(_monte_carlo_worker, args_list)

        # Extract metrics
        sharpes = np.array([r["sharpe"] for r in results])
        max_dds = np.array([r["max_drawdown"] for r in results])
        profit_factors = np.array([r["profit_factor"] for r in results])

        # Handle inf values in profit factors for percentile calculation
        pf_finite = profit_factors[np.isfinite(profit_factors)]
        if len(pf_finite) > 0:
            pf_median = float(np.percentile(pf_finite, 50))
            pf_p5 = float(np.percentile(pf_finite, 5))
            pf_p95 = float(np.percentile(pf_finite, 95))
        else:
            pf_median = pf_p5 = pf_p95 = np.inf

        # Calculate equity curve percentiles
        # To save memory, we sample equity curves at regular intervals
        equity_curves = [r["equity_curve"] for r in results]

        # Find max length and pad shorter curves
        max_len = max(len(ec) for ec in equity_curves)
        padded_curves = np.zeros((n_iterations, max_len))
        for i, ec in enumerate(equity_curves):
            padded_curves[i, : len(ec)] = ec
            if len(ec) < max_len:
                # Extend with final value
                padded_curves[i, len(ec):] = ec[-1]

        # Calculate percentiles at each time step
        equity_p5 = np.percentile(padded_curves, 5, axis=0)
        equity_p50 = np.percentile(padded_curves, 50, axis=0)
        equity_p95 = np.percentile(padded_curves, 95, axis=0)

        return MonteCarloResult(
            n_iterations=n_iterations,
            profit_factor_median=pf_median,
            profit_factor_p5=pf_p5,
            profit_factor_p95=pf_p95,
            sharpe_median=float(np.percentile(sharpes, 50)),
            sharpe_p5=float(np.percentile(sharpes, 5)),
            sharpe_p95=float(np.percentile(sharpes, 95)),
            max_drawdown_median=float(np.percentile(max_dds, 50)),
            max_drawdown_p5=float(np.percentile(max_dds, 95)),  # 95th percentile = best case (less negative)
            max_drawdown_p95=float(np.percentile(max_dds, 5)),  # 5th percentile = worst case (most negative)
            equity_curves_p5=equity_p5,
            equity_curves_p50=equity_p50,
            equity_curves_p95=equity_p95,
        )
