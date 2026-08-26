"""
MA Cross MTF - Multi-Pair Validation

Tests the best config from the main backtest sweep across an expanded pair list.

Best config (from prior sweep): WMA 20/50 on 15m + 1h MTF, SL 2%, TP 6%

Run: python scripts/backtest_ma_cross_validate.py
"""
import asyncio
import csv
import json
import time
from dataclasses import asdict
from datetime import datetime
from typing import List

try:
    from scripts.backtest_ma_cross_mtf import BacktestResult, run_single_backtest
except ImportError:
    import sys
    sys.path.insert(0, '.')
    from scripts.backtest_ma_cross_mtf import BacktestResult, run_single_backtest


# ── Best Configuration (from prior sweep) ─────────────────────────────────────

BEST_CONFIG = {
    "interval": "15m",
    "ma_type": 3,           # WMA
    "short_period": 20,
    "long_period": 50,
    "use_mtf": True,
    "mtf_interval": "1h",
    "stop_loss": 0.02,
    "take_profit": 0.06,
}

# ── Expanded Pair List ────────────────────────────────────────────────────────
# Filtered to crypto pairs available on Binance Perpetual

PAIRS = [
    # Originally validated (re-test for consistency)
    "BTC-USDT",
    "ETH-USDT",
    "SOL-USDT",
    "APT-USDT",
    "ARB-USDT",
    "SEI-USDT",
    # New pairs from your watchlist
    "BNB-USDT",
    "LINK-USDT",
    "OP-USDT",
    "DOT-USDT",
    "XRP-USDT",
    "SUI-USDT",
    "AAVE-USDT",
    "ADA-USDT",
    "AVAX-USDT",
    "BCH-USDT",
    "EGLD-USDT",
    "ETC-USDT",
    "MINA-USDT",
    "NEAR-USDT",
    "YFI-USDT",
    "SUPER-USDT",
    "TRUMP-USDT",
    "KAITO-USDT",
]

DAYS_BACK = 30


# ── Run Validation ────────────────────────────────────────────────────────────

async def main():
    print("\n" + "=" * 90)
    print("MA CROSS MTF - MULTI-PAIR VALIDATION")
    print("=" * 90)

    print("\n  Configuration:")
    print("    MA Type:     WMA")
    print(f"    Periods:     {BEST_CONFIG['short_period']} / {BEST_CONFIG['long_period']}")
    print(f"    Interval:    {BEST_CONFIG['interval']}")
    print(f"    MTF:         {BEST_CONFIG['mtf_interval']}")
    print(f"    Stop Loss:   {BEST_CONFIG['stop_loss'] * 100:.0f}%")
    print(f"    Take Profit: {BEST_CONFIG['take_profit'] * 100:.0f}%")
    print(f"\n  Period: {DAYS_BACK} days")
    print(f"  Pairs:  {len(PAIRS)} (Binance perpetual)")
    print()

    now = int(time.time())
    start_time = now - (DAYS_BACK * 24 * 60 * 60)
    end_time = now

    print(f"  {'Pair':<12} {'Trades':>7} {'Win%':>7} {'PnL $':>10} {'PnL %':>8} "
          f"{'Sharpe':>8} {'PF':>7} {'MaxDD':>7}")
    print("  " + "-" * 72)

    results: List[BacktestResult] = []
    t0 = time.time()

    for pair in PAIRS:
        try:
            result = await run_single_backtest(
                pair, start_time, end_time,
                interval=BEST_CONFIG["interval"],
                ma_type=BEST_CONFIG["ma_type"],
                short_period=BEST_CONFIG["short_period"],
                long_period=BEST_CONFIG["long_period"],
                use_mtf=BEST_CONFIG["use_mtf"],
                mtf_interval=BEST_CONFIG["mtf_interval"],
                stop_loss=BEST_CONFIG["stop_loss"],
                take_profit=BEST_CONFIG["take_profit"],
            )
            results.append(result)

            if result.success:
                print(f"  {result.pair:<12} {result.trades:>7} {result.win_rate:>6.1f}% "
                      f"${result.pnl_quote:>8.2f} {result.pnl_pct:>+7.1f}% "
                      f"{result.sharpe:>8.2f} {result.profit_factor:>6.2f} "
                      f"{result.max_drawdown:>6.1f}%")
            else:
                print(f"  {pair:<12} FAILED: {result.error}")

        except Exception as e:
            print(f"  {pair:<12} ERROR: {str(e)[:60]}")

    elapsed = time.time() - t0

    # Aggregate stats
    valid = [r for r in results if r.success and r.trades > 0]
    print("  " + "-" * 72)

    if valid:
        total_pnl = sum(r.pnl_quote for r in valid)
        total_trades = sum(r.trades for r in valid)
        avg_win = sum(r.win_rate for r in valid) / len(valid)
        avg_sharpe = sum(r.sharpe for r in valid) / len(valid)
        avg_pnl_pct = sum(r.pnl_pct for r in valid) / len(valid)
        worst_dd = max(r.max_drawdown for r in valid)
        profitable = sum(1 for r in valid if r.pnl_quote > 0)
        positive_sharpe = sum(1 for r in valid if r.sharpe > 0)

        print(f"  {'TOTAL':<12} {total_trades:>7} {avg_win:>6.1f}% "
              f"${total_pnl:>8.2f} {avg_pnl_pct:>+7.1f}% "
              f"{avg_sharpe:>8.2f} {'':>7} {worst_dd:>6.1f}%")

        print(f"\n  Summary ({len(valid)}/{len(PAIRS)} valid):")
        print(f"    Profitable pairs:    {profitable}/{len(valid)} ({profitable * 100 // len(valid)}%)")
        print(f"    Positive Sharpe:     {positive_sharpe}/{len(valid)} ({positive_sharpe * 100 // len(valid)}%)")
        print(f"    Total PnL:           ${total_pnl:,.2f}")
        print(f"    Avg PnL per pair:    {avg_pnl_pct:+.1f}%")
        print(f"    Avg Sharpe:          {avg_sharpe:.2f}")
        print(f"    Avg Win Rate:        {avg_win:.1f}%")
        print(f"    Worst Drawdown:      {worst_dd:.1f}%")

        # Top 5 and bottom 5
        sorted_results = sorted(valid, key=lambda r: r.sharpe, reverse=True)

        print("\n  Top 5 by Sharpe:")
        for r in sorted_results[:5]:
            print(f"    {r.pair:<12} Sharpe={r.sharpe:>6.2f}  PnL={r.pnl_pct:>+6.1f}%  "
                  f"Win%={r.win_rate:>5.1f}  Trades={r.trades}")

        print("\n  Bottom 5 by Sharpe:")
        for r in sorted_results[-5:]:
            print(f"    {r.pair:<12} Sharpe={r.sharpe:>6.2f}  PnL={r.pnl_pct:>+6.1f}%  "
                  f"Win%={r.win_rate:>5.1f}  Trades={r.trades}")

    print(f"\n  Elapsed: {elapsed:.0f}s ({elapsed / 60:.1f}m)")

    # Save results
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    json_path = f"scripts/output/ma_cross_validate_{timestamp}.json"
    json_data = {
        "timestamp": timestamp,
        "config": BEST_CONFIG,
        "days_back": DAYS_BACK,
        "results": [asdict(r) for r in results],
    }
    with open(json_path, "w") as f:
        json.dump(json_data, f, indent=2, default=str)
    print(f"\n  JSON saved: {json_path}")

    if results:
        csv_path = f"scripts/output/ma_cross_validate_{timestamp}.csv"
        with open(csv_path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=asdict(results[0]).keys())
            writer.writeheader()
            for r in results:
                writer.writerow(asdict(r))
        print(f"  CSV saved:  {csv_path}")

    print("\n" + "=" * 90)
    print("VALIDATION COMPLETE")
    print("=" * 90)


if __name__ == "__main__":
    asyncio.run(main())
