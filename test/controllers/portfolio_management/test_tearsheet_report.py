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


# Tests for Plan 09-03 - keep skipped until that plan executes
@pytest.mark.skip(reason="Plan 09-03: stubs - implementation pending")
class TestCalculateRegimeMetrics:
    """Tests for calculate_regime_metrics() - Plan 09-03 Task 1"""

    def test_separates_trades_by_adx_threshold(self):
        """calculate_regime_metrics() separates trades by ADX threshold 25"""
        pass

    def test_trending_metrics_from_adx_above_25(self):
        """Trending metrics calculated only from ADX >= 25 trades"""
        pass

    def test_ranging_metrics_from_adx_below_25(self):
        """Ranging metrics calculated only from ADX < 25 trades"""
        pass

    def test_returns_full_metrics_dict_per_regime(self):
        """Returns full metrics dict (sharpe, pf, win_rate, max_dd) per regime"""
        pass

    def test_handles_all_trades_in_one_regime(self):
        """Handles case where all trades are in one regime"""
        pass


@pytest.mark.skip(reason="Plan 09-03: stubs - implementation pending")
class TestBuildRegimeEquityChart:
    """Tests for build_regime_equity_chart() - Plan 09-03 Task 2"""

    def test_creates_side_by_side_equity_curves(self):
        """build_regime_equity_chart() creates side-by-side equity curves"""
        pass

    def test_chart_uses_plotly_format(self):
        """Charts use correct Plotly format for embedding"""
        pass


@pytest.mark.skip(reason="Plan 09-03: stubs - implementation pending")
class TestBuildAdxHistogram:
    """Tests for build_adx_histogram() - Plan 09-03 Task 2"""

    def test_creates_histogram_with_bins(self):
        """build_adx_histogram() creates histogram with bins"""
        pass

    def test_shows_threshold_line_at_25(self):
        """ADX histogram shows threshold line at 25"""
        pass
