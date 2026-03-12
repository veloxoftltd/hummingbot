---
phase: 5
slug: strategy-diversification
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-12
---

# Phase 5 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 8.x + pytest-asyncio |
| **Config file** | pytest.ini (existing) |
| **Quick run command** | `pytest test/controllers/portfolio_management/ -x -v` |
| **Full suite command** | `pytest test/controllers/ -v --cov=controllers` |
| **Estimated runtime** | ~30 seconds |

---

## Sampling Rate

- **After every task commit:** Run `pytest test/controllers/portfolio_management/ -x -v`
- **After every plan wave:** Run `pytest test/controllers/ -v --cov=controllers`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 30 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 05-01-01 | 01 | 0 | STRAT-03 | unit | `pytest test/controllers/portfolio_management/test_grid_trading_v1.py::test_adx_activation -x` | ❌ W0 | ⬜ pending |
| 05-01-02 | 01 | 0 | STRAT-04 | unit | `pytest test/controllers/portfolio_management/test_funding_rate_v1.py::test_rate_threshold -x` | ❌ W0 | ⬜ pending |
| 05-01-03 | 01 | 0 | STRAT-05 | unit | `pytest test/controllers/portfolio_management/test_portfolio_manager.py::test_exclusive_strategy -x` | ❌ W0 | ⬜ pending |
| 05-02-01 | 02 | 1 | STRAT-03 | unit | `pytest test/controllers/portfolio_management/test_grid_trading_v1.py::test_atr_spacing -x` | ❌ W0 | ⬜ pending |
| 05-02-02 | 02 | 1 | STRAT-03 | unit | `pytest test/controllers/portfolio_management/test_grid_trading_v1.py::test_breakout_exit -x` | ❌ W0 | ⬜ pending |
| 05-03-01 | 03 | 2 | STRAT-04 | unit | `pytest test/controllers/portfolio_management/test_funding_rate_v1.py::test_entry_timing -x` | ❌ W0 | ⬜ pending |
| 05-03-02 | 03 | 2 | STRAT-04 | integration | `pytest test/controllers/portfolio_management/test_funding_rate_v1.py::test_hedge_integration -x` | ❌ W0 | ⬜ pending |
| 05-04-01 | 04 | 3 | STRAT-05 | unit | `pytest test/controllers/portfolio_management/test_portfolio_manager.py::test_clean_transition -x` | ❌ W0 | ⬜ pending |
| 05-04-02 | 04 | 3 | STRAT-05 | unit | `pytest test/controllers/portfolio_management/test_portfolio_manager.py::test_allocation_limits -x` | ❌ W0 | ⬜ pending |
| 05-04-03 | 04 | 3 | STRAT-05 | integration | `pytest test/controllers/portfolio_management/test_portfolio_backtest.py::test_combined_sharpe -x` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `test/controllers/portfolio_management/__init__.py` — test directory marker
- [ ] `test/controllers/portfolio_management/conftest.py` — shared fixtures (mock connectors, sample candles, FundingInfo mocks)
- [ ] `test/controllers/portfolio_management/test_grid_trading_v1.py` — covers STRAT-03 (ADX activation, ATR spacing, breakout exit)
- [ ] `test/controllers/portfolio_management/test_funding_rate_v1.py` — covers STRAT-04 (rate threshold, entry timing, hedge integration)
- [ ] `test/controllers/portfolio_management/test_portfolio_manager.py` — covers STRAT-05 (exclusive activation, clean transition, allocation limits)
- [ ] `test/controllers/portfolio_management/test_portfolio_backtest.py` — combined backtest Sharpe validation

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Live funding payment receipt | STRAT-04 | Requires real exchange settlement | Deploy on testnet, open position before funding, verify payment in wallet |
| Multi-day portfolio Sharpe | STRAT-05 | Needs real market conditions | Run full portfolio 48+ hours, calculate realized Sharpe |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 30s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
