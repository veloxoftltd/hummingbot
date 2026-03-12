---
phase: 4
slug: live-deployment
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-12
---

# Phase 4 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 7.x + pytest-asyncio |
| **Config file** | pyproject.toml ([tool.pytest.ini_options]) |
| **Quick run command** | `pytest test/controllers/directional_trading/ -x -v --tb=short` |
| **Full suite command** | `make test` |
| **Estimated runtime** | ~45 seconds |

---

## Sampling Rate

- **After every task commit:** Run `pytest test/controllers/directional_trading/ -x -v --tb=short`
- **After every plan wave:** Run `make test`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 45 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 04-00-01 | 00 | 0 | EXEC-01 | unit | `pytest test/controllers/directional_trading/test_limit_maker_entry.py -x` | ❌ W0 | ⬜ pending |
| 04-00-02 | 00 | 0 | EXEC-02 | unit | `pytest test/controllers/directional_trading/test_slippage_tracking.py -x` | ❌ W0 | ⬜ pending |
| 04-00-03 | 00 | 0 | EXEC-03 | unit | `pytest test/hummingbot/core/utils/test_exponential_backoff.py -x` | ❌ W0 | ⬜ pending |
| 04-01-xx | 01 | 1 | EXEC-02 | unit | `pytest test/controllers/directional_trading/test_slippage_tracking.py -x` | ❌ W0 | ⬜ pending |
| 04-02-xx | 02 | 1 | EXEC-01 | unit | `pytest test/controllers/directional_trading/test_limit_maker_entry.py -x` | ❌ W0 | ⬜ pending |
| 04-03-xx | 03 | 1 | EXEC-03 | unit | `pytest test/hummingbot/core/utils/test_exponential_backoff.py -x` | ❌ W0 | ⬜ pending |
| 04-04-xx | 04 | 2 | VAL-04 | manual | N/A - operational test | N/A | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `test/controllers/directional_trading/test_limit_maker_entry.py` — stubs for EXEC-01
- [ ] `test/controllers/directional_trading/test_slippage_tracking.py` — stubs for EXEC-02
- [ ] `test/hummingbot/core/utils/test_exponential_backoff.py` — stubs for EXEC-03

*Existing pytest infrastructure with coverage. Wave 0 creates test stubs for new Phase 4 behaviors.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Testnet 2-week operation | VAL-04 | Requires real time passage | Deploy bots, monitor daily for 2 weeks, verify 50+ trades |
| Live slippage <0.1% | EXEC-02 | Requires real market conditions | Check daily summary logs for slippage alerts |
| DNS resilience | EXEC-03 | Requires network conditions | Simulate DNS outage, verify recovery |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 45s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
