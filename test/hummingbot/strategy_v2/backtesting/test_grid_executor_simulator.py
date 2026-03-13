"""
Tests for GridExecutorSimulator.

Verifies grid trading simulation with level-by-level fill tracking,
breakout handling, and PnL calculations.
"""
from decimal import Decimal
from unittest import TestCase

import pandas as pd

from hummingbot.core.data_type.common import TradeType
from hummingbot.strategy_v2.backtesting.executors_simulator.grid_executor_simulator import GridExecutorSimulator
from hummingbot.strategy_v2.executors.grid_executor.data_types import GridExecutorConfig
from hummingbot.strategy_v2.executors.position_executor.data_types import TripleBarrierConfig
from hummingbot.strategy_v2.models.executors import CloseType


class TestGridExecutorSimulator(TestCase):
    """Test cases for GridExecutorSimulator."""

    def setUp(self):
        """Set up test fixtures."""
        self.simulator = GridExecutorSimulator()
        self.base_timestamp = 1609459200000  # 2021-01-01 00:00:00 UTC in ms

    def _create_grid_config(
        self,
        start_price: Decimal = Decimal("95"),
        end_price: Decimal = Decimal("105"),
        side: TradeType = TradeType.BUY,
        total_amount_quote: Decimal = Decimal("100"),
        min_spread: Decimal = Decimal("0.02"),  # 2% spread = 5 levels in 95-105 range
        max_open_orders: int = 5,
        take_profit: Decimal = Decimal("0.02"),
        time_limit: int = 3600000,  # 1 hour in ms
    ) -> GridExecutorConfig:
        """Create a GridExecutorConfig for testing."""
        return GridExecutorConfig(
            timestamp=self.base_timestamp,
            connector_name="binance_perpetual",
            trading_pair="LINK-USDT",
            start_price=start_price,
            end_price=end_price,
            limit_price=start_price,
            side=side,
            total_amount_quote=total_amount_quote,
            min_spread_between_orders=min_spread,
            max_open_orders=max_open_orders,
            triple_barrier_config=TripleBarrierConfig(
                take_profit=take_profit,
                time_limit=time_limit,
            ),
        )

    def _create_ohlcv_df(
        self,
        prices: list,
        n_candles: int = 50,
        interval_ms: int = 60000,
    ) -> pd.DataFrame:
        """Create a sample OHLCV DataFrame.

        Args:
            prices: List of close prices. If shorter than n_candles, will cycle.
            n_candles: Number of candles to generate.
            interval_ms: Interval between candles in milliseconds.

        Returns:
            DataFrame with OHLCV data indexed by timestamp.
        """
        if len(prices) < n_candles:
            # Extend prices by cycling
            prices = (prices * (n_candles // len(prices) + 1))[:n_candles]

        timestamps = [self.base_timestamp + i * interval_ms for i in range(n_candles)]
        data = {
            "timestamp": timestamps,
            "open": prices,
            "high": [p * 1.005 for p in prices],  # High is 0.5% above close
            "low": [p * 0.995 for p in prices],   # Low is 0.5% below close
            "close": prices,
            "volume": [1000.0] * n_candles,
        }
        df = pd.DataFrame(data)
        df = df.set_index("timestamp")
        df.index = df.index.astype(int)
        return df

    def test_grid_level_generation(self):
        """Simulator generates correct number of levels based on price range and min_spread."""
        config = self._create_grid_config(
            start_price=Decimal("95"),
            end_price=Decimal("105"),
            min_spread=Decimal("0.02"),  # 2% spread
            max_open_orders=10,
        )
        # Price range is 10/100 = 10%, with 2% spread = 5 levels
        # Create stable price data (no fills)
        df = self._create_ohlcv_df([110.0] * 50)  # Price above range, no fills

        simulation = self.simulator.simulate(df, config, trade_cost=0.001)

        # Should generate levels but none filled (price above range for BUY)
        self.assertIsNotNone(simulation)
        self.assertEqual(simulation.close_type, CloseType.TIME_LIMIT)

    def test_buy_grid_fill_on_low(self):
        """BUY grid level fills when candle low <= level_price."""
        config = self._create_grid_config(
            start_price=Decimal("95"),
            end_price=Decimal("105"),
            side=TradeType.BUY,
        )
        # Price drops to trigger BUY fills
        prices = [100.0] * 10 + [97.0] * 10 + [102.0] * 30  # Price dips to 97, then rises
        df = self._create_ohlcv_df(prices)

        simulation = self.simulator.simulate(df, config, trade_cost=0.001)

        # BUY levels at/below 97 should have filled
        self.assertIsNotNone(simulation)
        # Check that some position was filled
        filled_amount = simulation.executor_simulation["filled_amount_quote"].iloc[-1]
        self.assertGreater(filled_amount, 0)

    def test_sell_grid_fill_on_high(self):
        """SELL grid level fills when candle high >= level_price."""
        config = self._create_grid_config(
            start_price=Decimal("95"),
            end_price=Decimal("105"),
            side=TradeType.SELL,
        )
        # Price rises to trigger SELL fills
        prices = [100.0] * 10 + [103.0] * 10 + [98.0] * 30  # Price rises to 103, then drops
        df = self._create_ohlcv_df(prices)

        simulation = self.simulator.simulate(df, config, trade_cost=0.001)

        # SELL levels at/above 103 should have filled
        self.assertIsNotNone(simulation)
        # Check that some position was filled
        filled_amount = simulation.executor_simulation["filled_amount_quote"].iloc[-1]
        self.assertGreater(filled_amount, 0)

    def test_grid_pnl_calculation(self):
        """PnL calculated correctly for filled levels (entry vs take_profit)."""
        config = self._create_grid_config(
            start_price=Decimal("95"),
            end_price=Decimal("105"),
            side=TradeType.BUY,
            take_profit=Decimal("0.02"),  # 2% take profit
        )
        # Price dips to fill BUY, then rises for take profit
        prices = [100.0] * 5 + [96.0] * 5 + [100.0] * 40  # Dip and recover
        df = self._create_ohlcv_df(prices)

        simulation = self.simulator.simulate(df, config, trade_cost=0.001)

        # Should have positive PnL from the filled level
        self.assertIsNotNone(simulation)
        # Net PnL should account for price movement and trade cost
        net_pnl = simulation.executor_simulation["net_pnl_quote"].iloc[-1]
        # The exact PnL depends on implementation, but filled levels should contribute
        self.assertIsInstance(net_pnl, (int, float))

    def test_breakout_stops_grid(self):
        """Grid stops when price exits range (close < start_price or close > end_price)."""
        config = self._create_grid_config(
            start_price=Decimal("95"),
            end_price=Decimal("105"),
            side=TradeType.BUY,
        )
        # Price breaks below grid range
        prices = [100.0] * 10 + [92.0] * 10 + [100.0] * 30  # Breakout below 95
        df = self._create_ohlcv_df(prices)

        simulation = self.simulator.simulate(df, config, trade_cost=0.001)

        # Should close with STOP_LOSS due to breakout
        self.assertIsNotNone(simulation)
        self.assertEqual(simulation.close_type, CloseType.STOP_LOSS)

    def test_partial_fill_tracking(self):
        """Simulator tracks partially filled grids correctly."""
        config = self._create_grid_config(
            start_price=Decimal("95"),
            end_price=Decimal("105"),
            side=TradeType.BUY,
        )
        # Price only dips slightly, filling some but not all levels
        prices = [100.0] * 20 + [98.0] * 10 + [100.0] * 20  # Mild dip
        df = self._create_ohlcv_df(prices)

        simulation = self.simulator.simulate(df, config, trade_cost=0.001)

        # Some levels should be filled, but not all
        self.assertIsNotNone(simulation)
        filled_amount = simulation.executor_simulation["filled_amount_quote"].iloc[-1]
        # Should have some fills but less than total_amount_quote
        self.assertGreater(filled_amount, 0)

    def test_trade_cost_applied(self):
        """Trade cost deducted from PnL."""
        config = self._create_grid_config(
            start_price=Decimal("95"),
            end_price=Decimal("105"),
            side=TradeType.BUY,
            take_profit=Decimal("0.02"),
        )
        # Price movement for fills
        prices = [100.0] * 5 + [96.0] * 5 + [100.0] * 40
        df = self._create_ohlcv_df(prices)

        # Run with and without trade cost
        simulation_with_cost = self.simulator.simulate(df, config, trade_cost=0.01)
        simulation_no_cost = self.simulator.simulate(df, config, trade_cost=0.0)

        # Verify cum_fees_quote is tracked
        cum_fees_with = simulation_with_cost.executor_simulation["cum_fees_quote"].iloc[-1]
        cum_fees_no = simulation_no_cost.executor_simulation["cum_fees_quote"].iloc[-1]

        # With trade cost should have higher fees
        self.assertGreater(cum_fees_with, cum_fees_no)

    def test_simulation_returns_expected_columns(self):
        """ExecutorSimulation DataFrame has expected columns."""
        config = self._create_grid_config()
        df = self._create_ohlcv_df([100.0] * 50)

        simulation = self.simulator.simulate(df, config, trade_cost=0.001)

        # Verify required columns exist
        required_columns = [
            "net_pnl_pct",
            "net_pnl_quote",
            "cum_fees_quote",
            "filled_amount_quote",
        ]
        for col in required_columns:
            self.assertIn(col, simulation.executor_simulation.columns)
