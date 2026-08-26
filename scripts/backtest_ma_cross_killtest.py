"""
MA Cross MTF - out-of-sample kill test.

Runs the config UNCHANGED over a window the March parameter sweep never saw, across a grid of
trading timeframes and honest cost assumptions. Answers one question: does the edge survive?

Why this window: the sweep ran 2026-04-06/07 with DAYS_BACK=30, so it saw through ~2026-04-07.
Everything from 2026-04-08 onward accumulated after the parameters were frozen, which makes it
genuinely out-of-sample without needing a walk-forward harness.

Grid:
    trading timeframe   15m + 1h MTF   |   1h + 4h MTF
    trade_cost          0.0005 (optimistic) | 0.0012 (fees+funding+spread) | 0.0020 (pessimistic)

Reports portfolio-level aggregates, not per-pair cherry-picks, plus the close-type distribution.

Run: python scripts/backtest_ma_cross_killtest.py
     python scripts/backtest_ma_cross_killtest.py --timeframe 15m+1h   (one cell only)

Rows are written to the CSV as each run finishes. An earlier version only wrote at the very
end, and lost 108 completed runs when the process was interrupted.

The clean 2026-08-26 re-run on fixed code used `--timeframe 15m+1h`, which is the cell the
contaminated 2026-08-25 run headlined and the one D14 found strictly better than 1h+4h.
Result: -8.72% at trade_cost 0.0012 across 24 pairs, against +4.01% before the look-ahead in
controllers/directional_trading/ma_cross_mtf.py was fixed.
"""
import argparse
import asyncio
import csv
import json
import time
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
from typing import Dict, List

try:
    from scripts.backtest_ma_cross_mtf import BacktestResult, run_single_backtest
except ImportError:
    import sys
    sys.path.insert(0, '.')
    from scripts.backtest_ma_cross_mtf import BacktestResult, run_single_backtest

from hummingbot.strategy_v2.backtesting.backtesting_engine_base import BacktestingEngineBase

OOS_START = datetime(2026, 4, 8, tzinfo=timezone.utc)

PAIRS = [
    "BTC-USDT", "ETH-USDT", "SOL-USDT", "APT-USDT", "ARB-USDT", "SEI-USDT",
    "BNB-USDT", "LINK-USDT", "OP-USDT", "DOT-USDT", "XRP-USDT", "SUI-USDT",
    "AAVE-USDT", "ADA-USDT", "AVAX-USDT", "BCH-USDT", "EGLD-USDT", "ETC-USDT",
    "MINA-USDT", "NEAR-USDT", "YFI-USDT", "SUPER-USDT", "TRUMP-USDT", "KAITO-USDT",
]

TIMEFRAMES = [
    {"label": "15m+1h", "interval": "15m", "mtf_interval": "1h"},
    {"label": "1h+4h", "interval": "1h", "mtf_interval": "4h"},
]

TRADE_COSTS = [0.0005, 0.0012, 0.0020]

BASE = {"ma_type": 3, "short_period": 20, "long_period": 50, "use_mtf": True,
        "stop_loss": 0.02, "take_profit": 0.06}


async def main(timeframes=None):
    timeframes = timeframes or TIMEFRAMES
    start_ts = int(OOS_START.timestamp())
    end_ts = int(time.time())
    days = (end_ts - start_ts) / 86400
    print("=" * 78)
    print("MA CROSS MTF - OUT-OF-SAMPLE KILL TEST")
    print(f"  window : {OOS_START:%Y-%m-%d} -> {datetime.now(timezone.utc):%Y-%m-%d}  ({days:.0f} days)")
    print(f"  pairs  : {len(PAIRS)}")
    print(f"  grid   : {len(timeframes)} timeframes x {len(TRADE_COSTS)} cost levels")
    print(f"  runs   : {len(PAIRS) * len(timeframes) * len(TRADE_COSTS)}")
    print("=" * 78, flush=True)

    # One engine for the whole grid: its BacktestingDataProvider caches candle feeds, so each
    # (pair, interval) downloads once instead of once per run.
    engine = BacktestingEngineBase()
    rows: List[BacktestResult] = []
    done = 0
    total = len(PAIRS) * len(timeframes) * len(TRADE_COSTS)

    # Stream rows to disk as they finish. A grid this long will eventually be interrupted, and
    # holding everything in memory until the end means one kill discards every completed run.
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    csv_path = f"scripts/output/ma_cross_killtest_{stamp}.csv"
    csv_file = None
    writer = None

    try:
        for tf in timeframes:
            for pair in PAIRS:
                for cost in TRADE_COSTS:
                    r = await run_single_backtest(
                        pair, start_ts, end_ts,
                        interval=tf["interval"], mtf_interval=tf["mtf_interval"],
                        trade_cost=cost, engine=engine, **BASE,
                    )
                    rows.append(r)
                    if writer is None:
                        csv_file = open(csv_path, "w", newline="")
                        writer = csv.DictWriter(csv_file, fieldnames=list(asdict(r).keys()))
                        writer.writeheader()
                    writer.writerow(asdict(r))
                    csv_file.flush()
                    done += 1
                    if done % 12 == 0 or done == total:
                        print(f"  {done}/{total}", flush=True)
    finally:
        if csv_file is not None:
            csv_file.close()

    print()
    print("=" * 78)
    print("PORTFOLIO AGGREGATE  (all pairs pooled - the unit you would actually trade)")
    print("=" * 78)
    hdr = f"{'timeframe':<10} {'cost':>7} {'trades':>7} {'net $':>10} {'ret%':>7} {'win%':>6} {'pairs+':>7} {'TL%':>6} {'SL%':>5} {'TP%':>5}"
    print(hdr)
    print("-" * len(hdr))

    summary: List[Dict] = []
    for tf in timeframes:
        for cost in TRADE_COSTS:
            sub = [r for r in rows if r.interval == tf["interval"] and abs(r.trade_cost - cost) < 1e-9 and r.success]
            if not sub:
                continue
            trades = sum(r.trades for r in sub)
            net = sum(r.pnl_quote for r in sub)
            deployed = 1000.0 * len(sub)          # AMOUNT_QUOTE per pair
            ret = net / deployed * 100 if deployed else 0.0
            profitable = sum(1 for r in sub if r.pnl_quote > 0)
            wins = sum(r.win_rate / 100 * r.trades for r in sub)
            winpct = wins / trades * 100 if trades else 0.0
            ct: Counter = Counter()
            for r in sub:
                if r.close_types:
                    ct.update(json.loads(r.close_types))
            tot_ct = sum(ct.values()) or 1
            row = {
                "timeframe": tf["label"], "trade_cost": cost, "trades": trades,
                "net_quote": round(net, 2), "return_pct": round(ret, 3),
                "win_pct": round(winpct, 1), "pairs_profitable": profitable, "pairs": len(sub),
                "pct_time_limit": round(ct.get("TIME_LIMIT", 0) / tot_ct * 100, 1),
                "pct_stop_loss": round(ct.get("STOP_LOSS", 0) / tot_ct * 100, 1),
                "pct_take_profit": round(ct.get("TAKE_PROFIT", 0) / tot_ct * 100, 1),
            }
            summary.append(row)
            print(f"{tf['label']:<10} {cost:>7.4f} {trades:>7} {net:>10.2f} {ret:>7.2f} "
                  f"{winpct:>6.1f} {profitable:>4}/{len(sub):<2} {row['pct_time_limit']:>6.1f} "
                  f"{row['pct_stop_loss']:>5.1f} {row['pct_take_profit']:>5.1f}")

    with open(f"scripts/output/ma_cross_killtest_{stamp}.json", "w") as f:
        json.dump({
            "window_start": OOS_START.isoformat(), "window_end": datetime.now(timezone.utc).isoformat(),
            "days": round(days, 1), "pairs": PAIRS, "base_config": BASE,
            "summary": summary, "results": [asdict(r) for r in rows],
        }, f, indent=2)

    print()
    print(f"saved: scripts/output/ma_cross_killtest_{stamp}.csv / .json")
    failures = [r for r in rows if not r.success]
    if failures:
        print(f"WARNING: {len(failures)} runs failed, e.g. {failures[0].pair}: {failures[0].error}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeframe", choices=[tf["label"] for tf in TIMEFRAMES],
                        help="restrict the grid to one timeframe cell")
    args = parser.parse_args()
    selected = [tf for tf in TIMEFRAMES if tf["label"] == args.timeframe] if args.timeframe else None
    asyncio.run(main(selected))
