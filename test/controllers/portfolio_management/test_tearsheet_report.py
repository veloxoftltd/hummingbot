"""Tests for tearsheet_report.py - quantstats integration and regime analysis."""
import pytest

# Skip all tests until implementation exists
pytestmark = pytest.mark.skip(reason="Wave 0: stubs - implementation pending in Wave 1")


class TestEquityCurveToReturns:
    """Tests for equity_curve_to_returns() - Plan 09-01 Task 2"""

    def test_converts_cumulative_returns_to_daily_returns(self):
        """equity_curve_to_returns() converts cumulative returns to daily returns series"""
        pass

    def test_handles_millisecond_timestamps(self):
        """Timestamps in ms are converted to datetime index"""
        pass


class TestCalculateBuyAndHoldBenchmark:
    """Tests for calculate_buy_and_hold_benchmark() - Plan 09-01 Task 2"""

    def test_produces_daily_returns_from_candle_close(self):
        """calculate_buy_and_hold_benchmark() produces daily returns from candle close prices"""
        pass

    def test_filters_candles_to_date_range(self):
        """Only candles within [start_ts, end_ts] are used"""
        pass


class TestGenerateTearsheet:
    """Tests for generate_tearsheet() - Plan 09-01 Task 2"""

    def test_creates_html_file_at_specified_path(self):
        """generate_tearsheet() creates HTML file at specified path"""
        pass

    def test_tearsheet_contains_required_sections(self):
        """Generated tearsheet contains returns, metrics, drawdown sections"""
        pass

    def test_handles_empty_equity_curve_gracefully(self):
        """Tearsheet handles empty equity curve gracefully"""
        pass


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


class TestBuildRegimeEquityChart:
    """Tests for build_regime_equity_chart() - Plan 09-03 Task 2"""

    def test_creates_side_by_side_equity_curves(self):
        """build_regime_equity_chart() creates side-by-side equity curves"""
        pass

    def test_chart_uses_plotly_format(self):
        """Charts use correct Plotly format for embedding"""
        pass


class TestBuildAdxHistogram:
    """Tests for build_adx_histogram() - Plan 09-03 Task 2"""

    def test_creates_histogram_with_bins(self):
        """build_adx_histogram() creates histogram with bins"""
        pass

    def test_shows_threshold_line_at_25(self):
        """ADX histogram shows threshold line at 25"""
        pass
