"""
Scan every Hyperliquid perp for a tradeable edge — and test whether the scan means anything.

The obvious way to run this is: backtest N pairs, rank them, trade the winners. That is exactly
the reasoning that produced this project's earlier "20 of 24 pairs profitable" claim, and it is
not sound. With ~170 correlated pairs and a zero-alpha strategy you expect roughly half to look
profitable by chance, and the top decile to look excellent. Ranking cannot tell you which of
those two worlds you are in.

So this script does not just rank. It runs one backtest per pair over a long window, splits each
pair's executors at the midpoint into TRAIN and TEST halves, and then asks the only question that
matters:

    does being profitable in TRAIN predict being profitable in TEST?

If selection carries no information — Spearman rank correlation near zero, top-decile TEST return
no better than the average pair — then the ranked list is noise and trading its top names is
gambling. That verdict is reported explicitly, not left for the reader to infer.

Hyperliquid is in BacktestingDataProvider.EXCLUDED_CONNECTORS, so Binance USDT perps are used as
the data proxy, matching each Hyperliquid contract by base asset (Hyperliquid's 'k' prefix means
the 1000x contract, e.g. kPEPE -> 1000PEPE).

Run: python research/scan_hyperliquid_pairs.py
     python research/scan_hyperliquid_pairs.py --days 280 --limit 40
"""
import argparse
import asyncio
import csv
import json
import statistics
import sys
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hummingbot.strategy_v2.backtesting.backtesting_engine_base import BacktestingEngineBase  # noqa: E402
from scripts.backtest_ma_cross_mtf import MACrossMTFControllerConfig  # noqa: E402

HL_INFO = "https://api.hyperliquid.xyz/info"
BINANCE_INFO = "https://fapi.binance.com/fapi/v1/exchangeInfo"

BASE = {"ma_type": 3, "short_period": 20, "long_period": 50, "use_mtf": True,
        "mtf_interval": "1h", "interval": "15m", "stop_loss": 0.02, "take_profit": 0.06}
AMOUNT_QUOTE = 1000
TRADE_COST = 0.0012


@dataclass
class PairResult:
    pair: str
    hl_name: str
    train_pnl: float = 0.0
    test_pnl: float = 0.0
    train_trades: int = 0
    test_trades: int = 0
    error: str = ""

    @property
    def ok(self) -> bool:
        return not self.error and (self.train_trades + self.test_trades) > 0


def _post_json(url: str, payload: dict) -> dict:
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def _get_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.loads(r.read())


def hl_to_binance(name: str) -> str:
    """Hyperliquid prefixes 1000x-denominated contracts with 'k': kPEPE is Binance's 1000PEPE."""
    if name.startswith("k") and name[1:].isupper():
        return "1000" + name[1:]
    return name


def scannable_pairs() -> List[tuple]:
    live = [c["name"] for c in _post_json(HL_INFO, {"type": "meta"})["universe"]
            if not c.get("isDelisted")]
    binance = {s["baseAsset"] for s in _get_json(BINANCE_INFO)["symbols"]
               if s["quoteAsset"] == "USDT" and s["status"] == "TRADING"
               and s["contractType"] == "PERPETUAL"}
    out = []
    for name in live:
        base = hl_to_binance(name)
        if base in binance:
            out.append((name, f"{base}-USDT"))
    return out


async def run_pair(hl_name: str, pair: str, start: int, mid: int, end: int, engine) -> PairResult:
    res = PairResult(pair=pair, hl_name=hl_name)
    config = MACrossMTFControllerConfig(
        controller_name="ma_cross_mtf", controller_type="directional_trading",
        connector_name="binance_perpetual", trading_pair=pair,
        candles_connector="binance_perpetual", candles_trading_pair=pair,
        total_amount_quote=AMOUNT_QUOTE, **BASE,
    )
    try:
        out = await engine.run_backtesting(
            controller_config=config, start=start, end=end,
            backtesting_resolution=BASE["interval"], trade_cost=TRADE_COST,
        )
    except Exception as exc:
        res.error = f"{type(exc).__name__}: {str(exc).splitlines()[0][:70]}"
        return res

    # One backtest, split by executor timestamp. Running two backtests would refetch the same
    # candles and risk the halves seeing subtly different data.
    for ex in out["executors"]:
        pnl = float(getattr(ex, "net_pnl_quote", 0.0))
        if ex.timestamp < mid:
            res.train_pnl += pnl
            res.train_trades += 1
        else:
            res.test_pnl += pnl
            res.test_trades += 1
    return res


def spearman(xs: List[float], ys: List[float]) -> Optional[float]:
    """Rank correlation, ties averaged. None when there is nothing to correlate."""
    n = len(xs)
    if n < 3:
        return None

    def ranks(v):
        order = sorted(range(n), key=lambda i: v[i])
        r = [0.0] * n
        i = 0
        while i < n:
            j = i
            while j + 1 < n and v[order[j + 1]] == v[order[i]]:
                j += 1
            avg = (i + j) / 2 + 1
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r

    rx, ry = ranks(xs), ranks(ys)
    mx, my = statistics.fmean(rx), statistics.fmean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    dx = sum((a - mx) ** 2 for a in rx) ** 0.5
    dy = sum((b - my) ** 2 for b in ry) ** 0.5
    return num / (dx * dy) if dx and dy else None


def report(rows: List[PairResult], days: int) -> Dict:
    ok = [r for r in rows if r.ok]
    if len(ok) < 5:
        print(f"\nOnly {len(ok)} pairs produced trades; nothing to conclude.")
        return {}

    train_profitable = sum(1 for r in ok if r.train_pnl > 0)
    test_profitable = sum(1 for r in ok if r.test_pnl > 0)
    rho = spearman([r.train_pnl for r in ok], [r.test_pnl for r in ok])

    ranked = sorted(ok, key=lambda r: -r.train_pnl)
    top_n = max(3, len(ok) // 10)
    top = ranked[:top_n]
    top_test = statistics.fmean(r.test_pnl for r in top)
    all_test = statistics.fmean(r.test_pnl for r in ok)
    top_test_profitable = sum(1 for r in top if r.test_pnl > 0)

    half = days // 2
    print()
    print("=" * 92)
    print("DOES SELECTING ON THE FIRST HALF PREDICT THE SECOND?")
    print("=" * 92)
    print(f"  pairs with trades            : {len(ok)}")
    print(f"  profitable in TRAIN (~{half}d)  : {train_profitable}/{len(ok)} "
          f"({100 * train_profitable / len(ok):.0f}%)")
    print(f"  profitable in TEST  (~{half}d)  : {test_profitable}/{len(ok)} "
          f"({100 * test_profitable / len(ok):.0f}%)")
    print(f"  Spearman rank corr TRAIN->TEST : {rho:+.3f}" if rho is not None else "  rho: n/a")
    print()
    print(f"  Top {top_n} pairs by TRAIN pnl:")
    for r in top[:10]:
        print(f"     {r.hl_name:<12} train {r.train_pnl:+9.2f}   ->   test {r.test_pnl:+9.2f}")
    print()
    print(f"  mean TEST pnl, top {top_n} selected on TRAIN : {top_test:+9.2f}")
    print(f"  mean TEST pnl, all {len(ok)} pairs           : {all_test:+9.2f}")
    print(f"  of the top {top_n}, profitable in TEST       : {top_test_profitable}/{top_n}")
    print()

    edge = top_test - all_test
    if rho is None or abs(rho) < 0.15:
        verdict = ("NO SELECTION SIGNAL. Train rank does not predict test rank, so the ranked "
                   "list is noise and trading its top names is gambling, not edge.")
    elif edge <= 0:
        verdict = ("SELECTION IS COUNTERPRODUCTIVE. Pairs chosen on the first half do WORSE in "
                   "the second than the average pair.")
    else:
        verdict = (f"Possible weak selection signal (rho={rho:+.3f}, top-decile advantage "
                   f"{edge:+.2f}). Treat as a hypothesis, not a result: re-test on a third "
                   f"window before risking money.")
    print(f"  VERDICT: {verdict}")
    print("=" * 92)
    return {"pairs": len(ok), "train_profitable": train_profitable,
            "test_profitable": test_profitable, "spearman": rho,
            "top_n": top_n, "top_test_mean": top_test, "all_test_mean": all_test,
            "verdict": verdict}


async def main(days: int, limit: Optional[int]):
    pairs = scannable_pairs()
    if limit:
        pairs = pairs[:limit]
    end = int(time.time())
    start = end - days * 86400
    mid = start + (end - start) // 2

    print("=" * 92)
    print("HYPERLIQUID PAIR SCAN - ma_cross_mtf, Binance USDT perps as the data proxy")
    print(f"  pairs  : {len(pairs)}")
    print(f"  window : {days} days, split at the midpoint into TRAIN and TEST")
    print(f"  cost   : {TRADE_COST}   size: {AMOUNT_QUOTE} quote per pair")
    print("=" * 92, flush=True)

    engine = BacktestingEngineBase()
    rows: List[PairResult] = []
    stamp = time.strftime("%Y%m%d_%H%M%S", time.gmtime())
    path = f"scripts/output/hl_pair_scan_{stamp}.csv"
    fh = open(path, "w", newline="")
    w = csv.writer(fh)
    w.writerow(["hl_name", "pair", "train_pnl", "test_pnl", "train_trades", "test_trades", "error"])

    for i, (hl_name, pair) in enumerate(pairs, 1):
        r = await run_pair(hl_name, pair, start, mid, end, engine)
        rows.append(r)
        w.writerow([r.hl_name, r.pair, f"{r.train_pnl:.4f}", f"{r.test_pnl:.4f}",
                    r.train_trades, r.test_trades, r.error])
        fh.flush()
        if i % 10 == 0 or i == len(pairs):
            print(f"  {i}/{len(pairs)}", flush=True)
    fh.close()

    summary = report(rows, days)
    with open(path.replace(".csv", ".json"), "w") as f:
        json.dump({"days": days, "trade_cost": TRADE_COST, "base_config": BASE,
                   "summary": summary,
                   "rows": [r.__dict__ for r in rows]}, f, indent=2)
    print(f"\nCSV: {path}")
    print("DONE")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--days", type=int, default=280)
    ap.add_argument("--limit", type=int, default=None)
    a = ap.parse_args()
    asyncio.run(main(a.days, a.limit))
