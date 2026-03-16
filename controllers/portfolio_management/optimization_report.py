"""Walk-forward optimization report generation (WFO-04).

Generates standalone HTML reports with:
- IS vs OOS profit factor comparison table
- Scatter plot with WFE threshold diagonal line
- Rejection log with specific reasons
- Best parameters section with copy-friendly JSON

Per CONTEXT.md:
- HTML report output with interactive plotly charts
- Standalone with inline CSS (no external dependencies except Plotly CDN)
"""

import json
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from controllers.directional_trading.validation.optimizer import OptimizationResult


def generate_optimization_report(
    result: "OptimizationResult",
    output_path: Path,
    title: str = "Walk-Forward Optimization Report"
) -> Path:
    """Generate HTML report with IS vs OOS comparison.

    Creates a standalone HTML file with:
    - Summary section (strategy name, regime, trial counts)
    - IS vs OOS scatter plot with WFE threshold diagonal
    - Metrics table with all trials
    - Rejection log for failed trials
    - Best parameters section with JSON

    Args:
        result: OptimizationResult from WalkForwardOptimizer
        output_path: Path for output HTML file
        title: Report title

    Returns:
        Path to generated HTML file
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Build HTML content
    html_content = _build_html_report(result, title)

    # Write file
    output_path.write_text(html_content, encoding="utf-8")

    return output_path


def _build_html_report(result: "OptimizationResult", title: str) -> str:
    """Build HTML content for optimization report.

    Args:
        result: OptimizationResult from WalkForwardOptimizer
        title: Report title

    Returns:
        HTML string
    """
    # Build all sections
    summary_section = _build_summary_section(result)
    scatter_chart = _build_scatter_chart(result)
    is_oos_table = _build_is_oos_table(result)
    rejection_log = _build_rejection_log(result)
    best_params_section = _build_best_params_section(result)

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
            text-align: center;
        }}
        .metrics-table tr:hover {{
            background: rgba(255, 255, 255, 0.05);
        }}
        .status-accepted {{
            color: var(--accent-green);
            font-weight: bold;
        }}
        .status-rejected {{
            color: var(--accent-red);
            font-weight: bold;
        }}
        .best-row {{
            background: rgba(33, 150, 243, 0.1);
        }}
        .best-row td {{
            border-left: 3px solid var(--accent-blue);
        }}
        .rejection-table {{
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
        }}
        .rejection-table th,
        .rejection-table td {{
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #333;
        }}
        .rejection-table th {{
            background: var(--bg-secondary);
            color: var(--text-secondary);
        }}
        .rejection-reason {{
            color: var(--accent-red);
        }}
        .best-params-container {{
            background: var(--bg-secondary);
            border-radius: 8px;
            padding: 20px;
            margin: 20px 0;
        }}
        .best-params-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 15px;
        }}
        .best-params-metrics {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
            gap: 15px;
            margin-bottom: 20px;
        }}
        .metric-box {{
            text-align: center;
        }}
        .metric-label {{
            color: var(--text-secondary);
            font-size: 12px;
        }}
        .metric-value {{
            font-size: 20px;
            font-weight: bold;
            color: var(--accent-green);
        }}
        .json-block {{
            background: #0d1117;
            border-radius: 4px;
            padding: 15px;
            font-family: 'Monaco', 'Menlo', monospace;
            font-size: 13px;
            overflow-x: auto;
            white-space: pre;
            border: 1px solid #30363d;
        }}
        .copy-btn {{
            background: var(--accent-blue);
            color: white;
            border: none;
            padding: 8px 16px;
            border-radius: 4px;
            cursor: pointer;
            font-size: 12px;
        }}
        .copy-btn:hover {{
            opacity: 0.9;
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
        <h2>IS vs OOS Performance Scatter Plot</h2>
        <div class="chart-container">
            {scatter_chart}
        </div>
    </section>

    <section class="section">
        <h2>Trial Results</h2>
        {is_oos_table}
    </section>

    <section class="section">
        <h2>Rejection Log</h2>
        {rejection_log}
    </section>

    <section class="section">
        <h2>Best Parameters</h2>
        {best_params_section}
    </section>

    <div class="footer">
        Generated by Hummingbot Walk-Forward Optimization Framework
    </div>

    <script>
        function copyParams() {{
            const jsonBlock = document.querySelector('.json-block');
            if (jsonBlock) {{
                navigator.clipboard.writeText(jsonBlock.textContent).then(() => {{
                    const btn = document.querySelector('.copy-btn');
                    const originalText = btn.textContent;
                    btn.textContent = 'Copied!';
                    setTimeout(() => {{ btn.textContent = originalText; }}, 2000);
                }});
            }}
        }}
    </script>
</body>
</html>"""

    return html


def _build_summary_section(result: "OptimizationResult") -> str:
    """Build summary section with strategy info and trial counts.

    Args:
        result: OptimizationResult

    Returns:
        HTML string for summary section
    """
    acceptance_rate = (result.accepted_trials / result.total_trials * 100) if result.total_trials > 0 else 0
    acceptance_class = "positive" if acceptance_rate >= 50 else "negative"

    return f"""
    <section class="section">
        <h2>Summary</h2>
        <div class="summary-grid">
            <div class="summary-card">
                <div class="summary-label">Strategy</div>
                <div class="summary-value">{result.strategy_name}</div>
            </div>
            <div class="summary-card">
                <div class="summary-label">Regime</div>
                <div class="summary-value">{result.regime}</div>
            </div>
            <div class="summary-card">
                <div class="summary-label">Total Trials</div>
                <div class="summary-value">{result.total_trials}</div>
            </div>
            <div class="summary-card">
                <div class="summary-label">Accepted Trials</div>
                <div class="summary-value positive">{result.accepted_trials}</div>
            </div>
            <div class="summary-card">
                <div class="summary-label">Rejected Trials</div>
                <div class="summary-value negative">{result.rejected_trials}</div>
            </div>
            <div class="summary-card">
                <div class="summary-label">Acceptance Rate</div>
                <div class="summary-value {acceptance_class}">{acceptance_rate:.1f}%</div>
            </div>
        </div>
    </section>
    """


def _build_scatter_chart(result: "OptimizationResult") -> str:
    """Build IS vs OOS scatter plot with WFE threshold diagonal.

    Creates a Plotly scatter chart showing:
    - X axis: In-Sample Profit Factor (IS PF)
    - Y axis: Out-of-Sample Profit Factor (OOS PF)
    - Points colored green (accepted) or red (rejected)
    - Diagonal line at y = 0.5 * x (WFE threshold)
    - Best trial highlighted with larger marker

    Args:
        result: OptimizationResult

    Returns:
        HTML string for chart div and script
    """
    if not result.trials:
        return '<p class="no-data">No trial data available for chart</p>'

    # Prepare data for scatter plot
    accepted_trials = [t for t in result.trials if t.accepted]
    rejected_trials = [t for t in result.trials if not t.accepted]

    # Find best trial for highlighting
    best_trial = None
    if accepted_trials:
        best_trial = max(accepted_trials, key=lambda t: t.median_oos_pf)

    # Calculate IS PF from WFE (IS_PF = OOS_PF / WFE)
    def get_is_pf(trial):
        if trial.wfe > 0:
            return trial.median_oos_pf / trial.wfe
        return 0

    # Build trace data
    traces = []

    # Accepted trials (green)
    if accepted_trials:
        accepted_x = [get_is_pf(t) for t in accepted_trials]
        accepted_y = [t.median_oos_pf for t in accepted_trials]
        accepted_text = [f"Trial {t.trial_number}<br>WFE: {t.wfe:.2%}<br>Params: {json.dumps(t.params)}"
                         for t in accepted_trials]

        traces.append({
            "x": accepted_x,
            "y": accepted_y,
            "mode": "markers",
            "type": "scatter",
            "name": "Accepted",
            "text": accepted_text,
            "hovertemplate": "%{text}<extra></extra>",
            "marker": {
                "color": "#00c853",
                "size": 10,
                "opacity": 0.8
            }
        })

    # Rejected trials (red)
    if rejected_trials:
        rejected_x = [get_is_pf(t) for t in rejected_trials]
        rejected_y = [t.median_oos_pf for t in rejected_trials]
        rejected_text = [f"Trial {t.trial_number}<br>WFE: {t.wfe:.2%}<br>Reason: {t.rejection_reason}"
                         for t in rejected_trials]

        traces.append({
            "x": rejected_x,
            "y": rejected_y,
            "mode": "markers",
            "type": "scatter",
            "name": "Rejected",
            "text": rejected_text,
            "hovertemplate": "%{text}<extra></extra>",
            "marker": {
                "color": "#ff5252",
                "size": 8,
                "opacity": 0.6
            }
        })

    # Best trial (highlighted, larger marker)
    if best_trial:
        best_x = get_is_pf(best_trial)
        best_y = best_trial.median_oos_pf
        traces.append({
            "x": [best_x],
            "y": [best_y],
            "mode": "markers",
            "type": "scatter",
            "name": "Best Trial",
            "text": [f"BEST - Trial {best_trial.trial_number}<br>WFE: {best_trial.wfe:.2%}"],
            "hovertemplate": "%{text}<extra></extra>",
            "marker": {
                "color": "#2196f3",
                "size": 16,
                "symbol": "star",
                "line": {"color": "white", "width": 2}
            }
        })

    # Calculate axis range for WFE threshold line
    all_x = [get_is_pf(t) for t in result.trials if get_is_pf(t) > 0]
    all_y = [t.median_oos_pf for t in result.trials]

    max_x = max(all_x) * 1.1 if all_x else 3
    max_y = max(all_y) * 1.1 if all_y else 3

    # WFE threshold line at y = 0.5 * x (50% threshold)
    threshold_x = [0, max_x]
    threshold_y = [0, 0.5 * max_x]

    traces.append({
        "x": threshold_x,
        "y": threshold_y,
        "mode": "lines",
        "type": "scatter",
        "name": "WFE 50% Threshold",
        "line": {
            "color": "#ffc107",
            "width": 2,
            "dash": "dash"
        },
        "hovertemplate": "WFE = 50% threshold<extra></extra>"
    })

    # Layout
    layout = {
        "title": {
            "text": "In-Sample vs Out-of-Sample Profit Factor",
            "font": {"color": "#eee"}
        },
        "xaxis": {
            "title": "IS PF (In-Sample Profit Factor)",
            "gridcolor": "#333",
            "zerolinecolor": "#555",
            "range": [0, max_x]
        },
        "yaxis": {
            "title": "OOS PF (Out-of-Sample Profit Factor)",
            "gridcolor": "#333",
            "zerolinecolor": "#555",
            "range": [0, max_y]
        },
        "paper_bgcolor": "#16213e",
        "plot_bgcolor": "#1a1a2e",
        "font": {"color": "#eee"},
        "legend": {
            "x": 0.02,
            "y": 0.98,
            "bgcolor": "rgba(0,0,0,0.5)"
        },
        "hovermode": "closest",
        "annotations": [{
            "x": max_x * 0.8,
            "y": 0.5 * max_x * 0.8,
            "text": "WFE = 50%",
            "showarrow": False,
            "font": {"color": "#ffc107", "size": 12}
        }]
    }

    # Generate chart HTML
    chart_id = "wfo-scatter-chart"
    traces_json = json.dumps(traces)
    layout_json = json.dumps(layout)

    return f"""
    <div id="{chart_id}" style="width: 100%; height: 500px;"></div>
    <script>
        Plotly.newPlot('{chart_id}', {traces_json}, {layout_json}, {{responsive: true}});
    </script>
    """


def _build_is_oos_table(result: "OptimizationResult") -> str:
    """Build IS vs OOS comparison table with all trials.

    Args:
        result: OptimizationResult

    Returns:
        HTML string for metrics table
    """
    if not result.trials:
        return '<p class="no-data">No trial data available</p>'

    # Find best trial for highlighting
    best_trial_num = -1
    accepted = [t for t in result.trials if t.accepted]
    if accepted:
        best_trial = max(accepted, key=lambda t: t.median_oos_pf)
        best_trial_num = best_trial.trial_number

    rows = []
    for trial in result.trials:
        # Calculate IS PF from WFE
        is_pf = trial.median_oos_pf / trial.wfe if trial.wfe > 0 else 0

        # Format params for display
        params_str = ", ".join(f"{k}={v}" for k, v in trial.params.items())

        # Status formatting
        status_class = "status-accepted" if trial.accepted else "status-rejected"
        status_text = "Accepted" if trial.accepted else "Rejected"

        # Row class for best trial
        row_class = "best-row" if trial.trial_number == best_trial_num else ""

        rows.append(f"""
        <tr class="{row_class}">
            <td>{trial.trial_number}</td>
            <td style="text-align: left; font-size: 12px;">{params_str}</td>
            <td>{is_pf:.2f}</td>
            <td>{trial.median_oos_pf:.2f}</td>
            <td>{trial.wfe:.2%}</td>
            <td>{trial.valid_windows}/{trial.total_windows}</td>
            <td class="{status_class}">{status_text}</td>
        </tr>
        """)

    return f"""
    <table class="metrics-table">
        <thead>
            <tr>
                <th>Trial</th>
                <th>Parameters</th>
                <th>IS PF</th>
                <th>OOS PF</th>
                <th>WFE</th>
                <th>Valid Windows</th>
                <th>Status</th>
            </tr>
        </thead>
        <tbody>
            {''.join(rows)}
        </tbody>
    </table>
    """


def _build_rejection_log(result: "OptimizationResult") -> str:
    """Build rejection log table with reasons.

    Args:
        result: OptimizationResult

    Returns:
        HTML string for rejection log table
    """
    rejected_trials = [t for t in result.trials if not t.accepted]

    if not rejected_trials:
        return '<p class="no-data">No rejected trials</p>'

    rows = []
    for trial in rejected_trials:
        params_str = ", ".join(f"{k}={v}" for k, v in trial.params.items())
        rows.append(f"""
        <tr>
            <td>{trial.trial_number}</td>
            <td style="font-size: 12px;">{params_str}</td>
            <td>{trial.wfe:.2%}</td>
            <td>{trial.valid_windows}/{trial.total_windows}</td>
            <td class="rejection-reason">{trial.rejection_reason}</td>
        </tr>
        """)

    return f"""
    <table class="rejection-table">
        <thead>
            <tr>
                <th>Trial</th>
                <th>Parameters</th>
                <th>WFE</th>
                <th>Valid Windows</th>
                <th>Rejection Reason</th>
            </tr>
        </thead>
        <tbody>
            {''.join(rows)}
        </tbody>
    </table>
    """


def _build_best_params_section(result: "OptimizationResult") -> str:
    """Build best parameters section with copy-friendly JSON.

    Args:
        result: OptimizationResult

    Returns:
        HTML string for best params section
    """
    if not result.best_params:
        return '<p class="no-data">No accepted parameters found</p>'

    # Format JSON with indentation
    params_json = json.dumps(result.best_params, indent=2, sort_keys=True)

    return f"""
    <div class="best-params-container">
        <div class="best-params-header">
            <span style="color: var(--accent-blue); font-weight: bold;">Best Performing Configuration</span>
            <button class="copy-btn" onclick="copyParams()">Copy JSON</button>
        </div>

        <div class="best-params-metrics">
            <div class="metric-box">
                <div class="metric-label">Best WFE</div>
                <div class="metric-value">{result.best_wfe:.2%}</div>
            </div>
            <div class="metric-box">
                <div class="metric-label">Best OOS PF</div>
                <div class="metric-value">{result.best_oos_pf:.2f}</div>
            </div>
            <div class="metric-box">
                <div class="metric-label">Study Name</div>
                <div class="metric-value" style="font-size: 14px;">{result.study_name}</div>
            </div>
        </div>

        <div class="json-block">{params_json}</div>
    </div>
    """


def get_optimization_metrics(result: "OptimizationResult") -> dict:
    """Extract metrics dict from optimization result for export.

    Returns a flat dict suitable for JSON serialization and markdown table generation.

    Args:
        result: OptimizationResult from WalkForwardOptimizer

    Returns:
        Dict with optimization metrics
    """
    metrics = {
        "strategy_name": result.strategy_name,
        "regime": result.regime,
        "study_name": result.study_name,
        "total_trials": result.total_trials,
        "accepted_trials": result.accepted_trials,
        "rejected_trials": result.rejected_trials,
        "best_wfe": float(result.best_wfe) if result.best_wfe else 0.0,
        "best_oos_pf": float(result.best_oos_pf) if result.best_oos_pf else 0.0,
        "best_params": result.best_params if result.best_params else {},
    }

    # Calculate acceptance rate
    if result.total_trials > 0:
        metrics["acceptance_rate"] = result.accepted_trials / result.total_trials
    else:
        metrics["acceptance_rate"] = 0.0

    return metrics
