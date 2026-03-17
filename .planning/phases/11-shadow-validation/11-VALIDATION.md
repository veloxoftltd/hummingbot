---
phase: 11
slug: shadow-validation
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-17
---

# Phase 11 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 7.x |
| **Config file** | pyproject.toml (existing) |
| **Quick run command** | `pytest test/controllers/portfolio_management/test_shadow_pnl_calculator.py -v` |
| **Full suite command** | `pytest test/controllers/portfolio_management/test_shadow*.py test/hummingbot/model/test_shadow*.py -v` |
| **Estimated runtime** | ~15 seconds |

---

## Sampling Rate

- **After every task commit:** Run `pytest test/controllers/portfolio_management/test_shadow_pnl_calculator.py -v`
- **After every plan wave:** Run `pytest test/controllers/portfolio_management/test_shadow*.py test/hummingbot/model/test_shadow*.py -v`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 15 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 11-01-01 | 01 | 1 | SHADOW-03 | unit | `pytest test/controllers/portfolio_management/test_shadow_pnl_calculator.py::test_triple_barrier_exit -v` | ❌ W0 | ⬜ pending |
| 11-01-02 | 01 | 1 | SHADOW-03 | unit | `pytest test/controllers/portfolio_management/test_shadow_pnl_calculator.py::test_fill_probability_weighting -v` | ❌ W0 | ⬜ pending |
| 11-01-03 | 01 | 1 | SHADOW-03 | unit | `pytest test/controllers/portfolio_management/test_shadow_pnl_calculator.py::test_transaction_costs -v` | ❌ W0 | ⬜ pending |
| 11-01-04 | 01 | 1 | SHADOW-03 | unit | `pytest test/controllers/portfolio_management/test_shadow_pnl_calculator.py::test_funding_rates -v` | ❌ W0 | ⬜ pending |
| 11-02-01 | 02 | 1 | TEST-01 | integration | `pytest test/controllers/portfolio_management/test_shadow_validation_runner.py::test_daily_checkpoint -v` | ❌ W0 | ⬜ pending |
| 11-02-02 | 02 | 1 | TEST-01 | integration | `pytest test/controllers/portfolio_management/test_shadow_validation_runner.py::test_alert_generation -v` | ❌ W0 | ⬜ pending |
| 11-02-03 | 02 | 1 | TEST-01 | integration | `pytest test/controllers/portfolio_management/test_shadow_validation_runner.py::test_minimum_trade_threshold -v` | ❌ W0 | ⬜ pending |
| 11-03-01 | 03 | 2 | TEST-02 | unit | `pytest test/controllers/portfolio_management/test_shadow_validation_report.py::test_quantstats_metrics -v` | ❌ W0 | ⬜ pending |
| 11-03-02 | 03 | 2 | TEST-02 | unit | `pytest test/controllers/portfolio_management/test_shadow_validation_report.py::test_threshold_comparison -v` | ❌ W0 | ⬜ pending |
| 11-03-03 | 03 | 2 | TEST-02 | unit | `pytest test/controllers/portfolio_management/test_shadow_validation_report.py::test_validation_result_json -v` | ❌ W0 | ⬜ pending |
| 11-03-04 | 03 | 2 | TEST-02 | unit | `pytest test/controllers/portfolio_management/test_shadow_validation_report.py::test_backtest_comparison -v` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `test/controllers/portfolio_management/test_shadow_pnl_calculator.py` — P&L calculation tests for SHADOW-03
- [ ] `test/controllers/portfolio_management/test_shadow_validation_runner.py` — Validation run tests for TEST-01
- [ ] `test/controllers/portfolio_management/test_shadow_validation_report.py` — Report generation tests for TEST-02
- [ ] `test/controllers/portfolio_management/conftest.py` — Shared fixtures for shadow validation tests (extend existing)

*Existing test infrastructure covers framework requirements.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| 2-week testnet operation | TEST-01 | Time-bound real-world operation | Deploy to testnet, monitor daily checkpoints for 14 days |
| Real Binance funding rates | SHADOW-03 | External API dependency | Verify funding rates match Binance dashboard during live run |

*Most behaviors have automated verification via mocked data.*

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 15s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
