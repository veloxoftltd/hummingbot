---
phase: 5
slug: strategy-diversification
status: planned
nyquist_compliant: true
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
| 05-00-01 | 00 | 0 | ALL | setup | `pytest test/controllers/portfolio_management/ --collect-only` | ❌ creates | ⬜ pending |
| 05-00-02 | 00 | 0 | ALL | setup | `pytest test/controllers/portfolio_management/ -v` | ❌ creates | ⬜ pending |
| 05-01-01 | 01 | 1 | STRAT-03 | unit | `pytest test/controllers/portfolio_management/test_grid_trading_v1.py -v -x` | W0 | ⬜ pending |
| 05-01-02 | 01 | 1 | STRAT-03 | unit | `pytest test/controllers/portfolio_management/test_grid_trading_v1.py -v --tb=short` | W0 | ⬜ pending |
| 05-02-01 | 02 | 1 | STRAT-04 | unit | `pytest test/controllers/portfolio_management/test_funding_rate_v1.py -v -x` | W0 | ⬜ pending |
| 05-02-02 | 02 | 1 | STRAT-04 | unit | `pytest test/controllers/portfolio_management/test_funding_rate_v1.py -v --tb=short` | W0 | ⬜ pending |
| 05-03-01 | 03 | 2 | STRAT-05 | unit | `pytest test/controllers/portfolio_management/test_portfolio_manager.py -v -x` | W0 | ⬜ pending |
| 05-03-02 | 03 | 2 | STRAT-05 | unit | `pytest test/controllers/portfolio_management/test_portfolio_manager.py -v --tb=short` | W0 | ⬜ pending |
| 05-04-01 | 04 | 3 | STRAT-05 | unit | `pytest test/controllers/portfolio_management/test_portfolio_backtest.py::test_combined_sharpe -v -x` | W0 | ⬜ pending |
| 05-04-02 | 04 | 3 | STRAT-05 | unit | `pytest test/controllers/portfolio_management/test_portfolio_backtest.py -v --tb=short` | W0 | ⬜ pending |
| 05-04-03 | 04 | 3 | STRAT-05 | checkpoint | Manual verification of all Phase 5 components | N/A | ⬜ pending |

*Status: ⬜ pending . ✅ green . ❌ red . ⚠️ flaky*

---

## Wave 0 Requirements

Plan 05-00 creates all test infrastructure:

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

- [x] All tasks have `<automated>` verify or Wave 0 dependencies
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] Wave 0 covers all MISSING references (05-00 creates test stubs)
- [x] No watch-mode flags
- [x] Feedback latency < 30s
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** Ready for execution

---

## Plan-to-Requirement Coverage

| Plan | Requirements | Verification |
|------|--------------|--------------|
| 05-00 | STRAT-03, STRAT-04, STRAT-05 | Test stubs for all |
| 05-01 | STRAT-03 | Grid trading tests pass |
| 05-02 | STRAT-04 | Funding rate tests pass |
| 05-03 | STRAT-05 | Portfolio manager tests pass |
| 05-04 | STRAT-05 | Backtest Sharpe + checkpoint |

All requirements (STRAT-03, STRAT-04, STRAT-05) have automated test coverage.
