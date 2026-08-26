"""Strategy comparison and report generation.

Per CONTEXT.md:
- HTML report output with interactive plotly charts
- Display all 15+ metrics with expandable detail
- Show regime breakdown (trending vs ranging performance) with ADX threshold 25
- quantstats integration for professional metrics
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd


@dataclass
class NormalizedBacktestResult:
    """Common result format for strategy comparison.

    Provides a normalized view across all strategy types (directional, grid, funding_rate)
    with core metrics and regime breakdown for fair comparison.
    """

    strategy_name: str
    strategy_type: str  # "directional", "grid", "funding_rate"

    # Core metrics (all strategies have these)
    net_pnl_quote: float
    net_pnl_pct: float
    sharpe_ratio: float
    max_drawdown_pct: float
    total_trades: int
    win_rate: float
    profit_factor: float

    # Regime breakdown
    trending_pnl_pct: float = 0.0
    ranging_pnl_pct: float = 0.0
    trending_trades: int = 0
    ranging_trades: int = 0

    # Raw data for charting
    equity_curve: pd.DataFrame = field(default_factory=pd.DataFrame)
    trades: List[Dict[str, Any]] = field(default_factory=list)


class StrategyComparator:
    """Compare multiple strategies on identical historical data.

    Usage:
        comparator = StrategyComparator(
            start=start_timestamp,
            end=end_timestamp,
            trade_cost=0.0006
        )
        results = await comparator.compare([config1, config2, config3])
        generate_comparison_report(results, output_path)
    """

    ADX_THRESHOLD = 25.0  # Standard threshold for trending vs ranging

    def __init__(
        self,
        start: int,
        end: int,
        trade_cost: float = 0.0006,
        resolution: str = "1m"
    ):
        """Initialize comparator with time range and settings.

        Args:
            start: Start timestamp in milliseconds
            end: End timestamp in milliseconds
            trade_cost: Trading cost per trade (default 0.06%)
            resolution: Candle interval (default "1m")
        """
        self.start = start
        self.end = end
        self.trade_cost = trade_cost
        self.resolution = resolution

    async def compare(
        self,
        configs: List[Any],  # ControllerConfigBase
    ) -> List[NormalizedBacktestResult]:
        """Run backtests and normalize results for comparison.

        Args:
            configs: List of controller configurations to backtest

        Returns:
            List of NormalizedBacktestResult for each strategy
        """
        # Lazy import to avoid circular imports
        from hummingbot.strategy_v2.backtesting.backtesting_engine_base import BacktestingEngineBase

        results = []
        for config in configs:
            engine = BacktestingEngineBase()
            backtest_result = await engine.run_backtesting(
                controller_config=config,
                start=self.start,
                end=self.end,
                backtesting_resolution=self.resolution,
                trade_cost=self.trade_cost
            )

            normalized = self._normalize_result(config, backtest_result)
            results.append(normalized)

        return results

    def _normalize_result(
        self,
        config: Any,
        backtest_result: Dict[str, Any]
    ) -> NormalizedBacktestResult:
        """Convert raw backtest output to NormalizedBacktestResult.

        Args:
            config: Controller configuration
            backtest_result: Raw output from BacktestingEngineBase.run_backtesting()

        Returns:
            NormalizedBacktestResult with all fields populated
        """
        results = backtest_result.get("results", {})
        executors = backtest_result.get("executors", [])

        # Extract strategy type from config
        strategy_type = self._detect_strategy_type(config)

        # Build equity curve from executors
        equity_curve = self._build_equity_curve(executors)

        # Calculate regime breakdown (requires ADX in processed_data)
        processed_data = backtest_result.get("processed_data", {})
        regime_breakdown = self._calculate_regime_breakdown(executors, processed_data)

        # Convert executors to trade dicts
        trades = []
        for executor in executors:
            if hasattr(executor, "to_dict"):
                trades.append(executor.to_dict())

        return NormalizedBacktestResult(
            strategy_name=getattr(config, "controller_name", "unknown"),
            strategy_type=strategy_type,
            net_pnl_quote=float(results.get("net_pnl_quote", 0.0)),
            net_pnl_pct=float(results.get("net_pnl", 0.0)),
            sharpe_ratio=float(results.get("sharpe_ratio", 0.0)),
            max_drawdown_pct=float(results.get("max_drawdown_pct", 0.0)),
            total_trades=int(results.get("total_positions", 0)),
            win_rate=float(results.get("accuracy", 0.0)),
            profit_factor=float(results.get("profit_factor", 0.0)),
            trending_pnl_pct=float(regime_breakdown.get("trending_pnl_pct", 0.0)),
            ranging_pnl_pct=float(regime_breakdown.get("ranging_pnl_pct", 0.0)),
            trending_trades=int(regime_breakdown.get("trending_trades", 0)),
            ranging_trades=int(regime_breakdown.get("ranging_trades", 0)),
            equity_curve=equity_curve,
            trades=trades
        )

    def _detect_strategy_type(self, config: Any) -> str:
        """Detect strategy type from controller config.

        Args:
            config: Controller configuration

        Returns:
            Strategy type: "directional", "grid", or "funding_rate"
        """
        controller_name = getattr(config, "controller_name", "").lower()
        if "grid" in controller_name:
            return "grid"
        elif "funding" in controller_name:
            return "funding_rate"
        else:
            return "directional"

    def _build_equity_curve(self, executors: List) -> pd.DataFrame:
        """Build equity curve DataFrame from executor results.

        Args:
            executors: List of ExecutorInfo objects

        Returns:
            DataFrame with timestamp, cumulative_returns, drawdown columns
        """
        if not executors:
            return pd.DataFrame(columns=["timestamp", "cumulative_returns", "drawdown"])

        # Extract timestamps and PnL from executors
        data = []
        for executor in executors:
            if hasattr(executor, "close_timestamp") and hasattr(executor, "net_pnl_quote"):
                close_ts = getattr(executor, "close_timestamp", None)
                pnl = getattr(executor, "net_pnl_quote", 0)
                if close_ts is not None:
                    data.append({"timestamp": close_ts, "pnl": float(pnl)})

        if not data:
            return pd.DataFrame(columns=["timestamp", "cumulative_returns", "drawdown"])

        df = pd.DataFrame(data)
        df = df.sort_values("timestamp")

        # Calculate cumulative returns
        df["cumulative_returns"] = df["pnl"].cumsum()

        # Calculate drawdown
        peak = np.maximum.accumulate(df["cumulative_returns"])
        df["drawdown"] = df["cumulative_returns"] - peak

        return df[["timestamp", "cumulative_returns", "drawdown"]]

    def _calculate_regime_breakdown(
        self,
        executors: List,
        processed_data: Dict
    ) -> Dict:
        """Calculate PnL breakdown by regime (trending vs ranging).

        Uses ADX_14 column if available in processed_data features.

        Args:
            executors: List of ExecutorInfo objects
            processed_data: Dict containing "features" DataFrame with ADX_14

        Returns:
            Dict with trending_pnl_pct, ranging_pnl_pct, trending_trades, ranging_trades
        """
        result = {
            "trending_pnl_pct": 0.0,
            "ranging_pnl_pct": 0.0,
            "trending_trades": 0,
            "ranging_trades": 0
        }

        if not executors:
            return result

        # Check if we have ADX data
        features = processed_data.get("features")
        if features is None or not isinstance(features, pd.DataFrame):
            return result

        if "ADX_14" not in features.columns:
            return result

        # Build trade DataFrame
        trade_data = []
        for executor in executors:
            ts = getattr(executor, "timestamp", None)
            pnl = getattr(executor, "net_pnl_quote", 0)
            if ts is not None:
                trade_data.append({"timestamp": ts, "pnl": float(pnl)})

        if not trade_data:
            return result

        trades_df = pd.DataFrame(trade_data)

        # Ensure features has timestamp column for merge
        if "timestamp" not in features.columns:
            return result

        # Merge trades with ADX data
        merged = pd.merge_asof(  # causal-ok: report-only attribution, feeds no signal
            trades_df.sort_values("timestamp"),
            features[["timestamp", "ADX_14"]].sort_values("timestamp"),
            on="timestamp",
            direction="backward"
        )

        if merged.empty:
            return result

        # Classify trades by regime
        trending_mask = merged["ADX_14"] >= self.ADX_THRESHOLD
        ranging_mask = ~trending_mask

        trending_trades = merged[trending_mask]
        ranging_trades = merged[ranging_mask]

        total_pnl = merged["pnl"].sum()

        if total_pnl != 0:
            result["trending_pnl_pct"] = trending_trades["pnl"].sum() / abs(total_pnl) if len(trending_trades) > 0 else 0.0
            result["ranging_pnl_pct"] = ranging_trades["pnl"].sum() / abs(total_pnl) if len(ranging_trades) > 0 else 0.0

        result["trending_trades"] = len(trending_trades)
        result["ranging_trades"] = len(ranging_trades)

        return result


def generate_comparison_report(
    results: List[NormalizedBacktestResult],
    output_path: Path,
    title: str = "Strategy Comparison Report"
) -> Path:
    """Generate HTML comparison report with all metrics.

    Creates a standalone HTML file with:
    - Side-by-side metrics comparison table
    - Equity curves for each strategy
    - Regime breakdown visualization

    Args:
        results: List of NormalizedBacktestResult to compare
        output_path: Path for output HTML file
        title: Report title

    Returns:
        Path to generated HTML file
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Build HTML content
    html_content = _build_html_report(results, title)

    # Write file
    output_path.write_text(html_content, encoding="utf-8")

    return output_path


def _build_html_report(results: List[NormalizedBacktestResult], title: str) -> str:
    """Build HTML content for comparison report.

    Args:
        results: List of NormalizedBacktestResult
        title: Report title

    Returns:
        HTML string
    """
    # Build metrics table rows
    metrics_rows = _build_metrics_table(results)

    # Build equity chart (embedded plotly or simple SVG)
    equity_chart = _build_equity_chart(results)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <style>
        :root {{
            --bg-primary: #1a1a2e;
            --bg-secondary: #16213e;
            --text-primary: #eee;
            --text-secondary: #aaa;
            --accent-green: #00c853;
            --accent-red: #ff5252;
            --accent-blue: #2196f3;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: var(--bg-primary);
            color: var(--text-primary);
            margin: 0;
            padding: 20px;
        }}
        h1 {{
            color: var(--text-primary);
            border-bottom: 2px solid var(--accent-blue);
            padding-bottom: 10px;
        }}
        h2 {{
            color: var(--text-secondary);
            margin-top: 30px;
        }}
        .comparison-table {{
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
        }}
        .comparison-table th,
        .comparison-table td {{
            padding: 12px;
            text-align: right;
            border-bottom: 1px solid #333;
        }}
        .comparison-table th {{
            background: var(--bg-secondary);
            color: var(--text-secondary);
            text-align: left;
        }}
        .comparison-table th:first-child {{
            text-align: left;
        }}
        .comparison-table td:first-child {{
            text-align: left;
            font-weight: bold;
        }}
        .metric-positive {{
            color: var(--accent-green);
        }}
        .metric-negative {{
            color: var(--accent-red);
        }}
        .metric-neutral {{
            color: var(--text-primary);
        }}
        .chart-container {{
            background: var(--bg-secondary);
            border-radius: 8px;
            padding: 20px;
            margin: 20px 0;
        }}
        .section {{
            margin: 30px 0;
        }}
        .regime-breakdown {{
            display: flex;
            gap: 20px;
            flex-wrap: wrap;
        }}
        .regime-card {{
            background: var(--bg-secondary);
            border-radius: 8px;
            padding: 15px;
            flex: 1;
            min-width: 200px;
        }}
        .regime-title {{
            color: var(--text-secondary);
            font-size: 12px;
            text-transform: uppercase;
        }}
        .regime-value {{
            font-size: 24px;
            font-weight: bold;
            margin-top: 5px;
        }}
        .footer {{
            margin-top: 40px;
            padding-top: 20px;
            border-top: 1px solid #333;
            color: var(--text-secondary);
            font-size: 12px;
        }}
    </style>
</head>
<body>
    <h1>{title}</h1>

    <section class="section">
        <h2>Performance Metrics</h2>
        <table class="comparison-table">
            <thead>
                <tr>
                    <th>Metric</th>
                    {''.join(f'<th>{r.strategy_name}</th>' for r in results)}
                </tr>
            </thead>
            <tbody>
                {metrics_rows}
            </tbody>
        </table>
    </section>

    <section class="section">
        <h2>Equity Curves</h2>
        <div class="chart-container">
            {equity_chart}
        </div>
    </section>

    <section class="section">
        <h2>Regime Breakdown</h2>
        <div class="regime-breakdown">
            {_build_regime_cards(results)}
        </div>
    </section>

    <section class="section">
        <h2>Quantstats Metrics</h2>
        {_build_quantstats_section(results)}
    </section>

    <div class="footer">
        Generated by Hummingbot Strategy Comparison Framework
    </div>
</body>
</html>"""

    return html


def _build_metrics_table(results: List[NormalizedBacktestResult]) -> str:
    """Build HTML table rows for metrics comparison.

    Args:
        results: List of NormalizedBacktestResult

    Returns:
        HTML string for table body rows
    """
    metrics = [
        ("Strategy Type", lambda r: r.strategy_type, "neutral"),
        ("Net PnL (Quote)", lambda r: f"${r.net_pnl_quote:,.2f}", "pnl"),
        ("Net PnL (%)", lambda r: f"{r.net_pnl_pct:.2%}", "pnl"),
        ("Sharpe Ratio", lambda r: f"{r.sharpe_ratio:.2f}", "sharpe"),
        ("Max Drawdown", lambda r: f"{r.max_drawdown_pct:.2%}", "drawdown"),
        ("Total Trades", lambda r: f"{r.total_trades:,}", "neutral"),
        ("Win Rate", lambda r: f"{r.win_rate:.1%}", "rate"),
        ("Profit Factor", lambda r: f"{r.profit_factor:.2f}", "factor"),
        ("Trending PnL", lambda r: f"{r.trending_pnl_pct:.2%}", "pnl"),
        ("Ranging PnL", lambda r: f"{r.ranging_pnl_pct:.2%}", "pnl"),
        ("Trending Trades", lambda r: f"{r.trending_trades:,}", "neutral"),
        ("Ranging Trades", lambda r: f"{r.ranging_trades:,}", "neutral"),
    ]

    rows = []
    for metric_name, getter, style_type in metrics:
        cells = []
        for result in results:
            value = getter(result)
            css_class = _get_metric_class(result, style_type)
            cells.append(f'<td class="{css_class}">{value}</td>')

        rows.append(f'<tr><td>{metric_name}</td>{"".join(cells)}</tr>')

    return "\n".join(rows)


def _get_metric_class(result: NormalizedBacktestResult, style_type: str) -> str:
    """Get CSS class for metric value styling.

    Args:
        result: NormalizedBacktestResult
        style_type: Type of metric for styling

    Returns:
        CSS class name
    """
    if style_type == "pnl":
        if result.net_pnl_pct > 0:
            return "metric-positive"
        elif result.net_pnl_pct < 0:
            return "metric-negative"
    elif style_type == "sharpe":
        if result.sharpe_ratio > 1:
            return "metric-positive"
        elif result.sharpe_ratio < 0:
            return "metric-negative"
    elif style_type == "drawdown":
        if result.max_drawdown_pct < -0.1:
            return "metric-negative"
    elif style_type == "rate":
        if result.win_rate > 0.5:
            return "metric-positive"
    elif style_type == "factor":
        if result.profit_factor > 1:
            return "metric-positive"
        elif result.profit_factor < 1:
            return "metric-negative"

    return "metric-neutral"


def _build_equity_chart(results: List[NormalizedBacktestResult]) -> str:
    """Build equity curve chart HTML.

    Creates an SVG-based chart or placeholder text.

    Args:
        results: List of NormalizedBacktestResult

    Returns:
        HTML string for chart
    """
    # Check if any result has equity data
    has_data = any(not r.equity_curve.empty for r in results)

    if not has_data:
        return '<p style="color: var(--text-secondary);">No equity curve data available</p>'

    # Build simple text-based summary (full plotly would require JS)
    lines = []
    for result in results:
        if not result.equity_curve.empty:
            final_return = 0.0
            max_dd = 0.0

            if "cumulative_returns" in result.equity_curve.columns:
                final_return = result.equity_curve["cumulative_returns"].iloc[-1]

            if "drawdown" in result.equity_curve.columns:
                max_dd = result.equity_curve["drawdown"].min()

            lines.append(
                f'<p><strong>{result.strategy_name}:</strong> '
                f'Final Return: ${final_return:,.2f}, '
                f'Max Drawdown: ${max_dd:,.2f}</p>'
            )

    if not lines:
        return '<p style="color: var(--text-secondary);">No equity curve data available</p>'

    return "\n".join(lines)


def _build_regime_cards(results: List[NormalizedBacktestResult]) -> str:
    """Build regime breakdown cards HTML.

    Args:
        results: List of NormalizedBacktestResult

    Returns:
        HTML string for regime cards
    """
    cards = []
    for result in results:
        trend_class = "metric-positive" if result.trending_pnl_pct > 0 else "metric-negative"
        range_class = "metric-positive" if result.ranging_pnl_pct > 0 else "metric-negative"

        cards.append(f"""
        <div class="regime-card">
            <div class="regime-title">{result.strategy_name}</div>
            <div>
                <span style="color: var(--text-secondary);">Trending:</span>
                <span class="{trend_class}">{result.trending_pnl_pct:.1%}</span>
                ({result.trending_trades} trades)
            </div>
            <div>
                <span style="color: var(--text-secondary);">Ranging:</span>
                <span class="{range_class}">{result.ranging_pnl_pct:.1%}</span>
                ({result.ranging_trades} trades)
            </div>
        </div>
        """)

    return "\n".join(cards)


def _build_quantstats_section(results: List[NormalizedBacktestResult]) -> str:
    """Build quantstats metrics section.

    Attempts to use quantstats for additional metrics if available.

    Args:
        results: List of NormalizedBacktestResult

    Returns:
        HTML string for quantstats section
    """
    try:
        import quantstats as qs  # noqa: F401
        has_quantstats = True
    except ImportError:
        has_quantstats = False

    rows = []

    # Always show basic metrics
    basic_metrics = [
        ("Sharpe Ratio", lambda r: f"{r.sharpe_ratio:.3f}"),
        ("Max Drawdown", lambda r: f"{r.max_drawdown_pct:.2%}"),
        ("Win Rate", lambda r: f"{r.win_rate:.2%}"),
        ("Profit Factor", lambda r: f"{r.profit_factor:.3f}"),
    ]

    # Add Sortino if we have equity data
    if has_quantstats:
        basic_metrics.append(("Sortino Ratio", _calculate_sortino))
        basic_metrics.append(("Calmar Ratio", _calculate_calmar))

    for metric_name, getter in basic_metrics:
        cells = []
        for result in results:
            try:
                value = getter(result)
            except Exception:
                value = "N/A"
            cells.append(f'<td>{value}</td>')

        rows.append(f'<tr><td>{metric_name}</td>{"".join(cells)}</tr>')

    return f"""
    <table class="comparison-table">
        <thead>
            <tr>
                <th>Quantstats Metric</th>
                {''.join(f'<th>{r.strategy_name}</th>' for r in results)}
            </tr>
        </thead>
        <tbody>
            {"".join(rows)}
        </tbody>
    </table>
    """


def _calculate_sortino(result: NormalizedBacktestResult) -> str:
    """Calculate Sortino ratio from equity curve.

    Args:
        result: NormalizedBacktestResult with equity_curve

    Returns:
        Formatted Sortino ratio string
    """
    if result.equity_curve.empty or "cumulative_returns" not in result.equity_curve.columns:
        return "N/A"

    returns = result.equity_curve["cumulative_returns"].pct_change().dropna()

    if len(returns) < 2:
        return "N/A"

    # Sortino uses downside deviation (only negative returns)
    negative_returns = returns[returns < 0]
    if len(negative_returns) == 0:
        return "Inf"

    downside_std = negative_returns.std()
    if downside_std == 0:
        return "Inf"

    sortino = returns.mean() / downside_std
    return f"{sortino:.3f}"


def _calculate_calmar(result: NormalizedBacktestResult) -> str:
    """Calculate Calmar ratio (return / max drawdown).

    Args:
        result: NormalizedBacktestResult

    Returns:
        Formatted Calmar ratio string
    """
    if result.max_drawdown_pct == 0:
        return "Inf"

    calmar = result.net_pnl_pct / abs(result.max_drawdown_pct)
    return f"{calmar:.3f}"


def get_comparison_metrics(results: List[NormalizedBacktestResult]) -> Dict[str, Any]:
    """Extract metrics dict from comparison results for export.

    Flattens metrics from all compared strategies into a single dict
    suitable for JSON serialization and markdown table generation.

    Args:
        results: List of NormalizedBacktestResult to export

    Returns:
        Dict with flattened metrics for each strategy
    """
    metrics: Dict[str, Any] = {
        "num_strategies": len(results),
    }

    for idx, result in enumerate(results, start=1):
        prefix = f"strategy_{idx}"

        metrics[f"{prefix}_name"] = result.strategy_name
        metrics[f"{prefix}_type"] = result.strategy_type
        metrics[f"{prefix}_net_pnl_quote"] = float(result.net_pnl_quote)
        metrics[f"{prefix}_net_pnl_pct"] = float(result.net_pnl_pct)
        metrics[f"{prefix}_sharpe_ratio"] = float(result.sharpe_ratio)
        metrics[f"{prefix}_max_drawdown_pct"] = float(result.max_drawdown_pct)
        metrics[f"{prefix}_total_trades"] = result.total_trades
        metrics[f"{prefix}_win_rate"] = float(result.win_rate)
        metrics[f"{prefix}_profit_factor"] = float(result.profit_factor)
        metrics[f"{prefix}_trending_pnl_pct"] = float(result.trending_pnl_pct)
        metrics[f"{prefix}_ranging_pnl_pct"] = float(result.ranging_pnl_pct)
        metrics[f"{prefix}_trending_trades"] = result.trending_trades
        metrics[f"{prefix}_ranging_trades"] = result.ranging_trades

    return metrics
