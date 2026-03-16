"""Report index generation and bidirectional linking.

Creates an index.html page linking all generated reports with inline metrics.
Provides bidirectional linking between reports and index.

Per CONTEXT.md:
- Index shows summary metrics inline before link to full report
- Follow existing dark theme pattern
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Dark theme CSS (consistent with stress_test_report.py)
DARK_THEME_CSS = """
:root {
    --bg-primary: #1a1a2e;
    --bg-secondary: #16213e;
    --text-primary: #eee;
    --accent-green: #00c853;
    --accent-red: #ff5252;
    --accent-blue: #2196f3;
}

body {
    font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
    background-color: var(--bg-primary);
    color: var(--text-primary);
    margin: 0;
    padding: 20px;
    line-height: 1.6;
}

h1 {
    color: var(--accent-blue);
    border-bottom: 2px solid var(--bg-secondary);
    padding-bottom: 10px;
}

h2 {
    color: var(--accent-blue);
    margin-top: 30px;
}

.summary {
    background-color: var(--bg-secondary);
    padding: 15px;
    border-radius: 8px;
    margin-bottom: 20px;
}

.report-group {
    margin-bottom: 30px;
}

table {
    width: 100%;
    border-collapse: collapse;
    background-color: var(--bg-secondary);
    border-radius: 8px;
    overflow: hidden;
}

th, td {
    padding: 12px 15px;
    text-align: left;
    border-bottom: 1px solid #333;
}

th {
    background-color: rgba(33, 150, 243, 0.2);
    color: var(--accent-blue);
}

tr:hover {
    background-color: rgba(255, 255, 255, 0.05);
}

a {
    color: var(--accent-blue);
    text-decoration: none;
}

a:hover {
    text-decoration: underline;
}

.positive {
    color: var(--accent-green);
}

.negative {
    color: var(--accent-red);
}

footer {
    margin-top: 40px;
    padding-top: 20px;
    border-top: 1px solid #333;
    text-align: center;
    color: #888;
    font-size: 0.9em;
}

.related-reports {
    margin-top: 40px;
    padding-top: 20px;
    border-top: 1px solid #333;
}

.related-links a {
    color: var(--accent-blue);
    text-decoration: none;
    margin: 0 10px;
}

.related-links a:hover {
    text-decoration: underline;
}
"""

# Report type display names
REPORT_TYPE_NAMES = {
    "tearsheet": "Tearsheets",
    "comparison": "Strategy Comparisons",
    "optimization": "Optimization Reports",
    "stress": "Stress Tests",
}


def scan_reports(reports_dir: Path) -> List[Dict[str, Any]]:
    """Scan reports directory for JSON metadata files.

    Args:
        reports_dir: Path to the reports directory

    Returns:
        List of report metadata dicts with: name, type, date, sharpe, pnl_pct, max_dd, html_path
    """
    reports_dir = Path(reports_dir)
    reports = []

    if not reports_dir.exists():
        return reports

    for json_file in reports_dir.glob("*.json"):
        try:
            with open(json_file, "r", encoding="utf-8") as f:
                data = json.load(f)

            # Derive HTML path from JSON path
            html_path = json_file.with_suffix(".html")

            report = {
                "name": json_file.stem,
                "type": data.get("report_type", "unknown"),
                "strategy_name": data.get("strategy_name", "Unknown"),
                "date": data.get("date", ""),
                "sharpe_ratio": data.get("sharpe_ratio"),
                "net_pnl_pct": data.get("net_pnl_pct"),
                "max_drawdown_pct": data.get("max_drawdown_pct"),
                "html_path": str(html_path.name) if html_path.exists() else None,
                "json_path": json_file.name,
            }
            reports.append(report)
        except (json.JSONDecodeError, IOError) as e:
            logger.warning(f"Failed to read report metadata from {json_file}: {e}")
            continue

    return reports


def _format_metric(value: Optional[float], is_percentage: bool = False, invert: bool = False) -> str:
    """Format a metric value with color coding.

    Args:
        value: The metric value
        is_percentage: If True, multiply by 100 and add % sign
        invert: If True, negative is good (like drawdown)

    Returns:
        HTML-formatted string with color class
    """
    if value is None:
        return '<span class="neutral">N/A</span>'

    if is_percentage:
        display_value = f"{value * 100:.2f}%"
    else:
        display_value = f"{value:.2f}"

    # Determine if this is positive or negative
    is_positive = value > 0 if not invert else value < 0

    css_class = "positive" if is_positive else "negative" if value != 0 else "neutral"
    return f'<span class="{css_class}">{display_value}</span>'


def regenerate_report_index(reports_dir: Path = Path("data/reports")) -> Path:
    """Regenerate the report index page.

    Scans for all report JSON files, groups by type, and creates index.html
    with inline metrics.

    Args:
        reports_dir: Path to the reports directory

    Returns:
        Path to the generated index.html
    """
    reports_dir = Path(reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)

    # Scan all reports
    reports = scan_reports(reports_dir)

    # Group reports by type
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for report in reports:
        report_type = report["type"]
        if report_type not in grouped:
            grouped[report_type] = []
        grouped[report_type].append(report)

    # Sort each group by date (newest first)
    for report_type in grouped:
        grouped[report_type].sort(key=lambda x: x.get("date", ""), reverse=True)

    # Calculate summary
    total_reports = len(reports)
    date_range = ""
    if reports:
        dates = [r.get("date", "") for r in reports if r.get("date")]
        if dates:
            min_date = min(dates)
            max_date = max(dates)
            date_range = f"{min_date} to {max_date}"

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Build HTML
    html_parts = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '    <meta charset="UTF-8">',
        '    <meta name="viewport" content="width=device-width, initial-scale=1.0">',
        "    <title>Backtesting Reports Index</title>",
        f"    <style>{DARK_THEME_CSS}</style>",
        "</head>",
        "<body>",
        "    <h1>Backtesting Reports</h1>",
        '    <div class="summary">',
        f"        <p><strong>Generated:</strong> {timestamp}</p>",
        f"        <p><strong>Total:</strong> {total_reports} reports</p>",
    ]

    if date_range:
        html_parts.append(f"        <p><strong>Date Range:</strong> {date_range}</p>")

    html_parts.append("    </div>")

    # Add sections for each report type
    for report_type in ["tearsheet", "comparison", "optimization", "stress"]:
        if report_type not in grouped:
            continue

        type_reports = grouped[report_type]
        type_name = REPORT_TYPE_NAMES.get(report_type, report_type.title())

        html_parts.extend([
            '    <section class="report-group">',
            f"        <h2>{type_name}</h2>",
            "        <table>",
            "            <thead>",
            "                <tr>",
            "                    <th>Strategy</th>",
            "                    <th>Date</th>",
            "                    <th>Sharpe</th>",
            "                    <th>Net PnL</th>",
            "                    <th>Max DD</th>",
            "                    <th>Link</th>",
            "                </tr>",
            "            </thead>",
            "            <tbody>",
        ])

        for report in type_reports:
            sharpe_html = _format_metric(report.get("sharpe_ratio"))
            pnl_html = _format_metric(report.get("net_pnl_pct"), is_percentage=True)
            dd_html = _format_metric(report.get("max_drawdown_pct"), is_percentage=True, invert=True)

            link_html = (
                f'<a href="{report["html_path"]}">View Report</a>'
                if report.get("html_path")
                else "No HTML"
            )

            html_parts.extend([
                "                <tr>",
                f'                    <td>{report.get("strategy_name", "Unknown")}</td>',
                f'                    <td>{report.get("date", "N/A")}</td>',
                f"                    <td>{sharpe_html}</td>",
                f"                    <td>{pnl_html}</td>",
                f"                    <td>{dd_html}</td>",
                f"                    <td>{link_html}</td>",
                "                </tr>",
            ])

        html_parts.extend([
            "            </tbody>",
            "        </table>",
            "    </section>",
        ])

    # Add footer
    html_parts.extend([
        "    <footer>Generated by Hummingbot Reporting Framework</footer>",
        "</body>",
        "</html>",
    ])

    # Write index file
    index_path = reports_dir / "index.html"
    index_path.write_text("\n".join(html_parts), encoding="utf-8")

    # Add related reports sections to all HTML files
    for json_file in reports_dir.glob("*.json"):
        html_path = json_file.with_suffix(".html")
        if html_path.exists() and html_path.name != "index.html":
            try:
                add_related_reports_section(html_path, reports_dir)
            except Exception as e:
                logger.warning(f"Failed to add related reports to {html_path}: {e}")

    return index_path


def add_related_reports_section(
    report_path: Path,
    reports_dir: Path = Path("data/reports"),
) -> None:
    """Add a 'Related Reports' section to an HTML report file.

    Inserts links to the index and to reports of the same type before </body>.

    Args:
        report_path: Path to the HTML report file
        reports_dir: Path to the reports directory
    """
    report_path = Path(report_path)
    reports_dir = Path(reports_dir)

    if not report_path.exists():
        return

    content = report_path.read_text(encoding="utf-8")

    # Check if section already exists
    if "Related Reports" in content:
        return

    # Find report metadata for this file
    json_path = report_path.with_suffix(".json")
    current_type = None
    if json_path.exists():
        try:
            with open(json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                current_type = data.get("report_type")
        except (json.JSONDecodeError, IOError):
            pass

    # Scan for related reports
    reports = scan_reports(reports_dir)
    related_reports = []

    for report in reports:
        # Skip this report
        if report["name"] == report_path.stem:
            continue
        # Include if same type
        if current_type and report.get("type") == current_type:
            if report.get("html_path"):
                related_reports.append(report)

    # Build related section HTML
    related_html_parts = [
        '    <section class="related-reports">',
        "        <h2>Related Reports</h2>",
        '        <div class="related-links">',
        '            <a href="index.html">Back to Index</a>',
    ]

    for report in related_reports[:5]:  # Limit to 5 related reports
        related_html_parts.append(
            f'            <span>|</span> <a href="{report["html_path"]}">{report["strategy_name"]}</a>'
        )

    related_html_parts.extend([
        "        </div>",
        "    </section>",
    ])

    related_section = "\n".join(related_html_parts)

    # Insert before </body>
    if "</body>" in content:
        content = content.replace("</body>", f"{related_section}\n</body>")
        report_path.write_text(content, encoding="utf-8")
