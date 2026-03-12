---
phase: 02
slug: risk-management
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-11
---

# Phase 02 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest + pytest-asyncio |
| **Config file** | pyproject.toml (`[tool.pytest.ini_options]`) |
| **Quick run command** | `pytest test/controllers/directional_trading/ -x -q` |
| **Full suite command** | `make test` |
| **Estimated runtime** | ~30 seconds (quick), ~5 minutes (full) |

---

## Sampling Rate

- **After every task commit:** Run `pytest test/controllers/directional_trading/ -x -q`
- **After every plan wave:** Run `make test`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 30 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 02-00-01 | 00 | 0 | RISK-01 | unit | `pytest test/controllers/directional_trading/test_atr_barriers.py -x` | ❌ W0 | ⬜ pending |
| 02-00-02 | 00 | 0 | RISK-03 | unit | `pytest test/controllers/directional_trading/test_kelly_sizer.py -x` | ❌ W0 | ⬜ pending |
| 02-00-03 | 00 | 0 | RISK-04 | unit | `pytest test/controllers/directional_trading/test_drawdown_monitor.py -x` | ❌ W0 | ⬜ pending |
| 02-00-04 | 00 | 0 | RISK-06 | unit | `pytest test/controllers/directional_trading/test_risk_dashboard.py -x` | ❌ W0 | ⬜ pending |
| 02-01-01 | 01 | 1 | RISK-01 | unit | `pytest test/controllers/directional_trading/test_atr_barriers.py::test_stop_loss_calculation -x` | ❌ W0 | ⬜ pending |
| 02-01-02 | 01 | 1 | RISK-02 | unit | `pytest test/controllers/directional_trading/test_atr_barriers.py::test_risk_reward_ratio -x` | ❌ W0 | ⬜ pending |
| 02-01-03 | 01 | 1 | RISK-05 | unit | `pytest test/controllers/directional_trading/test_atr_barriers.py::test_trailing_activation -x` | ❌ W0 | ⬜ pending |
| 02-02-01 | 02 | 2 | RISK-03 | unit | `pytest test/controllers/directional_trading/test_kelly_sizer.py::test_half_kelly -x` | ❌ W0 | ⬜ pending |
| 02-02-02 | 02 | 2 | RISK-03 | unit | `pytest test/controllers/directional_trading/test_kelly_sizer.py::test_multiplier_stacking -x` | ❌ W0 | ⬜ pending |
| 02-03-01 | 03 | 3 | RISK-04 | unit | `pytest test/controllers/directional_trading/test_drawdown_monitor.py::test_state_transitions -x` | ❌ W0 | ⬜ pending |
| 02-03-02 | 03 | 3 | RISK-04 | unit | `pytest test/controllers/directional_trading/test_drawdown_monitor.py::test_halt_threshold -x` | ❌ W0 | ⬜ pending |
| 02-04-01 | 04 | 4 | RISK-06 | unit | `pytest test/controllers/directional_trading/test_risk_dashboard.py::test_format_status -x` | ❌ W0 | ⬜ pending |
| 02-04-02 | 04 | 4 | RISK-06 | unit | `pytest test/controllers/directional_trading/test_risk_dashboard.py::test_health_indicators -x` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `test/controllers/directional_trading/test_atr_barriers.py` — stubs for RISK-01, RISK-02, RISK-05
- [ ] `test/controllers/directional_trading/test_kelly_sizer.py` — stubs for RISK-03
- [ ] `test/controllers/directional_trading/test_drawdown_monitor.py` — stubs for RISK-04
- [ ] `test/controllers/directional_trading/test_risk_dashboard.py` — stubs for RISK-06

*Existing pytest infrastructure in place; no framework install needed.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Dashboard visual appearance | RISK-06 | Color rendering varies by terminal | Run `status --live` and verify green/yellow/red indicators display correctly |
| SQLite persistence across restart | RISK-04 | Requires process lifecycle | 1) Run bot, observe peak equity 2) Stop bot 3) Restart bot 4) Verify peak equity persisted |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 30s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
