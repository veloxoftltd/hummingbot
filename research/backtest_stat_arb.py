"""
PRE-REGISTERED test of statistical arbitrage across correlated crypto pairs.

Every strategy tested in this project so far has been DIRECTIONAL - it needed to be right about
where a price was going, and none of them were. Statistical arbitrage asks a different question:
when two historically-linked assets diverge, does the spread come back? The rationale is
structural rather than chart-shaped, and unlike market making it needs no speed, and unlike the
new-token space it needs no breadth. It is the one systematic route left whose requirements match
a $5,000 retail account.

THE TRAP THIS IS BUILT AROUND. Choosing pairs because they cointegrated historically is exactly
the error that produced "20 of 24 pairs profitable" and the 171-pair scan where the best 17 pairs
of one period went 0-for-17 in the next. Selecting on past fit is not evidence of future fit. So
pairs are selected ONLY on the first half of the data and traded ONLY on the second half, and the
report states how many selected pairs survived - the same test that has failed everywhere else.

THE RULES, fixed before the first run:
    SELECTION  first half: correlation of daily log returns >= MIN_CORR, and the log-price spread
               must mean-revert with an AR(1) half-life inside HALFLIFE_RANGE bars.
    ENTRY      second half only: spread z-score beyond +/- ENTRY_Z, measured on a rolling window
               using ONLY prior data.
    EXIT       z-score crosses zero, or MAX_HOLD bars elapse.
    COSTS      COST_BPS per leg per side. A pair trade touches four legs in total.
    VERDICT    mean net return per trade > 0 with |t| > 3 across at least MIN_TRADES trades,
               where significance is computed ACROSS PAIRS, not across overlapping trades.

Data: research/output/coingecko_cache (250 coins, 365 daily bars, survivorship-inclusive).

Run: python research/backtest_stat_arb.py
     python research/backtest_stat_arb.py --cost-bps 20
"""
import argparse
import itertools
import json
import math
import random
import statistics
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "research" / "output" / "coingecko_cache"

# ------------------------------------------------------------- PRE-REGISTERED CONSTANTS
MIN_CORR = 0.70                 # daily log-return correlation, first half only
HALFLIFE_RANGE = (2.0, 30.0)    # AR(1) half-life of the spread, in days
Z_WINDOW = 30                   # rolling window for the z-score, prior data only
ENTRY_Z = 2.0
MAX_HOLD = 20                   # days
COST_BPS = 12.0                 # per leg per side; a full pair trade pays this four times
MIN_TRADES = 100
MIN_HISTORY = 300               # daily bars required
# ----------------------------------------------------------------------------------------


@dataclass
class Trade:
    pair: str
    direction: int              # +1 long spread, -1 short spread
    ret: float                  # net of costs


def load() -> Dict[str, List[float]]:
    out: Dict[str, List[float]] = {}
    if not CACHE.exists():
        return out
    for p in CACHE.glob("*.json"):
        if p.name == "universe.json":
            continue
        try:
            d = json.loads(p.read_text())
        except Exception:
            continue
        prices = [float(v) for _, v in (d.get("prices") or []) if v and float(v) > 0]
        if len(prices) >= MIN_HISTORY:
            out[d.get("symbol") or p.stem] = prices
    return out


def log_returns(px: List[float]) -> List[float]:
    return [math.log(px[i] / px[i - 1]) for i in range(1, len(px))]


def corr(a: List[float], b: List[float]) -> float:
    n = min(len(a), len(b))
    a, b = a[:n], b[:n]
    ma, mb = statistics.fmean(a), statistics.fmean(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    da = math.sqrt(sum((x - ma) ** 2 for x in a))
    db = math.sqrt(sum((y - mb) ** 2 for y in b))
    return num / (da * db) if da and db else 0.0


def half_life(spread: List[float]) -> Optional[float]:
    """AR(1) half-life. A spread that does not mean-revert has no usable half-life."""
    if len(spread) < 30:
        return None
    x = spread[:-1]
    dy = [spread[i + 1] - spread[i] for i in range(len(spread) - 1)]
    mx = statistics.fmean(x)
    mdy = statistics.fmean(dy)
    den = sum((v - mx) ** 2 for v in x)
    if den == 0:
        return None
    beta = sum((xi - mx) * (di - mdy) for xi, di in zip(x, dy)) / den
    if beta >= 0:
        return None                     # diverging, not reverting
    return -math.log(2) / math.log(1 + beta) if (1 + beta) > 0 else None


def trade_pair(a: List[float], b: List[float], split: int, cost: float,
               name: str) -> List[Trade]:
    """Trade the second half only. Every statistic uses prior data exclusively."""
    spread = [math.log(x) - math.log(y) for x, y in zip(a, b)]
    trades: List[Trade] = []
    pos = 0
    entry_spread = 0.0
    held = 0

    for i in range(max(split, Z_WINDOW), len(spread)):
        window = spread[i - Z_WINDOW:i]          # strictly prior
        mu = statistics.fmean(window)
        sd = statistics.stdev(window) if len(window) > 1 else 0.0
        if sd <= 0:
            continue
        z = (spread[i] - mu) / sd

        if pos != 0:
            held += 1
            if (pos == 1 and z >= 0) or (pos == -1 and z <= 0) or held >= MAX_HOLD:
                # spread move in our favour, minus four legs of cost
                gross = pos * (spread[i] - entry_spread)
                trades.append(Trade(name, pos, gross - 4 * cost))
                pos = 0
        elif z <= -ENTRY_Z:
            pos, entry_spread, held = 1, spread[i], 0     # spread too low -> expect it to rise
        elif z >= ENTRY_Z:
            pos, entry_spread, held = -1, spread[i], 0
    return trades


def main(cost_bps: float):
    coins = load()
    cost = cost_bps / 10_000
    print("=" * 100)
    print("STATISTICAL ARBITRAGE - PRE-REGISTERED")
    print(f"  coins {len(coins)} | select on first half, trade second half only")
    print(f"  corr>={MIN_CORR}  half-life {HALFLIFE_RANGE[0]}-{HALFLIFE_RANGE[1]}d  "
          f"entry |z|>={ENTRY_Z}  max hold {MAX_HOLD}d  cost {cost_bps:.0f} bps/leg/side")
    print("=" * 100)
    if len(coins) < 10:
        print("  not enough coins cached")
        return

    names = sorted(coins)
    n_bars = min(len(v) for v in coins.values())
    split = n_bars // 2
    print(f"  {n_bars} daily bars | selection on bars 0-{split}, trading on {split}-{n_bars}\n")

    selected: List[Tuple[str, str]] = []
    for a, b in itertools.combinations(names, 2):
        pa, pb = coins[a][:n_bars], coins[b][:n_bars]
        ra, rb = log_returns(pa[:split]), log_returns(pb[:split])
        if corr(ra, rb) < MIN_CORR:
            continue
        sp = [math.log(x) - math.log(y) for x, y in zip(pa[:split], pb[:split])]
        hl = half_life(sp)
        if hl is None or not (HALFLIFE_RANGE[0] <= hl <= HALFLIFE_RANGE[1]):
            continue
        selected.append((a, b))

    print(f"  pairs passing selection on the FIRST half: {len(selected)}")
    if not selected:
        print("\n  VERDICT: nothing even qualifies. No pair is both correlated and "
              "mean-reverting.")
        return

    all_trades: List[Trade] = []
    per_pair: Dict[str, float] = {}
    for a, b in selected:
        t = trade_pair(coins[a][:n_bars], coins[b][:n_bars], split, cost, f"{a}/{b}")
        if t:
            all_trades.extend(t)
            per_pair[f"{a}/{b}"] = statistics.fmean(x.ret for x in t)

    if not all_trades:
        print("\n  VERDICT: selected pairs generated no signals out of sample.")
        return

    rets = [t.ret for t in all_trades]
    mean = statistics.fmean(rets)
    win = sum(1 for r in rets if r > 0) / len(rets)
    pair_means = list(per_pair.values())
    n_pair = len(pair_means)
    t_stat = float("nan")
    if n_pair > 2:
        sd = statistics.stdev(pair_means)
        if sd > 0:
            t_stat = statistics.fmean(pair_means) / (sd / math.sqrt(n_pair))

    print(f"  out-of-sample trades: {len(all_trades)} across {n_pair} pairs")
    print(f"    mean net return/trade : {mean * 100:+.3f}%")
    print(f"    median               : {sorted(rets)[len(rets) // 2] * 100:+.3f}%")
    print(f"    win rate             : {win * 100:.1f}%")
    print(f"    t across PAIRS       : {t_stat:+.2f}")
    profitable = sum(1 for v in pair_means if v > 0)
    print(f"    pairs profitable OOS : {profitable}/{n_pair}")

    # ---- SHUFFLE CONTROL -------------------------------------------------------------
    # Run the identical mechanic on RANDOM pairs. If unrelated assets score the same, the
    # result belongs to the entry/exit rule rather than to any relationship between the two
    # legs - which means it is not arbitrage. The first version of this script reported
    # +11.69%/trade at t=+29 and random pairs returned +9.73%: 84% of the "edge" survived
    # destroying the pairing entirely.
    random.seed(7)
    ctrl_pairs = [(random.choice(names), random.choice(names)) for _ in range(len(selected))]
    ctrl_pairs = [(x, y) for x, y in ctrl_pairs if x != y]
    ctrl: List[Trade] = []
    for x, y in ctrl_pairs:
        ctrl += trade_pair(coins[x][:n_bars], coins[y][:n_bars], split, cost, f"{x}/{y}")
    ctrl_mean = statistics.fmean(t.ret for t in ctrl) if ctrl else 0.0
    excess = mean - ctrl_mean
    print(f"\n  SHUFFLE CONTROL (random pairs, same rules): "
          f"mean {ctrl_mean * 100:+.3f}%/trade over {len(ctrl)} trades")
    print(f"  EXCESS over random pairing: {excess * 100:+.3f} pp")

    print()
    if ctrl and excess <= abs(ctrl_mean) * 0.5:
        print("  VERDICT: ARTIFACT. Random pairs score essentially the same, so the result is a")
        print("  property of the entry/exit mechanic, not of any relationship between the legs.")
        print("  Entering at |z|>=2 against a rolling mean and exiting at z=0 books a gain as the")
        print("  window slides; on spreads this volatile that looks like an edge and is not one.")
    elif len(all_trades) < MIN_TRADES or n_pair < 10:
        print(f"  VERDICT: INSUFFICIENT - {len(all_trades)} trades across {n_pair} pairs.")
    elif mean > 0 and abs(t_stat) > 3:
        print("  VERDICT: SURVIVES. A spread edge persists out of sample after costs.")
        print("  Next step is shadow mode, not live size.")
    else:
        print(f"  VERDICT: NO EDGE. Mean {mean * 100:+.3f}%/trade, t={t_stat:+.2f} across pairs.")
        print("  Selecting pairs on past cointegration did not predict future cointegration -")
        print("  the same result as the 171-pair scan, where the best 17 went 0-for-17.")
    print("=" * 100)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cost-bps", type=float, default=COST_BPS)
    a = ap.parse_args()
    main(a.cost_bps)
