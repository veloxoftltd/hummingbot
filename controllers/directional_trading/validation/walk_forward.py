"""
Walk-forward validation for strategy robustness testing (VAL-01, VAL-02).

Validates that strategy parameters perform consistently across unseen data
periods using rolling windows. This is VALIDATION, not optimization -
parameters are fixed, we're checking they're not overfit.

User decisions (LOCKED):
- 63 day train, 14 day validate, 13 day test (70/15/15 split)
- 7 day step advancement (~12 windows over 90 days)
- 15% max degradation tolerance
- Profitability floor: PF > 1.0 required
- Trade cost: 0.1% per SIG-03
"""
from dataclasses import dataclass
from typing import List

import pandas as pd


@dataclass
class WindowResult:
    """Result from a single walk-forward window."""

    window_num: int
    train_start: int  # Unix timestamp
    train_end: int
    test_start: int
    test_end: int
    in_sample_pf: float
    out_of_sample_pf: float
    degradation_pct: float
    passed: bool
    trade_count: int = 0  # Number of trades in OOS period (WFO-03)
    sharpe_ratio: float = 0.0  # Sharpe from OOS backtest (Phase 13 TF-02)


@dataclass
class WalkForwardResult:
    """Aggregated walk-forward validation result."""

    windows: List[WindowResult]
    median_in_sample_pf: float
    median_out_of_sample_pf: float
    median_degradation_pct: float
    pass_rate: float  # Fraction of windows that passed (0.0-1.0)
    overall_passed: bool
    median_sharpe_ratio: float = 0.0  # Median Sharpe across windows (Phase 13 TF-02)


class WalkForwardValidator:
    """Walk-forward optimization validator wrapping BacktestingEngineBase."""

    # Constants from user decisions (LOCKED)
    SECONDS_PER_DAY = 86400

    def __init__(
        self,
        train_days: int = 63,
        validate_days: int = 14,  # Combined with test for OOS period
        test_days: int = 13,
        step_days: int = 7,
        degradation_threshold: float = 0.15,
        min_profit_factor: float = 1.0,
        trade_cost: float = 0.001,  # 0.1% per SIG-03
    ):
        self.train_days = train_days
        self.validate_days = validate_days
        self.test_days = test_days
        self.step_days = step_days
        self.degradation_threshold = degradation_threshold
        self.min_profit_factor = min_profit_factor
        self.trade_cost = trade_cost
        self._engine = None

    @property
    def engine(self):
        """Lazy load BacktestingEngineBase to avoid circular imports."""
        if self._engine is None:
            from hummingbot.strategy_v2.backtesting.backtesting_engine_base import BacktestingEngineBase

            self._engine = BacktestingEngineBase()
        return self._engine

    def _generate_windows(self, data_start: int, data_end: int) -> List[tuple]:
        """Generate rolling window boundaries."""
        windows = []
        # OOS period = validate + test combined per research recommendation
        oos_days = self.validate_days + self.test_days
        window_size_days = self.train_days + oos_days

        current_start = data_start
        while current_start + (window_size_days * self.SECONDS_PER_DAY) <= data_end:
            train_start = current_start
            train_end = train_start + (self.train_days * self.SECONDS_PER_DAY)
            test_start = train_end
            test_end = test_start + (oos_days * self.SECONDS_PER_DAY)

            windows.append((train_start, train_end, test_start, test_end))
            current_start += self.step_days * self.SECONDS_PER_DAY

        return windows

    def _calculate_degradation(self, in_sample_pf: float, out_of_sample_pf: float) -> float:
        """Calculate performance degradation percentage."""
        if in_sample_pf <= 0:
            return 100.0  # 100% degradation if IS not profitable
        return ((in_sample_pf - out_of_sample_pf) / in_sample_pf) * 100

    def _check_pass(self, degradation_pct: float, oos_pf: float) -> bool:
        """Check if window passes validation criteria."""
        # Both conditions required per user decision
        return degradation_pct <= (self.degradation_threshold * 100) and oos_pf >= self.min_profit_factor

    async def validate(
        self,
        config,  # ControllerConfigBase
        data_end: int,  # Most recent timestamp
        total_days: int = 90,
    ) -> WalkForwardResult:
        """Run walk-forward validation across rolling windows."""
        data_start = data_end - (total_days * self.SECONDS_PER_DAY)
        window_bounds = self._generate_windows(data_start, data_end)

        windows = []
        for i, (train_start, train_end, test_start, test_end) in enumerate(window_bounds):
            # Run in-sample (train period)
            is_result = await self.engine.run_backtesting(
                controller_config=config,
                start=train_start,
                end=train_end,
                backtesting_resolution="1m",
                trade_cost=self.trade_cost,
            )
            is_pf = is_result["results"].get("profit_factor", 0.0)

            # Run out-of-sample (test period)
            oos_result = await self.engine.run_backtesting(
                controller_config=config,
                start=test_start,
                end=test_end,
                backtesting_resolution="1m",
                trade_cost=self.trade_cost,
            )
            oos_pf = oos_result["results"].get("profit_factor", 0.0)
            # Extract trade count from OOS result for WFO-03 filtering
            oos_trade_count = oos_result["results"].get("total_positions", 0)
            # Extract sharpe_ratio from OOS result (Phase 13 TF-02)
            oos_sharpe = oos_result["results"].get("sharpe_ratio", 0.0)

            # Calculate degradation
            degradation_pct = self._calculate_degradation(is_pf, oos_pf)

            # Check pass criteria
            passed = self._check_pass(degradation_pct, oos_pf)

            windows.append(
                WindowResult(
                    window_num=i,
                    train_start=train_start,
                    train_end=train_end,
                    test_start=test_start,
                    test_end=test_end,
                    in_sample_pf=is_pf,
                    out_of_sample_pf=oos_pf,
                    degradation_pct=degradation_pct,
                    passed=passed,
                    trade_count=oos_trade_count,
                    sharpe_ratio=oos_sharpe,
                )
            )

        # Aggregate results
        is_pfs = [w.in_sample_pf for w in windows]
        oos_pfs = [w.out_of_sample_pf for w in windows]
        degradations = [w.degradation_pct for w in windows]
        sharpes = [w.sharpe_ratio for w in windows]  # Phase 13 TF-02

        return WalkForwardResult(
            windows=windows,
            median_in_sample_pf=float(pd.Series(is_pfs).median()) if is_pfs else 0.0,
            median_out_of_sample_pf=float(pd.Series(oos_pfs).median()) if oos_pfs else 0.0,
            median_degradation_pct=float(pd.Series(degradations).median()) if degradations else 0.0,
            pass_rate=sum(1 for w in windows if w.passed) / len(windows) if windows else 0.0,
            overall_passed=all(w.passed for w in windows) if windows else False,
            median_sharpe_ratio=float(pd.Series(sharpes).median()) if sharpes else 0.0,  # Phase 13 TF-02
        )
