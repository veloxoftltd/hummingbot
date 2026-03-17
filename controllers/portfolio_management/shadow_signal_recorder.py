"""
Shadow signal recorder - persists shadow signals to database.

Per CONTEXT.md: SQLite with shadow_signals table following MarketsRecorder pattern.
Records comprehensive trade decision data for later analysis without executing real orders.
"""
import time
import uuid
from decimal import Decimal
from typing import Dict, List, Optional

from controllers.portfolio_management.slippage_model import (
    calculate_estimated_fill_price,
    calculate_fill_probability,
    get_slippage_for_symbol,
)
from hummingbot.model.shadow_signal import ShadowSignal
from hummingbot.model.sql_connection_manager import SQLConnectionManager


class ShadowSignalRecorder:
    """Records shadow signals to database following MarketsRecorder pattern.

    Persists comprehensive trade decision data including:
    - Entry/stop/TP prices
    - Market data (bid/ask, spread, order book)
    - Indicator values (raw and interpreted)
    - Multi-timeframe data
    - Slippage and fill probability estimates

    Usage:
        recorder = ShadowSignalRecorder(sql_manager)
        signal = recorder.log_signal(
            controller_id="my_controller",
            trading_pair="LINK-USDT",
            signal_type="long",
            ...
        )
    """

    def __init__(self, sql_manager: SQLConnectionManager):
        """Initialize the recorder with a SQL connection manager.

        Args:
            sql_manager: SQLConnectionManager instance for database access
        """
        self._sql_manager = sql_manager

    def log_signal(
        self,
        controller_id: str,
        trading_pair: str,
        signal_type: str,  # 'long' or 'short'
        signal_strength: float,
        entry_price: Decimal,
        stop_loss_price: Decimal,
        take_profit_price: Decimal,
        bid_price: Decimal,
        ask_price: Decimal,
        indicators_raw: Dict,  # {"rsi": 42.3, "macd_hist": 0.0023, "bbp": 0.85}
        indicators_interpreted: Dict,  # {"rsi": "bullish", "macd": "neutral", "bb": "bullish"}
        mtf_data: Dict,  # {"5m": {...}, "1h": {...}, "4h": {...}}
        adx_value: float,
        atr_value: float,
        regime: str,  # 'trending' or 'ranging'
        order_book_depth: Dict,  # {"bids": [[p, v], ...], "asks": [[p, v], ...]}
        position_size_quote: float,
        kelly_fraction: Optional[float] = None,
        mtf_multiplier: Optional[float] = None,
    ) -> ShadowSignal:
        """
        Log a shadow signal to the database.

        Calculates slippage and fill probability per CONTEXT.md decisions.

        Args:
            controller_id: Unique identifier of the controller generating signal
            trading_pair: Trading pair in format "BASE-QUOTE" (e.g., "LINK-USDT")
            signal_type: Signal direction ('long' or 'short')
            signal_strength: Signal confidence 0.0 to 1.0
            entry_price: Target entry price
            stop_loss_price: Stop loss price
            take_profit_price: Take profit price
            bid_price: Current best bid price
            ask_price: Current best ask price
            indicators_raw: Raw indicator values dictionary
            indicators_interpreted: Interpreted indicator signals dictionary
            mtf_data: Multi-timeframe analysis data dictionary
            adx_value: ADX indicator value
            atr_value: ATR value for volatility
            regime: Market regime ('trending' or 'ranging')
            order_book_depth: Order book snapshot dictionary
            position_size_quote: Position size in quote currency
            kelly_fraction: Optional Kelly criterion fraction
            mtf_multiplier: Optional MTF size adjustment multiplier

        Returns:
            ShadowSignal ORM instance that was persisted
        """
        # Calculate spread in basis points
        spread_bps = float((ask_price - bid_price) / ((ask_price + bid_price) / 2) * 10000)

        # Determine side for slippage calculations
        side = "BUY" if signal_type == "long" else "SELL"

        # Calculate slippage (per CONTEXT.md - volatility-adaptive)
        slippage_pct = float(get_slippage_for_symbol(trading_pair))

        # Calculate estimated fill price
        estimated_fill = calculate_estimated_fill_price(
            ideal_price=entry_price,
            trading_pair=trading_pair,
            side=side,
            order_type="LIMIT_MAKER",  # Default for entries
        )

        # Calculate fill probability
        fill_prob = calculate_fill_probability(
            limit_price=entry_price,
            bid_price=bid_price,
            ask_price=ask_price,
            side=side,
        )

        # Create signal record
        signal = ShadowSignal(
            id=str(uuid.uuid4()),
            timestamp=int(time.time() * 1000),  # Millisecond precision per CONTEXT.md
            controller_id=controller_id,
            trading_pair=trading_pair,
            signal_type=signal_type,
            signal_strength=signal_strength,
            entry_price=float(entry_price),
            stop_loss_price=float(stop_loss_price),
            take_profit_price=float(take_profit_price),
            bid_price=float(bid_price),
            ask_price=float(ask_price),
            spread_bps=spread_bps,
            ideal_fill_price=float(entry_price),
            estimated_fill_price=float(estimated_fill),
            slippage_pct=slippage_pct,
            fill_probability=fill_prob,
            indicators_raw=indicators_raw,
            indicators_interpreted=indicators_interpreted,
            mtf_data=mtf_data,
            adx_value=adx_value,
            atr_value=atr_value,
            regime=regime,
            order_book_depth=order_book_depth,
            position_size_quote=position_size_quote,
            kelly_fraction=kelly_fraction,
            mtf_multiplier=mtf_multiplier,
        )

        # Store in database (following MarketsRecorder pattern)
        with self._sql_manager.get_new_session() as session:
            with session.begin():
                session.add(signal)

        return signal

    def get_signal_count(self, controller_id: str) -> int:
        """Get count of shadow signals for a controller.

        Args:
            controller_id: Controller identifier to count signals for

        Returns:
            Number of signals recorded for the controller
        """
        with self._sql_manager.get_new_session() as session:
            return session.query(ShadowSignal).filter(
                ShadowSignal.controller_id == controller_id
            ).count()

    def get_recent_signals(
        self,
        controller_id: str,
        limit: int = 100
    ) -> List[ShadowSignal]:
        """Get recent shadow signals for a controller, ordered by timestamp desc.

        Args:
            controller_id: Controller identifier to get signals for
            limit: Maximum number of signals to return (default 100)

        Returns:
            List of ShadowSignal ORM instances, ordered by timestamp descending
        """
        with self._sql_manager.get_new_session() as session:
            return (
                session.query(ShadowSignal)
                .filter(ShadowSignal.controller_id == controller_id)
                .order_by(ShadowSignal.timestamp.desc())
                .limit(limit)
                .all()
            )
