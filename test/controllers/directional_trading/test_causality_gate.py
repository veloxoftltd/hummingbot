"""
Tests for the causality gate.

The gate exists because in August 2026 a strategy with -8.13 bps/trade of causal alpha passed
walk-forward, Monte Carlo, stress testing, shadow mode and a frozen-parameter out-of-sample run.
The decisive test here is ``TestGateVerdicts::test_leaked_signal_is_caught``: a signal that peeks
one bar ahead must come back LEAK_SUSPECTED, not PASS.
"""
import numpy as np
import pandas as pd
import pytest

from controllers.directional_trading.validation.causality import (
    AlignmentReport,
    Verdict,
    causal_merge_asof,
    check_htf_alignment,
    forward_return_decay,
    run_causality_gate,
    scan_source_for_leak_patterns,
)

HOUR = 3600
QUARTER = 900
START = 1704067200


# --------------------------------------------------------------------------- static scan

class TestStaticScan:
    def test_flags_backward_fill(self, tmp_path):
        f = tmp_path / "c.py"
        f.write_text("import pandas as pd\ndf['x'] = df['x'].ffill().bfill()\n")
        hits = scan_source_for_leak_patterns([f])
        assert [h.line_no for h in hits] == [2]
        assert "BACKWARD" in hits[0].reason.upper()

    def test_flags_negative_shift_and_centered_rolling(self, tmp_path):
        f = tmp_path / "c.py"
        f.write_text("a = s.shift(-1)\nb = s.rolling(5, center=True).mean()\n")
        codes = {h.line_no for h in scan_source_for_leak_patterns([f])}
        assert codes == {1, 2}

    def test_flags_resample_ffill(self, tmp_path):
        f = tmp_path / "c.py"
        f.write_text("df_1h = df_1h[['adx']].resample('15min').ffill()\n")
        hits = scan_source_for_leak_patterns([f])
        assert len(hits) == 1 and not hits[0].advisory

    def test_merge_asof_is_advisory_not_condemning(self, tmp_path):
        f = tmp_path / "c.py"
        f.write_text("df = pd.merge_asof(a, b, on='timestamp')\n")
        hits = scan_source_for_leak_patterns([f])
        assert all(h.advisory for h in hits)
        assert scan_source_for_leak_patterns([f], include_advisory=False) == []

    def test_causal_ok_marker_silences_a_reviewed_line(self, tmp_path):
        f = tmp_path / "c.py"
        f.write_text("df['x'] = df['x'].bfill()  # causal-ok: warmup rows are dropped below\n")
        assert scan_source_for_leak_patterns([f]) == []

    def test_comments_are_not_scanned(self, tmp_path):
        f = tmp_path / "c.py"
        f.write_text("# never call .bfill() here\n")
        assert scan_source_for_leak_patterns([f]) == []

    def test_scans_a_directory(self, tmp_path):
        (tmp_path / "a.py").write_text("x = s.shift(-2)\n")
        (tmp_path / "b.py").write_text("y = 1\n")
        assert len(scan_source_for_leak_patterns([tmp_path], include_advisory=False)) == 1

    def test_shift_freq_exonerates_a_resample(self, tmp_path):
        """Stamping each HTF bar at its close before upsampling is the correct idiom."""
        f = tmp_path / "c.py"
        f.write_text("df_4h = df_4h[['trend']].shift(freq='4h').resample('15min').ffill()\n")
        assert scan_source_for_leak_patterns([f], include_advisory=False) == []

        f.write_text("df_4h = df_4h[['trend']].resample('15min').ffill()\n")
        assert len(scan_source_for_leak_patterns([f], include_advisory=False)) == 1

    def test_the_shipped_controller_is_clean(self):
        """The real fix has to survive its own scan."""
        hits = scan_source_for_leak_patterns(
            ["controllers/directional_trading/ma_cross_mtf.py"], include_advisory=False
        )
        assert hits == [], "\n".join(str(h) for h in hits)

    def test_the_repository_has_no_confirmed_leaks(self):
        """
        Guard rail. If this fails, someone reintroduced a look-ahead pattern -- fix it or, if
        the line is genuinely safe, add a '# causal-ok: <why>' comment recording the review.
        """
        hits = scan_source_for_leak_patterns(
            ["controllers/", "scripts/", "hummingbot/strategy_v2/"], include_advisory=False
        )
        assert hits == [], "confirmed look-ahead patterns:\n" + "\n".join(str(h) for h in hits)


# --------------------------------------------------------------------- structural alignment

def _htf(n=12):
    return pd.DataFrame({
        "timestamp": [START + i * HOUR for i in range(n)],
        "ma": [100.0 + 10.0 * i for i in range(n)],
    })


def _ltf(n=48):
    return pd.DataFrame({"timestamp": [START + i * QUARTER for i in range(n)]})


class TestCausalMergeAsof:
    def test_value_appears_only_after_the_bar_closes(self):
        out = causal_merge_asof(_ltf(), _htf(), HOUR).set_index("timestamp")
        # Nothing has closed yet during the very first HTF bar.
        assert pd.isna(out.loc[START + 3 * QUARTER, "ma"])
        # The 00:00 bar (ma=100) closes at 01:00 and is held until the 01:00 bar closes.
        assert out.loc[START + HOUR, "ma"] == pytest.approx(100.0)
        assert out.loc[START + HOUR + 3 * QUARTER, "ma"] == pytest.approx(100.0)
        assert out.loc[START + 2 * HOUR, "ma"] == pytest.approx(110.0)

    def test_rejects_a_zero_offset(self):
        with pytest.raises(ValueError, match="look-ahead"):
            causal_merge_asof(_ltf(), _htf(), 0)

    def test_preserves_integer_key_dtype(self):
        out = causal_merge_asof(_ltf(), _htf(), HOUR)
        assert pd.api.types.is_integer_dtype(out["timestamp"])


class TestCheckHTFAlignment:
    def test_naive_join_is_reported_as_leaking(self):
        naive = pd.merge_asof(_ltf(), _htf(), on="timestamp", direction="backward")
        report = check_htf_alignment(naive, _ltf(), _htf(), HOUR, columns=["ma"])
        assert not report.is_causal
        assert report.leaking_rows > 0
        assert report.max_leak_seconds == pytest.approx(HOUR)
        assert "LEAKING" in str(report)

    def test_causal_join_passes(self):
        good = causal_merge_asof(_ltf(), _htf(), HOUR)
        report = check_htf_alignment(good, _ltf(), _htf(), HOUR, columns=["ma"])
        assert report.is_causal and report.leaking_rows == 0


# ------------------------------------------------------------------------ behavioural screen

def _random_walk(n, seed, sigma=0.002):
    rng = np.random.default_rng(seed)
    rets = rng.normal(0.0, sigma, n)
    return 100.0 * np.exp(np.cumsum(rets)), rets


def _leaked_frame(n=4000, seed=7):
    """A signal that peeks exactly one bar ahead -- the shape of the real defect."""
    close, rets = _random_walk(n, seed)
    sig = np.zeros(n)
    sig[:-1] = np.sign(rets[1:])          # bar i knows bar i+1's return
    return pd.DataFrame({"close": close, "signal": sig})


def _causal_edge_frame(n=6000, seed=11):
    """A real, purely-backward-looking edge: persistent drift detected from past returns."""
    rng = np.random.default_rng(seed)
    # Slowly switching drift regime, persistent enough to still be there several bars later.
    regime = np.repeat(rng.choice([-1.0, 1.0], size=n // 200 + 1), 200)[:n]
    rets = regime * 0.0016 + rng.normal(0.0, 0.002, n)
    close = 100.0 * np.exp(np.cumsum(rets))
    past_mean = pd.Series(rets).shift(1).rolling(30).mean().to_numpy()   # strictly past
    sig = np.nan_to_num(np.sign(past_mean))
    return pd.DataFrame({"close": close, "signal": sig})


def _noise_frame(n=5000, seed=3):
    close, _ = _random_walk(n, seed)
    rng = np.random.default_rng(seed + 1)
    return pd.DataFrame({"close": close, "signal": rng.choice([-1.0, 0.0, 1.0], size=n)})


class TestForwardReturnDecay:
    def test_leak_shows_a_cliff_between_delay_zero_and_one(self):
        report = forward_return_decay(_leaked_frame(), horizon_bars=1, delays=(0, 1, 2, 4))
        # Peeking one bar ahead captures the mean absolute bar move, here ~16 bps, with a
        # t-statistic no honest strategy produces.
        assert report.at(0).mean_bps > 10
        assert report.at(0).t_stat > 20
        assert abs(report.at(1).t_stat) < 3         # and it evaporates one bar later

    def test_real_edge_survives_a_delay(self):
        report = forward_return_decay(_causal_edge_frame(), horizon_bars=4, delays=(0, 1, 4))
        assert report.at(4).mean_bps > 0
        assert report.at(4).t_stat > 2

    def test_noise_is_flat(self):
        report = forward_return_decay(_noise_frame(), horizon_bars=1, delays=(0, 1, 4))
        assert all(abs(p.t_stat) < 3 for p in report.points)

    def test_missing_columns_raise(self):
        with pytest.raises(KeyError):
            forward_return_decay(pd.DataFrame({"close": [1.0, 2.0]}), signal_col="nope")

    def test_report_is_readable(self):
        text = str(forward_return_decay(_noise_frame(), delays=(0, 1)))
        assert "delay" in text and "bps" in text


# ---------------------------------------------------------------------------- the verdicts

class TestGateVerdicts:
    def test_leaked_signal_is_caught(self):
        """The test this whole module exists for."""
        result = run_causality_gate(_leaked_frame(), leak_probe_bars=1, horizon_bars=1)
        assert result.verdict is Verdict.LEAK_SUSPECTED
        assert not result.passed
        assert any("collapses with delay" in r for r in result.reasons)

    def test_real_edge_passes(self):
        result = run_causality_gate(_causal_edge_frame(), leak_probe_bars=4, horizon_bars=4)
        assert result.verdict is Verdict.PASS

    def test_no_edge_is_distinguished_from_leakage(self):
        result = run_causality_gate(_noise_frame(), leak_probe_bars=4, horizon_bars=1)
        assert result.verdict is Verdict.NO_EDGE
        assert any("no significant edge" in r for r in result.reasons)

    def test_too_few_signals_is_not_a_pass(self):
        df = _noise_frame(n=200)
        df.loc[df.index[:190], "signal"] = 0.0
        result = run_causality_gate(df, leak_probe_bars=4, min_signals=100)
        assert result.verdict is Verdict.INSUFFICIENT_DATA

    def test_failed_structural_check_is_decisive(self):
        bad = AlignmentReport(leaking_rows=42, total_rows=100, max_leak_seconds=HOUR, columns_checked=["ma"])
        result = run_causality_gate(_causal_edge_frame(), leak_probe_bars=4, horizon_bars=4, alignment=bad)
        assert result.verdict is Verdict.LEAK_SUSPECTED

    def test_failed_static_scan_is_decisive(self, tmp_path):
        f = tmp_path / "leaky.py"
        f.write_text("df['x'] = df['x'].bfill()\n")
        result = run_causality_gate(
            _causal_edge_frame(), leak_probe_bars=4, horizon_bars=4, source_paths=[f]
        )
        assert result.verdict is Verdict.LEAK_SUSPECTED

    def test_result_renders(self):
        text = str(run_causality_gate(_leaked_frame(), leak_probe_bars=1))
        assert "CAUSALITY GATE: LEAK_SUSPECTED" in text
