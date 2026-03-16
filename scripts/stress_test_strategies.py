"""Stress test strategies with crash/volatility scenarios and Monte Carlo simulation.

Validates strategy robustness against extreme market conditions by:
- Simulating 30% crash scenarios
- Scaling volatility (2x or 0.5x)
- Running Monte Carlo trade shuffling
- Generating HTML reports with confidence bands

Usage:
    start --script stress_test_strategies.py

Configuration via script variables (edit before running):
- STRATEGY: "directional" | "grid" | "funding_rate"
- CRASH_TIMESTAMP: Unix timestamp (ms) for crash injection, or None to auto-select midpoint
- VOLATILITY_FACTOR: 2.0 for 2x, 0.5 for 0.5x
- MONTE_CARLO_ITERATIONS: 5000 (default)
- OUTPUT_DIR: Path for HTML reports (default: data/stress_tests/)
"""

import asyncio
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Optional, Set

import numpy as np

from controllers.directional_trading.validation.stress_tester import scale_volatility, simulate_crash
from hummingbot.connector.connector_base import ConnectorBase
from hummingbot.strategy.script_strategy_base import ScriptStrategyBase


class StressTestStrategies(ScriptStrategyBase):
    """Script for stress testing strategies via backtesting.

    Runs backtest under normal and stress conditions, then generates
    HTML report with Monte Carlo confidence bands.
    """

    # === Configuration ===

    # Strategy type: directional, grid, or funding_rate
    STRATEGY: str = "directional"

    # Controller config file (relative to controllers conf directory)
    CONTROLLER_CONFIG: str = "directional_trading/regime_flex_v1_LINK.yml"

    # Exchange and trading pair
    CONNECTOR: str = "binance_perpetual"
    TRADING_PAIR: str = "LINK-USDT"

    # Backtest parameters
    DAYS_BACK: int = 30
    RESOLUTION: str = "1m"
    TRADE_COST: float = 0.0006  # 0.06%

    # Crash scenario parameters
    CRASH_TIMESTAMP: Optional[int] = None  # Auto-select midpoint if None
    CRASH_MAGNITUDE: float = 0.30  # 30% crash

    # Volatility scaling
    VOLATILITY_FACTOR: float = 2.0  # 2x volatility

    # Monte Carlo parameters
    MONTE_CARLO_ITERATIONS: int = 5000

    # Output directory for HTML reports
    OUTPUT_DIR: str = "data/stress_tests"

    # === End Configuration ===

    # Required by ScriptStrategyBase
    markets: Dict[str, Set[str]] = {}

    def __init__(self, connectors: Dict[str, ConnectorBase]):
        """Initialize the stress test script.

        Args:
            connectors: Dictionary of connector names to connector instances
        """
        super().__init__(connectors)
        self._test_complete = False
        self._is_running = False

        # Set markets for connector initialization
        if self.CONNECTOR and self.TRADING_PAIR:
            self.markets = {self.CONNECTOR: {self.TRADING_PAIR}}

    def on_tick(self):
        """Run stress test once on first tick."""
        if self._test_complete or self._is_running:
            return

        self._is_running = True
        asyncio.create_task(self._run_stress_test())

    async def _run_stress_test(self):
        """Execute stress testing workflow.

        1. Load historical data (uses Phase 6 Parquet cache if available)
        2. Run baseline backtest
        3. Apply crash scenario, run backtest, compare
        4. Apply volatility scenario, run backtest, compare
        5. Extract trades, run Monte Carlo simulation
        6. Generate HTML report
        """
        try:
            # Lazy imports to avoid loading heavy modules at startup
            from controllers.directional_trading.validation.monte_carlo import MonteCarloSimulator
            from controllers.portfolio_management.stress_test_report import generate_stress_test_report
            from hummingbot.strategy_v2.backtesting.backtesting_engine_base import BacktestingEngineBase

            # Calculate time range
            end_time = int(datetime.utcnow().timestamp() * 1000)
            start_time = int(
                (datetime.utcnow() - timedelta(days=self.DAYS_BACK)).timestamp() * 1000
            )

            self.logger().info(
                f"Starting stress test for {self.STRATEGY} strategy..."
            )
            self.logger().info(
                f"Time range: {datetime.utcfromtimestamp(start_time / 1000)} to "
                f"{datetime.utcfromtimestamp(end_time / 1000)}"
            )

            # Load controller config
            self.logger().info(f"Loading config: {self.CONTROLLER_CONFIG}")
            try:
                config = BacktestingEngineBase.get_controller_config_instance_from_yml(
                    self.CONTROLLER_CONFIG
                )
            except Exception as e:
                self.logger().error(f"Failed to load config: {e}")
                self._test_complete = True
                return

            # Initialize backtesting engine
            engine = BacktestingEngineBase()

            # --- Step 1: Baseline Backtest ---
            self.logger().info("Running baseline backtest...")
            baseline_result = await engine.run_backtesting(
                controller_config=config,
                start=start_time,
                end=end_time,
                backtesting_resolution=self.RESOLUTION,
                trade_cost=self.TRADE_COST,
            )
            baseline_metrics = baseline_result.get("results", {})
            baseline_trades = self._extract_trades(baseline_result)

            self.logger().info(
                f"Baseline: PnL={baseline_metrics.get('net_pnl', 0):.2%}, "
                f"Sharpe={baseline_metrics.get('sharpe_ratio', 0):.2f}, "
                f"Trades={len(baseline_trades)}"
            )

            # --- Step 2: Crash Scenario ---
            self.logger().info("Running crash scenario (30% drop)...")
            crash_timestamp = self.CRASH_TIMESTAMP
            if crash_timestamp is None:
                crash_timestamp = (start_time + end_time) // 2  # Midpoint

            crash_result = await self._run_crash_backtest(
                engine, config, start_time, end_time, crash_timestamp
            )

            # --- Step 3: Volatility Scenario ---
            self.logger().info(f"Running volatility scenario ({self.VOLATILITY_FACTOR}x)...")
            volatility_result = await self._run_volatility_backtest(
                engine, config, start_time, end_time
            )

            # --- Step 4: Monte Carlo Simulation ---
            self.logger().info(f"Running Monte Carlo simulation ({self.MONTE_CARLO_ITERATIONS} iterations)...")

            if len(baseline_trades) > 0:
                simulator = MonteCarloSimulator()
                mc_result = simulator.run(
                    baseline_trades,
                    n_iterations=self.MONTE_CARLO_ITERATIONS,
                    seed=42,
                )

                self.logger().info(
                    f"Monte Carlo: Sharpe={mc_result.sharpe_median:.2f} "
                    f"[{mc_result.sharpe_p5:.2f} - {mc_result.sharpe_p95:.2f}], "
                    f"PF={mc_result.profit_factor_median:.2f}"
                )
            else:
                self.logger().warning("No trades found - skipping Monte Carlo simulation")
                mc_result = self._create_empty_mc_result()

            # --- Step 5: Generate Report ---
            self.logger().info("Generating HTML report...")

            output_dir = Path(self.OUTPUT_DIR)
            output_dir.mkdir(parents=True, exist_ok=True)

            timestamp_str = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            output_path = output_dir / f"stress_test_{self.STRATEGY}_{timestamp_str}.html"

            generate_stress_test_report(
                monte_carlo_result=mc_result,
                crash_results=crash_result,
                volatility_results=volatility_result,
                output_path=output_path,
                title=f"Stress Test Report - {self.STRATEGY.upper()} Strategy",
            )

            self.logger().info(f"Report saved to: {output_path}")

            # --- Summary ---
            self.logger().info("")
            self.logger().info("=== Stress Test Summary ===")
            self.logger().info(f"Baseline PnL: {baseline_metrics.get('net_pnl', 0):.2%}")
            if crash_result:
                self.logger().info(f"Crash PnL: {crash_result.get('net_pnl_pct', 0):.2%}")
            if volatility_result:
                self.logger().info(f"Volatility PnL: {volatility_result.get('net_pnl_pct', 0):.2%}")
            self.logger().info(f"Monte Carlo Sharpe (5th %ile): {mc_result.sharpe_p5:.2f}")
            self.logger().info(f"Report: {output_path}")

        except Exception as e:
            self.logger().error(f"Stress test failed: {e}")
            import traceback
            self.logger().error(traceback.format_exc())

        finally:
            self._test_complete = True
            self._is_running = False

    async def _run_crash_backtest(
        self,
        engine,
        config,
        start_time: int,
        end_time: int,
        crash_timestamp: int,
    ) -> Dict:
        """Run backtest with crash scenario applied.

        Loads candles, applies 30% crash transformation, then runs backtest.
        """
        try:
            # Create fresh engine for crash scenario (don't pollute baseline engine's cache)
            from hummingbot.strategy_v2.backtesting.backtesting_engine_base import BacktestingEngineBase
            crash_engine = BacktestingEngineBase()

            # Initialize data provider to load candles
            crash_engine.backtesting_data_provider.update_backtesting_time(start_time, end_time)
            await crash_engine.backtesting_data_provider.initialize_trading_rules(config.connector_name)

            # Load candles into data provider
            from hummingbot.data_feed.candles_feed.data_types import CandlesConfig
            candles_config = CandlesConfig(
                connector=config.connector_name,
                trading_pair=config.trading_pair,
                interval=self.RESOLUTION
            )
            await crash_engine.backtesting_data_provider.get_candles_feed(candles_config)

            # Get the candle key and transform
            candle_key = f"{config.connector_name}_{config.trading_pair}_{self.RESOLUTION}"
            original_candles = crash_engine.backtesting_data_provider.candles_feeds.get(candle_key)

            if original_candles is not None and not original_candles.empty:
                # Set index to timestamp for simulate_crash (expects timestamp index)
                candles_df = original_candles.copy()
                if 'timestamp' in candles_df.columns:
                    candles_df = candles_df.set_index('timestamp')

                # Apply crash transformation
                crashed_df = simulate_crash(
                    candles_df,
                    crash_timestamp=crash_timestamp,
                    crash_magnitude=self.CRASH_MAGNITUDE
                )

                # Reset index to match expected format
                crashed_df = crashed_df.reset_index()

                # Inject transformed candles back
                crash_engine.backtesting_data_provider.candles_feeds[candle_key] = crashed_df

            # Run backtest with transformed data
            result = await crash_engine.run_backtesting(
                controller_config=config,
                start=start_time,
                end=end_time,
                backtesting_resolution=self.RESOLUTION,
                trade_cost=self.TRADE_COST,
            )

            metrics = result.get("results", {})

            return {
                "strategy_name": self.STRATEGY,
                "scenario": f"crash_{int(self.CRASH_MAGNITUDE * 100)}pct",
                "net_pnl_pct": metrics.get("net_pnl", 0),
                "sharpe_ratio": metrics.get("sharpe_ratio", 0),
                "max_drawdown": metrics.get("max_drawdown_pct", 0),
                "profit_factor": metrics.get("profit_factor", 0),
                "total_trades": metrics.get("total_executors", 0),
                "win_rate": metrics.get("accuracy", 0),
            }
        except Exception as e:
            self.logger().warning(f"Crash backtest failed: {e}")
            import traceback
            self.logger().debug(traceback.format_exc())
            return {}

    async def _run_volatility_backtest(
        self,
        engine,
        config,
        start_time: int,
        end_time: int,
    ) -> Dict:
        """Run backtest with volatility scaling applied.

        Loads candles, applies volatility scaling, then runs backtest.
        """
        try:
            # Create fresh engine for volatility scenario
            from hummingbot.strategy_v2.backtesting.backtesting_engine_base import BacktestingEngineBase
            vol_engine = BacktestingEngineBase()

            # Initialize data provider to load candles
            vol_engine.backtesting_data_provider.update_backtesting_time(start_time, end_time)
            await vol_engine.backtesting_data_provider.initialize_trading_rules(config.connector_name)

            # Load candles into data provider
            from hummingbot.data_feed.candles_feed.data_types import CandlesConfig
            candles_config = CandlesConfig(
                connector=config.connector_name,
                trading_pair=config.trading_pair,
                interval=self.RESOLUTION
            )
            await vol_engine.backtesting_data_provider.get_candles_feed(candles_config)

            # Get the candle key and transform
            candle_key = f"{config.connector_name}_{config.trading_pair}_{self.RESOLUTION}"
            original_candles = vol_engine.backtesting_data_provider.candles_feeds.get(candle_key)

            if original_candles is not None and not original_candles.empty:
                # Set index to timestamp for scale_volatility (expects timestamp index)
                candles_df = original_candles.copy()
                if 'timestamp' in candles_df.columns:
                    candles_df = candles_df.set_index('timestamp')

                # Apply volatility scaling
                scaled_df = scale_volatility(
                    candles_df,
                    scale_factor=self.VOLATILITY_FACTOR
                )

                # Reset index to match expected format
                scaled_df = scaled_df.reset_index()

                # Inject transformed candles back
                vol_engine.backtesting_data_provider.candles_feeds[candle_key] = scaled_df

            # Run backtest with transformed data
            result = await vol_engine.run_backtesting(
                controller_config=config,
                start=start_time,
                end=end_time,
                backtesting_resolution=self.RESOLUTION,
                trade_cost=self.TRADE_COST,
            )

            metrics = result.get("results", {})

            return {
                "strategy_name": self.STRATEGY,
                "scenario": f"volatility_{self.VOLATILITY_FACTOR}x",
                "net_pnl_pct": metrics.get("net_pnl", 0),
                "sharpe_ratio": metrics.get("sharpe_ratio", 0),
                "max_drawdown": metrics.get("max_drawdown_pct", 0),
                "profit_factor": metrics.get("profit_factor", 0),
                "total_trades": metrics.get("total_executors", 0),
                "win_rate": metrics.get("accuracy", 0),
            }
        except Exception as e:
            self.logger().warning(f"Volatility backtest failed: {e}")
            import traceback
            self.logger().debug(traceback.format_exc())
            return {}

    def _extract_trades(self, backtest_result: Dict) -> np.ndarray:
        """Extract trade PnL array from backtest result.

        Args:
            backtest_result: Result from BacktestingEngineBase

        Returns:
            numpy array of trade PnL values
        """
        try:
            executors = backtest_result.get("executors", [])
            if not executors:
                return np.array([])

            # Extract PnL from each executor
            pnls = []
            for executor in executors:
                if hasattr(executor, "net_pnl_quote"):
                    pnls.append(executor.net_pnl_quote)
                elif isinstance(executor, dict):
                    pnls.append(executor.get("net_pnl_quote", 0))

            return np.array(pnls, dtype=np.float64)
        except Exception as e:
            self.logger().warning(f"Failed to extract trades: {e}")
            return np.array([])

    def _create_empty_mc_result(self):
        """Create empty MonteCarloResult for cases with no trades."""
        from controllers.directional_trading.validation.monte_carlo import MonteCarloResult

        empty = np.array([0.0])
        return MonteCarloResult(
            n_iterations=self.MONTE_CARLO_ITERATIONS,
            profit_factor_median=0.0,
            profit_factor_p5=0.0,
            profit_factor_p95=0.0,
            sharpe_median=0.0,
            sharpe_p5=0.0,
            sharpe_p95=0.0,
            max_drawdown_median=0.0,
            max_drawdown_p5=0.0,
            max_drawdown_p95=0.0,
            equity_curves_p5=empty,
            equity_curves_p50=empty,
            equity_curves_p95=empty,
        )

    def format_status(self) -> str:
        """Return current status for the Hummingbot status command."""
        lines = []

        lines.append("Stress Test Script")
        lines.append("-" * 40)

        if self._is_running:
            lines.append("Status: Running stress test...")
        elif self._test_complete:
            lines.append("Status: Test complete")
            lines.append(f"Output: {self.OUTPUT_DIR}/")
        else:
            lines.append("Status: Waiting to start")

        lines.append("")
        lines.append("Configuration:")
        lines.append(f"  Strategy: {self.STRATEGY}")
        lines.append(f"  Config: {self.CONTROLLER_CONFIG}")
        lines.append(f"  Period: {self.DAYS_BACK} days")
        lines.append(f"  Resolution: {self.RESOLUTION}")
        lines.append(f"  Crash: {self.CRASH_MAGNITUDE:.0%} drop")
        lines.append(f"  Volatility: {self.VOLATILITY_FACTOR}x")
        lines.append(f"  Monte Carlo: {self.MONTE_CARLO_ITERATIONS} iterations")

        return "\n".join(lines)
