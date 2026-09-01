"""
Put every directional controller through the causality gate.

Two of the two controllers examined by hand in August 2026 leaked: ma_cross_mtf joined 1h MAs
onto 15m bars on open-time keys, and regime_flex_v1 back-filled its warmup. That is a poor enough
base rate to justify screening the rest before anyone builds on them.

Each controller gets three checks:

  1. static scan   - look-ahead patterns in its source. Needs no data.
  2. instantiation - can the V2 loader actually build it? Several modules in this directory are
                     helpers, not controllers, and one is a plain object the loader cannot load.
  3. causality gate - backtest one pair, then run forward_return_decay over the resulting
                     features. Reports LEAK_SUSPECTED / NO_EDGE / PASS / INSUFFICIENT_DATA.

Run: python research/screen_controllers_causality.py
     python research/screen_controllers_causality.py --pair ETH-USDT --days 141
"""
import argparse
import asyncio
import importlib
import inspect
import sys
import time
import traceback
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from controllers.directional_trading.validation.causality import (  # noqa: E402
    Verdict,
    run_causality_gate,
    scan_source_for_leak_patterns,
)
from hummingbot.data_feed.candles_feed.candles_base import CandlesBase  # noqa: E402
from hummingbot.strategy_v2.backtesting.backtesting_engine_base import BacktestingEngineBase  # noqa: E402
from hummingbot.strategy_v2.controllers.controller_base import ControllerConfigBase  # noqa: E402
from hummingbot.strategy_v2.controllers.directional_trading_controller_base import (  # noqa: E402
    DirectionalTradingControllerConfigBase,
)
from hummingbot.strategy_v2.controllers.market_making_controller_base import (  # noqa: E402
    MarketMakingControllerConfigBase,
)

CONTROLLER_DIR = Path(__file__).resolve().parent.parent / "controllers" / "directional_trading"
SKIP = {"__init__", "validation"}


@dataclass
class Screen:
    name: str
    leak_hits: int = 0
    loaded: bool = False
    verdict: Optional[str] = None
    net_pnl_pct: Optional[float] = None
    trades: Optional[int] = None
    note: str = ""


BASES = (ControllerConfigBase, MarketMakingControllerConfigBase, DirectionalTradingControllerConfigBase)


def build_config(name: str, pair: str):
    """
    Instantiate a controller's config with only the fields it actually declares.

    Several controllers default candles_connector / candles_trading_pair to None and, unlike
    ma_cross_mtf, have no validator filling them from connector_name / trading_pair - so their
    CandlesConfig construction fails unless those are supplied explicitly.
    """
    module = importlib.import_module(f"controllers.directional_trading.{name}")
    config_class = next((m for _, m in inspect.getmembers(module)
                         if inspect.isclass(m) and m not in BASES and issubclass(m, ControllerConfigBase)), None)
    if config_class is None:
        raise LookupError(f"no ControllerConfigBase subclass in {name}")

    wanted = {
        "controller_name": name,
        "controller_type": "directional_trading",
        "connector_name": "binance_perpetual",
        "trading_pair": pair,
        "candles_connector": "binance_perpetual",
        "candles_trading_pair": pair,
        "total_amount_quote": 1000,
    }
    fields = set(config_class.model_fields)
    return config_class(**{k: v for k, v in wanted.items() if k in fields})


def controller_names():
    for p in sorted(CONTROLLER_DIR.glob("*.py")):
        if p.stem not in SKIP:
            yield p.stem


def probe_bars(config) -> int:
    """
    How many trading bars a leak could plausibly span. For a multi-timeframe controller that is
    the HTF interval divided by the trading interval; otherwise a few bars is a reasonable probe.
    """
    itv = getattr(config, "interval", None)
    mtf = getattr(config, "mtf_interval", None)
    if itv and mtf:
        lo = CandlesBase.interval_to_seconds.get(itv)
        hi = CandlesBase.interval_to_seconds.get(mtf)
        if lo and hi and hi > lo:
            return max(1, int(hi // lo))
    return 4


async def screen_one(name: str, pair: str, start: int, end: int, engine) -> Screen:
    out = Screen(name=name)

    hits = scan_source_for_leak_patterns([CONTROLLER_DIR / f"{name}.py"], include_advisory=False)
    out.leak_hits = len(hits)

    try:
        config = build_config(name, pair)
        out.loaded = True
    except Exception as exc:
        out.note = f"not loadable: {type(exc).__name__}: {str(exc).splitlines()[0][:90]}"
        return out

    interval = getattr(config, "interval", "15m")
    try:
        res = await engine.run_backtesting(
            controller_config=config, start=start, end=end,
            backtesting_resolution=interval, trade_cost=0.0012,
        )
    except Exception as exc:
        out.note = f"backtest failed: {type(exc).__name__}: {str(exc).splitlines()[0][:90]}"
        return out

    out.net_pnl_pct = res["results"].get("net_pnl", 0.0) * 100
    out.trades = res["results"].get("total_long", 0) + res["results"].get("total_short", 0)

    feats = res["processed_data"].get("features")
    if feats is None or "signal" not in getattr(feats, "columns", []):
        out.note = "no signal column in features"
        return out

    try:
        gate = run_causality_gate(
            feats, leak_probe_bars=probe_bars(config),
            horizon_bars=1, min_signals=30,
            source_paths=[CONTROLLER_DIR / f"{name}.py"],
        )
        out.verdict = gate.verdict.value
        out.note = gate.reasons[0][:110] if gate.reasons else ""
    except Exception as exc:
        out.note = f"gate failed: {type(exc).__name__}: {str(exc).splitlines()[0][:80]}"
    return out


async def main(pair: str, days: int):
    end = int(time.time())
    start = end - days * 86400

    print("=" * 100)
    print(f"CAUSALITY SCREEN - every directional controller, {pair}, last {days} days")
    print("=" * 100, flush=True)

    engine = BacktestingEngineBase()
    results = []
    for name in controller_names():
        print(f"  ... {name}", flush=True)
        try:
            results.append(await screen_one(name, pair, start, end, engine))
        except Exception:
            traceback.print_exc()
            results.append(Screen(name=name, note="screen crashed"))

    print()
    hdr = f"{'controller':<24} {'leaks':>5} {'loads':>6} {'trades':>7} {'pnl%':>8}  {'verdict':<18} note"
    print(hdr)
    print("-" * len(hdr))
    for r in results:
        pnl = f"{r.net_pnl_pct:+8.2f}" if r.net_pnl_pct is not None else " " * 8
        trades = f"{r.trades:>7}" if r.trades is not None else " " * 7
        print(f"{r.name:<24} {r.leak_hits:>5} {'yes' if r.loaded else 'NO':>6} {trades} {pnl}  "
              f"{(r.verdict or '-'):<18} {r.note[:70]}")

    print()
    passed = [r for r in results if r.verdict == Verdict.PASS.value]
    leaked = [r for r in results if r.verdict == Verdict.LEAK_SUSPECTED.value or r.leak_hits]
    print(f"PASS: {len(passed)}   LEAK_SUSPECTED or static hits: {len(leaked)}   "
          f"screened: {sum(1 for r in results if r.verdict)}/{len(results)}")
    if passed:
        print("Controllers worth a closer look: " + ", ".join(r.name for r in passed))
    else:
        print("No controller cleared the gate.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pair", default="BTC-USDT")
    ap.add_argument("--days", type=int, default=141)
    a = ap.parse_args()
    asyncio.run(main(a.pair, a.days))
