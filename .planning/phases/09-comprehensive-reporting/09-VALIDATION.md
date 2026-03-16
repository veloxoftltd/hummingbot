---
phase: 9
slug: comprehensive-reporting
status: draft
nyquist_compliant: false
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

## Sampling Rate

- **After every task commit:** Run `pytest test/controllers/portfolio_management/test_tearsheet_report.py -x`
- **After every plan wave:** Run `pytest test/controllers/portfolio_management/ -v`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 10 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 09-01-01 | 01 | 0 | REPORT-01 | unit | `pytest test/controllers/portfolio_management/test_tearsheet_report.py -x` | ❌ W0 | ⬜ pending |
| 09-01-02 | 01 | 0 | REPORT-04 | unit | `pytest test/controllers/portfolio_management/test_report_exporter.py -x` | ❌ W0 | ⬜ pending |
| 09-02-01 | 02 | 1 | REPORT-01 | unit | `pytest test/controllers/portfolio_management/test_tearsheet_report.py::test_tearsheet_html_generated -x` | ❌ W0 | ⬜ pending |
| 09-02-02 | 02 | 1 | REPORT-02 | unit | `pytest test/controllers/portfolio_management/test_tearsheet_report.py::test_contains_70_metrics -x` | ❌ W0 | ⬜ pending |
| 09-03-01 | 03 | 2 | REPORT-03 | unit | `pytest test/controllers/portfolio_management/test_tearsheet_report.py::test_regime_breakdown -x` | ❌ W0 | ⬜ pending |
| 09-04-01 | 04 | 2 | REPORT-04 | unit | `pytest test/controllers/portfolio_management/test_report_exporter.py -x` | ❌ W0 | ⬜ pending |
| 09-04-02 | 04 | 2 | REPORT-04 | unit | `pytest test/controllers/portfolio_management/test_report_index.py -x` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `test/controllers/portfolio_management/test_tearsheet_report.py` — stubs for REPORT-01, REPORT-02, REPORT-03
- [ ] `test/controllers/portfolio_management/test_report_exporter.py` — stubs for REPORT-04
- [ ] `test/controllers/portfolio_management/test_report_index.py` — stubs for index generation
- [ ] Add `quantstats>=0.0.81` to setup.py install_requires

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| HTML tearsheet renders correctly | REPORT-01 | Visual inspection needed | Open generated HTML in browser, verify charts/tables render |
| Dark theme styling consistent | REPORT-02 | CSS visual verification | Compare with existing reports, verify color scheme matches |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 10s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
