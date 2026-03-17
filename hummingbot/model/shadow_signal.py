"""
ShadowSignal SQLAlchemy ORM model for shadow mode signal logging.

Stores comprehensive trade decision data for later analysis without executing real orders.
Schema designed per CONTEXT.md decisions for Phase 10 Shadow Mode Infrastructure.

Key features:
- Millisecond timestamp precision for latency analysis
- Both raw and interpreted indicator values
- Multi-timeframe confirmation data
- Slippage and fill probability modeling
- Order book depth snapshots (top 5 levels)
"""
from sqlalchemy import JSON, BigInteger, Column, Float, Index, Text

from hummingbot.model import HummingbotBase


class ShadowSignal(HummingbotBase):
    """
    SQLAlchemy ORM model for shadow mode signal logging.

    Records trade decisions with all context needed for analysis:
    - Entry/stop/TP prices
    - Market data (bid/ask, spread, order book)
    - Indicator values (raw and interpreted)
    - Multi-timeframe data
    - Slippage and fill probability estimates

    Table: ShadowSignals
    """
    __tablename__ = "ShadowSignals"
    __table_args__ = (
        Index("ss_timestamp", "timestamp"),
        Index("ss_trading_pair", "trading_pair"),
        Index("ss_signal_type", "signal_type"),
        Index("ss_controller_id", "controller_id"),
    )

    # Primary key - UUID string
    id = Column(Text, primary_key=True)

    # Timing - BigInteger for millisecond precision (e.g., 1710590400123)
    timestamp = Column(BigInteger, nullable=False)

    # Identity
    controller_id = Column(Text, nullable=False)
    trading_pair = Column(Text, nullable=False)

    # Signal info
    signal_type = Column(Text, nullable=False)  # 'long' or 'short'
    signal_strength = Column(Float, nullable=False)  # 0.0 to 1.0

    # Price data
    entry_price = Column(Float, nullable=False)
    stop_loss_price = Column(Float, nullable=False)
    take_profit_price = Column(Float, nullable=False)
    bid_price = Column(Float, nullable=False)
    ask_price = Column(Float, nullable=False)
    spread_bps = Column(Float, nullable=False)  # Spread in basis points

    # Slippage modeling (per CONTEXT.md)
    ideal_fill_price = Column(Float, nullable=False)  # Entry price without slippage
    estimated_fill_price = Column(Float, nullable=False)  # Entry price with slippage applied
    slippage_pct = Column(Float, nullable=False)  # Applied slippage percentage
    fill_probability = Column(Float, nullable=False)  # 0.0 to 1.0

    # Indicators - JSON columns for flexible storage
    # Raw values: {"rsi": 42.3, "macd_hist": 0.0023, "bbp": 0.85}
    indicators_raw = Column(JSON, nullable=False)
    # Interpreted: {"rsi": "bullish", "macd": "neutral", "bb": "bullish"}
    indicators_interpreted = Column(JSON, nullable=False)

    # Multi-timeframe data (per CONTEXT.md - 5m entry + 1h trend + 4h direction)
    # {"5m": {...}, "1h": {...}, "4h": {...}}
    mtf_data = Column(JSON, nullable=False)

    # Regime and risk metrics
    adx_value = Column(Float, nullable=False)  # ADX indicator value
    atr_value = Column(Float, nullable=False)  # ATR value for volatility
    regime = Column(Text, nullable=False)  # 'trending' or 'ranging'

    # Order book snapshot - top 5 levels per side (per CONTEXT.md)
    # {"bids": [[price, vol], ...], "asks": [[price, vol], ...]}
    order_book_depth = Column(JSON, nullable=False)

    # Position sizing
    position_size_quote = Column(Float, nullable=False)  # Size in quote currency
    kelly_fraction = Column(Float, nullable=True)  # Optional Kelly criterion fraction
    mtf_multiplier = Column(Float, nullable=True)  # Optional MTF size adjustment
