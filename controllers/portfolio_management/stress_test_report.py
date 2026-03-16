"""Stress test report generation with Monte Carlo confidence bands (STRESS-04).

Generates standalone HTML reports with:
- Monte Carlo equity curve with 5th-95th confidence band (Plotly fill='toself')
- Metrics table in "Median [5th - 95th]" format
- Worst case callout (5th percentile)
- Crash and volatility scenario sections

Per CONTEXT.md:
- Shaded band visualization: 5th-95th percentile as shaded region around median
- Metrics table format: "Median [5th - 95th]" e.g., "Sharpe: 1.2 [0.8 - 1.6]"
- Separate stress test report type for clear presentation
"""

import json
from pathlib import Path
from typing import Any, Dict, Optional

from controllers.directional_trading.validation.monte_carlo import MonteCarloResult


def generate_stress_test_report(
    monte_carlo_result: MonteCarloResult,
    crash_results: Optional[Dict[str, Any]] = None,
    volatility_results: Optional[Dict[str, Any]] = None,
    output_path: Optional[Path] = None,
    title: str = "Stress Test Report",
) -> Path:
    """Generate HTML stress test report with Monte Carlo confidence bands.

    Creates a standalone HTML file with:
    - Summary section (iterations, parameters)
    - Monte Carlo equity curve with 5th-95th confidence band
    - Metrics table in "Median [5th - 95th]" format
    - Worst case callout (5th percentile)
    - Crash scenario results (if provided)
    - Volatility scenario results (if provided)

    Args:
        monte_carlo_result: MonteCarloResult from simulation
        crash_results: Optional dict with crash backtest metrics
        volatility_results: Optional dict with volatility scaling backtest metrics
        output_path: Path for output HTML file
        title: Report title

    Returns:
        Path to generated HTML file
    """
    if output_path is None:
        output_path = Path("data/stress_tests/stress_test_report.html")

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Build HTML content
    html_content = _build_html_report(
        monte_carlo_result,
        crash_results,
        volatility_results,
        title,
    )

    # Write file
    output_path.write_text(html_content, encoding="utf-8")

    return output_path


def _build_html_report(
    mc_result: MonteCarloResult,
    crash_results: Optional[Dict[str, Any]],
    volatility_results: Optional[Dict[str, Any]],
    title: str,
) -> str:
    """Build HTML content for stress test report.

    Args:
        mc_result: MonteCarloResult with percentile statistics
        crash_results: Optional crash scenario results
        volatility_results: Optional volatility scenario results
        title: Report title

    Returns:
        HTML string
    """
    # Build all sections
    summary_section = _build_summary_section(mc_result)
    equity_chart = _build_equity_chart(mc_result)
    metrics_section = _build_metrics_section(mc_result)
    worst_case_section = _build_worst_case_section(mc_result)
    crash_section = _build_crash_section(crash_results)
    volatility_section = _build_volatility_section(volatility_results)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
    <style>
        :root {{
            --bg-primary: #1a1a2e;
            --bg-secondary: #16213e;
            --text-primary: #eee;
            --text-secondary: #aaa;
            --accent-green: #00c853;
            --accent-red: #ff5252;
            --accent-blue: #2196f3;
            --accent-yellow: #ffc107;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: var(--bg-primary);
            color: var(--text-primary);
            margin: 0;
            padding: 20px;
            line-height: 1.6;
        }}
        h1 {{
            color: var(--text-primary);
            border-bottom: 2px solid var(--accent-blue);
            padding-bottom: 10px;
            margin-bottom: 20px;
        }}
        h2 {{
            color: var(--text-secondary);
            margin-top: 30px;
            margin-bottom: 15px;
            font-size: 1.3em;
        }}
        .summary-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
            margin: 20px 0;
        }}
        .summary-card {{
            background: var(--bg-secondary);
            border-radius: 8px;
            padding: 15px;
        }}
        .summary-label {{
            color: var(--text-secondary);
            font-size: 12px;
            text-transform: uppercase;
            margin-bottom: 5px;
        }}
        .summary-value {{
            font-size: 24px;
            font-weight: bold;
        }}
        .summary-value.positive {{
            color: var(--accent-green);
        }}
        .summary-value.negative {{
            color: var(--accent-red);
        }}
        .chart-container {{
            background: var(--bg-secondary);
            border-radius: 8px;
            padding: 20px;
            margin: 20px 0;
        }}
        .metrics-table {{
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
            font-size: 14px;
        }}
        .metrics-table th,
        .metrics-table td {{
            padding: 12px 8px;
            text-align: right;
            border-bottom: 1px solid #333;
        }}
        .metrics-table th {{
            background: var(--bg-secondary);
            color: var(--text-secondary);
            text-align: center;
            font-weight: 600;
        }}
        .metrics-table td:first-child {{
            text-align: left;
        }}
        .metrics-table tr:hover {{
            background: rgba(255, 255, 255, 0.05);
        }}
        .worst-case-callout {{
            background: linear-gradient(135deg, rgba(255, 82, 82, 0.1), rgba(255, 193, 7, 0.1));
            border-left: 4px solid var(--accent-yellow);
            border-radius: 8px;
            padding: 20px;
            margin: 20px 0;
        }}
        .worst-case-title {{
            color: var(--accent-yellow);
            font-weight: bold;
            font-size: 1.1em;
            margin-bottom: 10px;
        }}
        .worst-case-metric {{
            margin: 8px 0;
        }}
        .scenario-section {{
            background: var(--bg-secondary);
            border-radius: 8px;
            padding: 20px;
            margin: 20px 0;
        }}
        .scenario-title {{
            color: var(--accent-blue);
            font-weight: bold;
            margin-bottom: 15px;
        }}
        .scenario-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
            gap: 15px;
        }}
        .scenario-metric {{
            text-align: center;
        }}
        .scenario-metric-label {{
            color: var(--text-secondary);
            font-size: 12px;
        }}
        .scenario-metric-value {{
            font-size: 18px;
            font-weight: bold;
        }}
        .section {{
            margin: 30px 0;
        }}
        .footer {{
            margin-top: 40px;
            padding-top: 20px;
            border-top: 1px solid #333;
            color: var(--text-secondary);
            font-size: 12px;
            text-align: center;
        }}
        .no-data {{
            color: var(--text-secondary);
            font-style: italic;
            padding: 20px;
            text-align: center;
        }}
    </style>
</head>
<body>
    <h1>{title}</h1>

    {summary_section}

    <section class="section">
        <h2>Monte Carlo Equity Curve with Confidence Band</h2>
        <div class="chart-container">
            {equity_chart}
        </div>
    </section>

    <section class="section">
        <h2>Monte Carlo Metrics</h2>
        {metrics_section}
    </section>

    {worst_case_section}

    {crash_section}

    {volatility_section}

    <div class="footer">
        Generated by Hummingbot Stress Testing Framework
    </div>
</body>
</html>"""

    return html


def _build_summary_section(mc_result: MonteCarloResult) -> str:
    """Build summary section with simulation info.

    Args:
        mc_result: MonteCarloResult

    Returns:
        HTML string for summary section
    """
    pf_class = "positive" if mc_result.profit_factor_median > 1.0 else "negative"
    sharpe_class = "positive" if mc_result.sharpe_median > 0.5 else "negative"

    return f"""
    <section class="section">
        <h2>Summary</h2>
        <div class="summary-grid">
            <div class="summary-card">
                <div class="summary-label">Monte Carlo Iterations</div>
                <div class="summary-value">{mc_result.n_iterations:,}</div>
            </div>
            <div class="summary-card">
                <div class="summary-label">Median Profit Factor</div>
                <div class="summary-value {pf_class}">{mc_result.profit_factor_median:.2f}</div>
            </div>
            <div class="summary-card">
                <div class="summary-label">Median Sharpe Ratio</div>
                <div class="summary-value {sharpe_class}">{mc_result.sharpe_median:.2f}</div>
            </div>
            <div class="summary-card">
                <div class="summary-label">Median Max Drawdown</div>
                <div class="summary-value negative">{mc_result.max_drawdown_median:.1%}</div>
            </div>
        </div>
    </section>
    """


def _build_equity_chart(mc_result: MonteCarloResult) -> str:
    """Build equity curve chart with confidence band.

    Uses Plotly fill='toself' for shaded 5th-95th percentile band.

    Args:
        mc_result: MonteCarloResult with equity curve percentiles

    Returns:
        HTML string for chart div and script
    """
    # Get equity curves
    p5 = mc_result.equity_curves_p5
    p50 = mc_result.equity_curves_p50
    p95 = mc_result.equity_curves_p95

    n_points = len(p50)
    timestamps = list(range(n_points))

    # Build confidence band (fill='toself' pattern)
    # Concatenate p95 forward and p5 backward to create closed polygon
    band_x = timestamps + timestamps[::-1]
    band_y = list(p95) + list(p5[::-1])

    traces = []

    # Confidence band (shaded region)
    traces.append({
        "x": band_x,
        "y": band_y,
        "fill": "toself",
        "fillcolor": "rgba(33, 150, 243, 0.15)",
        "line": {"color": "rgba(255, 255, 255, 0)"},
        "name": "5th-95th Percentile",
        "type": "scatter",
        "hoverinfo": "skip",
    })

    # 95th percentile line
    traces.append({
        "x": timestamps,
        "y": list(p95),
        "mode": "lines",
        "type": "scatter",
        "name": "95th Percentile",
        "line": {"color": "rgba(0, 200, 83, 0.5)", "width": 1, "dash": "dot"},
    })

    # Median line
    traces.append({
        "x": timestamps,
        "y": list(p50),
        "mode": "lines",
        "type": "scatter",
        "name": "Median (50th)",
        "line": {"color": "#2196f3", "width": 2},
    })

    # 5th percentile line
    traces.append({
        "x": timestamps,
        "y": list(p5),
        "mode": "lines",
        "type": "scatter",
        "name": "5th Percentile",
        "line": {"color": "rgba(255, 82, 82, 0.5)", "width": 1, "dash": "dot"},
    })

    layout = {
        "title": {
            "text": "Equity Curve - Monte Carlo Simulation",
            "font": {"color": "#eee"},
        },
        "xaxis": {
            "title": "Trade Number",
            "gridcolor": "#333",
            "zerolinecolor": "#555",
        },
        "yaxis": {
            "title": "Cumulative PnL",
            "gridcolor": "#333",
            "zerolinecolor": "#555",
        },
        "paper_bgcolor": "#16213e",
        "plot_bgcolor": "#1a1a2e",
        "font": {"color": "#eee"},
        "legend": {
            "x": 0.02,
            "y": 0.98,
            "bgcolor": "rgba(0, 0, 0, 0.5)",
        },
        "hovermode": "x unified",
    }

    chart_id = "equity-curve-chart"
    traces_json = json.dumps(traces)
    layout_json = json.dumps(layout)

    return f"""
    <div id="{chart_id}" style="width: 100%; height: 500px;"></div>
    <script>
        Plotly.newPlot('{chart_id}', {traces_json}, {layout_json}, {{responsive: true}});
    </script>
    """


def _build_metrics_section(mc_result: MonteCarloResult) -> str:
    """Build metrics table with Median [5th - 95th] format.

    Args:
        mc_result: MonteCarloResult with percentile statistics

    Returns:
        HTML string for metrics table
    """
    # Format metrics in "Median [5th - 95th]" format
    def format_metric(median: float, p5: float, p95: float, fmt: str = ".2f") -> str:
        """Format metric as 'Median [5th - 95th]'."""
        return f"{median:{fmt}} [{p5:{fmt}} - {p95:{fmt}}]"

    def format_pct(median: float, p5: float, p95: float) -> str:
        """Format percentage metric."""
        return f"{median:.1%} [{p5:.1%} - {p95:.1%}]"

    rows = [
        ("Sharpe Ratio", format_metric(
            mc_result.sharpe_median,
            mc_result.sharpe_p5,
            mc_result.sharpe_p95,
        )),
        ("Profit Factor", format_metric(
            mc_result.profit_factor_median,
            mc_result.profit_factor_p5,
            mc_result.profit_factor_p95,
        )),
        ("Max Drawdown", format_pct(
            mc_result.max_drawdown_median,
            mc_result.max_drawdown_p95,  # Note: p95 is worst (most negative)
            mc_result.max_drawdown_p5,   # p5 is best (least negative)
        )),
    ]

    rows_html = "".join([
        f"<tr><td>{name}</td><td>{value}</td></tr>"
        for name, value in rows
    ])

    return f"""
    <table class="metrics-table">
        <thead>
            <tr>
                <th>Metric</th>
                <th>Median [5th - 95th Percentile]</th>
            </tr>
        </thead>
        <tbody>
            {rows_html}
        </tbody>
    </table>
    """


def _build_worst_case_section(mc_result: MonteCarloResult) -> str:
    """Build worst case callout (5th percentile).

    Args:
        mc_result: MonteCarloResult with percentile statistics

    Returns:
        HTML string for worst case section
    """
    return f"""
    <section class="section">
        <div class="worst-case-callout">
            <div class="worst-case-title">Worst Case Scenario (5th Percentile)</div>
            <p>In 95% of scenarios, you can expect performance better than:</p>
            <div class="worst-case-metric">
                <strong>Sharpe Ratio:</strong> {mc_result.sharpe_p5:.2f}
            </div>
            <div class="worst-case-metric">
                <strong>Profit Factor:</strong> {mc_result.profit_factor_p5:.2f}
            </div>
            <div class="worst-case-metric">
                <strong>Max Drawdown:</strong> {mc_result.max_drawdown_p95:.1%}
            </div>
        </div>
    </section>
    """


def _build_crash_section(crash_results: Optional[Dict[str, Any]]) -> str:
    """Build crash scenario section.

    Args:
        crash_results: Optional crash backtest results

    Returns:
        HTML string for crash section
    """
    if crash_results is None:
        return ""

    scenario = crash_results.get("scenario", "30% Crash")
    net_pnl = crash_results.get("net_pnl_pct", 0)
    sharpe = crash_results.get("sharpe_ratio", 0)
    max_dd = crash_results.get("max_drawdown", 0)
    pf = crash_results.get("profit_factor", 0)
    win_rate = crash_results.get("win_rate", 0)
    trades = crash_results.get("total_trades", 0)

    pnl_display = f"+{net_pnl:.1%}" if net_pnl > 0 else f"{net_pnl:.1%}"

    return f"""
    <section class="section">
        <h2>Crash Scenario: {scenario}</h2>
        <div class="scenario-section">
            <div class="scenario-title">Performance Under 30% Price Crash</div>
            <div class="scenario-grid">
                <div class="scenario-metric">
                    <div class="scenario-metric-label">Net PnL</div>
                    <div class="scenario-metric-value" style="color: var(--accent-{'green' if net_pnl > 0 else 'red'});">
                        {pnl_display}
                    </div>
                </div>
                <div class="scenario-metric">
                    <div class="scenario-metric-label">Sharpe Ratio</div>
                    <div class="scenario-metric-value">{sharpe:.2f}</div>
                </div>
                <div class="scenario-metric">
                    <div class="scenario-metric-label">Max Drawdown</div>
                    <div class="scenario-metric-value" style="color: var(--accent-red);">
                        {max_dd:.1%}
                    </div>
                </div>
                <div class="scenario-metric">
                    <div class="scenario-metric-label">Profit Factor</div>
                    <div class="scenario-metric-value">{pf:.2f}</div>
                </div>
                <div class="scenario-metric">
                    <div class="scenario-metric-label">Win Rate</div>
                    <div class="scenario-metric-value">{win_rate:.1%}</div>
                </div>
                <div class="scenario-metric">
                    <div class="scenario-metric-label">Total Trades</div>
                    <div class="scenario-metric-value">{trades}</div>
                </div>
            </div>
        </div>
    </section>
    """


def _build_volatility_section(volatility_results: Optional[Dict[str, Any]]) -> str:
    """Build volatility scenario section.

    Args:
        volatility_results: Optional volatility scaling backtest results

    Returns:
        HTML string for volatility section
    """
    if volatility_results is None:
        return ""

    scenario = volatility_results.get("scenario", "2x Volatility")
    net_pnl = volatility_results.get("net_pnl_pct", 0)
    sharpe = volatility_results.get("sharpe_ratio", 0)
    max_dd = volatility_results.get("max_drawdown", 0)
    pf = volatility_results.get("profit_factor", 0)
    win_rate = volatility_results.get("win_rate", 0)
    trades = volatility_results.get("total_trades", 0)

    pnl_display = f"+{net_pnl:.1%}" if net_pnl > 0 else f"{net_pnl:.1%}"

    return f"""
    <section class="section">
        <h2>Volatility Scenario: {scenario}</h2>
        <div class="scenario-section">
            <div class="scenario-title">Performance Under 2x Volatility Scaling</div>
            <div class="scenario-grid">
                <div class="scenario-metric">
                    <div class="scenario-metric-label">Net PnL</div>
                    <div class="scenario-metric-value" style="color: var(--accent-{'green' if net_pnl > 0 else 'red'});">
                        {pnl_display}
                    </div>
                </div>
                <div class="scenario-metric">
                    <div class="scenario-metric-label">Sharpe Ratio</div>
                    <div class="scenario-metric-value">{sharpe:.2f}</div>
                </div>
                <div class="scenario-metric">
                    <div class="scenario-metric-label">Max Drawdown</div>
                    <div class="scenario-metric-value" style="color: var(--accent-red);">
                        {max_dd:.1%}
                    </div>
                </div>
                <div class="scenario-metric">
                    <div class="scenario-metric-label">Profit Factor</div>
                    <div class="scenario-metric-value">{pf:.2f}</div>
                </div>
                <div class="scenario-metric">
                    <div class="scenario-metric-label">Win Rate</div>
                    <div class="scenario-metric-value">{win_rate:.1%}</div>
                </div>
                <div class="scenario-metric">
                    <div class="scenario-metric-label">Total Trades</div>
                    <div class="scenario-metric-value">{trades}</div>
                </div>
            </div>
        </div>
    </section>
    """


def get_stress_test_metrics(
    mc_result: MonteCarloResult,
    crash_results: Optional[Dict[str, Any]] = None,
    volatility_results: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Extract metrics dict from stress test results for export.

    Returns a flat dict suitable for JSON serialization and markdown table generation.

    Args:
        mc_result: MonteCarloResult from Monte Carlo simulation
        crash_results: Optional dict with crash backtest metrics
        volatility_results: Optional dict with volatility scaling backtest metrics

    Returns:
        Dict with stress test metrics
    """
    metrics: Dict[str, Any] = {
        # Monte Carlo summary
        "mc_iterations": mc_result.n_iterations,
        "mc_sharpe_median": float(mc_result.sharpe_median),
        "mc_sharpe_p5": float(mc_result.sharpe_p5),
        "mc_sharpe_p95": float(mc_result.sharpe_p95),
        "mc_profit_factor_median": float(mc_result.profit_factor_median),
        "mc_profit_factor_p5": float(mc_result.profit_factor_p5),
        "mc_profit_factor_p95": float(mc_result.profit_factor_p95),
        "mc_max_drawdown_median": float(mc_result.max_drawdown_median),
        "mc_max_drawdown_p5": float(mc_result.max_drawdown_p5),
        "mc_max_drawdown_p95": float(mc_result.max_drawdown_p95),
    }

    # Add crash scenario metrics if available
    if crash_results is not None:
        metrics["crash_scenario"] = crash_results.get("scenario", "30% Crash")
        metrics["crash_net_pnl_pct"] = float(crash_results.get("net_pnl_pct", 0))
        metrics["crash_sharpe_ratio"] = float(crash_results.get("sharpe_ratio", 0))
        metrics["crash_max_drawdown"] = float(crash_results.get("max_drawdown", 0))
        metrics["crash_profit_factor"] = float(crash_results.get("profit_factor", 0))
        metrics["crash_win_rate"] = float(crash_results.get("win_rate", 0))
        metrics["crash_total_trades"] = crash_results.get("total_trades", 0)

    # Add volatility scenario metrics if available
    if volatility_results is not None:
        metrics["volatility_scenario"] = volatility_results.get("scenario", "2x Volatility")
        metrics["volatility_net_pnl_pct"] = float(volatility_results.get("net_pnl_pct", 0))
        metrics["volatility_sharpe_ratio"] = float(volatility_results.get("sharpe_ratio", 0))
        metrics["volatility_max_drawdown"] = float(volatility_results.get("max_drawdown", 0))
        metrics["volatility_profit_factor"] = float(volatility_results.get("profit_factor", 0))
        metrics["volatility_win_rate"] = float(volatility_results.get("win_rate", 0))
        metrics["volatility_total_trades"] = volatility_results.get("total_trades", 0)

    return metrics
