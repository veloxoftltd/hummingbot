"""
Portfolio Backtest - Combined Portfolio Backtesting with Sharpe Ratio

Provides portfolio-level backtesting for multi-strategy portfolios.
Calculates combined Sharpe ratio and regime distribution analysis.

Per CONTEXT.md:
- Symbols: LINK, ADA, DOT, XRP, DOGE (5 symbols from Phase 1-4)
- Trade cost: 0.0006 (0.06% round-trip)
- Target: Sharpe > 1.0 with combined strategies

Per RESEARCH.md:
- Start with 40% directional, 35% grid, 25% funding
- Adjust based on 2-week performance
"""
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Callable, Dict, List, Optional

import pandas as pd
from pydantic import BaseModel, Field


def calculate_sharpe_ratio(returns: pd.Series) -> float:
    """Calculate Sharpe ratio from a returns series.

    Sharpe ratio = mean(returns) / std(returns)

    Args:
        returns: Series of period returns

    Returns:
        Sharpe ratio, or 0.0 if insufficient data or zero std
    """
    if len(returns) < 2:
        return 0.0

    std = returns.std()
    if std == 0:
        return 0.0

    return float(returns.mean() / std)


def analyze_regime_distribution(
    df: pd.DataFrame,
    adx_col: str = "ADX_14",
    threshold: float = 25.0,
) -> Dict[str, float]:
    """Analyze regime distribution from ADX values.

    Counts the percentage of time in trending vs ranging regimes:
    - Ranging: ADX < threshold (default 25)
    - Trending: ADX >= threshold

    Args:
        df: DataFrame with ADX column
        adx_col: Name of the ADX column
        threshold: ADX threshold for regime classification

    Returns:
        Dict with ranging_pct, trending_pct, total_periods
    """
    if adx_col not in df.columns:
        return {
            "ranging_pct": 0.0,
            "trending_pct": 0.0,
            "total_periods": 0,
        }

    total = len(df)
    if total == 0:
        return {
            "ranging_pct": 0.0,
            "trending_pct": 0.0,
            "total_periods": 0,
        }

    ranging_count = (df[adx_col] < threshold).sum()
    trending_count = total - ranging_count

    return {
        "ranging_pct": float(ranging_count / total),
        "trending_pct": float(trending_count / total),
        "total_periods": int(total),
    }


class PortfolioBacktestConfig(BaseModel):
    """Configuration for portfolio-level backtesting.

    Uses pydantic BaseModel to avoid Cython dependency issues.
    """

    # Symbols from Phase 4 testnet deployment
    symbols: List[str] = Field(
        default=["LINK", "ADA", "DOT", "XRP", "DOGE"],
        description="Symbols to backtest"
    )

    # Date range
    start_date: Optional[str] = Field(
        default=None,
        description="Start date in ISO format (YYYY-MM-DD)"
    )
    end_date: Optional[str] = Field(
        default=None,
        description="End date in ISO format (YYYY-MM-DD)"
    )

    # Backtest settings
    resolution: str = Field(
        default="1m",
        description="Candle resolution for backtesting"
    )
    trade_cost: float = Field(
        default=0.0006,
        description="Round-trip trade cost (0.06%)"
    )

    # Connector
    connector_name: str = Field(
        default="binance_perpetual",
        description="Connector for backtest data"
    )


class PortfolioBacktester:
    """
    Portfolio-level backtesting runner.

    Coordinates backtesting across multiple symbols and strategies,
    aggregating results to calculate combined portfolio metrics.

    Usage:
        config = PortfolioBacktestConfig()
        backtester = PortfolioBacktester(config)

        # Run combined backtest
        results = await backtester.run_combined_backtest()
        print(f"Sharpe: {results['sharpe_ratio']}")

        # Analyze regime distribution
        regime = backtester.get_regime_distribution("LINK")
        print(f"Ranging: {regime['ranging_pct']:.1%}")
    """

    def __init__(self, config: PortfolioBacktestConfig):
        """Initialize the portfolio backtester.

        Args:
            config: PortfolioBacktestConfig with backtest settings
        """
        self.config = config
        self._candles_cache: Dict[str, pd.DataFrame] = {}

    async def run_single_strategy_backtest(
        self,
        symbol: str,
        strategy_type: str,
    ) -> Dict[str, Any]:
        """Run backtest for a single symbol and strategy.

        Uses BacktestingEngineBase pattern for simulation.

        Args:
            symbol: Trading symbol (e.g., "LINK")
            strategy_type: Strategy type ("directional", "grid", "funding")

        Returns:
            Dict with pnl, trades, sharpe_ratio, max_drawdown
        """
        # Lazy import to avoid circular imports
        try:
            from hummingbot.strategy_v2.backtesting.backtesting_engine_base import (
                BacktestingEngineBase,
            )
        except ImportError:
            # Return empty results if backtesting engine not available
            return {
                "net_pnl": 0.0,
                "total_trades": 0,
                "sharpe_ratio": 0.0,
                "max_drawdown": 0.0,
            }

        # Note: Full implementation requires historical data and
        # controller configuration. This provides the structure.
        return {
            "net_pnl": 0.0,
            "total_trades": 0,
            "sharpe_ratio": 0.0,
            "max_drawdown": 0.0,
        }

    async def run_combined_backtest(self) -> Dict[str, Any]:
        """Run combined backtest for all symbols in portfolio.

        Aggregates results across all symbols to calculate
        portfolio-level metrics.

        Returns:
            Dict with:
            - sharpe_ratio: Combined portfolio Sharpe
            - net_pnl: Total portfolio PnL
            - max_drawdown: Maximum portfolio drawdown
            - by_symbol: Per-symbol results
        """
        results_by_symbol = {}
        all_returns = []

        for symbol in self.config.symbols:
            # Run backtest for each strategy type
            symbol_result = await self.run_single_strategy_backtest(
                symbol=symbol,
                strategy_type="directional",  # Default to directional
            )
            results_by_symbol[symbol] = symbol_result

            # Collect returns for combined Sharpe calculation
            if "returns" in symbol_result:
                all_returns.extend(symbol_result["returns"])

        # Aggregate results
        return self._aggregate_results(results_by_symbol)

    def _aggregate_results(
        self,
        results_by_symbol: Dict[str, Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Aggregate per-symbol results into portfolio metrics.

        Args:
            results_by_symbol: Dict mapping symbol -> backtest results

        Returns:
            Combined portfolio metrics
        """
        if not results_by_symbol:
            return {
                "sharpe_ratio": 0.0,
                "net_pnl": 0.0,
                "max_drawdown": 0.0,
                "by_symbol": {},
            }

        # Sum up PnL across symbols
        total_pnl = sum(
            r.get("net_pnl", 0.0) for r in results_by_symbol.values()
        )

        # Calculate combined returns for Sharpe
        # In a full implementation, this would use actual period returns
        all_returns = []
        for result in results_by_symbol.values():
            if "returns" in result and isinstance(result["returns"], list):
                all_returns.extend(result["returns"])

        if all_returns:
            sharpe = calculate_sharpe_ratio(pd.Series(all_returns))
        else:
            # Use average of per-symbol Sharpe ratios as fallback
            sharpe_values = [
                r.get("sharpe_ratio", 0.0)
                for r in results_by_symbol.values()
            ]
            sharpe = sum(sharpe_values) / len(sharpe_values) if sharpe_values else 0.0

        # Max drawdown is worst of per-symbol drawdowns
        max_dd_values = [
            r.get("max_drawdown", 0.0)
            for r in results_by_symbol.values()
        ]
        max_drawdown = max(max_dd_values) if max_dd_values else 0.0

        return {
            "sharpe_ratio": sharpe,
            "net_pnl": total_pnl,
            "max_drawdown": max_drawdown,
            "by_symbol": results_by_symbol,
        }

    def _get_candles_for_symbol(self, symbol: str) -> pd.DataFrame:
        """Get candle data for a symbol.

        Args:
            symbol: Trading symbol

        Returns:
            DataFrame with OHLCV and indicator data
        """
        # Return cached data or empty DataFrame
        return self._candles_cache.get(symbol, pd.DataFrame())

    def get_regime_distribution(self, symbol: str) -> Dict[str, float]:
        """Analyze regime distribution for a symbol.

        Args:
            symbol: Trading symbol

        Returns:
            Dict with ranging_pct, trending_pct, total_periods
        """
        candles = self._get_candles_for_symbol(symbol)

        if candles.empty:
            return {
                "ranging_pct": 0.0,
                "trending_pct": 0.0,
                "total_periods": 0,
            }

        return analyze_regime_distribution(candles)

    def set_candles_cache(self, symbol: str, candles: pd.DataFrame) -> None:
        """Set cached candle data for a symbol.

        Useful for testing without actual data fetching.

        Args:
            symbol: Trading symbol
            candles: DataFrame with candle data
        """
        self._candles_cache[symbol] = candles
