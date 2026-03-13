---
phase: 7
slug: walk-forward-optimization
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-13
---

# Phase 7 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 7.x + pytest-asyncio |
| **Config file** | `test/hummingbot/strategy_v2/backtesting/test_walk_forward_optimizer.py` |
| **Quick run command** | `pytest test/hummingbot/strategy_v2/backtesting/test_walk_forward_optimizer.py -v` |
| **Full suite command** | `pytest test/hummingbot/strategy_v2/backtesting/ -v --tb=short` |
| **Estimated runtime** | ~15 seconds |

---

## Sampling Rate

- **After every task commit:** Run `pytest test/hummingbot/strategy_v2/backtesting/test_walk_forward_optimizer.py -v`
- **After every plan wave:** Run `pytest test/hummingbot/strategy_v2/backtesting/ -v --tb=short`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 15 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 07-01-01 | 01 | 1 | WFO-01 | unit | `pytest test/..._optimizer.py::test_data_split_70_15_15 -v` | ❌ W0 | ⬜ pending |
| 07-01-02 | 01 | 1 | WFO-02 | unit | `pytest test/..._optimizer.py::test_wfe_rejection_below_50 -v` | ❌ W0 | ⬜ pending |
| 07-02-01 | 02 | 2 | WFO-03 | unit | `pytest test/..._optimizer.py::test_min_trade_count_validation -v` | ❌ W0 | ⬜ pending |
| 07-02-02 | 02 | 2 | WFO-04 | integration | `pytest test/..._optimizer.py::test_is_oos_comparison_report -v` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `test/hummingbot/strategy_v2/backtesting/test_walk_forward_optimizer.py` — stubs for WFO-01, WFO-02, WFO-03, WFO-04
- [ ] Shared fixtures for mock backtest results with trade counts and profit factors

*If none: "Existing infrastructure covers all phase requirements."*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| HTML report visual quality | WFO-04 | Visual inspection | 1. Run optimizer, 2. Open generated HTML, 3. Verify IS vs OOS charts render correctly |

*If none: "All phase behaviors have automated verification."*

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 15s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
