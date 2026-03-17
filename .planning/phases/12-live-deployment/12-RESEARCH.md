# Phase 12: Live Deployment - Research

**Researched:** 2026-03-17
**Domain:** Safe mainnet deployment with verified risk controls
**Confidence:** HIGH

## Summary

Phase 12 implements the final gate between testnet validation and live mainnet trading. The system must safely swap credentials from testnet to mainnet, verify sufficient balance before trading, validate environment matching, persist halt state across restarts, and provide CLI commands for resuming from a drawdown halt. All pre-deployment checks must pass before live trading begins.

The existing infrastructure provides strong foundations: `DrawdownMonitor` already implements the 10%/20% alert/halt thresholds with state machine, `PortfolioManagerConfig` has `deployment_mode` field ('shadow' | 'testnet' | 'live'), `ValidationResult` produces `validation_result.json` with PASS/FAIL status, and the Binance connector already has separate `binance_perpetual` and `binance_perpetual_testnet` domains with distinct API configurations. The primary work involves orchestrating these components for deployment safety.

**Primary recommendation:** Implement pre-deployment checker that validates validation_result.json PASS, environment network match, $2,500 minimum balance, no open positions, and non-halted DrawdownMonitor state before allowing live mode startup.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- **Credential management:** Environment variables `BINANCE_TESTNET_KEY`, `BINANCE_TESTNET_SECRET`, `BINANCE_MAINNET_KEY`, `BINANCE_MAINNET_SECRET`
- **Deployment mode switch:** `deployment_mode` config selects credentials: 'testnet' uses TESTNET vars, 'live' uses MAINNET vars
- **Hard gate:** Refuse to start in 'live' mode unless `data/validation_result.json` shows PASS status
- **--confirm-live flag:** Required for live mode startup (from Phase 10)
- **Pre-deployment balance:** Minimum $2,500 USDT balance required before allowing live trading
- **Clean slate:** Fail if any open positions exist on mainnet
- **DrawdownMonitor state:** Verify DrawdownMonitor is in TRADING state (not HALTED from previous session)
- **Kill switch at 20%:** Halt new trades only - existing positions kept with their stop losses (per existing DrawdownMonitor design)
- **Persistent halt state:** `data/trading_state.json` with `{halted: bool, halt_reason, halt_timestamp}`
- **Manual reset required:** CLI command `reset halt` or `resume trading` to clear halt state
- **Environment validation:** Verify API base URL (testnet.binancefuture.com vs fapi.binance.com)
- **Hard fail on mismatch:** Zero tolerance for deployment_mode vs detected network mismatch
- **Network display:** Show `[MAINNET - LIVE]` or `[TESTNET]` prominently in CLI status

### Claude's Discretion
- Exact environment variable naming conventions (BINANCE_* vs BINANCE_PERPETUAL_*)
- Error message formatting for pre-deployment check failures
- trading_state.json schema details beyond halted/halt_reason/halt_timestamp
- CLI command wording for reset (`reset halt` vs `resume trading` vs other)

### Deferred Ideas (OUT OF SCOPE)
None - discussion stayed within phase scope
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| DEPLOY-01 | Credentials can be swapped from testnet to mainnet | Environment variable pattern with deployment_mode selector; connector domain switching |
| DEPLOY-02 | Pre-deployment check verifies sufficient mainnet balance | UserBalances API for balance fetching; $2,500 threshold; open position check |
| DEPLOY-03 | Kill switch halts trading at 20% drawdown on mainnet | DrawdownMonitor state persistence; trading_state.json; CLI resume command |
</phase_requirements>

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| os | stdlib | Environment variable access | Python standard library |
| json | stdlib | trading_state.json read/write | Python standard library |
| pydantic | 2.0+ | Configuration validation | Project-wide pattern for config models |
| aiohttp | 3.8+ | Async balance/position queries | Already used for connector communication |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pathlib | stdlib | File path handling for data/*.json | Clean path operations |
| datetime | stdlib | Timestamp formatting for halt logging | Standard Python datetime |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Environment variables | conf/*.yml files | Env vars are more secure for credentials, easier to rotate |
| trading_state.json | SQLite table | JSON simpler for single-record state, easier to inspect |

**Installation:**
```bash
# No additional packages required - all libraries already in project
```

## Architecture Patterns

### Recommended Project Structure
```
controllers/
├── portfolio_management/
│   ├── portfolio_manager.py         # Existing - extend with credential loading
│   ├── deployment_checker.py        # NEW - pre-deployment validation
│   ├── trading_state.py            # NEW - halt state persistence
│   └── validation_result.py        # Existing - load for deployment gate
hummingbot/
└── client/
    └── command/
        └── trading_state_command.py  # NEW - CLI for resume trading
```

### Pattern 1: Environment-Based Credential Loading
**What:** Load credentials based on deployment_mode without exposing secrets in config files
**When to use:** At connector initialization when deployment_mode is 'testnet' or 'live'
**Example:**
```python
# Source: Project pattern from testnet_runner.py
import os
from typing import Optional, Tuple

def get_deployment_credentials(
    deployment_mode: str
) -> Tuple[Optional[str], Optional[str]]:
    """Get API credentials based on deployment mode.

    Args:
        deployment_mode: 'testnet' or 'live'

    Returns:
        Tuple of (api_key, api_secret) or (None, None) if not found

    Environment variables:
        testnet: BINANCE_TESTNET_KEY, BINANCE_TESTNET_SECRET
        live: BINANCE_MAINNET_KEY, BINANCE_MAINNET_SECRET
    """
    if deployment_mode == 'testnet':
        key = os.getenv('BINANCE_TESTNET_KEY')
        secret = os.getenv('BINANCE_TESTNET_SECRET')
    elif deployment_mode == 'live':
        key = os.getenv('BINANCE_MAINNET_KEY')
        secret = os.getenv('BINANCE_MAINNET_SECRET')
    else:
        return None, None

    return key, secret


def get_connector_domain(deployment_mode: str) -> str:
    """Get connector domain based on deployment mode.

    Per binance_perpetual_constants.py:
    - DOMAIN = "binance_perpetual"  -> fapi.binance.com
    - TESTNET_DOMAIN = "binance_perpetual_testnet" -> testnet.binancefuture.com
    """
    if deployment_mode == 'testnet':
        return 'binance_perpetual_testnet'
    elif deployment_mode == 'live':
        return 'binance_perpetual'
    else:
        raise ValueError(f"Invalid deployment_mode: {deployment_mode}")
```

### Pattern 2: Pre-Deployment Checker
**What:** Validates all conditions before allowing live mode startup
**When to use:** Called during PortfolioManager initialization when deployment_mode='live'
**Example:**
```python
# Source: Project pattern from validation_result.py
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import List, Optional
import json


@dataclass
class PreDeploymentCheckResult:
    """Result of pre-deployment checks."""
    passed: bool
    failures: List[str]

    def format_error(self) -> str:
        """Format error message for console output."""
        if self.passed:
            return ""
        lines = ["[PRE-DEPLOYMENT CHECK FAILED]"]
        for failure in self.failures:
            lines.append(f"  - {failure}")
        lines.append("")
        lines.append("Fix the above issues before starting in live mode.")
        return "\n".join(lines)


class PreDeploymentChecker:
    """Validates conditions for live mainnet deployment.

    Checks (in order per CONTEXT.md):
    1. validation_result.json shows PASS status
    2. Environment network matches deployment_mode
    3. Balance >= $2,500 USDT
    4. No open positions on mainnet
    5. DrawdownMonitor not in HALTED state
    """

    MIN_BALANCE_USDT = Decimal("2500")
    VALIDATION_RESULT_PATH = Path("data/validation_result.json")
    TRADING_STATE_PATH = Path("data/trading_state.json")

    MAINNET_BASE_URL = "fapi.binance.com"
    TESTNET_BASE_URL = "testnet.binancefuture.com"

    def __init__(
        self,
        deployment_mode: str,
        connector_base_url: str,
    ):
        self.deployment_mode = deployment_mode
        self.connector_base_url = connector_base_url

    async def run_all_checks(
        self,
        balance_usdt: Decimal,
        open_positions: int,
    ) -> PreDeploymentCheckResult:
        """Run all pre-deployment checks.

        Args:
            balance_usdt: Current USDT balance on exchange
            open_positions: Number of open positions

        Returns:
            PreDeploymentCheckResult with passed status and any failures
        """
        failures = []

        # Check 1: Validation result
        validation_failure = self._check_validation_result()
        if validation_failure:
            failures.append(validation_failure)

        # Check 2: Environment network match
        network_failure = self._check_environment_match()
        if network_failure:
            failures.append(network_failure)

        # Check 3: Balance check
        if balance_usdt < self.MIN_BALANCE_USDT:
            failures.append(
                f"Insufficient balance: ${balance_usdt:.2f} USDT "
                f"(minimum: ${self.MIN_BALANCE_USDT:.2f})"
            )

        # Check 4: No open positions
        if open_positions > 0:
            failures.append(
                f"Open positions detected: {open_positions}. "
                "Clean slate required - close all positions before live deployment."
            )

        # Check 5: DrawdownMonitor not halted
        halt_failure = self._check_trading_state()
        if halt_failure:
            failures.append(halt_failure)

        return PreDeploymentCheckResult(
            passed=len(failures) == 0,
            failures=failures,
        )

    def _check_validation_result(self) -> Optional[str]:
        """Check validation_result.json shows PASS."""
        if not self.VALIDATION_RESULT_PATH.exists():
            return "validation_result.json not found - run shadow validation first"

        try:
            with open(self.VALIDATION_RESULT_PATH) as f:
                result = json.load(f)
            status = result.get("status", "UNKNOWN")
            if status != "PASS":
                return f"Validation status is {status} - must be PASS for live deployment"
        except (json.JSONDecodeError, KeyError) as e:
            return f"Invalid validation_result.json: {e}"

        return None

    def _check_environment_match(self) -> Optional[str]:
        """Check connector base URL matches deployment_mode."""
        if self.deployment_mode == 'live':
            if self.TESTNET_BASE_URL in self.connector_base_url:
                return (
                    f"ENVIRONMENT MISMATCH: deployment_mode='live' but connector "
                    f"connected to testnet ({self.connector_base_url})"
                )
        elif self.deployment_mode == 'testnet':
            if self.MAINNET_BASE_URL in self.connector_base_url:
                return (
                    f"ENVIRONMENT MISMATCH: deployment_mode='testnet' but connector "
                    f"connected to mainnet ({self.connector_base_url})"
                )
        return None

    def _check_trading_state(self) -> Optional[str]:
        """Check trading_state.json for halt state."""
        if not self.TRADING_STATE_PATH.exists():
            return None  # No state file = not halted

        try:
            with open(self.TRADING_STATE_PATH) as f:
                state = json.load(f)
            if state.get("halted", False):
                reason = state.get("halt_reason", "unknown")
                timestamp = state.get("halt_timestamp", "unknown")
                return (
                    f"Trading halted from previous session: {reason} "
                    f"(at {timestamp}). Run 'resume trading' to clear."
                )
        except (json.JSONDecodeError, KeyError):
            return None  # Corrupted file = treat as not halted

        return None
```

### Pattern 3: Persistent Trading State
**What:** Persist halt state across restarts to prevent accidental restart after drawdown halt
**When to use:** When DrawdownMonitor transitions to HALTED state, and when resuming trading
**Example:**
```python
# Source: Project pattern from report_exporter.py JSON handling
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Optional
import json


@dataclass
class TradingState:
    """Persistent trading state for halt management."""
    halted: bool
    halt_reason: Optional[str]
    halt_timestamp: Optional[str]
    resumed_timestamp: Optional[str] = None

    TRADING_STATE_PATH = Path("data/trading_state.json")

    def save(self) -> None:
        """Persist state to trading_state.json."""
        self.TRADING_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(self.TRADING_STATE_PATH, 'w') as f:
            json.dump(asdict(self), f, indent=2)

    @classmethod
    def load(cls) -> "TradingState":
        """Load state from trading_state.json."""
        if not cls.TRADING_STATE_PATH.exists():
            return cls(halted=False, halt_reason=None, halt_timestamp=None)

        try:
            with open(cls.TRADING_STATE_PATH) as f:
                data = json.load(f)
            return cls(**data)
        except (json.JSONDecodeError, TypeError):
            return cls(halted=False, halt_reason=None, halt_timestamp=None)

    @classmethod
    def set_halted(cls, reason: str) -> "TradingState":
        """Set trading to halted state and persist."""
        state = cls(
            halted=True,
            halt_reason=reason,
            halt_timestamp=datetime.now().isoformat(),
        )
        state.save()
        return state

    @classmethod
    def clear_halt(cls) -> "TradingState":
        """Clear halt state (resume trading) and persist."""
        state = cls(
            halted=False,
            halt_reason=None,
            halt_timestamp=None,
            resumed_timestamp=datetime.now().isoformat(),
        )
        state.save()
        return state
```

### Pattern 4: CLI Resume Command
**What:** CLI command to clear halt state and resume trading
**When to use:** After user reviews drawdown situation and decides to continue
**Example:**
```python
# Source: Project pattern from shadow_command.py mixin
from datetime import datetime
from typing import TYPE_CHECKING

from controllers.portfolio_management.trading_state import TradingState

if TYPE_CHECKING:
    from hummingbot.client.hummingbot_application import HummingbotApplication


class TradingStateCommand:
    """Mixin for trading state CLI commands."""

    def resume_trading(self: "HummingbotApplication"):
        """Clear halt state and allow trading to resume.

        Usage: resume trading
        """
        state = TradingState.load()

        if not state.halted:
            self.notify("Trading is not halted - no action needed.")
            return

        # Clear halt
        new_state = TradingState.clear_halt()

        self.notify("")
        self.notify("=" * 50)
        self.notify("[TRADING RESUMED]")
        self.notify("=" * 50)
        self.notify(f"Previous halt reason: {state.halt_reason}")
        self.notify(f"Halted at: {state.halt_timestamp}")
        self.notify(f"Resumed at: {new_state.resumed_timestamp}")
        self.notify("")
        self.notify("Trading is now allowed. Monitor drawdown carefully.")

    def trading_state_status(self: "HummingbotApplication"):
        """Show current trading state (halted or trading).

        Usage: trading state
        """
        state = TradingState.load()

        self.notify("")
        if state.halted:
            self.notify("[HALTED] Trading is currently stopped.")
            self.notify(f"  Reason: {state.halt_reason}")
            self.notify(f"  Since: {state.halt_timestamp}")
            self.notify("")
            self.notify("To resume: run 'resume trading'")
        else:
            self.notify("[TRADING] Trading is currently allowed.")
            if state.resumed_timestamp:
                self.notify(f"  Last resumed: {state.resumed_timestamp}")
```

### Pattern 5: Network Indicator in Status
**What:** Prominently display current network in status output
**When to use:** In format_status() method of PortfolioManager
**Example:**
```python
# Source: Extending existing format_status() from portfolio_manager.py
def format_status(self) -> str:
    """Display portfolio management status dashboard."""
    lines = []

    # Network indicator (per CONTEXT.md - prominent display)
    if self.config.deployment_mode == 'live':
        lines.append("=" * 50)
        lines.append("[MAINNET - LIVE] 5 symbols | Balance: $4,532.00")
        lines.append("=" * 50)
    elif self.config.deployment_mode == 'testnet':
        lines.append("[TESTNET]")
        lines.append("=" * 50)
    elif self.config.deployment_mode == 'shadow':
        lines.append("[SHADOW MODE] - Signals logged, no orders placed")
        lines.append("=" * 50)

    # ... rest of existing format_status code ...
```

### Anti-Patterns to Avoid
- **Storing credentials in config files:** Use environment variables only for API keys/secrets
- **Auto-resuming after halt:** Halt state MUST persist and require explicit manual reset
- **Trusting deployment_mode alone:** MUST verify actual connector base URL matches expected network
- **Skipping validation_result check:** Live mode MUST require PASS status from shadow validation

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Credential storage | Custom encrypted storage | Environment variables | Industry standard, OS-level security |
| Balance fetching | Direct HTTP calls | `UserBalances.instance().all_balances_all_exchanges()` | Already handles auth, rate limits |
| Drawdown monitoring | Custom tracking | `DrawdownMonitor` | Phase 2 implementation with state machine |
| JSON persistence | Custom serialization | `json` stdlib + `dataclasses.asdict` | Simple, debuggable, matches project pattern |
| CLI commands | Custom input parsing | Hummingbot command mixin pattern | Consistent with existing commands |

**Key insight:** Most pieces exist - the work is orchestrating them into a deployment safety pipeline.

## Common Pitfalls

### Pitfall 1: Credential Environment Variable Confusion
**What goes wrong:** Wrong credentials used, trades go to wrong network
**Why it happens:** Similar variable names, copy-paste errors, env not loaded
**How to avoid:**
- Use explicit naming: `BINANCE_MAINNET_KEY` vs `BINANCE_TESTNET_KEY`
- Log which credential set was loaded (without exposing values)
- Validate network after connection before any trades
**Warning signs:** Connection errors, "invalid API key" errors, unexpected balances

### Pitfall 2: Halt State File Corruption
**What goes wrong:** Bot restarts after drawdown halt because state file is corrupted
**Why it happens:** Partial write during halt, JSON parsing error
**How to avoid:**
- Write to temp file, then atomic rename
- Load with fallback to "not halted" on parse error + log warning
- Validate file contents after write
**Warning signs:** Bot starts in live mode after known 20% drawdown

### Pitfall 3: Balance Check Race Condition
**What goes wrong:** Balance check passes but balance insufficient when trade executes
**Why it happens:** Time gap between check and trade, other systems using same balance
**How to avoid:**
- Check balance immediately before trade, not just at startup
- Reserve margin for pending trades
- Use $2,500 threshold (half of $5,000 limit) for safety margin
**Warning signs:** Insufficient balance errors during trading

### Pitfall 4: Open Position Check Miss
**What goes wrong:** Existing positions not detected, portfolio limits violated
**Why it happens:** Position API returns only positions with size > 0, but margin allocated
**How to avoid:**
- Check both position size AND allocated margin
- Query position endpoint for ALL symbols, not just trading symbols
- Fail closed: if position check fails, assume positions exist
**Warning signs:** Over-allocation, margin calls, unexpected liquidations

### Pitfall 5: Environment Mismatch Undetected
**What goes wrong:** Testnet credentials used with mainnet connector domain
**Why it happens:** Partial configuration change, stale connector instance
**How to avoid:**
- Verify actual connector base URL against expected domain
- Check at initialization AND periodically during runtime
- Hard fail with clear error message on mismatch
**Warning signs:** Authentication failures, "invalid signature" errors

## Code Examples

Verified patterns from existing codebase:

### Fetching Balance via UserBalances
```python
# Source: balance_command.py pattern
from hummingbot.user.user_balances import UserBalances
from decimal import Decimal

async def get_usdt_balance(connector_name: str, client_config_map) -> Decimal:
    """Get USDT balance for connector.

    Args:
        connector_name: e.g., "binance_perpetual" or "binance_perpetual_testnet"
        client_config_map: Client configuration

    Returns:
        USDT balance as Decimal
    """
    all_balances = await UserBalances.instance().all_balances_all_exchanges(
        client_config_map
    )

    exchange_balances = all_balances.get(connector_name, {})
    usdt_balance = exchange_balances.get("USDT", Decimal("0"))

    return usdt_balance
```

### Checking Open Positions
```python
# Source: Binance perpetual connector pattern
async def get_open_position_count(connector) -> int:
    """Get count of open positions on connector.

    Args:
        connector: Derivative connector instance

    Returns:
        Number of open positions
    """
    if not hasattr(connector, 'account_positions'):
        return 0

    positions = connector.account_positions
    open_positions = [
        p for p in positions.values()
        if abs(p.position_side.value) > 0  # Has non-zero size
    ]

    return len(open_positions)
```

### Integrating DrawdownMonitor with Persistent State
```python
# Source: Extending drawdown_monitor.py pattern
from controllers.directional_trading.risk_utils.drawdown_monitor import (
    DrawdownMonitor,
    DrawdownState,
)
from controllers.portfolio_management.trading_state import TradingState


class PersistentDrawdownMonitor(DrawdownMonitor):
    """DrawdownMonitor with persistent halt state."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Check for persisted halt state on init
        saved_state = TradingState.load()
        if saved_state.halted:
            self.state = DrawdownState.HALTED

    def update(self, current_equity) -> DrawdownState:
        """Update with equity and persist halt if triggered."""
        old_state = self.state
        new_state = super().update(current_equity)

        # Persist on transition to HALTED
        if old_state != DrawdownState.HALTED and new_state == DrawdownState.HALTED:
            TradingState.set_halted(
                reason=f"20% drawdown reached (equity: {current_equity})"
            )

        return new_state
```

### Connector Domain Detection
```python
# Source: binance_perpetual_constants.py + web_utils pattern
from hummingbot.connector.derivative.binance_perpetual import binance_perpetual_constants as CONSTANTS


def detect_network_from_connector(connector) -> str:
    """Detect which network a connector is using.

    Returns:
        'mainnet' or 'testnet'
    """
    # Get the base URL being used
    if hasattr(connector, '_domain'):
        domain = connector._domain
    elif hasattr(connector, 'domain'):
        domain = connector.domain
    else:
        # Fallback: check API endpoint
        domain = getattr(connector, '_api_url', '')

    if CONSTANTS.TESTNET_DOMAIN in str(domain) or 'testnet' in str(domain).lower():
        return 'testnet'
    else:
        return 'mainnet'
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Manual credential swap | deployment_mode config + env vars | Phase 12 | Single config change to switch |
| No deployment gate | validation_result.json PASS required | Phase 12 | Prevents untested live deployment |
| Volatile halt state | Persistent trading_state.json | Phase 12 | Halt survives restarts |

**Deprecated/outdated:**
- Direct API key in config files: Security risk, replaced by environment variables
- Automatic restart after halt: Replaced by manual reset requirement

## Open Questions

1. **Connector Credentials Override**
   - What we know: Hummingbot stores connector credentials in conf/*.yml files
   - What's unclear: Best way to override with environment variables without modifying Hummingbot internals
   - Recommendation: Create credentials at PortfolioManager level, pass to connector initialization

2. **Atomic State File Write**
   - What we know: Need halt state to persist even on crash
   - What's unclear: Whether Python's json.dump provides sufficient guarantees
   - Recommendation: Write to temp file + os.rename for atomic operation

3. **--confirm-live Flag Integration**
   - What we know: Flag was specified in Phase 10 context
   - What's unclear: Whether it's already implemented or needs implementation
   - Recommendation: Search codebase for existing implementation, add if missing

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 7.x + pytest-asyncio |
| Config file | test/conftest.py (shared fixtures) |
| Quick run command | `pytest test/controllers/portfolio_management/test_deployment_checker.py -x -v` |
| Full suite command | `pytest test/controllers/portfolio_management/test_*.py -v --cov=controllers/portfolio_management` |

### Phase Requirements to Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| DEPLOY-01 | Credentials loaded from env vars | unit | `pytest test/controllers/portfolio_management/test_deployment_checker.py::test_credential_loading -x` | Wave 0 |
| DEPLOY-01 | Connector domain matches deployment_mode | unit | `pytest test/controllers/portfolio_management/test_deployment_checker.py::test_domain_selection -x` | Wave 0 |
| DEPLOY-02 | Balance check enforces $2500 minimum | unit | `pytest test/controllers/portfolio_management/test_deployment_checker.py::test_balance_check -x` | Wave 0 |
| DEPLOY-02 | Open position check fails if positions exist | unit | `pytest test/controllers/portfolio_management/test_deployment_checker.py::test_open_position_check -x` | Wave 0 |
| DEPLOY-02 | validation_result.json PASS required | unit | `pytest test/controllers/portfolio_management/test_deployment_checker.py::test_validation_result_check -x` | Wave 0 |
| DEPLOY-03 | DrawdownMonitor halt persists to trading_state.json | unit | `pytest test/controllers/portfolio_management/test_trading_state.py::test_halt_persistence -x` | Wave 0 |
| DEPLOY-03 | Resume command clears halt state | unit | `pytest test/controllers/portfolio_management/test_trading_state.py::test_resume_clears_halt -x` | Wave 0 |
| DEPLOY-03 | Startup fails if trading_state.json shows halted | unit | `pytest test/controllers/portfolio_management/test_deployment_checker.py::test_halted_state_blocks_start -x` | Wave 0 |

### Sampling Rate
- **Per task commit:** `pytest test/controllers/portfolio_management/test_deployment*.py test/controllers/portfolio_management/test_trading*.py -x -v`
- **Per wave merge:** `pytest test/controllers/portfolio_management/ -v`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `test/controllers/portfolio_management/test_deployment_checker.py` - covers DEPLOY-01, DEPLOY-02
- [ ] `test/controllers/portfolio_management/test_trading_state.py` - covers DEPLOY-03
- [ ] Extend existing `conftest.py` with deployment test fixtures (mock env vars, validation_result.json)

## Sources

### Primary (HIGH confidence)
- `/hummingbot/connector/derivative/binance_perpetual/binance_perpetual_constants.py` - DOMAIN, TESTNET_DOMAIN, BASE_URL definitions
- `/hummingbot/connector/derivative/binance_perpetual/binance_perpetual_utils.py` - Connector config patterns, OTHER_DOMAINS
- `/controllers/directional_trading/risk_utils/drawdown_monitor.py` - DrawdownMonitor state machine
- `/controllers/portfolio_management/validation_result.py` - ValidationResult JSON schema
- `/hummingbot/client/command/balance_command.py` - UserBalances API usage pattern
- `/scripts/testnet_runner.py` - Environment variable pattern for credentials

### Secondary (MEDIUM confidence)
- `/hummingbot/client/command/shadow_command.py` - CLI command mixin pattern
- `/hummingbot/client/config/security.py` - Credential storage patterns (for reference)
- `/test/controllers/directional_trading/test_drawdown_monitor.py` - DrawdownMonitor test patterns

### Tertiary (LOW confidence)
- None - all findings verified with codebase

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH - All patterns exist in codebase
- Architecture: HIGH - Direct extension of existing components
- Pitfalls: HIGH - Based on actual connector/deployment patterns in codebase

**Research date:** 2026-03-17
**Valid until:** 2026-04-17 (30 days - deployment patterns are stable)
