---
phase: 12
slug: live-deployment
status: draft
nyquist_compliant: false
wave_0_complete: false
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
| **Full suite command** | `pytest test/controllers/portfolio_management/test_deployment_*.py -v` |
| **Estimated runtime** | ~15 seconds |

---

## Sampling Rate

- **After every task commit:** Run `python -m py_compile {modified_files}`
- **After every plan wave:** Run `pytest test/controllers/portfolio_management/test_deployment_*.py -v`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 15 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 12-01-01 | 01 | 1 | DEPLOY-01 | unit | `pytest test/controllers/portfolio_management/test_deployment_mode.py -v` | ❌ W0 | ⬜ pending |
| 12-01-02 | 01 | 1 | DEPLOY-01 | unit | `pytest test/controllers/portfolio_management/test_deployment_mode.py -v` | ❌ W0 | ⬜ pending |
| 12-02-01 | 02 | 1 | DEPLOY-02 | unit | `pytest test/controllers/portfolio_management/test_pre_deployment_checker.py -v` | ❌ W0 | ⬜ pending |
| 12-02-02 | 02 | 1 | DEPLOY-02 | unit | `pytest test/controllers/portfolio_management/test_pre_deployment_checker.py -v` | ❌ W0 | ⬜ pending |
| 12-03-01 | 03 | 1 | DEPLOY-03 | unit | `pytest test/controllers/portfolio_management/test_persistent_halt.py -v` | ❌ W0 | ⬜ pending |
| 12-03-02 | 03 | 1 | DEPLOY-03 | integration | `pytest test/controllers/portfolio_management/test_persistent_halt.py::test_cli_resume -v` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `test/controllers/portfolio_management/test_deployment_mode.py` — stubs for DEPLOY-01
- [ ] `test/controllers/portfolio_management/test_pre_deployment_checker.py` — stubs for DEPLOY-02
- [ ] `test/controllers/portfolio_management/test_persistent_halt.py` — stubs for DEPLOY-03

*Existing pytest infrastructure covers framework needs.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Live mainnet credential swap | DEPLOY-01 | Requires actual mainnet API keys | 1. Export MAINNET_API_KEY/SECRET 2. Set deployment_mode=live 3. Verify connector connects to mainnet |
| Kill switch halts live trading | DEPLOY-03 | Safety-critical, must verify on paper trade first | 1. Run in paper mode 2. Trigger 20% drawdown 3. Verify halt persists across restart |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 15s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
