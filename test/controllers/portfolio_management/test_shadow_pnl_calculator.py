"""
Unit tests for ShadowPnLCalculator.

Tests P&L calculation for shadow signals using simulated exit via 1-minute candles.
Covers all exit types: stop loss, take profit, trailing stop, time limit, and still open.
"""
import unittest

import pandas as pd

from controllers.portfolio_management.shadow_pnl_calculator import (
    ExitResult,
    ExitType,
    ShadowPnLCalculator,
    ShadowPnLResult,
)


class TestExitTypes(unittest.TestCase):
    """Test ExitType enum values."""

    def test_exit_types_exist(self):
        """Verify all expected exit types exist."""
        self.assertEqual(ExitType.STOP_LOSS.value, "STOP_LOSS")
        self.assertEqual(ExitType.TAKE_PROFIT.value, "TAKE_PROFIT")
        self.assertEqual(ExitType.TRAILING_STOP.value, "TRAILING_STOP")
        self.assertEqual(ExitType.TIME_LIMIT.value, "TIME_LIMIT")
        self.assertEqual(ExitType.STILL_OPEN.value, "STILL_OPEN")


class TestExitResult(unittest.TestCase):
    """Test ExitResult dataclass."""

    def test_exit_result_creation(self):
        """ExitResult holds exit price, type, timestamp, and holding period."""
        result = ExitResult(
            exit_price=105.0,
            exit_type=ExitType.TAKE_PROFIT,
            exit_timestamp=1710590460000,
            holding_period_minutes=5
        )
        self.assertEqual(result.exit_price, 105.0)
        self.assertEqual(result.exit_type, ExitType.TAKE_PROFIT)
        self.assertEqual(result.exit_timestamp, 1710590460000)
        self.assertEqual(result.holding_period_minutes, 5)


class TestShadowPnLResult(unittest.TestCase):
    """Test ShadowPnLResult dataclass."""

    def test_shadow_pnl_result_creation(self):
        """ShadowPnLResult holds all P&L calculation outputs."""
        result = ShadowPnLResult(
            signal_id="signal-123",
            raw_pnl=50.0,
            weighted_pnl=45.0,
            fill_probability=0.9,
            exit_type=ExitType.STOP_LOSS,
            exit_price=98.0,
            exit_timestamp=1710590520000,
            holding_period_minutes=10,
            funding_cost=0.5,
            entry_fee=2.0,
            exit_fee=4.0
        )
        self.assertEqual(result.signal_id, "signal-123")
        self.assertEqual(result.raw_pnl, 50.0)
        self.assertEqual(result.weighted_pnl, 45.0)
        self.assertEqual(result.fill_probability, 0.9)
        self.assertEqual(result.exit_type, ExitType.STOP_LOSS)
        self.assertEqual(result.exit_price, 98.0)
        self.assertEqual(result.exit_timestamp, 1710590520000)
        self.assertEqual(result.holding_period_minutes, 10)
        self.assertEqual(result.funding_cost, 0.5)
        self.assertEqual(result.entry_fee, 2.0)
        self.assertEqual(result.exit_fee, 4.0)


class TestStopLossExit(unittest.TestCase):
    """Test stop loss exit determination."""

    def setUp(self):
        """Create calculator and common test data."""
        self.calculator = ShadowPnLCalculator()
        self.base_signal = {
            "id": "test-signal-1",
            "timestamp": 1710590400000,  # Start time in ms
            "signal_type": "long",
            "estimated_fill_price": 100.0,
            "stop_loss_price": 95.0,
            "take_profit_price": 110.0,
            "fill_probability": 0.85,
            "position_size_quote": 1000.0,
            "atr_value": 2.0,
        }

    def test_stop_loss_triggers_for_long_when_low_hits_sl(self):
        """Long position: stop loss triggers when candle low <= stop_loss_price."""
        # Create candles where low hits stop loss on 3rd candle
        candles = pd.DataFrame({
            "timestamp": [
                1710590460000,  # +1 min
                1710590520000,  # +2 min
                1710590580000,  # +3 min (SL hit)
                1710590640000,  # +4 min
            ],
            "open": [100.0, 99.0, 98.0, 96.0],
            "high": [101.0, 100.0, 98.5, 97.0],
            "low": [99.0, 98.0, 94.5, 95.0],  # 94.5 < 95.0 SL
            "close": [99.5, 98.5, 96.0, 96.5],
        })

        result = self.calculator.calculate_signal_pnl(
            signal=self.base_signal,
            exit_candles=candles,
            funding_rates=[]
        )

        self.assertEqual(result.exit_type, ExitType.STOP_LOSS)
        self.assertEqual(result.exit_price, 95.0)  # Exit at SL price
        self.assertEqual(result.exit_timestamp, 1710590580000)
        self.assertEqual(result.holding_period_minutes, 3)

    def test_stop_loss_triggers_for_short_when_high_hits_sl(self):
        """Short position: stop loss triggers when candle high >= stop_loss_price."""
        signal = {
            **self.base_signal,
            "signal_type": "short",
            "stop_loss_price": 105.0,
            "take_profit_price": 90.0,  # TP below entry for short
        }
        candles = pd.DataFrame({
            "timestamp": [1710590460000, 1710590520000],
            "open": [100.0, 102.0],
            "high": [103.0, 106.0],  # 106 > 105 SL
            "low": [99.0, 101.0],    # Never hits TP at 90
            "close": [102.0, 104.0],
        })

        result = self.calculator.calculate_signal_pnl(
            signal=signal,
            exit_candles=candles,
            funding_rates=[]
        )

        self.assertEqual(result.exit_type, ExitType.STOP_LOSS)
        self.assertEqual(result.exit_price, 105.0)  # Exit at SL price


class TestTakeProfitExit(unittest.TestCase):
    """Test take profit exit determination."""

    def setUp(self):
        self.calculator = ShadowPnLCalculator()
        self.base_signal = {
            "id": "test-signal-2",
            "timestamp": 1710590400000,
            "signal_type": "long",
            "estimated_fill_price": 100.0,
            "stop_loss_price": 95.0,
            "take_profit_price": 110.0,
            "fill_probability": 0.90,
            "position_size_quote": 1000.0,
            "atr_value": 2.0,
        }

    def test_take_profit_triggers_for_long_when_high_hits_tp(self):
        """Long position: take profit triggers when candle high >= take_profit_price."""
        candles = pd.DataFrame({
            "timestamp": [1710590460000, 1710590520000, 1710590580000],
            "open": [100.0, 105.0, 108.0],
            "high": [106.0, 108.0, 112.0],  # 112 > 110 TP
            "low": [99.0, 104.0, 107.0],
            "close": [105.0, 107.0, 111.0],
        })

        result = self.calculator.calculate_signal_pnl(
            signal=self.base_signal,
            exit_candles=candles,
            funding_rates=[]
        )

        self.assertEqual(result.exit_type, ExitType.TAKE_PROFIT)
        self.assertEqual(result.exit_price, 110.0)  # Exit at TP price
        self.assertEqual(result.exit_timestamp, 1710590580000)

    def test_take_profit_triggers_for_short_when_low_hits_tp(self):
        """Short position: take profit triggers when candle low <= take_profit_price."""
        signal = {
            **self.base_signal,
            "signal_type": "short",
            "take_profit_price": 90.0,
            "stop_loss_price": 105.0,
        }
        candles = pd.DataFrame({
            "timestamp": [1710590460000, 1710590520000],
            "open": [100.0, 95.0],
            "high": [101.0, 96.0],
            "low": [94.0, 89.0],  # 89 < 90 TP
            "close": [95.0, 90.0],
        })

        result = self.calculator.calculate_signal_pnl(
            signal=signal,
            exit_candles=candles,
            funding_rates=[]
        )

        self.assertEqual(result.exit_type, ExitType.TAKE_PROFIT)
        self.assertEqual(result.exit_price, 90.0)


class TestTimeLimitExit(unittest.TestCase):
    """Test time limit exit determination."""

    def setUp(self):
        self.calculator = ShadowPnLCalculator(time_limit_minutes=5)
        self.base_signal = {
            "id": "test-signal-3",
            "timestamp": 1710590400000,
            "signal_type": "long",
            "estimated_fill_price": 100.0,
            "stop_loss_price": 90.0,  # Far away
            "take_profit_price": 150.0,  # Far away
            "fill_probability": 0.80,
            "position_size_quote": 1000.0,
            "atr_value": 2.0,
        }

    def test_time_limit_triggers_when_holding_exceeds_limit(self):
        """Time limit triggers when holding period exceeds configured limit."""
        # 10 candles, each 1 minute, but time limit is 5 minutes
        candles = pd.DataFrame({
            "timestamp": [1710590400000 + i * 60000 for i in range(1, 11)],
            "open": [100.0] * 10,
            "high": [102.0] * 10,  # Never hits TP (150)
            "low": [98.0] * 10,    # Never hits SL (90)
            "close": [101.0] * 10,
        })

        result = self.calculator.calculate_signal_pnl(
            signal=self.base_signal,
            exit_candles=candles,
            funding_rates=[]
        )

        self.assertEqual(result.exit_type, ExitType.TIME_LIMIT)
        self.assertEqual(result.holding_period_minutes, 5)
        # Exit price should be close of the time limit candle
        self.assertEqual(result.exit_price, 101.0)


class TestTrailingStopExit(unittest.TestCase):
    """Test trailing stop exit determination."""

    def setUp(self):
        # Trailing stop: activates at 2% profit, trails at 1% delta
        self.calculator = ShadowPnLCalculator(
            trailing_stop_activation_pct=0.02,  # 2%
            trailing_stop_delta_pct=0.01,       # 1%
        )
        self.base_signal = {
            "id": "test-signal-4",
            "timestamp": 1710590400000,
            "signal_type": "long",
            "estimated_fill_price": 100.0,
            "stop_loss_price": 90.0,  # Far away
            "take_profit_price": 120.0,  # Far away
            "fill_probability": 0.75,
            "position_size_quote": 1000.0,
            "atr_value": 2.0,
        }

    def test_trailing_stop_activates_then_triggers_on_pullback(self):
        """Trailing stop activates when profit exceeds threshold, then triggers on pullback."""
        # Price goes up to 103 (3% profit), then pulls back to 101 (1% from peak)
        candles = pd.DataFrame({
            "timestamp": [
                1710590460000,  # +1 min: price up
                1710590520000,  # +2 min: price higher (activates trailing)
                1710590580000,  # +3 min: peak
                1710590640000,  # +4 min: pullback (triggers trailing)
            ],
            "open": [100.0, 101.0, 102.5, 103.0],
            "high": [101.5, 102.5, 103.5, 103.2],
            "low": [99.5, 100.5, 102.0, 101.5],  # Pullback to 101.5
            "close": [101.0, 102.0, 103.0, 101.8],
        })

        result = self.calculator.calculate_signal_pnl(
            signal=self.base_signal,
            exit_candles=candles,
            funding_rates=[]
        )

        self.assertEqual(result.exit_type, ExitType.TRAILING_STOP)
        # Exit at trailing stop level (peak - delta)
        self.assertAlmostEqual(result.exit_price, 102.47, delta=0.1)

    def test_trailing_stop_does_not_activate_if_profit_never_reaches_threshold(self):
        """Trailing stop never activates if profit stays below activation threshold."""
        # Price stays around entry, never hits 2% profit
        candles = pd.DataFrame({
            "timestamp": [1710590460000, 1710590520000, 1710590580000],
            "open": [100.0, 100.5, 100.2],
            "high": [100.8, 101.0, 100.5],  # Max 1% profit, not 2%
            "low": [99.5, 99.8, 99.0],
            "close": [100.5, 100.0, 99.5],
        })

        # With far SL/TP and 3-min time limit, should hit time limit
        calculator = ShadowPnLCalculator(
            trailing_stop_activation_pct=0.02,
            trailing_stop_delta_pct=0.01,
            time_limit_minutes=3
        )

        result = calculator.calculate_signal_pnl(
            signal=self.base_signal,
            exit_candles=candles,
            funding_rates=[]
        )

        self.assertEqual(result.exit_type, ExitType.TIME_LIMIT)


class TestStillOpenPosition(unittest.TestCase):
    """Test handling of positions that remain open."""

    def setUp(self):
        # No time limit
        self.calculator = ShadowPnLCalculator(time_limit_minutes=None)
        self.base_signal = {
            "id": "test-signal-5",
            "timestamp": 1710590400000,
            "signal_type": "long",
            "estimated_fill_price": 100.0,
            "stop_loss_price": 80.0,  # Very far
            "take_profit_price": 150.0,  # Very far
            "fill_probability": 0.70,
            "position_size_quote": 1000.0,
            "atr_value": 2.0,
        }

    def test_still_open_when_no_barrier_hits(self):
        """Returns STILL_OPEN when position is still open after all candles processed."""
        candles = pd.DataFrame({
            "timestamp": [1710590460000, 1710590520000, 1710590580000],
            "open": [100.0, 101.0, 102.0],
            "high": [102.0, 103.0, 104.0],  # Never hits TP (150)
            "low": [99.0, 100.0, 101.0],    # Never hits SL (80)
            "close": [101.0, 102.0, 103.0],
        })

        result = self.calculator.calculate_signal_pnl(
            signal=self.base_signal,
            exit_candles=candles,
            funding_rates=[]
        )

        self.assertEqual(result.exit_type, ExitType.STILL_OPEN)
        self.assertEqual(result.exit_price, 103.0)  # Last candle close
        self.assertEqual(result.holding_period_minutes, 3)


class TestPnLCalculation(unittest.TestCase):
    """Test raw P&L calculation logic."""

    def setUp(self):
        self.calculator = ShadowPnLCalculator(time_limit_minutes=5)

    def test_raw_pnl_long_profitable(self):
        """Long profitable trade: raw P&L = (exit - entry) / entry * position_size."""
        signal = {
            "id": "pnl-test-1",
            "timestamp": 1710590400000,
            "signal_type": "long",
            "estimated_fill_price": 100.0,
            "stop_loss_price": 90.0,
            "take_profit_price": 110.0,
            "fill_probability": 1.0,  # 100% for easy calculation
            "position_size_quote": 1000.0,
            "atr_value": 2.0,
        }
        # Hits TP at 110
        candles = pd.DataFrame({
            "timestamp": [1710590460000],
            "open": [100.0],
            "high": [112.0],  # Hits TP
            "low": [99.0],
            "close": [111.0],
        })

        result = self.calculator.calculate_signal_pnl(
            signal=signal,
            exit_candles=candles,
            funding_rates=[]
        )

        # raw_pnl = (110 - 100) / 100 * 1000 = 100
        expected_raw_pnl = 100.0
        self.assertAlmostEqual(result.raw_pnl, expected_raw_pnl, delta=0.01)

    def test_raw_pnl_long_losing(self):
        """Long losing trade: raw P&L is negative."""
        signal = {
            "id": "pnl-test-2",
            "timestamp": 1710590400000,
            "signal_type": "long",
            "estimated_fill_price": 100.0,
            "stop_loss_price": 95.0,
            "take_profit_price": 110.0,
            "fill_probability": 1.0,
            "position_size_quote": 1000.0,
            "atr_value": 2.0,
        }
        # Hits SL at 95
        candles = pd.DataFrame({
            "timestamp": [1710590460000],
            "open": [100.0],
            "high": [101.0],
            "low": [94.0],  # Hits SL
            "close": [95.0],
        })

        result = self.calculator.calculate_signal_pnl(
            signal=signal,
            exit_candles=candles,
            funding_rates=[]
        )

        # raw_pnl = (95 - 100) / 100 * 1000 = -50
        expected_raw_pnl = -50.0
        self.assertAlmostEqual(result.raw_pnl, expected_raw_pnl, delta=0.01)

    def test_raw_pnl_short_profitable(self):
        """Short profitable trade: raw P&L = (entry - exit) / entry * position_size."""
        signal = {
            "id": "pnl-test-3",
            "timestamp": 1710590400000,
            "signal_type": "short",
            "estimated_fill_price": 100.0,
            "stop_loss_price": 110.0,
            "take_profit_price": 90.0,
            "fill_probability": 1.0,
            "position_size_quote": 1000.0,
            "atr_value": 2.0,
        }
        # Hits TP at 90
        candles = pd.DataFrame({
            "timestamp": [1710590460000],
            "open": [100.0],
            "high": [101.0],
            "low": [88.0],  # Hits TP at 90
            "close": [89.0],
        })

        result = self.calculator.calculate_signal_pnl(
            signal=signal,
            exit_candles=candles,
            funding_rates=[]
        )

        # raw_pnl = (100 - 90) / 100 * 1000 = 100
        expected_raw_pnl = 100.0
        self.assertAlmostEqual(result.raw_pnl, expected_raw_pnl, delta=0.01)

    def test_raw_pnl_short_losing(self):
        """Short losing trade: raw P&L is negative."""
        signal = {
            "id": "pnl-test-4",
            "timestamp": 1710590400000,
            "signal_type": "short",
            "estimated_fill_price": 100.0,
            "stop_loss_price": 105.0,
            "take_profit_price": 90.0,
            "fill_probability": 1.0,
            "position_size_quote": 1000.0,
            "atr_value": 2.0,
        }
        # Hits SL at 105
        candles = pd.DataFrame({
            "timestamp": [1710590460000],
            "open": [100.0],
            "high": [106.0],  # Hits SL
            "low": [99.0],
            "close": [105.5],
        })

        result = self.calculator.calculate_signal_pnl(
            signal=signal,
            exit_candles=candles,
            funding_rates=[]
        )

        # raw_pnl = (100 - 105) / 100 * 1000 = -50
        expected_raw_pnl = -50.0
        self.assertAlmostEqual(result.raw_pnl, expected_raw_pnl, delta=0.01)


class TestTransactionCosts(unittest.TestCase):
    """Test transaction cost deduction."""

    def setUp(self):
        self.calculator = ShadowPnLCalculator()

    def test_entry_fee_is_maker_rate(self):
        """Entry fee is 0.02% (maker) of position size."""
        signal = {
            "id": "fee-test-1",
            "timestamp": 1710590400000,
            "signal_type": "long",
            "estimated_fill_price": 100.0,
            "stop_loss_price": 90.0,
            "take_profit_price": 110.0,
            "fill_probability": 1.0,
            "position_size_quote": 10000.0,  # $10,000 position
            "atr_value": 2.0,
        }
        candles = pd.DataFrame({
            "timestamp": [1710590460000],
            "open": [100.0],
            "high": [112.0],  # Hits TP
            "low": [99.0],
            "close": [111.0],
        })

        result = self.calculator.calculate_signal_pnl(
            signal=signal,
            exit_candles=candles,
            funding_rates=[]
        )

        # entry_fee = 0.0002 * 10000 = 2.0
        self.assertAlmostEqual(result.entry_fee, 2.0, delta=0.001)

    def test_exit_fee_is_taker_rate(self):
        """Exit fee is 0.04% (taker) of position size."""
        signal = {
            "id": "fee-test-2",
            "timestamp": 1710590400000,
            "signal_type": "long",
            "estimated_fill_price": 100.0,
            "stop_loss_price": 95.0,
            "take_profit_price": 110.0,
            "fill_probability": 1.0,
            "position_size_quote": 10000.0,
            "atr_value": 2.0,
        }
        candles = pd.DataFrame({
            "timestamp": [1710590460000],
            "open": [100.0],
            "high": [112.0],
            "low": [99.0],
            "close": [111.0],
        })

        result = self.calculator.calculate_signal_pnl(
            signal=signal,
            exit_candles=candles,
            funding_rates=[]
        )

        # exit_fee = 0.0004 * 10000 = 4.0
        self.assertAlmostEqual(result.exit_fee, 4.0, delta=0.001)

    def test_fees_reduce_weighted_pnl(self):
        """Transaction costs are deducted from weighted P&L."""
        signal = {
            "id": "fee-test-3",
            "timestamp": 1710590400000,
            "signal_type": "long",
            "estimated_fill_price": 100.0,
            "stop_loss_price": 90.0,
            "take_profit_price": 110.0,
            "fill_probability": 1.0,
            "position_size_quote": 10000.0,
            "atr_value": 2.0,
        }
        candles = pd.DataFrame({
            "timestamp": [1710590460000],
            "open": [100.0],
            "high": [112.0],
            "low": [99.0],
            "close": [111.0],
        })

        result = self.calculator.calculate_signal_pnl(
            signal=signal,
            exit_candles=candles,
            funding_rates=[]
        )

        # raw_pnl = 10% * 10000 = 1000
        # entry_fee = 2, exit_fee = 4, total_fees = 6
        # weighted_pnl = (1000 - 6) * 1.0 = 994
        expected_weighted = 1000.0 - 2.0 - 4.0
        self.assertAlmostEqual(result.weighted_pnl, expected_weighted, delta=0.01)


class TestFillProbabilityWeighting(unittest.TestCase):
    """Test fill probability weighting."""

    def setUp(self):
        self.calculator = ShadowPnLCalculator()

    def test_weighted_pnl_applies_fill_probability(self):
        """Weighted P&L = (raw_pnl - fees) * fill_probability."""
        signal = {
            "id": "weight-test-1",
            "timestamp": 1710590400000,
            "signal_type": "long",
            "estimated_fill_price": 100.0,
            "stop_loss_price": 90.0,
            "take_profit_price": 110.0,
            "fill_probability": 0.5,  # 50% probability
            "position_size_quote": 1000.0,
            "atr_value": 2.0,
        }
        candles = pd.DataFrame({
            "timestamp": [1710590460000],
            "open": [100.0],
            "high": [112.0],  # Hits TP
            "low": [99.0],
            "close": [111.0],
        })

        result = self.calculator.calculate_signal_pnl(
            signal=signal,
            exit_candles=candles,
            funding_rates=[]
        )

        # raw_pnl = 100 (10% of 1000)
        # entry_fee = 0.2, exit_fee = 0.4
        # weighted_pnl = (100 - 0.2 - 0.4) * 0.5 = 49.7
        expected_weighted = (100.0 - 0.2 - 0.4) * 0.5
        self.assertAlmostEqual(result.weighted_pnl, expected_weighted, delta=0.01)

    def test_low_probability_reduces_contribution(self):
        """Low fill probability significantly reduces P&L contribution."""
        signal = {
            "id": "weight-test-2",
            "timestamp": 1710590400000,
            "signal_type": "long",
            "estimated_fill_price": 100.0,
            "stop_loss_price": 90.0,
            "take_profit_price": 110.0,
            "fill_probability": 0.1,  # 10% probability
            "position_size_quote": 1000.0,
            "atr_value": 2.0,
        }
        candles = pd.DataFrame({
            "timestamp": [1710590460000],
            "open": [100.0],
            "high": [112.0],
            "low": [99.0],
            "close": [111.0],
        })

        result = self.calculator.calculate_signal_pnl(
            signal=signal,
            exit_candles=candles,
            funding_rates=[]
        )

        # weighted_pnl = (100 - 0.2 - 0.4) * 0.1 = 9.94
        expected_weighted = (100.0 - 0.2 - 0.4) * 0.1
        self.assertAlmostEqual(result.weighted_pnl, expected_weighted, delta=0.01)


class TestBarrierPriority(unittest.TestCase):
    """Test that barriers are checked in correct priority order."""

    def setUp(self):
        self.calculator = ShadowPnLCalculator(time_limit_minutes=10)

    def test_stop_loss_takes_priority_when_both_sl_and_tp_hit_same_candle(self):
        """When SL and TP both hit in same candle, SL takes priority (worst case)."""
        signal = {
            "id": "priority-test-1",
            "timestamp": 1710590400000,
            "signal_type": "long",
            "estimated_fill_price": 100.0,
            "stop_loss_price": 95.0,
            "take_profit_price": 105.0,
            "fill_probability": 1.0,
            "position_size_quote": 1000.0,
            "atr_value": 2.0,
        }
        # Wild candle that hits both SL and TP
        candles = pd.DataFrame({
            "timestamp": [1710590460000],
            "open": [100.0],
            "high": [110.0],  # Hits TP at 105
            "low": [90.0],    # Hits SL at 95
            "close": [100.0],
        })

        result = self.calculator.calculate_signal_pnl(
            signal=signal,
            exit_candles=candles,
            funding_rates=[]
        )

        # Conservative assumption: SL hit first
        self.assertEqual(result.exit_type, ExitType.STOP_LOSS)
        self.assertEqual(result.exit_price, 95.0)


class TestEmptyCandles(unittest.TestCase):
    """Test handling of empty or insufficient candle data."""

    def setUp(self):
        self.calculator = ShadowPnLCalculator()

    def test_empty_candles_returns_still_open_at_entry_price(self):
        """Empty candles DataFrame returns STILL_OPEN with entry price as exit."""
        signal = {
            "id": "empty-test-1",
            "timestamp": 1710590400000,
            "signal_type": "long",
            "estimated_fill_price": 100.0,
            "stop_loss_price": 95.0,
            "take_profit_price": 110.0,
            "fill_probability": 0.9,
            "position_size_quote": 1000.0,
            "atr_value": 2.0,
        }
        candles = pd.DataFrame(columns=["timestamp", "open", "high", "low", "close"])

        result = self.calculator.calculate_signal_pnl(
            signal=signal,
            exit_candles=candles,
            funding_rates=[]
        )

        self.assertEqual(result.exit_type, ExitType.STILL_OPEN)
        self.assertEqual(result.exit_price, 100.0)  # Entry price
        self.assertEqual(result.holding_period_minutes, 0)


# =============================================================================
# Task 2: Funding Rate Tests
# =============================================================================

class TestFundingRateDataclass(unittest.TestCase):
    """Test FundingRate dataclass."""

    def test_funding_rate_creation(self):
        """FundingRate holds symbol, rate, time, and mark price."""
        from controllers.portfolio_management.funding_rate_fetcher import FundingRate

        fr = FundingRate(
            symbol="LINKUSDT",
            funding_rate=0.0001,  # 0.01%
            funding_time=1710590400000,
            mark_price=15.50
        )
        self.assertEqual(fr.symbol, "LINKUSDT")
        self.assertEqual(fr.funding_rate, 0.0001)
        self.assertEqual(fr.funding_time, 1710590400000)
        self.assertEqual(fr.mark_price, 15.50)

    def test_funding_rate_negative_value(self):
        """FundingRate can hold negative rates (shorts pay)."""
        from controllers.portfolio_management.funding_rate_fetcher import FundingRate

        fr = FundingRate(
            symbol="BTCUSDT",
            funding_rate=-0.0005,  # -0.05% (shorts pay)
            funding_time=1710590400000,
            mark_price=65000.0
        )
        self.assertEqual(fr.funding_rate, -0.0005)


class TestFundingCostCalculation(unittest.TestCase):
    """Test funding cost calculation in P&L."""

    def setUp(self):
        self.calculator = ShadowPnLCalculator(time_limit_minutes=None)
        self.base_signal = {
            "id": "funding-test-1",
            "timestamp": 1710590400000,  # Signal entry
            "signal_type": "long",
            "estimated_fill_price": 100.0,
            "stop_loss_price": 80.0,
            "take_profit_price": 150.0,
            "fill_probability": 1.0,
            "position_size_quote": 10000.0,  # $10,000 position
            "atr_value": 2.0,
        }
        # Candles that keep position open for a while
        self.candles = pd.DataFrame({
            "timestamp": [
                1710590400000 + i * 60000 for i in range(1, 601)  # 10 hours of candles
            ],
            "open": [100.0] * 600,
            "high": [102.0] * 600,
            "low": [98.0] * 600,
            "close": [101.0] * 600,
        })

    def test_long_pays_positive_funding_rate(self):
        """Long position pays when funding rate is positive (cost)."""
        from controllers.portfolio_management.funding_rate_fetcher import FundingRate

        # Funding rate at 4 hours (within holding period)
        funding_rates = [
            FundingRate(
                symbol="TESTUSDT",
                funding_rate=0.0001,  # 0.01%
                funding_time=1710590400000 + 4 * 3600 * 1000,  # +4 hours
                mark_price=100.0
            )
        ]

        result = self.calculator.calculate_signal_pnl(
            signal=self.base_signal,
            exit_candles=self.candles,
            funding_rates=funding_rates
        )

        # funding_cost = position_size * rate = 10000 * 0.0001 = 1.0
        self.assertAlmostEqual(result.funding_cost, 1.0, delta=0.001)

    def test_short_receives_positive_funding_rate(self):
        """Short position receives when funding rate is positive (credit)."""
        from controllers.portfolio_management.funding_rate_fetcher import FundingRate

        # Short signal needs SL above entry and TP below entry
        signal = {
            **self.base_signal,
            "signal_type": "short",
            "stop_loss_price": 120.0,  # SL above entry for short
            "take_profit_price": 50.0,  # TP below entry for short
        }
        funding_rates = [
            FundingRate(
                symbol="TESTUSDT",
                funding_rate=0.0001,  # 0.01%
                funding_time=1710590400000 + 4 * 3600 * 1000,
                mark_price=100.0
            )
        ]

        result = self.calculator.calculate_signal_pnl(
            signal=signal,
            exit_candles=self.candles,
            funding_rates=funding_rates
        )

        # Short with positive rate = RECEIVES (negative cost)
        self.assertAlmostEqual(result.funding_cost, -1.0, delta=0.001)

    def test_multiple_funding_rates_accumulate(self):
        """Multiple funding rates within holding period are accumulated."""
        from controllers.portfolio_management.funding_rate_fetcher import FundingRate

        # Two funding events during hold
        funding_rates = [
            FundingRate(
                symbol="TESTUSDT",
                funding_rate=0.0001,
                funding_time=1710590400000 + 2 * 3600 * 1000,  # +2 hours
                mark_price=100.0
            ),
            FundingRate(
                symbol="TESTUSDT",
                funding_rate=0.0002,  # 0.02%
                funding_time=1710590400000 + 5 * 3600 * 1000,  # +5 hours
                mark_price=100.0
            ),
        ]

        result = self.calculator.calculate_signal_pnl(
            signal=self.base_signal,
            exit_candles=self.candles,
            funding_rates=funding_rates
        )

        # total funding_cost = 10000 * (0.0001 + 0.0002) = 3.0
        self.assertAlmostEqual(result.funding_cost, 3.0, delta=0.001)

    def test_funding_rate_outside_holding_period_not_applied(self):
        """Funding rates outside the holding period are ignored."""
        from controllers.portfolio_management.funding_rate_fetcher import FundingRate

        # Signal at t=0, candles for 10 hours, but funding rate at 20 hours
        funding_rates = [
            FundingRate(
                symbol="TESTUSDT",
                funding_rate=0.0001,
                funding_time=1710590400000 + 20 * 3600 * 1000,  # +20 hours (after exit)
                mark_price=100.0
            )
        ]

        result = self.calculator.calculate_signal_pnl(
            signal=self.base_signal,
            exit_candles=self.candles,
            funding_rates=funding_rates
        )

        # Funding rate is after exit, so not applied
        self.assertEqual(result.funding_cost, 0.0)

    def test_funding_cost_reduces_weighted_pnl(self):
        """Funding cost is deducted from weighted P&L."""
        from controllers.portfolio_management.funding_rate_fetcher import FundingRate

        # Position that exits at TP with funding cost
        signal = {
            "id": "funding-pnl-test",
            "timestamp": 1710590400000,
            "signal_type": "long",
            "estimated_fill_price": 100.0,
            "stop_loss_price": 90.0,
            "take_profit_price": 110.0,
            "fill_probability": 1.0,
            "position_size_quote": 10000.0,
            "atr_value": 2.0,
        }
        # Candles that hit TP after 1 funding period
        candles = pd.DataFrame({
            "timestamp": [
                1710590400000 + i * 60000 for i in range(1, 481)  # 8 hours
            ],
            "open": [100.0 + i * 0.02 for i in range(480)],
            "high": [100.5 + i * 0.02 for i in range(480)],  # Eventually hits 110
            "low": [99.5 + i * 0.02 for i in range(480)],
            "close": [100.2 + i * 0.02 for i in range(480)],
        })
        # Set last candle high to hit TP
        candles.loc[candles.index[-1], "high"] = 112.0

        funding_rates = [
            FundingRate(
                symbol="TESTUSDT",
                funding_rate=0.0001,  # 0.01%
                funding_time=1710590400000 + 4 * 3600 * 1000,
                mark_price=100.0
            )
        ]

        result = self.calculator.calculate_signal_pnl(
            signal=signal,
            exit_candles=candles,
            funding_rates=funding_rates
        )

        # raw_pnl = (110 - 100) / 100 * 10000 = 1000
        # entry_fee = 2, exit_fee = 4, funding_cost = 1
        # weighted_pnl = (1000 - 2 - 4 - 1) * 1.0 = 993
        self.assertAlmostEqual(result.raw_pnl, 1000.0, delta=0.1)
        self.assertAlmostEqual(result.funding_cost, 1.0, delta=0.001)
        expected_weighted = 1000.0 - 2.0 - 4.0 - 1.0
        self.assertAlmostEqual(result.weighted_pnl, expected_weighted, delta=0.1)


if __name__ == "__main__":
    unittest.main()
