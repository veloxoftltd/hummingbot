"""
Causality gate: catch look-ahead before anything else is measured.

Every other module in this package -- walk_forward, optimizer, monte_carlo, sensitivity,
stress_tester, timeframe_optimizer, report -- assumes its input features are causal. None of
them checks. In August 2026 that gap let a strategy with -8.13 bps/trade of causal alpha pass
walk-forward with WFE > 50%, pass Monte Carlo, pass stress testing, pass shadow mode, and pass
a frozen-parameter out-of-sample run. The feature was contaminated in both windows, so moving
the window could not reveal it.

The lesson is ordering: a leaked feature makes every downstream number meaningless, so leakage
has to be ruled out FIRST, not somewhere in the validation suite. This module runs before the
rest.

Three independent screens, cheapest first:

1. ``scan_source_for_leak_patterns`` -- static scan for the code shapes that leak. Costs
   nothing and needs no data.
2. ``check_htf_alignment`` -- structural proof that a multi-timeframe join only ever reads
   bars that have closed. Use ``causal_merge_asof`` to build such joins in the first place.
3. ``forward_return_decay`` -- the behavioural screen. Re-measure the edge with entry delayed
   by 0, 1, 2 ... bars. Real alpha decays smoothly; leaked alpha falls off a cliff exactly
   when the delay covers the leak window.

``run_causality_gate`` runs all three and returns a single verdict.

Reference: docs/designs/gate-first-rebuild-ma-cross-validation.md
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence

import numpy as np
import pandas as pd


class Verdict(str, Enum):
    """Outcome of the gate. Only PASS means 'go on to the rest of the validation suite'."""

    PASS = "PASS"
    LEAK_SUSPECTED = "LEAK_SUSPECTED"
    NO_EDGE = "NO_EDGE"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


# --------------------------------------------------------------------------------------
# 1. Static scan
# --------------------------------------------------------------------------------------

#: Regex -> why it leaks. Deliberately blunt: a false positive costs one comment, a false
#: negative costs a quarter of backtesting.
LEAK_PATTERNS: Dict[str, str] = {
    r"\.bfill\(": (
        "bfill() propagates a value BACKWARD in time, so earlier bars receive data that did "
        "not exist yet. Drop the warmup rows instead."
    ),
    r"fillna\(\s*method\s*=\s*['\"](?:bfill|backfill)['\"]": (
        "fillna(method='bfill') is backward fill: earlier bars receive later data."
    ),
    r"\.shift\(\s*-\s*\d": (
        "A negative shift pulls future rows into the present. Legitimate only when building a "
        "forward-return TARGET, never a feature."
    ),
    r"\.resample\([^)]*\)\s*\.\s*ffill\(": (
        "Upsampling a higher timeframe onto a lower one with ffill spreads a bar's value "
        "across its own interval. Because candle timestamps are OPEN times, the value is not "
        "knowable until the bar closes. Stamp each bar at its close first -- .shift(freq=<interval>) -- then resample."
    ),
    r"direction\s*=\s*['\"]forward['\"]": (
        "merge_asof(direction='forward') matches the NEXT row. That is future data by "
        "construction."
    ),
    r"rolling\([^)]*center\s*=\s*True": (
        "A centered rolling window averages over rows on both sides, so half of every value "
        "comes from the future."
    ),
    r"\.interpolate\(": (
        "interpolate() fills a gap using the values on BOTH sides of it, including the later "
        "one."
    ),
    r"pd\.merge_asof\(|\.merge_asof\(": (
        "ADVISORY: merge_asof on open-time keys is causal only if the right frame was first "
        "shifted forward by one of its own intervals. Use causal_merge_asof()."
    ),
}

#: Patterns that flag for review rather than condemn.
ADVISORY_PATTERNS = frozenset({r"pd\.merge_asof\(|\.merge_asof\("})

#: Leak pattern -> a regex that, present on the same line, proves the hit is already handled.
#: Keeps the correct idiom from being flagged forever once someone has fixed it properly.
PATTERN_EXONERATIONS: Dict[str, str] = {
    # Stamping each HTF bar at its close before upsampling is exactly the right fix.
    r"\.resample\([^)]*\)\s*\.\s*ffill\(": r"\.shift\(\s*freq\s*=",
}


@dataclass
class LeakPatternHit:
    path: str
    line_no: int
    line: str
    pattern: str
    reason: str
    advisory: bool

    def __str__(self) -> str:
        tag = "ADVISORY" if self.advisory else "LEAK"
        return f"{tag} {self.path}:{self.line_no}: {self.line.strip()}\n    -> {self.reason}"


def scan_source_for_leak_patterns(
    paths: Iterable[str | Path],
    include_advisory: bool = True,
) -> List[LeakPatternHit]:
    """
    Grep source files for the code shapes that leak future data.

    Costs nothing and needs no market data, so run it in CI on every controller. Lines carrying
    a ``# causal-ok:`` comment are skipped, which is how you record that a hit was reviewed.
    """
    hits: List[LeakPatternHit] = []
    for raw in paths:
        path = Path(raw)
        files = sorted(path.rglob("*.py")) if path.is_dir() else [path]
        for file in files:
            try:
                text = file.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            for line_no, line in enumerate(text.splitlines(), start=1):
                stripped = line.strip()
                # Skip comments, reviewed lines, and bare string literals. The last of those
                # keeps docstrings -- and this module's own pattern descriptions -- from being
                # read as code.
                if (
                    not stripped
                    or stripped.startswith("#")
                    or stripped[0] in "\"'"
                    or "causal-ok:" in line
                ):
                    continue
                for pattern, reason in LEAK_PATTERNS.items():
                    advisory = pattern in ADVISORY_PATTERNS
                    if advisory and not include_advisory:
                        continue
                    exoneration = PATTERN_EXONERATIONS.get(pattern)
                    if exoneration and re.search(exoneration, line):
                        continue
                    if re.search(pattern, line):
                        hits.append(LeakPatternHit(
                            path=str(file), line_no=line_no, line=line,
                            pattern=pattern, reason=reason, advisory=advisory,
                        ))
    return hits


# --------------------------------------------------------------------------------------
# 2. Structural check for multi-timeframe joins
# --------------------------------------------------------------------------------------

def causal_merge_asof(
    ltf: pd.DataFrame,
    htf: pd.DataFrame,
    htf_interval_seconds: float,
    on: str = "timestamp",
) -> pd.DataFrame:
    """
    Join higher-timeframe columns onto a lower-timeframe frame without leaking.

    Candle timestamps are OPEN times (Binance kline ``row[0]``; Hyperliquid ``"t"``, with
    ``"T"`` the close), so anything derived from an HTF bar's close is unknowable until
    ``open + interval``. Shifting the HTF frame forward by exactly one interval before the
    as-of join is what makes the join causal.

    Use this instead of calling ``pd.merge_asof`` directly on raw open times.
    """
    if htf_interval_seconds <= 0:
        raise ValueError(
            f"htf_interval_seconds must be positive, got {htf_interval_seconds!r}. A zero "
            f"offset is exactly the look-ahead this function exists to prevent."
        )
    shifted = htf.copy()
    # Cast back to the left key's dtype: an int64 key against a float64 key makes merge_asof
    # raise on incompatible merge keys.
    shifted[on] = (shifted[on] + htf_interval_seconds).astype(ltf[on].dtype)
    return pd.merge_asof(  # causal-ok: the forward shift above is what makes this causal
        ltf.sort_values(on),
        shifted.sort_values(on),
        on=on,
        direction="backward",
    )


@dataclass
class AlignmentReport:
    leaking_rows: int
    total_rows: int
    max_leak_seconds: float
    columns_checked: Sequence[str]

    @property
    def is_causal(self) -> bool:
        return self.leaking_rows == 0

    def __str__(self) -> str:
        if self.is_causal:
            return f"causal: {self.total_rows} rows, columns {list(self.columns_checked)}"
        pct = 100.0 * self.leaking_rows / self.total_rows if self.total_rows else 0.0
        return (
            f"LEAKING: {self.leaking_rows}/{self.total_rows} rows ({pct:.1f}%) carry HTF values "
            f"from a bar that had not closed; worst case {self.max_leak_seconds:.0f}s of future "
            f"data. Columns: {list(self.columns_checked)}"
        )


def check_htf_alignment(
    joined: pd.DataFrame,
    ltf: pd.DataFrame,
    htf: pd.DataFrame,
    htf_interval_seconds: float,
    columns: Sequence[str],
    on: str = "timestamp",
) -> AlignmentReport:
    """
    Verify that an existing multi-timeframe join only reads closed HTF bars.

    Rebuilds the join causally and compares. Any row where ``joined`` holds a value the causal
    join does not is a row that saw the future.
    """
    reference = causal_merge_asof(ltf[[on]], htf[[on, *columns]], htf_interval_seconds, on=on)
    merged = joined[[on, *columns]].sort_values(on).reset_index(drop=True)
    reference = reference.sort_values(on).reset_index(drop=True)

    if len(merged) != len(reference):
        raise ValueError(
            f"joined has {len(merged)} rows but the causal reference has {len(reference)}; "
            f"cannot compare row-wise."
        )

    differs = pd.Series(False, index=merged.index)
    for col in columns:
        a, b = merged[col], reference[col]
        both_nan = a.isna() & b.isna()
        differs |= ~(both_nan | np.isclose(a.fillna(0.0), b.fillna(0.0), equal_nan=True))

    max_leak = 0.0
    if differs.any():
        # A backward as-of join can be early by at most one full HTF interval.
        max_leak = float(htf_interval_seconds)

    return AlignmentReport(
        leaking_rows=int(differs.sum()),
        total_rows=int(len(merged)),
        max_leak_seconds=max_leak,
        columns_checked=columns,
    )


# --------------------------------------------------------------------------------------
# 3. Behavioural screen: delayed-entry decay
# --------------------------------------------------------------------------------------

@dataclass
class DecayPoint:
    delay_bars: int
    n: int
    mean_bps: float
    t_stat: float

    def __str__(self) -> str:
        return f"delay {self.delay_bars:>2} bars: {self.mean_bps:+7.2f} bps  t={self.t_stat:+5.2f}  n={self.n}"


@dataclass
class DecayReport:
    horizon_bars: int
    points: List[DecayPoint] = field(default_factory=list)

    def at(self, delay: int) -> Optional[DecayPoint]:
        return next((p for p in self.points if p.delay_bars == delay), None)

    def __str__(self) -> str:
        head = f"forward-return decay (horizon {self.horizon_bars} bars)"
        return "\n".join([head, *(f"  {p}" for p in self.points)])


def forward_return_decay(
    df: pd.DataFrame,
    signal_col: str = "signal",
    price_col: str = "close",
    horizon_bars: int = 1,
    delays: Sequence[int] = (0, 1, 2, 3, 4, 6, 8),
) -> DecayReport:
    """
    Measure signed forward return as entry is pushed later and later.

    For each delay ``d``, take every bar carrying a non-zero signal, enter ``d`` bars later,
    hold ``horizon_bars``, and record ``sign(signal) * return`` in basis points.

    Reading the curve:

    - **Smooth, gradual decay** -- consistent with a real (if decaying) edge.
    - **Cliff between delay 0 and the leak window** -- the signal was reading a bar that had
      not closed. This is the signature that would have caught the August 2026 failure: strong
      at delay 0, statistically indistinguishable from zero one HTF interval later.
    - **Flat and near zero everywhere** -- no edge at any delay. Not leakage; just nothing.
    """
    if signal_col not in df.columns or price_col not in df.columns:
        raise KeyError(f"df needs columns {signal_col!r} and {price_col!r}; has {list(df.columns)}")

    price = pd.to_numeric(df[price_col], errors="coerce").to_numpy(dtype=float)
    signal = pd.to_numeric(df[signal_col], errors="coerce").fillna(0).to_numpy(dtype=float)
    n_rows = len(price)

    report = DecayReport(horizon_bars=horizon_bars)
    for delay in delays:
        entries, exits, sides = [], [], []
        for i in np.flatnonzero(signal != 0):
            entry_idx = i + delay
            exit_idx = entry_idx + horizon_bars
            if exit_idx >= n_rows:
                continue
            if not (math.isfinite(price[entry_idx]) and math.isfinite(price[exit_idx])) or price[entry_idx] == 0:
                continue
            entries.append(price[entry_idx])
            exits.append(price[exit_idx])
            sides.append(math.copysign(1.0, signal[i]))

        if not entries:
            report.points.append(DecayPoint(delay, 0, float("nan"), float("nan")))
            continue

        rets = (np.array(exits) / np.array(entries) - 1.0) * np.array(sides) * 10_000.0
        mean = float(rets.mean())
        # Sample std with ddof=1; a single observation has no dispersion to speak of.
        t_stat = float("nan")
        if len(rets) > 1:
            sd = float(rets.std(ddof=1))
            t_stat = mean / (sd / math.sqrt(len(rets))) if sd > 0 else float("nan")
        report.points.append(DecayPoint(delay, len(rets), mean, t_stat))

    return report


# --------------------------------------------------------------------------------------
# The gate
# --------------------------------------------------------------------------------------

@dataclass
class GateResult:
    verdict: Verdict
    reasons: List[str] = field(default_factory=list)
    decay: Optional[DecayReport] = None
    alignment: Optional[AlignmentReport] = None
    pattern_hits: List[LeakPatternHit] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return self.verdict is Verdict.PASS

    def __str__(self) -> str:
        lines = [f"CAUSALITY GATE: {self.verdict.value}"]
        lines += [f"  - {r}" for r in self.reasons]
        if self.decay is not None:
            lines.append("")
            lines.append(str(self.decay))
        return "\n".join(lines)


def run_causality_gate(
    df: pd.DataFrame,
    leak_probe_bars: int,
    signal_col: str = "signal",
    price_col: str = "close",
    horizon_bars: int = 1,
    min_signals: int = 100,
    t_threshold: float = 2.0,
    decay_fraction: float = 0.5,
    source_paths: Optional[Iterable[str | Path]] = None,
    alignment: Optional[AlignmentReport] = None,
) -> GateResult:
    """
    Run every screen and return one verdict. Nothing downstream should run unless this passes.

    Args:
        leak_probe_bars: how many trading bars a leak could span. For an MTF strategy this is
            ``htf_interval / trading_interval`` -- 4 for 1h MAs on 15m bars. The gate compares
            the edge at delay 0 against the edge at this delay.
        min_signals: below this many signals, the t-stats are not worth reading.
        t_threshold: |t| above which an alpha estimate counts as real.
        decay_fraction: delay-0 alpha surviving less than this fraction after the probe delay
            is treated as leakage rather than decay.

    Verdicts:
        LEAK_SUSPECTED -- a significant delay-0 edge that mostly vanishes once entry is
            delayed past the leak window, or a failed structural/static check.
        NO_EDGE -- nothing significant at any delay. Honest, and the common case.
        PASS -- an edge that survives the delay. Now go and validate it properly.
    """
    reasons: List[str] = []
    hits: List[LeakPatternHit] = []

    if source_paths:
        hits = [h for h in scan_source_for_leak_patterns(source_paths) if not h.advisory]
        for hit in hits:
            reasons.append(f"static scan: {hit.path}:{hit.line_no} {hit.reason.splitlines()[0]}")

    if alignment is not None and not alignment.is_causal:
        reasons.append(f"structural: {alignment}")

    decay = forward_return_decay(
        df, signal_col=signal_col, price_col=price_col,
        horizon_bars=horizon_bars,
        delays=tuple(sorted({0, 1, leak_probe_bars, leak_probe_bars * 2, leak_probe_bars * 4})),
    )

    base = decay.at(0)
    probe = decay.at(leak_probe_bars)

    if base is None or base.n < min_signals:
        n = 0 if base is None else base.n
        reasons.append(f"only {n} usable signals, need {min_signals} before the statistics mean anything")
        return GateResult(Verdict.INSUFFICIENT_DATA, reasons, decay, alignment, hits)

    # A failed static or structural check is decisive on its own.
    if hits or (alignment is not None and not alignment.is_causal):
        return GateResult(Verdict.LEAK_SUSPECTED, reasons, decay, alignment, hits)

    base_significant = math.isfinite(base.t_stat) and abs(base.t_stat) >= t_threshold
    probe_significant = probe is not None and math.isfinite(probe.t_stat) and abs(probe.t_stat) >= t_threshold

    if base_significant and base.mean_bps > 0 and probe is not None:
        survived = probe.mean_bps / base.mean_bps if base.mean_bps else 0.0
        if survived < decay_fraction:
            reasons.append(
                f"edge collapses with delay: {base.mean_bps:+.2f} bps (t={base.t_stat:+.2f}) at "
                f"delay 0 falls to {probe.mean_bps:+.2f} bps (t={probe.t_stat:+.2f}) after "
                f"{leak_probe_bars} bars -- only {survived:.0%} survives. That is the signature "
                f"of a feature reading a bar that had not closed."
            )
            return GateResult(Verdict.LEAK_SUSPECTED, reasons, decay, alignment, hits)

    if probe_significant and probe.mean_bps > 0:
        reasons.append(
            f"edge survives delay: {probe.mean_bps:+.2f} bps (t={probe.t_stat:+.2f}) at delay "
            f"{leak_probe_bars}. Causality is not the problem here -- validate it properly next."
        )
        return GateResult(Verdict.PASS, reasons, decay, alignment, hits)

    reasons.append(
        f"no significant edge at any delay (delay 0: {base.mean_bps:+.2f} bps, t={base.t_stat:+.2f}). "
        f"Nothing here to validate."
    )
    return GateResult(Verdict.NO_EDGE, reasons, decay, alignment, hits)
