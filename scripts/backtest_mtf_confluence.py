"""
Multi-Timeframe Confluence Backtest using RegimeFlexV1

Tests different MTF configurations:
1. Aggressive: 5m entry, 15m trend, 1h direction
2. Balanced: 5m entry, 1h trend, 4h direction (default)
3. Conservative: 15m entry, 4h trend, 1d direction

Each uses 2-of-3 indicator confluence (RSI + MACD + BB)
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


# Test pairs
PAIRS = ["BTC-USDT", "ETH-USDT", "DOGE-USDT", "XRP-USDT", "LINK-USDT"]
EXCHANGE = "binance_perpetual"
DAYS_BACK = 30
TRADE_COST = 0.001

# MTF Configurations to test
MTF_CONFIGS = {
    "aggressive": {
        "interval": "5m",
        "trend_interval": "15m",
        "direction_interval": "1h",
        "description": "Fast signals, quick entries"
    },
    "balanced": {
        "interval": "5m",
        "trend_interval": "1h",
        "direction_interval": "4h",
        "description": "Default - good balance"
    },
    "conservative": {
        "interval": "15m",
        "trend_interval": "4h",
        "direction_interval": "1d",
        "description": "Fewer but higher quality signals"
    }
}


async def backtest_config(pair: str, config_name: str, mtf_config: dict) -> dict:
    """Run backtest for a single pair/config combination."""
    end_time = int(time.time())
    start_time = end_time - (DAYS_BACK * 24 * 60 * 60)

    config = RegimeFlexV1ControllerConfig(
        controller_name="regime_flex_v1",
        controller_type="directional_trading",
        connector_name=EXCHANGE,
        trading_pair=pair,
        total_amount_quote=Decimal("1000"),
        leverage=10,

        # MTF settings from config
        interval=mtf_config["interval"],
        trend_interval=mtf_config["trend_interval"],
        direction_interval=mtf_config["direction_interval"],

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
            "config": config_name,
            "trades": metrics.get("total_long", 0) + metrics.get("total_short", 0),
            "win_rate": metrics.get("accuracy", 0) * 100,
            "pnl_pct": metrics.get("net_pnl", 0) * 100,
            "pnl_quote": metrics.get("net_pnl_quote", 0),
            "sharpe": metrics.get("sharpe_ratio", 0),
            "profit_factor": metrics.get("profit_factor", 0),
            "max_dd": metrics.get("max_drawdown_pct", 0),
            "success": True
        }
    except Exception as e:
        return {
            "pair": pair,
            "config": config_name,
            "error": str(e),
            "success": False
        }


async def main():
    print("\n" + "=" * 70)
    print("MULTI-TIMEFRAME CONFLUENCE BACKTEST")
    print("=" * 70)
    print("\nStrategy: RegimeFlexV1 with 2-of-3 Indicator Confluence")
    print("Indicators: RSI + MACD + Bollinger Bands")
    print("Regime Filter: ADX > 25 (trending only)")
    print("\nRisk: 2% SL, 4% TP, 4h time limit")
    print(f"Test Period: {DAYS_BACK} days")
    print(f"Trade Cost: {TRADE_COST * 100}%")

    all_results = []

    for config_name, mtf_config in MTF_CONFIGS.items():
        print(f"\n{'=' * 70}")
        print(f"Testing: {config_name.upper()}")
        print(f"  Entry: {mtf_config['interval']} | Trend: {mtf_config['trend_interval']} | Direction: {mtf_config['direction_interval']}")
        print(f"  {mtf_config['description']}")
        print("=" * 70)

        config_results = []
        for pair in PAIRS:
            print(f"  Backtesting {pair}...", end=" ", flush=True)
            result = await backtest_config(pair, config_name, mtf_config)

            if result["success"]:
                print(f"Trades: {result['trades']:>3} | Win: {result['win_rate']:>5.1f}% | PnL: {result['pnl_pct']:>6.2f}%")
                config_results.append(result)
            else:
                print(f"Error: {result.get('error', 'Unknown')[:40]}")

            all_results.append(result)

        # Config summary
        if config_results:
            avg_trades = sum(r['trades'] for r in config_results) / len(config_results)
            avg_win = sum(r['win_rate'] for r in config_results) / len(config_results)
            total_pnl = sum(r['pnl_pct'] for r in config_results)
            avg_sharpe = sum(r['sharpe'] for r in config_results) / len(config_results)
            avg_pf = sum(r['profit_factor'] for r in config_results) / len(config_results)

            print(f"\n  {config_name.upper()} Summary:")
            print(f"    Avg Trades: {avg_trades:.0f}")
            print(f"    Avg Win Rate: {avg_win:.1f}%")
            print(f"    Total PnL: {total_pnl:.2f}%")
            print(f"    Avg Sharpe: {avg_sharpe:.2f}")
            print(f"    Avg Profit Factor: {avg_pf:.2f}")

    # Final comparison
    print("\n" + "=" * 70)
    print("CONFIGURATION COMPARISON")
    print("=" * 70)

    print(f"\n{'Config':<15} {'Trades':>8} {'Win%':>8} {'TotalPnL%':>10} {'Sharpe':>8} {'PF':>8}")
    print("-" * 70)

    for config_name in MTF_CONFIGS.keys():
        config_results = [r for r in all_results if r.get("config") == config_name and r.get("success")]
        if config_results:
            total_trades = sum(r['trades'] for r in config_results)
            avg_win = sum(r['win_rate'] for r in config_results) / len(config_results)
            total_pnl = sum(r['pnl_pct'] for r in config_results)
            avg_sharpe = sum(r['sharpe'] for r in config_results) / len(config_results)
            avg_pf = sum(r['profit_factor'] for r in config_results) / len(config_results)

            print(f"{config_name:<15} {total_trades:>8} {avg_win:>7.1f}% {total_pnl:>9.2f}% {avg_sharpe:>8.2f} {avg_pf:>8.2f}")

    # Best per pair
    print("\n" + "=" * 70)
    print("BEST CONFIG PER PAIR")
    print("=" * 70)

    for pair in PAIRS:
        pair_results = [r for r in all_results if r.get("pair") == pair and r.get("success") and r.get("trades", 0) > 0]
        if pair_results:
            best = max(pair_results, key=lambda x: x.get("sharpe", 0))
            print(f"  {pair:<12}: {best['config']:<15} (Sharpe: {best['sharpe']:.2f}, PnL: {best['pnl_pct']:.2f}%)")

    # Save results
    import json
    output_file = f"scripts/output/mtf_confluence_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, 'w') as f:
        json.dump({
            "strategy": "regime_flex_v1_mtf_confluence",
            "configs_tested": MTF_CONFIGS,
            "pairs": PAIRS,
            "days": DAYS_BACK,
            "results": all_results
        }, f, indent=2, default=str)
    print(f"\nResults saved to: {output_file}")


if __name__ == "__main__":
    asyncio.run(main())
