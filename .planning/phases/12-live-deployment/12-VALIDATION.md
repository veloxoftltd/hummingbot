---
phase: 12
slug: live-deployment
status: ready
nyquist_compliant: true
wave_0_complete: true
created: 2026-03-17
---

# Phase 12 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 7.x |
| **Config file** | pyproject.toml |
| **Quick run command** | `python -m py_compile controllers/portfolio_management/{file}.py` |
| **Full suite command** | `pytest test/controllers/portfolio_management/test_*.py test/hummingbot/client/command/test_trading_state_command.py -v` |
| **Estimated runtime** | ~15 seconds |

---

## Sampling Rate

- **After every task commit:** Run `python -m py_compile {modified_files}`
- **After every plan wave:** Run `pytest test/controllers/portfolio_management/test_*.py -v`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 15 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | TDD | Status |
|---------|------|------|-------------|-----------|-------------------|-----|--------|
| 12-01-01 | 01 | 1 | DEPLOY-01 | unit | `pytest test/controllers/portfolio_management/test_trading_state.py -v` | yes | pending |
| 12-01-02 | 01 | 1 | DEPLOY-02 | unit | `pytest test/controllers/portfolio_management/test_deployment_checker.py -v` | yes | pending |
| 12-01-03 | 01 | 1 | DEPLOY-03 | unit | `pytest test/controllers/portfolio_management/test_persistent_drawdown_monitor.py -v` | yes | pending |
| 12-02-01 | 02 | 2 | DEPLOY-03 | unit | `pytest test/hummingbot/client/command/test_trading_state_command.py -v` | yes | pending |
| 12-02-02 | 02 | 2 | DEPLOY-01 | unit | `pytest test/controllers/portfolio_management/test_portfolio_manager.py -v` | yes | pending |
| 12-02-03 | 02 | 2 | ALL | human | Manual verification of deployment flow | n/a | pending |

*Status: pending / green / red / flaky*

---

## TDD Task Compliance

All code-producing tasks use `type="tdd"` which means:
- Tests are written FIRST (RED phase)
- Implementation follows to pass tests (GREEN phase)
- No separate Wave 0 required - tests created inline with implementation

**Wave 0 not required** - TDD tasks create their own test files.

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Live mainnet credential swap | DEPLOY-01 | Requires actual mainnet API keys | 1. Export MAINNET_API_KEY/SECRET 2. Set deployment_mode=live 3. Verify connector connects to mainnet |
| Kill switch halts live trading | DEPLOY-03 | Safety-critical, must verify on paper trade first | 1. Run in paper mode 2. Trigger 20% drawdown 3. Verify halt persists across restart |

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify (TDD tasks create tests inline)
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] TDD tasks create tests during RED phase (no Wave 0 needed)
- [x] No watch-mode flags
- [x] Feedback latency < 15s
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** ready
