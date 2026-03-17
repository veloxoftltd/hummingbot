"""
Volatility-adaptive slippage and fill probability model for shadow mode.

This module provides realistic fill price estimation and probability calculations
for shadow mode trade logging. Used by ShadowModeOrchestrator to model expected
slippage and fill behavior without executing real orders.

Per CONTEXT.md decisions:
- 0.05% for majors (BTC, ETH)
- 0.1% for mid-caps (LINK, DOT, ADA)
- 0.2% for meme coins (DOGE)
- Market orders get full slippage applied
- LIMIT_MAKER orders use fill probability model (no slippage on fill)

Fill probability model:
- At mid price: ~50% fill probability
- At best bid/ask (own side): ~90% fill probability
- Crossing spread (aggressive): ~99% fill probability
- Beyond best bid/ask (very passive): ~10% fill probability
"""
from decimal import Decimal
from typing import Literal

# Slippage tiers per CONTEXT.md
SLIPPAGE_MAJORS = Decimal("0.0005")      # 0.05% for BTC, ETH
SLIPPAGE_MIDCAP = Decimal("0.001")       # 0.1% for LINK, DOT, ADA
SLIPPAGE_MEME = Decimal("0.002")         # 0.2% for DOGE
SLIPPAGE_DEFAULT = Decimal("0.001")      # 0.1% default for unknown symbols

# Symbol tier classifications
MAJOR_SYMBOLS = {"BTC-USDT", "ETH-USDT"}
MIDCAP_SYMBOLS = {"LINK-USDT", "DOT-USDT", "ADA-USDT", "XRP-USDT"}
MEME_SYMBOLS = {"DOGE-USDT"}


def get_slippage_for_symbol(trading_pair: str) -> Decimal:
    """
    Get slippage percentage for a trading pair based on tier.

    Args:
        trading_pair: Trading pair in format "BASE-QUOTE" (e.g., "BTC-USDT")

    Returns:
        Slippage as decimal (e.g., 0.0005 for 0.05%)
    """
    if trading_pair in MAJOR_SYMBOLS:
        return SLIPPAGE_MAJORS
    elif trading_pair in MIDCAP_SYMBOLS:
        return SLIPPAGE_MIDCAP
    elif trading_pair in MEME_SYMBOLS:
        return SLIPPAGE_MEME
    else:
        return SLIPPAGE_DEFAULT


def calculate_estimated_fill_price(
    ideal_price: Decimal,
    trading_pair: str,
    side: Literal["BUY", "SELL"],
    order_type: Literal["MARKET", "LIMIT_MAKER"],
) -> Decimal:
    """
    Calculate estimated fill price with slippage.

    Market orders get full slippage applied based on symbol tier.
    LIMIT_MAKER orders return ideal price (slippage only matters if filled,
    and fill probability is calculated separately).

    Args:
        ideal_price: Target entry/exit price before slippage
        trading_pair: Trading pair in format "BASE-QUOTE"
        side: "BUY" or "SELL"
        order_type: "MARKET" or "LIMIT_MAKER"

    Returns:
        Estimated fill price with slippage applied (for MARKET)
        or ideal price (for LIMIT_MAKER)
    """
    if order_type == "LIMIT_MAKER":
        # Limit maker orders fill at the limit price if executed
        return ideal_price

    # Market orders get slippage applied
    slippage = get_slippage_for_symbol(trading_pair)

    if side == "BUY":
        # Buying pushes price up
        return ideal_price * (Decimal("1") + slippage)
    else:
        # Selling pushes price down
        return ideal_price * (Decimal("1") - slippage)


def calculate_fill_probability(
    limit_price: Decimal,
    bid_price: Decimal,
    ask_price: Decimal,
    side: Literal["BUY", "SELL"],
) -> float:
    """
    Calculate fill probability for LIMIT_MAKER order.

    Uses linear interpolation based on where the limit price falls
    relative to the bid/ask spread. Probability increases monotonically
    as the limit price approaches the aggressive side.

    For BUY orders (aggressive = towards ask):
    - Below bid (very passive): ~10%
    - At bid: ~30% (between passive and mid)
    - At mid: ~50%
    - At ask: ~90% (at aggressive edge of spread)
    - Above ask (crossing): ~99%

    For SELL orders (aggressive = towards bid):
    - Above ask (very passive): ~10%
    - At ask: ~30% (between passive and mid)
    - At mid: ~50%
    - At bid: ~90% (at aggressive edge of spread)
    - Below bid (crossing): ~99%

    Args:
        limit_price: Limit order price
        bid_price: Current best bid price
        ask_price: Current best ask price
        side: "BUY" or "SELL"

    Returns:
        Fill probability as float between 0.0 and 1.0
    """
    # Define probability anchors
    PROB_PASSIVE = 0.10    # Very passive (beyond bid/ask on passive side)
    PROB_AT_MID = 0.50     # At mid price
    PROB_AT_AGGRESSIVE = 0.90  # At aggressive edge (ask for BUY, bid for SELL)
    PROB_CROSSING = 0.99   # Crossing spread

    spread = ask_price - bid_price
    if spread <= 0:
        # Invalid spread, return mid probability
        return PROB_AT_MID

    mid_price = (bid_price + ask_price) / 2

    if side == "BUY":
        # For BUY: higher price = more aggressive = higher fill probability
        if limit_price > ask_price:
            # Above ask: crossing spread, almost certain fill
            return PROB_CROSSING
        elif limit_price == ask_price:
            # At ask: aggressive edge
            return PROB_AT_AGGRESSIVE
        elif limit_price >= mid_price:
            # Between mid and ask: interpolate from 50% to 90%
            position = float((limit_price - mid_price) / (ask_price - mid_price))
            return PROB_AT_MID + position * (PROB_AT_AGGRESSIVE - PROB_AT_MID)
        elif limit_price >= bid_price:
            # Between bid and mid: interpolate from ~30% to 50%
            # At bid we're at ~30%, at mid we're at 50%
            prob_at_bid = (PROB_PASSIVE + PROB_AT_MID) / 2  # ~30%
            position = float((limit_price - bid_price) / (mid_price - bid_price))
            return prob_at_bid + position * (PROB_AT_MID - prob_at_bid)
        else:
            # Below bid (passive): interpolate down to 10%
            prob_at_bid = (PROB_PASSIVE + PROB_AT_MID) / 2  # ~30%
            distance_below = float(bid_price - limit_price)
            half_spread = float(spread / 2)
            if distance_below >= half_spread:
                return PROB_PASSIVE
            position = distance_below / half_spread
            return prob_at_bid - position * (prob_at_bid - PROB_PASSIVE)

    else:  # SELL
        # For SELL: lower price = more aggressive = higher fill probability
        if limit_price < bid_price:
            # Below bid: crossing spread, almost certain fill
            return PROB_CROSSING
        elif limit_price == bid_price:
            # At bid: aggressive edge
            return PROB_AT_AGGRESSIVE
        elif limit_price <= mid_price:
            # Between bid and mid: interpolate from 90% to 50%
            position = float((limit_price - bid_price) / (mid_price - bid_price))
            return PROB_AT_AGGRESSIVE - position * (PROB_AT_AGGRESSIVE - PROB_AT_MID)
        elif limit_price <= ask_price:
            # Between mid and ask: interpolate from 50% to ~30%
            prob_at_ask = (PROB_PASSIVE + PROB_AT_MID) / 2  # ~30%
            position = float((limit_price - mid_price) / (ask_price - mid_price))
            return PROB_AT_MID - position * (PROB_AT_MID - prob_at_ask)
        else:
            # Above ask (passive): interpolate down to 10%
            prob_at_ask = (PROB_PASSIVE + PROB_AT_MID) / 2  # ~30%
            distance_above = float(limit_price - ask_price)
            half_spread = float(spread / 2)
            if distance_above >= half_spread:
                return PROB_PASSIVE
            position = distance_above / half_spread
            return prob_at_ask - position * (prob_at_ask - PROB_PASSIVE)
