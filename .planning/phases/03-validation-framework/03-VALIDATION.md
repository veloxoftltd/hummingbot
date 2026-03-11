---
phase: 3
slug: validation-framework
status: ready
nyquist_compliant: true
wave_0_complete: true
created: 2026-03-11
---

# Phase 3 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 7.x |
| **Config file** | pyproject.toml |
| **Quick run command** | `pytest test/controllers/directional_trading/ -v --tb=short` |
| **Full suite command** | `pytest test/controllers/directional_trading/ -v --tb=short --cov=controllers/directional_trading` |
| **Estimated runtime** | ~30 seconds |

---

## Sampling Rate

- **After every task commit:** Run `pytest test/controllers/directional_trading/ -v --tb=short`
- **After every plan wave:** Run `pytest test/controllers/directional_trading/ -v --tb=short --cov=controllers/directional_trading`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 30 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 03-00-01 | 00 | 0 | VAL-01 | stub | `pytest test/controllers/directional_trading/test_walk_forward.py -v` | W0 target | pending |
| 03-00-02 | 00 | 0 | VAL-02 | stub | `pytest test/controllers/directional_trading/test_walk_forward.py -v` | W0 target | pending |
| 03-00-03 | 00 | 0 | VAL-03 | stub | `pytest test/controllers/directional_trading/test_sensitivity.py -v` | W0 target | pending |
| 03-01-01 | 01 | 1 | VAL-01 | unit | `pytest test/controllers/directional_trading/test_walk_forward.py -v` | depends W0 | pending |
| 03-02-01 | 02 | 1 | VAL-02 | integration | `pytest test/controllers/directional_trading/test_walk_forward.py::test_oos_degradation -v` | depends W0 | pending |
| 03-03-01 | 03 | 2 | VAL-03 | unit | `pytest test/controllers/directional_trading/test_sensitivity.py -v` | depends W0 | pending |
| 03-04-01 | 04 | 3 | VAL-01,VAL-02,VAL-03 | integration | `python scripts/validate_regime_flex_v1.py --dry-run` | impl phase | pending |

*Status: pending | green | red | flaky*

---

## Wave 0 Requirements

- [x] `test/controllers/directional_trading/test_walk_forward.py` — stubs for VAL-01, VAL-02 (Plan 03-00)
- [x] `test/controllers/directional_trading/test_sensitivity.py` — stubs for VAL-03 (Plan 03-00)
- [x] `test/controllers/directional_trading/conftest.py` — already exists (shared fixtures)

*Wave 0 creates test stubs with pytest.skip() markers for TDD RED phase.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Visual heatmap inspection | VAL-03 | Visual quality assessment | Open generated PNG, verify parameter gradients are visible |
| Report markdown formatting | VAL-01,VAL-02,VAL-03 | Layout/readability check | Open VALIDATION-REPORT.md in markdown viewer |

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify or Wave 0 dependencies
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] Wave 0 covers all MISSING references (Plan 03-00 creates test stubs)
- [x] No watch-mode flags
- [x] Feedback latency < 30s
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** complete

---

*Wave 0 (Plan 03-00) creates test stub files. Waves 1-2 implement against those stubs using TDD GREEN pattern.*
