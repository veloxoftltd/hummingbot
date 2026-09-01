"""
PRE-REGISTERED analysis of the new-token universe. Thresholds fixed before the data matured.

Written on 2026-08-31 against 96 backfilled tokens - deliberately too few to conclude anything -
so that the rules below could not be tuned to a result. Every threshold in the CONSTANTS block is
a commitment. Changing one after seeing output is how a +4.01% out-of-sample result turned out to
be -8.72%: nobody set out to cheat, the knobs just drifted toward what the data rewarded.

THE QUESTION
    In the new-token space, does any entry filter produce a positive expected return after costs,
    once the tokens that died are counted?

CAUSALITY. Only features knowable at the moment of entry are used: pool age, and price/volume
from candles STRICTLY BEFORE the entry candle. The reserve, fdv and mcap fields in the backfill
are CURRENT values rather than per-candle, so filtering on them would be look-ahead - the same
defect as the MA-cross join. They are therefore not used as entry criteria.

DEATH. A token whose series ends before the holding horizon is not dropped. It is exited at its
last traded price, which is the charitable reading - in reality there is no liquidity to exit
into, so the true outcome is worse.

COSTS. A round trip in a $25k pool is not free. DEFAULT_COST_BPS covers the swap fee plus price
impact both ways. At $200 into a $25k pool, impact alone is most of it.

THE ARMS
    C  ALL       every token passing only the age gate
    A  GATED     plus a trailing-volume floor
    B  FILTERED  plus the momentum filter under test
The comparison that matters is B - A. If a filter cannot beat the gate it is decoration.

Run: python research/analyze_dex_universe.py
     python research/analyze_dex_universe.py --cost-bps 500
"""
import argparse
import json
import statistics
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "research" / "output" / "dex_history"

# ----------------------------------------------------------------- PRE-REGISTERED CONSTANTS
AGE_BANDS_H = [(0, 6), (6, 24), (24, 72), (72, 168)]     # hours since pool creation, at entry
HORIZONS_H = [6, 24, 72]                                  # holding periods, hours
MIN_TRAIL_VOL_USD = 10_000                                # trailing 6h volume floor for arm A
MOMENTUM_LOOKBACK_H = 6                                   # arm B: volume must be accelerating
MOMENTUM_MIN_RATIO = 1.5                                  # recent 6h vol / prior 6h vol
DEFAULT_COST_BPS = 300                                    # round trip: swap fee + impact
MIN_OBS = 200                                             # below this, report INSUFFICIENT
CAPITAL_USD = 5000                                        # for the position-sizing reality check
# --------------------------------------------------------------------------------------------


@dataclass
class Entry:
    token: str
    age_h: float
    trail_vol: float
    mom_ratio: float
    fwd: Dict[int, float]          # horizon -> gross return
    died: Dict[int, bool]


def load() -> List[dict]:
    out = []
    if not CACHE.exists():
        return out
    for p in CACHE.glob("*.json"):
        try:
            d = json.loads(p.read_text())
        except Exception:
            continue
        if d.get("status") == "ok" and len(d.get("ohlcv") or []) > 3 and d.get("created"):
            out.append(d)
    return out


def to_entries(rec: dict) -> List[Entry]:
    from datetime import datetime
    created = datetime.fromisoformat(rec["created"].replace("Z", "+00:00")).timestamp()
    rows = sorted(rec["ohlcv"], key=lambda r: r[0])        # oldest first
    ts = [r[0] for r in rows]
    close = [r[4] for r in rows]
    vol = [r[5] for r in rows]
    n = len(rows)
    out: List[Entry] = []

    for i in range(1, n):
        if close[i] <= 0:
            continue
        age_h = (ts[i] - created) / 3600.0
        if age_h < 0:
            continue
        # STRICTLY prior candles only
        lo = max(0, i - MOMENTUM_LOOKBACK_H)
        trail = sum(vol[lo:i])
        prev_lo = max(0, lo - MOMENTUM_LOOKBACK_H)
        prior = sum(vol[prev_lo:lo])
        mom = (trail / prior) if prior > 0 else (float("inf") if trail > 0 else 0.0)

        fwd, died = {}, {}
        for h in HORIZONS_H:
            j = i + h
            if j < n:
                fwd[h] = close[j] / close[i] - 1.0
                died[h] = False
            else:
                # series ends inside the horizon: the token stopped trading. Exit at the last
                # print - charitable, since there is no liquidity to actually exit into.
                fwd[h] = close[-1] / close[i] - 1.0
                died[h] = True
        out.append(Entry(rec["key"], age_h, trail, mom, fwd, died))
    return out


def summarise(pairs: List[tuple], cost: float) -> Optional[dict]:
    """
    pairs: (token_key, gross_return).

    Every candle of a token generates an entry, so pooled observations are overlapping draws
    from ONE price path and are nowhere near independent. Taking a t-statistic over them
    inflates it by roughly sqrt(entries per token) - the first version of this reported t=+7.19
    on what was really about 96 tokens. Distributional statistics are reported over all entries,
    but SIGNIFICANCE is computed across per-token means, because the token is the independent
    unit.
    """
    if len(pairs) < 2:
        return None
    net = sorted(r - cost for _, r in pairs)
    n = len(net)

    by_token: Dict[str, List[float]] = {}
    for k, r in pairs:
        by_token.setdefault(k, []).append(r - cost)
    tok_means = [statistics.fmean(v) for v in by_token.values()]
    n_tok = len(tok_means)
    tok_mean = statistics.fmean(tok_means)
    t = float("nan")
    if n_tok > 2:
        sd = statistics.stdev(tok_means)
        if sd > 0:
            t = tok_mean / (sd / n_tok ** 0.5)

    return {
        "n": n, "n_tok": n_tok, "mean": statistics.fmean(net), "median": net[n // 2],
        "p10": net[int(.10 * (n - 1))], "p90": net[int(.90 * (n - 1))],
        "win": sum(1 for x in net if x > 0) / n,
        "tok_mean": tok_mean, "tok_median": sorted(tok_means)[n_tok // 2], "t": t,
    }


def line(label: str, s: Optional[dict]) -> str:
    if not s:
        return f"  {label:<26} (no data)"
    return (f"  {label:<26} tok={s['n_tok']:>4} n={s['n']:>6}  "
            f"mean {s['mean'] * 100:>+8.1f}%  median {s['median'] * 100:>+7.1f}%  "
            f"win {s['win'] * 100:>5.1f}%  "
            f"tok-median {s['tok_median'] * 100:>+7.1f}%  t={s['t']:>+6.2f}")


def main(cost_bps: float):
    recs = load()
    entries: List[Entry] = []
    for r in recs:
        entries.extend(to_entries(r))
    cost = cost_bps / 10_000

    print("=" * 118)
    print("NEW-TOKEN UNIVERSE - PRE-REGISTERED ANALYSIS")
    print(f"  tokens {len(recs)} | entry points {len(entries):,} | "
          f"round-trip cost {cost_bps:.0f} bps | horizons {HORIZONS_H}h")
    print(f"  arms: C=age gate only   A=+vol floor ${MIN_TRAIL_VOL_USD:,}   "
          f"B=+volume accelerating >{MOMENTUM_MIN_RATIO}x")
    print("=" * 118)
    if not entries:
        print("  no entries yet - backfill still running")
        return

    for lo, hi in AGE_BANDS_H:
        band = [e for e in entries if lo <= e.age_h < hi]
        if not band:
            continue
        print(f"\nAGE {lo}-{hi}h at entry   ({len(band):,} entry points)")
        for h in HORIZONS_H:
            c = summarise([(e.token, e.fwd[h]) for e in band], cost)
            a = summarise([(e.token, e.fwd[h]) for e in band
                           if e.trail_vol >= MIN_TRAIL_VOL_USD], cost)
            b = summarise([(e.token, e.fwd[h]) for e in band
                           if e.trail_vol >= MIN_TRAIL_VOL_USD
                           and e.mom_ratio >= MOMENTUM_MIN_RATIO], cost)
            print(f"  hold {h}h")
            print(line("    C all", c))
            print(line("    A +vol floor", a))
            print(line("    B +momentum", b))
            if a and b:
                d = b["tok_mean"] - a["tok_mean"]
                verdict = ("filter HELPS" if d > 0.02 else
                           "filter HURTS" if d < -0.02 else "filter adds nothing")
                print(f"    B - A mean: {d * 100:+.1f} pp   -> {verdict}")

    # ---- the reality check that decides whether any of this is actionable at $5,000 ----
    total = len(entries)
    print("\n" + "=" * 118)
    n_tokens = len({e.token for e in entries})
    if total < MIN_OBS or n_tokens < 50:
        print(f"  VERDICT: INSUFFICIENT DATA - {n_tokens} tokens ({total:,} entry "
              f"points). Tokens are the independent unit; 50+ needed.")
        print("  Nothing above should be read as a result. Let the backfill accumulate.")
    else:
        best = summarise([(e.token, e.fwd[HORIZONS_H[1]]) for e in entries], cost)
        if best and best["tok_mean"] > 0 and best["t"] > 3 and best["n_tok"] >= 50:
            print("  VERDICT: an edge survives costs at the pooled level. Check the arms above to")
            print("  see whether a FILTER produced it or whether it is simply the cohort.")
        else:
            print("  VERDICT: NO EDGE. Pooled mean is not positive with t>3 after "
                  f"{cost_bps:.0f} bps.")

    dead = sum(1 for e in entries if e.died.get(HORIZONS_H[1]))
    print(f"\n  tokens whose series ended inside a 24h hold: {dead:,}/{total:,} "
          f"({100 * dead / max(total, 1):.1f}%)")
    print(f"  SIZING REALITY at ${CAPITAL_USD:,}: a lottery-shaped payoff needs breadth. Spread")
    print(f"  across 100 positions that is ${CAPITAL_USD / 100:.0f} each - below the point where")
    print("  gas and price impact leave anything. Capturing a fat-tailed mean requires more")
    print("  capital than the strategy is being asked to run on.")
    print("=" * 118)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cost-bps", type=float, default=DEFAULT_COST_BPS)
    a = ap.parse_args()
    main(a.cost_bps)
