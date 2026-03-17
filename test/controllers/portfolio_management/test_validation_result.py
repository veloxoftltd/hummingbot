"""
Unit tests for ValidationResult.

Tests final validation result with JSON output and recommendations:
- PASS/FAIL/INSUFFICIENT_DATA status determination
- Threshold comparison for each metric
- Actionable recommendations for failed metrics
- JSON serialization for deployment gating
- Backtest comparison with degradation percentage
"""
import json
import tempfile
import unittest
from pathlib import Path


class TestThresholdComparisonDataclass(unittest.TestCase):
    """Test ThresholdComparison dataclass."""

    def test_threshold_comparison_creation(self):
        """ThresholdComparison holds target, actual, and passed status."""
        from controllers.portfolio_management.validation_result import ThresholdComparison

        comparison = ThresholdComparison(
            target=1.0,
            actual=1.5,
            passed=True,
        )
        self.assertEqual(comparison.target, 1.0)
        self.assertEqual(comparison.actual, 1.5)
        self.assertTrue(comparison.passed)

    def test_threshold_comparison_failed(self):
        """ThresholdComparison can represent a failed threshold."""
        from controllers.portfolio_management.validation_result import ThresholdComparison

        comparison = ThresholdComparison(
            target=0.50,
            actual=0.45,
            passed=False,
        )
        self.assertFalse(comparison.passed)


class TestValidationResultDataclass(unittest.TestCase):
    """Test ValidationResult dataclass."""

    def test_validation_result_creation(self):
        """ValidationResult holds all required fields."""
        from controllers.portfolio_management.validation_result import ThresholdComparison, ValidationResult

        result = ValidationResult(
            status="PASS",
            timestamp=1710590400000,
            validation_period_days=14,
            trade_count=75,
            metrics={
                "sharpe_ratio": 1.5,
                "win_rate": 0.55,
                "max_drawdown": 0.12,
                "profit_factor": 2.0,
                "avg_win_loss_ratio": 1.5,
            },
            thresholds={
                "sharpe_ratio": ThresholdComparison(target=1.0, actual=1.5, passed=True),
                "win_rate": ThresholdComparison(target=0.50, actual=0.55, passed=True),
                "max_drawdown": ThresholdComparison(target=0.20, actual=0.12, passed=True),
            },
            recommendations=[],
            backtest_comparison=None,
        )
        self.assertEqual(result.status, "PASS")
        self.assertEqual(result.timestamp, 1710590400000)
        self.assertEqual(result.validation_period_days, 14)
        self.assertEqual(result.trade_count, 75)
        self.assertEqual(len(result.metrics), 5)
        self.assertEqual(len(result.thresholds), 3)
        self.assertEqual(result.recommendations, [])
        self.assertIsNone(result.backtest_comparison)


class TestStatusDetermination(unittest.TestCase):
    """Test PASS/FAIL/INSUFFICIENT_DATA status determination."""

    def _create_checkpoint_result(self, metrics, trade_count=75, is_valid=True):
        """Helper to create CheckpointResult."""
        from controllers.portfolio_management.validation_checkpoint import CheckpointResult

        return CheckpointResult(
            timestamp=1710590400000,
            trade_count=trade_count,
            metrics=metrics,
            alerts=[],
            is_valid=is_valid,
        )

    def test_status_pass_when_all_thresholds_met(self):
        """Status is PASS when Sharpe >= 1.0 AND win_rate >= 0.50 AND drawdown <= 0.20."""
        from controllers.portfolio_management.validation_result import ValidationResult

        checkpoint = self._create_checkpoint_result({
            "sharpe_ratio": 1.5,
            "win_rate": 0.55,
            "max_drawdown": 0.12,
            "profit_factor": 2.0,
            "avg_win_loss_ratio": 1.5,
        })

        result = ValidationResult.from_checkpoint(checkpoint)

        self.assertEqual(result.status, "PASS")

    def test_status_fail_when_sharpe_below_threshold(self):
        """Status is FAIL when Sharpe < 1.0."""
        from controllers.portfolio_management.validation_result import ValidationResult

        checkpoint = self._create_checkpoint_result({
            "sharpe_ratio": 0.8,  # Below 1.0
            "win_rate": 0.55,
            "max_drawdown": 0.12,
            "profit_factor": 2.0,
            "avg_win_loss_ratio": 1.5,
        })

        result = ValidationResult.from_checkpoint(checkpoint)

        self.assertEqual(result.status, "FAIL")

    def test_status_fail_when_win_rate_below_threshold(self):
        """Status is FAIL when win_rate < 0.50."""
        from controllers.portfolio_management.validation_result import ValidationResult

        checkpoint = self._create_checkpoint_result({
            "sharpe_ratio": 1.5,
            "win_rate": 0.45,  # Below 0.50
            "max_drawdown": 0.12,
            "profit_factor": 2.0,
            "avg_win_loss_ratio": 1.5,
        })

        result = ValidationResult.from_checkpoint(checkpoint)

        self.assertEqual(result.status, "FAIL")

    def test_status_fail_when_drawdown_above_threshold(self):
        """Status is FAIL when max_drawdown > 0.20."""
        from controllers.portfolio_management.validation_result import ValidationResult

        checkpoint = self._create_checkpoint_result({
            "sharpe_ratio": 1.5,
            "win_rate": 0.55,
            "max_drawdown": 0.25,  # Above 0.20
            "profit_factor": 2.0,
            "avg_win_loss_ratio": 1.5,
        })

        result = ValidationResult.from_checkpoint(checkpoint)

        self.assertEqual(result.status, "FAIL")

    def test_status_insufficient_data_when_trade_count_below_50(self):
        """Status is INSUFFICIENT_DATA when trade_count < 50."""
        from controllers.portfolio_management.validation_result import ValidationResult

        checkpoint = self._create_checkpoint_result(
            metrics={
                "sharpe_ratio": 1.5,
                "win_rate": 0.55,
                "max_drawdown": 0.12,
                "profit_factor": 2.0,
                "avg_win_loss_ratio": 1.5,
            },
            trade_count=45,
            is_valid=False,
        )

        result = ValidationResult.from_checkpoint(checkpoint)

        self.assertEqual(result.status, "INSUFFICIENT_DATA")

    def test_status_insufficient_data_takes_priority_over_fail(self):
        """INSUFFICIENT_DATA status takes priority even when thresholds are not met."""
        from controllers.portfolio_management.validation_result import ValidationResult

        checkpoint = self._create_checkpoint_result(
            metrics={
                "sharpe_ratio": 0.5,  # Would fail
                "win_rate": 0.40,     # Would fail
                "max_drawdown": 0.30,  # Would fail
                "profit_factor": 0.5,
                "avg_win_loss_ratio": 0.5,
            },
            trade_count=30,
            is_valid=False,
        )

        result = ValidationResult.from_checkpoint(checkpoint)

        self.assertEqual(result.status, "INSUFFICIENT_DATA")


class TestThresholdComparisons(unittest.TestCase):
    """Test threshold comparison generation."""

    def _create_checkpoint_result(self, metrics, trade_count=75, is_valid=True):
        """Helper to create CheckpointResult."""
        from controllers.portfolio_management.validation_checkpoint import CheckpointResult

        return CheckpointResult(
            timestamp=1710590400000,
            trade_count=trade_count,
            metrics=metrics,
            alerts=[],
            is_valid=is_valid,
        )

    def test_thresholds_contain_target_actual_passed(self):
        """Thresholds dict contains target, actual, and passed for each metric."""
        from controllers.portfolio_management.validation_result import ValidationResult

        checkpoint = self._create_checkpoint_result({
            "sharpe_ratio": 1.5,
            "win_rate": 0.55,
            "max_drawdown": 0.12,
            "profit_factor": 2.0,
            "avg_win_loss_ratio": 1.5,
        })

        result = ValidationResult.from_checkpoint(checkpoint)

        self.assertIn("sharpe_ratio", result.thresholds)
        self.assertIn("win_rate", result.thresholds)
        self.assertIn("max_drawdown", result.thresholds)

        # Check structure
        sharpe_threshold = result.thresholds["sharpe_ratio"]
        self.assertEqual(sharpe_threshold.target, 1.0)
        self.assertEqual(sharpe_threshold.actual, 1.5)
        self.assertTrue(sharpe_threshold.passed)

    def test_threshold_passed_status_correct(self):
        """Threshold passed status is correctly determined for each metric."""
        from controllers.portfolio_management.validation_result import ValidationResult

        checkpoint = self._create_checkpoint_result({
            "sharpe_ratio": 0.8,   # Fail: < 1.0
            "win_rate": 0.55,      # Pass: >= 0.50
            "max_drawdown": 0.25,  # Fail: > 0.20
            "profit_factor": 2.0,
            "avg_win_loss_ratio": 1.5,
        })

        result = ValidationResult.from_checkpoint(checkpoint)

        self.assertFalse(result.thresholds["sharpe_ratio"].passed)
        self.assertTrue(result.thresholds["win_rate"].passed)
        self.assertFalse(result.thresholds["max_drawdown"].passed)


class TestRecommendations(unittest.TestCase):
    """Test recommendation generation for failed metrics."""

    def _create_checkpoint_result(self, metrics, trade_count=75, is_valid=True):
        """Helper to create CheckpointResult."""
        from controllers.portfolio_management.validation_checkpoint import CheckpointResult

        return CheckpointResult(
            timestamp=1710590400000,
            trade_count=trade_count,
            metrics=metrics,
            alerts=[],
            is_valid=is_valid,
        )

    def test_no_recommendations_when_all_pass(self):
        """No recommendations when all thresholds are met."""
        from controllers.portfolio_management.validation_result import ValidationResult

        checkpoint = self._create_checkpoint_result({
            "sharpe_ratio": 1.5,
            "win_rate": 0.55,
            "max_drawdown": 0.12,
            "profit_factor": 2.0,
            "avg_win_loss_ratio": 1.5,
        })

        result = ValidationResult.from_checkpoint(checkpoint)

        self.assertEqual(result.recommendations, [])

    def test_sharpe_recommendation_when_below_threshold(self):
        """Recommendation for Sharpe includes specific advice."""
        from controllers.portfolio_management.validation_result import ValidationResult

        checkpoint = self._create_checkpoint_result({
            "sharpe_ratio": 0.75,
            "win_rate": 0.55,
            "max_drawdown": 0.12,
            "profit_factor": 2.0,
            "avg_win_loss_ratio": 1.5,
        })

        result = ValidationResult.from_checkpoint(checkpoint)

        sharpe_rec = [r for r in result.recommendations if "Sharpe" in r]
        self.assertEqual(len(sharpe_rec), 1)
        self.assertIn("0.75", sharpe_rec[0])
        self.assertIn("1.0", sharpe_rec[0])
        self.assertIn("reduce position sizes", sharpe_rec[0].lower())

    def test_win_rate_recommendation_when_below_threshold(self):
        """Recommendation for win rate includes specific advice."""
        from controllers.portfolio_management.validation_result import ValidationResult

        checkpoint = self._create_checkpoint_result({
            "sharpe_ratio": 1.5,
            "win_rate": 0.45,
            "max_drawdown": 0.12,
            "profit_factor": 2.0,
            "avg_win_loss_ratio": 1.5,
        })

        result = ValidationResult.from_checkpoint(checkpoint)

        win_rate_rec = [r for r in result.recommendations if "Win rate" in r]
        self.assertEqual(len(win_rate_rec), 1)
        self.assertIn("45", win_rate_rec[0])
        self.assertIn("50%", win_rate_rec[0])
        self.assertIn("entry filters", win_rate_rec[0].lower())

    def test_drawdown_recommendation_when_above_threshold(self):
        """Recommendation for drawdown includes specific advice."""
        from controllers.portfolio_management.validation_result import ValidationResult

        checkpoint = self._create_checkpoint_result({
            "sharpe_ratio": 1.5,
            "win_rate": 0.55,
            "max_drawdown": 0.25,
            "profit_factor": 2.0,
            "avg_win_loss_ratio": 1.5,
        })

        result = ValidationResult.from_checkpoint(checkpoint)

        dd_rec = [r for r in result.recommendations if "drawdown" in r.lower()]
        self.assertEqual(len(dd_rec), 1)
        self.assertIn("25", dd_rec[0])
        self.assertIn("20%", dd_rec[0])
        self.assertIn("position sizing", dd_rec[0].lower())

    def test_multiple_recommendations_for_multiple_failures(self):
        """Multiple recommendations when multiple thresholds fail."""
        from controllers.portfolio_management.validation_result import ValidationResult

        checkpoint = self._create_checkpoint_result({
            "sharpe_ratio": 0.5,
            "win_rate": 0.40,
            "max_drawdown": 0.30,
            "profit_factor": 0.8,
            "avg_win_loss_ratio": 0.8,
        })

        result = ValidationResult.from_checkpoint(checkpoint)

        # Should have 3 recommendations (one for each failed metric)
        self.assertEqual(len(result.recommendations), 3)


class TestJSONOutput(unittest.TestCase):
    """Test JSON serialization."""

    def _create_checkpoint_result(self, metrics, trade_count=75, is_valid=True):
        """Helper to create CheckpointResult."""
        from controllers.portfolio_management.validation_checkpoint import CheckpointResult

        return CheckpointResult(
            timestamp=1710590400000,
            trade_count=trade_count,
            metrics=metrics,
            alerts=[],
            is_valid=is_valid,
        )

    def test_to_json_produces_valid_json(self):
        """to_json produces valid JSON string."""
        from controllers.portfolio_management.validation_result import ValidationResult

        checkpoint = self._create_checkpoint_result({
            "sharpe_ratio": 1.5,
            "win_rate": 0.55,
            "max_drawdown": 0.12,
            "profit_factor": 2.0,
            "avg_win_loss_ratio": 1.5,
        })

        result = ValidationResult.from_checkpoint(checkpoint)
        json_str = result.to_json()

        # Should be valid JSON
        parsed = json.loads(json_str)
        self.assertIsInstance(parsed, dict)

    def test_to_json_contains_all_required_fields(self):
        """to_json output contains all required fields."""
        from controllers.portfolio_management.validation_result import ValidationResult

        checkpoint = self._create_checkpoint_result({
            "sharpe_ratio": 1.5,
            "win_rate": 0.55,
            "max_drawdown": 0.12,
            "profit_factor": 2.0,
            "avg_win_loss_ratio": 1.5,
        })

        result = ValidationResult.from_checkpoint(checkpoint)
        parsed = json.loads(result.to_json())

        self.assertIn("status", parsed)
        self.assertIn("timestamp", parsed)
        self.assertIn("validation_period_days", parsed)
        self.assertIn("trade_count", parsed)
        self.assertIn("metrics", parsed)
        self.assertIn("thresholds", parsed)
        self.assertIn("recommendations", parsed)

    def test_to_json_status_value_correct(self):
        """to_json status field has correct value."""
        from controllers.portfolio_management.validation_result import ValidationResult

        checkpoint = self._create_checkpoint_result({
            "sharpe_ratio": 1.5,
            "win_rate": 0.55,
            "max_drawdown": 0.12,
            "profit_factor": 2.0,
            "avg_win_loss_ratio": 1.5,
        })

        result = ValidationResult.from_checkpoint(checkpoint)
        parsed = json.loads(result.to_json())

        self.assertEqual(parsed["status"], "PASS")

    def test_save_writes_to_file(self):
        """save() writes JSON to specified path."""
        from controllers.portfolio_management.validation_result import ValidationResult

        checkpoint = self._create_checkpoint_result({
            "sharpe_ratio": 1.5,
            "win_rate": 0.55,
            "max_drawdown": 0.12,
            "profit_factor": 2.0,
            "avg_win_loss_ratio": 1.5,
        })

        result = ValidationResult.from_checkpoint(checkpoint)

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "validation_result.json"
            saved_path = result.save(output_path)

            self.assertTrue(saved_path.exists())

            # Read and parse the file
            content = saved_path.read_text()
            parsed = json.loads(content)
            self.assertEqual(parsed["status"], "PASS")


class TestBacktestComparison(unittest.TestCase):
    """Test backtest comparison with degradation percentage."""

    def _create_checkpoint_result(self, metrics, trade_count=75, is_valid=True):
        """Helper to create CheckpointResult."""
        from controllers.portfolio_management.validation_checkpoint import CheckpointResult

        return CheckpointResult(
            timestamp=1710590400000,
            trade_count=trade_count,
            metrics=metrics,
            alerts=[],
            is_valid=is_valid,
        )

    def test_backtest_comparison_none_when_not_provided(self):
        """backtest_comparison is None when backtest_metrics not provided."""
        from controllers.portfolio_management.validation_result import ValidationResult

        checkpoint = self._create_checkpoint_result({
            "sharpe_ratio": 1.5,
            "win_rate": 0.55,
            "max_drawdown": 0.12,
            "profit_factor": 2.0,
            "avg_win_loss_ratio": 1.5,
        })

        result = ValidationResult.from_checkpoint(checkpoint)

        self.assertIsNone(result.backtest_comparison)

    def test_backtest_comparison_contains_degradation_pct(self):
        """backtest_comparison includes degradation percentage for each metric."""
        from controllers.portfolio_management.validation_result import ValidationResult

        checkpoint = self._create_checkpoint_result({
            "sharpe_ratio": 1.25,
            "win_rate": 0.55,
            "max_drawdown": 0.12,
            "profit_factor": 2.0,
            "avg_win_loss_ratio": 1.5,
        })

        backtest_metrics = {
            "sharpe_ratio": 1.5,
            "win_rate": 0.60,
            "max_drawdown": 0.10,
        }

        result = ValidationResult.from_checkpoint(
            checkpoint,
            backtest_metrics=backtest_metrics,
        )

        self.assertIsNotNone(result.backtest_comparison)
        self.assertIn("sharpe_ratio", result.backtest_comparison)

        sharpe_comparison = result.backtest_comparison["sharpe_ratio"]
        self.assertIn("backtest", sharpe_comparison)
        self.assertIn("shadow", sharpe_comparison)
        self.assertIn("degradation_pct", sharpe_comparison)

        # Degradation = (backtest - shadow) / backtest = (1.5 - 1.25) / 1.5 = 16.67%
        expected_degradation = (1.5 - 1.25) / 1.5 * 100
        self.assertAlmostEqual(
            sharpe_comparison["degradation_pct"],
            expected_degradation,
            delta=0.1,
        )

    def test_backtest_comparison_in_json(self):
        """backtest_comparison is included in JSON output."""
        from controllers.portfolio_management.validation_result import ValidationResult

        checkpoint = self._create_checkpoint_result({
            "sharpe_ratio": 1.25,
            "win_rate": 0.55,
            "max_drawdown": 0.12,
            "profit_factor": 2.0,
            "avg_win_loss_ratio": 1.5,
        })

        backtest_metrics = {
            "sharpe_ratio": 1.5,
            "win_rate": 0.60,
            "max_drawdown": 0.10,
        }

        result = ValidationResult.from_checkpoint(
            checkpoint,
            backtest_metrics=backtest_metrics,
        )

        parsed = json.loads(result.to_json())

        self.assertIn("backtest_comparison", parsed)
        self.assertIsNotNone(parsed["backtest_comparison"])


class TestFromCheckpointFactory(unittest.TestCase):
    """Test from_checkpoint factory method."""

    def _create_checkpoint_result(self, metrics, trade_count=75, is_valid=True):
        """Helper to create CheckpointResult."""
        from controllers.portfolio_management.validation_checkpoint import CheckpointResult

        return CheckpointResult(
            timestamp=1710590400000,
            trade_count=trade_count,
            metrics=metrics,
            alerts=[],
            is_valid=is_valid,
        )

    def test_from_checkpoint_creates_valid_result(self):
        """from_checkpoint creates a valid ValidationResult."""
        from controllers.portfolio_management.validation_result import ValidationResult

        checkpoint = self._create_checkpoint_result({
            "sharpe_ratio": 1.5,
            "win_rate": 0.55,
            "max_drawdown": 0.12,
            "profit_factor": 2.0,
            "avg_win_loss_ratio": 1.5,
        })

        result = ValidationResult.from_checkpoint(checkpoint)

        self.assertIsInstance(result, ValidationResult)
        self.assertEqual(result.trade_count, 75)

    def test_from_checkpoint_accepts_validation_period(self):
        """from_checkpoint accepts custom validation_period_days."""
        from controllers.portfolio_management.validation_result import ValidationResult

        checkpoint = self._create_checkpoint_result({
            "sharpe_ratio": 1.5,
            "win_rate": 0.55,
            "max_drawdown": 0.12,
            "profit_factor": 2.0,
            "avg_win_loss_ratio": 1.5,
        })

        result = ValidationResult.from_checkpoint(
            checkpoint,
            validation_period_days=7,
        )

        self.assertEqual(result.validation_period_days, 7)


if __name__ == "__main__":
    unittest.main()
