"""Tests for PortfolioManager (STRAT-05).

Tests multi-strategy portfolio management with:
- Exclusive strategy per symbol (one active strategy at a time)
- Clean position closure before strategy switch
- Per-symbol allocation limits
- Regime-to-strategy mapping
- Cooldown enforcement between switches

Requirements covered:
- STRAT-05: Multi-strategy portfolio with automatic switching
"""
from decimal import Decimal
from typing import Dict
from unittest.mock import MagicMock

import pytest

# Import will fail until implementation exists - expected in RED phase
try:
    from controllers.portfolio_management.portfolio_manager import PortfolioManager, PortfolioManagerConfig
    from controllers.portfolio_management.strategy_selector import StrategyType, select_strategy_for_regime
    IMPL_AVAILABLE = True
except ImportError:
    IMPL_AVAILABLE = False


@pytest.mark.skipif(not IMPL_AVAILABLE, reason="Implementation not yet available")
class TestStrategySelector:
    """Tests for strategy selection logic."""

    def test_select_grid_for_low_adx(self):
        """ADX < 25 should select GRID strategy."""
        # Given: ranging market with ADX = 20
        adx = 20.0
        funding_info = None
        current_timestamp = 1704067200  # Base timestamp

        # When: selecting strategy
        result = select_strategy_for_regime(adx, funding_info, current_timestamp)

        # Then: GRID is selected
        assert result == StrategyType.GRID

    def test_select_directional_for_high_adx(self):
        """ADX > 25 should select DIRECTIONAL strategy."""
        # Given: trending market with ADX = 30
        adx = 30.0
        funding_info = None
        current_timestamp = 1704067200

        # When: selecting strategy
        result = select_strategy_for_regime(adx, funding_info, current_timestamp)

        # Then: DIRECTIONAL is selected
        assert result == StrategyType.DIRECTIONAL

    def test_select_funding_with_profitable_rate(
        self,
        mock_funding_info,
    ):
        """Profitable funding rate + entry window should select FUNDING strategy."""
        # Given: profitable funding opportunity
        adx = 20.0  # Low ADX (would normally select grid)
        mock_funding_info.rate = Decimal("0.0002")  # 0.02% > 0.01% threshold
        # Next funding in 45 min (within 30-60 min window)
        mock_funding_info.next_funding_utc_timestamp = 1704067200 + (45 * 60)
        current_timestamp = 1704067200

        # When: selecting strategy
        result = select_strategy_for_regime(adx, mock_funding_info, current_timestamp)

        # Then: FUNDING is selected (overrides grid)
        assert result == StrategyType.FUNDING

    def test_funding_outside_window_selects_regime(
        self,
        mock_funding_info,
    ):
        """Profitable rate outside entry window should use regime-based selection."""
        # Given: profitable rate but outside entry window
        adx = 20.0
        mock_funding_info.rate = Decimal("0.0002")
        # Next funding in 120 min (outside 30-60 min window)
        mock_funding_info.next_funding_utc_timestamp = 1704067200 + (120 * 60)
        current_timestamp = 1704067200

        # When: selecting strategy
        result = select_strategy_for_regime(adx, mock_funding_info, current_timestamp)

        # Then: GRID is selected (regime-based, not funding)
        assert result == StrategyType.GRID


@pytest.mark.skipif(not IMPL_AVAILABLE, reason="Implementation not yet available")
class TestPortfolioManagerExclusiveStrategy:
    """Tests for exclusive strategy per symbol."""

    def test_exclusive_strategy_single_active(
        self,
        sample_portfolio_config: Dict,
    ) -> None:
        """Each symbol should have exactly one active strategy or None."""
        # Given: portfolio manager with multiple symbols
        config = PortfolioManagerConfig(**sample_portfolio_config)
        manager = PortfolioManager(config)

        # When: setting strategy for LINK
        manager.active_strategies["LINK-USDT"] = StrategyType.GRID

        # Then: only one strategy is active for LINK
        assert manager.active_strategies.get("LINK-USDT") == StrategyType.GRID
        # And other symbols have no active strategy
        assert manager.active_strategies.get("ADA-USDT") is None


@pytest.mark.skipif(not IMPL_AVAILABLE, reason="Implementation not yet available")
class TestPortfolioManagerCleanTransition:
    """Tests for clean position closure on strategy switch."""

    def test_clean_transition_stop_before_create(
        self,
        sample_portfolio_config: Dict,
    ) -> None:
        """Strategy switch should generate StopExecutorAction before CreateExecutorAction."""
        # Given: manager with active grid strategy
        config = PortfolioManagerConfig(**sample_portfolio_config)
        manager = PortfolioManager(config)

        # Simulate active grid executor
        mock_executor_info = MagicMock()
        mock_executor_info.is_active = True
        mock_executor_info.id = "executor_001"
        mock_executor_info.config = MagicMock()
        mock_executor_info.config.controller_id = config.id
        mock_executor_info.config.trading_pair = "LINK-USDT"  # Match the pending transition symbol
        manager.executors_info = [mock_executor_info]

        # Set pending transition to directional
        manager.active_strategies["LINK-USDT"] = StrategyType.GRID
        manager.pending_transitions["LINK-USDT"] = StrategyType.DIRECTIONAL

        # When: determining actions
        actions = manager.determine_executor_actions()

        # Then: first action should be stop (not create)
        from hummingbot.strategy_v2.models.executor_actions import StopExecutorAction
        assert len(actions) > 0
        assert isinstance(actions[0], StopExecutorAction)


@pytest.mark.skipif(not IMPL_AVAILABLE, reason="Implementation not yet available")
class TestPortfolioManagerAllocationLimits:
    """Tests for per-symbol allocation limits."""

    def test_allocation_respects_per_symbol_limit(
        self,
        sample_portfolio_config: Dict,
    ) -> None:
        """Position size should not exceed per_symbol_limit."""
        # Given: manager with $500 per-symbol limit
        config = PortfolioManagerConfig(
            per_symbol_limit_quote=Decimal("500"),
            total_portfolio_limit=Decimal("5000"),
            **{k: v for k, v in sample_portfolio_config.items()
               if k not in ["max_per_symbol", "total_capital"]}
        )
        manager = PortfolioManager(config)

        # When: getting position size
        size = manager._get_position_size("LINK-USDT")

        # Then: size is at most $500
        assert size <= Decimal("500")


@pytest.mark.skipif(not IMPL_AVAILABLE, reason="Implementation not yet available")
class TestPortfolioManagerStrategySelection:
    """Tests for regime-to-strategy mapping."""

    def test_strategy_selection_adx_below_25_grid(
        self,
        sample_portfolio_config: Dict,
    ) -> None:
        """ADX < 25 should result in GRID strategy selection."""
        # Given: ADX indicating ranging market
        adx = 20.0
        funding_info = None
        current_timestamp = 1704067200

        # When: selecting strategy
        result = select_strategy_for_regime(adx, funding_info, current_timestamp)

        # Then: GRID is selected
        assert result == StrategyType.GRID

    def test_strategy_selection_adx_above_25_directional(
        self,
        sample_portfolio_config: Dict,
    ) -> None:
        """ADX > 25 should result in DIRECTIONAL strategy selection."""
        # Given: ADX indicating trending market
        adx = 30.0
        funding_info = None
        current_timestamp = 1704067200

        # When: selecting strategy
        result = select_strategy_for_regime(adx, funding_info, current_timestamp)

        # Then: DIRECTIONAL is selected
        assert result == StrategyType.DIRECTIONAL


@pytest.mark.skipif(not IMPL_AVAILABLE, reason="Implementation not yet available")
class TestPortfolioManagerCooldownEnforcement:
    """Tests for switch cooldown periods."""

    def test_cooldown_blocks_switch_within_period(
        self,
        sample_portfolio_config: Dict,
    ) -> None:
        """Cannot switch strategy within cooldown period (1 hour)."""
        # Given: manager with recent switch (30 min ago)
        config = PortfolioManagerConfig(
            cooldown_seconds=3600,  # 1 hour
            **{k: v for k, v in sample_portfolio_config.items()
               if k != "switch_cooldown_seconds"}
        )
        manager = PortfolioManager(config)

        current_timestamp = 1704067200
        # Last switch was 30 min ago
        manager.last_switch_time["LINK-USDT"] = current_timestamp - (30 * 60)

        # When: checking if switch is allowed
        can_switch = manager._can_switch_strategy("LINK-USDT", current_timestamp)

        # Then: switch is blocked
        assert can_switch is False

    def test_cooldown_allows_switch_after_period(
        self,
        sample_portfolio_config: Dict,
    ) -> None:
        """Can switch strategy after cooldown period expires."""
        # Given: manager with old switch (90 min ago)
        config = PortfolioManagerConfig(
            cooldown_seconds=3600,  # 1 hour
            **{k: v for k, v in sample_portfolio_config.items()
               if k != "switch_cooldown_seconds"}
        )
        manager = PortfolioManager(config)

        current_timestamp = 1704067200
        # Last switch was 90 min ago
        manager.last_switch_time["LINK-USDT"] = current_timestamp - (90 * 60)

        # When: checking if switch is allowed
        can_switch = manager._can_switch_strategy("LINK-USDT", current_timestamp)

        # Then: switch is allowed
        assert can_switch is True

    def test_funding_overrides_cooldown(
        self,
        sample_portfolio_config: Dict,
        mock_funding_info,
    ) -> None:
        """Funding opportunity can override cooldown restriction."""
        # Given: manager with recent switch (30 min ago)
        config = PortfolioManagerConfig(
            cooldown_seconds=3600,  # 1 hour
            **{k: v for k, v in sample_portfolio_config.items()
               if k != "switch_cooldown_seconds"}
        )
        manager = PortfolioManager(config)

        current_timestamp = 1704067200
        # Last switch was 30 min ago (within cooldown)
        manager.last_switch_time["LINK-USDT"] = current_timestamp - (30 * 60)

        # But funding opportunity exists (45 min to funding, in entry window)
        mock_funding_info.rate = Decimal("0.0002")
        mock_funding_info.next_funding_utc_timestamp = current_timestamp + (45 * 60)

        # When: checking with funding opportunity
        can_switch = manager._can_switch_strategy(
            "LINK-USDT",
            current_timestamp,
            funding_opportunity=True
        )

        # Then: switch is allowed despite cooldown (funding override)
        assert can_switch is True


@pytest.mark.skipif(not IMPL_AVAILABLE, reason="Implementation not yet available")
class TestDeploymentModeConfig:
    """Tests for deployment_mode configuration (SHADOW-01, SHADOW-02)."""

    def test_deployment_mode_defaults_to_shadow(
        self,
        sample_portfolio_config: Dict,
    ) -> None:
        """deployment_mode should default to 'shadow' (safe default)."""
        # Given: minimal config without deployment_mode
        config = PortfolioManagerConfig(**sample_portfolio_config)

        # Then: deployment_mode defaults to 'shadow'
        assert config.deployment_mode == 'shadow'

    def test_deployment_mode_accepts_valid_values(
        self,
        sample_portfolio_config: Dict,
    ) -> None:
        """deployment_mode should accept 'shadow', 'testnet', 'live'."""
        # Test each valid value
        for mode in ['shadow', 'testnet', 'live']:
            config = PortfolioManagerConfig(
                deployment_mode=mode,
                **sample_portfolio_config
            )
            assert config.deployment_mode == mode

    def test_deployment_mode_rejects_invalid_values(
        self,
        sample_portfolio_config: Dict,
    ) -> None:
        """Invalid deployment_mode should raise ValidationError."""
        from pydantic import ValidationError

        # Given: invalid deployment_mode
        with pytest.raises(ValidationError):
            PortfolioManagerConfig(
                deployment_mode='invalid',
                **sample_portfolio_config
            )


@pytest.mark.skipif(not IMPL_AVAILABLE, reason="Implementation not yet available")
class TestFormatStatusShadowMode:
    """Tests for format_status shadow mode indicator."""

    def test_format_status_shows_shadow_indicator(
        self,
        sample_portfolio_config: Dict,
    ) -> None:
        """format_status should show [SHADOW MODE] when deployment_mode is 'shadow'."""
        # Given: manager in shadow mode
        config = PortfolioManagerConfig(
            deployment_mode='shadow',
            **sample_portfolio_config
        )
        manager = PortfolioManager(config)

        # When: getting status
        status = manager.format_status()

        # Then: status contains [SHADOW MODE] indicator
        assert "[SHADOW MODE]" in status

    def test_format_status_no_indicator_testnet(
        self,
        sample_portfolio_config: Dict,
    ) -> None:
        """format_status should NOT show [SHADOW MODE] when deployment_mode is 'testnet'."""
        # Given: manager in testnet mode
        config = PortfolioManagerConfig(
            deployment_mode='testnet',
            **sample_portfolio_config
        )
        manager = PortfolioManager(config)

        # When: getting status
        status = manager.format_status()

        # Then: status does NOT contain [SHADOW MODE]
        assert "[SHADOW MODE]" not in status

    def test_format_status_no_indicator_live(
        self,
        sample_portfolio_config: Dict,
    ) -> None:
        """format_status should NOT show [SHADOW MODE] when deployment_mode is 'live'."""
        # Given: manager in live mode
        config = PortfolioManagerConfig(
            deployment_mode='live',
            **sample_portfolio_config
        )
        manager = PortfolioManager(config)

        # When: getting status
        status = manager.format_status()

        # Then: status does NOT contain [SHADOW MODE]
        assert "[SHADOW MODE]" not in status


@pytest.mark.skipif(not IMPL_AVAILABLE, reason="Implementation not yet available")
class TestFormatStatusNetworkIndicator:
    """Tests for format_status network indicator (DEPLOY-01).

    Per CONTEXT.md:
    - Status display format: `[MAINNET - LIVE] 5 symbols | Balance: $4,532.00`
    - Show network prominently in CLI status: `[MAINNET - LIVE]` or `[TESTNET]`
    """

    def test_format_status_shows_mainnet_live_indicator(
        self,
        sample_portfolio_config: Dict,
    ) -> None:
        """format_status shows '[MAINNET - LIVE]' when deployment_mode='live'."""
        # Given: manager in live mode
        config = PortfolioManagerConfig(
            deployment_mode='live',
            **sample_portfolio_config
        )
        manager = PortfolioManager(config)

        # When: getting status
        status = manager.format_status()

        # Then: status contains [MAINNET - LIVE] indicator
        assert "[MAINNET - LIVE]" in status

    def test_format_status_shows_testnet_indicator(
        self,
        sample_portfolio_config: Dict,
    ) -> None:
        """format_status shows '[TESTNET]' when deployment_mode='testnet'."""
        # Given: manager in testnet mode
        config = PortfolioManagerConfig(
            deployment_mode='testnet',
            **sample_portfolio_config
        )
        manager = PortfolioManager(config)

        # When: getting status
        status = manager.format_status()

        # Then: status contains [TESTNET] indicator
        assert "[TESTNET]" in status

    def test_format_status_live_shows_symbol_count(
        self,
        sample_portfolio_config: Dict,
    ) -> None:
        """format_status in live mode shows symbol count."""
        # Given: manager in live mode with 5 symbols
        config = PortfolioManagerConfig(
            deployment_mode='live',
            **sample_portfolio_config
        )
        manager = PortfolioManager(config)

        # When: getting status
        status = manager.format_status()

        # Then: status includes symbol count
        # "5 symbols" should appear in status
        assert "5 symbols" in status

    def test_format_status_live_indicator_is_prominent(
        self,
        sample_portfolio_config: Dict,
    ) -> None:
        """format_status shows [MAINNET - LIVE] at top of output with separator."""
        # Given: manager in live mode
        config = PortfolioManagerConfig(
            deployment_mode='live',
            **sample_portfolio_config
        )
        manager = PortfolioManager(config)

        # When: getting status
        status = manager.format_status()

        # Then: [MAINNET - LIVE] appears early in output (first 3 lines)
        lines = status.strip().split('\n')
        top_lines = '\n'.join(lines[:3])
        assert "[MAINNET - LIVE]" in top_lines

    def test_format_status_testnet_indicator_is_prominent(
        self,
        sample_portfolio_config: Dict,
    ) -> None:
        """format_status shows [TESTNET] at top of output with separator."""
        # Given: manager in testnet mode
        config = PortfolioManagerConfig(
            deployment_mode='testnet',
            **sample_portfolio_config
        )
        manager = PortfolioManager(config)

        # When: getting status
        status = manager.format_status()

        # Then: [TESTNET] appears early in output (first 3 lines)
        lines = status.strip().split('\n')
        top_lines = '\n'.join(lines[:3])
        assert "[TESTNET]" in top_lines

    def test_format_status_shadow_mode_preserved(
        self,
        sample_portfolio_config: Dict,
    ) -> None:
        """format_status still shows [SHADOW MODE] correctly (existing behavior)."""
        # Given: manager in shadow mode
        config = PortfolioManagerConfig(
            deployment_mode='shadow',
            **sample_portfolio_config
        )
        manager = PortfolioManager(config)

        # When: getting status
        status = manager.format_status()

        # Then: status contains [SHADOW MODE] indicator (existing behavior)
        assert "[SHADOW MODE]" in status
        # And does NOT contain [MAINNET - LIVE] or [TESTNET]
        assert "[MAINNET - LIVE]" not in status
        assert "[TESTNET]" not in status
