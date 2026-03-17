---
phase: 10
slug: shadow-mode-infrastructure
status: draft
nyquist_compliant: true
wave_0_complete: true
created: 2026-03-16
---

# Phase 10 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 7.x with pytest-asyncio |
| **Config file** | `test/` directory (mirrors source structure) |
| **Quick run command** | `pytest test/hummingbot/model/test_shadow_signal.py test/controllers/portfolio_management/test_slippage_model.py test/controllers/portfolio_management/test_shadow_mode_orchestrator.py test/hummingbot/client/command/test_shadow_command.py -v` |
| **Full suite command** | `pytest test/hummingbot/model/test_shadow_signal.py test/controllers/portfolio_management/ test/hummingbot/client/command/test_shadow_command.py -v` |
| **Estimated runtime** | ~20 seconds |

---

## Sampling Rate

- **After every task commit:** Run the task's `<automated>` verify command
- **After every plan wave:** Run full suite command
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 30 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 10-01-01 | 01 | 1 | SHADOW-02 | unit | `pytest test/hummingbot/model/test_shadow_signal.py -x -v` | TDD | ⬜ pending |
| 10-01-02 | 01 | 1 | SHADOW-02 | unit | `pytest test/controllers/portfolio_management/test_slippage_model.py -x -v` | TDD | ⬜ pending |
| 10-02-01 | 02 | 2 | SHADOW-01, SHADOW-02 | unit | `pytest test/controllers/portfolio_management/test_portfolio_manager.py::test_deployment_mode_config test/controllers/portfolio_management/test_portfolio_manager.py::test_format_status_shadow_mode -x -v` | TDD | ⬜ pending |
| 10-02-02 | 02 | 2 | SHADOW-01, SHADOW-02 | unit | `pytest test/controllers/portfolio_management/test_shadow_mode_orchestrator.py::TestShadowSignalRecorder -x -v` | TDD | ⬜ pending |
| 10-02-03 | 02 | 2 | SHADOW-01, SHADOW-02 | unit | `pytest test/controllers/portfolio_management/test_shadow_mode_orchestrator.py::TestShadowModeOrchestrator -x -v` | TDD | ⬜ pending |
| 10-03-01 | 03 | 2 | SHADOW-01 | unit | `pytest test/hummingbot/client/command/test_shadow_command.py -x -v` | TDD | ⬜ pending |
| 10-03-02 | 03 | 2 | SHADOW-01 | integration | `python -c "from hummingbot.client.hummingbot_application import HummingbotApplication; print('ShadowCommand mixin integrated' if hasattr(HummingbotApplication, 'shadow_status') else 'FAILED')"` | N/A | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

Existing infrastructure covers all phase requirements. All tasks use TDD (test-first approach) — test files are created as part of each task's implementation, not as a separate Wave 0 step.

Test files created during execution:
- `test/hummingbot/model/test_shadow_signal.py` — Created in Task 10-01-01
- `test/controllers/portfolio_management/test_slippage_model.py` — Created in Task 10-01-02
- `test/controllers/portfolio_management/test_shadow_mode_orchestrator.py` — Created in Tasks 10-02-02 and 10-02-03
- `test/hummingbot/client/command/test_shadow_command.py` — Created in Task 10-03-01

*Note: test_portfolio_manager.py already exists; Task 10-02-01 extends it with new tests.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Visual `[SHADOW MODE]` indicator in format_status | SHADOW-01 | UI verification | Run strategy in shadow mode, check status output |
| `shadow status` CLI command output | SHADOW-01 | CLI interaction | Execute `shadow status` command, verify output format |

*Note: These are verified via checkpoint:human-verify after automated tests pass.*

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify commands
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] TDD approach: test files created with each task
- [x] No watch-mode flags
- [x] Feedback latency < 30s
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** ready for execution
