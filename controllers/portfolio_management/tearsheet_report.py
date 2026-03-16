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
    merged = pd.merge_asof(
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


def generate_tearsheet(
    equity_curve: pd.DataFrame,
    strategy_name: str,
    output_path: Path,
    candles: Optional[pd.DataFrame] = None,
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

    Args:
        equity_curve: DataFrame with timestamp (ms) and cumulative_returns columns
        strategy_name: Name to display in the report title
        output_path: Path where to save the HTML file
        candles: Optional DataFrame for buy-and-hold benchmark comparison.
                 Must have timestamp (ms) and close columns.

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

    return output_path
