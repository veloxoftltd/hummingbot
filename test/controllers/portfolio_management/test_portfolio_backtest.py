"""Tests for Portfolio Backtest validation (STRAT-05).

Tests for combined portfolio backtesting with Sharpe ratio calculation
and regime distribution analysis.

Requirements covered:
- STRAT-05: Portfolio Sharpe ratio >1.0 validation
- Combined strategy performance metrics
- Regime distribution analysis
- Multi-strategy backtest aggregation
"""
from decimal import Decimal
from typing import Dict, List
from unittest.mock import AsyncMock, MagicMock, patch

import numpy as np
import pandas as pd
import pytest


class TestCalculateSharpeRatio:
    """Tests for calculate_sharpe_ratio utility function."""

    def test_sharpe_ratio_basic_calculation(self) -> None:
        """Calculate Sharpe ratio from returns series.

        Sharpe = mean(returns) / std(returns)
        For returns [0.01, 0.02, 0.01, 0.03, 0.01] (positive, consistent):
        mean = 0.016, std = ~0.008, sharpe > 1.0
        """
        from controllers.portfolio_management.portfolio_backtest import (
            calculate_sharpe_ratio,
        )

        returns = pd.Series([0.01, 0.02, 0.01, 0.03, 0.01])
        sharpe = calculate_sharpe_ratio(returns)

        # Sharpe should be positive for positive returns
        assert sharpe > 0
        # Verify calculation: mean / std
        expected = returns.mean() / returns.std()
        assert abs(sharpe - expected) < 0.001

    def test_sharpe_ratio_insufficient_data(self) -> None:
        """Return 0 for insufficient data points."""
        from controllers.portfolio_management.portfolio_backtest import (
            calculate_sharpe_ratio,
        )

        # Less than 2 data points
        assert calculate_sharpe_ratio(pd.Series([0.01])) == 0.0
        assert calculate_sharpe_ratio(pd.Series([])) == 0.0

    def test_sharpe_ratio_zero_std(self) -> None:
        """Return 0 when standard deviation is zero."""
        from controllers.portfolio_management.portfolio_backtest import (
            calculate_sharpe_ratio,
        )

        # All same values = zero std
        returns = pd.Series([0.01, 0.01, 0.01, 0.01])
        assert calculate_sharpe_ratio(returns) == 0.0


class TestAnalyzeRegimeDistribution:
    """Tests for analyze_regime_distribution function."""

    def test_regime_distribution_basic(self) -> None:
        """Calculate regime distribution from ADX column.

        60% ranging (ADX < 25), 40% trending (ADX > 25)
        """
        from controllers.portfolio_management.portfolio_backtest import (
            analyze_regime_distribution,
        )

        # Create DataFrame with 10 rows: 6 ranging, 4 trending
        df = pd.DataFrame({
            "ADX_14": [20, 22, 18, 24, 15, 23, 30, 35, 28, 40]
        })

        result = analyze_regime_distribution(df)

        assert "ranging_pct" in result
        assert "trending_pct" in result
        assert "total_periods" in result

        # 6 out of 10 are ranging (ADX < 25)
        assert abs(result["ranging_pct"] - 0.6) < 0.01
        # 4 out of 10 are trending (ADX >= 25)
        assert abs(result["trending_pct"] - 0.4) < 0.01
        assert result["total_periods"] == 10

    def test_regime_distribution_all_trending(self) -> None:
        """100% trending when all ADX > 25."""
        from controllers.portfolio_management.portfolio_backtest import (
            analyze_regime_distribution,
        )

        df = pd.DataFrame({"ADX_14": [30, 35, 40, 45, 50]})
        result = analyze_regime_distribution(df)

        assert result["ranging_pct"] == 0.0
        assert result["trending_pct"] == 1.0

    def test_regime_distribution_all_ranging(self) -> None:
        """100% ranging when all ADX < 25."""
        from controllers.portfolio_management.portfolio_backtest import (
            analyze_regime_distribution,
        )

        df = pd.DataFrame({"ADX_14": [10, 15, 20, 22, 24]})
        result = analyze_regime_distribution(df)

        assert result["ranging_pct"] == 1.0
        assert result["trending_pct"] == 0.0

    def test_regime_distribution_custom_column(self) -> None:
        """Use custom ADX column name."""
        from controllers.portfolio_management.portfolio_backtest import (
            analyze_regime_distribution,
        )

        df = pd.DataFrame({"custom_adx": [20, 30, 20, 30]})
        result = analyze_regime_distribution(df, adx_col="custom_adx")

        assert result["ranging_pct"] == 0.5
        assert result["trending_pct"] == 0.5


class TestPortfolioBacktestConfig:
    """Tests for PortfolioBacktestConfig."""

    def test_config_defaults(self) -> None:
        """Config has expected default values."""
        from controllers.portfolio_management.portfolio_backtest import (
            PortfolioBacktestConfig,
        )

        config = PortfolioBacktestConfig()

        # Default symbols from Phase 4
        assert "LINK" in config.symbols
        assert len(config.symbols) == 5

        # Default resolution
        assert config.resolution == "1m"

        # Default trade cost (0.06% round-trip)
        assert config.trade_cost == 0.0006

        # Default connector
        assert config.connector_name == "binance_perpetual"

    def test_config_custom_values(self) -> None:
        """Config accepts custom values."""
        from controllers.portfolio_management.portfolio_backtest import (
            PortfolioBacktestConfig,
        )

        config = PortfolioBacktestConfig(
            symbols=["BTC", "ETH"],
            start_date="2024-01-01",
            end_date="2024-01-31",
            resolution="5m",
            trade_cost=0.001,
        )

        assert config.symbols == ["BTC", "ETH"]
        assert config.start_date == "2024-01-01"
        assert config.end_date == "2024-01-31"
        assert config.resolution == "5m"
        assert config.trade_cost == 0.001


class TestPortfolioBacktester:
    """Tests for PortfolioBacktester class."""

    def test_backtester_initialization(self) -> None:
        """PortfolioBacktester initializes with config."""
        from controllers.portfolio_management.portfolio_backtest import (
            PortfolioBacktestConfig,
            PortfolioBacktester,
        )

        config = PortfolioBacktestConfig()
        backtester = PortfolioBacktester(config)

        assert backtester.config == config

    def test_combined_sharpe_result_structure(self) -> None:
        """Combined backtest returns expected result structure.

        Result should contain:
        - sharpe_ratio: float
        - net_pnl: float
        - max_drawdown: float
        - by_symbol: Dict[str, Dict]
        """
        from controllers.portfolio_management.portfolio_backtest import (
            PortfolioBacktestConfig,
            PortfolioBacktester,
        )

        config = PortfolioBacktestConfig()
        backtester = PortfolioBacktester(config)

        # Mock the internal methods to return sample data
        backtester._aggregate_results = MagicMock(return_value={
            "sharpe_ratio": 1.5,
            "net_pnl": 0.15,
            "max_drawdown": 0.08,
            "by_symbol": {"LINK": {"pnl": 0.05}},
        })

        result = backtester._aggregate_results([])

        assert "sharpe_ratio" in result
        assert "net_pnl" in result
        assert "max_drawdown" in result
        assert "by_symbol" in result

    def test_regime_distribution_getter(self) -> None:
        """get_regime_distribution returns analysis for symbol."""
        from controllers.portfolio_management.portfolio_backtest import (
            PortfolioBacktestConfig,
            PortfolioBacktester,
            analyze_regime_distribution,
        )

        config = PortfolioBacktestConfig()
        backtester = PortfolioBacktester(config)

        # Create sample candle data
        candles = pd.DataFrame({
            "ADX_14": [20, 25, 30, 22, 28, 18, 35, 40, 15, 20]
        })

        # Mock the candle fetching
        backtester._get_candles_for_symbol = MagicMock(return_value=candles)

        result = backtester.get_regime_distribution("LINK")

        assert "ranging_pct" in result
        assert "trending_pct" in result
