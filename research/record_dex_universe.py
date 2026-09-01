"""
Record the new-token universe from DexScreener, so it can be tested later without survivorship bias.

The new/small token space is the one place a $5,000 participant has a structural advantage: funds
physically cannot take a position in a $200k market cap token, so the crowding that erased every
edge measured elsewhere in this repository does not apply. It also cannot be backtested, because
no historical data exists - which is precisely why it stays uncrowded.

This creates that history going forward.

THE POINT IS THE DEAD TOKENS. A universe assembled later, by asking "which tokens exist now",
silently deletes everything that went to zero - and in this space most of it does. That deletion
is what makes a naive launchpad backtest look spectacular. So the rule here is:

    once a token enters the watchlist, it is snapshotted forever, including after it dies.

A token whose pair stops resolving is written with "gone": true rather than dropped, because its
death is the single most important observation it will ever produce.

Discovery polls three DexScreener endpoints (latest profiles, latest boosts, top boosts), which
between them surface roughly 80 fresh tokens per poll across solana, robinhood, bsc, base and
hyperevm. The watchlist is the accumulating union.

Storage: research/output/dex_recording/
    watchlist.json          every (chain, address) ever seen, with first_seen
    snapshots/YYYYMMDD.jsonl one line per token per snapshot

Run: python research/record_dex_universe.py                 # hourly, until stopped
     python research/record_dex_universe.py --once          # single snapshot
     python research/record_dex_universe.py --summary       # what has been collected so far
"""
import argparse
import json
import signal
import sys
import time
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "research" / "output" / "dex_recording"
SNAP = OUT / "snapshots"
WATCHLIST = OUT / "watchlist.json"

DISCOVERY = ("token-profiles/latest/v1", "token-boosts/latest/v1", "token-boosts/top/v1")

# GeckoTerminal's global new-pool feed. DexScreener's three feeds surface tokens somebody PAID to
# promote, which is a biased slice; this one is simply everything newly created, so it reaches the
# launches nobody advertised. Those are exactly the ones that die quietly and that a
# survivorship-free sample needs most.
GT = "https://api.geckoterminal.com/api/v2"
GT_PAGES = 5              # 20 pools per page
GT_PACE = 2.5             # free tier is ~30 req/min, and the backfill shares that budget
# GeckoTerminal and DexScreener disagree on a few network names; normalise so the same token
# discovered by both sources does not become two watchlist entries.
GT_CHAIN_ALIAS = {"eth": "ethereum", "polygon_pos": "polygon", "arbitrum": "arbitrum"}
BATCH = 30                # DexScreener accepts up to 30 addresses per tokens/ call
PACE = 0.35               # ~170 req/min, comfortably under the documented 300/min


def get(url: str, tries: int = 3):
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "research"})
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.loads(r.read())
        except Exception:
            time.sleep(1.0)
    return None


def load_watchlist() -> Dict[str, dict]:
    if WATCHLIST.exists():
        return json.loads(WATCHLIST.read_text())
    return {}


def save_watchlist(wl: Dict[str, dict]):
    # trailing newline keeps the repo's end-of-file-fixer hook from rewriting
    # this file on every commit while the recorder is running
    WATCHLIST.write_text(json.dumps(wl, indent=0) + "\n")


def discover(wl: Dict[str, dict]) -> Dict[str, int]:
    """Add newly surfaced tokens. Existing entries are never removed - that is the whole design."""
    added = {"dexscreener": 0, "geckoterminal": 0}
    now = datetime.now(timezone.utc).isoformat()

    def remember(chain: str, addr: str, src: str):
        chain = GT_CHAIN_ALIAS.get(chain, chain)
        key = f"{chain}:{addr}"
        if key not in wl:
            wl[key] = {"chain": chain, "address": addr, "first_seen": now, "src": src}
            added[src] += 1

    for ep in DISCOVERY:
        rows = get(f"https://api.dexscreener.com/{ep}")
        if rows:
            for row in rows:
                if row.get("chainId") and row.get("tokenAddress"):
                    remember(row["chainId"], row["tokenAddress"], "dexscreener")
        time.sleep(PACE)

    for page in range(1, GT_PAGES + 1):
        d = get(f"{GT}/networks/new_pools?page={page}")
        rows = (d or {}).get("data") or []
        if not rows:
            break
        for row in rows:
            bt = ((row.get("relationships") or {}).get("base_token") or {}).get("data") or {}
            tid = bt.get("id")            # "<network>_<tokenaddress>"
            if tid and "_" in tid:
                net, addr = tid.split("_", 1)
                remember(net, addr, "geckoterminal")
        time.sleep(GT_PACE)

    return added


def snapshot(wl: Dict[str, dict]) -> Dict[str, int]:
    """Fetch current state for EVERY watched token and append it, alive or dead."""
    SNAP.mkdir(parents=True, exist_ok=True)
    path = SNAP / f"{datetime.now(timezone.utc):%Y%m%d}.jsonl"
    ts = int(time.time())
    keys = list(wl)
    stats = Counter()

    with open(path, "a") as fh:
        for i in range(0, len(keys), BATCH):
            chunk = keys[i:i + BATCH]
            addrs = ",".join(wl[k]["address"] for k in chunk)
            d = get(f"https://api.dexscreener.com/latest/dex/tokens/{addrs}")
            pairs = (d or {}).get("pairs") or []

            # keep the deepest pair per token; a token can trade on several
            best: Dict[str, dict] = {}
            for p in pairs:
                a = (p.get("baseToken") or {}).get("address")
                if not a:
                    continue
                liq = (p.get("liquidity") or {}).get("usd") or 0
                if a not in best or liq > ((best[a].get("liquidity") or {}).get("usd") or 0):
                    best[a] = p

            for k in chunk:
                addr = wl[k]["address"]
                p = best.get(addr)
                if not p:
                    # No pair resolves any more. This is the observation that matters most.
                    fh.write(json.dumps({"t": ts, "key": k, "gone": True},
                                        separators=(",", ":")) + "\n")
                    stats["gone"] += 1
                    continue
                vol, chg, tx = p.get("volume") or {}, p.get("priceChange") or {}, p.get("txns") or {}
                h24 = tx.get("h24") or {}
                # Buy share across windows, not just 24h. PONS on 2026-08-31 ran 58.3% buys over
                # 24h, 53.6% over 6h and 33.9% over the last hour while up 42% - buy pressure
                # decaying as price rose. Whether that decay precedes a top is testable only if
                # the trajectory is recorded, so record all four windows.
                bs = {}
                for w in ("h24", "h6", "h1", "m5"):
                    t = tx.get(w) or {}
                    if t.get("buys") is not None or t.get("sells") is not None:
                        bs[w] = [t.get("buys"), t.get("sells")]
                fh.write(json.dumps({
                    "t": ts, "key": k,
                    "chain": p.get("chainId"), "dex": p.get("dexId"),
                    "sym": (p.get("baseToken") or {}).get("symbol"),
                    "pair": p.get("pairAddress"),
                    "px": p.get("priceUsd"),
                    "liq": (p.get("liquidity") or {}).get("usd"),
                    "fdv": p.get("fdv"), "mcap": p.get("marketCap"),
                    "v24": vol.get("h24"), "v6": vol.get("h6"), "v1": vol.get("h1"),
                    "c24": chg.get("h24"), "c6": chg.get("h6"), "c1": chg.get("h1"),
                    "buys": h24.get("buys"), "sells": h24.get("sells"),
                    "bs": bs,
                    "created": p.get("pairCreatedAt"),
                }, separators=(",", ":")) + "\n")
                stats["alive"] += 1
            time.sleep(PACE)
    return stats


def summary():
    if not WATCHLIST.exists():
        print("nothing recorded yet")
        return
    wl = load_watchlist()
    files = sorted(SNAP.glob("*.jsonl")) if SNAP.exists() else []
    lines = sum(1 for f in files for _ in open(f))
    print(f"  watchlist : {len(wl):,} tokens")
    print(f"  snapshots : {len(files)} day-files, {lines:,} observations")
    if files:
        print(f"  span      : {files[0].stem} -> {files[-1].stem}")
        gone = alive = 0
        for line in open(files[-1]):
            (gone := gone + 1) if json.loads(line).get("gone") else (alive := alive + 1)
        print(f"  latest day: {alive:,} alive, {gone:,} gone "
              f"({100 * gone / max(alive + gone, 1):.1f}% mortality so far)")
        chains = Counter(k.split(":")[0] for k in wl)
        print(f"  chains    : {dict(chains.most_common(6))}")
    print("\n  A strategy test needs several weeks. The dead tokens are the point: any universe")
    print("  assembled later would omit them, and omitting them is what makes launchpad")
    print("  backtests look brilliant.")


def main(interval: float, once: bool, snapshot_every: float):
    OUT.mkdir(parents=True, exist_ok=True)

    # Under launchd a slow run can still be going when the next hour fires. Two processes
    # writing watchlist.json would corrupt the one file that cannot be regenerated.
    lock = OUT / "recorder.lock"
    if lock.exists() and time.time() - lock.stat().st_mtime < 3 * 3600:
        print(f"another run holds {lock} (age "
              f"{time.time() - lock.stat().st_mtime:.0f}s); exiting")
        return
    lock.write_text(str(int(time.time())))

    wl = load_watchlist()
    stop = {"v": False}
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, lambda *_: stop.__setitem__("v", True))
        except Exception:
            pass

    print(f"DEX UNIVERSE RECORDER - watchlist {len(wl):,} tokens, "
          f"{'single snapshot' if once else f'every {interval / 60:.0f} min'}", flush=True)
    while not stop["v"]:
        # Discovery and snapshotting run at different rates on purpose. Discovery is three
        # cheap calls and misses tokens if run rarely - the feeds only hold the latest 30, so
        # anything that launches and dies between polls is never seen at all. Snapshotting is
        # len(watchlist)/30 calls and is what generates the data volume. Polling discovery
        # often and snapshotting hourly gets far better coverage of the launch stream at no
        # extra storage cost.
        add = discover(wl)
        added = add["dexscreener"] + add["geckoterminal"]
        save_watchlist(wl)

        stamp = OUT / "last_snapshot"
        due = (not stamp.exists()
               or time.time() - stamp.stat().st_mtime > snapshot_every)
        if due:
            st = snapshot(wl)
            stamp.write_text(str(int(time.time())))
            print(f"  [{datetime.now(timezone.utc):%Y-%m-%d %H:%M}] "
                  f"+{added} new (ds {add['dexscreener']}, gt {add['geckoterminal']}) | "
                  f"watchlist {len(wl):,} | "
                  f"{st['alive']:,} alive, {st['gone']:,} gone", flush=True)
        else:
            print(f"  [{datetime.now(timezone.utc):%Y-%m-%d %H:%M}] "
                  f"+{added} new (ds {add['dexscreener']}, gt {add['geckoterminal']}) | "
                  f"watchlist {len(wl):,} | discovery only", flush=True)
        if once:
            try:
                (OUT / "recorder.lock").unlink()
            except FileNotFoundError:
                pass
            break
        slept = 0.0
        while slept < interval and not stop["v"]:
            time.sleep(2)
            slept += 2
    try:
        (OUT / "recorder.lock").unlink()
    except FileNotFoundError:
        pass
    print("stopped")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--interval", type=float, default=3600, help="seconds between snapshots")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--snapshot-every", type=float, default=3300,
                    help="seconds between FULL snapshots; discovery runs every invocation")
    ap.add_argument("--summary", action="store_true")
    a = ap.parse_args()
    if a.summary:
        summary()
    else:
        try:
            main(a.interval, a.once, a.snapshot_every)
        except KeyboardInterrupt:
            sys.exit(0)
