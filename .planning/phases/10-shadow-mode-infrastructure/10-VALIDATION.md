---
phase: 10
slug: shadow-mode-infrastructure
status: draft
nyquist_compliant: false
wave_0_complete: false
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
| **Quick run command** | `pytest test/hummingbot/strategy_v2/controllers/directional_trading/test_shadow_mode.py -v` |
| **Full suite command** | `pytest test/hummingbot/strategy_v2/controllers/directional_trading/ -v` |
| **Estimated runtime** | ~15 seconds |

---

## Sampling Rate

- **After every task commit:** Run `pytest test/hummingbot/strategy_v2/controllers/directional_trading/test_shadow_mode.py -v`
- **After every plan wave:** Run `pytest test/hummingbot/strategy_v2/controllers/directional_trading/ -v`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 30 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 10-01-01 | 01 | 1 | SHADOW-01 | unit | `pytest test/hummingbot/strategy_v2/controllers/directional_trading/test_shadow_mode.py::TestShadowModeOrchestrator -v` | ❌ W0 | ⬜ pending |
| 10-01-02 | 01 | 1 | SHADOW-02 | unit | `pytest test/hummingbot/strategy_v2/controllers/directional_trading/test_shadow_mode.py::TestShadowSignalLogging -v` | ❌ W0 | ⬜ pending |
| 10-02-01 | 02 | 1 | SHADOW-01 | integration | `pytest test/hummingbot/strategy_v2/controllers/directional_trading/test_shadow_mode.py::TestShadowModeIntegration -v` | ❌ W0 | ⬜ pending |
| 10-02-02 | 02 | 1 | SHADOW-02 | unit | `pytest test/hummingbot/strategy_v2/controllers/directional_trading/test_shadow_mode.py::TestSlippageModel -v` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `test/hummingbot/strategy_v2/controllers/directional_trading/test_shadow_mode.py` — stubs for SHADOW-01, SHADOW-02
- [ ] Test fixtures for ShadowModeOrchestrator, mock ExecutorOrchestrator
- [ ] Test fixtures for SQLite in-memory database with shadow_signals table

*If none: "Existing infrastructure covers all phase requirements."*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Visual `[SHADOW MODE]` indicator in format_status | SHADOW-01 | UI verification | Run strategy in shadow mode, check status output |
| `shadow status` CLI command output | SHADOW-01 | CLI interaction | Execute `shadow status` command, verify output format |

*If none: "All phase behaviors have automated verification."*

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 30s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
