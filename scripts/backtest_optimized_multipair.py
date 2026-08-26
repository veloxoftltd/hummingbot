"""
Backtest the optimized per-pair timeframe strategy.

Tests all 6 pairs with their optimal intervals from Phase 13 optimization.
"""
import asyncio
import time
from datetime import datetime
from decimal import Decimal

from hummingbot.strategy_v2.backtesting.backtesting_engine_base import BacktestingEngineBase

try:
    from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1ControllerConfig
except ImportError:
    import sys
    sys.path.insert(0, '.')
    from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1ControllerConfig


# Optimized intervals from Phase 13
OPTIMIZED_INTERVALS = {
    "LINK-USDT": "1h",
    "ADA-USDT": "15m",
    "DOT-USDT": "15m",
    "XRP-USDT": "1h",
    "DOGE-USDT": "1h",
    "BTC-USDT": "1h",
}

# Backtest settings
EXCHANGE = "binance_perpetual"
TOTAL_AMOUNT = Decimal("500")  # $500 per pair
LEVERAGE = 10
DAYS_BACK = 30
TRADE_COST = 0.001  # 0.1%


async def backtest_pair(pair: str, interval: str) -> dict:
    """Run backtest for a single pair."""
    end_time = int(time.time())
    start_time = end_time - (DAYS_BACK * 24 * 60 * 60)

    config = RegimeFlexV1ControllerConfig(
        controller_name="regime_flex_v1",
        connector_name=EXCHANGE,
        trading_pair=pair,
        total_amount_quote=TOTAL_AMOUNT,
        leverage=LEVERAGE,
        interval=interval,
        per_pair_intervals=OPTIMIZED_INTERVALS,
        trend_interval="1h",
        direction_interval="4h",
        stop_loss=Decimal("0.02"),
        take_profit=Decimal("0.04"),
        time_limit=3600 * 4,
    )

    engine = BacktestingEngineBase()

    try:
        results = await engine.run_backtesting(
            controller_config=config,
            start=start_time,
            end=end_time,
            backtesting_resolution="1m",
            trade_cost=TRADE_COST
        )
        return {
            "pair": pair,
            "interval": interval,
            "success": True,
            "metrics": results["results"]
        }
    except Exception as e:
        return {
            "pair": pair,
            "interval": interval,
            "success": False,
            "error": str(e)
        }


async def run_all_backtests():
    """Run backtests for all pairs."""
    print("=" * 70)
    print("RegimeFlexV1 Optimized Multi-Pair Backtest")
    print("=" * 70)
    print("\nSettings:")
    print(f"  Period: {DAYS_BACK} days")
    print(f"  Amount per pair: ${TOTAL_AMOUNT}")
    print(f"  Leverage: {LEVERAGE}x")
    print(f"  Trade cost: {TRADE_COST * 100}%")
    print()

    all_results = []
    total_pnl = 0
    total_trades = 0

    for pair, interval in OPTIMIZED_INTERVALS.items():
        print(f"Backtesting {pair} ({interval})...", end=" ", flush=True)
        start = datetime.now()

        result = await backtest_pair(pair, interval)
        duration = (datetime.now() - start).total_seconds()

        if result["success"]:
            m = result["metrics"]
            trades = m.get("total_long", 0) + m.get("total_short", 0)
            pnl = m.get("net_pnl_quote", 0)
            win_rate = m.get("accuracy", 0) * 100
            sharpe = m.get("sharpe_ratio", 0)
            pf = m.get("profit_factor", 0)
            max_dd = m.get("max_drawdown_pct", 0)

            total_pnl += pnl
            total_trades += trades

            print(f"Done ({duration:.1f}s)")
            print(f"    Trades: {trades:3} | PnL: ${pnl:8.2f} | Win: {win_rate:5.1f}% | Sharpe: {sharpe:5.2f} | PF: {pf:4.2f} | DD: {max_dd:5.1f}%")

            all_results.append(result)
        else:
            print(f"FAILED: {result['error']}")

    # Summary
    print("\n" + "=" * 70)
    print("PORTFOLIO SUMMARY")
    print("=" * 70)

    print(f"\n{'Pair':<12} {'TF':>4} {'Trades':>7} {'PnL':>10} {'Win%':>7} {'Sharpe':>7} {'PF':>6} {'MaxDD':>7}")
    print("-" * 70)

    for r in all_results:
        if r["success"]:
            m = r["metrics"]
            trades = m.get("total_long", 0) + m.get("total_short", 0)
            pnl = m.get("net_pnl_quote", 0)
            win_rate = m.get("accuracy", 0) * 100
            sharpe = m.get("sharpe_ratio", 0)
            pf = m.get("profit_factor", 0)
            max_dd = m.get("max_drawdown_pct", 0)

            print(f"{r['pair']:<12} {r['interval']:>4} {trades:>7} ${pnl:>8.2f} {win_rate:>6.1f}% {sharpe:>7.2f} {pf:>6.2f} {max_dd:>6.1f}%")

    print("-" * 70)
    print(f"{'TOTAL':<12} {'':>4} {total_trades:>7} ${total_pnl:>8.2f}")

    # Portfolio metrics
    avg_sharpe = sum(r["metrics"].get("sharpe_ratio", 0) for r in all_results if r["success"]) / len(all_results)
    avg_win = sum(r["metrics"].get("accuracy", 0) for r in all_results if r["success"]) / len(all_results) * 100

    print("\nPortfolio Metrics:")
    print(f"  Total PnL: ${total_pnl:.2f}")
    print(f"  Total Trades: {total_trades}")
    print(f"  Avg Win Rate: {avg_win:.1f}%")
    print(f"  Avg Sharpe: {avg_sharpe:.2f}")

    if total_pnl > 0:
        print("\n  STATUS: PROFITABLE")
    else:
        print("\n  STATUS: NOT PROFITABLE - review strategy")

    return all_results


def main():
    return asyncio.run(run_all_backtests())


if __name__ == "__main__":
    main()
