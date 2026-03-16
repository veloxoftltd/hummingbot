# Phase 9: Comprehensive Reporting - Research

**Researched:** 2026-03-16
**Domain:** Report generation, quantstats integration, multi-format exports
**Confidence:** HIGH

## Summary

Phase 9 focuses on generating professional-grade reports consolidating all backtesting results. The core component is quantstats integration for HTML tear sheets with 70+ metrics. The project already has a solid HTML report generation pattern established in comparison_report.py, optimization_report.py, and stress_test_report.py - Phase 9 extends this with quantstats tear sheets, multi-format exports (HTML/markdown/JSON), an index page linking all reports, and regime-aware performance breakdowns.

Key insight: quantstats library handles the heavy lifting for 70+ metrics calculation and visualization (REPORT-02 satisfied by library). The implementation focuses on data format conversion (equity curve to daily returns), buy-and-hold benchmark calculation, and integration with existing report infrastructure.

**Primary recommendation:** Use quantstats.reports.html() with benchmark=buy_and_hold_returns, extend existing report modules with export_markdown() and export_json() functions, create ReportIndexGenerator class to auto-generate index.html linking all reports.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- Standalone HTML tear sheet per strategy using `quantstats.reports.html()`
- Benchmark: buy-and-hold of the traded asset (not BTC)
- Include full monthly/yearly return tables and heatmaps (not charts-only)
- Output path: `data/reports/{strategy}_{date}.html`
- Leverage quantstats' built-in 70+ metrics (REPORT-02 satisfied by library)
- Generate `index.html` that links to all reports (comparison, optimization, stress, tearsheets)
- Index shows summary metrics (Sharpe, PnL, drawdown) inline before link to full report
- Regenerate index automatically whenever any report is created
- Bidirectional linking: each report has "Related Reports" section linking to index and peers
- Auto-generate triad of files: `.html` + `.md` + `.json` for each report
- Markdown contains tables + summary text (not embedded images)
- JSON contains raw metrics for programmatic access
- All three files saved in same folder: `data/reports/`
- Separate equity curves per regime (trending-only and ranging-only side-by-side)
- Full metrics breakdown per regime: Sharpe, PF, win rate, drawdown for each
- ADX histogram showing distribution of values during trading periods
- Regime classification based on ADX at entry time (not position duration)
- Uses established ADX 25 threshold (from prior phases)

### Claude's Discretion
- Exact HTML styling for index page (follow existing dark theme pattern)
- ADX histogram bin size and styling
- Markdown table formatting details
- JSON schema structure for raw metrics export

### Deferred Ideas (OUT OF SCOPE)
None - discussion stayed within phase scope
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| REPORT-01 | User can generate HTML tear sheet with quantstats | quantstats.reports.html() with returns series and benchmark |
| REPORT-02 | Report includes 70+ performance metrics | quantstats library provides 60+ stats functions, full tearsheet contains all |
| REPORT-03 | Report shows regime-aware analysis (trending vs ranging) | Reuse regime breakdown from comparison_report.py, add per-regime equity curves |
| REPORT-04 | User can export comparison results to markdown/HTML | Extend existing report modules with export_markdown()/export_json() functions |
</phase_requirements>

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| quantstats | 0.0.81 | Performance metrics, tear sheets | Industry standard for portfolio analytics, 70+ built-in metrics |
| tabulate | 0.9.0 | Markdown table generation | Already in setup.py, pandas.to_markdown() depends on it |
| pandas | 2.3.2 | Data manipulation, returns calculation | Project standard |
| numpy | 2.2.6 | Numerical operations | Project standard |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| plotly | (CDN) | Interactive charts in HTML | Already used in optimization_report.py, stress_test_report.py |
| json | stdlib | JSON export | Raw metrics export |
| pathlib | stdlib | File path handling | Report file management |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| quantstats | Custom metrics | quantstats provides 60+ metrics tested against industry standards |
| tabulate | pandas.to_string() | tabulate offers markdown format directly |
| Plotly CDN | matplotlib PNG | Plotly is interactive, already established pattern |

**Installation:**
```bash
pip install quantstats>=0.0.81
# tabulate already in setup.py
```

## Architecture Patterns

### Recommended Project Structure
```
controllers/portfolio_management/
    comparison_report.py     # EXTEND with export_markdown(), export_json()
    optimization_report.py   # EXTEND with export_markdown(), export_json()
    stress_test_report.py    # EXTEND with export_markdown(), export_json()
    tearsheet_report.py      # NEW - quantstats integration
    report_index.py          # NEW - index.html generation
    report_exporter.py       # NEW - unified export logic

data/reports/
    {strategy}_{date}.html   # quantstats tearsheet
    {strategy}_{date}.md     # markdown summary
    {strategy}_{date}.json   # raw metrics
    comparison_{date}.html   # strategy comparison
    optimization_{date}.html # WFO results
    stress_{date}.html       # stress test results
    index.html               # links to all reports
```

### Pattern 1: Quantstats Tearsheet Generation
**What:** Convert equity curve to daily returns, generate buy-and-hold benchmark, call quantstats.reports.html()
**When to use:** REPORT-01 - generating tearsheet for any strategy
**Example:**
```python
# Source: quantstats documentation + project context
import quantstats as qs
import pandas as pd

def generate_tearsheet(
    equity_curve: pd.DataFrame,
    strategy_name: str,
    output_path: Path,
) -> Path:
    """Generate quantstats HTML tearsheet.

    Args:
        equity_curve: DataFrame with timestamp, cumulative_returns columns
        strategy_name: Name for report title
        output_path: Path for HTML output

    Returns:
        Path to generated file
    """
    # Convert equity curve to daily returns
    # equity_curve has cumulative returns, need daily returns
    equity_series = equity_curve.set_index("timestamp")["cumulative_returns"]
    daily_returns = equity_series.pct_change().dropna()

    # Create buy-and-hold benchmark from same price data
    # Use first day's value as base, calculate return at each point
    benchmark_returns = _calculate_buy_and_hold_returns(equity_curve)

    # Generate quantstats HTML tearsheet
    qs.reports.html(
        returns=daily_returns,
        benchmark=benchmark_returns,
        title=f"{strategy_name} Tearsheet",
        output=str(output_path),
        download_filename=f"{strategy_name}_tearsheet.html",
    )

    return output_path
```

### Pattern 2: Multi-Format Export (Triad Pattern)
**What:** Generate HTML + markdown + JSON for each report type
**When to use:** REPORT-04 - exporting any report type
**Example:**
```python
# Source: project patterns from existing reports
from pathlib import Path
from typing import Dict, Any
import json

def export_report_triad(
    report_data: Dict[str, Any],
    base_path: Path,
    report_type: str,
) -> Dict[str, Path]:
    """Export report in three formats: HTML, markdown, JSON.

    Args:
        report_data: Structured report content
        base_path: Base path without extension (e.g., data/reports/strategy_2026-03-16)
        report_type: Type identifier (comparison, optimization, stress, tearsheet)

    Returns:
        Dict mapping format to output path
    """
    paths = {}

    # HTML (existing function)
    html_path = Path(f"{base_path}.html")
    _generate_html(report_data, html_path)
    paths["html"] = html_path

    # Markdown (tables + summary)
    md_path = Path(f"{base_path}.md")
    _generate_markdown(report_data, md_path)
    paths["md"] = md_path

    # JSON (raw metrics)
    json_path = Path(f"{base_path}.json")
    _generate_json(report_data, json_path)
    paths["json"] = json_path

    # Trigger index regeneration
    regenerate_report_index()

    return paths
```

### Pattern 3: Report Index Auto-Generation
**What:** Scan data/reports/ directory, build index.html with inline metrics
**When to use:** After any report generation
**Example:**
```python
# Source: project patterns
from pathlib import Path
import json
from datetime import datetime

def regenerate_report_index(reports_dir: Path = Path("data/reports")) -> Path:
    """Scan reports directory and regenerate index.html.

    Extracts summary metrics from .json files for inline display.
    """
    reports = []

    for json_file in reports_dir.glob("*.json"):
        with open(json_file) as f:
            data = json.load(f)

        html_file = json_file.with_suffix(".html")
        if html_file.exists():
            reports.append({
                "name": data.get("strategy_name", json_file.stem),
                "type": data.get("report_type", "unknown"),
                "date": data.get("date", ""),
                "sharpe": data.get("sharpe_ratio", 0),
                "pnl_pct": data.get("net_pnl_pct", 0),
                "max_dd": data.get("max_drawdown_pct", 0),
                "html_path": html_file.name,
            })

    # Sort by date descending
    reports.sort(key=lambda r: r["date"], reverse=True)

    # Generate index HTML
    index_path = reports_dir / "index.html"
    _write_index_html(reports, index_path)

    return index_path
```

### Pattern 4: Regime-Aware Metrics Breakdown
**What:** Calculate and display separate metrics for trending vs ranging periods
**When to use:** REPORT-03 - regime analysis section
**Example:**
```python
# Source: comparison_report.py _calculate_regime_breakdown pattern
def calculate_regime_metrics(
    trades: pd.DataFrame,
    features: pd.DataFrame,
    adx_threshold: float = 25.0,
) -> Dict[str, Dict[str, float]]:
    """Calculate full metrics breakdown by regime.

    Args:
        trades: DataFrame with timestamp, pnl, returns columns
        features: DataFrame with timestamp, ADX_14 columns
        adx_threshold: ADX threshold for trending/ranging classification

    Returns:
        Dict with "trending" and "ranging" keys, each containing
        sharpe, profit_factor, win_rate, max_drawdown metrics
    """
    # Merge trades with ADX at entry time
    merged = pd.merge_asof(
        trades.sort_values("timestamp"),
        features[["timestamp", "ADX_14"]].sort_values("timestamp"),
        on="timestamp",
        direction="backward",
    )

    trending_trades = merged[merged["ADX_14"] >= adx_threshold]
    ranging_trades = merged[merged["ADX_14"] < adx_threshold]

    return {
        "trending": _calculate_metrics(trending_trades),
        "ranging": _calculate_metrics(ranging_trades),
    }
```

### Anti-Patterns to Avoid
- **External CSS/JS dependencies:** Keep reports standalone (inline CSS, Plotly CDN only)
- **Hardcoded paths:** Use Path objects and configurable base directories
- **Missing index regeneration:** Always call regenerate_report_index() after generating any report
- **Wrong returns format:** quantstats expects daily returns (decimal), not cumulative returns

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| 70+ performance metrics | Custom metric calculations | quantstats.stats.* | Tested against industry standards, handles edge cases |
| Monthly returns heatmap | Manual heatmap rendering | quantstats.reports.html() | Built-in visualization with proper formatting |
| Sharpe/Sortino/Calmar | Custom ratio calculations | quantstats.stats.sharpe/sortino/calmar | Handles annualization, period adjustments |
| Markdown tables | String concatenation | pandas.DataFrame.to_markdown() | Proper alignment, escaping, formatting |
| JSON serialization | Manual dict building | json.dumps with custom encoder | Handles Decimal, numpy types |

**Key insight:** quantstats calculates metrics professionally - don't replicate what the library already does well. Focus implementation effort on data format conversion and report integration.

## Common Pitfalls

### Pitfall 1: Wrong Returns Format for quantstats
**What goes wrong:** Passing cumulative returns or equity values instead of daily returns
**Why it happens:** Hummingbot backtesting produces equity curves, not return series
**How to avoid:** Always convert using pct_change(): `daily_returns = equity.pct_change().dropna()`
**Warning signs:** Sharpe ratios in thousands, impossible metrics values

### Pitfall 2: Benchmark Period Mismatch
**What goes wrong:** Strategy and benchmark have different date ranges, causing NaN/wrong comparisons
**Why it happens:** quantstats requires aligned date indices
**How to avoid:** Use `match_dates=True` in qs.reports.html(), or pre-align indices
**Warning signs:** "ValueError: Index length mismatch" or missing benchmark comparison

### Pitfall 3: Missing quantstats Dependency
**What goes wrong:** ImportError at runtime, conditional import not handled
**Why it happens:** quantstats not in setup.py install_requires
**How to avoid:** Add quantstats>=0.0.81 to setup.py, use try/except for graceful fallback
**Warning signs:** Tests pass locally but fail in CI

### Pitfall 4: Index Not Regenerated
**What goes wrong:** New reports not appearing in index, stale links
**Why it happens:** Forgot to call regenerate_report_index() after generation
**How to avoid:** Call regenerate at end of every report generation function
**Warning signs:** index.html shows outdated report list

### Pitfall 5: Decimal/Float JSON Serialization
**What goes wrong:** "Object of type Decimal is not JSON serializable"
**Why it happens:** Hummingbot uses Decimal for precision, json.dumps doesn't handle it
**How to avoid:** Use custom encoder: `json.dumps(data, cls=DecimalEncoder, default=str)`
**Warning signs:** TypeError on json.dumps()

## Code Examples

Verified patterns from project codebase:

### Converting Equity Curve to Daily Returns
```python
# Source: project patterns + quantstats requirements
def equity_curve_to_returns(equity_curve: pd.DataFrame) -> pd.Series:
    """Convert cumulative equity curve to daily returns series.

    Args:
        equity_curve: DataFrame with timestamp, cumulative_returns columns

    Returns:
        pd.Series with datetime index and decimal returns
    """
    # Set timestamp as index
    df = equity_curve.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
    df = df.set_index("timestamp")

    # Calculate daily returns from cumulative
    # cumulative_returns is running total PnL
    # Need to add initial capital, then pct_change
    initial_capital = 1000  # Normalize to $1000
    equity = df["cumulative_returns"] + initial_capital
    daily_returns = equity.pct_change().dropna()

    return daily_returns
```

### Buy-and-Hold Benchmark Calculation
```python
# Source: quantstats benchmarking pattern
def calculate_buy_and_hold_benchmark(
    candles: pd.DataFrame,
    start_ts: int,
    end_ts: int,
) -> pd.Series:
    """Calculate buy-and-hold returns for the traded asset.

    Args:
        candles: OHLCV DataFrame with timestamp, close columns
        start_ts: Start timestamp in milliseconds
        end_ts: End timestamp in milliseconds

    Returns:
        pd.Series of daily returns for buy-and-hold strategy
    """
    # Filter to period
    mask = (candles["timestamp"] >= start_ts) & (candles["timestamp"] <= end_ts)
    period_candles = candles[mask].copy()

    # Convert to datetime index
    period_candles["date"] = pd.to_datetime(period_candles["timestamp"], unit="ms")
    period_candles = period_candles.set_index("date")

    # Daily close prices, calculate returns
    daily_close = period_candles["close"].resample("D").last().dropna()
    benchmark_returns = daily_close.pct_change().dropna()

    return benchmark_returns
```

### Dark Theme CSS (Existing Pattern)
```css
/* Source: comparison_report.py, optimization_report.py, stress_test_report.py */
:root {
    --bg-primary: #1a1a2e;
    --bg-secondary: #16213e;
    --text-primary: #eee;
    --text-secondary: #aaa;
    --accent-green: #00c853;
    --accent-red: #ff5252;
    --accent-blue: #2196f3;
    --accent-yellow: #ffc107;
}
```

### Markdown Export Pattern
```python
# Source: tabulate + pandas patterns
def generate_markdown_report(
    metrics: Dict[str, float],
    title: str,
    output_path: Path,
) -> Path:
    """Generate markdown report with tables.

    Args:
        metrics: Dict of metric_name -> value
        title: Report title
        output_path: Output file path

    Returns:
        Path to generated file
    """
    lines = [
        f"# {title}",
        "",
        f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "## Performance Metrics",
        "",
    ]

    # Build metrics table using pandas
    df = pd.DataFrame([
        {"Metric": k, "Value": _format_metric(v)}
        for k, v in metrics.items()
    ])

    lines.append(df.to_markdown(index=False))
    lines.append("")

    output_path.write_text("\n".join(lines), encoding="utf-8")
    return output_path
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Manual Sharpe calculation | quantstats.stats.sharpe() | Always available | Correct annualization, edge cases handled |
| PNG charts in HTML | Plotly CDN interactive | 2024+ project pattern | Interactive zoom, hover, responsive |
| Single HTML output | Triad (HTML+MD+JSON) | Phase 9 | Multi-format access, programmatic consumption |

**Deprecated/outdated:**
- matplotlib static PNGs in HTML: replaced by Plotly interactive charts
- External CSS files: replaced by inline CSS for standalone reports

## Open Questions

1. **quantstats periods_per_year for crypto**
   - What we know: Default is 252 (trading days). Crypto trades 24/7/365.
   - What's unclear: Should we use 365 for daily crypto data?
   - Recommendation: Use `periods_per_year=365` for crypto strategies, document clearly

2. **Large equity curves performance**
   - What we know: quantstats renders full HTML with all charts
   - What's unclear: Performance with 100k+ data points
   - Recommendation: Resample to daily for tearsheet generation, keep full resolution for metrics

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 7.x + pytest-asyncio |
| Config file | pytest.ini |
| Quick run command | `pytest test/controllers/portfolio_management/test_tearsheet_report.py -x` |
| Full suite command | `pytest test/controllers/portfolio_management/ -v` |

### Phase Requirements -> Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| REPORT-01 | Generate quantstats tearsheet | unit | `pytest test/controllers/portfolio_management/test_tearsheet_report.py::test_tearsheet_html_generated -x` | Wave 0 |
| REPORT-02 | 70+ metrics in tearsheet | unit | `pytest test/controllers/portfolio_management/test_tearsheet_report.py::test_contains_70_metrics -x` | Wave 0 |
| REPORT-03 | Regime-aware breakdown | unit | `pytest test/controllers/portfolio_management/test_tearsheet_report.py::test_regime_breakdown -x` | Wave 0 |
| REPORT-04 | Export to markdown/HTML | unit | `pytest test/controllers/portfolio_management/test_report_exporter.py -x` | Wave 0 |

### Sampling Rate
- **Per task commit:** `pytest test/controllers/portfolio_management/test_tearsheet_report.py -x`
- **Per wave merge:** `pytest test/controllers/portfolio_management/ -v`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `test/controllers/portfolio_management/test_tearsheet_report.py` - covers REPORT-01, REPORT-02
- [ ] `test/controllers/portfolio_management/test_report_exporter.py` - covers REPORT-04
- [ ] `test/controllers/portfolio_management/test_report_index.py` - covers index generation
- [ ] Add quantstats>=0.0.81 to setup.py install_requires

## Sources

### Primary (HIGH confidence)
- [quantstats GitHub](https://github.com/ranaroussi/quantstats) - API documentation, usage examples
- [quantstats PyPI](https://pypi.org/project/quantstats/) - version 0.0.81 current
- comparison_report.py - existing HTML generation pattern, CSS variables
- optimization_report.py - Plotly CDN pattern, dark theme CSS
- stress_test_report.py - metrics formatting, confidence band pattern

### Secondary (MEDIUM confidence)
- [QuantStats analysis article](https://medium.com/@elvis.thierry/analyze-risk-and-performance-with-quantstats-a-comprehensive-framework-for-portfolio-evaluation-633fd7e86093) - usage patterns
- [Sling Academy quantstats guide](https://www.slingacademy.com/article/exploring-basic-performance-metrics-with-quantstats/) - returns format guidance

### Tertiary (LOW confidence)
- None - all findings verified with primary sources

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH - quantstats well-documented, tabulate already in project
- Architecture: HIGH - extends existing proven report patterns
- Pitfalls: HIGH - common issues documented in quantstats issues and articles

**Research date:** 2026-03-16
**Valid until:** 2026-04-16 (30 days - stable library, established patterns)
