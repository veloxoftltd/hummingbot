---
phase: 6
slug: core-comparison
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-13
---

# Phase 6 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 7.x + pytest-asyncio |
| **Config file** | pytest.ini (existing) |
| **Quick run command** | `pytest test/hummingbot/strategy_v2/backtesting/ -x --tb=short` |
| **Full suite command** | `make test` |
| **Estimated runtime** | ~45 seconds |

---

## Sampling Rate

- **After every task commit:** Run `pytest test/hummingbot/strategy_v2/backtesting/ -x --tb=short`
- **After every plan wave:** Run `make test`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 45 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 06-01-01 | 01 | 0 | COMP-05 | unit | `pytest test/hummingbot/strategy_v2/backtesting/test_data_cache.py -x` | ❌ W0 | ⬜ pending |
| 06-01-02 | 01 | 0 | COMP-01 | unit | `pytest test/hummingbot/strategy_v2/backtesting/test_grid_executor_simulator.py -x` | ❌ W0 | ⬜ pending |
| 06-01-03 | 01 | 0 | COMP-02 | unit | `pytest test/hummingbot/strategy_v2/backtesting/test_equity_chart.py -x` | ❌ W0 | ⬜ pending |
| 06-01-04 | 01 | 0 | COMP-03,COMP-04 | integration | `pytest test/hummingbot/strategy_v2/backtesting/test_strategy_comparison.py -x` | ❌ W0 | ⬜ pending |
| 06-02-01 | 02 | 1 | COMP-05 | unit | `pytest test/hummingbot/strategy_v2/backtesting/test_data_cache.py -x` | ❌ W0 | ⬜ pending |
| 06-03-01 | 03 | 1 | COMP-01 | unit | `pytest test/hummingbot/strategy_v2/backtesting/test_grid_executor_simulator.py -x` | ❌ W0 | ⬜ pending |
| 06-04-01 | 04 | 2 | COMP-02,COMP-04 | unit | `pytest test/hummingbot/strategy_v2/backtesting/test_equity_chart.py -x` | ❌ W0 | ⬜ pending |
| 06-05-01 | 05 | 3 | COMP-03 | integration | `pytest test/hummingbot/strategy_v2/backtesting/test_strategy_comparison.py -x` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `test/hummingbot/strategy_v2/backtesting/test_data_cache.py` — Parquet caching stubs for COMP-05
- [ ] `test/hummingbot/strategy_v2/backtesting/test_grid_executor_simulator.py` — Grid simulation stubs for COMP-01
- [ ] `test/hummingbot/strategy_v2/backtesting/test_equity_chart.py` — Visualization stubs for COMP-02, COMP-04
- [ ] `test/hummingbot/strategy_v2/backtesting/test_strategy_comparison.py` — Comparison stubs for COMP-03
- [ ] `test/hummingbot/strategy_v2/backtesting/conftest.py` — Shared fixtures (sample OHLCV data, mock strategies)

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| HTML report opens in browser | COMP-02 | Visual verification | Open generated HTML file, check equity curve renders, zoom/pan works |
| Report shareable as standalone HTML | COMP-02 | File portability | Copy HTML to different machine, open without internet, verify rendering |
| Regime color bands visually correct | COMP-04 | Visual verification | Check green bands during trending (ADX>=25), gray during ranging |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 45s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
