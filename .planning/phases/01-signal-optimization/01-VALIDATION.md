---
phase: 1
slug: signal-optimization
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-11
---

# Phase 1 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 7.x + pytest-asyncio |
| **Config file** | test/hummingbot/strategy_v2/ |
| **Quick run command** | `pytest test/hummingbot/strategy_v2/controllers/ -v --tb=short` |
| **Full suite command** | `pytest test/ -v --tb=short -x` |
| **Estimated runtime** | ~120 seconds |

---

## Sampling Rate

- **After every task commit:** Run `pytest test/hummingbot/strategy_v2/controllers/ -v --tb=short`
- **After every plan wave:** Run `pytest test/ -v --tb=short -x`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 120 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 01-01-01 | 01 | 1 | SIG-01 | unit | `pytest test/hummingbot/strategy_v2/controllers/test_signal_confluence.py -v` | ❌ W0 | ⬜ pending |
| 01-01-02 | 01 | 1 | SIG-04 | unit | `pytest test/hummingbot/strategy_v2/controllers/test_signal_confluence.py -v` | ❌ W0 | ⬜ pending |
| 01-02-01 | 02 | 1 | SIG-02 | unit | `pytest test/hummingbot/strategy_v2/controllers/test_multi_tf_filter.py -v` | ❌ W0 | ⬜ pending |
| 01-03-01 | 03 | 2 | STRAT-01, STRAT-02 | integration | `pytest test/hummingbot/strategy_v2/controllers/test_regime_flex_v1_enhanced.py -v` | ❌ W0 | ⬜ pending |
| 01-04-01 | 04 | 2 | SIG-03 | backtest | `pytest test/hummingbot/strategy_v2/backtesting/test_backtest_validation.py -v` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `test/hummingbot/strategy_v2/controllers/test_signal_confluence.py` — stubs for SIG-01, SIG-04
- [ ] `test/hummingbot/strategy_v2/controllers/test_multi_tf_filter.py` — stubs for SIG-02
- [ ] `test/hummingbot/strategy_v2/controllers/test_regime_flex_v1_enhanced.py` — stubs for STRAT-01, STRAT-02
- [ ] `test/hummingbot/strategy_v2/backtesting/test_backtest_validation.py` — stubs for SIG-03

*Existing infrastructure (pytest, pytest-asyncio) covers framework needs.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Trade frequency >10/week | SIG-04 | Requires extended backtest period | Run backtest for 30 days, verify trade count |
| Real-time signal generation | All | Live market conditions | Deploy to testnet, observe logs for 24h |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 120s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
