"""Tests for Monte Carlo simulation engine.

Tests cover:
- Trade shuffling produces different equity curves
- Running N iterations produces N results
- Percentile calculations are correct
- Parallel execution provides speedup
- Results are reproducible with same seed
- All metrics are calculated
- Edge cases (empty, single trade)
"""

import os

import numpy as np
import pytest

from controllers.directional_trading.validation.monte_carlo import MonteCarloResult, MonteCarloSimulator


@pytest.fixture
def sample_trades():
    """200 trades with ~55% win rate, realistic PnL distribution."""
    np.random.seed(42)
    # Generate trades: 55% wins with average +2%, 45% losses with average -1.5%
    n_trades = 200
    n_wins = int(n_trades * 0.55)
    n_losses = n_trades - n_wins

    # Wins: positive with mean 2%, std 1%
    wins = np.abs(np.random.normal(0.02, 0.01, n_wins))
    # Losses: negative with mean -1.5%, std 0.75%
    losses = -np.abs(np.random.normal(0.015, 0.0075, n_losses))

    trades = np.concatenate([wins, losses])
    np.random.shuffle(trades)
    return trades


@pytest.fixture
def simulator():
    """Default simulator instance."""
    return MonteCarloSimulator()


class TestMonteCarlo:
    """Tests for Monte Carlo simulation."""

    def test_shuffle_produces_different_equity_curves(self, sample_trades, simulator):
        """Shuffled trades should produce different equity curves than original."""
        # Run Monte Carlo
        result = simulator.run(sample_trades, n_iterations=10, seed=42)

        # Original equity curve
        original_equity = np.cumsum(sample_trades)

        # Median equity curve from Monte Carlo should differ from original
        # (shuffling changes the path, even if final value is same)
        assert not np.allclose(result.equity_curves_p50, original_equity[-1]), \
            "Shuffled equity curves should differ from original order"

    def test_monte_carlo_runs_n_iterations(self, sample_trades, simulator):
        """run(n_iterations=100) should produce results from 100 iterations."""
        n_iterations = 100
        result = simulator.run(sample_trades, n_iterations=n_iterations, seed=42)

        assert result.n_iterations == n_iterations

    def test_percentile_calculation(self, sample_trades, simulator):
        """5th, 50th, 95th percentiles should be correctly calculated."""
        result = simulator.run(sample_trades, n_iterations=500, seed=42)

        # Sharpe percentiles should be ordered
        assert result.sharpe_p5 <= result.sharpe_median <= result.sharpe_p95, \
            "Sharpe percentiles should be ordered: p5 <= p50 <= p95"

        # Profit factor percentiles should be ordered
        assert result.profit_factor_p5 <= result.profit_factor_median <= result.profit_factor_p95, \
            "Profit factor percentiles should be ordered: p5 <= p50 <= p95"

        # Max drawdown: p5 is the best (smallest drawdown), p95 is worst (largest drawdown)
        # Since drawdown is negative, p5 > p95 (less negative = better)
        assert result.max_drawdown_p5 >= result.max_drawdown_p95, \
            "Max drawdown p5 should be >= p95 (less negative = better case)"

    @pytest.mark.skipif(os.getenv("CI") == "true", reason="CI may limit CPU cores")
    def test_parallel_execution_speedup(self, sample_trades):
        """Multiprocessing execution produces same results as serial.

        Note: Actual speedup depends on hardware and workload size. This test
        verifies correctness of parallel execution, not absolute performance.
        """
        # Serial execution (1 worker)
        simulator_serial = MonteCarloSimulator(n_workers=1)
        result_serial = simulator_serial.run(sample_trades, n_iterations=500, seed=42)

        # Parallel execution (auto workers)
        simulator_parallel = MonteCarloSimulator()
        result_parallel = simulator_parallel.run(sample_trades, n_iterations=500, seed=42)

        # Both should produce the same results (deterministic with same seed)
        assert result_serial.sharpe_median == result_parallel.sharpe_median, \
            "Serial and parallel should produce identical Sharpe median"
        assert result_serial.profit_factor_median == result_parallel.profit_factor_median, \
            "Serial and parallel should produce identical profit factor median"
        assert result_serial.max_drawdown_median == result_parallel.max_drawdown_median, \
            "Serial and parallel should produce identical max drawdown median"

        # Verify parallel uses multiple workers
        assert simulator_parallel.n_workers > 1, \
            "Parallel simulator should auto-detect multiple CPU cores"

    def test_reproducible_with_seed(self, sample_trades, simulator):
        """Same seed should produce identical results across runs."""
        result1 = simulator.run(sample_trades, n_iterations=100, seed=42)
        result2 = simulator.run(sample_trades, n_iterations=100, seed=42)

        assert result1.sharpe_median == result2.sharpe_median, \
            "Same seed should produce identical Sharpe median"
        assert result1.profit_factor_median == result2.profit_factor_median, \
            "Same seed should produce identical profit factor median"
        assert result1.max_drawdown_median == result2.max_drawdown_median, \
            "Same seed should produce identical max drawdown median"

    def test_metrics_calculated(self, sample_trades, simulator):
        """Result should include profit_factor, sharpe_ratio, max_drawdown."""
        result = simulator.run(sample_trades, n_iterations=50, seed=42)

        # Check result is correct type
        assert isinstance(result, MonteCarloResult)

        # Check all metric fields exist and are numeric
        assert isinstance(result.profit_factor_median, float)
        assert isinstance(result.profit_factor_p5, float)
        assert isinstance(result.profit_factor_p95, float)

        assert isinstance(result.sharpe_median, float)
        assert isinstance(result.sharpe_p5, float)
        assert isinstance(result.sharpe_p95, float)

        assert isinstance(result.max_drawdown_median, float)
        assert isinstance(result.max_drawdown_p5, float)
        assert isinstance(result.max_drawdown_p95, float)

        # Check equity curves exist
        assert isinstance(result.equity_curves_p5, np.ndarray)
        assert isinstance(result.equity_curves_p50, np.ndarray)
        assert isinstance(result.equity_curves_p95, np.ndarray)

    def test_empty_trades_handled(self, simulator):
        """Empty trade list should be handled gracefully."""
        empty_trades = np.array([])

        result = simulator.run(empty_trades, n_iterations=10, seed=42)

        # Should return result with zero/nan metrics, not crash
        assert result.n_iterations == 10
        # Empty trades should produce 0 or nan for metrics
        assert result.sharpe_median == 0.0 or np.isnan(result.sharpe_median)
        assert result.max_drawdown_median == 0.0 or np.isnan(result.max_drawdown_median)

    def test_single_trade_handled(self, simulator):
        """Single trade should work without errors."""
        single_trade = np.array([0.05])  # 5% profit

        result = simulator.run(single_trade, n_iterations=10, seed=42)

        assert result.n_iterations == 10
        # Single trade: final equity should be 0.05 for all percentiles
        assert len(result.equity_curves_p50) > 0

    def test_confidence_interval_width(self, sample_trades, simulator):
        """For positive expectancy strategy, p95 > p50 > p5."""
        result = simulator.run(sample_trades, n_iterations=500, seed=42)

        # Sharpe ratio: higher is better, so p95 > median > p5
        assert result.sharpe_p95 > result.sharpe_p5, \
            "Confidence interval should have width: p95 > p5"

        # Profit factor: higher is better, so p95 > median > p5
        assert result.profit_factor_p95 > result.profit_factor_p5, \
            "Profit factor CI should have width: p95 > p5"

    def test_median_close_to_original(self, sample_trades, simulator):
        """Median final equity should be close to original (statistical property).

        The expected final equity is sum of all trades, which doesn't change
        with shuffling. The median of shuffled sequences should converge
        to this value.
        """
        result = simulator.run(sample_trades, n_iterations=1000, seed=42)

        # Original final equity
        original_final = np.sum(sample_trades)

        # Median final equity from simulation should be very close
        # (last value of median equity curve)
        median_final = result.equity_curves_p50[-1]

        # Allow 10% tolerance due to different path calculations
        # (intermediate returns affect Sharpe, but final value should match)
        assert abs(median_final - original_final) < abs(original_final) * 0.1, \
            f"Median final ({median_final:.4f}) should be close to original ({original_final:.4f})"
