# Phase 5: Strategy Diversification - Research

**Researched:** 2026-03-12
**Domain:** Multi-strategy portfolio management, grid trading, funding rate arbitrage
**Confidence:** HIGH

## Summary

Phase 5 extends the existing RegimeFlexV1 directional trading system with two additional strategies: grid trading for ranging markets and funding rate arbitrage for market-neutral income. The key challenge is portfolio-level coordination - ensuring only one strategy runs per symbol at a time, clean position transitions, and allocation management.

The Hummingbot V2 framework provides all necessary infrastructure: `GridExecutor` is complete and production-ready, `v2_funding_rate_arb.py` demonstrates funding rate capture, and `v2_with_controllers.py` shows multi-controller orchestration patterns. The phase requires building a new `PortfolioManager` component to coordinate strategy selection based on ADX regime detection.

**Primary recommendation:** Build a PortfolioManager controller that wraps strategy selection logic, reusing existing GridExecutor and extending the funding rate pattern for single-exchange spot-perpetual arbitrage on Binance.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- Activation trigger: ADX < 25 (same threshold as RegimeFlexV1 ranging detection)
- Grid spacing: ATR-based dynamic spacing (tighter grids in low-vol, wider in high-vol)
- Grid levels: 3-5 levels per side (conservative, fits $1k per bot capital)
- Breakout handling: Close all positions + switch to directional strategy when ADX rises above 25
- Use existing GridExecutor from V2 framework
- Exchange scope: Single exchange (Binance) - spot-perpetual arbitrage
- Minimum rate threshold: 0.01% per 8h (~0.03% daily) to enter position
- Position management: Enter ~1h before funding settlement, exit shortly after (minimize directional exposure)
- Hedging: Yes, use spot hedge for delta-neutral arbitrage
- Reference implementation: v2_funding_rate_arb.py exists as starting point
- Concurrency model: Exclusive per symbol - each symbol runs ONE strategy at a time
- Transition behavior: Close existing positions before switching to new strategy (clean slate)
- Architecture: New portfolio manager component for central coordination
- Check frequency: Every 4 hours (aligns with trend timeframe, balances responsiveness vs stability)
- Allocation method: Fixed percentage per strategy type
- Position limits: Per-symbol limits (e.g., max $500 per symbol regardless of strategy)
- Drawdown management: Aggregate 20% halt (existing Phase 2 behavior), resume at 10% recovery

### Claude's Discretion
- Optimal allocation percentages based on regime distribution research
- Grid order types (LIMIT vs LIMIT_MAKER for fee optimization)
- Funding rate position sizing within allocation limits
- Cooldown periods between strategy switches
- Portfolio manager internal architecture

### Deferred Ideas (OUT OF SCOPE)
None - discussion stayed within phase scope

</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| STRAT-03 | Grid trading controller for ranging markets (ADX < 25) | GridExecutor is production-ready; need GridTradingController wrapper with ADX integration |
| STRAT-04 | Funding rate arbitrage for market-neutral income | v2_funding_rate_arb.py pattern; adapt for single-exchange spot-perpetual |
| STRAT-05 | Multi-strategy portfolio with allocation rules | PortfolioManager pattern from v2_with_controllers.py; per-symbol strategy selection |

</phase_requirements>

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| GridExecutor | V2 Framework | Execute grid orders with levels | Complete, tested, handles all edge cases |
| PositionExecutor | V2 Framework | Execute directional/funding positions | Battle-tested for funding rate arbitrage |
| DirectionalTradingControllerBase | V2 Framework | Base for strategy controllers | Provides signal/action pattern |
| MarketMakingControllerBase | V2 Framework | Alternative for grid-style controllers | Provides spread/level management |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pandas_ta | 0.3.14b | ADX calculation for regime detection | Regime-based strategy selection |
| pydantic v2 | 2.x | Config validation with Field() | Controller configuration |
| asyncio | stdlib | Async coordination | Strategy transitions, funding timing |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| New GridController | Extend MarketMakingControllerBase | MM base has spread management but grid needs price-range approach - build custom |
| PositionExecutor for funding | GridExecutor | PositionExecutor better for single entry/exit, grid is overkill |
| Multi-exchange funding arb | Single-exchange spot-perp | User decision: single exchange reduces complexity and transfer delays |

**Installation:**
No new dependencies required - all components exist in Hummingbot V2 framework.

## Architecture Patterns

### Recommended Project Structure
```
controllers/
├── portfolio_management/
│   ├── __init__.py
│   ├── portfolio_manager.py        # Main coordinator
│   ├── strategy_selector.py        # Regime-to-strategy mapping
│   └── allocation_config.py        # Per-strategy allocation rules
├── directional_trading/
│   ├── regime_flex_v1.py           # Existing (Phase 1-4)
│   ├── grid_trading_v1.py          # NEW: Grid for ranging
│   └── funding_rate_v1.py          # NEW: Funding rate arbitrage
└── risk_utils/                     # Existing (Phase 2)
```

### Pattern 1: Portfolio Manager as Meta-Controller
**What:** PortfolioManager is a controller that doesn't trade directly but coordinates child strategy controllers
**When to use:** Multi-strategy systems requiring central decision-making
**Example:**
```python
# Source: Adapted from v2_with_controllers.py pattern
class PortfolioManagerController(ControllerBase):
    def __init__(self, config: PortfolioManagerConfig, *args, **kwargs):
        super().__init__(config, *args, **kwargs)
        self.active_strategies: Dict[str, str] = {}  # symbol -> strategy_id
        self.strategy_registry = {
            "directional": RegimeFlexV1Controller,
            "grid": GridTradingV1Controller,
            "funding": FundingRateV1Controller,
        }

    async def update_processed_data(self):
        """Check regime every 4 hours, propose strategy switches."""
        for symbol in self.config.symbols:
            current_regime = await self._detect_regime(symbol)
            current_strategy = self.active_strategies.get(symbol)
            proposed_strategy = self._select_strategy(current_regime)

            if proposed_strategy != current_strategy:
                self.processed_data[f"{symbol}_switch"] = {
                    "from": current_strategy,
                    "to": proposed_strategy,
                    "regime": current_regime,
                }
```

### Pattern 2: Exclusive Strategy Activation
**What:** Only one strategy per symbol runs at a time; transitions require position closure
**When to use:** Per user decision - clean slate transitions
**Example:**
```python
# Source: Based on user decision "Close existing positions before switching"
def determine_executor_actions(self) -> List[ExecutorAction]:
    actions = []
    for symbol, switch_info in self.processed_data.items():
        if "_switch" in symbol:
            symbol_key = symbol.replace("_switch", "")
            # Stop current strategy executors first
            current_executors = self.filter_executors(
                executors=self.executors_info,
                filter_func=lambda x: x.trading_pair == symbol_key and x.is_active
            )
            for executor in current_executors:
                actions.append(StopExecutorAction(
                    controller_id=self.config.id,
                    executor_id=executor.id
                ))
            # Note: Create new strategy only AFTER positions closed
            # This is handled in next tick when executors_info shows no active
    return actions
```

### Pattern 3: ATR-Based Dynamic Grid Spacing
**What:** Grid levels use ATR to determine spacing - tighter in low vol, wider in high vol
**When to use:** Grid trading controller (per user decision)
**Example:**
```python
# Source: Based on ATR barrier calculation from Phase 2 risk_utils
def calculate_grid_params(self, df: pd.DataFrame, config: GridTradingConfig) -> Dict:
    """Calculate dynamic grid parameters based on ATR."""
    atr = df["ATR_14"].iloc[-1]
    mid_price = df["close"].iloc[-1]

    # Spacing: 0.5 * ATR (tighter) to 1.5 * ATR (wider)
    volatility_factor = atr / mid_price

    # More levels when volatility is low (tighter grid captures more)
    if volatility_factor < 0.01:  # Low vol
        num_levels = 5
        level_spacing = atr * 0.5
    elif volatility_factor < 0.02:  # Normal
        num_levels = 4
        level_spacing = atr * 0.75
    else:  # High vol
        num_levels = 3
        level_spacing = atr * 1.0

    return {
        "start_price": mid_price - (num_levels * level_spacing),
        "end_price": mid_price + (num_levels * level_spacing),
        "num_levels": num_levels,
    }
```

### Pattern 4: Funding Rate Timing
**What:** Enter positions 1 hour before funding, exit shortly after
**When to use:** Funding rate arbitrage (per user decision)
**Example:**
```python
# Source: Adapted from v2_funding_rate_arb.py
def should_enter_funding_position(self, funding_info: FundingInfo) -> bool:
    """Check if we should enter based on timing and rate threshold."""
    time_to_funding = funding_info.next_funding_utc_timestamp - self.current_timestamp

    # Enter window: 30-60 minutes before funding
    in_entry_window = 30 * 60 <= time_to_funding <= 60 * 60

    # Rate threshold: 0.01% per 8h = 0.0001 absolute
    rate_profitable = abs(funding_info.rate) >= Decimal("0.0001")

    return in_entry_window and rate_profitable

def get_funding_direction(self, funding_info: FundingInfo) -> TradeType:
    """Determine position side to receive funding payment."""
    # Positive rate: longs pay shorts -> go SHORT perpetual
    # Negative rate: shorts pay longs -> go LONG perpetual
    if funding_info.rate > 0:
        return TradeType.SELL  # Short perp to receive funding
    else:
        return TradeType.BUY   # Long perp to receive funding
```

### Anti-Patterns to Avoid
- **Running multiple strategies on same symbol:** Violates exclusive activation rule, causes conflicting orders
- **Switching strategies mid-position:** User decided on clean slate - close first, then switch
- **Ignoring transition cooldown:** Rapid switching increases costs; enforce cooldown between switches
- **Global allocation without per-symbol limits:** User decided per-symbol limits ($500 per symbol)

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Grid order management | Custom grid logic | GridExecutor | 940 lines of production code handling all edge cases |
| Position tracking | Custom position tracker | ExecutorBase.position_size_* | Framework tracks filled amounts, fees, PnL |
| Funding rate fetching | Custom API calls | connector.get_funding_info() | Already integrated with all perpetual connectors |
| Order execution | Custom order placement | PositionExecutor/OrderExecutor | Handles retries, cancellations, partial fills |
| Regime detection | Custom indicator code | pandas_ta.adx() + existing RegimeFlexV1 | Already built and tested in Phase 1 |

**Key insight:** The V2 framework executors handle the hardest problems (order lifecycle, position tracking, error recovery). Build controllers for strategy logic, not execution mechanics.

## Common Pitfalls

### Pitfall 1: Funding Rate Timing Drift
**What goes wrong:** Position entered too late, misses funding payment
**Why it happens:** Network delays, order queue, clock sync issues
**How to avoid:** Enter 45-60 minutes early (not exactly at 1 hour); use MARKET orders for guaranteed fill
**Warning signs:** Funding payments not received despite open position

### Pitfall 2: Grid Breakout During High Volatility
**What goes wrong:** Price breaks through grid, all levels filled on one side
**Why it happens:** ADX wasn't checked frequently enough, market transitioned from ranging to trending
**How to avoid:** Check ADX every candle close (5m), not just every 4 hours; emergency exit if ADX > 30
**Warning signs:** All grid levels on one side filled within short time

### Pitfall 3: Strategy Switch Race Condition
**What goes wrong:** New strategy starts before old positions fully closed
**Why it happens:** Async position closure, new strategy tick fires before completion
**How to avoid:** Track pending closures; only create new strategy when active_executors == 0
**Warning signs:** Duplicate positions on same symbol

### Pitfall 4: Allocation Drift
**What goes wrong:** Portfolio allocation drifts from target due to PnL differences
**Why it happens:** Winning strategies grow, losing strategies shrink relative to initial allocation
**How to avoid:** Periodic rebalancing check (daily); rebalance when drift > 10%
**Warning signs:** One strategy consuming majority of capital

### Pitfall 5: Spot-Perpetual Price Divergence
**What goes wrong:** Hedged position has unexpected P&L despite being "delta neutral"
**Why it happens:** Basis difference between spot and perpetual prices
**How to avoid:** Track mark price vs spot price; exit if basis exceeds expected funding income
**Warning signs:** Net P&L trending negative despite receiving funding

## Code Examples

Verified patterns from existing codebase:

### GridExecutor Configuration
```python
# Source: hummingbot/strategy_v2/executors/grid_executor/data_types.py
from hummingbot.strategy_v2.executors.grid_executor.data_types import GridExecutorConfig
from hummingbot.strategy_v2.executors.position_executor.data_types import TripleBarrierConfig

grid_config = GridExecutorConfig(
    connector_name="binance_perpetual",
    trading_pair="LINK-USDT",
    start_price=Decimal("10.00"),
    end_price=Decimal("11.00"),
    limit_price=Decimal("9.50"),  # Emergency exit price
    side=TradeType.BUY,
    total_amount_quote=Decimal("500"),  # $500 per symbol
    min_spread_between_orders=Decimal("0.003"),  # 0.3% minimum
    max_open_orders=5,  # Per user decision: 3-5 levels
    triple_barrier_config=TripleBarrierConfig(
        stop_loss=Decimal("0.05"),
        take_profit=Decimal("0.02"),  # Step size
        time_limit=3600 * 4,  # 4 hours
        open_order_type=OrderType.LIMIT_MAKER,  # Fee optimization
        take_profit_order_type=OrderType.LIMIT,
        stop_loss_order_type=OrderType.MARKET,
        time_limit_order_type=OrderType.MARKET,
    ),
    leverage=10,
)
```

### Funding Info API Usage
```python
# Source: hummingbot/connector/perpetual_trading.py + v2_funding_rate_arb.py
from hummingbot.core.data_type.funding_info import FundingInfo

# Get funding info from perpetual connector
funding_info: FundingInfo = connector.get_funding_info("LINK-USDT")

# Access properties
rate = funding_info.rate  # Decimal, e.g., 0.0001 = 0.01%
next_timestamp = funding_info.next_funding_utc_timestamp
mark_price = funding_info.mark_price
index_price = funding_info.index_price

# Binance perpetual: 8-hour funding intervals
# Rate is expressed as 8-hour rate
daily_rate = rate * 3  # 3 funding periods per day
```

### Strategy Selection Based on Regime
```python
# Source: Based on RegimeFlexV1 regime detection logic
def select_strategy_for_regime(self, adx: float, symbol: str) -> str:
    """Select strategy based on ADX regime detection."""
    # Check funding rate opportunity first (market-neutral)
    funding_info = self.connector.get_funding_info(f"{symbol}-USDT")
    if abs(funding_info.rate) >= Decimal("0.0001"):
        time_to_funding = funding_info.next_funding_utc_timestamp - self.current_timestamp
        if 30 * 60 <= time_to_funding <= 60 * 60:
            return "funding"  # Funding opportunity takes priority

    # Then check ADX regime
    if adx < 25:
        return "grid"  # Ranging market -> grid trading
    else:
        return "directional"  # Trending market -> RegimeFlexV1
```

### Sharpe Ratio Calculation
```python
# Source: hummingbot/strategy_v2/backtesting/backtesting_engine_base.py
def calculate_sharpe_ratio(returns: pd.Series) -> float:
    """Calculate Sharpe ratio from returns series."""
    if len(returns) < 2:
        return 0.0
    return float(returns.mean() / returns.std()) if returns.std() > 0 else 0.0

# For portfolio target Sharpe > 1.0:
# - Mean return must exceed std deviation
# - Diversification reduces std deviation
# - Uncorrelated strategies are key
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Single strategy per bot | Multi-strategy portfolio | V2 Framework (2024) | Better capital utilization |
| Fixed grid spacing | ATR-based dynamic spacing | Recent best practice | Adapts to volatility |
| Multi-exchange funding arb | Single-exchange spot-perp | User decision | Simpler, lower latency |
| Manual strategy switching | Automated regime-based | This phase | No human intervention needed |

**Deprecated/outdated:**
- Legacy strategy_base.pyx: Superseded by V2 controller/executor pattern
- Fixed percentage grid: ATR-based spacing adapts better to market conditions

## Open Questions

1. **Optimal Allocation Percentages**
   - What we know: Historical crypto market spends ~60% time ranging, ~40% trending (varies by asset)
   - What's unclear: Exact split for LINK, ADA, DOT, XRP, DOGE specifically
   - Recommendation: Start with 40% directional, 35% grid, 25% funding; adjust based on 2-week performance

2. **Cooldown Between Strategy Switches**
   - What we know: Too fast = high fees, too slow = missed opportunities
   - What's unclear: Optimal duration
   - Recommendation: 1 hour cooldown minimum, except for funding opportunities (override allowed)

3. **Grid Order Type Optimization**
   - What we know: LIMIT_MAKER saves 50% on fees (0.02% vs 0.04%)
   - What's unclear: Fill rate impact in ranging markets
   - Recommendation: Use LIMIT_MAKER; GridExecutor already handles order adjustment

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 8.x + pytest-asyncio |
| Config file | pytest.ini (existing) |
| Quick run command | `pytest test/controllers/portfolio_management/ -x -v` |
| Full suite command | `pytest test/controllers/ -v --cov=controllers` |

### Phase Requirements -> Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| STRAT-03 | Grid controller activates when ADX < 25 | unit | `pytest test/controllers/portfolio_management/test_grid_trading_v1.py::test_adx_activation -x` | Wave 0 |
| STRAT-03 | Grid uses ATR-based spacing | unit | `pytest test/controllers/portfolio_management/test_grid_trading_v1.py::test_atr_spacing -x` | Wave 0 |
| STRAT-03 | Grid exits on breakout (ADX > 25) | unit | `pytest test/controllers/portfolio_management/test_grid_trading_v1.py::test_breakout_exit -x` | Wave 0 |
| STRAT-04 | Funding rate threshold 0.01% | unit | `pytest test/controllers/portfolio_management/test_funding_rate_v1.py::test_rate_threshold -x` | Wave 0 |
| STRAT-04 | Entry timing 1h before settlement | unit | `pytest test/controllers/portfolio_management/test_funding_rate_v1.py::test_entry_timing -x` | Wave 0 |
| STRAT-04 | Spot hedge creates delta-neutral | integration | `pytest test/controllers/portfolio_management/test_funding_rate_v1.py::test_hedge_integration -x` | Wave 0 |
| STRAT-05 | Portfolio manager exclusive activation | unit | `pytest test/controllers/portfolio_management/test_portfolio_manager.py::test_exclusive_strategy -x` | Wave 0 |
| STRAT-05 | Strategy switch closes positions first | unit | `pytest test/controllers/portfolio_management/test_portfolio_manager.py::test_clean_transition -x` | Wave 0 |
| STRAT-05 | Allocation respects per-symbol limits | unit | `pytest test/controllers/portfolio_management/test_portfolio_manager.py::test_allocation_limits -x` | Wave 0 |
| STRAT-05 | Portfolio Sharpe > 1.0 | integration | `pytest test/controllers/portfolio_management/test_portfolio_backtest.py::test_combined_sharpe -x` | Wave 0 |

### Sampling Rate
- **Per task commit:** `pytest test/controllers/portfolio_management/ -x --tb=short`
- **Per wave merge:** `pytest test/controllers/ -v --cov=controllers --cov-report=term-missing`
- **Phase gate:** Full suite green + combined backtest Sharpe > 1.0

### Wave 0 Gaps
- [ ] `test/controllers/portfolio_management/__init__.py` - new test directory
- [ ] `test/controllers/portfolio_management/conftest.py` - shared fixtures (mock connectors, sample candles)
- [ ] `test/controllers/portfolio_management/test_grid_trading_v1.py` - covers STRAT-03
- [ ] `test/controllers/portfolio_management/test_funding_rate_v1.py` - covers STRAT-04
- [ ] `test/controllers/portfolio_management/test_portfolio_manager.py` - covers STRAT-05
- [ ] `test/controllers/portfolio_management/test_portfolio_backtest.py` - Sharpe validation

## Sources

### Primary (HIGH confidence)
- GridExecutor source code (`hummingbot/strategy_v2/executors/grid_executor/grid_executor.py`) - complete implementation, 940 lines
- GridExecutorConfig (`hummingbot/strategy_v2/executors/grid_executor/data_types.py`) - configuration schema
- v2_funding_rate_arb.py (`scripts/v2_funding_rate_arb.py`) - reference funding rate implementation
- FundingInfo (`hummingbot/core/data_type/funding_info.py`) - funding rate data structure
- DirectionalTradingControllerBase (`hummingbot/strategy_v2/controllers/directional_trading_controller_base.py`) - controller pattern
- v2_with_controllers.py (`scripts/v2_with_controllers.py`) - multi-controller orchestration pattern
- RegimeFlexV1 (`controllers/directional_trading/regime_flex_v1.py`) - existing regime detection logic

### Secondary (MEDIUM confidence)
- CLAUDE.md strategy documentation - describes strategy patterns and usage
- Phase 2 risk_utils - ATR barrier calculation pattern

### Tertiary (LOW confidence)
- Historical regime distribution (60% ranging) - based on general market knowledge, needs validation with actual 5-symbol backtest

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH - all components exist in codebase, reviewed source code
- Architecture: HIGH - patterns derived from existing v2_with_controllers.py and controller bases
- Pitfalls: MEDIUM - based on known trading system issues, some specific to this architecture
- Allocation percentages: LOW - recommendation based on general market knowledge, needs validation

**Research date:** 2026-03-12
**Valid until:** 2026-04-12 (30 days - stable framework, no major changes expected)
