"""Tests for FundingRateV1 controller - covers STRAT-04."""
from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from test.controllers.portfolio_management.conftest import MockFundingInfo


class TestFundingRateV1RateThreshold:
    """Test rate threshold logic for funding rate arbitrage."""

    def test_rate_below_threshold_returns_false(self):
        """Rate < 0.01% should return is_rate_profitable=False."""
        from controllers.portfolio_management.funding_rate_v1 import (
            FundingRateV1Config,
            FundingRateV1Controller,
        )

        config = FundingRateV1Config()
        controller = FundingRateV1Controller(config)

        # Rate is 0.005% (below 0.01% threshold)
        mock_funding_info_low_rate = MockFundingInfo(rate=Decimal("0.00005"))
        result = controller.is_rate_profitable(mock_funding_info_low_rate)

        assert result is False, "Rate below threshold should return False"

    def test_rate_at_threshold_returns_true(self):
        """Rate >= 0.01% should return is_rate_profitable=True."""
        from controllers.portfolio_management.funding_rate_v1 import (
            FundingRateV1Config,
            FundingRateV1Controller,
        )

        config = FundingRateV1Config()
        controller = FundingRateV1Controller(config)

        # Rate is exactly 0.01% = 0.0001
        mock_funding_info = MockFundingInfo(rate=Decimal("0.0001"))
        result = controller.is_rate_profitable(mock_funding_info)

        assert result is True, "Rate at threshold should return True"

    def test_rate_above_threshold_returns_true(self):
        """Rate > 0.01% should return is_rate_profitable=True."""
        from controllers.portfolio_management.funding_rate_v1 import (
            FundingRateV1Config,
            FundingRateV1Controller,
        )

        config = FundingRateV1Config()
        controller = FundingRateV1Controller(config)

        # Rate is 0.02% (above 0.01% threshold)
        mock_funding_info_high_rate = MockFundingInfo(rate=Decimal("0.0002"))
        result = controller.is_rate_profitable(mock_funding_info_high_rate)

        assert result is True, "Rate above threshold should return True"

    def test_negative_rate_uses_absolute_value(self):
        """Negative rate should use absolute value for threshold check."""
        from controllers.portfolio_management.funding_rate_v1 import (
            FundingRateV1Config,
            FundingRateV1Controller,
        )

        config = FundingRateV1Config()
        controller = FundingRateV1Controller(config)

        # Rate is -0.01% (absolute value at threshold)
        mock_funding_info_negative = MockFundingInfo(rate=Decimal("-0.0001"))
        result = controller.is_rate_profitable(mock_funding_info_negative)

        assert result is True, "Negative rate should use absolute value"


class TestFundingRateV1EntryTiming:
    """Test entry timing window logic."""

    def test_45_min_before_funding_in_window(self):
        """45 minutes before funding should return in_entry_window=True."""
        from controllers.portfolio_management.funding_rate_v1 import (
            FundingRateV1Config,
            FundingRateV1Controller,
        )

        config = FundingRateV1Config()
        controller = FundingRateV1Controller(config)

        # next_funding_utc = base + 45 min
        next_funding_utc = 1704067200 + (45 * 60)
        mock_funding_info = MockFundingInfo(next_funding_utc_timestamp=next_funding_utc)

        # Set current time to 45 min before funding
        current_timestamp = next_funding_utc - (45 * 60)

        result = controller.is_in_entry_window(mock_funding_info, current_timestamp)

        assert result is True, "45 min before funding should be in entry window"

    def test_10_min_before_funding_not_in_window(self):
        """10 minutes before funding should return in_entry_window=False (too late)."""
        from controllers.portfolio_management.funding_rate_v1 import (
            FundingRateV1Config,
            FundingRateV1Controller,
        )

        config = FundingRateV1Config()
        controller = FundingRateV1Controller(config)

        next_funding_utc = 1704067200 + (60 * 60)
        mock_funding_info = MockFundingInfo(next_funding_utc_timestamp=next_funding_utc)

        # Set current time to 10 min before funding (too late)
        current_timestamp = next_funding_utc - (10 * 60)

        result = controller.is_in_entry_window(mock_funding_info, current_timestamp)

        assert result is False, "10 min before funding should NOT be in window (too late)"

    def test_90_min_before_funding_not_in_window(self):
        """90 minutes before funding should return in_entry_window=False (too early)."""
        from controllers.portfolio_management.funding_rate_v1 import (
            FundingRateV1Config,
            FundingRateV1Controller,
        )

        config = FundingRateV1Config()
        controller = FundingRateV1Controller(config)

        next_funding_utc = 1704067200 + (120 * 60)  # 2 hours out
        mock_funding_info = MockFundingInfo(next_funding_utc_timestamp=next_funding_utc)

        # Set current time to 90 min before funding (too early)
        current_timestamp = next_funding_utc - (90 * 60)

        result = controller.is_in_entry_window(mock_funding_info, current_timestamp)

        assert result is False, "90 min before funding should NOT be in window (too early)"

    def test_edge_30_min_before_funding_in_window(self):
        """30 minutes before funding (edge) should be in window."""
        from controllers.portfolio_management.funding_rate_v1 import (
            FundingRateV1Config,
            FundingRateV1Controller,
        )

        config = FundingRateV1Config()
        controller = FundingRateV1Controller(config)

        next_funding_utc = 1704067200 + (60 * 60)
        mock_funding_info = MockFundingInfo(next_funding_utc_timestamp=next_funding_utc)

        # Exactly at entry_window_end boundary
        current_timestamp = next_funding_utc - (30 * 60)

        result = controller.is_in_entry_window(mock_funding_info, current_timestamp)

        assert result is True, "30 min before (edge) should be in entry window"

    def test_edge_60_min_before_funding_in_window(self):
        """60 minutes before funding (edge) should be in window."""
        from controllers.portfolio_management.funding_rate_v1 import (
            FundingRateV1Config,
            FundingRateV1Controller,
        )

        config = FundingRateV1Config()
        controller = FundingRateV1Controller(config)

        next_funding_utc = 1704067200 + (90 * 60)  # 1.5 hours out
        mock_funding_info = MockFundingInfo(next_funding_utc_timestamp=next_funding_utc)

        # Exactly at entry_window_start boundary
        current_timestamp = next_funding_utc - (60 * 60)

        result = controller.is_in_entry_window(mock_funding_info, current_timestamp)

        assert result is True, "60 min before (edge) should be in entry window"


class TestFundingRateV1HedgeIntegration:
    """Test hedge pair creation for delta-neutral positions."""

    def test_hedge_pair_creates_two_configs(self):
        """create_hedge_pair should return 2 PositionExecutorConfigs."""
        from controllers.portfolio_management.funding_rate_v1 import (
            FundingRateV1Config,
            FundingRateV1Controller,
        )
        from hummingbot.core.data_type.common import TradeType

        config = FundingRateV1Config()
        controller = FundingRateV1Controller(config)

        perp_config, spot_config = controller.create_hedge_pair(
            trading_pair="LINK-USDT",
            amount=Decimal("100"),
            perp_side=TradeType.SELL,  # Short perp
            current_timestamp=1704067200,
        )

        assert perp_config is not None, "Perp config should be returned"
        assert spot_config is not None, "Spot config should be returned"

    def test_hedge_pair_opposite_sides(self):
        """Hedge pair should have opposite sides (perp SHORT -> spot LONG)."""
        from controllers.portfolio_management.funding_rate_v1 import (
            FundingRateV1Config,
            FundingRateV1Controller,
        )
        from hummingbot.core.data_type.common import TradeType

        config = FundingRateV1Config()
        controller = FundingRateV1Controller(config)

        perp_config, spot_config = controller.create_hedge_pair(
            trading_pair="LINK-USDT",
            amount=Decimal("100"),
            perp_side=TradeType.SELL,  # Short perp
            current_timestamp=1704067200,
        )

        assert perp_config.side == TradeType.SELL, "Perp side should be SELL"
        assert spot_config.side == TradeType.BUY, "Spot side should be BUY (opposite)"

    def test_hedge_pair_matching_amounts(self):
        """Hedge pair should have matching amounts for delta-neutral."""
        from controllers.portfolio_management.funding_rate_v1 import (
            FundingRateV1Config,
            FundingRateV1Controller,
        )
        from hummingbot.core.data_type.common import TradeType

        config = FundingRateV1Config()
        controller = FundingRateV1Controller(config)

        amount = Decimal("100")
        perp_config, spot_config = controller.create_hedge_pair(
            trading_pair="LINK-USDT",
            amount=amount,
            perp_side=TradeType.SELL,
            current_timestamp=1704067200,
        )

        assert perp_config.amount == amount, "Perp amount should match"
        assert spot_config.amount == amount, "Spot amount should match"


class TestFundingRateV1ExitLogic:
    """Test exit timing after funding payment."""

    def test_should_exit_after_funding_plus_delay(self):
        """Should exit after funding timestamp + exit_delay."""
        from controllers.portfolio_management.funding_rate_v1 import (
            FundingRateV1Config,
            FundingRateV1Controller,
        )

        config = FundingRateV1Config()
        controller = FundingRateV1Controller(config)

        last_funding_timestamp = 1704110400
        entry_timestamp = last_funding_timestamp - (45 * 60)  # Entered 45 min before
        # Current time is 2 minutes after funding
        current_timestamp = last_funding_timestamp + 120

        result = controller.should_exit_position(
            current_timestamp=current_timestamp,
            entry_timestamp=entry_timestamp,
            last_funding_timestamp=last_funding_timestamp,
        )

        assert result is True, "Should exit after funding + delay"

    def test_should_not_exit_before_funding(self):
        """Should NOT exit before funding has occurred."""
        from controllers.portfolio_management.funding_rate_v1 import (
            FundingRateV1Config,
            FundingRateV1Controller,
        )

        config = FundingRateV1Config()
        controller = FundingRateV1Controller(config)

        last_funding_timestamp = 1704110400
        entry_timestamp = last_funding_timestamp - (45 * 60)
        # Current time is still before funding
        current_timestamp = last_funding_timestamp - (10 * 60)

        result = controller.should_exit_position(
            current_timestamp=current_timestamp,
            entry_timestamp=entry_timestamp,
            last_funding_timestamp=last_funding_timestamp,
        )

        assert result is False, "Should NOT exit before funding payment"
