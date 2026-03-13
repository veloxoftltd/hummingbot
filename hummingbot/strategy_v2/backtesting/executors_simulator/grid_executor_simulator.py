"""
Grid executor simulator for backtesting grid trading strategies.

Simulates grid trading with level-by-level fill tracking, following the
pattern established by DCAExecutorSimulator.
"""
from decimal import Decimal
from typing import List, Tuple

import pandas as pd

from hummingbot.core.data_type.common import TradeType
from hummingbot.strategy_v2.backtesting.executor_simulator_base import ExecutorSimulation, ExecutorSimulatorBase
from hummingbot.strategy_v2.executors.grid_executor.data_types import GridExecutorConfig
from hummingbot.strategy_v2.models.executors import CloseType


class GridExecutorSimulator(ExecutorSimulatorBase):
    """Grid trading simulator with level-by-level fill tracking.

    Per CONTEXT.md decisions:
    - Fill logic: trigger when OHLCV high/low crosses grid level price
    - Individual level tracking: track each grid level separately
    - Breakout handling: stop and record loss when price exits grid range
    """

    @staticmethod
    def generate_grid_levels(
        start_price: Decimal,
        end_price: Decimal,
        min_spread: Decimal,
        max_open_orders: int,
        total_amount_quote: Decimal,
        side: TradeType,
    ) -> List[Tuple[Decimal, Decimal]]:
        """Generate grid levels (price, amount) based on configuration.

        Args:
            start_price: Lower bound of grid range
            end_price: Upper bound of grid range
            min_spread: Minimum spread between orders as decimal (e.g., 0.02 for 2%)
            max_open_orders: Maximum number of grid levels
            total_amount_quote: Total quote amount to distribute across levels
            side: Trade side (BUY or SELL)

        Returns:
            List of (price, amount_quote) tuples for each grid level
        """
        # Calculate price range
        price_range = end_price - start_price
        mid_price = (start_price + end_price) / 2

        # Calculate number of levels based on spread
        # min_spread is relative to price, so spread_amount = mid_price * min_spread
        spread_amount = mid_price * min_spread
        if spread_amount <= 0:
            return []

        # Number of levels = range / spread, capped by max_open_orders
        n_levels = min(max_open_orders, max(1, int(price_range / spread_amount)))

        if n_levels <= 0:
            return []

        # Calculate level spacing
        level_spacing = price_range / Decimal(n_levels)

        # Amount per level
        amount_per_level = total_amount_quote / Decimal(n_levels)

        # Generate levels
        levels = []
        for i in range(n_levels):
            if side == TradeType.BUY:
                # BUY: levels from start_price upward
                level_price = start_price + level_spacing * Decimal(i)
            else:
                # SELL: levels from end_price downward
                level_price = end_price - level_spacing * Decimal(i)
            levels.append((level_price, amount_per_level))

        return levels

    def simulate(
        self,
        df: pd.DataFrame,
        config: GridExecutorConfig,
        trade_cost: float,
    ) -> ExecutorSimulation:
        """Simulates grid trading based on provided configuration and market data.

        Args:
            df: DataFrame with OHLCV data, indexed by timestamp
            config: Grid executor configuration
            trade_cost: Cost per trade as decimal (e.g., 0.001 for 0.1%)

        Returns:
            ExecutorSimulation with execution results
        """
        # Extract configuration
        start_price = config.start_price
        end_price = config.end_price
        side = config.side
        side_multiplier = 1 if side == TradeType.BUY else -1

        # Time limit handling
        last_timestamp = df.index.max()
        tl = config.triple_barrier_config.time_limit if config.triple_barrier_config.time_limit else None
        tl_timestamp = config.timestamp + tl if tl else last_timestamp

        # Filter dataframe by time limit
        df_filtered = df[:tl_timestamp].copy()

        # Initialize tracking columns
        df_filtered['net_pnl_pct'] = 0.0
        df_filtered['net_pnl_quote'] = 0.0
        df_filtered['cum_fees_quote'] = 0.0
        df_filtered['filled_amount_quote'] = 0.0
        df_filtered['current_position_average_price'] = float((start_price + end_price) / 2)

        # Generate grid levels
        levels = self.generate_grid_levels(
            start_price=start_price,
            end_price=end_price,
            min_spread=config.min_spread_between_orders,
            max_open_orders=config.max_open_orders,
            total_amount_quote=config.total_amount_quote,
            side=side,
        )

        if not levels:
            return ExecutorSimulation(
                config=config,
                executor_simulation=df_filtered,
                close_type=CloseType.FAILED,
            )

        # Track each level's state
        filled_levels = []
        close_type = CloseType.TIME_LIMIT
        breakout_timestamp = None

        # Take profit percentage from config
        tp_pct = float(config.triple_barrier_config.take_profit) if config.triple_barrier_config.take_profit else None

        for i, (level_price, level_amount) in enumerate(levels):
            level_price_float = float(level_price)
            level_amount_float = float(level_amount)

            # Check for entry fill
            if side == TradeType.BUY:
                # BUY fills when low <= level_price
                entry_condition = df_filtered['low'] <= level_price_float
            else:
                # SELL fills when high >= level_price
                entry_condition = df_filtered['high'] >= level_price_float

            entry_rows = df_filtered[entry_condition]
            if entry_rows.empty:
                continue

            entry_timestamp = entry_rows.index.min()

            # Calculate take profit price
            if tp_pct:
                if side == TradeType.BUY:
                    tp_price = level_price_float * (1 + tp_pct)
                else:
                    tp_price = level_price_float * (1 - tp_pct)
            else:
                tp_price = None

            # Check for take profit exit after entry
            exit_timestamp = None
            exit_type = None

            if tp_price:
                returns_df = df_filtered.loc[entry_timestamp:]
                if side == TradeType.BUY:
                    # BUY take profit when high >= tp_price
                    tp_condition = returns_df['high'] >= tp_price
                else:
                    # SELL take profit when low <= tp_price
                    tp_condition = returns_df['low'] <= tp_price

                tp_rows = returns_df[tp_condition]
                if not tp_rows.empty:
                    exit_timestamp = tp_rows.index.min()
                    exit_type = CloseType.TAKE_PROFIT

            filled_levels.append({
                'level': i,
                'price': level_price_float,
                'amount': level_amount_float,
                'entry_timestamp': entry_timestamp,
                'exit_timestamp': exit_timestamp,
                'exit_type': exit_type,
                'tp_price': tp_price,
            })

        # Check for breakout condition
        breakout_below = df_filtered['close'] < float(start_price)
        breakout_above = df_filtered['close'] > float(end_price)

        if breakout_below.any():
            breakout_timestamp = df_filtered[breakout_below].index.min()
            close_type = CloseType.STOP_LOSS
        elif breakout_above.any():
            breakout_timestamp = df_filtered[breakout_above].index.min()
            close_type = CloseType.STOP_LOSS

        # If breakout occurred, truncate to breakout time
        if breakout_timestamp is not None:
            df_filtered = df_filtered[:breakout_timestamp].copy()
            # Re-initialize columns after truncation
            df_filtered['net_pnl_pct'] = 0.0
            df_filtered['net_pnl_quote'] = 0.0
            df_filtered['cum_fees_quote'] = 0.0
            df_filtered['filled_amount_quote'] = 0.0
            df_filtered['current_position_average_price'] = float((start_price + end_price) / 2)

        # Calculate aggregated PnL across all filled levels
        for level_info in filled_levels:
            entry_ts = level_info['entry_timestamp']
            exit_ts = level_info['exit_timestamp']
            level_amount = level_info['amount']
            level_price = level_info['price']

            # Skip if entry is after our truncated timeframe
            if entry_ts not in df_filtered.index:
                continue

            # Mark filled amount from entry onwards
            df_filtered.loc[entry_ts:, f'filled_amount_{level_info["level"]}'] = level_amount

            # Calculate returns from entry
            if exit_ts and exit_ts in df_filtered.index:
                # Level completed with take profit
                returns_slice = df_filtered.loc[entry_ts:exit_ts]
            else:
                # Level still open or truncated
                returns_slice = df_filtered.loc[entry_ts:]

            if not returns_slice.empty:
                # Calculate returns based on price movement
                entry_price = level_price
                returns = (returns_slice['close'] - entry_price) / entry_price * side_multiplier - trade_cost
                df_filtered.loc[returns_slice.index, f'net_pnl_{level_info["level"]}'] = returns * level_amount

        # Aggregate all level contributions
        level_filled_cols = [c for c in df_filtered.columns if c.startswith('filled_amount_') and c != 'filled_amount_quote']
        level_pnl_cols = [c for c in df_filtered.columns if c.startswith('net_pnl_') and c not in ['net_pnl_pct', 'net_pnl_quote']]

        if level_filled_cols:
            df_filtered['filled_amount_quote'] = df_filtered[level_filled_cols].sum(axis=1).fillna(0)
        if level_pnl_cols:
            df_filtered['net_pnl_quote'] = df_filtered[level_pnl_cols].sum(axis=1).fillna(0)

        # Calculate cumulative fees
        df_filtered['cum_fees_quote'] = trade_cost * df_filtered['filled_amount_quote']

        # Calculate net PnL percentage
        filled_mask = df_filtered['filled_amount_quote'] > 0
        df_filtered.loc[filled_mask, 'net_pnl_pct'] = (
            df_filtered.loc[filled_mask, 'net_pnl_quote'] /
            df_filtered.loc[filled_mask, 'filled_amount_quote']
        )

        # Double filled amount at last row (matches DCA/Position pattern for closing)
        if not df_filtered.empty and df_filtered['filled_amount_quote'].iloc[-1] > 0:
            df_filtered.loc[df_filtered.index[-1], 'filled_amount_quote'] = (
                df_filtered['filled_amount_quote'].iloc[-1] * 2
            )

        # Determine final close type
        if not filled_levels:
            close_type = CloseType.TIME_LIMIT
        elif close_type != CloseType.STOP_LOSS:
            # Check if all levels completed with take profit
            all_completed = all(
                level.get('exit_type') == CloseType.TAKE_PROFIT
                for level in filled_levels
            )
            if all_completed:
                close_type = CloseType.TAKE_PROFIT
            else:
                close_type = CloseType.TIME_LIMIT

        # Drop intermediate columns
        cols_to_drop = [c for c in df_filtered.columns if c.startswith('filled_amount_') and c != 'filled_amount_quote']
        cols_to_drop += [c for c in df_filtered.columns if c.startswith('net_pnl_') and c not in ['net_pnl_pct', 'net_pnl_quote']]
        df_filtered = df_filtered.drop(columns=cols_to_drop, errors='ignore')

        return ExecutorSimulation(
            config=config,
            executor_simulation=df_filtered,
            close_type=close_type,
        )
