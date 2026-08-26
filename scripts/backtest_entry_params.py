"""
Backtest Entry Parameters for MTF Confluence Strategy

Tests relaxed entry conditions to generate more trades:
1. RSI thresholds: 30/70, 35/65, 40/60
2. Min indicators agree: 1, 2
3. ADX threshold: 10, 12, 15

Run: python scripts/backtest_entry_params.py
"""
import asyncio
import json
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict

from hummingbot.strategy_v2.backtesting.backtesting_engine_base import BacktestingEngineBase

try:
    from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1ControllerConfig
except ImportError:
    import sys
    sys.path.insert(0, '.')
    from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1ControllerConfig


# Top performers - use Binance for backtesting (more reliable data)
PAIRS = ["APT-USDT", "ARB-USDT", "FIL-USDT"]  # SEI not on Binance perpetual
EXCHANGE = "binance_perpetual"
TRADE_COST = 0.0004  # Binance taker fee

# Parameter grid for entry conditions
RSI_OPTIONS = [
    (30, 70),   # Current (strict)
    (35, 65),   # Relaxed
    (40, 60),   # More relaxed
]
MIN_INDICATORS_OPTIONS = [1, 2]  # 1-of-3 vs 2-of-3 rule
ADX_OPTIONS = [10, 12, 15]  # Lower = more trending signals

# Fixed parameters
LEVERAGE = 3
STOP_LOSS = 0.04  # 4%
TAKE_PROFIT = 0.08  # 8%


@dataclass
class BacktestResult:
    pair: str
    params: Dict[str, Any]
    trades: int
    win_rate: float
    pnl_pct: float
    sharpe: float
    max_drawdown: float
    success: bool
    error: str = ""


async def run_single_backtest(
    pair: str,
    start_time: int,
    end_time: int,
    rsi_oversold: float,
    rsi_overbought: float,
    min_agree: int,
    adx_threshold: float,
) -> BacktestResult:
    """Run a single backtest with specific parameters."""

    config = RegimeFlexV1ControllerConfig(
        connector_name=EXCHANGE,
        trading_pair=pair,
        candles_connector=EXCHANGE,
        candles_trading_pair=pair,
        interval="15m",
        trend_interval="4h",
        direction_interval="1d",
        total_amount_quote=Decimal("100"),
        leverage=LEVERAGE,
        # Entry parameters being tested
        rsi_oversold=rsi_oversold,
        rsi_overbought=rsi_overbought,
        confluence_min_agree=min_agree,
        adx_trend_threshold=adx_threshold,
        # Fixed risk parameters
        stop_loss=Decimal(str(STOP_LOSS)),
        take_profit=Decimal(str(TAKE_PROFIT)),
    )

    params = {
        "rsi_oversold": rsi_oversold,
        "rsi_overbought": rsi_overbought,
        "min_agree": min_agree,
        "adx_threshold": adx_threshold,
    }

    try:
        engine = BacktestingEngineBase()
        results = await engine.run_backtesting(
            controller_config=config,
            start=start_time,
            end=end_time,
            backtesting_resolution="15m",
            trade_cost=TRADE_COST,
        )

        metrics = results.get("results", {})
        executors = results.get("executors", [])

        return BacktestResult(
            pair=pair,
            params=params,
            trades=len(executors),
            win_rate=metrics.get("accuracy", 0) * 100,
            pnl_pct=metrics.get("net_pnl", 0) * 100,
            sharpe=metrics.get("sharpe_ratio", 0),
            max_drawdown=metrics.get("max_drawdown_pct", 0),
            success=True,
        )

    except Exception as e:
        return BacktestResult(
            pair=pair,
            params=params,
            trades=0,
            win_rate=0,
            pnl_pct=0,
            sharpe=0,
            max_drawdown=0,
            success=False,
            error=str(e),
        )


async def main():
    # 30-day backtest period
    end_time = int(datetime.now().timestamp() * 1000)
    start_time = end_time - (30 * 24 * 60 * 60 * 1000)  # 30 days

    print("=" * 70)
    print("MTF CONFLUENCE ENTRY PARAMETER OPTIMIZATION")
    print("=" * 70)
    print("Period: 30 days")
    print(f"Pairs: {', '.join(PAIRS)}")
    print(f"Fixed: SL={STOP_LOSS * 100}%, TP={TAKE_PROFIT * 100}%, Leverage={LEVERAGE}x")
    print()
    print("Testing parameters:")
    print(f"  RSI thresholds: {RSI_OPTIONS}")
    print(f"  Min indicators: {MIN_INDICATORS_OPTIONS}")
    print(f"  ADX threshold: {ADX_OPTIONS}")
    print("=" * 70)

    all_results = []

    total_tests = len(PAIRS) * len(RSI_OPTIONS) * len(MIN_INDICATORS_OPTIONS) * len(ADX_OPTIONS)
    current = 0

    for pair in PAIRS:
        print(f"\n{'=' * 50}")
        print(f"TESTING: {pair}")
        print(f"{'=' * 50}")

        for rsi_os, rsi_ob in RSI_OPTIONS:
            for min_agree in MIN_INDICATORS_OPTIONS:
                for adx in ADX_OPTIONS:
                    current += 1
                    print(f"\n[{current}/{total_tests}] RSI={rsi_os}/{rsi_ob}, MinAgree={min_agree}, ADX={adx}")

                    result = await run_single_backtest(
                        pair=pair,
                        start_time=start_time,
                        end_time=end_time,
                        rsi_oversold=rsi_os,
                        rsi_overbought=rsi_ob,
                        min_agree=min_agree,
                        adx_threshold=adx,
                    )

                    all_results.append(result)

                    if result.success:
                        print(f"  Trades: {result.trades}, PnL: {result.pnl_pct:.1f}%, "
                              f"WinRate: {result.win_rate:.1f}%, Sharpe: {result.sharpe:.2f}")
                    else:
                        print(f"  ERROR: {result.error[:50]}")

    # Summary
    print("\n" + "=" * 70)
    print("RESULTS SUMMARY - TOP 10 BY TRADES (with positive PnL)")
    print("=" * 70)

    # Filter for positive PnL and sort by trades
    profitable = [r for r in all_results if r.success and r.pnl_pct > 0]
    profitable.sort(key=lambda x: x.trades, reverse=True)

    print(f"\n{'Pair':<12} {'RSI':<10} {'MinAgr':<8} {'ADX':<6} {'Trades':<8} {'PnL%':<10} {'WinRate':<10} {'Sharpe':<8}")
    print("-" * 80)

    for r in profitable[:10]:
        rsi_str = f"{r.params['rsi_oversold']:.0f}/{r.params['rsi_overbought']:.0f}"
        print(f"{r.pair:<12} {rsi_str:<10} {r.params['min_agree']:<8} {r.params['adx_threshold']:<6} "
              f"{r.trades:<8} {r.pnl_pct:<10.1f} {r.win_rate:<10.1f} {r.sharpe:<8.2f}")

    # Best parameters by pair
    print("\n" + "=" * 70)
    print("RECOMMENDED PARAMETERS PER PAIR (highest trades with positive PnL)")
    print("=" * 70)

    for pair in PAIRS:
        pair_results = [r for r in profitable if r.pair == pair]
        if pair_results:
            best = max(pair_results, key=lambda x: x.trades)
            print(f"\n{pair}:")
            print(f"  RSI: {best.params['rsi_oversold']}/{best.params['rsi_overbought']}")
            print(f"  Min Indicators: {best.params['min_agree']}")
            print(f"  ADX Threshold: {best.params['adx_threshold']}")
            print(f"  Expected: {best.trades} trades, {best.pnl_pct:.1f}% PnL, {best.win_rate:.1f}% win rate")

    # Save results
    output = {
        "timestamp": datetime.now().isoformat(),
        "period_days": 30,
        "pairs": PAIRS,
        "results": [
            {
                "pair": r.pair,
                "params": r.params,
                "trades": r.trades,
                "pnl_pct": r.pnl_pct,
                "win_rate": r.win_rate,
                "sharpe": r.sharpe,
                "max_drawdown": r.max_drawdown,
                "success": r.success,
            }
            for r in all_results
        ],
    }

    filename = f"scripts/output/entry_params_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(filename, "w") as f:
        json.dump(output, f, indent=2)
    print(f"\nResults saved to: {filename}")


if __name__ == "__main__":
    asyncio.run(main())
