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
| **Test files** | `test/controllers/directional_trading/test_optimizer.py`, `test/controllers/portfolio_management/test_optimization_report.py`, `test/scripts/test_optimize_strategies.py` |
| **Quick run command** | `pytest test/controllers/directional_trading/test_optimizer.py test/controllers/portfolio_management/test_optimization_report.py test/scripts/test_optimize_strategies.py -v` |
| **Full suite command** | `pytest test/controllers/ test/scripts/test_optimize_strategies.py -v --tb=short` |
| **Estimated runtime** | ~15 seconds |

---

## Sampling Rate

- **After every task commit:** Run relevant test file for the plan being executed
- **After every plan wave:** Run `pytest test/controllers/ test/scripts/test_optimize_strategies.py -v --tb=short`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 15 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 07-01-01 | 01 | 1 | WFO-01, WFO-02 | unit | `pytest test/controllers/directional_trading/test_optimizer.py -v` | ❌ W0 | ⬜ pending |
| 07-01-02 | 01 | 1 | WFO-03 | unit | `pytest test/controllers/directional_trading/test_optimizer.py::test_min_trade_count -v` | ❌ W0 | ⬜ pending |
| 07-01-03 | 01 | 1 | WFO-01, WFO-02, WFO-03 | integration | `pytest test/controllers/directional_trading/test_optimizer.py -v` | ❌ W0 | ⬜ pending |
| 07-02-01 | 02 | 2 | WFO-04 | unit | `pytest test/controllers/portfolio_management/test_optimization_report.py -v` | ❌ W0 | ⬜ pending |
| 07-02-02 | 02 | 2 | WFO-04 | integration | `pytest test/controllers/portfolio_management/test_optimization_report.py -v` | ❌ W0 | ⬜ pending |
| 07-03-01 | 03 | 2 | WFO-01 | unit | `pytest test/scripts/test_optimize_strategies.py -v` | ❌ W0 | ⬜ pending |
| 07-03-02 | 03 | 2 | WFO-01 | integration | `pytest test/scripts/test_optimize_strategies.py -v` | ❌ W0 | ⬜ pending |
| 07-03-03 | 03 | 2 | WFO-01 | unit | `pytest test/scripts/test_optimize_strategies.py -v` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `test/controllers/directional_trading/test_optimizer.py` — stubs for WFO-01, WFO-02, WFO-03
- [ ] `test/controllers/portfolio_management/test_optimization_report.py` — stubs for WFO-04
- [ ] `test/scripts/test_optimize_strategies.py` — stubs for WFO-01 script integration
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
