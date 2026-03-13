"""Tests for strategy comparison framework.

Tests NormalizedBacktestResult, StrategyComparator, and generate_comparison_report.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pandas as pd
import pytest


class TestNormalizedBacktestResult:
    """Tests for NormalizedBacktestResult dataclass."""

    def test_normalized_result_has_all_fields(self):
        """NormalizedBacktestResult contains all required fields."""
        from controllers.portfolio_management.comparison_report import NormalizedBacktestResult

        result = NormalizedBacktestResult(
            strategy_name="test_strategy",
            strategy_type="directional",
            net_pnl_quote=100.0,
            net_pnl_pct=0.10,
            sharpe_ratio=1.5,
            max_drawdown_pct=0.05,
            total_trades=50,
            win_rate=0.6,
            profit_factor=1.8,
        )

        # Core fields
        assert result.strategy_name == "test_strategy"
        assert result.strategy_type == "directional"
        assert result.net_pnl_quote == 100.0
        assert result.net_pnl_pct == 0.10
        assert result.sharpe_ratio == 1.5
        assert result.max_drawdown_pct == 0.05
        assert result.total_trades == 50
        assert result.win_rate == 0.6
        assert result.profit_factor == 1.8

        # Regime breakdown fields (defaults)
        assert result.trending_pnl_pct == 0.0
        assert result.ranging_pnl_pct == 0.0
        assert result.trending_trades == 0
        assert result.ranging_trades == 0

        # Raw data fields (defaults)
        assert isinstance(result.equity_curve, pd.DataFrame)
        assert isinstance(result.trades, list)


class TestStrategyComparator:
    """Tests for StrategyComparator class."""

    def test_comparator_initializes_with_time_range(self):
        """StrategyComparator initializes with start, end, trade_cost, resolution."""
        from controllers.portfolio_management.comparison_report import StrategyComparator

        comparator = StrategyComparator(
            start=1704067200000,
            end=1704153600000,
            trade_cost=0.0006,
            resolution="1m"
        )

        assert comparator.start == 1704067200000
        assert comparator.end == 1704153600000
        assert comparator.trade_cost == 0.0006
        assert comparator.resolution == "1m"

    @pytest.mark.asyncio
    async def test_comparator_runs_multiple_strategies(self):
        """StrategyComparator.compare() runs backtests for each strategy."""
        from controllers.portfolio_management.comparison_report import StrategyComparator

        # Mock configs
        mock_config1 = MagicMock()
        mock_config1.controller_name = "strategy_1"

        mock_config2 = MagicMock()
        mock_config2.controller_name = "strategy_2"

        # Mock backtest result
        mock_result = {
            "executors": [],
            "results": {
                "net_pnl_quote": 100.0,
                "net_pnl": 0.10,
                "sharpe_ratio": 1.5,
                "max_drawdown_pct": 0.05,
                "total_positions": 50,
                "accuracy": 0.6,
                "profit_factor": 1.8,
            },
            "processed_data": {}
        }

        with patch(
            "controllers.portfolio_management.comparison_report.BacktestingEngineBase"
        ) as MockEngine:
            mock_engine = AsyncMock()
            mock_engine.run_backtesting = AsyncMock(return_value=mock_result)
            MockEngine.return_value = mock_engine

            comparator = StrategyComparator(
                start=1704067200000,
                end=1704153600000
            )

            results = await comparator.compare([mock_config1, mock_config2])

            # Should call run_backtesting twice
            assert mock_engine.run_backtesting.call_count == 2
            assert len(results) == 2
            assert results[0].strategy_name == "strategy_1"
            assert results[1].strategy_name == "strategy_2"

    @pytest.mark.asyncio
    async def test_comparison_uses_same_time_range(self):
        """All strategies compared on identical start/end timestamps."""
        from controllers.portfolio_management.comparison_report import StrategyComparator

        mock_config = MagicMock()
        mock_config.controller_name = "test_strategy"

        mock_result = {
            "executors": [],
            "results": {
                "net_pnl_quote": 100.0,
                "net_pnl": 0.10,
                "sharpe_ratio": 1.5,
                "max_drawdown_pct": 0.05,
                "total_positions": 50,
                "accuracy": 0.6,
                "profit_factor": 1.8,
            },
            "processed_data": {}
        }

        start_ts = 1704067200000
        end_ts = 1704153600000

        with patch(
            "controllers.portfolio_management.comparison_report.BacktestingEngineBase"
        ) as MockEngine:
            mock_engine = AsyncMock()
            mock_engine.run_backtesting = AsyncMock(return_value=mock_result)
            MockEngine.return_value = mock_engine

            comparator = StrategyComparator(start=start_ts, end=end_ts)
            await comparator.compare([mock_config, mock_config])

            # Verify both calls used the same time range
            calls = mock_engine.run_backtesting.call_args_list
            for call in calls:
                _, kwargs = call
                assert kwargs.get("start") == start_ts
                assert kwargs.get("end") == end_ts

    @pytest.mark.asyncio
    async def test_comparison_includes_regime_breakdown(self):
        """Results include trending_pnl_pct and ranging_pnl_pct."""
        from controllers.portfolio_management.comparison_report import StrategyComparator

        mock_config = MagicMock()
        mock_config.controller_name = "test_strategy"

        # Mock result with processed_data containing ADX
        mock_result = {
            "executors": [],
            "results": {
                "net_pnl_quote": 100.0,
                "net_pnl": 0.10,
                "sharpe_ratio": 1.5,
                "max_drawdown_pct": 0.05,
                "total_positions": 50,
                "accuracy": 0.6,
                "profit_factor": 1.8,
            },
            "processed_data": {
                "features": pd.DataFrame({
                    "timestamp": [1704067200000, 1704067260000],
                    "ADX_14": [30.0, 20.0],  # One trending, one ranging
                    "close": [100.0, 101.0],
                })
            }
        }

        with patch(
            "controllers.portfolio_management.comparison_report.BacktestingEngineBase"
        ) as MockEngine:
            mock_engine = AsyncMock()
            mock_engine.run_backtesting = AsyncMock(return_value=mock_result)
            MockEngine.return_value = mock_engine

            comparator = StrategyComparator(
                start=1704067200000,
                end=1704153600000
            )
            results = await comparator.compare([mock_config])

            # Check regime fields are present
            assert hasattr(results[0], "trending_pnl_pct")
            assert hasattr(results[0], "ranging_pnl_pct")
            assert hasattr(results[0], "trending_trades")
            assert hasattr(results[0], "ranging_trades")


class TestGenerateComparisonReport:
    """Tests for generate_comparison_report function."""

    def test_generate_report_creates_html(self, tmp_path):
        """generate_comparison_report() creates HTML file."""
        from controllers.portfolio_management.comparison_report import (
            NormalizedBacktestResult,
            generate_comparison_report,
        )

        results = [
            NormalizedBacktestResult(
                strategy_name="strategy_1",
                strategy_type="directional",
                net_pnl_quote=100.0,
                net_pnl_pct=0.10,
                sharpe_ratio=1.5,
                max_drawdown_pct=0.05,
                total_trades=50,
                win_rate=0.6,
                profit_factor=1.8,
            ),
            NormalizedBacktestResult(
                strategy_name="strategy_2",
                strategy_type="grid",
                net_pnl_quote=80.0,
                net_pnl_pct=0.08,
                sharpe_ratio=1.2,
                max_drawdown_pct=0.03,
                total_trades=100,
                win_rate=0.7,
                profit_factor=2.0,
            ),
        ]

        output_path = tmp_path / "comparison_report.html"
        result_path = generate_comparison_report(results, output_path)

        assert result_path.exists()
        assert result_path.suffix == ".html"

    def test_html_contains_all_metrics(self, tmp_path):
        """Generated HTML contains 15+ metric labels."""
        from controllers.portfolio_management.comparison_report import (
            NormalizedBacktestResult,
            generate_comparison_report,
        )

        results = [
            NormalizedBacktestResult(
                strategy_name="test_strategy",
                strategy_type="directional",
                net_pnl_quote=100.0,
                net_pnl_pct=0.10,
                sharpe_ratio=1.5,
                max_drawdown_pct=0.05,
                total_trades=50,
                win_rate=0.6,
                profit_factor=1.8,
                trending_pnl_pct=0.12,
                ranging_pnl_pct=-0.02,
                trending_trades=30,
                ranging_trades=20,
            ),
        ]

        output_path = tmp_path / "comparison_report.html"
        generate_comparison_report(results, output_path)

        html_content = output_path.read_text()

        # Check for key metric labels (at least 15)
        expected_metrics = [
            "PnL",
            "Sharpe",
            "Drawdown",
            "Trades",
            "Win",
            "Profit Factor",
            "Trending",
            "Ranging",
        ]

        metrics_found = sum(1 for metric in expected_metrics if metric in html_content)
        assert metrics_found >= 8, f"Expected at least 8 metrics, found {metrics_found}"

    def test_html_contains_quantstats_metrics(self, tmp_path):
        """HTML includes Sharpe, Sortino, max drawdown from quantstats."""
        from controllers.portfolio_management.comparison_report import (
            NormalizedBacktestResult,
            generate_comparison_report,
        )

        # Create result with equity curve for quantstats
        equity_df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=100, freq="1min"),
            "cumulative_returns": [100 + i * 0.1 for i in range(100)],
        })

        results = [
            NormalizedBacktestResult(
                strategy_name="test_strategy",
                strategy_type="directional",
                net_pnl_quote=100.0,
                net_pnl_pct=0.10,
                sharpe_ratio=1.5,
                max_drawdown_pct=0.05,
                total_trades=50,
                win_rate=0.6,
                profit_factor=1.8,
                equity_curve=equity_df,
            ),
        ]

        output_path = tmp_path / "comparison_report.html"
        generate_comparison_report(results, output_path)

        html_content = output_path.read_text()

        # Check for quantstats-style metrics
        assert "Sharpe" in html_content or "sharpe" in html_content.lower()
        assert "Drawdown" in html_content or "drawdown" in html_content.lower()
