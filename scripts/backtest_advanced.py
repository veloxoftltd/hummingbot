"""
Advanced Backtest Suite for MTF Confluence Strategy

Features:
1. Walk-Forward Analysis (train 60 days, test 30 days)
2. Parameter Optimization (SL, TP, ADX threshold)
3. Leverage Comparison (3x, 5x, 10x)
4. Drawdown Analysis
5. Risk Metrics

Run: python scripts/backtest_advanced.py
"""
import asyncio
import json
import statistics
import time
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List

from hummingbot.strategy_v2.backtesting.backtesting_engine_base import BacktestingEngineBase

try:
    from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1ControllerConfig
except ImportError:
    import sys
    sys.path.insert(0, '.')
    from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1ControllerConfig


# Original top performers from initial backtest
# Use OKX for backtesting (Hyperliquid excluded, Binance/Bybit geo-restricted)
# Will trade live on Hyperliquid
PAIRS = ["FIL-USDT", "APT-USDT", "TIA-USDT"]
EXCHANGE = "okx_perpetual"
TRADE_COST = 0.00035  # Using Hyperliquid fees for realistic estimates

# Conservative MTF config (baseline)
BASELINE_CONFIG = {
    "interval": "15m",
    "trend_interval": "4h",
    "direction_interval": "1d",
}

# Wider parameter ranges for better optimization
SL_OPTIONS = [0.03, 0.04, 0.05]    # 3%, 4%, 5% (wider stops)
TP_OPTIONS = [0.06, 0.08, 0.10]    # 6%, 8%, 10% (larger targets)
ADX_OPTIONS = [15, 25]              # ADX threshold (lower = more trades)
LEVERAGE_OPTIONS = [3, 5]           # Lower leverage for safety


@dataclass
class BacktestResult:
    pair: str
    params: Dict[str, Any]
    trades: int
    win_rate: float
    pnl_pct: float
    pnl_quote: float
    sharpe: float
    profit_factor: float
    max_drawdown: float
    avg_trade_pnl: float
    success: bool
    error: str = ""


async def run_single_backtest(
    pair: str,
    start_time: int,
    end_time: int,
    stop_loss: float,
    take_profit: float,
    adx_threshold: float,
    leverage: int
) -> BacktestResult:
    """Run a single backtest with specific parameters."""

    config = RegimeFlexV1ControllerConfig(
        controller_name="regime_flex_v1",
        controller_type="directional_trading",
        connector_name=EXCHANGE,
        trading_pair=pair,
        total_amount_quote=Decimal("1000"),
        leverage=leverage,

        # MTF settings
        interval=BASELINE_CONFIG["interval"],
        trend_interval=BASELINE_CONFIG["trend_interval"],
        direction_interval=BASELINE_CONFIG["direction_interval"],

        # Optimizable parameters
        stop_loss=Decimal(str(stop_loss)),
        take_profit=Decimal(str(take_profit)),
        adx_trend_threshold=adx_threshold,

        # Fixed settings
        confluence_min_agree=2,
        time_limit=3600 * 4,
    )

    engine = BacktestingEngineBase()

    try:
        results = await engine.run_backtesting(
            controller_config=config,
            start=start_time,
            end=end_time,
            backtesting_resolution="15m",  # Match strategy interval for faster execution
            trade_cost=TRADE_COST
        )

        metrics = results["results"]
        total_trades = metrics.get("total_long", 0) + metrics.get("total_short", 0)

        return BacktestResult(
            pair=pair,
            params={
                "stop_loss": stop_loss,
                "take_profit": take_profit,
                "adx_threshold": adx_threshold,
                "leverage": leverage
            },
            trades=total_trades,
            win_rate=metrics.get("accuracy", 0) * 100,
            pnl_pct=metrics.get("net_pnl", 0) * 100,
            pnl_quote=metrics.get("net_pnl_quote", 0),
            sharpe=metrics.get("sharpe_ratio", 0),
            profit_factor=metrics.get("profit_factor", 0),
            max_drawdown=abs(metrics.get("max_drawdown_pct", 0)) * 100,
            avg_trade_pnl=metrics.get("net_pnl_quote", 0) / max(1, total_trades),
            success=True
        )
    except Exception as e:
        return BacktestResult(
            pair=pair,
            params={
                "stop_loss": stop_loss,
                "take_profit": take_profit,
                "adx_threshold": adx_threshold,
                "leverage": leverage
            },
            trades=0, win_rate=0, pnl_pct=0, pnl_quote=0,
            sharpe=0, profit_factor=0, max_drawdown=0, avg_trade_pnl=0,
            success=False, error=str(e)[:50]
        )


async def optimize_parameters(pair: str, start_time: int, end_time: int) -> Dict:
    """Find optimal SL/TP/ADX for a pair using training period."""

    print(f"\n  Optimizing {pair}...")
    best_result = None
    best_sharpe = -999
    all_results = []

    total_combos = len(SL_OPTIONS) * len(TP_OPTIONS) * len(ADX_OPTIONS)
    current = 0

    for sl in SL_OPTIONS:
        for tp in TP_OPTIONS:
            for adx in ADX_OPTIONS:
                current += 1
                result = await run_single_backtest(
                    pair, start_time, end_time,
                    stop_loss=sl, take_profit=tp,
                    adx_threshold=adx, leverage=5
                )

                if result.success:
                    all_results.append(result)
                    # Optimize for Sharpe ratio (risk-adjusted returns)
                    if result.sharpe > best_sharpe and result.trades >= 10:
                        best_sharpe = result.sharpe
                        best_result = result

                if current % 12 == 0:
                    print(f"    Progress: {current}/{total_combos}", end="\r")

    print(f"    Tested {total_combos} combinations" + " " * 20)

    return {
        "pair": pair,
        "best_params": best_result.params if best_result else None,
        "best_sharpe": best_sharpe,
        "best_pnl": best_result.pnl_pct if best_result else 0,
        "all_results": all_results
    }


async def walk_forward_test(pair: str, optimal_params: Dict, test_start: int, test_end: int) -> BacktestResult:
    """Test optimal parameters on out-of-sample data."""

    if not optimal_params:
        return None

    return await run_single_backtest(
        pair, test_start, test_end,
        stop_loss=optimal_params["stop_loss"],
        take_profit=optimal_params["take_profit"],
        adx_threshold=optimal_params["adx_threshold"],
        leverage=5
    )


async def compare_leverage(pair: str, params: Dict, start_time: int, end_time: int) -> List[BacktestResult]:
    """Compare different leverage levels."""

    results = []
    for lev in LEVERAGE_OPTIONS:
        result = await run_single_backtest(
            pair, start_time, end_time,
            stop_loss=params["stop_loss"],
            take_profit=params["take_profit"],
            adx_threshold=params["adx_threshold"],
            leverage=lev
        )
        results.append(result)
    return results


async def main():
    print("\n" + "=" * 80)
    print("ADVANCED BACKTEST SUITE - MTF CONFLUENCE STRATEGY")
    print("=" * 80)

    # Time periods (reduced for faster execution)
    now = int(time.time())
    train_days = 30
    test_days = 15

    train_start = now - ((train_days + test_days) * 24 * 60 * 60)
    train_end = now - (test_days * 24 * 60 * 60)
    test_start = train_end
    test_end = now

    print(f"\nTraining Period: {train_days} days (optimization)")
    print(f"Testing Period: {test_days} days (validation)")
    print(f"Pairs: {', '.join(PAIRS)}")
    print("\nParameter Grid:")
    print(f"  Stop Loss: {[f'{x * 100}%' for x in SL_OPTIONS]}")
    print(f"  Take Profit: {[f'{x * 100}%' for x in TP_OPTIONS]}")
    print(f"  ADX Threshold: {ADX_OPTIONS}")
    print(f"  Leverage: {LEVERAGE_OPTIONS}")

    all_results = {
        "optimization": {},
        "walk_forward": {},
        "leverage_comparison": {},
        "summary": {}
    }

    # ===== PHASE 1: Parameter Optimization =====
    print("\n" + "=" * 80)
    print("PHASE 1: PARAMETER OPTIMIZATION (Training Period)")
    print("=" * 80)

    optimal_params = {}
    for pair in PAIRS:
        opt_result = await optimize_parameters(pair, train_start, train_end)
        optimal_params[pair] = opt_result["best_params"]
        all_results["optimization"][pair] = {
            "best_params": opt_result["best_params"],
            "best_sharpe": opt_result["best_sharpe"],
            "best_pnl": opt_result["best_pnl"]
        }

        if opt_result["best_params"]:
            print(f"  {pair}: SL={opt_result['best_params']['stop_loss'] * 100:.1f}% "
                  f"TP={opt_result['best_params']['take_profit'] * 100:.1f}% "
                  f"ADX={opt_result['best_params']['adx_threshold']} "
                  f"→ Sharpe={opt_result['best_sharpe']:.2f}")

    # ===== PHASE 2: Walk-Forward Validation =====
    print("\n" + "=" * 80)
    print("PHASE 2: WALK-FORWARD VALIDATION (Testing Period)")
    print("=" * 80)

    print(f"\n{'Pair':<12} {'Trades':>8} {'Win%':>8} {'PnL $':>10} {'PnL %':>8} {'Sharpe':>8} {'MaxDD':>8}")
    print("-" * 80)

    wf_results = []
    for pair in PAIRS:
        if optimal_params[pair]:
            result = await walk_forward_test(pair, optimal_params[pair], test_start, test_end)
            if result and result.success:
                wf_results.append(result)
                all_results["walk_forward"][pair] = {
                    "trades": result.trades,
                    "win_rate": result.win_rate,
                    "pnl_pct": result.pnl_pct,
                    "pnl_quote": result.pnl_quote,
                    "sharpe": result.sharpe,
                    "max_drawdown": result.max_drawdown,
                    "params": result.params
                }
                print(f"{pair:<12} {result.trades:>8} {result.win_rate:>7.1f}% "
                      f"${result.pnl_quote:>8.2f} {result.pnl_pct:>+7.1f}% "
                      f"{result.sharpe:>8.2f} {result.max_drawdown:>7.1f}%")

    # ===== PHASE 3: Leverage Comparison =====
    print("\n" + "=" * 80)
    print("PHASE 3: LEVERAGE COMPARISON")
    print("=" * 80)

    print(f"\n{'Pair':<12} {'Lev':>5} {'PnL $':>10} {'PnL %':>8} {'Sharpe':>8} {'MaxDD':>8} {'Risk-Adj':>10}")
    print("-" * 80)

    for pair in PAIRS:
        if optimal_params[pair]:
            lev_results = await compare_leverage(pair, optimal_params[pair], test_start, test_end)
            all_results["leverage_comparison"][pair] = []

            for r in lev_results:
                if r.success:
                    # Risk-adjusted score: Sharpe / MaxDD
                    risk_adj = r.sharpe / max(0.01, r.max_drawdown / 100)
                    all_results["leverage_comparison"][pair].append({
                        "leverage": r.params["leverage"],
                        "pnl_quote": r.pnl_quote,
                        "pnl_pct": r.pnl_pct,
                        "sharpe": r.sharpe,
                        "max_drawdown": r.max_drawdown,
                        "risk_adjusted": risk_adj
                    })
                    print(f"{pair:<12} {r.params['leverage']:>4}x ${r.pnl_quote:>8.2f} "
                          f"{r.pnl_pct:>+7.1f}% {r.sharpe:>8.2f} {r.max_drawdown:>7.1f}% "
                          f"{risk_adj:>10.2f}")

    # ===== SUMMARY =====
    print("\n" + "=" * 80)
    print("SUMMARY: OPTIMAL CONFIGURATION")
    print("=" * 80)

    if wf_results:
        total_pnl = sum(r.pnl_quote for r in wf_results)
        avg_win_rate = statistics.mean(r.win_rate for r in wf_results)
        avg_sharpe = statistics.mean(r.sharpe for r in wf_results)
        avg_drawdown = statistics.mean(r.max_drawdown for r in wf_results)
        max_drawdown = max(r.max_drawdown for r in wf_results)

        print(f"\n  Walk-Forward Results ({test_days} days out-of-sample):")
        print("  ─────────────────────────────────────────")
        print(f"  Total PnL:        ${total_pnl:,.2f}")
        print(f"  Avg Win Rate:     {avg_win_rate:.1f}%")
        print(f"  Avg Sharpe:       {avg_sharpe:.2f}")
        print(f"  Avg Max Drawdown: {avg_drawdown:.1f}%")
        print(f"  Worst Drawdown:   {max_drawdown:.1f}%")

        all_results["summary"] = {
            "test_period_days": test_days,
            "total_pnl": total_pnl,
            "avg_win_rate": avg_win_rate,
            "avg_sharpe": avg_sharpe,
            "avg_max_drawdown": avg_drawdown,
            "worst_drawdown": max_drawdown
        }

        print("\n  Optimal Parameters per Pair:")
        print("  ─────────────────────────────────────────")
        for pair in PAIRS:
            if optimal_params[pair]:
                p = optimal_params[pair]
                print(f"  {pair:<12}: SL={p['stop_loss'] * 100:.1f}%  TP={p['take_profit'] * 100:.1f}%  ADX={p['adx_threshold']}")

        # Recommend best leverage
        print("\n  Leverage Recommendation:")
        print("  ─────────────────────────────────────────")
        for lev in LEVERAGE_OPTIONS:
            lev_pnls = []
            lev_dds = []
            for pair in PAIRS:
                if pair in all_results["leverage_comparison"]:
                    for lr in all_results["leverage_comparison"][pair]:
                        if lr["leverage"] == lev:
                            lev_pnls.append(lr["pnl_quote"])
                            lev_dds.append(lr["max_drawdown"])
            if lev_pnls:
                print(f"  {lev}x: Total PnL=${sum(lev_pnls):,.0f}, Avg MaxDD={statistics.mean(lev_dds):.1f}%")

    # Save results
    output_file = f"scripts/output/advanced_backtest_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, 'w') as f:
        json.dump(all_results, f, indent=2, default=str)
    print(f"\n  Results saved to: {output_file}")

    print("\n" + "=" * 80)
    print("BACKTEST COMPLETE")
    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())
