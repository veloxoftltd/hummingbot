"""
Tests for slippage model and fill probability calculations.

Tests cover:
- Slippage tiers: majors (0.05%), mid-caps (0.1%), meme coins (0.2%)
- Estimated fill price calculations for MARKET and LIMIT_MAKER orders
- Fill probability based on limit price vs bid/ask spread
"""
import unittest
from decimal import Decimal

from controllers.portfolio_management.slippage_model import (
    MAJOR_SYMBOLS,
    MEME_SYMBOLS,
    MIDCAP_SYMBOLS,
    SLIPPAGE_DEFAULT,
    SLIPPAGE_MAJORS,
    SLIPPAGE_MEME,
    SLIPPAGE_MIDCAP,
    calculate_estimated_fill_price,
    calculate_fill_probability,
    get_slippage_for_symbol,
)


class TestSlippageTiers(unittest.TestCase):
    """Test slippage percentage returns for different symbol tiers."""

    def test_btc_usdt_gets_major_slippage(self):
        """BTC-USDT should get 0.05% slippage (majors tier)."""
        slippage = get_slippage_for_symbol("BTC-USDT")
        self.assertEqual(slippage, SLIPPAGE_MAJORS)
        self.assertEqual(slippage, Decimal("0.0005"))  # 0.05%

    def test_eth_usdt_gets_major_slippage(self):
        """ETH-USDT should get 0.05% slippage (majors tier)."""
        slippage = get_slippage_for_symbol("ETH-USDT")
        self.assertEqual(slippage, SLIPPAGE_MAJORS)
        self.assertEqual(slippage, Decimal("0.0005"))  # 0.05%

    def test_link_usdt_gets_midcap_slippage(self):
        """LINK-USDT should get 0.1% slippage (mid-caps tier)."""
        slippage = get_slippage_for_symbol("LINK-USDT")
        self.assertEqual(slippage, SLIPPAGE_MIDCAP)
        self.assertEqual(slippage, Decimal("0.001"))  # 0.1%

    def test_dot_usdt_gets_midcap_slippage(self):
        """DOT-USDT should get 0.1% slippage (mid-caps tier)."""
        slippage = get_slippage_for_symbol("DOT-USDT")
        self.assertEqual(slippage, SLIPPAGE_MIDCAP)
        self.assertEqual(slippage, Decimal("0.001"))  # 0.1%

    def test_ada_usdt_gets_midcap_slippage(self):
        """ADA-USDT should get 0.1% slippage (mid-caps tier)."""
        slippage = get_slippage_for_symbol("ADA-USDT")
        self.assertEqual(slippage, SLIPPAGE_MIDCAP)
        self.assertEqual(slippage, Decimal("0.001"))  # 0.1%

    def test_doge_usdt_gets_meme_slippage(self):
        """DOGE-USDT should get 0.2% slippage (meme coin tier)."""
        slippage = get_slippage_for_symbol("DOGE-USDT")
        self.assertEqual(slippage, SLIPPAGE_MEME)
        self.assertEqual(slippage, Decimal("0.002"))  # 0.2%

    def test_unknown_symbol_gets_default_slippage(self):
        """Unknown symbols should get 0.1% default slippage."""
        slippage = get_slippage_for_symbol("UNKNOWN-USDT")
        self.assertEqual(slippage, SLIPPAGE_DEFAULT)
        self.assertEqual(slippage, Decimal("0.001"))  # 0.1%

    def test_constants_defined_correctly(self):
        """Verify slippage constants are defined with correct values."""
        self.assertEqual(SLIPPAGE_MAJORS, Decimal("0.0005"))
        self.assertEqual(SLIPPAGE_MIDCAP, Decimal("0.001"))
        self.assertEqual(SLIPPAGE_MEME, Decimal("0.002"))
        self.assertEqual(SLIPPAGE_DEFAULT, Decimal("0.001"))

    def test_symbol_sets_defined(self):
        """Verify symbol tier sets are defined."""
        self.assertIn("BTC-USDT", MAJOR_SYMBOLS)
        self.assertIn("ETH-USDT", MAJOR_SYMBOLS)
        self.assertIn("LINK-USDT", MIDCAP_SYMBOLS)
        self.assertIn("DOT-USDT", MIDCAP_SYMBOLS)
        self.assertIn("ADA-USDT", MIDCAP_SYMBOLS)
        self.assertIn("DOGE-USDT", MEME_SYMBOLS)


class TestEstimatedFillPrice(unittest.TestCase):
    """Test estimated fill price calculations for different order types."""

    def test_market_buy_increases_price_by_slippage(self):
        """Market BUY order should increase price by slippage percentage."""
        ideal_price = Decimal("65000.00")
        # BTC-USDT is majors: 0.05% slippage
        estimated = calculate_estimated_fill_price(
            ideal_price=ideal_price,
            trading_pair="BTC-USDT",
            side="BUY",
            order_type="MARKET"
        )
        # Expected: 65000 * 1.0005 = 65032.50
        expected = ideal_price * (Decimal("1") + SLIPPAGE_MAJORS)
        self.assertEqual(estimated, expected)
        self.assertEqual(estimated, Decimal("65032.50"))

    def test_market_sell_decreases_price_by_slippage(self):
        """Market SELL order should decrease price by slippage percentage."""
        ideal_price = Decimal("65000.00")
        # BTC-USDT is majors: 0.05% slippage
        estimated = calculate_estimated_fill_price(
            ideal_price=ideal_price,
            trading_pair="BTC-USDT",
            side="SELL",
            order_type="MARKET"
        )
        # Expected: 65000 * 0.9995 = 64967.50
        expected = ideal_price * (Decimal("1") - SLIPPAGE_MAJORS)
        self.assertEqual(estimated, expected)
        self.assertEqual(estimated, Decimal("64967.50"))

    def test_limit_maker_buy_returns_ideal_price(self):
        """LIMIT_MAKER BUY order should return ideal price (no slippage on fill)."""
        ideal_price = Decimal("65000.00")
        estimated = calculate_estimated_fill_price(
            ideal_price=ideal_price,
            trading_pair="BTC-USDT",
            side="BUY",
            order_type="LIMIT_MAKER"
        )
        self.assertEqual(estimated, ideal_price)

    def test_limit_maker_sell_returns_ideal_price(self):
        """LIMIT_MAKER SELL order should return ideal price (no slippage on fill)."""
        ideal_price = Decimal("65000.00")
        estimated = calculate_estimated_fill_price(
            ideal_price=ideal_price,
            trading_pair="BTC-USDT",
            side="SELL",
            order_type="LIMIT_MAKER"
        )
        self.assertEqual(estimated, ideal_price)

    def test_meme_coin_market_buy_higher_slippage(self):
        """DOGE market buy should have higher slippage (0.2%)."""
        ideal_price = Decimal("0.10")
        estimated = calculate_estimated_fill_price(
            ideal_price=ideal_price,
            trading_pair="DOGE-USDT",
            side="BUY",
            order_type="MARKET"
        )
        # Expected: 0.10 * 1.002 = 0.1002
        expected = ideal_price * (Decimal("1") + SLIPPAGE_MEME)
        self.assertEqual(estimated, expected)

    def test_midcap_market_sell_slippage(self):
        """LINK market sell should have 0.1% slippage."""
        ideal_price = Decimal("15.00")
        estimated = calculate_estimated_fill_price(
            ideal_price=ideal_price,
            trading_pair="LINK-USDT",
            side="SELL",
            order_type="MARKET"
        )
        # Expected: 15.00 * 0.999 = 14.985
        expected = ideal_price * (Decimal("1") - SLIPPAGE_MIDCAP)
        self.assertEqual(estimated, expected)
        self.assertEqual(estimated, Decimal("14.985"))


class TestFillProbability(unittest.TestCase):
    """Test fill probability calculations based on limit price vs bid/ask spread."""

    def setUp(self):
        """Set up common test values."""
        self.bid_price = Decimal("64999.00")
        self.ask_price = Decimal("65001.00")
        # Mid price = 65000.00, spread = 2.00

    def test_fill_probability_at_mid_is_around_50_percent(self):
        """Fill probability at mid price should be approximately 50%."""
        # BUY at mid price (65000)
        prob = calculate_fill_probability(
            limit_price=Decimal("65000.00"),
            bid_price=self.bid_price,
            ask_price=self.ask_price,
            side="BUY"
        )
        self.assertAlmostEqual(prob, 0.50, delta=0.05)

    def test_fill_probability_at_best_ask_for_buy_is_around_90_percent(self):
        """BUY at best ask (aggressive side) should have ~90% fill probability."""
        prob = calculate_fill_probability(
            limit_price=self.ask_price,  # Buy at best ask (aggressive)
            bid_price=self.bid_price,
            ask_price=self.ask_price,
            side="BUY"
        )
        self.assertAlmostEqual(prob, 0.90, delta=0.05)

    def test_fill_probability_at_best_bid_for_sell_is_around_90_percent(self):
        """SELL at best bid (aggressive side) should have ~90% fill probability."""
        prob = calculate_fill_probability(
            limit_price=self.bid_price,  # Sell at best bid (aggressive)
            bid_price=self.bid_price,
            ask_price=self.ask_price,
            side="SELL"
        )
        self.assertAlmostEqual(prob, 0.90, delta=0.05)

    def test_fill_probability_crossing_spread_buy_is_around_99_percent(self):
        """BUY crossing spread (above ask) should have ~99% fill probability."""
        crossing_price = self.ask_price + Decimal("1.00")  # Above ask
        prob = calculate_fill_probability(
            limit_price=crossing_price,
            bid_price=self.bid_price,
            ask_price=self.ask_price,
            side="BUY"
        )
        self.assertAlmostEqual(prob, 0.99, delta=0.02)

    def test_fill_probability_crossing_spread_sell_is_around_99_percent(self):
        """SELL crossing spread (below bid) should have ~99% fill probability."""
        crossing_price = self.bid_price - Decimal("1.00")  # Below bid
        prob = calculate_fill_probability(
            limit_price=crossing_price,
            bid_price=self.bid_price,
            ask_price=self.ask_price,
            side="SELL"
        )
        self.assertAlmostEqual(prob, 0.99, delta=0.02)

    def test_fill_probability_passive_buy_below_bid_is_around_10_percent(self):
        """BUY below best bid (very passive) should have ~10% fill probability."""
        passive_price = self.bid_price - Decimal("2.00")  # Below bid
        prob = calculate_fill_probability(
            limit_price=passive_price,
            bid_price=self.bid_price,
            ask_price=self.ask_price,
            side="BUY"
        )
        self.assertAlmostEqual(prob, 0.10, delta=0.05)

    def test_fill_probability_passive_sell_above_ask_is_around_10_percent(self):
        """SELL above best ask (very passive) should have ~10% fill probability."""
        passive_price = self.ask_price + Decimal("2.00")  # Above ask
        prob = calculate_fill_probability(
            limit_price=passive_price,
            bid_price=self.bid_price,
            ask_price=self.ask_price,
            side="SELL"
        )
        self.assertAlmostEqual(prob, 0.10, delta=0.05)

    def test_fill_probability_is_bounded_between_0_and_1(self):
        """Fill probability should always be between 0 and 1."""
        # Extreme passive buy
        prob_passive = calculate_fill_probability(
            limit_price=Decimal("60000.00"),
            bid_price=self.bid_price,
            ask_price=self.ask_price,
            side="BUY"
        )
        self.assertGreaterEqual(prob_passive, 0.0)
        self.assertLessEqual(prob_passive, 1.0)

        # Extreme aggressive buy
        prob_aggressive = calculate_fill_probability(
            limit_price=Decimal("70000.00"),
            bid_price=self.bid_price,
            ask_price=self.ask_price,
            side="BUY"
        )
        self.assertGreaterEqual(prob_aggressive, 0.0)
        self.assertLessEqual(prob_aggressive, 1.0)

    def test_buy_probability_increases_as_price_approaches_ask(self):
        """BUY probability should increase as limit price moves towards ask."""
        prob_at_bid = calculate_fill_probability(
            limit_price=self.bid_price,
            bid_price=self.bid_price,
            ask_price=self.ask_price,
            side="BUY"
        )
        prob_at_mid = calculate_fill_probability(
            limit_price=Decimal("65000.00"),
            bid_price=self.bid_price,
            ask_price=self.ask_price,
            side="BUY"
        )
        prob_at_ask = calculate_fill_probability(
            limit_price=self.ask_price,
            bid_price=self.bid_price,
            ask_price=self.ask_price,
            side="BUY"
        )
        # Should be monotonically increasing
        self.assertGreater(prob_at_mid, prob_at_bid)
        self.assertGreater(prob_at_ask, prob_at_mid)

    def test_sell_probability_increases_as_price_approaches_bid(self):
        """SELL probability should increase as limit price moves towards bid."""
        prob_at_ask = calculate_fill_probability(
            limit_price=self.ask_price,
            bid_price=self.bid_price,
            ask_price=self.ask_price,
            side="SELL"
        )
        prob_at_mid = calculate_fill_probability(
            limit_price=Decimal("65000.00"),
            bid_price=self.bid_price,
            ask_price=self.ask_price,
            side="SELL"
        )
        prob_at_bid = calculate_fill_probability(
            limit_price=self.bid_price,
            bid_price=self.bid_price,
            ask_price=self.ask_price,
            side="SELL"
        )
        # Should be monotonically increasing (towards aggressive side)
        self.assertGreater(prob_at_mid, prob_at_ask)
        self.assertGreater(prob_at_bid, prob_at_mid)


if __name__ == "__main__":
    unittest.main()
