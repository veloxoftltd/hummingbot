"""
Multi-Timeframe Confluence Strategy Backtest

Strategy Logic:
- 4h: Trend direction (EMA 50 vs EMA 200)
- 1h: Momentum confirmation (ADX > 25 = trending)
- 15m: Entry timing (RSI oversold/overbought)

Only trade WITH the trend:
- LONG: 4h uptrend + 1h trending + 15m RSI < 35
- SHORT: 4h downtrend + 1h trending + 15m RSI > 65
"""
import asyncio
from datetime import datetime
from decimal import Decimal
from typing import Dict, List, Optional

import pandas as pd
import pandas_ta as ta

from hummingbot.data_feed.candles_feed.candles_factory import CandlesFactory
from hummingbot.data_feed.candles_feed.data_types import CandlesConfig

# Configuration
PAIRS = ["BTC-USDT", "ETH-USDT", "DOGE-USDT", "XRP-USDT", "LINK-USDT", "ADA-USDT"]
EXCHANGE = "binance_perpetual"
DAYS_BACK = 30
TRADE_COST = 0.001  # 0.1%
POSITION_SIZE = Decimal("1000")  # $1000 per trade
LEVERAGE = 10
STOP_LOSS = Decimal("0.02")  # 2%
TAKE_PROFIT = Decimal("0.04")  # 4%

# Multi-timeframe settings
TREND_TF = "4h"      # Trend direction
MOMENTUM_TF = "1h"   # Momentum confirmation
ENTRY_TF = "15m"     # Entry timing

# Indicator settings
EMA_FAST = 50
EMA_SLOW = 200
ADX_LENGTH = 14
ADX_THRESHOLD = 25
RSI_LENGTH = 14
RSI_OVERSOLD = 35
RSI_OVERBOUGHT = 65


class MultiTimeframeBacktest:
    def __init__(self, pair: str):
        self.pair = pair
        self.candles_4h: Optional[pd.DataFrame] = None
        self.candles_1h: Optional[pd.DataFrame] = None
        self.candles_15m: Optional[pd.DataFrame] = None

    async def fetch_candles(self, interval: str, max_records: int) -> pd.DataFrame:
        """Fetch historical candles."""
        config = CandlesConfig(
            connector=EXCHANGE,
            trading_pair=self.pair,
            interval=interval,
            max_records=max_records
        )
        candles = CandlesFactory.get_candle(config)
        await candles.start()

        # Wait for data
        for _ in range(30):
            if candles.is_ready:
                break
            await asyncio.sleep(1)

        df = candles.candles_df.copy()
        await candles.stop()
        return df

    def calculate_indicators(self, df: pd.DataFrame, timeframe: str) -> pd.DataFrame:
        """Calculate indicators based on timeframe role."""
        df = df.copy()

        if timeframe == TREND_TF:
            # Trend: EMA crossover
            df[f'ema_{EMA_FAST}'] = ta.ema(df['close'], length=EMA_FAST)
            df[f'ema_{EMA_SLOW}'] = ta.ema(df['close'], length=EMA_SLOW)
            df['trend'] = (df[f'ema_{EMA_FAST}'] > df[f'ema_{EMA_SLOW}']).astype(int)
            df.loc[df[f'ema_{EMA_FAST}'] < df[f'ema_{EMA_SLOW}'], 'trend'] = -1

        elif timeframe == MOMENTUM_TF:
            # Momentum: ADX
            adx_df = ta.adx(df['high'], df['low'], df['close'], length=ADX_LENGTH)
            df['adx'] = adx_df[f'ADX_{ADX_LENGTH}']
            df['trending'] = df['adx'] > ADX_THRESHOLD

        elif timeframe == ENTRY_TF:
            # Entry: RSI
            df['rsi'] = ta.rsi(df['close'], length=RSI_LENGTH)

        return df

    def align_timeframes(self) -> pd.DataFrame:
        """Align all timeframes to 15m resolution for backtesting."""
        # Use 15m as base
        df = self.candles_15m.copy()
        df['timestamp'] = pd.to_datetime(df['timestamp'], unit='s')
        df = df.set_index('timestamp')

        # Align 1h and 4h data onto the 15m grid.
        #
        # Candle timestamps are OPEN times, so an indicator computed from a bar's close is not
        # knowable until that bar ends. Resampling straight onto 15m used to spread each HTF
        # value across its OWN interval, handing every 15m bar up to one hour (1h features) or
        # four hours (4h features) of future data. shift(freq=...) moves each bar's stamp to
        # its close first, so ffill can only carry values that already existed.
        df_1h = self.candles_1h.copy()
        df_1h['timestamp'] = pd.to_datetime(df_1h['timestamp'], unit='s')
        df_1h = df_1h.set_index('timestamp')
        df_1h = df_1h[['adx', 'trending']].shift(freq='1h').resample('15min').ffill()

        df_4h = self.candles_4h.copy()
        df_4h['timestamp'] = pd.to_datetime(df_4h['timestamp'], unit='s')
        df_4h = df_4h.set_index('timestamp')
        df_4h = (df_4h[['trend', f'ema_{EMA_FAST}', f'ema_{EMA_SLOW}']]
                 .shift(freq='4h').resample('15min').ffill())

        # Merge
        df = df.join(df_1h, rsuffix='_1h')
        df = df.join(df_4h, rsuffix='_4h')

        return df.dropna()

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """Generate trading signals based on multi-timeframe confluence."""
        df = df.copy()
        df['signal'] = 0

        # LONG: 4h uptrend + 1h trending + 15m RSI oversold
        long_condition = (
            (df['trend'] == 1) &           # 4h uptrend
            (df['trending']) &      # 1h ADX > 25
            (df['rsi'] < RSI_OVERSOLD)      # 15m RSI oversold
        )

        # SHORT: 4h downtrend + 1h trending + 15m RSI overbought
        short_condition = (
            (df['trend'] == -1) &          # 4h downtrend
            (df['trending']) &      # 1h ADX > 25
            (df['rsi'] > RSI_OVERBOUGHT)   # 15m RSI overbought
        )

        df.loc[long_condition, 'signal'] = 1
        df.loc[short_condition, 'signal'] = -1

        return df

    def simulate_trades(self, df: pd.DataFrame) -> Dict:
        """Simulate trades with triple barrier."""
        trades = []
        position = None

        for i, row in df.iterrows():
            # Check if we have an open position
            if position is not None:
                entry_price = position['entry_price']
                side = position['side']

                # Calculate PnL
                if side == 1:  # Long
                    pnl_pct = (row['close'] - entry_price) / entry_price
                else:  # Short
                    pnl_pct = (entry_price - row['close']) / entry_price

                # Check exit conditions
                exit_reason = None
                if pnl_pct <= -float(STOP_LOSS):
                    exit_reason = 'stop_loss'
                    pnl_pct = -float(STOP_LOSS)
                elif pnl_pct >= float(TAKE_PROFIT):
                    exit_reason = 'take_profit'
                    pnl_pct = float(TAKE_PROFIT)
                elif (i - position['entry_time']).total_seconds() > 4 * 3600:
                    exit_reason = 'time_limit'

                if exit_reason:
                    # Close position
                    pnl_after_costs = pnl_pct - (2 * TRADE_COST)  # Entry + exit
                    trades.append({
                        'entry_time': position['entry_time'],
                        'exit_time': i,
                        'side': 'LONG' if side == 1 else 'SHORT',
                        'entry_price': entry_price,
                        'exit_price': row['close'],
                        'pnl_pct': pnl_after_costs,
                        'exit_reason': exit_reason
                    })
                    position = None

            # Check for new signal (only if no position)
            if position is None and row['signal'] != 0:
                position = {
                    'entry_time': i,
                    'entry_price': row['close'],
                    'side': row['signal']
                }

        return self.calculate_metrics(trades)

    def calculate_metrics(self, trades: List[Dict]) -> Dict:
        """Calculate backtest metrics."""
        if not trades:
            return {
                'pair': self.pair,
                'total_trades': 0,
                'win_rate': 0,
                'total_pnl_pct': 0,
                'avg_pnl_pct': 0,
                'profit_factor': 0,
                'max_drawdown_pct': 0,
                'sharpe_ratio': 0,
                'long_trades': 0,
                'short_trades': 0
            }

        df_trades = pd.DataFrame(trades)

        wins = df_trades[df_trades['pnl_pct'] > 0]
        losses = df_trades[df_trades['pnl_pct'] <= 0]

        total_profit = wins['pnl_pct'].sum() if len(wins) > 0 else 0
        total_loss = abs(losses['pnl_pct'].sum()) if len(losses) > 0 else 0

        # Calculate drawdown
        cumulative = df_trades['pnl_pct'].cumsum()
        rolling_max = cumulative.expanding().max()
        drawdown = cumulative - rolling_max
        max_drawdown = drawdown.min()

        # Sharpe ratio (simplified - daily returns approximation)
        returns = df_trades['pnl_pct']
        sharpe = (returns.mean() / returns.std() * (252 ** 0.5)) if returns.std() > 0 else 0

        return {
            'pair': self.pair,
            'total_trades': len(trades),
            'win_rate': len(wins) / len(trades) * 100,
            'total_pnl_pct': df_trades['pnl_pct'].sum() * 100,
            'avg_pnl_pct': df_trades['pnl_pct'].mean() * 100,
            'profit_factor': total_profit / total_loss if total_loss > 0 else float('inf'),
            'max_drawdown_pct': max_drawdown * 100,
            'sharpe_ratio': sharpe,
            'long_trades': len(df_trades[df_trades['side'] == 'LONG']),
            'short_trades': len(df_trades[df_trades['side'] == 'SHORT']),
            'stop_losses': len(df_trades[df_trades['exit_reason'] == 'stop_loss']),
            'take_profits': len(df_trades[df_trades['exit_reason'] == 'take_profit']),
            'time_exits': len(df_trades[df_trades['exit_reason'] == 'time_limit'])
        }

    async def run(self) -> Dict:
        """Run the backtest."""
        print(f"\n{'=' * 50}")
        print(f"Backtesting {self.pair}")
        print(f"{'=' * 50}")

        # Fetch candles for each timeframe
        print(f"  Fetching {TREND_TF} candles...")
        self.candles_4h = await self.fetch_candles(TREND_TF, 500)
        self.candles_4h = self.calculate_indicators(self.candles_4h, TREND_TF)

        print(f"  Fetching {MOMENTUM_TF} candles...")
        self.candles_1h = await self.fetch_candles(MOMENTUM_TF, 1000)
        self.candles_1h = self.calculate_indicators(self.candles_1h, MOMENTUM_TF)

        print(f"  Fetching {ENTRY_TF} candles...")
        self.candles_15m = await self.fetch_candles(ENTRY_TF, 3000)
        self.candles_15m = self.calculate_indicators(self.candles_15m, ENTRY_TF)

        # Align and generate signals
        print("  Aligning timeframes...")
        df = self.align_timeframes()

        print("  Generating signals...")
        df = self.generate_signals(df)

        signal_count = (df['signal'] != 0).sum()
        print(f"  Found {signal_count} potential signals")

        # Simulate trades
        print("  Simulating trades...")
        metrics = self.simulate_trades(df)

        return metrics


async def main():
    print("\n" + "=" * 60)
    print("MULTI-TIMEFRAME CONFLUENCE STRATEGY BACKTEST")
    print("=" * 60)
    print("\nStrategy:")
    print(f"  - {TREND_TF}: Trend (EMA {EMA_FAST}/{EMA_SLOW})")
    print(f"  - {MOMENTUM_TF}: Momentum (ADX > {ADX_THRESHOLD})")
    print(f"  - {ENTRY_TF}: Entry (RSI {RSI_OVERSOLD}/{RSI_OVERBOUGHT})")
    print("\nRisk Management:")
    print(f"  - Stop Loss: {float(STOP_LOSS) * 100}%")
    print(f"  - Take Profit: {float(TAKE_PROFIT) * 100}%")
    print("  - Time Limit: 4 hours")
    print(f"  - Trade Cost: {TRADE_COST * 100}%")

    results = []
    for pair in PAIRS:
        try:
            backtest = MultiTimeframeBacktest(pair)
            metrics = await backtest.run()
            results.append(metrics)

            print(f"\n  Results for {pair}:")
            print(f"    Trades: {metrics['total_trades']} (L:{metrics['long_trades']}/S:{metrics['short_trades']})")
            print(f"    Win Rate: {metrics['win_rate']:.1f}%")
            print(f"    Total PnL: {metrics['total_pnl_pct']:.2f}%")
            print(f"    Sharpe: {metrics['sharpe_ratio']:.2f}")
            print(f"    Profit Factor: {metrics['profit_factor']:.2f}")
            print(f"    Max DD: {metrics['max_drawdown_pct']:.2f}%")

        except Exception as e:
            print(f"  Error backtesting {pair}: {e}")
            results.append({'pair': pair, 'error': str(e)})

    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)

    valid_results = [r for r in results if 'error' not in r and r['total_trades'] > 0]

    if valid_results:
        df_results = pd.DataFrame(valid_results)
        print(f"\n{'Pair':<12} {'Trades':>7} {'Win%':>7} {'PnL%':>8} {'Sharpe':>7} {'PF':>6} {'MaxDD%':>8}")
        print("-" * 60)
        for _, row in df_results.iterrows():
            print(f"{row['pair']:<12} {row['total_trades']:>7} {row['win_rate']:>6.1f}% {row['total_pnl_pct']:>7.2f}% {row['sharpe_ratio']:>7.2f} {row['profit_factor']:>6.2f} {row['max_drawdown_pct']:>7.2f}%")

        print("-" * 60)
        print(f"{'AVERAGE':<12} {df_results['total_trades'].mean():>7.0f} {df_results['win_rate'].mean():>6.1f}% {df_results['total_pnl_pct'].mean():>7.2f}% {df_results['sharpe_ratio'].mean():>7.2f} {df_results['profit_factor'].mean():>6.2f} {df_results['max_drawdown_pct'].mean():>7.2f}%")
        print(f"{'TOTAL':<12} {df_results['total_trades'].sum():>7.0f} {'-':>7} {df_results['total_pnl_pct'].sum():>7.2f}%")

    # Save results
    output_file = f"scripts/output/mtf_backtest_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    import json
    with open(output_file, 'w') as f:
        json.dump({
            'strategy': 'multi_timeframe_confluence',
            'settings': {
                'trend_tf': TREND_TF,
                'momentum_tf': MOMENTUM_TF,
                'entry_tf': ENTRY_TF,
                'ema_fast': EMA_FAST,
                'ema_slow': EMA_SLOW,
                'adx_threshold': ADX_THRESHOLD,
                'rsi_oversold': RSI_OVERSOLD,
                'rsi_overbought': RSI_OVERBOUGHT,
                'stop_loss': float(STOP_LOSS),
                'take_profit': float(TAKE_PROFIT)
            },
            'results': results
        }, f, indent=2, default=str)
    print(f"\nResults saved to: {output_file}")


if __name__ == "__main__":
    asyncio.run(main())
