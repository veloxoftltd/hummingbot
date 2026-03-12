"""
Daily Summary - Generate performance reports for testnet deployment.

Per user decisions:
- Monitoring: Daily summary logs (trades, PnL, slippage, win rate vs backtest)
- Slippage alert threshold: 0.1%

Usage:
    python scripts/daily_summary.py
    python scripts/daily_summary.py --date 2026-03-11

Reads from:
    - data/*.db (Hummingbot SQLite databases)

Note:
    Full execution requires Hummingbot environment.
    Basic functionality works in any Python 3.10+ environment.
"""
import argparse
import logging
import os
import sys
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Dict, List, Optional

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Add project root to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Try to import slippage_tracker, fall back to minimal implementation
try:
    from controllers.directional_trading.slippage_tracker import (
        SLIPPAGE_ALERT_THRESHOLD,
        calculate_slippage,
        format_slippage_summary,
    )
    SLIPPAGE_IMPORT_AVAILABLE = True
except ImportError:
    SLIPPAGE_IMPORT_AVAILABLE = False
    # Minimal implementations for standalone use
    SLIPPAGE_ALERT_THRESHOLD = Decimal("0.001")  # 0.1%

    def calculate_slippage(
        expected_price: Optional[Decimal],
        fill_price: Decimal
    ) -> Decimal:
        """Calculate slippage as absolute percentage."""
        if expected_price is None or expected_price == 0:
            return Decimal("0")
        return abs(fill_price - expected_price) / expected_price

    def format_slippage_summary(
        total_slippage: Decimal,
        trade_count: int,
        max_slippage: Decimal
    ) -> str:
        """Format slippage summary for logs."""
        if trade_count == 0:
            return "Slippage: No trades"
        avg_slippage = total_slippage / trade_count
        return (
            f"Slippage Summary: "
            f"avg={float(avg_slippage) * 100:.4f}%, "
            f"max={float(max_slippage) * 100:.4f}%, "
            f"trades={trade_count}"
        )


# Try to import Hummingbot database models
try:
    from hummingbot.model.trade_fill import TradeFill
    from hummingbot.model.order import Order
    DB_IMPORT_AVAILABLE = True
except ImportError:
    DB_IMPORT_AVAILABLE = False
    TradeFill = None
    Order = None


# Expected backtest metrics for comparison (from Phase 1-3)
BACKTEST_METRICS = {
    "win_rate": 0.50,     # 50% from Phase 1 backtest
    "profit_factor": 1.2, # Expected from validation
    "max_drawdown": 0.20, # 20% limit
}


def generate_summary(
    trades: List[Dict],
    start_date: datetime,
    end_date: datetime,
) -> str:
    """
    Generate daily summary report.

    Args:
        trades: List of trade records with price, expected_price, pnl
        start_date: Summary period start
        end_date: Summary period end

    Returns:
        Formatted summary string
    """
    lines = []
    lines.append("=" * 60)
    lines.append("DAILY PERFORMANCE SUMMARY")
    lines.append(f"Period: {start_date.date()} to {end_date.date()}")
    lines.append("=" * 60)

    if not trades:
        lines.append("\nNo trades in this period.")
        return "\n".join(lines)

    # Calculate metrics
    total_trades = len(trades)
    winning_trades = sum(1 for t in trades if t.get("pnl", 0) > 0)
    win_rate = winning_trades / total_trades if total_trades > 0 else 0

    total_pnl = sum(Decimal(str(t.get("pnl", 0))) for t in trades)
    gross_profit = sum(Decimal(str(t.get("pnl", 0))) for t in trades if t.get("pnl", 0) > 0)
    gross_loss = abs(sum(Decimal(str(t.get("pnl", 0))) for t in trades if t.get("pnl", 0) < 0))
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else Decimal("inf")

    # Slippage metrics
    slippages = []
    for trade in trades:
        expected = trade.get("expected_price")
        fill = trade.get("fill_price")
        if expected and fill:
            slippages.append(calculate_slippage(Decimal(str(expected)), Decimal(str(fill))))

    total_slippage = sum(slippages) if slippages else Decimal("0")
    max_slippage = max(slippages) if slippages else Decimal("0")
    slippage_alerts = sum(1 for s in slippages if s > SLIPPAGE_ALERT_THRESHOLD)

    # Trade summary
    lines.append("\n--- TRADE SUMMARY ---")
    lines.append(f"Total Trades: {total_trades}")
    lines.append(f"Winning: {winning_trades} | Losing: {total_trades - winning_trades}")
    lines.append(f"Win Rate: {win_rate * 100:.1f}% (backtest: {BACKTEST_METRICS['win_rate'] * 100:.0f}%)")

    # Performance comparison
    win_rate_diff = (win_rate - BACKTEST_METRICS["win_rate"]) / BACKTEST_METRICS["win_rate"] * 100
    lines.append(f"Win Rate vs Backtest: {win_rate_diff:+.1f}%")

    if abs(win_rate_diff) > 20:
        lines.append("  [WARNING] Performance deviates >20% from backtest!")

    # PnL summary
    lines.append("\n--- PNL SUMMARY ---")
    lines.append(f"Total PnL: ${float(total_pnl):,.2f}")
    lines.append(f"Gross Profit: ${float(gross_profit):,.2f}")
    lines.append(f"Gross Loss: ${float(gross_loss):,.2f}")
    lines.append(f"Profit Factor: {float(profit_factor):.2f}")

    # Slippage summary
    lines.append("\n--- SLIPPAGE SUMMARY ---")
    lines.append(format_slippage_summary(total_slippage, len(slippages), max_slippage))
    lines.append(f"Alerts (>{float(SLIPPAGE_ALERT_THRESHOLD) * 100:.1f}%): {slippage_alerts}")

    if slippage_alerts > 0:
        lines.append("  [WARNING] High slippage detected on some trades")

    # Status
    lines.append("\n--- STATUS ---")
    if total_trades >= 50:
        lines.append("[OK] Trade count target met (50+)")
    else:
        lines.append(f"[PENDING] Trades: {total_trades}/50 target")

    if abs(win_rate_diff) <= 20:
        lines.append("[OK] Performance within 20% of backtest")

    lines.append("=" * 60)

    return "\n".join(lines)


def load_trades_from_db(
    db_path: str,
    start_timestamp: int,
    end_timestamp: int,
) -> List[Dict]:
    """
    Load trades from Hummingbot SQLite database.

    Args:
        db_path: Path to .db file
        start_timestamp: Start time in ms
        end_timestamp: End time in ms

    Returns:
        List of trade dictionaries with:
        - fill_price: Actual execution price
        - expected_price: Price at order creation (for slippage)
        - pnl: Profit/loss (calculated from entry/exit pairs)
        - trade_type: BUY or SELL
        - timestamp: Trade timestamp in ms
        - symbol: Trading pair
    """
    if not DB_IMPORT_AVAILABLE:
        logging.getLogger("daily_summary").warning(
            "Hummingbot models not available. Run in Hummingbot environment."
        )
        return []

    if not os.path.exists(db_path):
        return []

    try:
        # Create SQLAlchemy engine and session
        engine = create_engine(f"sqlite:///{db_path}")
        Session = sessionmaker(bind=engine)
        session = Session()

        # Query TradeFill with timestamp filter
        trades = TradeFill.get_trades(
            sql_session=session,
            start_time=start_timestamp,
            end_time=end_timestamp,
        )

        if not trades:
            session.close()
            return []

        # Convert to list of dicts with expected_price from Order
        result = []
        for trade in trades:
            expected_price = None
            if trade.order is not None:
                expected_price = float(trade.order.expected_price) if trade.order.expected_price else None

            result.append({
                "fill_price": float(trade.price),
                "expected_price": expected_price,
                "trade_type": trade.trade_type,
                "timestamp": trade.timestamp,
                "symbol": trade.symbol,
                "amount": float(trade.amount),
                "pnl": 0,  # Calculated in post-processing
            })

        # Calculate PnL from entry/exit pairs
        result = calculate_pnl_from_trades(result)

        session.close()
        return result

    except Exception as e:
        logging.getLogger("daily_summary").error(f"Database error: {e}")
        return []


def calculate_pnl_from_trades(trades: List[Dict]) -> List[Dict]:
    """
    Calculate PnL by matching entry and exit trades.

    Simple approach:
    - LONG: BUY at price X, SELL at price Y => PnL = (Y - X) * amount
    - SHORT: SELL at X, BUY at Y => PnL = (X - Y) * amount
    """
    if not trades:
        return trades

    # Group by symbol
    by_symbol: Dict[str, List[Dict]] = {}
    for trade in trades:
        symbol = trade.get("symbol", "UNKNOWN")
        if symbol not in by_symbol:
            by_symbol[symbol] = []
        by_symbol[symbol].append(trade)

    # Process each symbol's trades
    for symbol, symbol_trades in by_symbol.items():
        # Sort by timestamp
        symbol_trades.sort(key=lambda t: t["timestamp"])

        # Track open position
        position_side = None  # "LONG" or "SHORT"
        entry_price = Decimal("0")
        entry_amount = Decimal("0")

        for trade in symbol_trades:
            trade_type = trade["trade_type"]
            price = Decimal(str(trade["fill_price"]))
            amount = Decimal(str(trade["amount"]))

            if position_side is None:
                # Opening position
                position_side = "LONG" if trade_type == "BUY" else "SHORT"
                entry_price = price
                entry_amount = amount
            elif (position_side == "LONG" and trade_type == "SELL") or \
                 (position_side == "SHORT" and trade_type == "BUY"):
                # Closing position - calculate PnL
                if position_side == "LONG":
                    pnl = (price - entry_price) * min(amount, entry_amount)
                else:
                    pnl = (entry_price - price) * min(amount, entry_amount)

                trade["pnl"] = float(pnl)

                # Reset position
                position_side = None
                entry_price = Decimal("0")
                entry_amount = Decimal("0")
            else:
                # Adding to position
                entry_amount += amount

    return trades


def main():
    parser = argparse.ArgumentParser(description="Generate daily performance summary")
    parser.add_argument(
        "--date",
        type=str,
        help="Date to summarize (YYYY-MM-DD), defaults to yesterday"
    )
    parser.add_argument(
        "--db-dir",
        type=str,
        default="data",
        help="Directory containing .db files"
    )
    args = parser.parse_args()

    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    logger = logging.getLogger("daily_summary")

    # Determine date range
    if args.date:
        target_date = datetime.strptime(args.date, "%Y-%m-%d")
    else:
        target_date = datetime.now() - timedelta(days=1)

    start_date = target_date.replace(hour=0, minute=0, second=0, microsecond=0)
    end_date = start_date + timedelta(days=1)

    logger.info(f"Generating summary for {start_date.date()}")

    # Load trades from all databases
    all_trades = []
    db_dir = args.db_dir
    if os.path.exists(db_dir):
        for filename in os.listdir(db_dir):
            if filename.endswith(".db"):
                db_path = os.path.join(db_dir, filename)
                start_ts = int(start_date.timestamp() * 1000)
                end_ts = int(end_date.timestamp() * 1000)
                trades = load_trades_from_db(db_path, start_ts, end_ts)
                all_trades.extend(trades)

    # Generate and print summary
    summary = generate_summary(all_trades, start_date, end_date)
    print(summary)

    # Also log for persistence
    logger.info("Daily summary generated successfully")

    return 0


if __name__ == "__main__":
    sys.exit(main())
