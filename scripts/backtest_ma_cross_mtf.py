"""
Backtest Suite for MA Cross MTF Strategy

3-Phase parameter sweep:
  Phase 1: MA Type & Period sweep (SMA/EMA/WMA/LinReg x short/long periods)
  Phase 2: Risk Parameter sweep (SL/TP) on top configs from Phase 1
  Phase 3: Multi-pair validation with best config

Run: python scripts/backtest_ma_cross_mtf.py
"""
import asyncio
import csv
import json
import time
from dataclasses import asdict, dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

from hummingbot.strategy_v2.backtesting.backtesting_engine_base import BacktestingEngineBase

try:
    from controllers.directional_trading.ma_cross_mtf import MACrossMTFControllerConfig
except ImportError:
    import sys
    sys.path.insert(0, '.')
    from controllers.directional_trading.ma_cross_mtf import MACrossMTFControllerConfig


# ── Configuration ──────────────────────────────────────────────────────────────

# Use Binance for backtesting (Hyperliquid excluded from BacktestingDataProvider)
EXCHANGE = "binance_perpetual"
TRADE_COST = 0.00035

# Pairs to test (Binance format; map to Hyperliquid -USD for live)
PAIRS = ["BTC-USDT", "ETH-USDT", "SOL-USDT", "APT-USDT", "ARB-USDT", "SEI-USDT"]

DAYS_BACK = 30
AMOUNT_QUOTE = Decimal("1000")
LEVERAGE = 3

# ── Parameter Grid ─────────────────────────────────────────────────────────────

TRADING_INTERVALS = ["5m", "15m"]

MA_TYPE_OPTIONS = [1, 2, 3, 4]   # SMA, EMA, WMA, LinReg
MA_TYPE_NAMES = {1: "SMA", 2: "EMA", 3: "WMA", 4: "LINREG"}
SHORT_PERIOD_OPTIONS = [20, 50]
LONG_PERIOD_OPTIONS = [50, 100, 200]

MTF_OPTIONS = [
    {"use_mtf": False, "mtf_interval": "1h"},     # MAs on same TF
    {"use_mtf": True, "mtf_interval": "1h"},       # MAs on 1h
    {"use_mtf": True, "mtf_interval": "4h"},       # MAs on 4h
]

SL_OPTIONS = [0.02, 0.03, 0.05]
TP_OPTIONS = [0.04, 0.06, 0.10]

MIN_TRADES = 5  # Minimum trades to consider a result valid


# ── Data Classes ───────────────────────────────────────────────────────────────

@dataclass
class BacktestResult:
    pair: str
    interval: str
    ma_type: str
    short_period: int
    long_period: int
    use_mtf: bool
    mtf_interval: str
    stop_loss: float
    take_profit: float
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
    # Close-type accounting. The engine already computes these in results["close_types"]; the
    # script used to drop them. Without pct_time_limit you cannot tell "MA cross with a 2%/6%
    # triple barrier" apart from "a 4-hour hold after a crossover" -- time_limit is 3600*4 and a
    # 6% take-profit on 15m bars is close to unreachable.
    close_types: str = ""
    pct_time_limit: float = 0.0
    pct_stop_loss: float = 0.0
    pct_take_profit: float = 0.0
    trade_cost: float = 0.0


# ── Core Backtest Function ─────────────────────────────────────────────────────

async def run_single_backtest(
    pair: str,
    start_time: int,
    end_time: int,
    interval: str,
    ma_type: int,
    short_period: int,
    long_period: int,
    use_mtf: bool,
    mtf_interval: str,
    stop_loss: float,
    take_profit: float,
    trade_cost: float = TRADE_COST,
    engine: Optional[BacktestingEngineBase] = None,
) -> BacktestResult:
    """Run a single backtest with specific parameters."""

    ma_name = MA_TYPE_NAMES[ma_type]

    config = MACrossMTFControllerConfig(
        controller_name="ma_cross_mtf",
        controller_type="directional_trading",
        connector_name=EXCHANGE,
        trading_pair=pair,
        total_amount_quote=AMOUNT_QUOTE,
        leverage=LEVERAGE,
        max_executors_per_side=1,
        cooldown_time=300,

        # MA Cross settings
        interval=interval,
        ma_type=ma_type,
        short_period=short_period,
        long_period=long_period,
        use_mtf=use_mtf,
        mtf_interval=mtf_interval,

        # Risk settings
        stop_loss=Decimal(str(stop_loss)),
        take_profit=Decimal(str(take_profit)),
        time_limit=3600 * 4,
    )

    # Reuse a caller-supplied engine when given. run_backtesting() keeps its
    # BacktestingDataProvider across calls, and the provider skips refetching when the cached feed
    # already covers the requested range, so one engine turns N runs into one download instead of N.
    reuse = engine is not None
    if engine is None:
        engine = BacktestingEngineBase()

    try:
        if not reuse:
            await asyncio.sleep(0.5)  # Rate limit protection on fresh, uncached engines
        results = await engine.run_backtesting(
            controller_config=config,
            start=start_time,
            end=end_time,
            backtesting_resolution=interval,
            trade_cost=trade_cost
        )

        metrics = results["results"]
        total_trades = metrics.get("total_long", 0) + metrics.get("total_short", 0)

        close_types = metrics.get("close_types", {}) or {}
        if not isinstance(close_types, dict):
            close_types = {}
        closed_total = sum(close_types.values()) or 1

        def _pct(name: str) -> float:
            return close_types.get(name, 0) / closed_total * 100

        return BacktestResult(
            pair=pair,
            interval=interval,
            ma_type=ma_name,
            short_period=short_period,
            long_period=long_period,
            use_mtf=use_mtf,
            mtf_interval=mtf_interval if use_mtf else "-",
            stop_loss=stop_loss,
            take_profit=take_profit,
            trades=total_trades,
            win_rate=metrics.get("accuracy", 0) * 100,
            pnl_pct=metrics.get("net_pnl", 0) * 100,
            pnl_quote=metrics.get("net_pnl_quote", 0),
            sharpe=metrics.get("sharpe_ratio", 0),
            profit_factor=metrics.get("profit_factor", 0),
            max_drawdown=abs(metrics.get("max_drawdown_pct", 0)) * 100,
            avg_trade_pnl=metrics.get("net_pnl_quote", 0) / max(1, total_trades),
            success=True,
            close_types=json.dumps(close_types, sort_keys=True),
            pct_time_limit=_pct("TIME_LIMIT"),
            pct_stop_loss=_pct("STOP_LOSS"),
            pct_take_profit=_pct("TAKE_PROFIT"),
            trade_cost=trade_cost,
        )
    except Exception as e:
        return BacktestResult(
            pair=pair, interval=interval, ma_type=ma_name,
            short_period=short_period, long_period=long_period,
            use_mtf=use_mtf, mtf_interval=mtf_interval if use_mtf else "-",
            stop_loss=stop_loss, take_profit=take_profit,
            trades=0, win_rate=0, pnl_pct=0, pnl_quote=0,
            sharpe=0, profit_factor=0, max_drawdown=0, avg_trade_pnl=0,
            success=False, error=str(e)[:80], trade_cost=trade_cost,
        )


# ── Phase 1: MA Type & Period Sweep ───────────────────────────────────────────

async def phase1_ma_sweep(
    pairs: List[str],
    start_time: int,
    end_time: int
) -> List[BacktestResult]:
    """Sweep MA types, periods, intervals, and MTF modes with fixed risk params."""

    print("\n" + "=" * 90)
    print("PHASE 1: MA TYPE & PERIOD SWEEP")
    print("  Fixed: SL=3%, TP=6%")
    print("=" * 90)

    all_results: List[BacktestResult] = []

    # Build parameter combos
    combos = []
    for interval in TRADING_INTERVALS:
        for ma_type in MA_TYPE_OPTIONS:
            for short_p in SHORT_PERIOD_OPTIONS:
                for long_p in LONG_PERIOD_OPTIONS:
                    if short_p >= long_p:
                        continue
                    for mtf in MTF_OPTIONS:
                        combos.append((interval, ma_type, short_p, long_p, mtf))

    total = len(combos) * len(pairs)
    print(f"  Combos per pair: {len(combos)} | Pairs: {len(pairs)} | Total runs: {total}")

    current = 0
    for pair in pairs:
        print(f"\n  Testing {pair}...")
        for interval, ma_type, short_p, long_p, mtf in combos:
            current += 1
            result = await run_single_backtest(
                pair, start_time, end_time,
                interval=interval,
                ma_type=ma_type,
                short_period=short_p,
                long_period=long_p,
                use_mtf=mtf["use_mtf"],
                mtf_interval=mtf["mtf_interval"],
                stop_loss=0.03,
                take_profit=0.06,
            )
            all_results.append(result)

            if current % 20 == 0:
                print(f"    Progress: {current}/{total} ({current * 100 // total}%)", end="\r")

    print(f"\n  Completed {total} backtests" + " " * 30)

    # Show top 10 by Sharpe
    valid = [r for r in all_results if r.success and r.trades >= MIN_TRADES]
    valid.sort(key=lambda r: r.sharpe, reverse=True)

    print(f"\n  Top 10 Configurations (of {len(valid)} valid):")
    print(f"  {'Pair':<10} {'TF':<5} {'MA':<7} {'Short':>5} {'Long':>5} {'MTF':<5} {'Trades':>6} "
          f"{'Win%':>6} {'PnL%':>7} {'Sharpe':>7} {'PF':>6} {'MaxDD':>6}")
    print("  " + "-" * 88)

    for r in valid[:10]:
        mtf_str = r.mtf_interval if r.use_mtf else "OFF"
        print(f"  {r.pair:<10} {r.interval:<5} {r.ma_type:<7} {r.short_period:>5} {r.long_period:>5} "
              f"{mtf_str:<5} {r.trades:>6} {r.win_rate:>5.1f}% {r.pnl_pct:>+6.1f}% "
              f"{r.sharpe:>7.2f} {r.profit_factor:>5.2f} {r.max_drawdown:>5.1f}%")

    return all_results


# ── Phase 2: Risk Parameter Sweep ─────────────────────────────────────────────

def get_top_configs(results: List[BacktestResult], n: int = 3) -> List[Dict[str, Any]]:
    """Extract top N unique MA configurations by average Sharpe across pairs."""

    # Group by config key
    config_groups: Dict[str, List[BacktestResult]] = {}
    for r in results:
        if not r.success or r.trades < MIN_TRADES:
            continue
        key = f"{r.interval}|{r.ma_type}|{r.short_period}|{r.long_period}|{r.use_mtf}|{r.mtf_interval}"
        config_groups.setdefault(key, []).append(r)

    # Average Sharpe per config
    ranked = []
    for key, group in config_groups.items():
        avg_sharpe = sum(r.sharpe for r in group) / len(group)
        sample = group[0]
        ranked.append({
            "interval": sample.interval,
            "ma_type_id": MA_TYPE_OPTIONS[list(MA_TYPE_NAMES.values()).index(sample.ma_type)],
            "ma_type": sample.ma_type,
            "short_period": sample.short_period,
            "long_period": sample.long_period,
            "use_mtf": sample.use_mtf,
            "mtf_interval": sample.mtf_interval,
            "avg_sharpe": avg_sharpe,
            "pairs_tested": len(group),
        })

    ranked.sort(key=lambda x: x["avg_sharpe"], reverse=True)
    return ranked[:n]


async def phase2_risk_sweep(
    top_configs: List[Dict[str, Any]],
    pairs: List[str],
    start_time: int,
    end_time: int
) -> List[BacktestResult]:
    """Sweep SL/TP for top MA configurations."""

    print("\n" + "=" * 90)
    print("PHASE 2: RISK PARAMETER SWEEP (Top MA configs)")
    print(f"  SL options: {[f'{x * 100:.0f}%' for x in SL_OPTIONS]}")
    print(f"  TP options: {[f'{x * 100:.0f}%' for x in TP_OPTIONS]}")
    print("=" * 90)

    all_results: List[BacktestResult] = []
    total = len(top_configs) * len(SL_OPTIONS) * len(TP_OPTIONS) * len(pairs)
    current = 0

    for i, cfg in enumerate(top_configs):
        mtf_str = cfg["mtf_interval"] if cfg["use_mtf"] else "OFF"
        print(f"\n  Config #{i + 1}: {cfg['ma_type']} {cfg['short_period']}/{cfg['long_period']} "
              f"on {cfg['interval']} (MTF: {mtf_str}) | Avg Sharpe: {cfg['avg_sharpe']:.2f}")

        for sl in SL_OPTIONS:
            for tp in TP_OPTIONS:
                for pair in pairs:
                    current += 1
                    result = await run_single_backtest(
                        pair, start_time, end_time,
                        interval=cfg["interval"],
                        ma_type=cfg["ma_type_id"],
                        short_period=cfg["short_period"],
                        long_period=cfg["long_period"],
                        use_mtf=cfg["use_mtf"],
                        mtf_interval=cfg["mtf_interval"] if cfg["use_mtf"] else "1h",
                        stop_loss=sl,
                        take_profit=tp,
                    )
                    all_results.append(result)

                    if current % 10 == 0:
                        print(f"    Progress: {current}/{total} ({current * 100 // total}%)", end="\r")

    print(f"\n  Completed {total} backtests" + " " * 30)

    # Show best SL/TP combos
    valid = [r for r in all_results if r.success and r.trades >= MIN_TRADES]
    valid.sort(key=lambda r: r.sharpe, reverse=True)

    print("\n  Top 10 SL/TP Configurations:")
    print(f"  {'Pair':<10} {'TF':<5} {'MA':<7} {'S/L':>5} {'SL%':>5} {'TP%':>5} "
          f"{'Trades':>6} {'Win%':>6} {'PnL%':>7} {'Sharpe':>7} {'MaxDD':>6}")
    print("  " + "-" * 82)

    for r in valid[:10]:
        print(f"  {r.pair:<10} {r.interval:<5} {r.ma_type:<7} "
              f"{r.short_period:>2}/{r.long_period:<3} "
              f"{r.stop_loss * 100:>4.0f}% {r.take_profit * 100:>4.0f}% "
              f"{r.trades:>6} {r.win_rate:>5.1f}% {r.pnl_pct:>+6.1f}% "
              f"{r.sharpe:>7.2f} {r.max_drawdown:>5.1f}%")

    return all_results


# ── Phase 3: Multi-Pair Validation ────────────────────────────────────────────

def find_best_overall(phase2_results: List[BacktestResult]) -> Optional[Dict[str, Any]]:
    """Find the single best config by average Sharpe across all pairs."""

    config_groups: Dict[str, List[BacktestResult]] = {}
    for r in phase2_results:
        if not r.success or r.trades < MIN_TRADES:
            continue
        key = (f"{r.interval}|{r.ma_type}|{r.short_period}|{r.long_period}"
               f"|{r.use_mtf}|{r.mtf_interval}|{r.stop_loss}|{r.take_profit}")
        config_groups.setdefault(key, []).append(r)

    best_key = None
    best_avg_sharpe = -999
    for key, group in config_groups.items():
        avg_sharpe = sum(r.sharpe for r in group) / len(group)
        if avg_sharpe > best_avg_sharpe and len(group) >= 2:
            best_avg_sharpe = avg_sharpe
            best_key = key

    if best_key is None:
        return None

    sample = config_groups[best_key][0]
    return {
        "interval": sample.interval,
        "ma_type": sample.ma_type,
        "ma_type_id": list(MA_TYPE_NAMES.values()).index(sample.ma_type) + 1,
        "short_period": sample.short_period,
        "long_period": sample.long_period,
        "use_mtf": sample.use_mtf,
        "mtf_interval": sample.mtf_interval,
        "stop_loss": sample.stop_loss,
        "take_profit": sample.take_profit,
        "avg_sharpe": best_avg_sharpe,
        "results": config_groups[best_key],
    }


async def phase3_validation(
    best_config: Dict[str, Any],
    pairs: List[str],
    start_time: int,
    end_time: int
) -> List[BacktestResult]:
    """Run best config across all pairs for final validation."""

    print("\n" + "=" * 90)
    print("PHASE 3: MULTI-PAIR VALIDATION (Best Config)")
    mtf_str = best_config["mtf_interval"] if best_config["use_mtf"] else "OFF"
    print(f"  Config: {best_config['ma_type']} {best_config['short_period']}/{best_config['long_period']} "
          f"on {best_config['interval']} | MTF: {mtf_str} | "
          f"SL: {best_config['stop_loss'] * 100:.0f}% | TP: {best_config['take_profit'] * 100:.0f}%")
    print("=" * 90)

    results = []
    for pair in pairs:
        result = await run_single_backtest(
            pair, start_time, end_time,
            interval=best_config["interval"],
            ma_type=best_config["ma_type_id"],
            short_period=best_config["short_period"],
            long_period=best_config["long_period"],
            use_mtf=best_config["use_mtf"],
            mtf_interval=best_config["mtf_interval"] if best_config["use_mtf"] else "1h",
            stop_loss=best_config["stop_loss"],
            take_profit=best_config["take_profit"],
        )
        results.append(result)

    # Final results table
    print(f"\n  {'Pair':<10} {'Trades':>7} {'Win%':>7} {'PnL $':>10} {'PnL %':>8} "
          f"{'Sharpe':>8} {'PF':>7} {'MaxDD':>7}")
    print("  " + "-" * 70)

    total_pnl = 0
    valid_results = []
    for r in results:
        if r.success:
            valid_results.append(r)
            total_pnl += r.pnl_quote
            print(f"  {r.pair:<10} {r.trades:>7} {r.win_rate:>6.1f}% "
                  f"${r.pnl_quote:>8.2f} {r.pnl_pct:>+7.1f}% "
                  f"{r.sharpe:>8.2f} {r.profit_factor:>6.2f} {r.max_drawdown:>6.1f}%")
        else:
            print(f"  {r.pair:<10} FAILED: {r.error}")

    if valid_results:
        avg_sharpe = sum(r.sharpe for r in valid_results) / len(valid_results)
        avg_win = sum(r.win_rate for r in valid_results) / len(valid_results)
        worst_dd = max(r.max_drawdown for r in valid_results)

        print("  " + "-" * 70)
        print(f"  {'TOTAL':<10} {'':>7} {avg_win:>6.1f}% "
              f"${total_pnl:>8.2f} {'':>8} {avg_sharpe:>8.2f} {'':>7} {worst_dd:>6.1f}%")

    return results


# ── Output ─────────────────────────────────────────────────────────────────────

def save_results(
    phase1: List[BacktestResult],
    phase2: List[BacktestResult],
    phase3: List[BacktestResult],
    best_config: Optional[Dict[str, Any]],
):
    """Save results as JSON and CSV."""

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # JSON report
    report = {
        "timestamp": timestamp,
        "settings": {
            "exchange": EXCHANGE,
            "pairs": PAIRS,
            "days_back": DAYS_BACK,
            "trade_cost": TRADE_COST,
            "leverage": LEVERAGE,
        },
        "best_config": {
            k: v for k, v in (best_config or {}).items() if k != "results"
        },
        "phase1_top10": [asdict(r) for r in sorted(
            [r for r in phase1 if r.success and r.trades >= MIN_TRADES],
            key=lambda r: r.sharpe, reverse=True
        )[:10]],
        "phase2_top10": [asdict(r) for r in sorted(
            [r for r in phase2 if r.success and r.trades >= MIN_TRADES],
            key=lambda r: r.sharpe, reverse=True
        )[:10]],
        "phase3_results": [asdict(r) for r in phase3],
    }

    json_path = f"scripts/output/ma_cross_backtest_{timestamp}.json"
    with open(json_path, "w") as f:
        json.dump(report, f, indent=2, default=str)
    print(f"\n  JSON saved: {json_path}")

    # CSV with all results
    all_results = phase1 + phase2 + phase3
    csv_path = f"scripts/output/ma_cross_backtest_{timestamp}.csv"
    if all_results:
        with open(csv_path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=asdict(all_results[0]).keys())
            writer.writeheader()
            for r in all_results:
                writer.writerow(asdict(r))
        print(f"  CSV saved:  {csv_path}")


# ── Main ───────────────────────────────────────────────────────────────────────

async def main():
    print("\n" + "=" * 90)
    print("MA CROSS MTF - BACKTEST SUITE")
    print("=" * 90)

    now = int(time.time())
    start_time = now - (DAYS_BACK * 24 * 60 * 60)
    end_time = now

    print(f"\n  Period: {DAYS_BACK} days")
    print(f"  Exchange: {EXCHANGE} (data) -> hyperliquid_perpetual (live)")
    print(f"  Pairs: {', '.join(PAIRS)}")
    print(f"  Intervals: {TRADING_INTERVALS}")
    print("  MA Types: SMA, EMA, WMA, LinReg")
    print(f"  Short periods: {SHORT_PERIOD_OPTIONS} | Long periods: {LONG_PERIOD_OPTIONS}")
    print("  MTF modes: OFF, 1h, 4h")
    print(f"  Amount: ${AMOUNT_QUOTE} | Leverage: {LEVERAGE}x")

    t0 = time.time()

    # Phase 1: MA sweep
    phase1_results = await phase1_ma_sweep(PAIRS, start_time, end_time)

    # Get top 3 configs for Phase 2
    top_configs = get_top_configs(phase1_results, n=3)

    if not top_configs:
        print("\n  No valid configurations found in Phase 1. Exiting.")
        save_results(phase1_results, [], [], None)
        return

    # Phase 2: Risk parameter sweep
    phase2_results = await phase2_risk_sweep(top_configs, PAIRS, start_time, end_time)

    # Find best overall config
    best_config = find_best_overall(phase2_results)

    if not best_config:
        print("\n  No valid config found in Phase 2. Exiting.")
        save_results(phase1_results, phase2_results, [], None)
        return

    # Phase 3: Multi-pair validation
    phase3_results = await phase3_validation(best_config, PAIRS, start_time, end_time)

    # Summary
    elapsed = time.time() - t0
    print("\n" + "=" * 90)
    print("SUMMARY")
    print("=" * 90)

    mtf_str = best_config["mtf_interval"] if best_config["use_mtf"] else "OFF"
    print("\n  Best Configuration:")
    print(f"    MA Type:      {best_config['ma_type']}")
    print(f"    Periods:      {best_config['short_period']} / {best_config['long_period']}")
    print(f"    Interval:     {best_config['interval']}")
    print(f"    MTF:          {mtf_str}")
    print(f"    Stop Loss:    {best_config['stop_loss'] * 100:.0f}%")
    print(f"    Take Profit:  {best_config['take_profit'] * 100:.0f}%")
    print(f"    Avg Sharpe:   {best_config['avg_sharpe']:.2f}")
    print(f"\n  Elapsed: {elapsed:.0f}s ({elapsed / 60:.1f}m)")

    # Save
    save_results(phase1_results, phase2_results, phase3_results, best_config)

    print("\n" + "=" * 90)
    print("BACKTEST COMPLETE")
    print("=" * 90)


if __name__ == "__main__":
    asyncio.run(main())
