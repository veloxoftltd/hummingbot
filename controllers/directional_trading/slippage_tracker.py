"""
Slippage tracking for live deployment (EXEC-02).

Per user decisions:
- Slippage = (fill_price - expected_price) / expected_price
- Alert threshold: 0.1% per trade
- Alert delivery: WARNING log level
"""
import logging
from decimal import Decimal
from typing import Optional

# Per EXEC-02 requirement
SLIPPAGE_ALERT_THRESHOLD = Decimal("0.001")  # 0.1%


def calculate_slippage(
    expected_price: Optional[Decimal],
    fill_price: Decimal
) -> Decimal:
    """
    Calculate slippage as absolute percentage.

    Args:
        expected_price: Price at order creation
        fill_price: Actual fill price

    Returns:
        Absolute slippage as Decimal (e.g., 0.001 = 0.1%)
    """
    if expected_price is None or expected_price == 0:
        return Decimal("0")

    return abs(fill_price - expected_price) / expected_price


def check_slippage_alert(
    expected_price: Optional[Decimal],
    fill_price: Decimal,
    order_id: str,
    trading_pair: str,
    logger: Optional[logging.Logger] = None
) -> Decimal:
    """
    Calculate slippage and log warning if above threshold.

    Args:
        expected_price: Price at order creation
        fill_price: Actual fill price
        order_id: Order identifier for logging
        trading_pair: Trading pair for logging
        logger: Logger instance (uses default if None)

    Returns:
        Calculated slippage
    """
    if logger is None:
        logger = logging.getLogger("slippage_tracker")

    slippage = calculate_slippage(expected_price, fill_price)

    if slippage > SLIPPAGE_ALERT_THRESHOLD:
        logger.warning(
            f"High slippage detected on {trading_pair}: "
            f"{float(slippage) * 100:.3f}% "
            f"(expected={expected_price}, filled={fill_price}, order={order_id})"
        )

    return slippage


def format_slippage_summary(
    total_slippage: Decimal,
    trade_count: int,
    max_slippage: Decimal
) -> str:
    """
    Format daily slippage summary for logs.

    Args:
        total_slippage: Sum of all slippage values
        trade_count: Number of trades
        max_slippage: Maximum single-trade slippage

    Returns:
        Formatted summary string
    """
    if trade_count == 0:
        return "Slippage: No trades"

    avg_slippage = total_slippage / trade_count

    return (
        f"Slippage Summary: "
        f"avg={float(avg_slippage) * 100:.4f}%, "
        f"max={float(max_slippage) * 100:.4f}%, "
        f"trades={trade_count}"
    )
