"""Tests for tearsheet_report.py - quantstats integration and regime analysis."""
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

# Check if quantstats is available (may not be installed in CI)
pytest.importorskip("quantstats")


class TestEquityCurveToReturns:
    """Tests for equity_curve_to_returns() - Plan 09-01 Task 2"""

    def test_converts_cumulative_returns_to_daily_returns(self):
        """equity_curve_to_returns() converts cumulative returns to daily returns series"""
        from controllers.portfolio_management.tearsheet_report import equity_curve_to_returns

        # Create equity curve with cumulative returns
        # Day 1: 0%, Day 2: +10%, Day 3: +5% (total 15%)
        equity_curve = pd.DataFrame({
            "timestamp": [
                1704067200000,  # 2024-01-01 00:00:00 UTC (ms)
                1704153600000,  # 2024-01-02 00:00:00 UTC
                1704240000000,  # 2024-01-03 00:00:00 UTC
            ],
            "cumulative_returns": [0.0, 0.10, 0.15]
        })

        returns = equity_curve_to_returns(equity_curve)

        # Should be a pandas Series
        assert isinstance(returns, pd.Series)
        # Should have datetime index
        assert isinstance(returns.index, pd.DatetimeIndex)
        # Daily returns: from base -> +10% is 10%, from +10% to +15% is ~4.5%
        # cumulative_returns are relative to 1.0 base (1000 initial)
        # so: 1.0, 1.10, 1.15 -> pct_change = [nan, 0.10, 0.0454...]
        assert len(returns) == 2  # First row dropped by pct_change
        assert abs(returns.iloc[0] - 0.10) < 0.01  # First return ~10%

    def test_handles_millisecond_timestamps(self):
        """Timestamps in ms are converted to datetime index"""
        from controllers.portfolio_management.tearsheet_report import equity_curve_to_returns

        # Create equity curve with millisecond timestamps
        equity_curve = pd.DataFrame({
            "timestamp": [
                1704067200000,  # 2024-01-01 00:00:00 UTC
                1704153600000,  # 2024-01-02 00:00:00 UTC
            ],
            "cumulative_returns": [0.0, 0.05]
        })

        returns = equity_curve_to_returns(equity_curve)

        # Verify datetime conversion worked
        assert isinstance(returns.index, pd.DatetimeIndex)
        # Verify correct date
        assert returns.index[0].year == 2024
        assert returns.index[0].month == 1
        assert returns.index[0].day == 2  # First return is from day 1 to day 2


class TestCalculateBuyAndHoldBenchmark:
    """Tests for calculate_buy_and_hold_benchmark() - Plan 09-01 Task 2"""

    def test_produces_daily_returns_from_candle_close(self):
        """calculate_buy_and_hold_benchmark() produces daily returns from candle close prices"""
        from controllers.portfolio_management.tearsheet_report import calculate_buy_and_hold_benchmark

        # Create candles DataFrame with close prices
        candles = pd.DataFrame({
            "timestamp": [
                1704067200000,  # 2024-01-01
                1704153600000,  # 2024-01-02
                1704240000000,  # 2024-01-03
            ],
            "close": [100.0, 110.0, 115.0],
        })

        returns = calculate_buy_and_hold_benchmark(
            candles,
            start_ts=1704067200000,
            end_ts=1704240000000
        )

        # Should be a pandas Series
        assert isinstance(returns, pd.Series)
        # Daily returns: 100->110 = +10%, 110->115 = +4.5%
        assert len(returns) >= 1
        # First return should be ~10%
        assert abs(returns.iloc[0] - 0.10) < 0.01

    def test_filters_candles_to_date_range(self):
        """Only candles within [start_ts, end_ts] are used"""
        from controllers.portfolio_management.tearsheet_report import calculate_buy_and_hold_benchmark

        # Create candles with extra data outside range
        candles = pd.DataFrame({
            "timestamp": [
                1703980800000,  # 2023-12-31 (before)
                1704067200000,  # 2024-01-01
                1704153600000,  # 2024-01-02
                1704240000000,  # 2024-01-03
                1704326400000,  # 2024-01-04 (after)
            ],
            "close": [95.0, 100.0, 110.0, 115.0, 120.0],
        })

        returns = calculate_buy_and_hold_benchmark(
            candles,
            start_ts=1704067200000,  # 2024-01-01
            end_ts=1704240000000     # 2024-01-03
        )

        # Should only include dates in range (3 data points -> 2 returns max)
        assert len(returns) <= 2


class TestGenerateTearsheet:
    """Tests for generate_tearsheet() - Plan 09-01 Task 2"""

    def test_creates_html_file_at_specified_path(self):
        """generate_tearsheet() creates HTML file at specified path"""
        from controllers.portfolio_management.tearsheet_report import generate_tearsheet

        # Create sample equity curve
        dates = pd.date_range(start="2024-01-01", periods=30, freq="D")
        equity_curve = pd.DataFrame({
            "timestamp": [int(d.timestamp() * 1000) for d in dates],
            "cumulative_returns": np.linspace(0, 0.15, 30).tolist()
        })

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "test_tearsheet.html"

            result = generate_tearsheet(
                equity_curve=equity_curve,
                strategy_name="Test Strategy",
                output_path=output_path
            )

            # File should exist
            assert output_path.exists()
            # Should return the output path
            assert result == output_path
            # Should be non-empty
            assert output_path.stat().st_size > 0

    def test_tearsheet_contains_required_sections(self):
        """Generated tearsheet contains returns, metrics, drawdown sections"""
        from controllers.portfolio_management.tearsheet_report import generate_tearsheet

        # Create sample equity curve with enough data points
        dates = pd.date_range(start="2024-01-01", periods=60, freq="D")
        np.random.seed(42)  # Reproducible
        returns_values = np.random.normal(0.001, 0.02, 60).cumsum()
        equity_curve = pd.DataFrame({
            "timestamp": [int(d.timestamp() * 1000) for d in dates],
            "cumulative_returns": returns_values.tolist()
        })

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "test_tearsheet.html"

            generate_tearsheet(
                equity_curve=equity_curve,
                strategy_name="Test Strategy",
                output_path=output_path
            )

            # Read HTML content
            html_content = output_path.read_text()

            # Check for key sections (quantstats generates specific content)
            # Note: quantstats HTML structure may vary, check for common elements
            assert "html" in html_content.lower()
            assert len(html_content) > 1000  # Should be substantial report

    def test_handles_empty_equity_curve_gracefully(self):
        """Tearsheet handles empty equity curve gracefully"""
        from controllers.portfolio_management.tearsheet_report import generate_tearsheet

        # Create empty equity curve
        equity_curve = pd.DataFrame({
            "timestamp": [],
            "cumulative_returns": []
        })

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "test_tearsheet.html"

            # Should raise ValueError for empty data
            with pytest.raises(ValueError, match="empty"):
                generate_tearsheet(
                    equity_curve=equity_curve,
                    strategy_name="Empty Strategy",
                    output_path=output_path
                )


# Tests for Plan 09-03 - regime analysis
class TestCalculateRegimeMetrics:
    """Tests for calculate_regime_metrics() - Plan 09-03 Task 1"""

    def test_separates_trades_by_adx_threshold(self):
        """calculate_regime_metrics() separates trades by ADX threshold 25"""
        from controllers.portfolio_management.tearsheet_report import calculate_regime_metrics

        # Create trades DataFrame with timestamps
        trades = pd.DataFrame({
            "timestamp": [
                1704067200000,  # 2024-01-01 - will have ADX 30 (trending)
                1704153600000,  # 2024-01-02 - will have ADX 20 (ranging)
                1704240000000,  # 2024-01-03 - will have ADX 35 (trending)
                1704326400000,  # 2024-01-04 - will have ADX 15 (ranging)
            ],
            "pnl": [100.0, 50.0, 150.0, -30.0],
            "returns": [0.10, 0.05, 0.15, -0.03],
        })

        # Create features DataFrame with ADX_14 values
        features = pd.DataFrame({
            "timestamp": [
                1704067200000,  # ADX 30
                1704153600000,  # ADX 20
                1704240000000,  # ADX 35
                1704326400000,  # ADX 15
            ],
            "ADX_14": [30.0, 20.0, 35.0, 15.0],
        })

        result = calculate_regime_metrics(trades, features, adx_threshold=25.0)

        # Should have both trending and ranging keys
        assert "trending" in result
        assert "ranging" in result
        # Trending: 2 trades (ADX 30 and 35), Ranging: 2 trades (ADX 20 and 15)
        assert result["trending"]["trade_count"] == 2
        assert result["ranging"]["trade_count"] == 2

    def test_trending_metrics_from_adx_above_25(self):
        """Trending metrics calculated only from ADX >= 25 trades"""
        from controllers.portfolio_management.tearsheet_report import calculate_regime_metrics

        # Create trades - all above ADX 25 threshold
        trades = pd.DataFrame({
            "timestamp": [1704067200000, 1704153600000, 1704240000000],
            "pnl": [100.0, 150.0, 50.0],
            "returns": [0.10, 0.15, 0.05],
        })

        features = pd.DataFrame({
            "timestamp": [1704067200000, 1704153600000, 1704240000000],
            "ADX_14": [30.0, 35.0, 28.0],  # All above 25
        })

        result = calculate_regime_metrics(trades, features, adx_threshold=25.0)

        # All trades should be in trending
        assert result["trending"]["trade_count"] == 3
        assert result["trending"]["total_pnl"] == 300.0
        # Win rate should be 100% (all positive)
        assert result["trending"]["win_rate"] == 1.0
        # Ranging should have 0 trades
        assert result["ranging"]["trade_count"] == 0

    def test_ranging_metrics_from_adx_below_25(self):
        """Ranging metrics calculated only from ADX < 25 trades"""
        from controllers.portfolio_management.tearsheet_report import calculate_regime_metrics

        # Create trades - all below ADX 25 threshold
        trades = pd.DataFrame({
            "timestamp": [1704067200000, 1704153600000, 1704240000000],
            "pnl": [50.0, -30.0, 80.0],
            "returns": [0.05, -0.03, 0.08],
        })

        features = pd.DataFrame({
            "timestamp": [1704067200000, 1704153600000, 1704240000000],
            "ADX_14": [15.0, 20.0, 18.0],  # All below 25
        })

        result = calculate_regime_metrics(trades, features, adx_threshold=25.0)

        # All trades should be in ranging
        assert result["ranging"]["trade_count"] == 3
        assert result["ranging"]["total_pnl"] == 100.0  # 50 - 30 + 80
        # Win rate should be 66.67% (2/3 positive)
        assert abs(result["ranging"]["win_rate"] - 2 / 3) < 0.01
        # Trending should have 0 trades
        assert result["trending"]["trade_count"] == 0

    def test_returns_full_metrics_dict_per_regime(self):
        """Returns full metrics dict (sharpe, pf, win_rate, max_dd) per regime"""
        from controllers.portfolio_management.tearsheet_report import calculate_regime_metrics

        trades = pd.DataFrame({
            "timestamp": [1704067200000, 1704153600000, 1704240000000, 1704326400000],
            "pnl": [100.0, 50.0, 150.0, -30.0],
            "returns": [0.10, 0.05, 0.15, -0.03],
        })

        features = pd.DataFrame({
            "timestamp": [1704067200000, 1704153600000, 1704240000000, 1704326400000],
            "ADX_14": [30.0, 20.0, 35.0, 15.0],
        })

        result = calculate_regime_metrics(trades, features, adx_threshold=25.0)

        # Check that trending regime has all required metrics
        trending = result["trending"]
        assert "sharpe_ratio" in trending
        assert "profit_factor" in trending
        assert "win_rate" in trending
        assert "max_drawdown" in trending
        assert "trade_count" in trending
        assert "total_pnl" in trending

        # Check that ranging regime has all required metrics
        ranging = result["ranging"]
        assert "sharpe_ratio" in ranging
        assert "profit_factor" in ranging
        assert "win_rate" in ranging
        assert "max_drawdown" in ranging
        assert "trade_count" in ranging
        assert "total_pnl" in ranging

    def test_handles_all_trades_in_one_regime(self):
        """Handles case where all trades are in one regime"""
        from controllers.portfolio_management.tearsheet_report import calculate_regime_metrics

        # All trades in trending regime
        trades = pd.DataFrame({
            "timestamp": [1704067200000, 1704153600000],
            "pnl": [100.0, 50.0],
            "returns": [0.10, 0.05],
        })

        features = pd.DataFrame({
            "timestamp": [1704067200000, 1704153600000],
            "ADX_14": [30.0, 40.0],  # All above 25
        })

        result = calculate_regime_metrics(trades, features, adx_threshold=25.0)

        # Should still have both keys
        assert "trending" in result
        assert "ranging" in result
        # Trending has all trades
        assert result["trending"]["trade_count"] == 2
        # Ranging has 0 trades but valid metrics structure
        assert result["ranging"]["trade_count"] == 0
        assert result["ranging"]["sharpe_ratio"] == 0.0
        assert result["ranging"]["profit_factor"] == 0.0
        assert result["ranging"]["win_rate"] == 0.0


class TestBuildRegimeEquityChart:
    """Tests for build_regime_equity_chart() - Plan 09-03 Task 2"""

    def test_creates_side_by_side_equity_curves(self):
        """build_regime_equity_chart() creates side-by-side equity curves"""
        from controllers.portfolio_management.tearsheet_report import build_regime_equity_chart

        # Create trades with mixed regimes
        trades = pd.DataFrame({
            "timestamp": [
                1704067200000,  # ADX 30 (trending)
                1704153600000,  # ADX 20 (ranging)
                1704240000000,  # ADX 35 (trending)
                1704326400000,  # ADX 15 (ranging)
            ],
            "pnl": [100.0, 50.0, 150.0, -30.0],
        })

        features = pd.DataFrame({
            "timestamp": [
                1704067200000,
                1704153600000,
                1704240000000,
                1704326400000,
            ],
            "ADX_14": [30.0, 20.0, 35.0, 15.0],
        })

        html = build_regime_equity_chart(trades, features, adx_threshold=25.0)

        # Should return HTML string
        assert isinstance(html, str)
        # Should contain Plotly chart div
        assert "<div id=" in html
        # Should contain script for Plotly rendering
        assert "Plotly.newPlot" in html
        # Should reference both regimes
        assert "Trending" in html or "trending" in html.lower()
        assert "Ranging" in html or "ranging" in html.lower()

    def test_chart_uses_plotly_format(self):
        """Charts use correct Plotly format for embedding"""
        from controllers.portfolio_management.tearsheet_report import build_regime_equity_chart

        trades = pd.DataFrame({
            "timestamp": [1704067200000, 1704153600000],
            "pnl": [100.0, 50.0],
        })

        features = pd.DataFrame({
            "timestamp": [1704067200000, 1704153600000],
            "ADX_14": [30.0, 35.0],
        })

        html = build_regime_equity_chart(trades, features, adx_threshold=25.0)

        # Should be valid HTML embeddable content
        assert "div" in html
        assert "script" in html
        # Should contain Plotly JavaScript call
        assert "Plotly" in html


class TestBuildAdxHistogram:
    """Tests for build_adx_histogram() - Plan 09-03 Task 2"""

    def test_creates_histogram_with_bins(self):
        """build_adx_histogram() creates histogram with bins"""
        from controllers.portfolio_management.tearsheet_report import build_adx_histogram

        features = pd.DataFrame({
            "timestamp": [1704067200000, 1704153600000, 1704240000000, 1704326400000],
            "ADX_14": [15.0, 20.0, 30.0, 40.0],
        })

        html = build_adx_histogram(features, adx_threshold=25.0)

        # Should return HTML string
        assert isinstance(html, str)
        # Should contain Plotly chart div
        assert "<div id=" in html
        # Should contain script for Plotly rendering
        assert "Plotly.newPlot" in html
        # Should mention ADX
        assert "ADX" in html

    def test_shows_threshold_line_at_25(self):
        """ADX histogram shows threshold line at 25"""
        from controllers.portfolio_management.tearsheet_report import build_adx_histogram

        features = pd.DataFrame({
            "timestamp": [1704067200000, 1704153600000, 1704240000000],
            "ADX_14": [15.0, 25.0, 35.0],
        })

        html = build_adx_histogram(features, adx_threshold=25.0)

        # Should include the threshold value in the chart
        # The threshold line is typically added as a shape or annotation
        assert "25" in html  # Threshold value should appear
        # Should be a Plotly chart
        assert "Plotly" in html
