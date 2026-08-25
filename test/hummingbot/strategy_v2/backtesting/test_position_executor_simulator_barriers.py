"""
Regression tests for barrier-accurate PnL accounting in PositionExecutorSimulator.

The bug these cover: net_pnl_pct is built from close-to-close returns, while the stop-loss
barrier is detected intra-bar against the candle low. Before the fix, a candle that wicked
through the stop and recovered was booked at the recovered close, so a 2% stop could record
-0.3%. Take-profit was biased the same direction, booking the overshoot instead of the target.

        price
          |            high ---+                  TP touched intra-bar -> book tp_price
          |                    |
          |   entry -----------+------------------
          |                    |
          |   sl_price --------+-----------  <- SL touched -> book sl_price, NOT the close
          |             low ---+
          +--------------------------------- time
"""
from decimal import Decimal

import pandas as pd

from hummingbot.core.data_type.common import OrderType, TradeType
from hummingbot.strategy_v2.backtesting.executors_simulator.position_executor_simulator import PositionExecutorSimulator
from hummingbot.strategy_v2.executors.position_executor.data_types import PositionExecutorConfig, TripleBarrierConfig
from hummingbot.strategy_v2.models.executors import CloseType

START_TS = 1_700_000_000
STEP = 900  # 15m bars, in seconds


def _candles(rows):
    """rows: list of (open, high, low, close). Indexed by timestamp, as the engine supplies."""
    # Everything float, exactly as production builds it: candles_base.py constructs candle frames
    # with dtype=float, and ensure_epoch_index() then yields a float64 "epoch_seconds" index.
    # Both halves matter under pandas 3: an integer index rejects the float slice bound
    # (config.timestamp + time_limit), and an integer timestamp COLUMN makes df['timestamp'].min()
    # an int that matches nothing in a float index, silently producing an empty returns series.
    df = pd.DataFrame(
        [
            {
                "timestamp": float(START_TS + i * STEP),
                "open": float(o),
                "high": float(h),
                "low": float(lo),
                "close": float(c),
            }
            for i, (o, h, lo, c) in enumerate(rows)
        ],
        dtype=float,
    )
    df.index = pd.Index(df["timestamp"].to_numpy(dtype="float64"), dtype="float64", name="epoch_seconds")
    return df


def _config(side=TradeType.BUY, stop_loss="0.02", take_profit="0.06", time_limit=3600 * 4):
    return PositionExecutorConfig(
        timestamp=START_TS,
        connector_name="hyperliquid_perpetual",
        trading_pair="BTC-USD",
        side=side,
        entry_price=Decimal("100"),
        amount=Decimal("10"),
        triple_barrier_config=TripleBarrierConfig(
            stop_loss=Decimal(stop_loss),
            take_profit=Decimal(take_profit),
            time_limit=time_limit,
            open_order_type=OrderType.MARKET,
        ),
    )


def test_stop_loss_books_barrier_price_not_recovered_close():
    """A candle that wicks through the 2% stop and recovers must book -2%, not the close."""
    # entry 100 -> stop at 98. Bar 1 dips to 97 (through the stop) but closes at 99.7.
    df = _candles([(100, 100, 100, 100), (100, 100, 97, 99.7)])
    sim = PositionExecutorSimulator().simulate(df, _config(), trade_cost=0.0)

    assert sim.close_type == CloseType.STOP_LOSS
    booked = sim.executor_simulation["net_pnl_pct"].iloc[-1]
    assert abs(booked - (-0.02)) < 1e-12, f"expected -2% at the barrier, booked {booked:.4%}"


def test_take_profit_books_target_not_overshoot():
    """A candle that blows through the 6% target must book 6%, not the overshoot."""
    # entry 100 -> target at 106. Bar 1 runs to 112 and closes at 109.
    df = _candles([(100, 100, 100, 100), (100, 112, 100, 109)])
    sim = PositionExecutorSimulator().simulate(df, _config(), trade_cost=0.0)

    assert sim.close_type == CloseType.TAKE_PROFIT
    booked = sim.executor_simulation["net_pnl_pct"].iloc[-1]
    assert abs(booked - 0.06) < 1e-12, f"expected 6% at the target, booked {booked:.4%}"


def test_stop_loss_wins_same_bar_tie():
    """When one candle spans both barriers the path is unknowable, so assume the adverse fill."""
    # Bar 1 range 97..112 touches the 98 stop AND the 106 target.
    df = _candles([(100, 100, 100, 100), (100, 112, 97, 105)])
    sim = PositionExecutorSimulator().simulate(df, _config(), trade_cost=0.0)

    assert sim.close_type == CloseType.STOP_LOSS
    assert abs(sim.executor_simulation["net_pnl_pct"].iloc[-1] - (-0.02)) < 1e-12


def test_short_stop_loss_books_barrier_price():
    """Same guarantee on the short side: stop is above entry, triggered by the high."""
    # SELL at 100 -> stop at 102. Bar 1 spikes to 103 but closes back at 100.3.
    df = _candles([(100, 100, 100, 100), (100, 103, 100, 100.3)])
    sim = PositionExecutorSimulator().simulate(df, _config(side=TradeType.SELL), trade_cost=0.0)

    assert sim.close_type == CloseType.STOP_LOSS
    booked = sim.executor_simulation["net_pnl_pct"].iloc[-1]
    assert abs(booked - (-0.02)) < 1e-12, f"expected -2%, booked {booked:.4%}"


def test_trade_cost_is_deducted_from_the_barrier_return():
    df = _candles([(100, 100, 100, 100), (100, 100, 97, 99.7)])
    sim = PositionExecutorSimulator().simulate(df, _config(), trade_cost=0.0012)

    assert sim.close_type == CloseType.STOP_LOSS
    booked = sim.executor_simulation["net_pnl_pct"].iloc[-1]
    assert abs(booked - (-0.02 - 0.0012)) < 1e-12, f"expected -2.12%, booked {booked:.4%}"


def test_net_pnl_quote_matches_barrier_return_on_undoubled_notional():
    """filled_amount_quote is doubled for fee accounting; PnL must not be doubled with it."""
    df = _candles([(100, 100, 100, 100), (100, 100, 97, 99.7)])
    sim = PositionExecutorSimulator().simulate(df, _config(), trade_cost=0.0)

    last = sim.executor_simulation.iloc[-1]
    # amount 10 at entry 100 = 1000 notional; -2% of that is -20.
    assert abs(last["net_pnl_quote"] - (-20.0)) < 1e-9, last["net_pnl_quote"]


def test_time_limit_still_books_the_close():
    """Time-limit exits are market exits at the bar close; that behaviour is unchanged."""
    # Never touches either barrier. time_limit of 1800s closes at the second bar.
    df = _candles([(100, 100, 100, 100), (100, 101, 99.5, 100.5), (100, 101, 99, 100.4)])
    sim = PositionExecutorSimulator().simulate(df, _config(time_limit=1800), trade_cost=0.0)

    assert sim.close_type == CloseType.TIME_LIMIT
    booked = sim.executor_simulation["net_pnl_pct"].iloc[-1]
    assert abs(booked - 0.004) < 1e-9, f"expected the close-based +0.4%, booked {booked:.4%}"
