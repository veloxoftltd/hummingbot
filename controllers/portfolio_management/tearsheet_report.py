"""
Tearsheet Report Generator

Generates professional-grade HTML tear sheets using quantstats library.
Provides 70+ performance metrics with buy-and-hold benchmark comparison.

Usage:
    from controllers.portfolio_management.tearsheet_report import generate_tearsheet

    result = generate_tearsheet(
        equity_curve=backtest_result.equity_curve,
        strategy_name="My Strategy",
        output_path=Path("data/reports/my_strategy_2024-01-01.html"),
        candles=historical_candles  # Optional: for benchmark
    )
"""
import json
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd
import quantstats as qs


def equity_curve_to_returns(equity_curve: pd.DataFrame) -> pd.Series:
    """
    Convert cumulative returns to daily returns series.

    Takes an equity curve DataFrame with timestamp (ms) and cumulative_returns columns,
    and converts it to a pandas Series of daily percentage returns suitable for quantstats.

    Args:
        equity_curve: DataFrame with columns:
            - timestamp: int (milliseconds since epoch)
            - cumulative_returns: float (cumulative return, e.g., 0.15 = 15% gain)

    Returns:
        pd.Series with datetime index and daily percentage returns
    """
    if equity_curve.empty:
        return pd.Series(dtype=float)

    # Copy to avoid modifying original
    df = equity_curve.copy()

    # Convert timestamp from milliseconds to datetime
    df["datetime"] = pd.to_datetime(df["timestamp"], unit="ms")

    # Normalize to base value (1000) for percentage calculation
    # cumulative_returns of 0.10 means 10% gain, so equity = 1000 * (1 + 0.10)
    df["equity"] = 1000 * (1 + df["cumulative_returns"])

    # Set datetime as index
    df = df.set_index("datetime")

    # Calculate daily returns using percentage change
    returns = df["equity"].pct_change().dropna()

    # Name the series for quantstats
    returns.name = "Strategy"

    return returns


def calculate_buy_and_hold_benchmark(
    candles: pd.DataFrame,
    start_ts: int,
    end_ts: int
) -> pd.Series:
    """
    Calculate buy-and-hold benchmark returns from candle close prices.

    Filters candles to the specified date range and calculates daily returns
    from close prices.

    Args:
        candles: DataFrame with columns:
            - timestamp: int (milliseconds since epoch)
            - close: float (close price)
        start_ts: Start timestamp in milliseconds
        end_ts: End timestamp in milliseconds

    Returns:
        pd.Series with datetime index and daily percentage returns
    """
    if candles.empty:
        return pd.Series(dtype=float)

    # Copy and filter to date range
    df = candles.copy()
    df = df[(df["timestamp"] >= start_ts) & (df["timestamp"] <= end_ts)]

    if df.empty:
        return pd.Series(dtype=float)

    # Convert timestamp to datetime
    df["datetime"] = pd.to_datetime(df["timestamp"], unit="ms")

    # Set datetime as index
    df = df.set_index("datetime")

    # Resample to daily (take last close price of each day)
    daily = df["close"].resample("D").last().dropna()

    # Calculate daily returns
    returns = daily.pct_change().dropna()

    # Name the series for quantstats
    returns.name = "Benchmark"

    return returns


def calculate_regime_metrics(
    trades: pd.DataFrame,
    features: pd.DataFrame,
    adx_threshold: float = 25.0,
) -> Dict[str, Dict[str, Any]]:
    """
    Calculate performance metrics separated by market regime (trending vs ranging).

    Uses ADX_14 at trade entry time to classify trades:
    - ADX >= threshold: Trending regime
    - ADX < threshold: Ranging regime

    For each regime, calculates:
    - sharpe_ratio: Annualized (sqrt(365) * mean/std of returns)
    - profit_factor: sum(positive_pnl) / abs(sum(negative_pnl))
    - win_rate: count(pnl > 0) / total_trades
    - max_drawdown: Maximum peak-to-trough decline in cumulative returns
    - trade_count: Number of trades in regime
    - total_pnl: Sum of PnL

    Args:
        trades: DataFrame with columns:
            - timestamp: int (milliseconds since epoch)
            - pnl: float (trade profit/loss)
            - returns: float (trade return as decimal)
        features: DataFrame with columns:
            - timestamp: int (milliseconds since epoch)
            - ADX_14: float (ADX indicator value)
        adx_threshold: ADX threshold for regime classification (default 25.0)

    Returns:
        Dict with "trending" and "ranging" keys, each containing metrics dict
    """
    if trades.empty or features.empty:
        empty_metrics = {
            "sharpe_ratio": 0.0,
            "profit_factor": 0.0,
            "win_rate": 0.0,
            "max_drawdown": 0.0,
            "trade_count": 0,
            "total_pnl": 0.0,
        }
        return {"trending": empty_metrics.copy(), "ranging": empty_metrics.copy()}

    # Make copies and ensure sorted
    trades_df = trades.copy().sort_values("timestamp").reset_index(drop=True)
    features_df = features.copy().sort_values("timestamp").reset_index(drop=True)

    # Merge trades with ADX using merge_asof (backward looking)
    merged = pd.merge_asof(  # causal-ok: report-only attribution, feeds no signal
        trades_df,
        features_df[["timestamp", "ADX_14"]],
        on="timestamp",
        direction="backward",
    )

    # Classify regimes
    merged["regime"] = np.where(merged["ADX_14"] >= adx_threshold, "trending", "ranging")

    # Calculate metrics for each regime
    result = {}
    for regime in ["trending", "ranging"]:
        regime_trades = merged[merged["regime"] == regime]

        if regime_trades.empty:
            result[regime] = {
                "sharpe_ratio": 0.0,
                "profit_factor": 0.0,
                "win_rate": 0.0,
                "max_drawdown": 0.0,
                "trade_count": 0,
                "total_pnl": 0.0,
            }
        else:
            # Basic counts
            trade_count = len(regime_trades)
            total_pnl = float(regime_trades["pnl"].sum())

            # Win rate
            winning_trades = (regime_trades["pnl"] > 0).sum()
            win_rate = float(winning_trades / trade_count) if trade_count > 0 else 0.0

            # Profit factor
            positive_pnl = regime_trades[regime_trades["pnl"] > 0]["pnl"].sum()
            negative_pnl = regime_trades[regime_trades["pnl"] < 0]["pnl"].sum()
            if negative_pnl < 0:
                profit_factor = float(positive_pnl / abs(negative_pnl))
            else:
                # No losing trades
                profit_factor = float(positive_pnl) if positive_pnl > 0 else 0.0

            # Sharpe ratio (annualized)
            returns = regime_trades["returns"]
            if len(returns) > 1 and returns.std() > 0:
                sharpe_ratio = float(returns.mean() / returns.std() * np.sqrt(365))
            else:
                sharpe_ratio = 0.0

            # Max drawdown
            cumulative = regime_trades["pnl"].cumsum()
            running_max = cumulative.cummax()
            drawdown = cumulative - running_max
            max_drawdown = float(drawdown.min()) if len(drawdown) > 0 else 0.0

            result[regime] = {
                "sharpe_ratio": sharpe_ratio,
                "profit_factor": profit_factor,
                "win_rate": win_rate,
                "max_drawdown": max_drawdown,
                "trade_count": trade_count,
                "total_pnl": total_pnl,
            }

    return result


def build_regime_equity_chart(
    trades: pd.DataFrame,
    features: pd.DataFrame,
    adx_threshold: float = 25.0,
) -> str:
    """
    Build side-by-side equity curve charts for trending and ranging regimes.

    Creates a Plotly figure with two subplots showing cumulative PnL for each regime.

    Args:
        trades: DataFrame with timestamp (ms) and pnl columns
        features: DataFrame with timestamp (ms) and ADX_14 columns
        adx_threshold: ADX threshold for regime classification (default 25.0)

    Returns:
        HTML string containing div and script for Plotly embedding
    """
    if trades.empty or features.empty:
        return '<div class="no-data">No data available for regime equity chart</div>'

    # Merge trades with ADX
    trades_df = trades.copy().sort_values("timestamp").reset_index(drop=True)
    features_df = features.copy().sort_values("timestamp").reset_index(drop=True)

    merged = pd.merge_asof(  # causal-ok: report-only attribution, feeds no signal
        trades_df,
        features_df[["timestamp", "ADX_14"]],
        on="timestamp",
        direction="backward",
    )

    merged["regime"] = np.where(merged["ADX_14"] >= adx_threshold, "trending", "ranging")

    # Build cumulative PnL for each regime
    trending_trades = merged[merged["regime"] == "trending"].copy()
    ranging_trades = merged[merged["regime"] == "ranging"].copy()

    # Create traces
    traces = []

    # Trending equity curve
    if not trending_trades.empty:
        trending_cum = trending_trades["pnl"].cumsum().tolist()
        traces.append({
            "x": list(range(1, len(trending_cum) + 1)),
            "y": trending_cum,
            "mode": "lines",
            "type": "scatter",
            "name": "Trending (ADX >= 25)",
            "line": {"color": "#00c853", "width": 2},
            "xaxis": "x",
            "yaxis": "y",
        })

    # Ranging equity curve
    if not ranging_trades.empty:
        ranging_cum = ranging_trades["pnl"].cumsum().tolist()
        traces.append({
            "x": list(range(1, len(ranging_cum) + 1)),
            "y": ranging_cum,
            "mode": "lines",
            "type": "scatter",
            "name": "Ranging (ADX < 25)",
            "line": {"color": "#2196f3", "width": 2},
            "xaxis": "x2",
            "yaxis": "y2",
        })

    # Layout for side-by-side subplots
    layout = {
        "title": {
            "text": "Equity Curves by Regime",
            "font": {"color": "#eee"},
        },
        "grid": {"rows": 1, "columns": 2, "pattern": "independent"},
        "xaxis": {
            "title": "Trending Trade #",
            "gridcolor": "#333",
            "domain": [0, 0.45],
        },
        "yaxis": {
            "title": "Cumulative PnL",
            "gridcolor": "#333",
        },
        "xaxis2": {
            "title": "Ranging Trade #",
            "gridcolor": "#333",
            "domain": [0.55, 1],
        },
        "yaxis2": {
            "title": "Cumulative PnL",
            "gridcolor": "#333",
            "anchor": "x2",
        },
        "paper_bgcolor": "#16213e",
        "plot_bgcolor": "#1a1a2e",
        "font": {"color": "#eee"},
        "legend": {
            "x": 0.5,
            "y": -0.15,
            "xanchor": "center",
            "orientation": "h",
        },
        "showlegend": True,
    }

    chart_id = "regime-equity-chart"
    traces_json = json.dumps(traces)
    layout_json = json.dumps(layout)

    return f"""
    <div id="{chart_id}" style="width: 100%; height: 400px;"></div>
    <script>
        Plotly.newPlot('{chart_id}', {traces_json}, {layout_json}, {{responsive: true}});
    </script>
    """


def build_adx_histogram(
    features: pd.DataFrame,
    adx_threshold: float = 25.0,
) -> str:
    """
    Build ADX distribution histogram with threshold line.

    Creates a Plotly histogram showing ADX_14 distribution with a vertical line
    at the threshold value to visually separate trending and ranging periods.

    Args:
        features: DataFrame with ADX_14 column
        adx_threshold: ADX threshold for regime classification (default 25.0)

    Returns:
        HTML string containing div and script for Plotly embedding
    """
    if features.empty or "ADX_14" not in features.columns:
        return '<div class="no-data">No ADX data available for histogram</div>'

    adx_values = features["ADX_14"].dropna().tolist()

    if not adx_values:
        return '<div class="no-data">No ADX data available for histogram</div>'

    # Create histogram trace
    traces = [
        {
            "x": adx_values,
            "type": "histogram",
            "name": "ADX Distribution",
            "marker": {"color": "#2196f3", "opacity": 0.7},
            "nbinsx": 20,
        }
    ]

    # Layout with threshold line as shape
    layout = {
        "title": {
            "text": "ADX Distribution During Trading",
            "font": {"color": "#eee"},
        },
        "xaxis": {
            "title": "ADX_14 Value",
            "gridcolor": "#333",
        },
        "yaxis": {
            "title": "Frequency",
            "gridcolor": "#333",
        },
        "paper_bgcolor": "#16213e",
        "plot_bgcolor": "#1a1a2e",
        "font": {"color": "#eee"},
        "shapes": [
            {
                "type": "line",
                "x0": adx_threshold,
                "x1": adx_threshold,
                "y0": 0,
                "y1": 1,
                "yref": "paper",
                "line": {
                    "color": "#ff5252",
                    "width": 2,
                    "dash": "dash",
                },
            }
        ],
        "annotations": [
            {
                "x": adx_threshold,
                "y": 1.05,
                "yref": "paper",
                "text": f"Threshold: {adx_threshold}",
                "showarrow": False,
                "font": {"color": "#ff5252", "size": 12},
            }
        ],
    }

    chart_id = "adx-histogram"
    traces_json = json.dumps(traces)
    layout_json = json.dumps(layout)

    return f"""
    <div id="{chart_id}" style="width: 100%; height: 350px;"></div>
    <script>
        Plotly.newPlot('{chart_id}', {traces_json}, {layout_json}, {{responsive: true}});
    </script>
    """


def _build_regime_metrics_table(regime_metrics: Dict[str, Dict[str, Any]]) -> str:
    """
    Build HTML table showing regime metrics comparison.

    Args:
        regime_metrics: Dict from calculate_regime_metrics()

    Returns:
        HTML string for metrics table
    """
    trending = regime_metrics["trending"]
    ranging = regime_metrics["ranging"]

    def format_metric(value: float, fmt: str = ".2f") -> str:
        """Format metric value."""
        return f"{value:{fmt}}"

    def format_pct(value: float) -> str:
        """Format as percentage."""
        return f"{value:.1%}"

    rows = [
        ("Trade Count", str(trending["trade_count"]), str(ranging["trade_count"])),
        ("Total PnL", format_metric(trending["total_pnl"]), format_metric(ranging["total_pnl"])),
        ("Sharpe Ratio", format_metric(trending["sharpe_ratio"]), format_metric(ranging["sharpe_ratio"])),
        ("Profit Factor", format_metric(trending["profit_factor"]), format_metric(ranging["profit_factor"])),
        ("Win Rate", format_pct(trending["win_rate"]), format_pct(ranging["win_rate"])),
        ("Max Drawdown", format_metric(trending["max_drawdown"]), format_metric(ranging["max_drawdown"])),
    ]

    rows_html = "".join([
        f"<tr><td>{name}</td><td>{trend_val}</td><td>{range_val}</td></tr>"
        for name, trend_val, range_val in rows
    ])

    return f"""
    <table class="regime-metrics-table">
        <thead>
            <tr>
                <th>Metric</th>
                <th>Trending (ADX >= 25)</th>
                <th>Ranging (ADX &lt; 25)</th>
            </tr>
        </thead>
        <tbody>
            {rows_html}
        </tbody>
    </table>
    """


def _build_regime_section(
    trades: pd.DataFrame,
    features: pd.DataFrame,
    adx_threshold: float = 25.0,
) -> str:
    """
    Build complete regime analysis HTML section.

    Args:
        trades: DataFrame with timestamp, pnl, returns columns
        features: DataFrame with timestamp, ADX_14 columns
        adx_threshold: ADX threshold for regime classification

    Returns:
        HTML string for regime analysis section
    """
    # Calculate regime metrics
    regime_metrics = calculate_regime_metrics(trades, features, adx_threshold)

    # Build components
    metrics_table = _build_regime_metrics_table(regime_metrics)
    equity_chart = build_regime_equity_chart(trades, features, adx_threshold)
    adx_histogram = build_adx_histogram(features, adx_threshold)

    return f"""
    <section class="regime-analysis">
        <h2 style="color: #eee; border-bottom: 2px solid #2196f3; padding-bottom: 10px;">
            Regime Analysis
        </h2>
        <p style="color: #aaa; margin-bottom: 20px;">
            Performance breakdown by market regime. Trades are classified based on ADX_14 at entry time:
            Trending (ADX >= {adx_threshold}) vs Ranging (ADX &lt; {adx_threshold}).
        </p>
        <div class="regime-metrics" style="margin-bottom: 30px;">
            {metrics_table}
        </div>
        <div class="regime-charts" style="margin-bottom: 30px;">
            {equity_chart}
        </div>
        <div class="adx-distribution">
            {adx_histogram}
        </div>
    </section>
    <style>
        .regime-analysis {{
            background: #1a1a2e;
            padding: 20px;
            border-radius: 8px;
            margin: 30px 0;
        }}
        .regime-metrics-table {{
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
            font-size: 14px;
            background: #16213e;
        }}
        .regime-metrics-table th,
        .regime-metrics-table td {{
            padding: 12px 15px;
            text-align: right;
            border-bottom: 1px solid #333;
            color: #eee;
        }}
        .regime-metrics-table th {{
            background: #1a1a2e;
            color: #aaa;
            text-align: center;
            font-weight: 600;
        }}
        .regime-metrics-table td:first-child {{
            text-align: left;
        }}
        .regime-metrics-table tr:hover {{
            background: rgba(255, 255, 255, 0.05);
        }}
        .no-data {{
            color: #aaa;
            font-style: italic;
            padding: 20px;
            text-align: center;
        }}
    </style>
    """


def generate_tearsheet(
    equity_curve: pd.DataFrame,
    strategy_name: str,
    output_path: Path,
    candles: Optional[pd.DataFrame] = None,
    trades: Optional[pd.DataFrame] = None,
    features: Optional[pd.DataFrame] = None,
) -> Optional[Path]:
    """
    Generate a quantstats HTML tearsheet for the given equity curve.

    Creates a comprehensive HTML report with 70+ performance metrics,
    including:
    - Performance summary (CAGR, Sharpe, Sortino, etc.)
    - Monthly and yearly return tables
    - Drawdown analysis
    - Rolling volatility and Sharpe
    - Benchmark comparison (if candles provided)
    - Regime analysis section (if trades and features provided)

    Args:
        equity_curve: DataFrame with timestamp (ms) and cumulative_returns columns
        strategy_name: Name to display in the report title
        output_path: Path where to save the HTML file
        candles: Optional DataFrame for buy-and-hold benchmark comparison.
                 Must have timestamp (ms) and close columns.
        trades: Optional DataFrame for regime analysis.
                Must have timestamp (ms), pnl, and returns columns.
        features: Optional DataFrame with ADX_14 for regime classification.
                  Must have timestamp (ms) and ADX_14 columns.

    Returns:
        Path to the generated HTML file, or None if equity curve is empty

    Raises:
        ValueError: If equity curve has insufficient data
    """
    # Handle empty equity curve
    if equity_curve.empty:
        raise ValueError("Cannot generate tearsheet: equity curve is empty")

    # Convert equity curve to returns
    returns = equity_curve_to_returns(equity_curve)

    if len(returns) < 2:
        raise ValueError(
            f"Cannot generate tearsheet: insufficient data points "
            f"(got {len(returns)}, need at least 2)"
        )

    # Calculate benchmark if candles provided
    benchmark = None
    if candles is not None and not candles.empty:
        start_ts = int(equity_curve["timestamp"].min())
        end_ts = int(equity_curve["timestamp"].max())
        benchmark = calculate_buy_and_hold_benchmark(candles, start_ts, end_ts)

        # Align benchmark index with returns index
        if not benchmark.empty:
            # Ensure same index for fair comparison
            common_idx = returns.index.intersection(benchmark.index)
            if len(common_idx) > 0:
                returns = returns.loc[common_idx]
                benchmark = benchmark.loc[common_idx]
            else:
                # No overlap - don't use benchmark
                benchmark = None

    # Create output directory if needed
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Generate tearsheet
    # periods_per_year=365 for crypto (24/7 trading)
    qs.reports.html(
        returns,
        benchmark=benchmark,
        title=f"{strategy_name} Performance Report",
        output=str(output_path),
        download_filename=str(output_path),
        periods_per_year=365,  # Crypto trades 24/7
    )

    # If trades and features provided, append regime analysis section
    if trades is not None and features is not None:
        if not trades.empty and not features.empty:
            # Read the generated HTML
            html_content = output_path.read_text(encoding="utf-8")

            # Build regime analysis section
            regime_section = _build_regime_section(trades, features)

            # Add Plotly CDN script if not already present
            plotly_cdn = '<script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>'
            if plotly_cdn not in html_content:
                # Insert before closing </head> or before </body>
                if "</head>" in html_content:
                    html_content = html_content.replace("</head>", f"{plotly_cdn}\n</head>")
                else:
                    html_content = html_content.replace("</body>", f"{plotly_cdn}\n</body>")

            # Insert regime section before closing </body>
            html_content = html_content.replace("</body>", f"{regime_section}\n</body>")

            # Write back
            output_path.write_text(html_content, encoding="utf-8")

    return output_path
