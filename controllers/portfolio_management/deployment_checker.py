"""Pre-deployment checker for live mainnet deployment.

Validates all conditions before allowing live mode startup:
1. validation_result.json shows PASS status
2. Environment network matches deployment_mode
3. Balance >= $2,500 USDT
4. No open positions on mainnet
5. DrawdownMonitor not in HALTED state (via trading_state.json)

Per CONTEXT.md:
- Hard gate: refuse to start in 'live' mode unless validation_result.json shows PASS
- Zero tolerance for deployment_mode vs detected network mismatch
- Exit with clear error if any check fails
"""
import json
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import ClassVar, List, Optional

from controllers.portfolio_management.trading_state import TradingState


@dataclass
class PreDeploymentCheckResult:
    """Result of pre-deployment checks.

    Attributes:
        passed: True if all checks passed
        failures: List of failure messages (empty if passed)
    """

    passed: bool
    failures: List[str]

    def format_error(self) -> str:
        """Format error message for console output.

        Returns:
            Empty string if passed, formatted failure list otherwise
        """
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
    5. DrawdownMonitor not in HALTED state (via trading_state.json)

    Usage:
        checker = PreDeploymentChecker(
            deployment_mode="live",
            connector_base_url="fapi.binance.com",
        )
        result = checker.run_all_checks(
            balance_usdt=Decimal("5000"),
            open_positions=0,
        )
        if not result.passed:
            print(result.format_error())
    """

    # Minimum balance required for live trading
    MIN_BALANCE_USDT: ClassVar[Decimal] = Decimal("2500")

    # Path to validation result from shadow mode
    VALIDATION_RESULT_PATH: ClassVar[Path] = Path("data/validation_result.json")

    # Network base URLs
    MAINNET_BASE_URL: ClassVar[str] = "fapi.binance.com"
    TESTNET_BASE_URL: ClassVar[str] = "testnet.binancefuture.com"

    def __init__(
        self,
        deployment_mode: str,
        connector_base_url: str,
    ):
        """Initialize pre-deployment checker.

        Args:
            deployment_mode: 'testnet' or 'live'
            connector_base_url: Base URL of the connected exchange
        """
        self.deployment_mode = deployment_mode
        self.connector_base_url = connector_base_url

    def run_all_checks(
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
        """Check validation_result.json shows PASS.

        Returns:
            Error message if check fails, None if passes
        """
        path = type(self).VALIDATION_RESULT_PATH
        if not path.exists():
            return "validation_result.json not found - run shadow validation first"

        try:
            with open(path) as f:
                result = json.load(f)
            status = result.get("status", "UNKNOWN")
            if status != "PASS":
                return f"Validation status is {status} - must be PASS for live deployment"
        except (json.JSONDecodeError, KeyError) as e:
            return f"Invalid validation_result.json: {e}"

        return None

    def _check_environment_match(self) -> Optional[str]:
        """Check connector base URL matches deployment_mode.

        Returns:
            Error message if mismatch detected, None if matches
        """
        if self.deployment_mode == "live":
            if self.TESTNET_BASE_URL in self.connector_base_url:
                return (
                    f"ENVIRONMENT MISMATCH: deployment_mode='live' but connector "
                    f"connected to testnet ({self.connector_base_url})"
                )
        elif self.deployment_mode == "testnet":
            if self.MAINNET_BASE_URL in self.connector_base_url:
                return (
                    f"ENVIRONMENT MISMATCH: deployment_mode='testnet' but connector "
                    f"connected to mainnet ({self.connector_base_url})"
                )
        return None

    def _check_trading_state(self) -> Optional[str]:
        """Check trading_state.json for halt state.

        Returns:
            Error message if halted, None if not halted or file missing
        """
        state = TradingState.load()
        if state.halted:
            return (
                f"Trading halted from previous session: {state.halt_reason} "
                f"(at {state.halt_timestamp}). Run 'resume trading' to clear."
            )
        return None
