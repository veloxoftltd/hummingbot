"""
Record Hyperliquid top-of-book and trades, so adverse selection can be measured.

Market making cannot be backtested from candles. Whether a wide spread is capturable depends on
what price does in the seconds *after* your quote is hit, and candles do not contain that. This
records the raw material: every book update and every trade, timestamped, for a shortlist of
coins whose quoted spread exceeds the maker round trip.

`analyze_adverse_selection.py` turns the recording into the number that decides it.

Coin selection ranks by net_edge_bps * daily_volume - the dollars of spread theoretically
available per day - because a 50 bps spread on a coin that trades $35k/day yields too few fills
to measure anything, and a 3.1 bps spread on a busy coin yields plenty but little per fill.

Storage is newline-delimited JSON, one file per coin per UTC hour, under
  research/output/hl_recording/<coin>/<YYYYMMDD_HH>.jsonl
Each line is a book snapshot ({"t","type":"book","bid","ask","bid_sz","ask_sz"}) or a trade
({"t","type":"trade","px","sz","side"}), where "t" is the exchange timestamp in ms and side "A"
means the taker sold into the bid.

Run: python research/record_hl_book.py                # 20 coins, runs until stopped
     python research/record_hl_book.py --coins BOME,GAS,W --hours 48
"""
import argparse
import asyncio
import json
import signal
import sys
import time
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

import websockets

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "research" / "output" / "hl_recording"
INFO_URL = "https://api.hyperliquid.xyz/info"
WS_URL = "wss://api.hyperliquid.xyz/ws"

MAKER_FEE_BPS = 1.5          # Hyperliquid feeSchedule.add - the maker PAYS this
MAKER_ROUND_TRIP_BPS = 2 * MAKER_FEE_BPS


def _post(payload: dict) -> dict:
    req = urllib.request.Request(INFO_URL, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def select_coins(n: int) -> List[dict]:
    """
    Rank live perps by the dollars of spread theoretically available per day.

    A very wide spread on a coin nobody trades produces too few fills to reach significance;
    a busy coin with a spread under the maker round trip produces plenty of fills that cannot
    be profitable. The product is what matters.
    """
    meta, ctxs = _post({"type": "metaAndAssetCtxs"})
    out = []
    for coin, ctx in zip(meta["universe"], ctxs):
        if coin.get("isDelisted"):
            continue
        name = coin["name"]
        try:
            lv = _post({"type": "l2Book", "coin": name}).get("levels", [[], []])
            if not lv[0] or not lv[1]:
                continue
            bid, ask = float(lv[0][0]["px"]), float(lv[1][0]["px"])
            mid = (bid + ask) / 2
            if mid <= 0:
                continue
            spread_bps = (ask - bid) / mid * 10_000
            vol = float(ctx.get("dayNtlVlm", 0) or 0)
            net = spread_bps - MAKER_ROUND_TRIP_BPS
            if net > 0 and vol > 0:
                out.append({"coin": name, "spread_bps": spread_bps, "net_bps": net,
                            "day_vol": vol, "score": net / 10_000 * vol})
        except Exception:
            pass
        time.sleep(0.03)
    out.sort(key=lambda r: -r["score"])
    return out[:n]


class Recorder:
    def __init__(self, coins: List[str]):
        self.coins = coins
        self.files: Dict[str, object] = {}
        self.hour: Dict[str, str] = {}
        self.counts: Dict[str, int] = defaultdict(int)
        self.stop = False
        self.started = time.time()

    def _handle(self, coin: str) -> object:
        """One file per coin per UTC hour, so a long recording stays navigable."""
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H")
        if self.hour.get(coin) != stamp:
            if coin in self.files:
                self.files[coin].close()
            d = OUT_DIR / coin
            d.mkdir(parents=True, exist_ok=True)
            self.files[coin] = open(d / f"{stamp}.jsonl", "a")
            self.hour[coin] = stamp
        return self.files[coin]

    def write(self, coin: str, rec: dict):
        fh = self._handle(coin)
        fh.write(json.dumps(rec, separators=(",", ":")) + "\n")
        self.counts[coin] += 1

    def flush(self):
        for fh in self.files.values():
            fh.flush()

    def close(self):
        for fh in self.files.values():
            fh.close()

    async def run(self, hours: Optional[float]):
        deadline = self.started + hours * 3600 if hours else None
        backoff = 1
        while not self.stop and (deadline is None or time.time() < deadline):
            try:
                async with websockets.connect(WS_URL, ping_interval=20, max_queue=None) as ws:
                    for coin in self.coins:
                        for ch in ("l2Book", "trades"):
                            await ws.send(json.dumps({
                                "method": "subscribe",
                                "subscription": {"type": ch, "coin": coin},
                            }))
                    print(f"subscribed to {len(self.coins)} coins x 2 channels", flush=True)
                    backoff = 1
                    last_flush = time.time()

                    while not self.stop and (deadline is None or time.time() < deadline):
                        raw = await asyncio.wait_for(ws.recv(), timeout=90)
                        self._on_message(json.loads(raw))
                        if time.time() - last_flush > 10:
                            self.flush()
                            last_flush = time.time()
            except asyncio.CancelledError:
                break
            except Exception as exc:
                # A dropped socket must not end a multi-day recording.
                print(f"  ! {type(exc).__name__}: {str(exc)[:80]} - reconnecting in {backoff}s",
                      flush=True)
                self.flush()
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 60)
        self.flush()
        self.close()

    def _on_message(self, msg: dict):
        channel = msg.get("channel")
        data = msg.get("data")
        if channel == "l2Book" and isinstance(data, dict):
            coin = data.get("coin")
            levels = data.get("levels") or [[], []]
            if not coin or not levels[0] or not levels[1]:
                return
            b, a = levels[0][0], levels[1][0]
            self.write(coin, {"t": data.get("time"), "type": "book",
                              "bid": float(b["px"]), "ask": float(a["px"]),
                              "bid_sz": float(b["sz"]), "ask_sz": float(a["sz"])})
        elif channel == "trades" and isinstance(data, list):
            for tr in data:
                coin = tr.get("coin")
                if not coin:
                    continue
                # side "A": the taker SOLD into the bid, so a resting bid is what fills.
                self.write(coin, {"t": tr.get("time"), "type": "trade",
                                  "px": float(tr["px"]), "sz": float(tr["sz"]),
                                  "side": tr.get("side")})


async def main(coin_arg: Optional[str], n: int, hours: Optional[float]):
    if coin_arg:
        picks = [{"coin": c.strip(), "spread_bps": None, "net_bps": None, "day_vol": None}
                 for c in coin_arg.split(",") if c.strip()]
    else:
        print("selecting coins by net_edge x volume ...", flush=True)
        picks = select_coins(n)

    print("=" * 84)
    print(f"HYPERLIQUID BOOK RECORDER - {len(picks)} coins"
          + (f", {hours}h" if hours else ", until stopped"))
    print("=" * 84)
    for p in picks:
        if p["spread_bps"] is None:
            print(f"  {p['coin']}")
        else:
            print(f"  {p['coin']:<12} spread {p['spread_bps']:>6.2f} bps  "
                  f"net {p['net_bps']:>6.2f}  vol ${p['day_vol']:>14,.0f}")
    print("=" * 84, flush=True)

    rec = Recorder([p["coin"] for p in picks])
    (OUT_DIR).mkdir(parents=True, exist_ok=True)
    with open(OUT_DIR / "session.json", "w") as f:
        json.dump({"started": datetime.now(timezone.utc).isoformat(),
                   "maker_fee_bps": MAKER_FEE_BPS, "coins": picks}, f, indent=2)

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, lambda: setattr(rec, "stop", True))
        except NotImplementedError:
            pass

    reporter = asyncio.create_task(_report(rec))
    try:
        await rec.run(hours)
    finally:
        reporter.cancel()
    print(f"\nrecorded {sum(rec.counts.values()):,} events over "
          f"{(time.time() - rec.started) / 3600:.2f}h -> {OUT_DIR}")


async def _report(rec: Recorder):
    while True:
        await asyncio.sleep(300)
        total = sum(rec.counts.values())
        hrs = (time.time() - rec.started) / 3600
        top = sorted(rec.counts.items(), key=lambda kv: -kv[1])[:4]
        print(f"  [{hrs:.2f}h] {total:,} events | "
              + ", ".join(f"{c}:{n:,}" for c, n in top), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--coins", default=None, help="comma-separated; default auto-selects")
    ap.add_argument("-n", type=int, default=20, help="how many coins to auto-select")
    ap.add_argument("--hours", type=float, default=None, help="stop after this long")
    a = ap.parse_args()
    try:
        asyncio.run(main(a.coins, a.n, a.hours))
    except KeyboardInterrupt:
        sys.exit(0)
