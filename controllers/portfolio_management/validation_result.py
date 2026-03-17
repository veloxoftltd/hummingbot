"""
ValidationResult for shadow mode validation output.

Produces final validation result with:
- PASS/FAIL/INSUFFICIENT_DATA status
- Threshold comparison for each metric
- Actionable recommendations for failed metrics
- JSON serialization for Phase 12 deployment gating
- Optional backtest comparison with degradation percentage

Per CONTEXT.md:
- Hard fail blocks live deployment
- validation_result.json contains pass/fail status, metrics, recommendations
- Backtest comparison with degradation % (flag if >15%)
"""
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from controllers.portfolio_management.report_exporter import DecimalEncoder
from controllers.portfolio_management.validation_checkpoint import CheckpointResult


@dataclass
class ThresholdComparison:
    """Comparison of a metric against its threshold.

    Attributes:
        target: Threshold target value
        actual: Actual measured value
        passed: Whether the threshold was met
    """
    target: float
    actual: float
    passed: bool


@dataclass
class ValidationResult:
    """Final validation result for shadow mode.

    Attributes:
        status: "PASS", "FAIL", or "INSUFFICIENT_DATA"
        timestamp: Validation time in milliseconds since epoch
        validation_period_days: Duration of validation period
        trade_count: Number of trades evaluated
        metrics: Dict containing sharpe_ratio, win_rate, max_drawdown, etc.
        thresholds: Dict mapping metric name to ThresholdComparison
        recommendations: List of actionable recommendations for failed metrics
        backtest_comparison: Optional dict with backtest vs shadow comparison
    """
    status: str  # "PASS", "FAIL", "INSUFFICIENT_DATA"
    timestamp: int  # milliseconds
    validation_period_days: int
    trade_count: int
    metrics: Dict[str, float]
    thresholds: Dict[str, ThresholdComparison]
    recommendations: List[str]
    backtest_comparison: Optional[Dict[str, Dict[str, float]]]

    # Threshold constants (same as ValidationCheckpoint)
    TARGET_SHARPE = 1.0
    TARGET_WIN_RATE = 0.50
    TARGET_MAX_DRAWDOWN = 0.20

    def to_json(self) -> str:
        """Serialize to JSON string.

        Returns:
            JSON string representation of validation result
        """
        data = {
            "status": self.status,
            "timestamp": self.timestamp,
            "validation_period_days": self.validation_period_days,
            "trade_count": self.trade_count,
            "metrics": self.metrics,
            "thresholds": {
                k: asdict(v) for k, v in self.thresholds.items()
            },
            "recommendations": self.recommendations,
            "backtest_comparison": self.backtest_comparison,
        }
        return json.dumps(data, cls=DecimalEncoder, indent=2)

    def save(self, output_path: Path) -> Path:
        """Save JSON to file.

        Args:
            output_path: Path for output file

        Returns:
            Path to saved file
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        json_content = self.to_json()
        output_path.write_text(json_content, encoding="utf-8")

        return output_path

    @classmethod
    def from_checkpoint(
        cls,
        checkpoint: CheckpointResult,
        validation_period_days: int = 14,
        backtest_metrics: Optional[Dict[str, float]] = None,
    ) -> "ValidationResult":
        """Create ValidationResult from CheckpointResult.

        Determines PASS/FAIL/INSUFFICIENT_DATA status based on thresholds.
        Generates recommendations for failed metrics.
        Computes backtest degradation if backtest_metrics provided.

        Args:
            checkpoint: CheckpointResult from ValidationCheckpoint
            validation_period_days: Duration of validation period (default 14)
            backtest_metrics: Optional dict of backtest metrics for comparison

        Returns:
            ValidationResult with status, thresholds, and recommendations
        """
        # Check if enough data
        if not checkpoint.is_valid:
            return cls(
                status="INSUFFICIENT_DATA",
                timestamp=checkpoint.timestamp,
                validation_period_days=validation_period_days,
                trade_count=checkpoint.trade_count,
                metrics=checkpoint.metrics,
                thresholds={},
                recommendations=[],
                backtest_comparison=None,
            )

        # Extract metrics
        sharpe = checkpoint.metrics.get("sharpe_ratio", 0.0)
        win_rate = checkpoint.metrics.get("win_rate", 0.0)
        max_drawdown = checkpoint.metrics.get("max_drawdown", 0.0)

        # Determine threshold comparisons
        sharpe_passed = sharpe >= cls.TARGET_SHARPE
        win_rate_passed = win_rate >= cls.TARGET_WIN_RATE
        drawdown_passed = max_drawdown <= cls.TARGET_MAX_DRAWDOWN

        thresholds = {
            "sharpe_ratio": ThresholdComparison(
                target=cls.TARGET_SHARPE,
                actual=sharpe,
                passed=sharpe_passed,
            ),
            "win_rate": ThresholdComparison(
                target=cls.TARGET_WIN_RATE,
                actual=win_rate,
                passed=win_rate_passed,
            ),
            "max_drawdown": ThresholdComparison(
                target=cls.TARGET_MAX_DRAWDOWN,
                actual=max_drawdown,
                passed=drawdown_passed,
            ),
        }

        # Determine status
        all_passed = sharpe_passed and win_rate_passed and drawdown_passed
        status = "PASS" if all_passed else "FAIL"

        # Generate recommendations for failures
        recommendations = cls._generate_recommendations(
            sharpe, win_rate, max_drawdown,
            sharpe_passed, win_rate_passed, drawdown_passed,
        )

        # Compute backtest comparison if provided
        backtest_comparison = None
        if backtest_metrics:
            backtest_comparison = cls._compute_backtest_comparison(
                checkpoint.metrics, backtest_metrics
            )

        return cls(
            status=status,
            timestamp=checkpoint.timestamp,
            validation_period_days=validation_period_days,
            trade_count=checkpoint.trade_count,
            metrics=checkpoint.metrics,
            thresholds=thresholds,
            recommendations=recommendations,
            backtest_comparison=backtest_comparison,
        )

    @classmethod
    def _generate_recommendations(
        cls,
        sharpe: float,
        win_rate: float,
        max_drawdown: float,
        sharpe_passed: bool,
        win_rate_passed: bool,
        drawdown_passed: bool,
    ) -> List[str]:
        """Generate actionable recommendations for failed metrics.

        Per CONTEXT.md:
        - Sharpe < 1.0: reduce position sizes or tighten stop losses
        - Win rate < 0.50: tighten entry filters or review underperforming symbols
        - Drawdown > 0.20: reduce position sizing or add drawdown protection

        Returns:
            List of recommendation strings
        """
        recommendations = []

        if not sharpe_passed:
            recommendations.append(
                f"Sharpe {sharpe:.2f} below {cls.TARGET_SHARPE:.1f} - "
                "reduce position sizes or tighten stop losses"
            )

        if not win_rate_passed:
            recommendations.append(
                f"Win rate {win_rate:.1%} below {cls.TARGET_WIN_RATE:.0%} - "
                "tighten entry filters or review underperforming symbols"
            )

        if not drawdown_passed:
            recommendations.append(
                f"Max drawdown {max_drawdown:.1%} exceeds {cls.TARGET_MAX_DRAWDOWN:.0%} - "
                "reduce position sizing or add drawdown protection"
            )

        return recommendations

    @classmethod
    def _compute_backtest_comparison(
        cls,
        shadow_metrics: Dict[str, float],
        backtest_metrics: Dict[str, float],
    ) -> Dict[str, Dict[str, Any]]:
        """Compute backtest vs shadow comparison with degradation percentage.

        Per CONTEXT.md:
        - For each metric: {backtest: float, shadow: float, degradation_pct: float}
        - Flag if degradation > 15%

        Args:
            shadow_metrics: Metrics from shadow validation
            backtest_metrics: Metrics from backtest

        Returns:
            Dict mapping metric name to comparison dict
        """
        comparison = {}

        for metric, backtest_value in backtest_metrics.items():
            shadow_value = shadow_metrics.get(metric, 0.0)

            # Calculate degradation percentage
            # For Sharpe/win_rate: higher is better, so degradation = (backtest - shadow) / backtest
            # For drawdown: lower is better, so degradation = (shadow - backtest) / backtest (if backtest > 0)
            if metric == "max_drawdown":
                # For drawdown, degradation means shadow has higher drawdown
                if backtest_value > 0:
                    degradation_pct = ((shadow_value - backtest_value) / backtest_value) * 100
                else:
                    degradation_pct = 0.0 if shadow_value == 0 else float("inf")
            else:
                # For Sharpe and win_rate, degradation means shadow is lower
                if backtest_value > 0:
                    degradation_pct = ((backtest_value - shadow_value) / backtest_value) * 100
                else:
                    degradation_pct = 0.0 if shadow_value == 0 else -100.0

            comparison[metric] = {
                "backtest": backtest_value,
                "shadow": shadow_value,
                "degradation_pct": degradation_pct,
            }

        return comparison
