"""
HTML Validation Report Generator for shadow mode.

Generates professional-grade HTML validation reports with quantstats integration.
Includes status banner, threshold comparison table, recommendations, and backtest comparison.

Per CONTEXT.md:
- HTML with quantstats integration (reuse TearsheetReport patterns)
- Backtest comparison: Side-by-side with degradation % (flag if >15%)
- Prominent metrics: Profit factor + avg win/loss ratio beyond required Sharpe/WR/DD

Usage:
    from controllers.portfolio_management.validation_report import generate_validation_report

    report_path = generate_validation_report(
        validation_result=result,
        pnl_results=pnl_results,
        output_path=Path("data/reports/validation_report.html"),
        backtest_metrics={"sharpe_ratio": 1.5, "win_rate": 0.60, "max_drawdown": 0.10}
    )
"""
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
import quantstats as qs

from controllers.portfolio_management.shadow_pnl_calculator import ShadowPnLResult
from controllers.portfolio_management.validation_result import ValidationResult


def _build_equity_curve(pnl_results: List[ShadowPnLResult]) -> pd.DataFrame:
    """Build equity curve DataFrame from P&L results.

    Args:
        pnl_results: List of ShadowPnLResult from shadow validation

    Returns:
        DataFrame with timestamp and cumulative_returns columns
    """
    if not pnl_results:
        return pd.DataFrame(columns=["timestamp", "cumulative_returns"])

    # Sort by exit timestamp
    sorted_results = sorted(pnl_results, key=lambda r: r.exit_timestamp)

    # Build cumulative returns
    timestamps = []
    cumulative = 0.0
    cumulative_returns = []

    for result in sorted_results:
        cumulative += result.weighted_pnl
        timestamps.append(result.exit_timestamp)
        # Return as percentage of initial equity (assume $10000 starting)
        cumulative_returns.append(cumulative / 10000.0)

    return pd.DataFrame({
        "timestamp": timestamps,
        "cumulative_returns": cumulative_returns,
    })


def _equity_curve_to_returns(equity_curve: pd.DataFrame) -> pd.Series:
    """Convert equity curve to daily returns series for quantstats.

    Args:
        equity_curve: DataFrame with timestamp and cumulative_returns

    Returns:
        pd.Series with datetime index and daily percentage returns
    """
    if equity_curve.empty:
        return pd.Series(dtype=float)

    df = equity_curve.copy()
    df["datetime"] = pd.to_datetime(df["timestamp"], unit="ms")
    df["equity"] = 1000 * (1 + df["cumulative_returns"])
    df = df.set_index("datetime")

    returns = df["equity"].pct_change().dropna()
    returns.name = "Strategy"

    return returns


def _build_status_banner(status: str) -> str:
    """Build HTML status banner with appropriate color.

    Args:
        status: "PASS", "FAIL", or "INSUFFICIENT_DATA"

    Returns:
        HTML string for status banner
    """
    colors = {
        "PASS": ("#00c853", "Validation Passed"),
        "FAIL": ("#ff5252", "Validation Failed"),
        "INSUFFICIENT_DATA": ("#ffc107", "Insufficient Data"),
    }

    color, text = colors.get(status, ("#999", "Unknown Status"))

    return f"""
    <div class="status-banner" style="
        background: {color};
        color: white;
        padding: 20px;
        text-align: center;
        font-size: 24px;
        font-weight: bold;
        border-radius: 8px;
        margin: 20px 0;
    ">
        {text}
    </div>
    """


def _build_threshold_table(validation_result: ValidationResult) -> str:
    """Build HTML threshold comparison table.

    Args:
        validation_result: ValidationResult with thresholds

    Returns:
        HTML string for threshold table
    """
    rows = []

    for metric, comparison in validation_result.thresholds.items():
        # Format based on metric type
        if metric == "sharpe_ratio":
            display_name = "Sharpe Ratio"
            target_str = f">= {comparison.target:.1f}"
            actual_str = f"{comparison.actual:.2f}"
        elif metric == "win_rate":
            display_name = "Win Rate"
            target_str = f">= {comparison.target:.0%}"
            actual_str = f"{comparison.actual:.1%}"
        elif metric == "max_drawdown":
            display_name = "Max Drawdown"
            target_str = f"<= {comparison.target:.0%}"
            actual_str = f"{comparison.actual:.1%}"
        else:
            display_name = metric.replace("_", " ").title()
            target_str = str(comparison.target)
            actual_str = f"{comparison.actual:.2f}"

        status_color = "#00c853" if comparison.passed else "#ff5252"
        status_text = "PASS" if comparison.passed else "FAIL"

        rows.append(f"""
        <tr>
            <td>{display_name}</td>
            <td>{target_str}</td>
            <td>{actual_str}</td>
            <td style="color: {status_color}; font-weight: bold;">{status_text}</td>
        </tr>
        """)

    return f"""
    <table class="threshold-table">
        <thead>
            <tr>
                <th>Metric</th>
                <th>Target</th>
                <th>Actual</th>
                <th>Status</th>
            </tr>
        </thead>
        <tbody>
            {"".join(rows)}
        </tbody>
    </table>
    """


def _build_metrics_summary(validation_result: ValidationResult) -> str:
    """Build HTML metrics summary with prominent display.

    Args:
        validation_result: ValidationResult with metrics

    Returns:
        HTML string for metrics summary
    """
    metrics = validation_result.metrics

    cards = [
        ("Sharpe Ratio", f"{metrics.get('sharpe_ratio', 0):.2f}"),
        ("Win Rate", f"{metrics.get('win_rate', 0):.1%}"),
        ("Max Drawdown", f"{metrics.get('max_drawdown', 0):.1%}"),
        ("Profit Factor", f"{metrics.get('profit_factor', 0):.2f}"),
        ("Avg Win/Loss", f"{metrics.get('avg_win_loss_ratio', 0):.2f}"),
    ]

    cards_html = ""
    for name, value in cards:
        cards_html += f"""
        <div class="metric-card">
            <div class="metric-value">{value}</div>
            <div class="metric-name">{name}</div>
        </div>
        """

    return f"""
    <div class="metrics-summary">
        {cards_html}
    </div>
    """


def _build_recommendations_section(recommendations: List[str]) -> str:
    """Build HTML recommendations section.

    Args:
        recommendations: List of recommendation strings

    Returns:
        HTML string for recommendations section
    """
    if not recommendations:
        return ""

    items = "".join([f"<li>{rec}</li>" for rec in recommendations])

    return f"""
    <div class="recommendations-section">
        <h3 style="color: #ff5252;">Recommendations</h3>
        <ul>
            {items}
        </ul>
    </div>
    """


def _build_backtest_comparison_table(
    backtest_comparison: Optional[Dict[str, Dict[str, Any]]],
) -> str:
    """Build HTML backtest comparison table with degradation warnings.

    Args:
        backtest_comparison: Dict from ValidationResult.backtest_comparison

    Returns:
        HTML string for backtest comparison table
    """
    if not backtest_comparison:
        return ""

    rows = []

    for metric, comparison in backtest_comparison.items():
        backtest_val = comparison["backtest"]
        shadow_val = comparison["shadow"]
        degradation = comparison["degradation_pct"]

        # Format based on metric type
        if metric == "sharpe_ratio":
            display_name = "Sharpe Ratio"
            backtest_str = f"{backtest_val:.2f}"
            shadow_str = f"{shadow_val:.2f}"
        elif metric == "win_rate":
            display_name = "Win Rate"
            backtest_str = f"{backtest_val:.1%}"
            shadow_str = f"{shadow_val:.1%}"
        elif metric == "max_drawdown":
            display_name = "Max Drawdown"
            backtest_str = f"{backtest_val:.1%}"
            shadow_str = f"{shadow_val:.1%}"
        else:
            display_name = metric.replace("_", " ").title()
            backtest_str = f"{backtest_val:.2f}"
            shadow_str = f"{shadow_val:.2f}"

        # Color coding for degradation
        if degradation > 15:
            degradation_color = "#ff5252"
            warning = " [WARNING]"
        elif degradation > 0:
            degradation_color = "#ffc107"
            warning = ""
        else:
            degradation_color = "#00c853"
            warning = ""

        rows.append(f"""
        <tr>
            <td>{display_name}</td>
            <td>{backtest_str}</td>
            <td>{shadow_str}</td>
            <td style="color: {degradation_color}; font-weight: bold;">
                {degradation:+.1f}%{warning}
            </td>
        </tr>
        """)

    return f"""
    <div class="backtest-comparison">
        <h3>Backtest vs Shadow Comparison</h3>
        <table class="comparison-table">
            <thead>
                <tr>
                    <th>Metric</th>
                    <th>Backtest</th>
                    <th>Shadow</th>
                    <th>Degradation</th>
                </tr>
            </thead>
            <tbody>
                {"".join(rows)}
            </tbody>
        </table>
    </div>
    """


def _get_base_styles() -> str:
    """Get base CSS styles matching tearsheet dark theme.

    Returns:
        CSS string for dark theme styling
    """
    return """
    <style>
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: #16213e;
            color: #eee;
            margin: 0;
            padding: 20px;
        }
        .container {
            max-width: 1200px;
            margin: 0 auto;
        }
        h1, h2, h3 {
            color: #eee;
        }
        .metrics-summary {
            display: flex;
            flex-wrap: wrap;
            gap: 15px;
            margin: 20px 0;
        }
        .metric-card {
            background: #1a1a2e;
            padding: 20px;
            border-radius: 8px;
            text-align: center;
            min-width: 150px;
            flex: 1;
        }
        .metric-value {
            font-size: 28px;
            font-weight: bold;
            color: #2196f3;
        }
        .metric-name {
            font-size: 14px;
            color: #aaa;
            margin-top: 8px;
        }
        table {
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
            background: #1a1a2e;
        }
        th, td {
            padding: 12px 15px;
            text-align: left;
            border-bottom: 1px solid #333;
        }
        th {
            background: #16213e;
            color: #aaa;
            font-weight: 600;
        }
        tr:hover {
            background: rgba(255, 255, 255, 0.05);
        }
        .threshold-table td:last-child {
            text-align: center;
        }
        .recommendations-section {
            background: #1a1a2e;
            padding: 20px;
            border-radius: 8px;
            margin: 20px 0;
            border-left: 4px solid #ff5252;
        }
        .recommendations-section ul {
            margin: 10px 0;
            padding-left: 25px;
        }
        .recommendations-section li {
            margin: 8px 0;
        }
        .backtest-comparison {
            margin: 30px 0;
        }
        .validation-info {
            color: #aaa;
            font-size: 14px;
            margin: 10px 0;
        }
        .section {
            margin: 30px 0;
        }
    </style>
    """


def generate_validation_report(
    validation_result: ValidationResult,
    pnl_results: List[ShadowPnLResult],
    output_path: Path,
    backtest_metrics: Optional[Dict[str, float]] = None,
) -> Path:
    """Generate HTML validation report with quantstats metrics.

    Creates a comprehensive HTML report with:
    - Status banner (PASS/FAIL/INSUFFICIENT_DATA)
    - Threshold comparison table
    - Metrics summary cards
    - Recommendations section (if failed)
    - Backtest comparison with degradation % (if provided)
    - Quantstats performance charts (if sufficient data)

    Args:
        validation_result: The ValidationResult from checkpoint
        pnl_results: List of ShadowPnLResult for equity curve
        output_path: Path for HTML output
        backtest_metrics: Optional dict of backtest metrics for comparison

    Returns:
        Path to generated HTML report

    Example:
        report_path = generate_validation_report(
            validation_result=result,
            pnl_results=shadow_pnl_results,
            output_path=Path("data/reports/validation_report.html"),
        )
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Build equity curve and returns
    equity_curve = _build_equity_curve(pnl_results)
    returns = _equity_curve_to_returns(equity_curve)

    # Generate quantstats report if we have sufficient data
    quantstats_html = ""
    if len(returns) >= 2:
        try:
            # Generate quantstats metrics
            metrics_html = qs.reports.metrics(returns, mode="full", display=False)
            if metrics_html is not None:
                quantstats_html = f"""
                <div class="section">
                    <h2>Performance Metrics</h2>
                    {metrics_html.to_html()}
                </div>
                """
        except Exception:
            # Graceful degradation if quantstats fails
            pass

    # Build HTML sections
    status_banner = _build_status_banner(validation_result.status)
    threshold_table = _build_threshold_table(validation_result)
    metrics_summary = _build_metrics_summary(validation_result)
    recommendations = _build_recommendations_section(validation_result.recommendations)
    backtest_comparison = _build_backtest_comparison_table(
        validation_result.backtest_comparison
    )

    # Build validation info
    timestamp = datetime.fromtimestamp(validation_result.timestamp / 1000)
    validation_info = f"""
    <div class="validation-info">
        <p>Validation Period: {validation_result.validation_period_days} days</p>
        <p>Trade Count: {validation_result.trade_count}</p>
        <p>Generated: {timestamp.strftime('%Y-%m-%d %H:%M:%S')}</p>
    </div>
    """

    # Assemble full HTML
    html_content = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Shadow Validation Report</title>
        {_get_base_styles()}
    </head>
    <body>
        <div class="container">
            <h1>Shadow Validation Report</h1>
            {validation_info}
            {status_banner}

            <div class="section">
                <h2>Validation Results</h2>
                {metrics_summary}
                {threshold_table}
            </div>

            {recommendations}
            {backtest_comparison}
            {quantstats_html}
        </div>
    </body>
    </html>
    """

    # Write to file
    output_path.write_text(html_content, encoding="utf-8")

    return output_path
