"""Tests for backtesting visualization module.

Tests equity curve, drawdown subplot, and regime band visualizations.
"""
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import pytest

from hummingbot.strategy_v2.backtesting.visualization import (
    create_equity_chart,
    create_equity_chart_with_regimes,
    save_chart_html,
)


@pytest.fixture
def sample_equity_df() -> pd.DataFrame:
    """Sample equity DataFrame with timestamp, cumulative_returns, drawdown columns."""
    return pd.DataFrame({
        "timestamp": list(range(20)),
        "cumulative_returns": [
            0, 10, 15, 12, 20, 25, 22, 30, 28, 35,
            40, 38, 45, 50, 48, 55, 60, 58, 65, 70
        ],
        "drawdown": [
            0, 0, 0, -3, 0, 0, -3, 0, -2, 0,
            0, -2, 0, 0, -2, 0, 0, -2, 0, 0
        ]
    })


@pytest.fixture
def sample_regime_df() -> pd.DataFrame:
    """Sample regime DataFrame with timestamp and ADX_14 columns."""
    # Mix of trending (ADX >= 25) and ranging (ADX < 25) periods
    return pd.DataFrame({
        "timestamp": list(range(20)),
        "ADX_14": [
            20, 22, 24, 26, 28, 30, 32, 30, 28, 26,  # First half: ranging then trending
            24, 22, 20, 18, 20, 22, 24, 26, 28, 30   # Second half: ranging then trending
        ]
    })


class TestCreateEquityChart:
    """Tests for create_equity_chart function."""

    def test_create_equity_chart_returns_figure(self, sample_equity_df: pd.DataFrame):
        """create_equity_chart returns a plotly Figure."""
        fig = create_equity_chart(sample_equity_df)
        assert isinstance(fig, go.Figure)

    def test_equity_chart_has_equity_trace(self, sample_equity_df: pd.DataFrame):
        """Figure contains a Scatter trace named 'Equity'."""
        fig = create_equity_chart(sample_equity_df)
        trace_names = [trace.name for trace in fig.data]
        assert "Equity" in trace_names

    def test_equity_chart_has_drawdown_subplot(self, sample_equity_df: pd.DataFrame):
        """Figure has 2 rows with drawdown trace in second subplot."""
        fig = create_equity_chart(sample_equity_df)
        # Check that yaxis2 exists (indicates subplot row 2)
        assert hasattr(fig.layout, "yaxis2")
        assert fig.layout.yaxis2 is not None
        # Check drawdown trace exists
        trace_names = [trace.name for trace in fig.data]
        assert "Drawdown" in trace_names


class TestCreateEquityChartWithRegimes:
    """Tests for create_equity_chart_with_regimes function."""

    def test_create_equity_chart_with_regimes_adds_bands(
        self, sample_equity_df: pd.DataFrame, sample_regime_df: pd.DataFrame
    ):
        """create_equity_chart_with_regimes adds colored region shapes."""
        fig = create_equity_chart_with_regimes(sample_equity_df, sample_regime_df)
        # Should have shapes for regime bands (vrect shapes)
        assert hasattr(fig.layout, "shapes")
        assert fig.layout.shapes is not None
        assert len(fig.layout.shapes) > 0

    def test_regime_bands_use_adx_threshold(
        self, sample_equity_df: pd.DataFrame, sample_regime_df: pd.DataFrame
    ):
        """Trending regions (ADX>=25) have different color than ranging (ADX<25)."""
        fig = create_equity_chart_with_regimes(sample_equity_df, sample_regime_df)
        shapes = fig.layout.shapes
        # Extract unique fillcolors used in shapes
        fillcolors = set()
        for shape in shapes:
            if hasattr(shape, "fillcolor") and shape.fillcolor:
                fillcolors.add(shape.fillcolor)
        # Should have at least 2 different colors (trending vs ranging)
        assert len(fillcolors) >= 2


class TestSaveChartHtml:
    """Tests for save_chart_html function."""

    def test_save_chart_html_creates_file(self, sample_equity_df: pd.DataFrame, tmp_path: Path):
        """save_chart_html creates HTML file at specified path."""
        fig = create_equity_chart(sample_equity_df)
        output_path = tmp_path / "test_chart.html"
        result_path = save_chart_html(fig, output_path)
        assert output_path.exists()
        assert result_path == output_path

    def test_html_includes_plotlyjs(self, sample_equity_df: pd.DataFrame, tmp_path: Path):
        """Generated HTML contains plotly.js for standalone viewing."""
        fig = create_equity_chart(sample_equity_df)
        output_path = tmp_path / "test_chart_with_js.html"
        save_chart_html(fig, output_path)
        html_content = output_path.read_text()
        # Check for plotly.js inclusion (either CDN reference or inline)
        assert "plotly" in html_content.lower()
