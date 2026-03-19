---
phase: 13
slug: per-pair-timeframe-optimization
status: draft
nyquist_compliant: true
wave_0_complete: true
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

## Wave 0 Implementation

Plan 13-01 Task 1 creates test scaffolds before implementation (TDD-style).

- [x] Plan structure places test scaffold creation as first task
- [x] Task 13-01-01 creates `test/controllers/directional_trading/test_timeframe_optimizer.py` with test stubs
- [x] Test file created before implementation tasks (13-01-02, 13-01-03, etc.)

**Note:** Wave numbers in plan frontmatter (`wave: 1`, `wave: 2`) indicate plan execution order across the phase. Within Plan 01, Task 1 handles Wave 0 (test scaffolding) requirements before implementation proceeds.

---

## Per-Task Verification Map

| Task ID | Plan | Requirement | Test Type | Automated Command | Status |
|---------|------|-------------|-----------|-------------------|--------|
| 13-01-01 | 01 | TF-01,TF-02 | scaffold | `python -c "import ast; ast.parse(open('test/controllers/directional_trading/test_timeframe_optimizer.py').read())"` | pending |
| 13-01-02 | 01 | TF-01 | unit | `pytest test/controllers/directional_trading/test_timeframe_optimizer.py::TestTimeframeOptimizerIteration -x` | pending |
| 13-01-03 | 01 | TF-01 | unit | `pytest test/controllers/directional_trading/test_timeframe_optimizer.py -x -q` | pending |
| 13-01-04 | 01 | TF-01,TF-02,TF-03 | unit | `pytest test/controllers/directional_trading/test_timeframe_optimizer.py -v --tb=short` | pending |
| 13-02-01 | 02 | TF-04 | unit | `pytest test/controllers/directional_trading/test_timeframe_optimizer.py::TestReportGeneration -x` | pending |
| 13-02-02 | 02 | TF-04 | unit | `pytest test/controllers/directional_trading/test_timeframe_optimizer.py::TestConfigUpdate -x` | pending |
| 13-02-03 | 02 | TF-01,TF-04 | syntax | `python -c "import ast; ast.parse(open('scripts/run_timeframe_optimization.py').read())"` | pending |
| 13-02-04 | 02 | TF-04 | unit | `pytest test/controllers/directional_trading/test_timeframe_optimizer.py::TestReportGeneration -v --tb=short` | pending |

*Status: pending | green | red | flaky*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Run full optimization on 6 pairs | TF-01, TF-04 | End-to-end takes ~30 min with real data | Run script, verify JSON output contains all pairs |
| Verify report readability | TF-04 | Human judgment on documentation quality | Open JSON, check all required fields present |

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify commands
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] Wave 0 handled by Plan 01 Task 1 (test scaffold creation)
- [x] No watch-mode flags
- [x] Feedback latency < 15s
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** ready for execution
