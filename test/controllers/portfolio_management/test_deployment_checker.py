"""Tests for PreDeploymentChecker and pre-deployment validation.

Covers DEPLOY-02: Pre-deployment checks enforce $2,500 balance, no positions, validation PASS
Covers pre-deployment check order:
1. validation_result.json PASS
2. Environment network match
3. Balance >= $2,500
4. No open positions
5. DrawdownMonitor not halted (via trading_state.json)
"""
import json
from decimal import Decimal
from unittest.mock import patch


class TestCheckValidationResult:
    """Test validation_result.json check."""

    def test_returns_error_when_validation_file_missing(self, tmp_path):
        """_check_validation_result returns error if validation_result.json missing."""
        from controllers.portfolio_management.deployment_checker import PreDeploymentChecker

        non_existent = tmp_path / "validation_result.json"

        checker = PreDeploymentChecker(
            deployment_mode="live",
            connector_base_url="fapi.binance.com",
        )

        with patch.object(PreDeploymentChecker, "VALIDATION_RESULT_PATH", non_existent):
            error = checker._check_validation_result()

        assert error is not None
        assert "not found" in error.lower()

    def test_returns_error_when_status_not_pass(self, tmp_path):
        """_check_validation_result returns error if status != 'PASS'."""
        from controllers.portfolio_management.deployment_checker import PreDeploymentChecker

        validation_file = tmp_path / "validation_result.json"
        validation_file.write_text(json.dumps({"status": "FAIL", "timestamp": 123}))

        checker = PreDeploymentChecker(
            deployment_mode="live",
            connector_base_url="fapi.binance.com",
        )

        with patch.object(PreDeploymentChecker, "VALIDATION_RESULT_PATH", validation_file):
            error = checker._check_validation_result()

        assert error is not None
        assert "FAIL" in error
        assert "PASS" in error

    def test_returns_none_when_status_pass(self, tmp_path):
        """_check_validation_result returns None (success) if status == 'PASS'."""
        from controllers.portfolio_management.deployment_checker import PreDeploymentChecker

        validation_file = tmp_path / "validation_result.json"
        validation_file.write_text(json.dumps({"status": "PASS", "timestamp": 123}))

        checker = PreDeploymentChecker(
            deployment_mode="live",
            connector_base_url="fapi.binance.com",
        )

        with patch.object(PreDeploymentChecker, "VALIDATION_RESULT_PATH", validation_file):
            error = checker._check_validation_result()

        assert error is None


class TestCheckEnvironmentMatch:
    """Test environment/network matching check."""

    def test_returns_error_live_mode_on_testnet(self):
        """_check_environment_match returns error if deployment_mode='live' but connector on testnet."""
        from controllers.portfolio_management.deployment_checker import PreDeploymentChecker

        checker = PreDeploymentChecker(
            deployment_mode="live",
            connector_base_url="testnet.binancefuture.com",
        )

        error = checker._check_environment_match()

        assert error is not None
        assert "MISMATCH" in error
        assert "live" in error.lower()
        assert "testnet" in error.lower()

    def test_returns_error_testnet_mode_on_mainnet(self):
        """_check_environment_match returns error if deployment_mode='testnet' but connector on mainnet."""
        from controllers.portfolio_management.deployment_checker import PreDeploymentChecker

        checker = PreDeploymentChecker(
            deployment_mode="testnet",
            connector_base_url="fapi.binance.com",
        )

        error = checker._check_environment_match()

        assert error is not None
        assert "MISMATCH" in error
        assert "testnet" in error.lower()
        assert "mainnet" in error.lower()

    def test_returns_none_when_mode_matches_network(self):
        """_check_environment_match returns None if mode matches network."""
        from controllers.portfolio_management.deployment_checker import PreDeploymentChecker

        # Live mode with mainnet
        checker_live = PreDeploymentChecker(
            deployment_mode="live",
            connector_base_url="fapi.binance.com",
        )
        assert checker_live._check_environment_match() is None

        # Testnet mode with testnet
        checker_testnet = PreDeploymentChecker(
            deployment_mode="testnet",
            connector_base_url="testnet.binancefuture.com",
        )
        assert checker_testnet._check_environment_match() is None


class TestBalanceCheck:
    """Test minimum balance check."""

    def test_adds_error_when_balance_below_minimum(self, tmp_path):
        """run_all_checks adds error if balance_usdt < $2,500."""
        from controllers.portfolio_management.deployment_checker import PreDeploymentChecker
        from controllers.portfolio_management.trading_state import TradingState

        # Setup validation PASS
        validation_file = tmp_path / "validation_result.json"
        validation_file.write_text(json.dumps({"status": "PASS"}))

        # Setup no halt
        trading_state_file = tmp_path / "trading_state.json"

        checker = PreDeploymentChecker(
            deployment_mode="live",
            connector_base_url="fapi.binance.com",
        )

        with (
            patch.object(PreDeploymentChecker, "VALIDATION_RESULT_PATH", validation_file),
            patch.object(TradingState, "TRADING_STATE_PATH", trading_state_file),
        ):
            result = checker.run_all_checks(
                balance_usdt=Decimal("1000"),  # Below $2,500
                open_positions=0,
            )

        assert result.passed is False
        assert any("balance" in f.lower() or "$1000" in f or "2500" in f for f in result.failures)

    def test_passes_when_balance_at_minimum(self, tmp_path):
        """run_all_checks passes if balance_usdt >= $2,500."""
        from controllers.portfolio_management.deployment_checker import PreDeploymentChecker
        from controllers.portfolio_management.trading_state import TradingState

        validation_file = tmp_path / "validation_result.json"
        validation_file.write_text(json.dumps({"status": "PASS"}))

        trading_state_file = tmp_path / "trading_state.json"

        checker = PreDeploymentChecker(
            deployment_mode="live",
            connector_base_url="fapi.binance.com",
        )

        with (
            patch.object(PreDeploymentChecker, "VALIDATION_RESULT_PATH", validation_file),
            patch.object(TradingState, "TRADING_STATE_PATH", trading_state_file),
        ):
            result = checker.run_all_checks(
                balance_usdt=Decimal("2500"),  # Exactly at minimum
                open_positions=0,
            )

        assert result.passed is True


class TestOpenPositionsCheck:
    """Test open positions check."""

    def test_adds_error_when_positions_exist(self, tmp_path):
        """run_all_checks adds error if open_positions > 0."""
        from controllers.portfolio_management.deployment_checker import PreDeploymentChecker
        from controllers.portfolio_management.trading_state import TradingState

        validation_file = tmp_path / "validation_result.json"
        validation_file.write_text(json.dumps({"status": "PASS"}))

        trading_state_file = tmp_path / "trading_state.json"

        checker = PreDeploymentChecker(
            deployment_mode="live",
            connector_base_url="fapi.binance.com",
        )

        with (
            patch.object(PreDeploymentChecker, "VALIDATION_RESULT_PATH", validation_file),
            patch.object(TradingState, "TRADING_STATE_PATH", trading_state_file),
        ):
            result = checker.run_all_checks(
                balance_usdt=Decimal("5000"),
                open_positions=3,  # Has positions
            )

        assert result.passed is False
        assert any("position" in f.lower() for f in result.failures)

    def test_passes_when_no_positions(self, tmp_path):
        """run_all_checks passes if open_positions == 0."""
        from controllers.portfolio_management.deployment_checker import PreDeploymentChecker
        from controllers.portfolio_management.trading_state import TradingState

        validation_file = tmp_path / "validation_result.json"
        validation_file.write_text(json.dumps({"status": "PASS"}))

        trading_state_file = tmp_path / "trading_state.json"

        checker = PreDeploymentChecker(
            deployment_mode="live",
            connector_base_url="fapi.binance.com",
        )

        with (
            patch.object(PreDeploymentChecker, "VALIDATION_RESULT_PATH", validation_file),
            patch.object(TradingState, "TRADING_STATE_PATH", trading_state_file),
        ):
            result = checker.run_all_checks(
                balance_usdt=Decimal("5000"),
                open_positions=0,
            )

        assert result.passed is True


class TestCheckTradingState:
    """Test trading state (halt) check."""

    def test_returns_error_when_halted(self, tmp_path):
        """_check_trading_state returns error if trading_state.json shows halted=True."""
        from controllers.portfolio_management.deployment_checker import PreDeploymentChecker
        from controllers.portfolio_management.trading_state import TradingState

        trading_state_file = tmp_path / "trading_state.json"
        trading_state_file.write_text(json.dumps({
            "halted": True,
            "halt_reason": "20% drawdown reached",
            "halt_timestamp": "2026-03-17T10:00:00",
        }))

        checker = PreDeploymentChecker(
            deployment_mode="live",
            connector_base_url="fapi.binance.com",
        )

        with patch.object(TradingState, "TRADING_STATE_PATH", trading_state_file):
            error = checker._check_trading_state()

        assert error is not None
        assert "halted" in error.lower()
        assert "resume trading" in error.lower()

    def test_returns_none_when_not_halted(self, tmp_path):
        """_check_trading_state returns None if not halted."""
        from controllers.portfolio_management.deployment_checker import PreDeploymentChecker
        from controllers.portfolio_management.trading_state import TradingState

        trading_state_file = tmp_path / "trading_state.json"
        trading_state_file.write_text(json.dumps({
            "halted": False,
            "halt_reason": None,
            "halt_timestamp": None,
        }))

        checker = PreDeploymentChecker(
            deployment_mode="live",
            connector_base_url="fapi.binance.com",
        )

        with patch.object(TradingState, "TRADING_STATE_PATH", trading_state_file):
            error = checker._check_trading_state()

        assert error is None

    def test_returns_none_when_file_missing(self, tmp_path):
        """_check_trading_state returns None if file doesn't exist (not halted)."""
        from controllers.portfolio_management.deployment_checker import PreDeploymentChecker
        from controllers.portfolio_management.trading_state import TradingState

        non_existent = tmp_path / "missing_trading_state.json"

        checker = PreDeploymentChecker(
            deployment_mode="live",
            connector_base_url="fapi.binance.com",
        )

        with patch.object(TradingState, "TRADING_STATE_PATH", non_existent):
            error = checker._check_trading_state()

        assert error is None


class TestPreDeploymentCheckResult:
    """Test PreDeploymentCheckResult dataclass."""

    def test_passed_true_only_when_all_checks_pass(self, tmp_path):
        """run_all_checks returns passed=True only if all checks pass."""
        from controllers.portfolio_management.deployment_checker import PreDeploymentChecker
        from controllers.portfolio_management.trading_state import TradingState

        validation_file = tmp_path / "validation_result.json"
        validation_file.write_text(json.dumps({"status": "PASS"}))

        trading_state_file = tmp_path / "trading_state.json"

        checker = PreDeploymentChecker(
            deployment_mode="live",
            connector_base_url="fapi.binance.com",
        )

        with (
            patch.object(PreDeploymentChecker, "VALIDATION_RESULT_PATH", validation_file),
            patch.object(TradingState, "TRADING_STATE_PATH", trading_state_file),
        ):
            result = checker.run_all_checks(
                balance_usdt=Decimal("5000"),
                open_positions=0,
            )

        assert result.passed is True
        assert len(result.failures) == 0

    def test_format_error_returns_empty_when_passed(self, tmp_path):
        """format_error() returns '' if passed."""
        from controllers.portfolio_management.deployment_checker import PreDeploymentCheckResult

        result = PreDeploymentCheckResult(passed=True, failures=[])
        assert result.format_error() == ""

    def test_format_error_returns_formatted_failures(self, tmp_path):
        """format_error() returns formatted failure list."""
        from controllers.portfolio_management.deployment_checker import PreDeploymentCheckResult

        result = PreDeploymentCheckResult(
            passed=False,
            failures=[
                "Insufficient balance: $1000 USDT",
                "Open positions detected: 2",
            ],
        )

        error_msg = result.format_error()
        assert "PRE-DEPLOYMENT CHECK FAILED" in error_msg
        assert "Insufficient balance" in error_msg
        assert "Open positions" in error_msg


class TestMultipleFailures:
    """Test multiple simultaneous failures."""

    def test_collects_all_failures(self, tmp_path):
        """run_all_checks collects all failures, not just first."""
        from controllers.portfolio_management.deployment_checker import PreDeploymentChecker
        from controllers.portfolio_management.trading_state import TradingState

        # FAIL validation
        validation_file = tmp_path / "validation_result.json"
        validation_file.write_text(json.dumps({"status": "FAIL"}))

        # Halted state
        trading_state_file = tmp_path / "trading_state.json"
        trading_state_file.write_text(json.dumps({
            "halted": True,
            "halt_reason": "Test halt",
            "halt_timestamp": "2026-03-17",
        }))

        checker = PreDeploymentChecker(
            deployment_mode="live",
            connector_base_url="fapi.binance.com",
        )

        with (
            patch.object(PreDeploymentChecker, "VALIDATION_RESULT_PATH", validation_file),
            patch.object(TradingState, "TRADING_STATE_PATH", trading_state_file),
        ):
            result = checker.run_all_checks(
                balance_usdt=Decimal("100"),  # Low balance
                open_positions=5,  # Has positions
            )

        assert result.passed is False
        # Should have at least 4 failures: validation, balance, positions, halt
        assert len(result.failures) >= 4
