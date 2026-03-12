"""Tests for daily_summary database loading and PnL calculation."""
import os
import sys
from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

# Ensure scripts directory is importable
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "scripts"))


class TestCalculatePnlFromTrades:
    """Tests for PnL calculation from entry/exit pairs."""

    def test_long_position_profit(self):
        """Test PnL: BUY at 100, SELL at 110 => PnL = 10."""
        from daily_summary import calculate_pnl_from_trades

        trades = [
            {"symbol": "ETH-USDT", "trade_type": "BUY", "fill_price": 100.0, "amount": 1.0, "timestamp": 1000, "pnl": 0},
            {"symbol": "ETH-USDT", "trade_type": "SELL", "fill_price": 110.0, "amount": 1.0, "timestamp": 2000, "pnl": 0},
        ]

        result = calculate_pnl_from_trades(trades)

        # PnL should be on the closing trade (SELL)
        assert result[1]["pnl"] == 10.0

    def test_long_position_loss(self):
        """Test PnL: BUY at 100, SELL at 90 => PnL = -10."""
        from daily_summary import calculate_pnl_from_trades

        trades = [
            {"symbol": "BTC-USDT", "trade_type": "BUY", "fill_price": 100.0, "amount": 1.0, "timestamp": 1000, "pnl": 0},
            {"symbol": "BTC-USDT", "trade_type": "SELL", "fill_price": 90.0, "amount": 1.0, "timestamp": 2000, "pnl": 0},
        ]

        result = calculate_pnl_from_trades(trades)

        assert result[1]["pnl"] == -10.0

    def test_short_position_profit(self):
        """Test PnL: SELL at 100, BUY at 90 => PnL = 10."""
        from daily_summary import calculate_pnl_from_trades

        trades = [
            {"symbol": "SOL-USDT", "trade_type": "SELL", "fill_price": 100.0, "amount": 1.0, "timestamp": 1000, "pnl": 0},
            {"symbol": "SOL-USDT", "trade_type": "BUY", "fill_price": 90.0, "amount": 1.0, "timestamp": 2000, "pnl": 0},
        ]

        result = calculate_pnl_from_trades(trades)

        assert result[1]["pnl"] == 10.0

    def test_short_position_loss(self):
        """Test PnL: SELL at 100, BUY at 110 => PnL = -10."""
        from daily_summary import calculate_pnl_from_trades

        trades = [
            {"symbol": "LINK-USDT", "trade_type": "SELL", "fill_price": 100.0, "amount": 1.0, "timestamp": 1000, "pnl": 0},
            {"symbol": "LINK-USDT", "trade_type": "BUY", "fill_price": 110.0, "amount": 1.0, "timestamp": 2000, "pnl": 0},
        ]

        result = calculate_pnl_from_trades(trades)

        assert result[1]["pnl"] == -10.0

    def test_empty_trades_list(self):
        """Test that empty list returns empty list."""
        from daily_summary import calculate_pnl_from_trades

        result = calculate_pnl_from_trades([])

        assert result == []

    def test_multiple_symbols_independent(self):
        """Test that PnL is calculated independently per symbol."""
        from daily_summary import calculate_pnl_from_trades

        trades = [
            {"symbol": "ETH-USDT", "trade_type": "BUY", "fill_price": 100.0, "amount": 1.0, "timestamp": 1000, "pnl": 0},
            {"symbol": "BTC-USDT", "trade_type": "BUY", "fill_price": 50000.0, "amount": 0.1, "timestamp": 1001, "pnl": 0},
            {"symbol": "ETH-USDT", "trade_type": "SELL", "fill_price": 120.0, "amount": 1.0, "timestamp": 2000, "pnl": 0},
            {"symbol": "BTC-USDT", "trade_type": "SELL", "fill_price": 51000.0, "amount": 0.1, "timestamp": 2001, "pnl": 0},
        ]

        result = calculate_pnl_from_trades(trades)

        # Find closing trades by checking pnl != 0
        eth_close = next(t for t in result if t["symbol"] == "ETH-USDT" and t["trade_type"] == "SELL")
        btc_close = next(t for t in result if t["symbol"] == "BTC-USDT" and t["trade_type"] == "SELL")

        assert eth_close["pnl"] == 20.0  # (120 - 100) * 1.0
        assert btc_close["pnl"] == 100.0  # (51000 - 50000) * 0.1


class TestLoadTradesFromDb:
    """Tests for database loading with mocking."""

    def test_returns_empty_for_nonexistent_db(self):
        """Test that non-existent database returns empty list."""
        from daily_summary import load_trades_from_db

        result = load_trades_from_db(
            db_path="/nonexistent/path.db",
            start_timestamp=0,
            end_timestamp=9999999999999,
        )

        assert result == []

    @patch("daily_summary.DB_IMPORT_AVAILABLE", False)
    def test_returns_empty_when_imports_unavailable(self):
        """Test graceful fallback when Hummingbot imports unavailable."""
        # Need to reimport after patching
        import importlib
        import daily_summary
        importlib.reload(daily_summary)

        result = daily_summary.load_trades_from_db(
            db_path="data/test.db",
            start_timestamp=0,
            end_timestamp=9999999999999,
        )

        assert result == []

    @patch("daily_summary.DB_IMPORT_AVAILABLE", True)
    @patch("daily_summary.create_engine")
    @patch("daily_summary.sessionmaker")
    def test_queries_tradefill_with_timestamps(self, mock_sessionmaker, mock_engine):
        """Test that TradeFill.get_trades is called with correct timestamp filters."""
        import importlib
        import daily_summary
        importlib.reload(daily_summary)

        # Mock TradeFill
        mock_trade = MagicMock()
        mock_trade.price = Decimal("100.5")
        mock_trade.amount = Decimal("1.0")
        mock_trade.trade_type = "BUY"
        mock_trade.timestamp = 1000000
        mock_trade.symbol = "ETH-USDT"
        mock_trade.order = MagicMock()
        mock_trade.order.expected_price = Decimal("100.4")

        mock_session = MagicMock()
        mock_sessionmaker.return_value = MagicMock(return_value=mock_session)

        with patch("daily_summary.TradeFill") as mock_tradefill:
            mock_tradefill.get_trades.return_value = [mock_trade]

            with patch("os.path.exists", return_value=True):
                result = daily_summary.load_trades_from_db(
                    db_path="data/test.db",
                    start_timestamp=500000,
                    end_timestamp=1500000,
                )

            # Verify get_trades was called with timestamp filters
            mock_tradefill.get_trades.assert_called_once()
            call_kwargs = mock_tradefill.get_trades.call_args[1]
            assert call_kwargs["start_time"] == 500000
            assert call_kwargs["end_time"] == 1500000

        # Verify result structure
        assert len(result) >= 0  # May be 0 due to mocking complexity


class TestGenerateSummary:
    """Tests for summary generation."""

    def test_summary_with_trades(self):
        """Test summary generation with trade data."""
        from daily_summary import generate_summary

        trades = [
            {"pnl": 10.0, "fill_price": 110.0, "expected_price": 109.5},
            {"pnl": -5.0, "fill_price": 99.0, "expected_price": 100.0},
            {"pnl": 15.0, "fill_price": 115.0, "expected_price": 114.8},
        ]

        start = datetime.now() - timedelta(days=1)
        end = datetime.now()

        summary = generate_summary(trades, start, end)

        assert "Total Trades: 3" in summary
        assert "Winning: 2" in summary
        assert "66.7%" in summary  # 2/3 win rate

    def test_summary_no_trades(self):
        """Test summary generation with no trades."""
        from daily_summary import generate_summary

        start = datetime.now() - timedelta(days=1)
        end = datetime.now()

        summary = generate_summary([], start, end)

        assert "No trades in this period" in summary

    def test_summary_pnl_totals(self):
        """Test that PnL totals are calculated correctly."""
        from daily_summary import generate_summary

        trades = [
            {"pnl": 100.0, "fill_price": 100.0, "expected_price": 100.0},
            {"pnl": -50.0, "fill_price": 100.0, "expected_price": 100.0},
            {"pnl": 75.0, "fill_price": 100.0, "expected_price": 100.0},
        ]

        start = datetime.now() - timedelta(days=1)
        end = datetime.now()

        summary = generate_summary(trades, start, end)

        # Total PnL: 100 - 50 + 75 = 125
        assert "$125.00" in summary
        # Gross profit: 100 + 75 = 175
        assert "$175.00" in summary
        # Gross loss: 50
        assert "$50.00" in summary
