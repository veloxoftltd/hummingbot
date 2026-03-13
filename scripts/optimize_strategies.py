"""
Walk-Forward Optimization Script

Runs parameter optimization with walk-forward validation to find robust
strategy parameters that generalize to unseen data.

Usage:
    start --script optimize_strategies.py

Configuration:
    Edit conf/optimization/example_optimization.yml or provide custom config.

Output:
    - HTML report: data/optimization/YYYY-MM-DD_{strategy}_{regime}.html
    - Best params: optimized_configs/{strategy}_{regime}.json
    - SQLite study: data/optimization/studies.db (resumable)
"""

import asyncio
import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import yaml

from hummingbot.connector.connector_base import ConnectorBase
from hummingbot.strategy.script_strategy_base import ScriptStrategyBase


class TqdmCallback:
    """Progress callback for Optuna optimization with tqdm progress bar."""

    def __init__(self, n_trials: int, regime: str):
        """
        Initialize the progress callback.

        Args:
            n_trials: Total number of trials.
            regime: Current regime being optimized.
        """
        from tqdm import tqdm
        self.pbar = tqdm(total=n_trials, desc=f"Optimizing ({regime})")
        self.best_wfe = 0.0
        self.best_oos_pf = 0.0

    def __call__(self, study, trial):
        """
        Called after each trial completion.

        Args:
            study: Optuna study object.
            trial: Completed trial.
        """
        # Update best values from trial user attrs
        wfe = trial.user_attrs.get("wfe", 0.0)
        if wfe > self.best_wfe:
            self.best_wfe = wfe
            # Get OOS PF from the trial value (score)
            if trial.value is not None and trial.value > 0:
                self.best_oos_pf = trial.value

        self.pbar.set_postfix({
            "best_wfe": f"{self.best_wfe:.2%}",
            "best_oos_pf": f"{self.best_oos_pf:.2f}"
        })
        self.pbar.update(1)

    def close(self):
        """Close the progress bar."""
        self.pbar.close()


class OptimizeStrategiesScript(ScriptStrategyBase):
    """
    Script for walk-forward optimization of trading strategies.

    This script loads an optimization config file, runs parameter optimization
    using Optuna TPE sampler, and saves results as JSON and optional HTML reports.
    """

    # ==== Configuration - modify these ====

    # Path to optimization config (relative to project root)
    config_path: str = "conf/optimization/example_optimization.yml"

    # ==== End configuration ====

    # Required by ScriptStrategyBase
    markets: Dict[str, Set[str]] = {}

    def __init__(self, connectors: Dict[str, ConnectorBase]):
        """
        Initialize the optimization script.

        Args:
            connectors: Dictionary of connector names to connector instances.
        """
        super().__init__(connectors)
        self._optimization_complete = False
        self._is_running = False
        self._config: Optional[Dict[str, Any]] = None

    def on_tick(self):
        """Run optimization once on first tick."""
        if self._optimization_complete or self._is_running:
            return

        self._is_running = True
        asyncio.create_task(self._run_optimization())

    def _load_config(self, path: str) -> Dict[str, Any]:
        """
        Load optimization config from YAML or JSON file.

        Args:
            path: Path to config file (relative or absolute).

        Returns:
            Parsed config dictionary.

        Raises:
            FileNotFoundError: If config file doesn't exist.
            ValueError: If file format not supported or invalid.
        """
        config_path = Path(path)
        if not config_path.exists():
            raise FileNotFoundError(f"Config file not found: {path}")

        if config_path.suffix in (".yml", ".yaml"):
            with open(config_path, "r") as f:
                return yaml.safe_load(f)
        elif config_path.suffix == ".json":
            with open(config_path, "r") as f:
                return json.load(f)
        else:
            raise ValueError(f"Unsupported config format: {config_path.suffix}")

    def _parse_param_ranges(
        self, param_ranges: Dict[str, List[float]]
    ) -> Dict[str, Tuple[float, float, float]]:
        """
        Convert param_ranges from list format to tuple format.

        Args:
            param_ranges: Dict of {param_name: [min, max, step]}.

        Returns:
            Dict of {param_name: (min, max, step)}.
        """
        result = {}
        for param_name, values in param_ranges.items():
            if len(values) != 3:
                raise ValueError(
                    f"param_ranges[{param_name}] must have 3 values [min, max, step], "
                    f"got {len(values)}"
                )
            result[param_name] = (float(values[0]), float(values[1]), float(values[2]))
        return result

    def _build_base_config(self, config: Dict[str, Any]):
        """
        Build a base controller config from optimization settings.

        Args:
            config: Optimization config dictionary.

        Returns:
            Controller config instance.
        """
        # Lazy import to avoid Cython dependencies
        from hummingbot.strategy_v2.backtesting.backtesting_engine_base import BacktestingEngineBase

        controller_type = config.get("controller_type", "directional_trading")
        controller_name = config.get("controller_name", "regime_flex_v1")

        # Try to load from conf/controllers path
        config_path = f"{controller_type}/{controller_name}.yml"

        try:
            return BacktestingEngineBase.get_controller_config_instance_from_yml(config_path)
        except Exception as e:
            self.logger().warning(f"Could not load config from {config_path}: {e}")
            # Fall back to creating a minimal config
            raise ValueError(
                f"Could not load controller config. Ensure {config_path} exists in conf/controllers/"
            )

    def _validate_param_names(
        self,
        base_config,
        param_ranges: Dict[str, Tuple[float, float, float]]
    ) -> None:
        """
        Validate that all parameter names exist in the base config.

        Args:
            base_config: Controller config instance.
            param_ranges: Parameter ranges to validate.

        Raises:
            ValueError: If any parameter name not found in config.
        """
        config_dict = base_config.model_dump()
        invalid_params = []

        for param_name in param_ranges.keys():
            if param_name not in config_dict:
                invalid_params.append(param_name)

        if invalid_params:
            available = list(config_dict.keys())
            raise ValueError(
                f"Invalid parameter names: {invalid_params}. "
                f"Available parameters: {available}"
            )

    def _save_best_params(
        self,
        result,
        output_dir: str,
        strategy_name: str,
        regime: str
    ) -> Path:
        """
        Save best parameters to JSON file.

        Args:
            result: OptimizationResult from optimizer.
            output_dir: Directory to save to.
            strategy_name: Name of the strategy.
            regime: Market regime.

        Returns:
            Path to saved JSON file.
        """
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        filename = f"{strategy_name}_{regime}.json"
        filepath = output_path / filename

        # Convert any Decimal values to float for JSON serialization
        serializable_params = {}
        for k, v in result.best_params.items():
            if isinstance(v, Decimal):
                serializable_params[k] = float(v)
            else:
                serializable_params[k] = v

        output_data = {
            "strategy_name": result.strategy_name,
            "regime": result.regime,
            "best_params": serializable_params,
            "best_wfe": result.best_wfe,
            "best_oos_pf": result.best_oos_pf,
            "total_trials": result.total_trials,
            "accepted_trials": result.accepted_trials,
            "timestamp": datetime.utcnow().isoformat(),
            "study_name": result.study_name,
        }

        with open(filepath, "w") as f:
            json.dump(output_data, f, indent=2)

        return filepath

    async def _run_optimization(self):
        """
        Execute the walk-forward optimization.

        Loads config, runs optimization for each regime, generates reports,
        and saves best parameters.
        """
        try:
            # Load config
            self.logger().info(f"Loading config from: {self.config_path}")
            self._config = self._load_config(self.config_path)

            # Parse settings
            n_trials = self._config.get("n_trials", 100)
            total_days = self._config.get("total_days", 90)
            regimes = self._config.get("regimes", ["trending", "ranging"])
            wfe_threshold = self._config.get("wfe_threshold", 0.5)
            min_trades = self._config.get("min_trades_per_window", 100)
            min_valid_windows = self._config.get("min_valid_windows", 3)
            storage_path = self._config.get("storage_path", "data/optimization/studies.db")
            report_dir = self._config.get("report_dir", "data/optimization")
            config_output_dir = self._config.get("config_output_dir", "optimized_configs")

            # Parse param ranges
            raw_param_ranges = self._config.get("param_ranges", {})
            param_ranges = self._parse_param_ranges(raw_param_ranges)

            self.logger().info(f"Optimizing parameters: {list(param_ranges.keys())}")
            self.logger().info(f"Trials per regime: {n_trials}")
            self.logger().info(f"Regimes: {regimes}")

            # Build base config
            base_config = self._build_base_config(self._config)

            # Validate param names
            self._validate_param_names(base_config, param_ranges)

            # Calculate data end time (now)
            data_end = int(datetime.utcnow().timestamp() * 1000)

            # Ensure storage directory exists
            storage_dir = Path(storage_path).parent
            storage_dir.mkdir(parents=True, exist_ok=True)

            # Lazy import optimizer
            from controllers.directional_trading.validation.optimizer import WalkForwardOptimizer

            # Create optimizer
            optimizer = WalkForwardOptimizer(
                storage_path=storage_path,
                n_trials=n_trials,
                wfe_threshold=wfe_threshold,
                min_trades=min_trades,
                min_valid_windows=min_valid_windows,
            )

            # Results storage
            all_results = []

            # Run optimization for each regime
            for regime in regimes:
                self.logger().info(f"\n{'=' * 50}")
                self.logger().info(f"Starting optimization for regime: {regime}")
                self.logger().info(f"{'=' * 50}")

                # Create progress callback
                progress = TqdmCallback(n_trials, regime)

                try:
                    # Run optimization
                    result = await optimizer.optimize(
                        base_config=base_config,
                        param_ranges=param_ranges,
                        regime=regime,
                        data_end=data_end,
                        total_days=total_days,
                    )

                    all_results.append(result)

                    # Log results
                    self.logger().info(f"\nRegime: {regime}")
                    self.logger().info(f"  Total trials: {result.total_trials}")
                    self.logger().info(f"  Accepted: {result.accepted_trials}")
                    self.logger().info(f"  Rejected: {result.rejected_trials}")

                    if result.accepted_trials > 0:
                        self.logger().info(f"  Best WFE: {result.best_wfe:.2%}")
                        self.logger().info(f"  Best OOS PF: {result.best_oos_pf:.2f}")
                        self.logger().info(f"  Best params: {result.best_params}")

                        # Save best params
                        json_path = self._save_best_params(
                            result,
                            config_output_dir,
                            result.strategy_name,
                            regime
                        )
                        self.logger().info(f"  Saved to: {json_path}")

                        # Try to generate HTML report (if optimization_report module exists)
                        try:
                            from controllers.portfolio_management.optimization_report import (
                                generate_optimization_report,
                            )

                            report_path = Path(report_dir)
                            report_path.mkdir(parents=True, exist_ok=True)

                            date_str = datetime.utcnow().strftime("%Y-%m-%d")
                            html_filename = f"{date_str}_{result.strategy_name}_{regime}.html"
                            html_path = report_path / html_filename

                            generate_optimization_report(
                                result,
                                html_path,
                                title=f"Walk-Forward Optimization: {result.strategy_name} ({regime})"
                            )
                            self.logger().info(f"  HTML report: {html_path}")

                        except ImportError:
                            self.logger().info("  HTML report: skipped (optimization_report not available)")

                    else:
                        self.logger().warning(f"  No accepted trials for {regime}")

                finally:
                    progress.close()

            # Summary
            self.logger().info(f"\n{'=' * 50}")
            self.logger().info("OPTIMIZATION COMPLETE")
            self.logger().info(f"{'=' * 50}")

            for result in all_results:
                status = "OK" if result.accepted_trials > 0 else "NO PARAMS"
                self.logger().info(
                    f"  {result.regime}: {status} "
                    f"(WFE={result.best_wfe:.2%}, OOS_PF={result.best_oos_pf:.2f})"
                )

        except Exception as e:
            self.logger().error(f"Optimization failed: {e}")
            import traceback
            self.logger().error(traceback.format_exc())

        finally:
            self._optimization_complete = True
            self._is_running = False

    def format_status(self) -> str:
        """Return current status for the Hummingbot status command."""
        lines = []
        lines.append("Walk-Forward Optimization Script")
        lines.append("-" * 40)

        if self._is_running:
            lines.append("Status: Running optimization...")
        elif self._optimization_complete:
            lines.append("Status: Optimization complete")
        else:
            lines.append("Status: Waiting to start")

        lines.append("")
        lines.append("Configuration:")
        lines.append(f"  Config file: {self.config_path}")

        if self._config:
            lines.append(f"  Controller: {self._config.get('controller_name', 'N/A')}")
            lines.append(f"  Regimes: {self._config.get('regimes', [])}")
            lines.append(f"  Trials: {self._config.get('n_trials', 100)}")
            lines.append(f"  WFE threshold: {self._config.get('wfe_threshold', 0.5):.0%}")

        return "\n".join(lines)
