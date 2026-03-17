"""
Tests for the ShadowSignal SQLAlchemy ORM model.

Tests cover:
- Model instantiation with all required fields
- Inheritance from HummingbotBase
- JSON column support for complex data
- BigInteger timestamp for millisecond precision
- Index definitions for query performance
"""
import unittest

from sqlalchemy import BigInteger, create_engine, inspect
from sqlalchemy.orm import sessionmaker

from hummingbot.model import HummingbotBase
from hummingbot.model.shadow_signal import ShadowSignal


class TestShadowSignalModel(unittest.TestCase):
    """Test ShadowSignal ORM model structure and behavior."""

    def test_inherits_from_hummingbot_base(self):
        """ShadowSignal must inherit from HummingbotBase for auto table creation."""
        # Check that ShadowSignal is registered with the HummingbotBase metadata
        self.assertIn("ShadowSignals", HummingbotBase.metadata.tables)
        # Check that __tablename__ is set
        self.assertEqual(ShadowSignal.__tablename__, "ShadowSignals")

    def test_instantiation_with_all_required_fields(self):
        """ShadowSignal can be instantiated with all required fields."""
        signal = ShadowSignal(
            id="test-signal-001",
            timestamp=1710590400123,  # Millisecond precision
            controller_id="regime_flex_v1",
            trading_pair="BTC-USDT",
            signal_type="long",
            signal_strength=0.85,
            entry_price=65000.50,
            stop_loss_price=63000.00,
            take_profit_price=68000.00,
            bid_price=65000.00,
            ask_price=65001.00,
            spread_bps=1.54,
            ideal_fill_price=65000.50,
            estimated_fill_price=65032.75,
            slippage_pct=0.05,
            fill_probability=0.75,
            indicators_raw={"rsi": 42.3, "macd_hist": 0.0023, "bbp": 0.85},
            indicators_interpreted={"rsi": "bullish", "macd": "neutral", "bb": "bullish"},
            mtf_data={"5m": {"rsi": 42}, "1h": {"trend": "up"}, "4h": {"direction": "long"}},
            adx_value=28.5,
            atr_value=1250.75,
            regime="trending",
            order_book_depth={
                "bids": [[64999.0, 1.5], [64998.0, 2.0], [64997.0, 0.8], [64996.0, 1.2], [64995.0, 3.0]],
                "asks": [[65001.0, 1.2], [65002.0, 1.8], [65003.0, 0.5], [65004.0, 2.5], [65005.0, 1.0]]
            },
            position_size_quote=500.0,
            kelly_fraction=0.15,
            mtf_multiplier=1.2
        )

        self.assertEqual(signal.id, "test-signal-001")
        self.assertEqual(signal.timestamp, 1710590400123)
        self.assertEqual(signal.controller_id, "regime_flex_v1")
        self.assertEqual(signal.trading_pair, "BTC-USDT")
        self.assertEqual(signal.signal_type, "long")
        self.assertAlmostEqual(signal.signal_strength, 0.85)
        self.assertAlmostEqual(signal.entry_price, 65000.50)
        self.assertAlmostEqual(signal.stop_loss_price, 63000.00)
        self.assertAlmostEqual(signal.take_profit_price, 68000.00)
        self.assertAlmostEqual(signal.bid_price, 65000.00)
        self.assertAlmostEqual(signal.ask_price, 65001.00)
        self.assertAlmostEqual(signal.spread_bps, 1.54)
        self.assertAlmostEqual(signal.ideal_fill_price, 65000.50)
        self.assertAlmostEqual(signal.estimated_fill_price, 65032.75)
        self.assertAlmostEqual(signal.slippage_pct, 0.05)
        self.assertAlmostEqual(signal.fill_probability, 0.75)
        self.assertEqual(signal.indicators_raw["rsi"], 42.3)
        self.assertEqual(signal.indicators_interpreted["rsi"], "bullish")
        self.assertEqual(signal.mtf_data["1h"]["trend"], "up")
        self.assertAlmostEqual(signal.adx_value, 28.5)
        self.assertAlmostEqual(signal.atr_value, 1250.75)
        self.assertEqual(signal.regime, "trending")
        self.assertEqual(len(signal.order_book_depth["bids"]), 5)
        self.assertEqual(len(signal.order_book_depth["asks"]), 5)
        self.assertAlmostEqual(signal.position_size_quote, 500.0)
        self.assertAlmostEqual(signal.kelly_fraction, 0.15)
        self.assertAlmostEqual(signal.mtf_multiplier, 1.2)

    def test_json_columns_accept_dict(self):
        """JSON columns must accept dict values for complex data storage."""
        indicators_raw = {"rsi": 42.3, "macd_hist": 0.0023, "bbp": 0.85}
        indicators_interpreted = {"rsi": "bullish", "macd": "neutral", "bb": "bullish"}
        mtf_data = {"5m": {"rsi": 42}, "1h": {"trend": "up"}, "4h": {"direction": "long"}}
        order_book_depth = {
            "bids": [[64999.0, 1.5], [64998.0, 2.0]],
            "asks": [[65001.0, 1.2], [65002.0, 1.8]]
        }

        signal = ShadowSignal(
            id="test-json-001",
            timestamp=1710590400123,
            controller_id="test_controller",
            trading_pair="ETH-USDT",
            signal_type="short",
            signal_strength=0.65,
            entry_price=3500.00,
            stop_loss_price=3600.00,
            take_profit_price=3300.00,
            bid_price=3499.50,
            ask_price=3500.50,
            spread_bps=2.86,
            ideal_fill_price=3500.00,
            estimated_fill_price=3498.25,
            slippage_pct=0.05,
            fill_probability=0.80,
            indicators_raw=indicators_raw,
            indicators_interpreted=indicators_interpreted,
            mtf_data=mtf_data,
            adx_value=22.0,
            atr_value=85.50,
            regime="ranging",
            order_book_depth=order_book_depth,
            position_size_quote=1000.0,
            kelly_fraction=None,
            mtf_multiplier=None
        )

        # JSON columns should store and retrieve dict data correctly
        self.assertIsInstance(signal.indicators_raw, dict)
        self.assertIsInstance(signal.indicators_interpreted, dict)
        self.assertIsInstance(signal.mtf_data, dict)
        self.assertIsInstance(signal.order_book_depth, dict)
        self.assertEqual(signal.indicators_raw, indicators_raw)
        self.assertEqual(signal.indicators_interpreted, indicators_interpreted)
        self.assertEqual(signal.mtf_data, mtf_data)
        self.assertEqual(signal.order_book_depth, order_book_depth)

    def test_timestamp_column_is_biginteger(self):
        """Timestamp column must be BigInteger for millisecond precision storage."""
        mapper = inspect(ShadowSignal)
        timestamp_col = mapper.columns["timestamp"]
        self.assertIsInstance(timestamp_col.type, BigInteger)

    def test_table_has_required_indexes(self):
        """Table must have indexes on timestamp, trading_pair, signal_type, controller_id."""
        table_args = ShadowSignal.__table_args__

        # Collect index names
        index_names = set()
        for arg in table_args:
            if hasattr(arg, 'name'):
                index_names.add(arg.name)

        # Check required indexes exist
        self.assertIn("ss_timestamp", index_names)
        self.assertIn("ss_trading_pair", index_names)
        self.assertIn("ss_signal_type", index_names)
        self.assertIn("ss_controller_id", index_names)

    def test_optional_fields_accept_none(self):
        """Optional fields (kelly_fraction, mtf_multiplier) can be None."""
        signal = ShadowSignal(
            id="test-optional-001",
            timestamp=1710590400123,
            controller_id="test_controller",
            trading_pair="LINK-USDT",
            signal_type="long",
            signal_strength=0.70,
            entry_price=15.50,
            stop_loss_price=14.50,
            take_profit_price=17.00,
            bid_price=15.48,
            ask_price=15.52,
            spread_bps=2.58,
            ideal_fill_price=15.50,
            estimated_fill_price=15.51,
            slippage_pct=0.10,
            fill_probability=0.85,
            indicators_raw={"rsi": 55.0},
            indicators_interpreted={"rsi": "neutral"},
            mtf_data={"5m": {}},
            adx_value=18.0,
            atr_value=0.45,
            regime="ranging",
            order_book_depth={"bids": [], "asks": []},
            position_size_quote=200.0,
            kelly_fraction=None,
            mtf_multiplier=None
        )

        self.assertIsNone(signal.kelly_fraction)
        self.assertIsNone(signal.mtf_multiplier)


class TestShadowSignalDatabase(unittest.TestCase):
    """Test ShadowSignal persistence with SQLite in-memory database."""

    @classmethod
    def setUpClass(cls):
        """Create in-memory database and tables."""
        cls.engine = create_engine("sqlite:///:memory:")
        HummingbotBase.metadata.create_all(cls.engine)
        cls.Session = sessionmaker(bind=cls.engine)

    def test_persist_and_retrieve_signal(self):
        """ShadowSignal can be persisted to and retrieved from database."""
        session = self.Session()

        signal = ShadowSignal(
            id="persist-test-001",
            timestamp=1710590400123,
            controller_id="regime_flex_v1",
            trading_pair="BTC-USDT",
            signal_type="long",
            signal_strength=0.85,
            entry_price=65000.50,
            stop_loss_price=63000.00,
            take_profit_price=68000.00,
            bid_price=65000.00,
            ask_price=65001.00,
            spread_bps=1.54,
            ideal_fill_price=65000.50,
            estimated_fill_price=65032.75,
            slippage_pct=0.05,
            fill_probability=0.75,
            indicators_raw={"rsi": 42.3, "macd_hist": 0.0023},
            indicators_interpreted={"rsi": "bullish", "macd": "neutral"},
            mtf_data={"5m": {"rsi": 42}, "1h": {"trend": "up"}},
            adx_value=28.5,
            atr_value=1250.75,
            regime="trending",
            order_book_depth={"bids": [[64999.0, 1.5]], "asks": [[65001.0, 1.2]]},
            position_size_quote=500.0,
            kelly_fraction=0.15,
            mtf_multiplier=1.2
        )

        session.add(signal)
        session.commit()

        # Retrieve and verify
        retrieved = session.query(ShadowSignal).filter_by(id="persist-test-001").first()
        self.assertIsNotNone(retrieved)
        self.assertEqual(retrieved.timestamp, 1710590400123)
        self.assertEqual(retrieved.trading_pair, "BTC-USDT")
        self.assertEqual(retrieved.signal_type, "long")
        self.assertEqual(retrieved.indicators_raw["rsi"], 42.3)
        self.assertEqual(retrieved.mtf_data["1h"]["trend"], "up")

        session.close()

    def test_query_by_index_columns(self):
        """Queries on indexed columns (timestamp, trading_pair, signal_type) work."""
        session = self.Session()

        # Add multiple signals for querying
        signals = [
            ShadowSignal(
                id="query-test-001",
                timestamp=1710590400000,
                controller_id="test",
                trading_pair="BTC-USDT",
                signal_type="long",
                signal_strength=0.8,
                entry_price=65000.0,
                stop_loss_price=63000.0,
                take_profit_price=68000.0,
                bid_price=65000.0,
                ask_price=65001.0,
                spread_bps=1.5,
                ideal_fill_price=65000.0,
                estimated_fill_price=65032.5,
                slippage_pct=0.05,
                fill_probability=0.75,
                indicators_raw={},
                indicators_interpreted={},
                mtf_data={},
                adx_value=25.0,
                atr_value=1200.0,
                regime="trending",
                order_book_depth={"bids": [], "asks": []},
                position_size_quote=500.0,
                kelly_fraction=None,
                mtf_multiplier=None
            ),
            ShadowSignal(
                id="query-test-002",
                timestamp=1710590410000,
                controller_id="test",
                trading_pair="ETH-USDT",
                signal_type="short",
                signal_strength=0.7,
                entry_price=3500.0,
                stop_loss_price=3600.0,
                take_profit_price=3300.0,
                bid_price=3500.0,
                ask_price=3501.0,
                spread_bps=2.5,
                ideal_fill_price=3500.0,
                estimated_fill_price=3498.25,
                slippage_pct=0.05,
                fill_probability=0.80,
                indicators_raw={},
                indicators_interpreted={},
                mtf_data={},
                adx_value=20.0,
                atr_value=80.0,
                regime="ranging",
                order_book_depth={"bids": [], "asks": []},
                position_size_quote=1000.0,
                kelly_fraction=None,
                mtf_multiplier=None
            ),
        ]

        for s in signals:
            session.add(s)
        session.commit()

        # Query by trading_pair
        btc_signals = session.query(ShadowSignal).filter_by(trading_pair="BTC-USDT").all()
        self.assertEqual(len(btc_signals), 2)  # Including persist-test-001

        # Query by signal_type
        short_signals = session.query(ShadowSignal).filter_by(signal_type="short").all()
        self.assertEqual(len(short_signals), 1)
        self.assertEqual(short_signals[0].trading_pair, "ETH-USDT")

        # Query by timestamp range
        recent_signals = session.query(ShadowSignal).filter(
            ShadowSignal.timestamp >= 1710590405000
        ).all()
        self.assertEqual(len(recent_signals), 1)
        self.assertEqual(recent_signals[0].id, "query-test-002")

        session.close()


if __name__ == "__main__":
    unittest.main()
