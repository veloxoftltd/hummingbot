# Research

Standalone research tooling. Nine of these eleven scripts import nothing from Hummingbot — they
live in this fork for convenience, not because they depend on it.

The Hummingbot-specific work stays where it belongs: the strategy controllers in `controllers/`,
the causality gate in `controllers/directional_trading/validation/causality.py` (it gates
Hummingbot controllers, so it ships with them), and three upstream bug fixes in `hummingbot/`.

## What was established, August 2026

Every route was measured, not assumed. All of them failed except the last two, and neither of
those is a trading signal.

| Route | Verdict | Evidence |
|---|---|---|
| MA cross / 9 directional controllers | no causal alpha | every \|t\| < 1.4 |
| 171-pair selection | selection is counterproductive | best 17 pairs of period 1 → **0 of 17** profitable in period 2 |
| Market making thin Hyperliquid books | **−13 bps per fill** | 327,853 simulated fills over 3.8 days |
| Funding capture | median **+1.73%/yr** | 3 of 67 perps beat a 4.1% T-bill |
| Market-cap + volume filter | filter helps, signal hurts | +13.5% vs BTC −27.8%; the MA cross halved it |
| DeFi yield | **+$12/month** over T-bill | 88 of 17,315 pools, paid for credit + contract risk |
| New-token universe | **open — data accumulating** | see below |

The recurring pattern: every headline collapsed under measurement. +4.01% out-of-sample became
−8.72% once a look-ahead was removed. 81 coins quoting spreads wider than the maker fee returned
−13 bps. XMR funding at "+58% annualised" realised +1.82%. A small-cap band showing +11,938% was
ten unrepeatable days.

## Tools

**Recorders** — long-running collectors.
- `record_dex_universe.py` — new-token universe from DexScreener + GeckoTerminal. Once a token
  enters the watchlist it is snapshotted **forever, including after it dies**; that is the whole
  design. Runs under launchd every 20 min (`com.veloxoft.dexrecorder`), survives sleep and reboot.
- `record_hl_book.py` — Hyperliquid top-of-book and trades. Its question is answered; not needed.

**Fetchers** — bulk history, resumable and cached.
- `backfill_dex_history.py` — full OHLCV per token from GeckoTerminal, **dead pools included**.
  This is what removed a six-week wait: a token need only be *discovered*, not observed.
- `fetch_coingecko_history.py` — 365d price/mcap/volume, survivorship-inclusive.

**Analysis** — each states its decision rule before it runs.
- `analyze_dex_universe.py` — **pre-registered.** Thresholds fixed before the data matured.
- `analyze_adverse_selection.py` — is a quoted spread capturable, or is it the price of being
  picked off?
- `screen_defi_yield.py` — real fee income only; emissions and impermanent loss excluded.
- `backtest_mcap_filtered_macross.py` — four-arm decomposition with an artifact guard.
- `scan_hyperliquid_pairs.py`, `screen_controllers_causality.py` — need the Hummingbot engine.

## Three errors these tools caught in their own output

Worth recording, because each would have produced a confident wrong answer:

1. **A verdict on 63 fills.** The adverse-selection analyser called STOP off two minutes of data.
   It checked the sign before the sample size. Now sample size comes first.
2. **+11,938% from ten days.** A small-cap band's return came from ten single-day moves above
   100% on coins too illiquid to rebalance into. Bands whose result collapses when extremes are
   removed are now reported as ARTIFACT and discarded.
3. **t = +7.19 that was really ~+1.** The DEX analyser generated an entry per candle, so one
   token contributed ~200 overlapping observations from a single price path. Significance is now
   computed across per-token means. The verdict flipped from "an edge survives costs" to NO EDGE.

## The constraint no data will fix

The new-token payoff is lottery-shaped — on 218 complete histories, 61% lost money, 36 fell more
than 90%, and 11 rose more than 10×. Capturing a fat-tailed mean requires breadth. At $5,000
across 100 positions that is $50 each, below where gas and price impact leave anything.

The capital and the payoff shape are incompatible. That is arithmetic, not pessimism.

## Data

`output/` — `dex_recording/` (watchlist + snapshots), `dex_history/`, `coingecko_cache/`,
`hl_recording/`, and the dated report files. Large or regenerable directories are gitignored;
`watchlist.json` is **not**, because it is the accumulating record of every token ever seen and
losing it would mean losing the dead ones.

Full narrative: `docs/designs/gate-first-rebuild-ma-cross-validation.md`.
