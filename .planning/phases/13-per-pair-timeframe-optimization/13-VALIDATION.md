---
phase: 13
slug: per-pair-timeframe-optimization
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-19
---

# Phase 13 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 7.4.0+ with pytest-asyncio 0.16.0+ |
| **Config file** | pyproject.toml |
| **Quick run command** | `pytest test/controllers/directional_trading/test_timeframe_optimizer.py -x -q` |
| **Full suite command** | `pytest test/controllers/directional_trading/ --cov=controllers.directional_trading -q` |
| **Estimated runtime** | ~15 seconds |

---

## Sampling Rate

- **After every task commit:** Run `pytest test/controllers/directional_trading/test_timeframe_optimizer.py -x -q`
- **After every plan wave:** Run `pytest test/controllers/directional_trading/ --cov=controllers.directional_trading -q`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 15 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 13-01-01 | 01 | 0 | TF-01,TF-02 | unit | `pytest test/controllers/directional_trading/test_timeframe_optimizer.py -x -q` | ❌ W0 | ⬜ pending |
| 13-01-02 | 01 | 1 | TF-01 | unit | `pytest test/controllers/directional_trading/test_timeframe_optimizer.py::test_iterates_all_timeframes -x` | ❌ W0 | ⬜ pending |
| 13-01-03 | 01 | 1 | TF-01 | unit | `pytest test/controllers/directional_trading/test_timeframe_optimizer.py::test_creates_config_variants -x` | ❌ W0 | ⬜ pending |
| 13-02-01 | 02 | 1 | TF-02 | unit | `pytest test/controllers/directional_trading/test_timeframe_optimizer.py::test_selects_by_sharpe -x` | ❌ W0 | ⬜ pending |
| 13-02-02 | 02 | 1 | TF-02 | unit | `pytest test/controllers/directional_trading/test_timeframe_optimizer.py::test_filters_by_wfe -x` | ❌ W0 | ⬜ pending |
| 13-02-03 | 02 | 1 | TF-03 | unit | `pytest test/controllers/directional_trading/test_timeframe_optimizer.py::test_btc_inclusion_criteria -x` | ❌ W0 | ⬜ pending |
| 13-02-04 | 02 | 1 | TF-03 | unit | `pytest test/controllers/directional_trading/test_timeframe_optimizer.py::test_btc_pf_gate -x` | ❌ W0 | ⬜ pending |
| 13-03-01 | 03 | 2 | TF-04 | unit | `pytest test/controllers/directional_trading/test_timeframe_optimizer.py::test_json_report_output -x` | ❌ W0 | ⬜ pending |
| 13-03-02 | 03 | 2 | TF-04 | unit | `pytest test/controllers/directional_trading/test_timeframe_optimizer.py::test_config_update -x` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `test/controllers/directional_trading/test_timeframe_optimizer.py` — test stubs for TF-01, TF-02, TF-03, TF-04
- [ ] Mock fixture for WalkForwardValidator results with configurable Sharpe/WFE/PF
- [ ] Existing `test/controllers/directional_trading/conftest.py` — verify shared fixtures exist or create

*Note: All tests marked ❌ W0 require Wave 0 to create test file before task execution.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Run full optimization on 6 pairs | TF-01, TF-04 | End-to-end takes ~30 min with real data | Run script, verify JSON output contains all pairs |
| Verify report readability | TF-04 | Human judgment on documentation quality | Open JSON, check all required fields present |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 15s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
