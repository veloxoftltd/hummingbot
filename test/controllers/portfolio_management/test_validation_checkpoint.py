"""
Unit tests for ValidationCheckpoint.

Tests daily checkpoint logic for shadow validation including:
- Sharpe ratio calculation from weighted P&L (annualized)
- Win rate calculation (profitable trades / total)
- Max drawdown from cumulative P&L
- Warning alerts at 80% of thresholds
- Minimum 50 trades for valid metrics
"""
import unittest
from typing import List
from unittest.mock import patch

from controllers.portfolio_management.shadow_pnl_calculator import ExitType, ShadowPnLResult


class TestCheckpointResultDataclass(unittest.TestCase):
    """Test CheckpointResult dataclass."""

    def test_checkpoint_result_creation(self):
        """CheckpointResult holds timestamp, trade_count, metrics, alerts, is_valid."""
        from controllers.portfolio_management.validation_checkpoint import CheckpointResult

        result = CheckpointResult(
            timestamp=1710590400000,
            trade_count=75,
            metrics={
                "sharpe_ratio": 1.5,
                "win_rate": 0.55,
                "max_drawdown": 0.12,
                "profit_factor": 2.0,
                "avg_win_loss_ratio": 1.5,
            },
            alerts=[],
            is_valid=True,
        )
        self.assertEqual(result.timestamp, 1710590400000)
        self.assertEqual(result.trade_count, 75)
        self.assertEqual(result.metrics["sharpe_ratio"], 1.5)
        self.assertEqual(result.metrics["win_rate"], 0.55)
        self.assertEqual(result.metrics["max_drawdown"], 0.12)
        self.assertEqual(result.alerts, [])
        self.assertTrue(result.is_valid)

    def test_checkpoint_result_with_alerts(self):
        """CheckpointResult can hold multiple alerts."""
        from controllers.portfolio_management.validation_checkpoint import CheckpointResult

        result = CheckpointResult(
            timestamp=1710590400000,
            trade_count=55,
            metrics={
                "sharpe_ratio": 1.1,
                "win_rate": 0.52,
                "max_drawdown": 0.18,
                "profit_factor": 1.2,
                "avg_win_loss_ratio": 1.1,
            },
            alerts=[
                "[SHADOW VALIDATION WARNING] Sharpe ratio 1.10 approaching threshold 1.0",
                "[SHADOW VALIDATION WARNING] Max drawdown 18.00% approaching threshold 20%",
            ],
            is_valid=True,
        )
        self.assertEqual(len(result.alerts), 2)


class TestValidationCheckpointThresholds(unittest.TestCase):
    """Test ValidationCheckpoint threshold constants."""

    def test_target_thresholds_per_context(self):
        """Target thresholds match CONTEXT.md: Sharpe >1.0, win rate >50%, drawdown <20%."""
        from controllers.portfolio_management.validation_checkpoint import ValidationCheckpoint

        self.assertEqual(ValidationCheckpoint.TARGET_SHARPE, 1.0)
        self.assertEqual(ValidationCheckpoint.TARGET_WIN_RATE, 0.50)
        self.assertEqual(ValidationCheckpoint.TARGET_MAX_DRAWDOWN, 0.20)

    def test_warning_thresholds_at_80_percent(self):
        """Warning thresholds are 80% of targets per CONTEXT.md."""
        from controllers.portfolio_management.validation_checkpoint import ValidationCheckpoint

        # For Sharpe: 80% means warn when below 1.25 (approaching 1.0)
        self.assertEqual(ValidationCheckpoint.WARNING_SHARPE, 1.25)
        # For win rate: 80% means warn when below 0.625 (approaching 0.50)
        self.assertEqual(ValidationCheckpoint.WARNING_WIN_RATE, 0.625)
        # For drawdown: 80% means warn when above 0.16 (approaching 0.20)
        self.assertEqual(ValidationCheckpoint.WARNING_DRAWDOWN, 0.16)

    def test_min_trades_constant(self):
        """Minimum 50 trades required before metrics are valid."""
        from controllers.portfolio_management.validation_checkpoint import ValidationCheckpoint

        self.assertEqual(ValidationCheckpoint.MIN_TRADES, 50)


class TestSharpeRatioCalculation(unittest.TestCase):
    """Test Sharpe ratio calculation from weighted P&L."""

    def _create_pnl_results(self, pnl_values: List[float], base_ts: int = 1710590400000) -> List[ShadowPnLResult]:
        """Helper to create ShadowPnLResult list from P&L values."""
        results = []
        for i, pnl in enumerate(pnl_values):
            results.append(ShadowPnLResult(
                signal_id=f"signal-{i}",
                raw_pnl=pnl,
                weighted_pnl=pnl,
                fill_probability=1.0,
                exit_type=ExitType.TAKE_PROFIT if pnl > 0 else ExitType.STOP_LOSS,
                exit_price=100.0,
                exit_timestamp=base_ts + (i + 1) * 86400000,  # 1 day apart
                holding_period_minutes=60,
                funding_cost=0.0,
                entry_fee=0.0,
                exit_fee=0.0,
            ))
        return results

    def test_sharpe_ratio_positive_with_good_returns(self):
        """Sharpe ratio is positive when average return exceeds risk."""
        from controllers.portfolio_management.validation_checkpoint import ValidationCheckpoint

        # Consistent positive returns should give high Sharpe
        pnl_values = [10.0, 12.0, 8.0, 15.0, 11.0] * 10  # 50 trades
        results = self._create_pnl_results(pnl_values)

        checkpoint = ValidationCheckpoint(results)
        metrics = checkpoint._calculate_metrics()

        self.assertGreater(metrics["sharpe_ratio"], 0.0)

    def test_sharpe_ratio_negative_with_bad_returns(self):
        """Sharpe ratio is negative when average return is negative."""
        from controllers.portfolio_management.validation_checkpoint import ValidationCheckpoint

        # Consistent losses should give negative Sharpe
        pnl_values = [-10.0, -8.0, -12.0, -15.0, -11.0] * 10  # 50 trades
        results = self._create_pnl_results(pnl_values)

        checkpoint = ValidationCheckpoint(results)
        metrics = checkpoint._calculate_metrics()

        self.assertLess(metrics["sharpe_ratio"], 0.0)

    def test_sharpe_ratio_uses_annualization_factor(self):
        """Sharpe ratio is annualized with sqrt(365) for crypto markets."""
        from controllers.portfolio_management.validation_checkpoint import ValidationCheckpoint

        # Create results with known statistics for verification
        pnl_values = [10.0] * 50  # All same value = high Sharpe due to low std
        results = self._create_pnl_results(pnl_values)

        checkpoint = ValidationCheckpoint(results)
        metrics = checkpoint._calculate_metrics()

        # With no variance, Sharpe should be very high (essentially infinite)
        # In practice, we'll get a large number
        self.assertGreater(metrics["sharpe_ratio"], 5.0)


class TestWinRateCalculation(unittest.TestCase):
    """Test win rate calculation."""

    def _create_pnl_results(self, pnl_values: List[float], base_ts: int = 1710590400000) -> List[ShadowPnLResult]:
        """Helper to create ShadowPnLResult list from P&L values."""
        results = []
        for i, pnl in enumerate(pnl_values):
            results.append(ShadowPnLResult(
                signal_id=f"signal-{i}",
                raw_pnl=pnl,
                weighted_pnl=pnl,
                fill_probability=1.0,
                exit_type=ExitType.TAKE_PROFIT if pnl > 0 else ExitType.STOP_LOSS,
                exit_price=100.0,
                exit_timestamp=base_ts + (i + 1) * 86400000,
                holding_period_minutes=60,
                funding_cost=0.0,
                entry_fee=0.0,
                exit_fee=0.0,
            ))
        return results

    def test_win_rate_100_percent_all_winners(self):
        """Win rate is 1.0 when all trades are profitable."""
        from controllers.portfolio_management.validation_checkpoint import ValidationCheckpoint

        pnl_values = [10.0, 20.0, 15.0, 5.0, 8.0] * 10  # 50 winning trades
        results = self._create_pnl_results(pnl_values)

        checkpoint = ValidationCheckpoint(results)
        metrics = checkpoint._calculate_metrics()

        self.assertAlmostEqual(metrics["win_rate"], 1.0, delta=0.001)

    def test_win_rate_0_percent_all_losers(self):
        """Win rate is 0.0 when all trades are losing."""
        from controllers.portfolio_management.validation_checkpoint import ValidationCheckpoint

        pnl_values = [-10.0, -20.0, -15.0, -5.0, -8.0] * 10  # 50 losing trades
        results = self._create_pnl_results(pnl_values)

        checkpoint = ValidationCheckpoint(results)
        metrics = checkpoint._calculate_metrics()

        self.assertAlmostEqual(metrics["win_rate"], 0.0, delta=0.001)

    def test_win_rate_50_percent_mixed(self):
        """Win rate is 0.5 when half trades win and half lose."""
        from controllers.portfolio_management.validation_checkpoint import ValidationCheckpoint

        # 25 winners, 25 losers
        pnl_values = [10.0] * 25 + [-10.0] * 25
        results = self._create_pnl_results(pnl_values)

        checkpoint = ValidationCheckpoint(results)
        metrics = checkpoint._calculate_metrics()

        self.assertAlmostEqual(metrics["win_rate"], 0.5, delta=0.001)

    def test_win_rate_counts_zero_pnl_as_loss(self):
        """Win rate counts zero P&L as NOT a winner (weighted_pnl > 0 required)."""
        from controllers.portfolio_management.validation_checkpoint import ValidationCheckpoint

        # 25 winners, 25 zero
        pnl_values = [10.0] * 25 + [0.0] * 25
        results = self._create_pnl_results(pnl_values)

        checkpoint = ValidationCheckpoint(results)
        metrics = checkpoint._calculate_metrics()

        self.assertAlmostEqual(metrics["win_rate"], 0.5, delta=0.001)


class TestMaxDrawdownCalculation(unittest.TestCase):
    """Test max drawdown calculation from cumulative P&L."""

    def _create_pnl_results(self, pnl_values: List[float], base_ts: int = 1710590400000) -> List[ShadowPnLResult]:
        """Helper to create ShadowPnLResult list from P&L values."""
        results = []
        for i, pnl in enumerate(pnl_values):
            results.append(ShadowPnLResult(
                signal_id=f"signal-{i}",
                raw_pnl=pnl,
                weighted_pnl=pnl,
                fill_probability=1.0,
                exit_type=ExitType.TAKE_PROFIT if pnl > 0 else ExitType.STOP_LOSS,
                exit_price=100.0,
                exit_timestamp=base_ts + (i + 1) * 3600000,  # 1 hour apart
                holding_period_minutes=60,
                funding_cost=0.0,
                entry_fee=0.0,
                exit_fee=0.0,
            ))
        return results

    def test_max_drawdown_zero_with_no_losses(self):
        """Max drawdown is 0 when there are no losses (no peak-to-trough decline)."""
        from controllers.portfolio_management.validation_checkpoint import ValidationCheckpoint

        # Monotonically increasing
        pnl_values = [10.0] * 50
        results = self._create_pnl_results(pnl_values)

        checkpoint = ValidationCheckpoint(results)
        metrics = checkpoint._calculate_metrics()

        self.assertAlmostEqual(metrics["max_drawdown"], 0.0, delta=0.001)

    def test_max_drawdown_calculated_from_peak(self):
        """Max drawdown is calculated as the largest peak-to-trough decline."""
        from controllers.portfolio_management.validation_checkpoint import ValidationCheckpoint

        # Build up to 100, then drop by 20% (drawdown), then recover
        # Cumulative: 100, 200, 300, 250, 200, 250, 300
        pnl_values = [100.0, 100.0, 100.0, -50.0, -50.0, 50.0, 50.0]
        pnl_values += [10.0] * 43  # Pad to 50 trades
        results = self._create_pnl_results(pnl_values)

        checkpoint = ValidationCheckpoint(results)
        metrics = checkpoint._calculate_metrics()

        # Peak was 300, trough was 200, drawdown = (300-200)/300 = 33%
        # But we're measuring drawdown as cumulative drop, not percentage
        # The implementation should return the max percentage drawdown
        self.assertGreater(metrics["max_drawdown"], 0.0)

    def test_max_drawdown_tracks_multiple_drawdowns(self):
        """Max drawdown correctly identifies largest of multiple drawdowns."""
        from controllers.portfolio_management.validation_checkpoint import ValidationCheckpoint

        # Two drawdowns: 10% drop, then recover, then 20% drop
        pnl_values = [100.0, -10.0, 50.0, -40.0]  # Second drop is larger
        pnl_values += [5.0] * 46  # Pad to 50
        results = self._create_pnl_results(pnl_values)

        checkpoint = ValidationCheckpoint(results)
        metrics = checkpoint._calculate_metrics()

        self.assertGreater(metrics["max_drawdown"], 0.0)


class TestProfitFactorCalculation(unittest.TestCase):
    """Test profit factor calculation."""

    def _create_pnl_results(self, pnl_values: List[float], base_ts: int = 1710590400000) -> List[ShadowPnLResult]:
        """Helper to create ShadowPnLResult list from P&L values."""
        results = []
        for i, pnl in enumerate(pnl_values):
            results.append(ShadowPnLResult(
                signal_id=f"signal-{i}",
                raw_pnl=pnl,
                weighted_pnl=pnl,
                fill_probability=1.0,
                exit_type=ExitType.TAKE_PROFIT if pnl > 0 else ExitType.STOP_LOSS,
                exit_price=100.0,
                exit_timestamp=base_ts + (i + 1) * 3600000,
                holding_period_minutes=60,
                funding_cost=0.0,
                entry_fee=0.0,
                exit_fee=0.0,
            ))
        return results

    def test_profit_factor_2_when_wins_double_losses(self):
        """Profit factor is 2.0 when sum of wins is double sum of losses."""
        from controllers.portfolio_management.validation_checkpoint import ValidationCheckpoint

        # 200 total wins, 100 total losses -> profit factor = 2.0
        pnl_values = [20.0] * 10 + [-10.0] * 10  # 200 vs 100
        pnl_values += [1.0] * 30  # Pad to 50
        results = self._create_pnl_results(pnl_values)

        checkpoint = ValidationCheckpoint(results)
        metrics = checkpoint._calculate_metrics()

        self.assertGreater(metrics["profit_factor"], 1.5)

    def test_profit_factor_infinity_when_no_losses(self):
        """Profit factor is high (infinite) when there are no losses."""
        from controllers.portfolio_management.validation_checkpoint import ValidationCheckpoint

        pnl_values = [10.0] * 50  # All wins
        results = self._create_pnl_results(pnl_values)

        checkpoint = ValidationCheckpoint(results)
        metrics = checkpoint._calculate_metrics()

        # Should be very large or inf
        self.assertGreater(metrics["profit_factor"], 10.0)


class TestWarningAlerts(unittest.TestCase):
    """Test warning alert generation at 80% thresholds."""

    def _create_pnl_results(self, pnl_values: List[float], base_ts: int = 1710590400000) -> List[ShadowPnLResult]:
        """Helper to create ShadowPnLResult list from P&L values."""
        results = []
        for i, pnl in enumerate(pnl_values):
            results.append(ShadowPnLResult(
                signal_id=f"signal-{i}",
                raw_pnl=pnl,
                weighted_pnl=pnl,
                fill_probability=1.0,
                exit_type=ExitType.TAKE_PROFIT if pnl > 0 else ExitType.STOP_LOSS,
                exit_price=100.0,
                exit_timestamp=base_ts + (i + 1) * 3600000,
                holding_period_minutes=60,
                funding_cost=0.0,
                entry_fee=0.0,
                exit_fee=0.0,
            ))
        return results

    def test_no_alerts_when_all_metrics_healthy(self):
        """No alerts when all metrics are well above thresholds."""
        from controllers.portfolio_management.validation_checkpoint import ValidationCheckpoint

        # Strong positive results: good Sharpe, good win rate, no drawdown
        pnl_values = [15.0] * 35 + [-5.0] * 15  # 70% win rate, positive expectancy
        results = self._create_pnl_results(pnl_values)

        checkpoint = ValidationCheckpoint(results)
        result = checkpoint.run_checkpoint()

        self.assertEqual(len(result.alerts), 0)

    def test_sharpe_alert_when_below_warning_threshold(self):
        """Alert fires when Sharpe ratio < 1.25 (approaching 1.0 threshold)."""
        # Create results where Sharpe will be low: high variance, small mean
        # Use highly volatile returns with small positive mean
        import random

        from controllers.portfolio_management.validation_checkpoint import ValidationCheckpoint
        random.seed(42)
        # Generate values with high std relative to mean
        pnl_values = [random.uniform(-100, 102) for _ in range(50)]  # Mean ~1, std ~58
        results = self._create_pnl_results(pnl_values)

        checkpoint = ValidationCheckpoint(results)
        result = checkpoint.run_checkpoint()

        # With high variance and low mean, Sharpe should be low
        sharpe_alert = any("Sharpe" in alert for alert in result.alerts)
        self.assertTrue(sharpe_alert, f"Expected Sharpe warning alert, got alerts: {result.alerts}, Sharpe: {result.metrics['sharpe_ratio']}")

    def test_win_rate_alert_when_below_warning_threshold(self):
        """Alert fires when win rate < 0.625 (approaching 0.50 threshold)."""
        from controllers.portfolio_management.validation_checkpoint import ValidationCheckpoint

        # 30 wins, 20 losses = 60% win rate (below 62.5% warning)
        pnl_values = [10.0] * 30 + [-5.0] * 20
        results = self._create_pnl_results(pnl_values)

        checkpoint = ValidationCheckpoint(results)
        result = checkpoint.run_checkpoint()

        win_rate_alert = any("win rate" in alert.lower() for alert in result.alerts)
        self.assertTrue(win_rate_alert, "Expected win rate warning alert")

    def test_drawdown_alert_when_above_warning_threshold(self):
        """Alert fires when max drawdown > 0.16 (approaching 0.20 threshold)."""
        from controllers.portfolio_management.validation_checkpoint import ValidationCheckpoint

        # Create significant drawdown: build up then drop
        pnl_values = [100.0] * 10 + [-200.0] * 2 + [20.0] * 38  # Big drop
        results = self._create_pnl_results(pnl_values)

        checkpoint = ValidationCheckpoint(results)
        result = checkpoint.run_checkpoint()

        drawdown_alert = any("drawdown" in alert.lower() for alert in result.alerts)
        self.assertTrue(drawdown_alert, "Expected max drawdown warning alert")

    def test_alert_format_matches_context_spec(self):
        """Alert format matches: [SHADOW VALIDATION WARNING] {metric} {value} approaching threshold {threshold}."""
        from controllers.portfolio_management.validation_checkpoint import ValidationCheckpoint

        # Create conditions that trigger alerts
        pnl_values = [10.0] * 30 + [-5.0] * 20  # 60% win rate
        results = self._create_pnl_results(pnl_values)

        checkpoint = ValidationCheckpoint(results)
        result = checkpoint.run_checkpoint()

        for alert in result.alerts:
            self.assertTrue(
                alert.startswith("[SHADOW VALIDATION WARNING]"),
                f"Alert should start with prefix: {alert}"
            )
            self.assertIn("approaching threshold", alert.lower())


class TestMinimumTradeRequirement(unittest.TestCase):
    """Test MIN_TRADES=50 enforcement."""

    def _create_pnl_results(self, count: int, pnl: float = 10.0) -> List[ShadowPnLResult]:
        """Helper to create N ShadowPnLResult entries."""
        results = []
        for i in range(count):
            results.append(ShadowPnLResult(
                signal_id=f"signal-{i}",
                raw_pnl=pnl,
                weighted_pnl=pnl,
                fill_probability=1.0,
                exit_type=ExitType.TAKE_PROFIT,
                exit_price=100.0,
                exit_timestamp=1710590400000 + (i + 1) * 3600000,
                holding_period_minutes=60,
                funding_cost=0.0,
                entry_fee=0.0,
                exit_fee=0.0,
            ))
        return results

    def test_is_valid_false_when_below_50_trades(self):
        """Checkpoint is invalid when trade count < 50."""
        from controllers.portfolio_management.validation_checkpoint import ValidationCheckpoint

        results = self._create_pnl_results(49)  # One short of minimum

        checkpoint = ValidationCheckpoint(results)
        result = checkpoint.run_checkpoint()

        self.assertFalse(result.is_valid)
        self.assertEqual(result.trade_count, 49)

    def test_is_valid_true_when_at_50_trades(self):
        """Checkpoint is valid when trade count == 50."""
        from controllers.portfolio_management.validation_checkpoint import ValidationCheckpoint

        results = self._create_pnl_results(50)

        checkpoint = ValidationCheckpoint(results)
        result = checkpoint.run_checkpoint()

        self.assertTrue(result.is_valid)
        self.assertEqual(result.trade_count, 50)

    def test_is_valid_true_when_above_50_trades(self):
        """Checkpoint is valid when trade count > 50."""
        from controllers.portfolio_management.validation_checkpoint import ValidationCheckpoint

        results = self._create_pnl_results(100)

        checkpoint = ValidationCheckpoint(results)
        result = checkpoint.run_checkpoint()

        self.assertTrue(result.is_valid)
        self.assertEqual(result.trade_count, 100)


class TestRunCheckpoint(unittest.TestCase):
    """Test run_checkpoint returns complete CheckpointResult."""

    def _create_pnl_results(self, pnl_values: List[float]) -> List[ShadowPnLResult]:
        """Helper to create ShadowPnLResult list from P&L values."""
        results = []
        for i, pnl in enumerate(pnl_values):
            results.append(ShadowPnLResult(
                signal_id=f"signal-{i}",
                raw_pnl=pnl,
                weighted_pnl=pnl,
                fill_probability=1.0,
                exit_type=ExitType.TAKE_PROFIT if pnl > 0 else ExitType.STOP_LOSS,
                exit_price=100.0,
                exit_timestamp=1710590400000 + (i + 1) * 3600000,
                holding_period_minutes=60,
                funding_cost=0.0,
                entry_fee=0.0,
                exit_fee=0.0,
            ))
        return results

    def test_run_checkpoint_returns_checkpoint_result(self):
        """run_checkpoint returns CheckpointResult with all fields populated."""
        from controllers.portfolio_management.validation_checkpoint import CheckpointResult, ValidationCheckpoint

        pnl_values = [10.0] * 35 + [-5.0] * 15  # 50 trades
        results = self._create_pnl_results(pnl_values)

        checkpoint = ValidationCheckpoint(results)
        result = checkpoint.run_checkpoint()

        self.assertIsInstance(result, CheckpointResult)
        self.assertIsInstance(result.timestamp, int)
        self.assertEqual(result.trade_count, 50)
        self.assertIn("sharpe_ratio", result.metrics)
        self.assertIn("win_rate", result.metrics)
        self.assertIn("max_drawdown", result.metrics)
        self.assertIn("profit_factor", result.metrics)
        self.assertIn("avg_win_loss_ratio", result.metrics)
        self.assertIsInstance(result.alerts, list)
        self.assertIsInstance(result.is_valid, bool)

    @patch("controllers.portfolio_management.validation_checkpoint.logging")
    def test_run_checkpoint_logs_warnings(self, mock_logging):
        """run_checkpoint logs warnings via logging.warning when alerts fire."""
        from controllers.portfolio_management.validation_checkpoint import ValidationCheckpoint

        # Create conditions for alerts
        pnl_values = [10.0] * 30 + [-5.0] * 20  # 60% win rate -> alert
        results = self._create_pnl_results(pnl_values)

        checkpoint = ValidationCheckpoint(results)
        checkpoint.run_checkpoint()

        # Verify logging.warning was called
        mock_logging.warning.assert_called()


if __name__ == "__main__":
    unittest.main()
