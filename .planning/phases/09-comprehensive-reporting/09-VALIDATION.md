---
phase: 9
slug: comprehensive-reporting
status: draft
nyquist_compliant: true
wave_0_complete: false
created: 2026-03-16
---

# Phase 9 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 7.x + pytest-asyncio |
| **Config file** | pytest.ini |
| **Quick run command** | `pytest test/controllers/portfolio_management/test_tearsheet_report.py -x` |
| **Full suite command** | `pytest test/controllers/portfolio_management/ -v` |
| **Estimated runtime** | ~10 seconds |

---

## Wave Structure

| Wave | Plans | Description |
|------|-------|-------------|
| 0 | 09-00 | Test stubs creation (Nyquist compliance) |
| 1 | 09-01, 09-02 | Core tearsheet + export system |
| 2 | 09-03, 09-04 | Regime analysis + index generation |

---

## Sampling Rate

- **After every task commit:** Run `pytest test/controllers/portfolio_management/test_tearsheet_report.py -x`
- **After every plan wave:** Run `pytest test/controllers/portfolio_management/ -v`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 10 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 09-00-01 | 00 | 0 | REPORT-01 | scaffold | `pytest test/controllers/portfolio_management/test_tearsheet_report.py --collect-only` | creates file | pending |
| 09-00-02 | 00 | 0 | REPORT-04 | scaffold | `pytest test/controllers/portfolio_management/test_report_exporter.py --collect-only` | creates file | pending |
| 09-00-03 | 00 | 0 | REPORT-04 | scaffold | `pytest test/controllers/portfolio_management/test_report_index.py --collect-only` | creates file | pending |
| 09-01-01 | 01 | 1 | REPORT-01 | config | `grep "quantstats" setup.py` | N/A | pending |
| 09-01-02 | 01 | 1 | REPORT-01,02 | unit | `pytest test/controllers/portfolio_management/test_tearsheet_report.py -x` | from W0 | pending |
| 09-02-01 | 02 | 1 | REPORT-04 | unit | `pytest test/controllers/portfolio_management/test_report_exporter.py -x` | from W0 | pending |
| 09-02-02 | 02 | 1 | REPORT-04 | integration | `python -c "from controllers.portfolio_management.comparison_report import get_comparison_metrics"` | N/A | pending |
| 09-03-01 | 03 | 2 | REPORT-03 | unit | `pytest test/controllers/portfolio_management/test_tearsheet_report.py::TestCalculateRegimeMetrics -x` | from W0 | pending |
| 09-03-02 | 03 | 2 | REPORT-03 | unit | `pytest test/controllers/portfolio_management/test_tearsheet_report.py::TestBuildRegimeEquityChart -x` | from W0 | pending |
| 09-03-03 | 03 | 2 | REPORT-03 | integration | `pytest test/controllers/portfolio_management/test_tearsheet_report.py -x` | from W0 | pending |
| 09-04-01 | 04 | 2 | REPORT-04 | unit | `pytest test/controllers/portfolio_management/test_report_index.py -x` | from W0 | pending |
| 09-04-02 | 04 | 2 | REPORT-04 | unit | `pytest test/controllers/portfolio_management/test_report_index.py::TestAddRelatedReportsSection -x` | from W0 | pending |
| 09-04-03 | 04 | 2 | REPORT-04 | integration | `python -c "from controllers.portfolio_management.report_exporter import export_report_triad"` | N/A | pending |

*Status: pending | green | red | flaky*

---

## Wave 0 Requirements

Wave 0 (Plan 09-00) creates test stubs to satisfy Nyquist Rule BEFORE Wave 1 TDD execution:

- [ ] `test/controllers/portfolio_management/test_tearsheet_report.py` — stubs for REPORT-01, REPORT-02, REPORT-03
- [ ] `test/controllers/portfolio_management/test_report_exporter.py` — stubs for REPORT-04
- [ ] `test/controllers/portfolio_management/test_report_index.py` — stubs for index generation

Wave 1 plans (09-01, 09-02) depend on Wave 0 completion.
Wave 2 plans (09-03, 09-04) depend on Wave 0 and their respective Wave 1 plans.

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| HTML tearsheet renders correctly | REPORT-01 | Visual inspection needed | Open generated HTML in browser, verify charts/tables render |
| Dark theme styling consistent | REPORT-02 | CSS visual verification | Compare with existing reports, verify color scheme matches |

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify or Wave 0 dependencies
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] Wave 0 covers all MISSING test file references
- [x] No watch-mode flags
- [x] Feedback latency < 10s
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** pending (awaiting Wave 0 execution)
