"""
Turn a book recording into the number that decides whether market making is viable.

THE HYPOTHESIS
    The spread on Hyperliquid's thin perps is capturable, rather than being fair compensation
    for adverse selection.

Those are the only two possibilities, and a quoted spread cannot tell them apart. A wide spread
is either money nobody has collected or exactly the price of getting picked off. This measures
which.

THE MEASUREMENT
    For every trade that would have hit a resting quote at the touch:

        net_bps(tau) = edge_at_fill + drift(tau) - maker_fee

    where edge_at_fill is how far inside mid our quote sat, drift is the mid-price move over the
    next tau seconds signed by the side we ended up holding, and maker_fee is the 1.5 bps
    Hyperliquid charges makers. Positive drift means the market moved our way; negative drift is
    adverse selection.

    The position is marked at mid rather than round-tripped. That isolates the quality of the
    fill from any assumption about how we would exit, and is conservative: it credits us no exit
    spread while charging one side of fees.

THE DECISION RULE, fixed before looking at any output
    net_bps <= 0 at any horizon out to 60s  ->  the spread is adverse-selection compensation.
                                                Market making these coins at this fee tier does
                                                not work. Stop.
    net_bps > 0 with |t| > 3 over >= 1000 fills -> the spread may be real. Proceed to shadow
                                                mode, then minimum live size.

WHAT THIS CANNOT TELL YOU
    Queue position. A real resting order sits BEHIND existing depth and fills last - which tends
    to be exactly when the queue is being run over. This assumes front-of-queue, so every number
    it produces is an OPTIMISTIC UPPER BOUND. A negative result is therefore conclusive; a
    positive one is permission for the next test, not for trading.

    It also says nothing about fill rate at a real queue position, inventory exit on illiquid
    coins, the volume-linked request cap, or how competitors respond to a new quoter.

Run: python research/analyze_adverse_selection.py
     python research/analyze_adverse_selection.py --coin BOME
"""
import argparse
import json
import math
import statistics
from bisect import bisect_right
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
REC_DIR = ROOT / "research" / "output" / "hl_recording"

MAKER_FEE_BPS = 1.5
HORIZONS = (1, 5, 10, 30, 60)          # seconds
MIN_FILLS = 1000
T_THRESHOLD = 3.0


@dataclass
class Fill:
    t: int
    side_sign: int          # +1 we bought (our bid was hit), -1 we sold
    size_quote: float
    edge_bps: float         # how far inside mid our quote sat
    drift_bps: Dict[int, float] = field(default_factory=dict)

    def net_bps(self, tau: int) -> Optional[float]:
        d = self.drift_bps.get(tau)
        return None if d is None else self.edge_bps + d - MAKER_FEE_BPS


def load(coin_dir: Path) -> List[dict]:
    events = []
    for f in sorted(coin_dir.glob("*.jsonl")):
        with open(f) as fh:
            for line in fh:
                try:
                    e = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if e.get("t"):
                    events.append(e)
    events.sort(key=lambda e: e["t"])
    return events


def analyse_coin(events: List[dict]) -> List[Fill]:
    book_t: List[int] = []
    book_mid: List[float] = []
    fills: List[Fill] = []
    bid = ask = None

    for e in events:
        if e["type"] == "book":
            bid, ask = e["bid"], e["ask"]
            mid = (bid + ask) / 2
            if mid > 0:
                book_t.append(e["t"])
                book_mid.append(mid)
            continue

        # a trade: would a resting quote at the touch have filled?
        if bid is None or ask is None:
            continue                                    # backfilled trades before any book state
        mid = (bid + ask) / 2
        if mid <= 0:
            continue

        if e["side"] == "A":                            # taker sold into the bid -> our bid fills
            if e["px"] > bid:
                continue
            side_sign, edge = 1, (mid - bid) / mid * 10_000
        elif e["side"] == "B":                          # taker lifted the ask -> our ask fills
            if e["px"] < ask:
                continue
            side_sign, edge = -1, (ask - mid) / mid * 10_000
        else:
            continue

        fills.append(Fill(t=e["t"], side_sign=side_sign,
                          size_quote=e["sz"] * e["px"], edge_bps=edge))

    # mid at t+tau, from the book series, for each fill
    for f in fills:
        for tau in HORIZONS:
            target = f.t + tau * 1000
            i = bisect_right(book_t, target) - 1
            if i < 0 or book_t[i] <= f.t:
                continue                                # no book update in the window; unknowable
            m0_i = bisect_right(book_t, f.t) - 1
            if m0_i < 0:
                continue
            m0, m1 = book_mid[m0_i], book_mid[i]
            if m0 <= 0:
                continue
            f.drift_bps[tau] = f.side_sign * (m1 - m0) / m0 * 10_000
    return fills


def stats(values: List[float]) -> Dict:
    n = len(values)
    if n < 2:
        return {"n": n, "mean": float("nan"), "t": float("nan")}
    mean = statistics.fmean(values)
    sd = statistics.stdev(values)
    return {"n": n, "mean": mean, "t": mean / (sd / math.sqrt(n)) if sd > 0 else float("nan")}


def main(only: Optional[str]):
    if not REC_DIR.exists():
        print(f"no recording at {REC_DIR}; run scripts/record_hl_book.py first")
        return
    coin_dirs = [d for d in sorted(REC_DIR.iterdir()) if d.is_dir()]
    if only:
        coin_dirs = [d for d in coin_dirs if d.name == only]
    if not coin_dirs:
        print("no coins recorded")
        return

    print("=" * 96)
    print("ADVERSE SELECTION - is the quoted spread capturable?")
    print(f"maker fee {MAKER_FEE_BPS} bps/side | front-of-queue assumed, so these are UPPER BOUNDS")
    print("=" * 96)

    all_fills: Dict[str, List[Fill]] = {}
    for d in coin_dirs:
        fills = analyse_coin(load(d))
        if fills:
            all_fills[d.name] = fills

    if not all_fills:
        print("no simulated fills in the recording yet")
        return

    hdr = f"{'coin':<12} {'fills':>7} {'edge':>7} " + " ".join(f"{'net@' + str(h) + 's':>10}" for h in HORIZONS)
    print(hdr)
    print("-" * len(hdr))
    for coin, fills in sorted(all_fills.items(), key=lambda kv: -len(kv[1])):
        edge = statistics.fmean(f.edge_bps for f in fills)
        cells = []
        for tau in HORIZONS:
            vals = [f.net_bps(tau) for f in fills if f.net_bps(tau) is not None]
            cells.append(f"{statistics.fmean(vals):>10.2f}" if vals else f"{'-':>10}")
        print(f"{coin:<12} {len(fills):>7} {edge:>7.2f} " + " ".join(cells))

    pooled = [f for fs in all_fills.values() for f in fs]
    print("-" * len(hdr))
    print(f"\nPOOLED ACROSS {len(all_fills)} COINS - {len(pooled):,} simulated fills\n")
    print(f"  {'horizon':>8} {'net bps':>10} {'t-stat':>9} {'n':>8} {'size-wtd':>10}")
    print("  " + "-" * 48)

    verdicts = []
    for tau in HORIZONS:
        vals = [f.net_bps(tau) for f in pooled if f.net_bps(tau) is not None]
        if not vals:
            continue
        s = stats(vals)
        wf = [(f, f.net_bps(tau)) for f in pooled if f.net_bps(tau) is not None]
        tot_sz = sum(f.size_quote for f, _ in wf) or 1.0
        wtd = sum(v * f.size_quote for f, v in wf) / tot_sz
        print(f"  {str(tau) + 's':>8} {s['mean']:>10.3f} {s['t']:>9.2f} {s['n']:>8,} {wtd:>10.3f}")
        verdicts.append((tau, s, wtd))

    print()
    n_max = max((v[1]["n"] for v in verdicts), default=0)
    negative = [t for t, s, _ in verdicts if s["mean"] <= 0]
    if not verdicts:
        print("  VERDICT: not enough data yet.")
    elif n_max < MIN_FILLS:
        # Sample size is checked BEFORE sign. On a few dozen fills the mean is noise, and
        # calling STOP on it would be the same premature conclusion this tool exists to prevent.
        lean = "negative" if negative else "positive"
        print(f"  VERDICT: INCONCLUSIVE - only {n_max:,} fills of the {MIN_FILLS:,} needed.")
        print(f"  The sign so far leans {lean}, but at this sample size that is noise, not")
        print("  evidence. Keep recording; do not act on it either way.")
    elif negative:
        print(f"  VERDICT: STOP. Net edge is <= 0 at {', '.join(str(t) + 's' for t in negative)}.")
        print("  The spread is compensation for adverse selection, not free money. And because")
        print("  front-of-queue was assumed, reality is WORSE than this. Market making these")
        print("  coins at this fee tier does not work.")
    elif all(abs(s["t"]) > T_THRESHOLD for _, s, _ in verdicts):
        print("  VERDICT: SURVIVES. Net edge is positive and significant at every horizon.")
        print("  This is permission for shadow mode, NOT for trading: the front-of-queue")
        print("  assumption means the true number is lower, possibly below zero.")
    else:
        print("  VERDICT: WEAK. Positive but not significant at every horizon. Keep recording.")
    print("=" * 96)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--coin", default=None)
    a = ap.parse_args()
    main(a.coin)
