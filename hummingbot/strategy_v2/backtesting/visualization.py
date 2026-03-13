"""Backtesting visualization with equity curves and regime bands.

Per CONTEXT.md:
- Trade-based calculation: update equity on each trade close
- Overlay drawdown periods and regime bands (ADX-based trending/ranging)
- Use plotly for interactive zoom and pan
- Reports are shareable as standalone HTML files
"""

from pathlib import Path
from typing import List, Tuple

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# Colors for regime bands
TRENDING_COLOR = "rgba(76, 175, 80, 0.15)"   # Light green for trending (ADX >= 25)
RANGING_COLOR = "rgba(158, 158, 158, 0.15)"  # Light gray for ranging (ADX < 25)


def create_equity_chart(
    equity_df: pd.DataFrame,
    title: str = "Backtest Equity Curve"
) -> go.Figure:
    """Create equity curve with drawdown subplot.

    Args:
        equity_df: DataFrame with columns:
            - timestamp: epoch seconds or datetime
            - cumulative_returns: running PnL sum
            - drawdown: drawdown values (negative)

    Returns:
        plotly Figure with equity curve (top) and drawdown (bottom)
    """
    fig = make_subplots(
        rows=2, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.05,
        row_heights=[0.7, 0.3],
        subplot_titles=["Equity Curve", "Drawdown"]
    )

    # Equity curve
    fig.add_trace(
        go.Scatter(
            x=equity_df["timestamp"],
            y=equity_df["cumulative_returns"],
            name="Equity",
            line=dict(color="#2196F3", width=2),
            hovertemplate="%{y:.2f}<extra></extra>"
        ),
        row=1, col=1
    )

    # Drawdown (filled area)
    fig.add_trace(
        go.Scatter(
            x=equity_df["timestamp"],
            y=equity_df["drawdown"],
            fill="tozeroy",
            name="Drawdown",
            line=dict(color="#F44336", width=1),
            fillcolor="rgba(244, 67, 54, 0.3)"
        ),
        row=2, col=1
    )

    fig.update_layout(
        title=title,
        hovermode="x unified",
        showlegend=True
    )

    return fig


def _identify_regime_periods(
    regime_df: pd.DataFrame,
    adx_threshold: float = 25.0
) -> List[Tuple[float, float, bool]]:
    """Identify contiguous regime periods from ADX data.

    Args:
        regime_df: DataFrame with timestamp and ADX_14 columns
        adx_threshold: ADX threshold for trending (>=) vs ranging (<)

    Returns:
        List of (start_timestamp, end_timestamp, is_trending) tuples
    """
    if regime_df.empty:
        return []

    periods = []
    df = regime_df.sort_values("timestamp").reset_index(drop=True)

    current_start = df.loc[0, "timestamp"]
    current_trending = df.loc[0, "ADX_14"] >= adx_threshold

    for i in range(1, len(df)):
        is_trending = df.loc[i, "ADX_14"] >= adx_threshold
        if is_trending != current_trending:
            # Regime changed, record the previous period
            periods.append((current_start, df.loc[i - 1, "timestamp"], current_trending))
            current_start = df.loc[i, "timestamp"]
            current_trending = is_trending

    # Add the last period
    periods.append((current_start, df.loc[len(df) - 1, "timestamp"], current_trending))

    return periods


def create_equity_chart_with_regimes(
    equity_df: pd.DataFrame,
    regime_df: pd.DataFrame,
    adx_threshold: float = 25.0,
    title: str = "Backtest Equity Curve with Regime Bands"
) -> go.Figure:
    """Create equity chart with ADX-based regime color bands.

    Args:
        equity_df: DataFrame with timestamp, cumulative_returns, drawdown
        regime_df: DataFrame with timestamp, ADX_14 columns
        adx_threshold: ADX threshold for trending (>=) vs ranging (<). Default 25.

    Returns:
        plotly Figure with regime bands overlaid
    """
    fig = create_equity_chart(equity_df, title)

    # Identify regime periods
    periods = _identify_regime_periods(regime_df, adx_threshold)

    # Add vertical rectangle shapes for each regime period
    shapes = []
    for start_ts, end_ts, is_trending in periods:
        fillcolor = TRENDING_COLOR if is_trending else RANGING_COLOR
        shapes.append(
            dict(
                type="rect",
                xref="x",
                yref="paper",
                x0=start_ts,
                x1=end_ts,
                y0=0,
                y1=1,
                fillcolor=fillcolor,
                layer="below",
                line=dict(width=0)
            )
        )

    fig.update_layout(shapes=shapes)

    return fig


def save_chart_html(
    fig: go.Figure,
    output_path: Path,
    include_plotlyjs: bool = True
) -> Path:
    """Save chart as standalone HTML file.

    Args:
        fig: plotly Figure to save
        output_path: Path for output HTML file
        include_plotlyjs: If True, include plotly.js for standalone viewing

    Returns:
        Path to created HTML file
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.write_html(
        str(output_path),
        include_plotlyjs=include_plotlyjs,
        full_html=True
    )
    return output_path
