# Project Retrospective

*A living document updated after each milestone. Lessons feed forward into future planning.*

## Milestone: v1.2 — Testnet Validation & Live Deployment

**Shipped:** 2026-03-17
**Phases:** 3 | **Plans:** 8 | **Duration:** 1 day

### What Was Built
- Shadow mode infrastructure with ShadowSignal ORM model and ShadowModeOrchestrator
- Volatility-adaptive slippage model (0.05%/0.1%/0.2% by tier) and fill probability calculations
- Shadow P&L Calculator with triple-barrier exit simulation and funding rate integration
- 2-week validation framework with ValidationResult PASS/FAIL gate and HTML reports
- Environment-based credential loading for testnet/mainnet swapping
- PreDeploymentChecker with 5 validation gates
- PersistentDrawdownMonitor with halt state persistence and CLI resume command

### What Worked
- Environment variables for credentials kept secrets out of config files
- Atomic file writes with temp-file-then-rename pattern prevented corruption
- 5-check deployment gate caught configuration errors before live trading
- Existing DrawdownMonitor extended cleanly with persistence wrapper
- CLI mixin pattern from shadow_command.py worked well for trading_state_command

### What Was Inefficient
- Some test files reached ~200 lines — could benefit from test class extraction
- Checkpoint verification step required manual test run (could be automated in CI)

### Patterns Established
- Environment variable naming: `BINANCE_{TESTNET,MAINNET}_{KEY,SECRET}`
- Atomic JSON writes: write to .tmp, rename over original
- Pre-deployment check pattern: collect errors → return result object → format for display
- Persistence wrapper pattern: wrap existing class, add load/save on state transitions
- CLI mixin pattern: separate command file, import into HummingbotApplication

### Key Lessons
1. **Environment variables for credentials** — safer than config files, easier to swap
2. **Multiple validation gates** — catch errors at different levels (config, state, network)
3. **Persistence wrappers** — non-invasive way to add persistence to existing classes
4. **Atomic file operations** — critical for state that must survive crashes

### Cost Observations
- Model mix: 100% sonnet for execution
- Sessions: Single focused session
- Notable: 8 plans in ~6 hours — fast due to clear requirements and existing patterns

---

## Milestone: v1.1 — Comprehensive Backtesting

**Shipped:** 2026-03-16
**Phases:** 4 | **Plans:** 16 | **Duration:** 4 days

### What Was Built
- Complete backtesting pipeline for all v1.0 strategies (directional, grid, funding rate)
- Walk-forward optimization with Optuna TPE and overfitting prevention (WFE >50%, 100+ trades)
- Monte Carlo simulation engine with 1000+ scenarios and 95% confidence intervals
- Stress testing for crash (30%) and volatility (2x/0.5x) scenarios
- Quantstats tearsheet integration with 70+ metrics and regime-aware analysis
- Multi-format export (HTML, Markdown, JSON) with auto-indexed reports

### What Worked
- TDD workflow with Wave 0 test stubs enabled smooth GREEN phase execution
- Atomic commits per task created clear audit trail
- Optuna's ask/tell interface solved async validation compatibility elegantly
- Plotly for interactive HTML reports (confidence bands, equity curves) worked well
- ADX 25 threshold for regime classification remained consistent across all phases

### What Was Inefficient
- quantstats package not pre-installed in conda environment (had to pip install mid-plan)
- Phase 9 modules work via Python API but no CLI script created (convenience gap)
- Pre-commit hooks occasionally restored old file versions during commit attempts

### Patterns Established
- Parquet caching pattern: `data/backtests/{connector}/{pair}/{interval}.parquet`
- NormalizedBacktestResult dataclass for cross-strategy comparison
- WFE threshold pattern: reject parameters where OOS/IS < 0.5
- Confidence band polygon: x = timestamps + reversed, y = p95 + reversed(p5)
- periods_per_year=365 for crypto (24/7 trading)

### Key Lessons
1. Wave 0 test stubs reduce TDD friction significantly — continue this pattern
2. Lazy imports in scripts prevent heavy module loading at startup
3. SQLite storage for Optuna studies enables resumable optimization
4. Fresh engine instances per stress scenario avoid cache pollution

### Cost Observations
- Model mix: 100% sonnet for execution
- Sessions: Multiple short sessions over 4 days
- Notable: Average 5.3 min/plan — faster than v1.0 average

---

## Milestone: v1.0 — Profitable Trading Bots

**Shipped:** 2026-03-12
**Phases:** 5 | **Plans:** 27 | **Duration:** 2 days

### What Was Built
- Multi-indicator confluence (RSI+MACD+BB) with multi-timeframe confirmation
- ATR-based risk barriers and Kelly Criterion position sizing
- Walk-forward validation framework with parameter sensitivity testing
- GridTradingV1 and FundingRateV1 controllers with PortfolioManager coordination
- Testnet deployment on Binance Perpetuals (5 symbols)

### What Worked
- 2-of-3 indicator confluence balanced signal quality vs frequency
- Half Kelly position sizing reduced volatility without sacrificing returns
- ADX regime detection cleanly separated trending vs ranging markets
- LIMIT_MAKER orders achieved fee reduction (0.02% vs 0.04%)

### What Was Inefficient
- Initial parameter tuning required multiple iterations
- DNS connectivity issues in Docker required backoff mitigation

### Patterns Established
- 2-of-3 indicator consensus for signal generation
- Binary drawdown halt state machine (20% halt, 10% resume)
- Multi-timeframe confirmation (5m entry + 1h + 4h trend)

### Key Lessons
1. Simple state machines (binary halt) are easier to reason about than gradual scaling
2. Ranging markets better handled by dedicated strategy (grid) than mean-reversion signals
3. Maker orders significantly reduce trading costs on Binance

### Cost Observations
- Model mix: 100% sonnet for execution
- Sessions: Intensive 2-day sprint
- Notable: 27 plans completed in ~6.75 hours

---

## Cross-Milestone Trends

### Process Evolution

| Milestone | Duration | Phases | Plans | Key Change |
|-----------|----------|--------|-------|------------|
| v1.0 | 2 days | 5 | 27 | Initial development sprint |
| v1.1 | 4 days | 4 | 16 | Wave 0 test stubs, atomic commits |
| v1.2 | 1 day | 3 | 8 | Environment-based credentials, deployment gates |

### Cumulative Quality

| Milestone | Tests | Key Additions |
|-----------|-------|---------------|
| v1.0 | ~50 | Trading system core |
| v1.1 | ~120+ | Backtesting pipeline |
| v1.2 | ~195+ | Shadow mode, deployment safety |

### Top Lessons (Verified Across Milestones)

1. **TDD with test stubs first** — Wave 0 pattern reduces friction and ensures coverage
2. **Atomic commits per task** — Creates clear audit trail and easy rollback
3. **ADX 25 threshold** — Consistent regime classification across all components
4. **Simple state machines** — Binary decisions easier to reason about than gradual transitions
5. **Environment variables for secrets** — Safer than config files, easier to swap environments
6. **Multiple validation gates** — Catch errors at config, state, and network levels
