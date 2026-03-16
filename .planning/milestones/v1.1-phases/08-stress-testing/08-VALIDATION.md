---
phase: 08
slug: stress-testing
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-16
---

# Phase 08 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 7.x with pytest-asyncio |
| **Config file** | test/controllers/directional_trading/ |
| **Quick run command** | `pytest test/controllers/directional_trading/test_stress_tester.py -v` |
| **Full suite command** | `pytest test/controllers/directional_trading/ -v --tb=short` |
| **Estimated runtime** | ~30 seconds |

---

## Sampling Rate

- **After every task commit:** Run `pytest test/controllers/directional_trading/test_stress_tester.py -v`
- **After every plan wave:** Run `pytest test/controllers/directional_trading/ -v --tb=short`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 30 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 08-01-01 | 01 | 1 | STRESS-01 | unit | `pytest test/controllers/directional_trading/test_stress_tester.py::test_crash_simulation -v` | ❌ W0 | ⬜ pending |
| 08-01-02 | 01 | 1 | STRESS-02 | unit | `pytest test/controllers/directional_trading/test_stress_tester.py::test_volatility_scaling -v` | ❌ W0 | ⬜ pending |
| 08-02-01 | 02 | 1 | STRESS-03 | unit | `pytest test/controllers/directional_trading/test_monte_carlo.py::test_trade_shuffling -v` | ❌ W0 | ⬜ pending |
| 08-02-02 | 02 | 1 | STRESS-04 | unit | `pytest test/controllers/directional_trading/test_monte_carlo.py::test_confidence_intervals -v` | ❌ W0 | ⬜ pending |
| 08-03-01 | 03 | 2 | STRESS-04 | integration | `pytest test/controllers/directional_trading/test_stress_report.py -v` | ❌ W0 | ⬜ pending |
| 08-04-01 | 04 | 2 | STRESS-05 | unit | `pytest test/controllers/directional_trading/test_grid_breakout.py -v` | ❌ W0 | ⬜ pending |
| 08-05-01 | 05 | 3 | All | integration | `pytest test/scripts/test_stress_test_strategies.py -v` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `test/controllers/directional_trading/test_stress_tester.py` — stubs for STRESS-01, STRESS-02
- [ ] `test/controllers/directional_trading/test_monte_carlo.py` — stubs for STRESS-03, STRESS-04
- [ ] `test/controllers/directional_trading/test_stress_report.py` — stubs for confidence interval visualization
- [ ] `test/controllers/directional_trading/test_grid_breakout.py` — stubs for STRESS-05
- [ ] `test/scripts/test_stress_test_strategies.py` — integration test for user-facing script

*Existing infrastructure: pytest, pytest-asyncio already installed. Test fixtures available from Phase 6/7.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Shaded band visualization renders correctly | STRESS-04 | Visual verification | 1. Run stress test, 2. Open HTML report, 3. Verify shaded 5th-95th percentile band visible around median |
| HTML report loads in browser without external deps | STRESS-04 | Browser rendering | 1. Open generated stress_test_report.html in Chrome/Firefox, 2. Disconnect network, 3. Verify all charts render |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 30s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
