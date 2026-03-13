"""Strategy Comparison Script

Compare backtest results for multiple strategies on identical historical data.
Generates HTML report with side-by-side metrics and equity curves.

Usage:
    start --script compare_strategies.py

Configure in the script:
    - strategies: List of controller config paths
    - days_back: Backtest period in days
    - output_dir: Where to save reports
"""

import asyncio
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Set

from controllers.portfolio_management.comparison_report import StrategyComparator, generate_comparison_report
from hummingbot.connector.connector_base import ConnectorBase
from hummingbot.strategy.script_strategy_base import ScriptStrategyBase


class CompareStrategiesScript(ScriptStrategyBase):
    """Script for comparing multiple strategies via backtesting.

    This script loads controller configurations, runs backtests on each
    with identical time ranges, and generates a comparison HTML report.
    """

    # ==== Configuration - modify these ====

    # List of controller config files (relative to controllers conf directory)
    # Example: ["directional_trading/regime_flex_v1_LINK.yml", "portfolio_management/grid_trading_v1_LINK.yml"]
    strategies: List[str] = [
        "directional_trading/regime_flex_v1_LINK.yml",
    ]

    # Backtest period (default: last 30 days)
    days_back: int = 30

    # Output directory for reports
    output_dir: str = "data/comparison_reports"

    # Trading settings
    connector_name: str = "binance_perpetual"
    trading_pair: str = "LINK-USDT"
    resolution: str = "1m"
    trade_cost: float = 0.0006  # 0.06% per trade

    # ==== End configuration ====

    # Required by ScriptStrategyBase
    markets: Dict[str, Set[str]] = {}

    def __init__(self, connectors: Dict[str, ConnectorBase]):
        """Initialize the comparison script.

        Args:
            connectors: Dictionary of connector names to connector instances
        """
        super().__init__(connectors)
        self._comparison_complete = False
        self._is_running = False

        # Set markets for connector initialization
        if self.connector_name and self.trading_pair:
            self.markets = {self.connector_name: {self.trading_pair}}

    def on_tick(self):
        """Run comparison once on first tick."""
        if self._comparison_complete or self._is_running:
            return

        self._is_running = True

        # Run comparison in background
        asyncio.create_task(self._run_comparison())

    async def _run_comparison(self):
        """Execute strategy comparison.

        Loads controller configs, runs backtests with identical time ranges,
        and generates comparison HTML report.
        """
        try:
            from hummingbot.strategy_v2.backtesting.backtesting_engine_base import BacktestingEngineBase

            # Calculate time range
            end_time = int(datetime.utcnow().timestamp() * 1000)
            start_time = int(
                (datetime.utcnow() - timedelta(days=self.days_back)).timestamp() * 1000
            )

            self.logger().info(
                f"Starting comparison for {len(self.strategies)} strategies..."
            )
            self.logger().info(
                f"Time range: {datetime.utcfromtimestamp(start_time / 1000)} to "
                f"{datetime.utcfromtimestamp(end_time / 1000)}"
            )

            # Load controller configs
            configs = []
            for strategy_path in self.strategies:
                self.logger().info(f"Loading config: {strategy_path}")
                try:
                    config = BacktestingEngineBase.get_controller_config_instance_from_yml(
                        strategy_path
                    )
                    configs.append(config)
                except Exception as e:
                    self.logger().error(f"Failed to load {strategy_path}: {e}")
                    continue

            if not configs:
                self.logger().error("No valid configs loaded. Aborting comparison.")
                self._comparison_complete = True
                return

            # Run comparison
            comparator = StrategyComparator(
                start=start_time,
                end=end_time,
                trade_cost=self.trade_cost,
                resolution=self.resolution
            )

            self.logger().info("Running backtests...")
            results = await comparator.compare(configs)

            # Generate report
            output_dir = Path(self.output_dir)
            output_dir.mkdir(parents=True, exist_ok=True)

            timestamp_str = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            output_path = output_dir / f"comparison_{timestamp_str}.html"

            generate_comparison_report(
                results,
                output_path,
                title=f"Strategy Comparison - {self.trading_pair}"
            )

            self.logger().info(f"Comparison complete! Report saved to: {output_path}")

            # Log summary
            self.logger().info("")
            self.logger().info("=== Summary ===")
            for result in results:
                self.logger().info(
                    f"  {result.strategy_name}: "
                    f"PnL={result.net_pnl_pct:.2%}, "
                    f"Sharpe={result.sharpe_ratio:.2f}, "
                    f"Win={result.win_rate:.1%}, "
                    f"Trades={result.total_trades}"
                )

            # Determine best strategy
            if results:
                best_pnl = max(results, key=lambda r: r.net_pnl_pct)
                best_sharpe = max(results, key=lambda r: r.sharpe_ratio)
                self.logger().info("")
                self.logger().info(f"Best PnL: {best_pnl.strategy_name} ({best_pnl.net_pnl_pct:.2%})")
                self.logger().info(f"Best Sharpe: {best_sharpe.strategy_name} ({best_sharpe.sharpe_ratio:.2f})")

        except Exception as e:
            self.logger().error(f"Comparison failed: {e}")
            import traceback
            self.logger().error(traceback.format_exc())

        finally:
            self._comparison_complete = True
            self._is_running = False

    def format_status(self) -> str:
        """Return current status for the Hummingbot status command."""
        lines = []

        lines.append("Strategy Comparison Script")
        lines.append("-" * 40)

        if self._is_running:
            lines.append("Status: Running comparison...")
        elif self._comparison_complete:
            lines.append("Status: Comparison complete")
            lines.append(f"Output: {self.output_dir}/")
        else:
            lines.append("Status: Waiting to start")

        lines.append("")
        lines.append("Configuration:")
        lines.append(f"  Strategies: {len(self.strategies)}")
        for s in self.strategies:
            lines.append(f"    - {s}")
        lines.append(f"  Period: {self.days_back} days")
        lines.append(f"  Resolution: {self.resolution}")
        lines.append(f"  Trade cost: {self.trade_cost:.4%}")

        return "\n".join(lines)
