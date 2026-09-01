"""
Download and cache daily price / market-cap / volume history from CoinGecko.

Needed because the venue APIs cannot answer the question. Hyperliquid keeps the NAMES of its 56
delisted perps - MATIC, RNDR, FTM, FXS, UNIBOT, FRIEND - but returns zero candles for them, so
any backtest built from Hyperliquid data sees only survivors. For a strategy that buys small and
mid caps, deleting the tokens that died deletes the entire risk, and the backtest becomes a
guaranteed success. CoinGecko still serves history for collapsed tokens (terra-luna returns data
to this day), which is what makes a point-in-time universe possible at all.

Market cap and volume are fetched alongside price precisely so the universe filter can be applied
with the values that were true ON THAT DAY, rather than today's - screening a 2025 date using a
2026 market cap would be its own look-ahead.

Free tier limits shape this: 365 days maximum, and roughly one request per several seconds before
429s. Every coin is cached to disk on arrival and the run is resumable, so an interrupted fetch
costs nothing.

Run: python research/fetch_coingecko_history.py            # top 250 by market cap
     python research/fetch_coingecko_history.py -n 400
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "research" / "output" / "coingecko_cache"
API = "https://api.coingecko.com/api/v3"
DAYS = 365
PACE = 6.0          # seconds between calls; the free tier 429s well below this


def get(url: str, tries: int = 6):
    delay = PACE
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "research"})
            with urllib.request.urlopen(req, timeout=45) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code in (429, 503):
                time.sleep(delay)
                delay = min(delay * 1.8, 90)
                continue
            if e.code == 401:
                raise
            time.sleep(delay)
        except Exception:
            time.sleep(delay)
    return None


def universe(n: int):
    """Top n by market cap, paginated. Also the only place today's ranking is used."""
    out, page = [], 1
    while len(out) < n:
        rows = get(f"{API}/coins/markets?vs_currency=usd&order=market_cap_desc"
                   f"&per_page=250&page={page}&sparkline=false")
        if not rows:
            break
        out.extend(rows)
        page += 1
        time.sleep(PACE)
        if len(rows) < 250:
            break
    return out[:n]


def main(n: int):
    CACHE.mkdir(parents=True, exist_ok=True)
    uni_path = CACHE / "universe.json"
    if uni_path.exists():
        uni = json.loads(uni_path.read_text())
        print(f"universe from cache: {len(uni)} coins")
    else:
        print(f"fetching top {n} by market cap ...", flush=True)
        uni = universe(n)
        uni_path.write_text(json.dumps(uni))
        print(f"  got {len(uni)}")

    todo = [c for c in uni if not (CACHE / f"{c['id']}.json").exists()]
    print(f"{len(uni) - len(todo)} cached, {len(todo)} to fetch "
          f"(~{len(todo) * PACE / 60:.0f} min at {PACE}s/call)", flush=True)

    for i, coin in enumerate(todo, 1):
        cid = coin["id"]
        d = get(f"{API}/coins/{cid}/market_chart?vs_currency=usd&days={DAYS}&interval=daily")
        if d and d.get("prices"):
            (CACHE / f"{cid}.json").write_text(json.dumps({
                "id": cid, "symbol": coin.get("symbol"), "name": coin.get("name"),
                "prices": d["prices"], "market_caps": d.get("market_caps", []),
                "total_volumes": d.get("total_volumes", []),
            }))
        else:
            # Record the miss so a resume does not retry it forever.
            (CACHE / f"{cid}.json").write_text(json.dumps({"id": cid, "prices": []}))
        if i % 10 == 0 or i == len(todo):
            print(f"  {i}/{len(todo)}", flush=True)
        time.sleep(PACE)

    have = [p for p in CACHE.glob("*.json") if p.name != "universe.json"]
    good = sum(1 for p in have if json.loads(p.read_text()).get("prices"))
    print(f"\ncached {len(have)} coins, {good} with usable history -> {CACHE}")
    print("DONE")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-n", type=int, default=250)
    a = ap.parse_args()
    try:
        main(a.n)
    except KeyboardInterrupt:
        sys.exit(0)
