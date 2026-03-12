"""
TDD tests for slippage tracking (EXEC-02).

Tests expected_price column on Order model, DB migration,
and slippage calculation utility.

User Decisions (from 04-CONTEXT.md):
- Slippage calculation: Expected price (at order time) vs actual fill price
- Storage: Add expected_price column to SQLite Order table
- Alert threshold: 0.1% per trade (EXEC-02 requirement)
- Alert delivery: Log warning only (WARNING level in console/logs)
"""
import logging
import unittest
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest


class TestOrderExpectedPriceColumn(unittest.TestCase):
    """Test Order model has expected_price column."""

    def test_order_has_expected_price_attribute(self):
        """Order model should have expected_price column."""
        from hummingbot.model.order import Order

        # Check the column exists
        column_names = [c.name for c in Order.__table__.columns]
        assert "expected_price" in column_names, "expected_price column missing from Order model"

    def test_expected_price_is_nullable(self):
        """expected_price should be nullable for existing orders."""
        from hummingbot.model.order import Order

        expected_price_col = Order.__table__.columns["expected_price"]
        assert expected_price_col.nullable is True, "expected_price should be nullable"

    def test_expected_price_type_is_decimal(self):
        """expected_price should be SqliteDecimal type."""
        from hummingbot.model.order import Order

        expected_price_col = Order.__table__.columns["expected_price"]
        # SqliteDecimal wraps BigInteger internally
        assert expected_price_col.type.__class__.__name__ in ("SqliteDecimal", "BigInteger")


class TestAddExpectedPriceColumnMigration(unittest.TestCase):
    """Test DB migration for expected_price column."""

    def test_migration_class_exists(self):
        """AddExpectedPriceColumn migration should exist."""
        from hummingbot.model.db_migration.transformations import AddExpectedPriceColumn

        # Migration requires a migrator argument
        mock_migrator = MagicMock()
        migration = AddExpectedPriceColumn(mock_migrator)
        assert migration is not None

    def test_migration_name(self):
        """Migration should have correct name property."""
        from hummingbot.model.db_migration.transformations import AddExpectedPriceColumn

        mock_migrator = MagicMock()
        migration = AddExpectedPriceColumn(mock_migrator)
        assert migration.name == "AddExpectedPriceColumn"

    def test_migration_version(self):
        """Migration should have correct to_version (YYYYMMDD format)."""
        from hummingbot.model.db_migration.transformations import AddExpectedPriceColumn

        mock_migrator = MagicMock()
        migration = AddExpectedPriceColumn(mock_migrator)
        # Should be 20260312 for March 12, 2026
        assert migration.to_version == 20260312


class TestSlippageCalculation(unittest.TestCase):
    """Test slippage calculation utility."""

    def test_calculate_slippage_basic(self):
        """Slippage = abs(fill - expected) / expected."""
        from controllers.directional_trading.slippage_tracker import calculate_slippage

        expected = Decimal("100")
        fill = Decimal("100.1")

        slippage = calculate_slippage(expected, fill)
        assert slippage == Decimal("0.001"), f"Expected 0.1% slippage, got {slippage}"

    def test_calculate_slippage_negative_direction(self):
        """Slippage should be absolute (positive)."""
        from controllers.directional_trading.slippage_tracker import calculate_slippage

        expected = Decimal("100")
        fill = Decimal("99.9")  # Below expected

        slippage = calculate_slippage(expected, fill)
        assert slippage == Decimal("0.001"), f"Expected 0.1% slippage, got {slippage}"

    def test_calculate_slippage_none_expected(self):
        """Returns 0 when expected_price is None."""
        from controllers.directional_trading.slippage_tracker import calculate_slippage

        slippage = calculate_slippage(None, Decimal("100"))
        assert slippage == Decimal("0"), f"Expected 0 slippage for None, got {slippage}"

    def test_calculate_slippage_zero_expected(self):
        """Returns 0 when expected_price is 0."""
        from controllers.directional_trading.slippage_tracker import calculate_slippage

        slippage = calculate_slippage(Decimal("0"), Decimal("100"))
        assert slippage == Decimal("0"), f"Expected 0 slippage for zero, got {slippage}"

    def test_slippage_alert_threshold_constant(self):
        """SLIPPAGE_ALERT_THRESHOLD should be 0.1% (0.001)."""
        from controllers.directional_trading.slippage_tracker import SLIPPAGE_ALERT_THRESHOLD

        assert SLIPPAGE_ALERT_THRESHOLD == Decimal("0.001"), f"Expected 0.001, got {SLIPPAGE_ALERT_THRESHOLD}"


class TestSlippageAlert(unittest.TestCase):
    """Test slippage alerting."""

    def test_warning_logged_when_exceeding_threshold(self):
        """WARNING should be logged when slippage > 0.1%."""
        from controllers.directional_trading.slippage_tracker import check_slippage_alert

        logger = MagicMock(spec=logging.Logger)
        expected = Decimal("100")
        fill = Decimal("100.2")  # 0.2% slippage > 0.1% threshold

        check_slippage_alert(expected, fill, "order123", "ETH-USDT", logger)

        logger.warning.assert_called_once()
        call_args = logger.warning.call_args[0][0]
        assert "ETH-USDT" in call_args
        assert "order123" in call_args

    def test_no_warning_when_below_threshold(self):
        """No WARNING when slippage <= 0.1%."""
        from controllers.directional_trading.slippage_tracker import check_slippage_alert

        logger = MagicMock(spec=logging.Logger)
        expected = Decimal("100")
        fill = Decimal("100.05")  # 0.05% slippage < 0.1% threshold

        check_slippage_alert(expected, fill, "order123", "ETH-USDT", logger)

        logger.warning.assert_not_called()


class TestSlippageSummary(unittest.TestCase):
    """Test slippage summary formatting."""

    def test_format_slippage_summary(self):
        """Summary should include avg, max, and trade count."""
        from controllers.directional_trading.slippage_tracker import format_slippage_summary

        summary = format_slippage_summary(
            total_slippage=Decimal("0.003"),
            trade_count=3,
            max_slippage=Decimal("0.002")
        )

        assert "avg=" in summary
        assert "max=" in summary
        assert "trades=3" in summary

    def test_format_slippage_summary_no_trades(self):
        """Summary handles zero trades gracefully."""
        from controllers.directional_trading.slippage_tracker import format_slippage_summary

        summary = format_slippage_summary(
            total_slippage=Decimal("0"),
            trade_count=0,
            max_slippage=Decimal("0")
        )

        assert "No trades" in summary


class TestMarketsRecorderExpectedPrice(unittest.TestCase):
    """Test markets_recorder captures expected_price."""

    @pytest.mark.skip(reason="Integration test - requires full connector setup")
    def test_did_create_order_sets_expected_price(self):
        """_did_create_order should set expected_price from evt.price."""
        # This would require full integration test setup
        pass


if __name__ == "__main__":
    unittest.main()
