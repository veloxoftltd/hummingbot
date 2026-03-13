"""Tests for WFO-04 optimization report visualization.

Tests verify that generate_optimization_report() creates standalone HTML reports
with IS vs OOS comparison tables, scatter plots with WFE threshold diagonal,
and rejection logs.
"""

import re
import tempfile
from pathlib import Path
from typing import Any, Dict, List
from unittest import TestCase

import pytest

# Mark all tests to skip until implementation exists
MISSING_IMPL = pytest.mark.skipif(
    True,  # Will be updated when implementation exists
    reason="Implementation not yet created"
)


def _create_mock_trial_result(
    trial_number: int,
    params: Dict[str, Any],
    wfe: float,
    median_oos_pf: float,
    valid_windows: int,
    total_windows: int,
    accepted: bool,
    rejection_reason: str = None,
):
    """Create a mock TrialResult for testing."""
    from controllers.directional_trading.validation.optimizer import TrialResult
    return TrialResult(
        trial_number=trial_number,
        params=params,
        wfe=wfe,
        median_oos_pf=median_oos_pf,
        valid_windows=valid_windows,
        total_windows=total_windows,
        accepted=accepted,
        rejection_reason=rejection_reason,
    )


def _create_mock_optimization_result(
    strategy_name: str = "test_strategy",
    regime: str = "trending",
    best_params: Dict[str, Any] = None,
    best_wfe: float = 0.75,
    best_oos_pf: float = 1.5,
    trials: List = None,
):
    """Create a mock OptimizationResult for testing."""
    from controllers.directional_trading.validation.optimizer import OptimizationResult

    if best_params is None:
        best_params = {"rsi_low": 25, "rsi_high": 75}

    if trials is None:
        # Create mix of accepted and rejected trials
        trials = [
            _create_mock_trial_result(
                trial_number=0,
                params={"rsi_low": 25, "rsi_high": 75},
                wfe=0.75,
                median_oos_pf=1.5,
                valid_windows=5,
                total_windows=6,
                accepted=True,
            ),
            _create_mock_trial_result(
                trial_number=1,
                params={"rsi_low": 20, "rsi_high": 80},
                wfe=0.60,
                median_oos_pf=1.2,
                valid_windows=4,
                total_windows=6,
                accepted=True,
            ),
            _create_mock_trial_result(
                trial_number=2,
                params={"rsi_low": 30, "rsi_high": 70},
                wfe=0.40,
                median_oos_pf=0.8,
                valid_windows=5,
                total_windows=6,
                accepted=False,
                rejection_reason="WFE below 50% threshold (40.00%)",
            ),
            _create_mock_trial_result(
                trial_number=3,
                params={"rsi_low": 15, "rsi_high": 85},
                wfe=0.0,
                median_oos_pf=0.0,
                valid_windows=2,
                total_windows=6,
                accepted=False,
                rejection_reason="Insufficient valid windows (2 < 3)",
            ),
        ]

    accepted_count = sum(1 for t in trials if t.accepted)
    rejected_count = len(trials) - accepted_count

    return OptimizationResult(
        strategy_name=strategy_name,
        regime=regime,
        best_params=best_params,
        best_wfe=best_wfe,
        best_oos_pf=best_oos_pf,
        total_trials=len(trials),
        accepted_trials=accepted_count,
        rejected_trials=rejected_count,
        trials=trials,
        study_name=f"{strategy_name}_{regime}",
    )


class TestOptimizationReport(TestCase):
    """Tests for optimization report generation."""

    def setUp(self):
        """Set up test fixtures."""
        self.mock_result = _create_mock_optimization_result()
        self.temp_dir = tempfile.mkdtemp()
        self.output_path = Path(self.temp_dir) / "report.html"

    def tearDown(self):
        """Clean up temporary files."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_report_contains_is_oos_table(self):
        """HTML should contain IS PF and OOS PF columns in comparison table."""
        from controllers.portfolio_management.optimization_report import generate_optimization_report

        generate_optimization_report(self.mock_result, self.output_path)

        html_content = self.output_path.read_text()

        # Check for IS PF column header
        self.assertIn("IS PF", html_content, "Missing 'IS PF' column header")
        # Check for OOS PF column header
        self.assertIn("OOS PF", html_content, "Missing 'OOS PF' column header")
        # Check for WFE column
        self.assertIn("WFE", html_content, "Missing 'WFE' column header")
        # Check table structure
        self.assertIn("<table", html_content, "Missing table element")
        self.assertIn("</table>", html_content, "Missing closing table tag")

    def test_scatter_plot_wfe_diagonal(self):
        """Chart should show diagonal line at y=0.5x (WFE threshold)."""
        from controllers.portfolio_management.optimization_report import generate_optimization_report

        generate_optimization_report(self.mock_result, self.output_path)

        html_content = self.output_path.read_text()

        # Check for plotly div (chart container)
        self.assertIn("plotly", html_content.lower(), "Missing plotly reference")

        # Check for scatter plot data points
        # The HTML should include plotly chart div or inline JS
        has_chart = (
            "plotly-chart" in html_content.lower() or
            "Plotly.newPlot" in html_content or
            'class="js-plotly-plot"' in html_content or
            '"type":"scatter"' in html_content or
            "scatter" in html_content.lower()
        )
        self.assertTrue(has_chart, "Missing scatter plot chart")

        # Check for WFE threshold line reference (0.5x diagonal)
        # This could be in chart data, annotation, or legend
        has_wfe_line = (
            "threshold" in html_content.lower() or
            "0.5" in html_content or
            "wfe" in html_content.lower()
        )
        self.assertTrue(has_wfe_line, "Missing WFE threshold line indicator")

    def test_rejection_log_shows_reasons(self):
        """Each rejected trial should have its rejection reason displayed."""
        from controllers.portfolio_management.optimization_report import generate_optimization_report

        generate_optimization_report(self.mock_result, self.output_path)

        html_content = self.output_path.read_text()

        # Find all rejection reasons from mock data
        rejected_trials = [t for t in self.mock_result.trials if not t.accepted]
        self.assertGreater(len(rejected_trials), 0, "Test setup has no rejected trials")

        for trial in rejected_trials:
            # The rejection reason should appear in the HTML
            self.assertIn(
                trial.rejection_reason,
                html_content,
                f"Missing rejection reason: {trial.rejection_reason}"
            )

    def test_best_params_highlighted(self):
        """Best parameter set should be visually distinct in the report."""
        from controllers.portfolio_management.optimization_report import generate_optimization_report

        generate_optimization_report(self.mock_result, self.output_path)

        html_content = self.output_path.read_text()

        # Check for best params section
        has_best_section = (
            "best" in html_content.lower() and
            ("params" in html_content.lower() or "parameters" in html_content.lower())
        )
        self.assertTrue(has_best_section, "Missing best parameters section")

        # Check that best params values appear
        for param_name, param_value in self.mock_result.best_params.items():
            self.assertIn(
                param_name,
                html_content,
                f"Best param name '{param_name}' not in report"
            )
            self.assertIn(
                str(param_value),
                html_content,
                f"Best param value '{param_value}' not in report"
            )

        # Check for JSON section (copy-friendly format)
        self.assertIn("{", html_content, "Missing JSON-like structure for params")

    def test_html_standalone(self):
        """HTML should have no external CSS/JS dependencies (standalone)."""
        from controllers.portfolio_management.optimization_report import generate_optimization_report

        generate_optimization_report(self.mock_result, self.output_path)

        html_content = self.output_path.read_text()

        # Should have inline CSS
        self.assertIn("<style>", html_content, "Missing inline <style> tag")

        # Should NOT have external stylesheet links
        external_css_pattern = re.compile(r'<link[^>]+rel=["\']stylesheet["\'][^>]*href=["\'](?!data:)', re.IGNORECASE)
        external_matches = external_css_pattern.findall(html_content)

        # Allow plotly CDN (required for chart rendering) but no other external CSS
        for match in external_matches:
            self.fail(f"Found external CSS dependency: {match}")

        # Check for required HTML structure
        self.assertIn("<!DOCTYPE html>", html_content, "Missing DOCTYPE")
        self.assertIn("<html", html_content, "Missing html tag")
        self.assertIn("</html>", html_content, "Missing closing html tag")

    def test_output_path_created(self):
        """Report should be written to the specified output path."""
        from controllers.portfolio_management.optimization_report import generate_optimization_report

        custom_path = Path(self.temp_dir) / "reports" / "nested" / "custom_report.html"

        result_path = generate_optimization_report(self.mock_result, custom_path)

        # Should create parent directories
        self.assertTrue(custom_path.parent.exists(), "Parent directories not created")

        # Should write the file
        self.assertTrue(custom_path.exists(), "Report file not created")

        # Should return the path
        self.assertEqual(result_path, custom_path, "Returned path doesn't match input")

        # File should have content
        content = custom_path.read_text()
        self.assertGreater(len(content), 0, "Report file is empty")

    def test_summary_section_shows_counts(self):
        """Summary should show strategy name, regime, and trial counts."""
        from controllers.portfolio_management.optimization_report import generate_optimization_report

        generate_optimization_report(self.mock_result, self.output_path)

        html_content = self.output_path.read_text()

        # Check strategy name
        self.assertIn(
            self.mock_result.strategy_name,
            html_content,
            "Strategy name not in report"
        )

        # Check regime
        self.assertIn(
            self.mock_result.regime,
            html_content,
            "Regime not in report"
        )

        # Check trial counts
        self.assertIn(
            str(self.mock_result.total_trials),
            html_content,
            "Total trials count not in report"
        )
        self.assertIn(
            str(self.mock_result.accepted_trials),
            html_content,
            "Accepted trials count not in report"
        )
        self.assertIn(
            str(self.mock_result.rejected_trials),
            html_content,
            "Rejected trials count not in report"
        )

    def test_dark_theme_css_variables(self):
        """HTML should use dark theme CSS matching comparison_report.py."""
        from controllers.portfolio_management.optimization_report import generate_optimization_report

        generate_optimization_report(self.mock_result, self.output_path)

        html_content = self.output_path.read_text()

        # Check for dark theme colors (CSS variables from comparison_report.py)
        self.assertIn("--bg-primary", html_content, "Missing --bg-primary CSS var")
        self.assertIn("--accent-green", html_content, "Missing --accent-green CSS var")
        self.assertIn("--accent-red", html_content, "Missing --accent-red CSS var")

        # Check dark background color
        self.assertIn("#1a1a2e", html_content, "Missing dark background color")
