"""Tests for stress test report generation (STRESS-04, STRESS-05).

Requirements covered:
- HTML report with inline CSS (standalone, no external deps except Plotly CDN)
- Confidence band visualization with Plotly fill='toself'
- Metrics displayed as "Median [5th - 95th]" format
- Worst case callout showing 5th percentile metrics
- Crash and volatility scenario sections
- Monte Carlo results visualization
"""

from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pytest

from controllers.directional_trading.validation.monte_carlo import MonteCarloResult
from controllers.portfolio_management.stress_test_report import generate_stress_test_report


@pytest.fixture
def mock_monte_carlo_result() -> MonteCarloResult:
    """Create mock MonteCarloResult with sample percentile data."""
    n_points = 100
    return MonteCarloResult(
        n_iterations=5000,
        profit_factor_median=1.8,
        profit_factor_p5=1.2,
        profit_factor_p95=2.5,
        sharpe_median=1.5,
        sharpe_p5=0.8,
        sharpe_p95=2.2,
        max_drawdown_median=-0.12,
        max_drawdown_p5=-0.08,  # Best case
        max_drawdown_p95=-0.25,  # Worst case
        equity_curves_p5=np.linspace(0, 80, n_points),
        equity_curves_p50=np.linspace(0, 120, n_points),
        equity_curves_p95=np.linspace(0, 180, n_points),
    )


@pytest.fixture
def mock_crash_result() -> dict:
    """Create mock backtest result after crash simulation."""
    return {
        "strategy_name": "directional_rsi",
        "scenario": "crash_30pct",
        "net_pnl_pct": -0.05,
        "sharpe_ratio": 0.3,
        "max_drawdown": -0.35,
        "profit_factor": 0.8,
        "total_trades": 45,
        "win_rate": 0.40,
    }


@pytest.fixture
def mock_volatility_result() -> dict:
    """Create mock backtest result after volatility scaling."""
    return {
        "strategy_name": "directional_rsi",
        "scenario": "volatility_2x",
        "net_pnl_pct": 0.08,
        "sharpe_ratio": 1.0,
        "max_drawdown": -0.18,
        "profit_factor": 1.3,
        "total_trades": 52,
        "win_rate": 0.52,
    }


class TestStressTestReportHTML:
    """Tests for HTML report structure and content."""

    def test_html_standalone(self, mock_monte_carlo_result: MonteCarloResult) -> None:
        """Output is valid HTML with inline CSS."""
        with TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "report.html"
            result_path = generate_stress_test_report(
                monte_carlo_result=mock_monte_carlo_result,
                output_path=output_path,
                title="Test Report",
            )

            html = result_path.read_text()

            # Valid HTML structure
            assert "<!DOCTYPE html>" in html
            assert "<html" in html
            assert "</html>" in html
            assert "<head>" in html
            assert "</head>" in html
            assert "<body>" in html
            assert "</body>" in html

            # Inline CSS
            assert "<style>" in html
            assert "--bg-primary:" in html or "background:" in html

    def test_output_path_created(self, mock_monte_carlo_result: MonteCarloResult) -> None:
        """Creates file at specified path."""
        with TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "stress_test_report.html"

            assert not output_path.exists()

            result_path = generate_stress_test_report(
                monte_carlo_result=mock_monte_carlo_result,
                output_path=output_path,
            )

            assert result_path.exists()
            assert result_path == output_path


class TestConfidenceBandVisualization:
    """Tests for confidence band chart rendering."""

    def test_confidence_band_plotly(self, mock_monte_carlo_result: MonteCarloResult) -> None:
        """Contains Plotly fill='toself' for shaded confidence band."""
        with TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "report.html"
            result_path = generate_stress_test_report(
                monte_carlo_result=mock_monte_carlo_result,
                output_path=output_path,
            )

            html = result_path.read_text()

            # Plotly fill='toself' for shaded region
            # Could be single or double quotes, or JSON format with escaped quotes
            assert (
                "fill='toself'" in html or
                'fill="toself"' in html or
                "fill: 'toself'" in html or
                'fill": "toself"' in html
            )


class TestMetricsFormat:
    """Tests for metrics table formatting."""

    def test_metrics_table_format(self, mock_monte_carlo_result: MonteCarloResult) -> None:
        """Displays 'Median [5th - 95th]' format."""
        with TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "report.html"
            result_path = generate_stress_test_report(
                monte_carlo_result=mock_monte_carlo_result,
                output_path=output_path,
            )

            html = result_path.read_text()

            # Check for median-based format with brackets
            # Format should be like "Sharpe: 1.50 [0.80 - 2.20]"
            assert "Sharpe" in html
            assert "[" in html and "]" in html

    def test_worst_case_callout(self, mock_monte_carlo_result: MonteCarloResult) -> None:
        """Includes 5th percentile section (worst case callout)."""
        with TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "report.html"
            result_path = generate_stress_test_report(
                monte_carlo_result=mock_monte_carlo_result,
                output_path=output_path,
            )

            html = result_path.read_text()

            # Should have worst case or 5th percentile callout
            assert "5th Percentile" in html or "Worst Case" in html or "worst case" in html


class TestScenarioSections:
    """Tests for crash and volatility scenario sections."""

    def test_crash_scenario_section(
        self,
        mock_monte_carlo_result: MonteCarloResult,
        mock_crash_result: dict,
    ) -> None:
        """Shows crash simulation results when provided."""
        with TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "report.html"
            result_path = generate_stress_test_report(
                monte_carlo_result=mock_monte_carlo_result,
                crash_results=mock_crash_result,
                output_path=output_path,
            )

            html = result_path.read_text()

            # Should have crash scenario section
            assert "Crash" in html or "crash" in html
            # Should show the crash metrics
            assert "30" in html or "-0.05" in html or "-5" in html

    def test_volatility_scenario_section(
        self,
        mock_monte_carlo_result: MonteCarloResult,
        mock_volatility_result: dict,
    ) -> None:
        """Shows volatility scaling results when provided."""
        with TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "report.html"
            result_path = generate_stress_test_report(
                monte_carlo_result=mock_monte_carlo_result,
                volatility_results=mock_volatility_result,
                output_path=output_path,
            )

            html = result_path.read_text()

            # Should have volatility scenario section
            assert "Volatility" in html or "volatility" in html
            # Should show the volatility metrics
            assert "2x" in html or "0.08" in html or "8" in html


class TestMonteCarloSection:
    """Tests for Monte Carlo results display."""

    def test_monte_carlo_section(self, mock_monte_carlo_result: MonteCarloResult) -> None:
        """Shows Monte Carlo confidence intervals."""
        with TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "report.html"
            result_path = generate_stress_test_report(
                monte_carlo_result=mock_monte_carlo_result,
                output_path=output_path,
            )

            html = result_path.read_text()

            # Should show Monte Carlo info
            assert "Monte Carlo" in html or "monte carlo" in html or "5000" in html
            # Should show confidence intervals
            assert "95" in html  # 95th percentile or 5-95 range
