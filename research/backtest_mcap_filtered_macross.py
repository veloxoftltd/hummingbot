"""
Does a market-cap and volume filter, combined with the ChartArt MA cross, make money?

The question is not "does this combination show a profit" - almost any long-crypto rule shows a
profit over a rising year. The question is whether each PIECE earns its place. So the test runs
four arms over one universe and one period:

  A  FILTER ONLY      equal-weight hold everything passing the market-cap and volume filter
  B  FILTER + MA      the same coins, held only while the MA cross says long
  C  MA ONLY          the whole universe, MA-timed, no filter
  D  BTC HOLD         the benchmark that costs no effort

Read it like this:

  B ~= A   the MA cross adds nothing; the filter (or simply beta) did the work
  B <  A   the MA cross is actively harmful - it sits out rallies and whipsaws
  B >  A   the timing signal earns its place, and only then is it worth more study

That decomposition is the whole point. A single combined number cannot tell you which component
produced the result, and attributing a market's return to your signal is how this project spent
several months.

CAUSALITY. The filter is applied with the market cap and volume that were true ON THAT DAY, not
today's - screening a 2025 date on a 2026 market cap would be look-ahead. Positions are formed
from the close of day t and earn the return from t to t+1, never the same day's move.

SURVIVORSHIP, stated plainly. The universe is "top N by market cap TODAY", so coins that mattered
in 2025 and have since collapsed out of the ranking are missing. CoinGecko does serve history for
dead tokens, which is why this is possible at all, but the ranking is still taken from the
present. Results are therefore optimistic, and the report quantifies by how much using the
drawdown distribution of the coins that ARE present.

Run: python research/backtest_mcap_filtered_macross.py
     python research/backtest_mcap_filtered_macross.py --cost-bps 0
"""
import argparse
import json
import statistics
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "research" / "output" / "coingecko_cache"

SHORT, LONG = 50, 100          # ChartArt defaults
BANDS = [
    ("micro   $1M-$10M", 1e6, 1e7),
    ("small  $10M-$100M", 1e7, 1e8),
    ("mid   $100M-$1B", 1e8, 1e9),
    ("large      $1B+", 1e9, float("inf")),
    ("all       any cap", 0.0, float("inf")),
]
MIN_VOL_USD = 1_000_000        # the "not very low volume" floor
DAY = 86400_000


@dataclass
class Coin:
    cid: str
    symbol: str
    days: List[int]
    price: List[float]
    mcap: List[float]
    vol: List[float]
    signal: List[int]          # +1 long, -1 short, 0 flat - state after close of that day


def ema(xs: List[float], n: int) -> List[Optional[float]]:
    out: List[Optional[float]] = [None] * len(xs)
    if len(xs) < n:
        return out
    k = 2 / (n + 1)
    seed = statistics.fmean(xs[:n])
    out[n - 1] = seed
    prev = seed
    for i in range(n, len(xs)):
        prev = xs[i] * k + prev * (1 - k)
        out[i] = prev
    return out


def load() -> List[Coin]:
    coins = []
    for p in sorted(CACHE.glob("*.json")):
        if p.name == "universe.json":
            continue
        d = json.loads(p.read_text())
        prices = d.get("prices") or []
        if len(prices) < LONG + 20:
            continue
        days = [int(t // DAY) for t, _ in prices]
        px = [float(v) for _, v in prices]
        mc = {int(t // DAY): float(v) for t, v in (d.get("market_caps") or [])}
        vl = {int(t // DAY): float(v) for t, v in (d.get("total_volumes") or [])}

        s, ln = ema(px, SHORT), ema(px, LONG)
        sig, state = [0] * len(px), 0
        for i in range(1, len(px)):
            if s[i] is None or ln[i] is None or s[i - 1] is None or ln[i - 1] is None:
                sig[i] = 0
                continue
            up = s[i - 1] <= ln[i - 1] and s[i] > ln[i]
            dn = s[i - 1] >= ln[i - 1] and s[i] < ln[i]
            # ChartArt requires the crossover AND a confirming close
            if up and px[i] > px[i - 1]:
                state = 1
            elif dn and px[i] < px[i - 1]:
                state = -1
            sig[i] = state
        coins.append(Coin(d["id"], (d.get("symbol") or "?").upper(), days, px,
                          [mc.get(x, 0.0) for x in days], [vl.get(x, 0.0) for x in days], sig))
    return coins


def run_band(coins: List[Coin], lo: float, hi: float, cost: float, long_only: bool,
             drop_extremes: bool = False) -> Dict:
    """
    drop_extremes removes single-day moves beyond +/-50%. Those are concentrated in tiny,
    illiquid coins, and an equal-weight daily rebalance compounds them into returns that no
    one could have captured - you cannot buy a $1M-volume coin at yesterday's close after it
    has moved 280%. If a band's result collapses when they are removed, the result WAS those
    few days, not a strategy.
    """
    idx = {c.cid: {d: i for i, d in enumerate(c.days)} for c in coins}
    all_days = sorted({d for c in coins for d in c.days})
    if len(all_days) < 2:
        return {}

    eq_a = eq_b = eq_c = 1.0
    prev_pos: Dict[str, float] = {}
    n_elig: List[int] = []

    for t0, t1 in zip(all_days[:-1], all_days[1:]):
        ra, rb, rc, cnt = [], [], [], 0
        for c in coins:
            i0, i1 = idx[c.cid].get(t0), idx[c.cid].get(t1)
            if i0 is None or i1 is None or c.price[i0] <= 0:
                continue
            ret = c.price[i1] / c.price[i0] - 1.0
            if drop_extremes and abs(ret) > 0.5:
                continue
            raw = c.signal[i0]                                   # decided at close of t0
            pos = max(raw, 0) if long_only else raw

            eligible = lo <= c.mcap[i0] < hi and c.vol[i0] >= MIN_VOL_USD
            trade_cost = abs(pos - prev_pos.get(c.cid, 0.0)) * cost
            prev_pos[c.cid] = pos

            rc.append(ret * pos - trade_cost)
            if eligible:
                cnt += 1
                ra.append(ret)
                rb.append(ret * pos - trade_cost)
        n_elig.append(cnt)
        if ra:
            eq_a *= 1 + statistics.fmean(ra)
            eq_b *= 1 + statistics.fmean(rb)
        if rc:
            eq_c *= 1 + statistics.fmean(rc)

    return {"A": eq_a - 1, "B": eq_b - 1, "C": eq_c - 1,
            "avg_eligible": statistics.fmean(n_elig) if n_elig else 0,
            "days": len(all_days)}


def btc_hold(coins: List[Coin]) -> Optional[float]:
    b = next((c for c in coins if c.symbol == "BTC"), None)
    return None if not b else b.price[-1] / b.price[0] - 1.0


def main(cost_bps: float, long_only: bool):
    if not CACHE.exists():
        print("no cache; run scripts/fetch_coingecko_history.py first")
        return
    coins = load()
    if len(coins) < 20:
        print(f"only {len(coins)} coins with usable history - still downloading?")
        return
    cost = cost_bps / 10_000

    print("=" * 94)
    print("MARKET-CAP FILTER + ChartArt MA CROSS - does each piece earn its place?")
    print(f"  coins {len(coins)} | {SHORT}/{LONG} EMA cross | vol floor ${MIN_VOL_USD:,.0f}/day")
    print(f"  cost {cost_bps:.0f} bps per position change | "
          f"{'LONG-ONLY' if long_only else 'LONG/SHORT (faithful to the Pine script)'}")
    print("=" * 94)

    bh = btc_hold(coins)
    hdr = (f"{'band':<20} {'coins':>6} {'A filter':>11} {'B filt+MA':>11} "
           f"{'C MA only':>11}   {'B - A':>9}  verdict")
    print(hdr)
    print("-" * len(hdr))

    fragile = []
    for label, lo, hi in BANDS:
        r = run_band(coins, lo, hi, cost, long_only)
        if not r or r["avg_eligible"] < 3:
            print(f"{label:<20} {'-':>6}   (too few coins qualify)")
            continue
        rx = run_band(coins, lo, hi, cost, long_only, drop_extremes=True)

        # A result that only exists because of a handful of >50% days is not a result.
        if abs(r["A"]) > 1.0 and rx and abs(rx["A"]) < abs(r["A"]) * 0.25:
            fragile.append(label.strip())
            print(f"{label:<20} {r['avg_eligible']:>6.0f} "
                  f"{'ARTIFACT - collapses to ' + format(rx['A'] * 100, '.1f') + '%':>44}"
                  f"  discarded")
            continue

        delta = r["B"] - r["A"]
        if delta > 0.05:
            v = "MA helps"
        elif delta < -0.05:
            v = "MA HURTS"
        else:
            v = "MA adds nothing"
        print(f"{label:<20} {r['avg_eligible']:>6.0f} {r['A'] * 100:>10.1f}% "
              f"{r['B'] * 100:>10.1f}% {r['C'] * 100:>10.1f}%   {delta * 100:>8.1f}%  {v}")

    print("-" * len(hdr))
    if bh is not None:
        print(f"{'BTC buy & hold':<20} {'':>6} {bh * 100:>10.1f}%   <- the do-nothing benchmark")

    # how bad is the survivorship hole? measure the drawdowns that ARE visible.
    worst = sorted((
        (min(c.price[i] / max(c.price[:i + 1]) - 1 for i in range(len(c.price))), c.symbol)
        for c in coins))[:5]
    died = sum(1 for c in coins if c.price[-1] / max(c.price) < 0.1)
    print()
    print(f"  survivorship check: {died}/{len(coins)} surviving coins are still >90% below their")
    print("  own peak. Worst drawdowns present: "
          + ", ".join(f"{sym} {d * 100:.0f}%" for d, sym in worst))
    print("  Coins that fell out of the top-N ranking entirely are NOT in this sample, so every")
    print("  number above is optimistic.")
    if fragile:
        print()
        print(f"  DISCARDED as artifacts: {', '.join(fragile)}. Their returns came from a few")
        print("  single-day moves above 50% on coins too illiquid to rebalance into at those")
        print("  prices, which an equal-weight daily rebalance compounds into fiction.")
    print("=" * 94)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cost-bps", type=float, default=10.0)
    ap.add_argument("--long-short", action="store_true",
                    help="faithful to the Pine script, which reverses rather than going flat")
    a = ap.parse_args()
    main(a.cost_bps, not a.long_short)
