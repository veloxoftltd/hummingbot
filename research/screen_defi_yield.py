"""
Screen DeFi pools for yield that is actually earned, and price the risk honestly.

Every price-prediction idea this project tested came back with no edge: nine directional
controllers, 171 pairs, and market making measured at -12 to -14 bps per fill over 327,853
fills. What they have in common is that they all try to be paid for being right about direction.
Yield is a different category - you are paid for providing something - which is why it is worth
screening even after everything else failed.

It is NOT free money, and the screen is built to keep that visible:

  apyBase   fees genuinely earned by the pool
  apyReward token emissions, which dilute holders and decay. Most headline DeFi APYs are this,
            and a pool is excluded when emissions are a meaningful share of its yield.

What remains after filtering is mostly stablecoin lending, and that yield is the price of two
specific risks:

  CREDIT      "USDC at 8%" means somebody borrowed at more than 8% and could fail to repay.
              The spread over T-bills IS the risk premium. Undercollateralised institutional
              lending pays most precisely because it can lose the principal.
  CONTRACT    a Treasury bill cannot be exploited. A protocol can, and several are every year.

So the comparison to make is not "7.6% beats 4.1%" but "is roughly $15/month of extra income on
$5,000 worth exposing the principal to those two risks". That is a judgement, not a calculation,
and this script deliberately reports the excess in dollars so the size of the reward is as
visible as the size of the risk.

Gas matters at this size. A $50 Ethereum round trip on $5,000 is 1% - about four months of the
excess yield - so the chain is reported alongside the rate.

Run: python research/screen_defi_yield.py
     python research/screen_defi_yield.py --capital 5000 --min-tvl 5000000
"""
import argparse
import json
import statistics
import urllib.request
from typing import Dict, List

POOLS_URL = "https://yields.llama.fi/pools"
TBILL_APY = 4.1          # the do-nothing hurdle; check current rates before relying on it

# Rough round-trip cost of getting in and out, as a share of a $5k position.
CHAIN_GAS_NOTE = {
    "Ethereum": "high gas - a round trip can cost ~1% of $5k",
    "Solana": "negligible gas",
    "Arbitrum": "low gas",
    "Base": "low gas",
    "Avalanche": "low gas",
    "Polygon": "low gas",
}


def fetch() -> List[Dict]:
    req = urllib.request.Request(POOLS_URL, headers={"User-Agent": "research"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())["data"]


def screen(pools: List[Dict], min_tvl: float, min_apy: float) -> List[Dict]:
    out = []
    for p in pools:
        base = p.get("apyBase") or 0.0
        reward = p.get("apyReward") or 0.0
        m30 = p.get("apyMean30d")
        tvl = p.get("tvlUsd") or 0.0
        if base < min_apy or tvl < min_tvl:
            continue
        if reward > base * 0.25:              # an emissions story, not a fee story
            continue
        if p.get("ilRisk") != "no":           # impermanent loss is a hidden short-volatility bet
            continue
        if p.get("outlier"):
            continue
        if m30 is None or m30 < base * 0.6:   # today's rate must not be a spike
            continue
        if (p.get("count") or 0) < 30:        # too little history to trust the average
            continue
        out.append(p)
    return out


def main(capital: float, min_tvl: float, min_apy: float, top: int):
    pools = fetch()
    kept = screen(pools, min_tvl, min_apy)
    kept.sort(key=lambda p: -(p.get("tvlUsd") or 0))

    hurdle_month = capital * TBILL_APY / 100 / 12
    print("=" * 104)
    print("DEFI YIELD SCREEN - real fee income only, emissions and IL excluded")
    print(f"  {len(pools):,} pools -> {len(kept):,} survive | capital ${capital:,.0f} | "
          f"T-bill hurdle ${hurdle_month:.0f}/mo at {TBILL_APY}%")
    print("=" * 104)
    hdr = (f"{'project':<24} {'chain':<11} {'symbol':<14} {'TVL $':>13} {'base%':>7} "
           f"{'30d%':>7} {'sigma':>6} {'$/mo':>7} {'excess':>8}")
    print(hdr)
    print("-" * len(hdr))
    for p in kept[:top]:
        base = p["apyBase"]
        month = capital * base / 100 / 12
        print(f"{str(p.get('project'))[:23]:<24} {str(p.get('chain'))[:10]:<11} "
              f"{str(p.get('symbol'))[:13]:<14} {p.get('tvlUsd', 0):>13,.0f} {base:>7.2f} "
              f"{p.get('apyMean30d') or 0:>7.2f} {p.get('sigma') or 0:>6.3f} "
              f"{month:>7.0f} {month - hurdle_month:>+8.0f}")

    if not kept:
        print("  nothing survives the screen")
        return

    med = statistics.median(p["apyBase"] for p in kept)
    med_month = capital * med / 100 / 12
    stable = sum(1 for p in kept if p.get("stablecoin"))
    eth = sum(1 for p in kept if p.get("chain") == "Ethereum")

    print("-" * len(hdr))
    print(f"\n  median base APY {med:.2f}%  ->  ${med_month:.0f}/month on ${capital:,.0f}")
    print(f"  T-bill                    ->  ${hurdle_month:.0f}/month, zero risk, zero effort")
    print(f"  EXCESS FOR TAKING RISK    ->  ${med_month - hurdle_month:+.0f}/month "
          f"(${(med_month - hurdle_month) * 12:+,.0f}/year)")
    print()
    print(f"  {stable}/{len(kept)} are stablecoin pools; {eth}/{len(kept)} sit on Ethereum, where "
          f"gas alone")
    print(f"  can eat several months of that excess on a ${capital:,.0f} position.")
    print()
    print("  WHAT YOU ARE BEING PAID FOR - read before deciding, not after:")
    print("    CREDIT   : a lender paying 8% on USDC has borrowers who can default. The spread")
    print("               over T-bills is the premium for that, not an inefficiency.")
    print("    CONTRACT : protocols get exploited every year. A Treasury bill cannot be hacked.")
    print("    PEG      : USDC has broken its peg before (to $0.88 in March 2023).")
    print("    EXIT     : some pools have lockups or withdrawal queues when everyone leaves at")
    print("               once, which is exactly when you would want out.")
    print()
    print(f"  The honest question is whether ${med_month - hurdle_month:+.0f}/month justifies")
    print(f"  exposing ${capital:,.0f} of principal to those. That is a judgement about risk")
    print("  appetite, and unlike every other idea tested here it needs no backtest to answer.")
    print("=" * 104)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--capital", type=float, default=5000)
    ap.add_argument("--min-tvl", type=float, default=10_000_000)
    ap.add_argument("--min-apy", type=float, default=5.0)
    ap.add_argument("--top", type=int, default=20)
    a = ap.parse_args()
    main(a.capital, a.min_tvl, a.min_apy, a.top)
