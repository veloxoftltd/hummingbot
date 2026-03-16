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
from typing import Optional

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
