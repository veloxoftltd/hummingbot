"""
Backfill full OHLCV history for every token on the watchlist, dead ones included.

This is what removes the wait. The recorder was designed to build a survivorship-free universe
forward in time, over about six weeks. But GeckoTerminal retains candles for pools that have
already died - verified on six tokens DexScreener no longer resolves at all, including SPLIT/WETH
which lasted 0.1 days and HEXUO/WETH which lasted less than an hour. So a token does not need to
live out its life under observation. It only needs to be DISCOVERED; its history, before and
after, can then be fetched.

A token found today that is already 50 days old supplies 50 days of history immediately.

That changes the recorder's job. It is no longer collecting price data - it is enumerating the
universe. This script converts that enumeration into the dataset.

WHAT IS STILL BIASED. Discovery reaches tokens that appear in DexScreener's promoted feeds or
GeckoTerminal's new-pool lists. A token that launched, died, and was never promoted is invisible
to both, so the sample skews toward tokens that got at least some attention. That is a real and
unfixable-from-here limitation, and it points the usual way: the survivors in the sample look
better than the true population. It is nonetheless enormously better than a universe assembled
from what is alive today, which is what every launchpad backtest actually uses.

Cache: research/output/dex_history/<chain>__<address>.json  (resumable; re-runs cost nothing)

Run: python research/backfill_dex_history.py
     python research/backfill_dex_history.py --timeframe day --limit 500
"""
import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent.parent
REC = ROOT / "research" / "output" / "dex_recording"
CACHE = ROOT / "research" / "output" / "dex_history"
GT = "https://api.geckoterminal.com/api/v2"
PACE = 2.2                 # free tier is ~30 req/min; two calls per token


def get(url: str, tries: int = 4) -> Optional[dict]:
    delay = PACE
    for _ in range(tries):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "research", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read())
        except Exception as exc:
            if "429" in str(exc):
                time.sleep(delay)
                delay = min(delay * 2, 60)
                continue
            return None
    return None


def backfill(key: str, timeframe: str, limit: int) -> dict:
    chain, addr = key.split(":", 1)
    out = {"key": key, "chain": chain, "address": addr}

    s = get(f"{GT}/search/pools?query={addr}")
    time.sleep(PACE)
    rows = (s or {}).get("data") or []
    if not rows:
        out["status"] = "not_found"
        return out

    # deepest pool wins; a token can trade in several
    def reserve(r):
        try:
            return float(r["attributes"].get("reserve_in_usd") or 0)
        except Exception:
            return 0.0
    row = max(rows, key=reserve)
    pid = row["id"]
    net, paddr = pid.split("_", 1)
    a = row["attributes"]

    o = get(f"{GT}/networks/{net}/pools/{paddr}/ohlcv/{timeframe}?limit={limit}")
    time.sleep(PACE)
    lst = ((o or {}).get("data", {}).get("attributes", {}) or {}).get("ohlcv_list") or []

    out.update({
        "status": "ok" if lst else "no_ohlcv",
        "pool": paddr, "network": net, "name": a.get("name"),
        "created": a.get("pool_created_at"),
        "fdv": a.get("fdv_usd"), "mcap": a.get("market_cap_usd"),
        "reserve": a.get("reserve_in_usd"),
        "timeframe": timeframe,
        "ohlcv": lst,                       # [ts, o, h, l, c, volume], newest first
    })
    return out


def main(timeframe: str, limit: int, only_missing: bool):
    wl_path = REC / "watchlist.json"
    if not wl_path.exists():
        print("no watchlist; run scripts/record_dex_universe.py first")
        return
    wl = json.loads(wl_path.read_text())
    CACHE.mkdir(parents=True, exist_ok=True)

    todo = []
    for key in wl:
        f = CACHE / (key.replace(":", "__").replace("/", "_") + ".json")
        if only_missing and f.exists():
            continue
        todo.append((key, f))

    print(f"watchlist {len(wl):,} tokens | {len(todo):,} to fetch | "
          f"~{len(todo) * PACE * 2 / 60:.0f} min at {PACE}s/call", flush=True)

    stats = {"ok": 0, "no_ohlcv": 0, "not_found": 0}
    for i, (key, f) in enumerate(todo, 1):
        rec = backfill(key, timeframe, limit)
        f.write_text(json.dumps(rec))
        stats[rec.get("status", "not_found")] = stats.get(rec.get("status", "not_found"), 0) + 1
        if i % 10 == 0 or i == len(todo):
            print(f"  {i}/{len(todo)}  ok={stats['ok']} "
                  f"no_ohlcv={stats['no_ohlcv']} not_found={stats['not_found']}", flush=True)

    files = list(CACHE.glob("*.json"))
    spans = []
    for p in files:
        d = json.loads(p.read_text())
        lst = d.get("ohlcv") or []
        if len(lst) > 1:
            spans.append((lst[0][0] - lst[-1][0]) / 86400)
    print(f"\ncached {len(files)} tokens; {len(spans)} with a usable series")
    if spans:
        spans.sort()
        n = len(spans)
        print(f"  history span days: p10 {spans[int(.1 * n)]:.2f}  "
              f"median {spans[int(.5 * n)]:.2f}  p90 {spans[int(.9 * n)]:.2f}")
    print("DONE")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--timeframe", default="hour", choices=["minute", "hour", "day"])
    ap.add_argument("--limit", type=int, default=1000)
    ap.add_argument("--refetch", action="store_true", help="re-fetch tokens already cached")
    a = ap.parse_args()
    try:
        main(a.timeframe, a.limit, not a.refetch)
    except KeyboardInterrupt:
        sys.exit(0)
