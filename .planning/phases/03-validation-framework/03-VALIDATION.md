---
phase: 3
slug: validation-framework
status: draft
nyquist_compliant: false
wave_0_complete: false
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
| 03-00-01 | 00 | 0 | VAL-01 | stub | `pytest test/controllers/directional_trading/test_walk_forward.py -v` | ❌ W0 | ⬜ pending |
| 03-00-02 | 00 | 0 | VAL-02 | stub | `pytest test/controllers/directional_trading/test_walk_forward.py -v` | ❌ W0 | ⬜ pending |
| 03-00-03 | 00 | 0 | VAL-03 | stub | `pytest test/controllers/directional_trading/test_sensitivity.py -v` | ❌ W0 | ⬜ pending |
| 03-01-01 | 01 | 1 | VAL-01 | unit | `pytest test/controllers/directional_trading/test_walk_forward.py -v` | ❌ W0 | ⬜ pending |
| 03-02-01 | 02 | 1 | VAL-02 | integration | `pytest test/controllers/directional_trading/test_walk_forward.py::test_oos_degradation -v` | ❌ W0 | ⬜ pending |
| 03-03-01 | 03 | 2 | VAL-03 | unit | `pytest test/controllers/directional_trading/test_sensitivity.py -v` | ❌ W0 | ⬜ pending |
| 03-04-01 | 04 | 3 | VAL-01,VAL-02,VAL-03 | integration | `python scripts/validate_regime_flex_v1.py --dry-run` | ❌ impl | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `test/controllers/directional_trading/test_walk_forward.py` — stubs for VAL-01, VAL-02
- [ ] `test/controllers/directional_trading/test_sensitivity.py` — stubs for VAL-03
- [ ] `test/controllers/directional_trading/conftest.py` — already exists (shared fixtures)

*Existing pytest infrastructure covers framework needs.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Visual heatmap inspection | VAL-03 | Visual quality assessment | Open generated PNG, verify parameter gradients are visible |
| Report markdown formatting | VAL-01,VAL-02,VAL-03 | Layout/readability check | Open VALIDATION-REPORT.md in markdown viewer |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 30s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
