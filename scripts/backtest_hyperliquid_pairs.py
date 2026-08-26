"""
Backtest Multiple Hyperliquid Pairs

Tests the conservative MTF confluence config (best performing)
across many Hyperliquid pairs to find the most profitable ones.

Run: python scripts/backtest_hyperliquid_pairs.py
"""
import asyncio
import json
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


# All major Hyperliquid pairs to test
PAIRS = [
    # Large caps
    "BTC-USDT", "ETH-USDT", "SOL-USDT", "BNB-USDT", "XRP-USDT",
    # Mid caps / Popular
    "DOGE-USDT", "LINK-USDT", "AVAX-USDT", "ADA-USDT", "MATIC-USDT",
    "DOT-USDT", "UNI-USDT", "ATOM-USDT", "LTC-USDT", "ARB-USDT",
    # Layer 2 / DeFi
    "OP-USDT", "APT-USDT", "SUI-USDT", "INJ-USDT", "SEI-USDT",
    # Meme / High volatility
    "PEPE-USDT", "WIF-USDT", "SHIB-USDT", "FLOKI-USDT", "BONK-USDT",
    # Other popular
    "FIL-USDT", "NEAR-USDT", "RUNE-USDT", "TIA-USDT", "JUP-USDT",
]

# Use binance for backtest data (more history), trade on hyperliquid
EXCHANGE = "binance_perpetual"
DAYS_BACK = 30
TRADE_COST = 0.0006  # 0.06% (Hyperliquid fees)

# Conservative config (best performer)
MTF_CONFIG = {
    "interval": "15m",
    "trend_interval": "4h",
    "direction_interval": "1d",
}


async def backtest_pair(pair: str) -> dict:
    """Run backtest for a single pair."""
    end_time = int(time.time())
    start_time = end_time - (DAYS_BACK * 24 * 60 * 60)

    config = RegimeFlexV1ControllerConfig(
        controller_name="regime_flex_v1",
        controller_type="directional_trading",
        connector_name=EXCHANGE,
        trading_pair=pair,
        total_amount_quote=Decimal("1000"),
        leverage=5,  # Match live config

        # Conservative MTF settings
        interval=MTF_CONFIG["interval"],
        trend_interval=MTF_CONFIG["trend_interval"],
        direction_interval=MTF_CONFIG["direction_interval"],

        # Confluence settings (2-of-3)
        confluence_min_agree=2,
        rsi_pullback_threshold=45.0,

        # Risk management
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

        metrics = results["results"]
        return {
            "pair": pair,
            "trades": metrics.get("total_long", 0) + metrics.get("total_short", 0),
            "win_rate": metrics.get("accuracy", 0) * 100,
            "pnl_pct": metrics.get("net_pnl", 0) * 100,
            "pnl_quote": metrics.get("net_pnl_quote", 0),
            "sharpe": metrics.get("sharpe_ratio", 0),
            "profit_factor": metrics.get("profit_factor", 0),
            "max_dd": metrics.get("max_drawdown_pct", 0),
            "avg_trade_pnl": metrics.get("net_pnl_quote", 0) / max(1, metrics.get("total_long", 0) + metrics.get("total_short", 0)),
            "success": True
        }
    except Exception as e:
        return {
            "pair": pair,
            "error": str(e),
            "success": False
        }


async def main():
    print("\n" + "=" * 80)
    print("HYPERLIQUID PAIRS BACKTEST - CONSERVATIVE CONFIG")
    print("=" * 80)
    print("\nConfig: 15m entry | 4h trend | 1d direction")
    print("Risk: 2% SL, 4% TP, 5x leverage")
    print(f"Test Period: {DAYS_BACK} days")
    print("Starting Capital: $1,000 per pair")
    print(f"\nTesting {len(PAIRS)} pairs...")
    print("=" * 80)

    results = []

    for i, pair in enumerate(PAIRS, 1):
        print(f"[{i:2}/{len(PAIRS)}] {pair:<12}", end=" ", flush=True)
        result = await backtest_pair(pair)

        if result["success"]:
            pnl_color = "\033[92m" if result["pnl_pct"] > 0 else "\033[91m"
            reset = "\033[0m"
            print(f"Trades: {result['trades']:>3} | Win: {result['win_rate']:>5.1f}% | "
                  f"PnL: {pnl_color}${result['pnl_quote']:>7.2f}{reset} ({result['pnl_pct']:>+6.1f}%) | "
                  f"Sharpe: {result['sharpe']:>5.2f}")
            results.append(result)
        else:
            print(f"\033[93mSkipped - {result.get('error', 'No data')[:30]}\033[0m")

    # Sort by PnL
    profitable = sorted([r for r in results if r["pnl_pct"] > 0],
                        key=lambda x: x["pnl_pct"], reverse=True)

    # Summary
    print("\n" + "=" * 80)
    print("TOP PROFITABLE PAIRS (sorted by PnL %)")
    print("=" * 80)
    print(f"\n{'Rank':<5} {'Pair':<12} {'Trades':>7} {'Win%':>7} {'PnL $':>10} {'PnL %':>8} {'Sharpe':>8} {'PF':>6} {'MaxDD':>8}")
    print("-" * 80)

    for i, r in enumerate(profitable[:15], 1):
        print(f"{i:<5} {r['pair']:<12} {r['trades']:>7} {r['win_rate']:>6.1f}% "
              f"${r['pnl_quote']:>8.2f} {r['pnl_pct']:>+7.1f}% {r['sharpe']:>8.2f} "
              f"{r['profit_factor']:>6.2f} {r['max_dd'] * 100:>7.1f}%")

    # Recommended pairs
    print("\n" + "=" * 80)
    print("RECOMMENDED PAIRS FOR LIVE TRADING")
    print("=" * 80)

    # Filter: PnL > 20%, Sharpe > 1.5, Profit Factor > 1.3
    recommended = [r for r in profitable
                   if r["pnl_pct"] > 20 and r["sharpe"] > 1.5 and r["profit_factor"] > 1.3]

    if recommended:
        print("\nHigh confidence (PnL > 20%, Sharpe > 1.5, PF > 1.3):")
        for r in recommended:
            hl_pair = r['pair'].replace('-USDT', '-USD')  # Hyperliquid format
            print(f"  ✓ {hl_pair:<12} PnL: +${r['pnl_quote']:.0f} ({r['pnl_pct']:+.1f}%) | Sharpe: {r['sharpe']:.2f}")
    else:
        print("\nNo pairs met all criteria. Top 5 by Sharpe:")
        top_sharpe = sorted(profitable, key=lambda x: x["sharpe"], reverse=True)[:5]
        for r in top_sharpe:
            hl_pair = r['pair'].replace('-USDT', '-USD')
            print(f"  • {hl_pair:<12} Sharpe: {r['sharpe']:.2f} | PnL: +${r['pnl_quote']:.0f}")

    # Total stats
    print("\n" + "=" * 80)
    print("PORTFOLIO SUMMARY (if trading all profitable pairs)")
    print("=" * 80)

    if profitable:
        total_pnl = sum(r['pnl_quote'] for r in profitable)
        avg_win = sum(r['win_rate'] for r in profitable) / len(profitable)
        avg_sharpe = sum(r['sharpe'] for r in profitable) / len(profitable)

        print(f"\n  Profitable pairs: {len(profitable)} / {len(results)}")
        print(f"  Total PnL: ${total_pnl:,.2f}")
        print(f"  Avg Win Rate: {avg_win:.1f}%")
        print(f"  Avg Sharpe: {avg_sharpe:.2f}")

    # Save results
    output_file = f"scripts/output/hyperliquid_pairs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, 'w') as f:
        json.dump({
            "config": MTF_CONFIG,
            "days": DAYS_BACK,
            "pairs_tested": len(PAIRS),
            "profitable_pairs": len(profitable),
            "results": sorted(results, key=lambda x: x.get("pnl_pct", -999), reverse=True)
        }, f, indent=2, default=str)
    print(f"\n  Results saved to: {output_file}")


if __name__ == "__main__":
    asyncio.run(main())
