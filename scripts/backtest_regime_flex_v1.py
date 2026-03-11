"""
Backtest script for enhanced RegimeFlexV1 controller.

Validates:
- Signal generation (fixes zero-trade problem)
- Win rate >50% per SIG-01
- Profitability after 0.1% transaction costs per SIG-03

Usage:
    python scripts/backtest_regime_flex_v1.py

Or via Hummingbot:
    start --script backtest_regime_flex_v1.py
"""
import asyncio
import time
from decimal import Decimal
from datetime import datetime

from hummingbot.strategy_v2.backtesting.backtesting_engine_base import BacktestingEngineBase

# Import controller - use path that works both standalone and via Hummingbot
try:
    from controllers.directional_trading.regime_flex_v1 import (
        RegimeFlexV1Controller,
        RegimeFlexV1ControllerConfig
    )
except ImportError:
    import sys
    sys.path.insert(0, '.')
    from controllers.directional_trading.regime_flex_v1 import (
        RegimeFlexV1Controller,
        RegimeFlexV1ControllerConfig
    )


# Backtest configuration
EXCHANGE = "binance_perpetual"
TRADING_PAIR = "ETH-USDT"
TOTAL_AMOUNT = Decimal("1000")  # $1000 per trade
LEVERAGE = 10

# Time period: Last 30 days
DAYS_BACK = 30
END_TIME = int(time.time())
START_TIME = END_TIME - (DAYS_BACK * 24 * 60 * 60)

# Transaction cost per SIG-03: 0.1% minimum
TRADE_COST = 0.001  # 0.1%

# Target metrics per requirements
TARGET_WIN_RATE = 0.50  # 50% minimum
TARGET_PROFIT_FACTOR = 1.0  # Must be profitable


async def run_backtest():
    """Run backtest and print results."""
    print("=" * 60)
    print("RegimeFlexV1 Enhanced Backtest Validation")
    print("=" * 60)

    # Create controller config with enhanced parameters
    config = RegimeFlexV1ControllerConfig(
        controller_name="regime_flex_v1",
        controller_type="directional_trading",
        connector_name=EXCHANGE,
        trading_pair=TRADING_PAIR,
        total_amount_quote=TOTAL_AMOUNT,
        leverage=LEVERAGE,

        # Entry timeframe: 5m per user decision
        interval="5m",

        # Multi-timeframe per user decision
        trend_interval="1h",
        direction_interval="4h",

        # ADX regime detection (keep existing threshold)
        adx_length=14,
        adx_trend_threshold=25.0,
        adx_range_threshold=20.0,

        # Confluence parameters
        rsi_length=14,
        rsi_pullback_threshold=45.0,

        # MTF position multipliers
        mtf_full_multiplier=1.0,
        mtf_one_disagree=0.5,
        mtf_two_disagree=0.25,

        # Triple barrier exit
        stop_loss=Decimal("0.02"),      # 2% stop loss
        take_profit=Decimal("0.04"),    # 4% take profit (2:1 ratio)
        time_limit=3600 * 4,            # 4 hour time limit
    )

    print(f"\nConfiguration:")
    print(f"  Exchange: {EXCHANGE}")
    print(f"  Trading Pair: {TRADING_PAIR}")
    print(f"  Period: {DAYS_BACK} days")
    print(f"  Entry TF: {config.interval}")
    print(f"  Trend TF: {config.trend_interval}")
    print(f"  Direction TF: {config.direction_interval}")
    print(f"  Trade Cost: {TRADE_COST * 100:.2f}%")

    # Run backtest
    engine = BacktestingEngineBase()

    print(f"\nRunning backtest...")
    start = datetime.now()

    try:
        results = await engine.run_backtesting(
            controller_config=config,
            start=START_TIME,
            end=END_TIME,
            backtesting_resolution="1m",
            trade_cost=TRADE_COST
        )
    except Exception as e:
        print(f"\nERROR: Backtest failed: {e}")
        return None

    duration = datetime.now() - start
    print(f"Completed in {duration.total_seconds():.1f}s")

    # Extract metrics
    metrics = results["results"]
    executors = results["executors"]

    total_trades = metrics.get("total_long", 0) + metrics.get("total_short", 0)
    win_rate = metrics.get("accuracy", 0)
    profit_factor = metrics.get("profit_factor", 0)
    net_pnl = metrics.get("net_pnl_quote", 0)
    max_dd = metrics.get("max_drawdown_pct", 0)
    sharpe = metrics.get("sharpe_ratio", 0)

    # Print results
    print("\n" + "=" * 60)
    print("BACKTEST RESULTS")
    print("=" * 60)

    print(f"\nTrade Statistics:")
    print(f"  Total Trades: {total_trades}")
    print(f"  Long Trades: {metrics.get('total_long', 0)}")
    print(f"  Short Trades: {metrics.get('total_short', 0)}")
    print(f"  Trades per Week: {total_trades / (DAYS_BACK / 7):.1f}")

    print(f"\nPerformance:")
    print(f"  Win Rate: {win_rate * 100:.1f}%")
    print(f"  Profit Factor: {profit_factor:.2f}")
    print(f"  Net PnL: ${net_pnl:.2f}")
    print(f"  Max Drawdown: {max_dd:.1f}%")
    print(f"  Sharpe Ratio: {sharpe:.2f}")

    # Validation checks
    print("\n" + "=" * 60)
    print("VALIDATION CHECKS")
    print("=" * 60)

    checks_passed = 0
    total_checks = 4

    # Check 1: Trades generated (fixes zero-trade problem)
    if total_trades > 0:
        print(f"  [PASS] Trades generated: {total_trades} (was 0 before)")
        checks_passed += 1
    else:
        print(f"  [FAIL] No trades generated - zero-trade problem persists")

    # Check 2: Win rate > 50%
    if win_rate >= TARGET_WIN_RATE:
        print(f"  [PASS] Win rate: {win_rate * 100:.1f}% >= {TARGET_WIN_RATE * 100}%")
        checks_passed += 1
    else:
        print(f"  [FAIL] Win rate: {win_rate * 100:.1f}% < {TARGET_WIN_RATE * 100}%")

    # Check 3: Profitable after costs
    if net_pnl > 0:
        print(f"  [PASS] Profitable after costs: ${net_pnl:.2f}")
        checks_passed += 1
    else:
        print(f"  [FAIL] Not profitable: ${net_pnl:.2f}")

    # Check 4: Profit factor > 1.0
    if profit_factor >= TARGET_PROFIT_FACTOR:
        print(f"  [PASS] Profit factor: {profit_factor:.2f} >= {TARGET_PROFIT_FACTOR}")
        checks_passed += 1
    else:
        print(f"  [FAIL] Profit factor: {profit_factor:.2f} < {TARGET_PROFIT_FACTOR}")

    print(f"\n  Summary: {checks_passed}/{total_checks} checks passed")

    if checks_passed == total_checks:
        print("\n  STATUS: ALL VALIDATIONS PASSED")
    else:
        print("\n  STATUS: SOME VALIDATIONS FAILED - Review results")

    return results


def main():
    """Entry point for script."""
    results = asyncio.run(run_backtest())
    return results


if __name__ == "__main__":
    main()
