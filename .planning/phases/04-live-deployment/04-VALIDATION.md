---
phase: 4
slug: live-deployment
status: planned
nyquist_compliant: true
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
| 04-00-01 | 00 | 0 | EXEC-01 | unit | `pytest test/controllers/directional_trading/test_limit_maker_entry.py --collect-only` | W0 creates | pending |
| 04-00-02 | 00 | 0 | EXEC-02 | unit | `pytest test/controllers/directional_trading/test_slippage_tracking.py --collect-only` | W0 creates | pending |
| 04-00-03 | 00 | 0 | EXEC-03 | unit | `pytest test/hummingbot/core/utils/test_exponential_backoff.py --collect-only` | W0 creates | pending |
| 04-01-01 | 01 | 1 | EXEC-02 | unit | `python -c "from hummingbot.model.order import Order; assert hasattr(Order, 'expected_price')"` | N/A | pending |
| 04-01-02 | 01 | 1 | EXEC-02 | unit | `grep "expected_price=Decimal" hummingbot/connector/markets_recorder.py` | N/A | pending |
| 04-01-03 | 01 | 1 | EXEC-02 | unit | `python -c "from controllers.directional_trading.slippage_tracker import calculate_slippage"` | N/A | pending |
| 04-02-01 | 02 | 1 | EXEC-01 | unit | `python -c "from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1ControllerConfig; c = RegimeFlexV1ControllerConfig(connector_name='t', trading_pair='T-U'); assert c.entry_order_type == 'LIMIT_MAKER'"` | N/A | pending |
| 04-02-02 | 02 | 1 | EXEC-01 | grep | `grep "Entry Order Type" controllers/directional_trading/regime_flex_v1.py` | N/A | pending |
| 04-03-01 | 03 | 1 | EXEC-03 | unit | `python -c "from hummingbot.core.utils.async_retry import async_retry_with_backoff"` | N/A | pending |
| 04-03-02 | 03 | 1 | EXEC-03 | grep | `grep -A2 'dns:' docker-compose.yml` | N/A | pending |
| 04-04-01 | 04 | 2 | VAL-04 | script | `python scripts/testnet_runner.py --dry-run` | N/A | pending |
| 04-04-02 | 04 | 2 | VAL-04 | script | `python scripts/daily_summary.py --help` | N/A | pending |
| 04-04-03 | 04 | 2 | VAL-04 | checkpoint | Human verification of deployment readiness | N/A | pending |

*Status: pending · green · red · flaky*

---

## Wave 0 Requirements

Plan 04-00 creates TDD test stubs for:

- [x] `test/controllers/directional_trading/test_limit_maker_entry.py` — 9 stubs for EXEC-01
- [x] `test/controllers/directional_trading/test_slippage_tracking.py` — 10 stubs for EXEC-02
- [x] `test/hummingbot/core/utils/test_exponential_backoff.py` — 9 stubs for EXEC-03

*Total: 28 test stubs covering all Phase 4 execution requirements.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Testnet 2-week operation | VAL-04 | Requires real time passage | Deploy bots, monitor daily for 2 weeks, verify 50+ trades |
| Live slippage <0.1% | EXEC-02 | Requires real market conditions | Check daily summary logs for slippage alerts |
| DNS resilience | EXEC-03 | Requires network conditions | Simulate DNS outage, verify recovery |

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify or Wave 0 dependencies
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] Wave 0 covers all MISSING references
- [x] No watch-mode flags
- [x] Feedback latency < 45s
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** Ready for execution
