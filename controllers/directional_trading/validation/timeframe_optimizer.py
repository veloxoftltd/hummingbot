"""
Per-pair timeframe optimization using walk-forward validation (TF-01, TF-02, TF-03).

Iterates over candidate timeframes (5m, 15m, 1h) for each trading pair,
runs WalkForwardValidator on each combination, and selects the timeframe
with the highest Sharpe ratio among those passing WFE >50% and Sharpe >1.0.

User decisions (LOCKED):
- Pick highest Sharpe among WFE >50% candidates
- Sharpe >1.0 required for viability
- BTC-USDT requires additional PF >1.5 gate
- Exclude pairs that fail all timeframes (no fallback to default)
"""
import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from .walk_forward import WalkForwardResult, WalkForwardValidator

# Candidate timeframes to test
TIMEFRAMES = ["5m", "15m", "1h"]

# Trading pairs to optimize
PAIRS = ["LINK-USDT", "ADA-USDT", "DOT-USDT", "XRP-USDT", "DOGE-USDT", "BTC-USDT"]


@dataclass
class TimeframeResult:
    """Result for a single (pair, timeframe) combination."""

    pair: str
    interval: str
    sharpe_ratio: float
    wfe: float
    profit_factor: float
    max_drawdown_pct: float
    trade_count: int
    passed: bool  # WFE >50% and Sharpe >1.0


@dataclass
class PairOptimizationResult:
    """Aggregated result for one pair across all timeframes."""

    pair: str
    optimal_interval: Optional[str]  # None if all timeframes failed
    all_results: List[TimeframeResult]
    included_in_config: bool  # True if pair passes validation


class TimeframeOptimizer:
    """Iterate timeframes per pair, select best by Sharpe ratio.

    Uses WalkForwardValidator to run validation for each (pair, timeframe)
    combination. Selects the timeframe with highest Sharpe ratio among
    those passing WFE >50% and Sharpe >1.0 thresholds.

    BTC-USDT has an additional PF >1.5 gate per user decision (TF-03).
    """

    def __init__(
        self,
        validator: Optional[WalkForwardValidator] = None,
        min_sharpe: float = 1.0,
        wfe_threshold: float = 0.5,
        btc_min_pf: float = 1.5,  # Extra gate for BTC per TF-03
    ):
        """Initialize optimizer.

        Args:
            validator: WalkForwardValidator instance (lazy-loaded if None)
            min_sharpe: Minimum Sharpe ratio to consider timeframe viable
            wfe_threshold: Minimum WFE (OOS_PF/IS_PF) to pass validation
            btc_min_pf: Additional profit factor gate for BTC-USDT
        """
        self._validator = validator
        self.min_sharpe = min_sharpe
        self.wfe_threshold = wfe_threshold
        self.btc_min_pf = btc_min_pf

    @property
    def validator(self) -> WalkForwardValidator:
        """Lazy load WalkForwardValidator."""
        if self._validator is None:
            self._validator = WalkForwardValidator()
        return self._validator

    def _create_config_with_interval(self, base_config, pair: str, interval: str):
        """Create config variant with specific interval and pair.

        Args:
            base_config: Base controller configuration to clone
            pair: Trading pair symbol (e.g., "LINK-USDT")
            interval: Timeframe interval (e.g., "5m", "15m", "1h")

        Returns:
            New config instance with updated interval and pair
        """
        config_dict = base_config.model_dump()
        config_dict["interval"] = interval
        config_dict["trading_pair"] = pair
        config_dict["candles_trading_pair"] = pair
        return type(base_config)(**config_dict)

    def _extract_metrics(self, pair: str, interval: str, wf_result: WalkForwardResult) -> TimeframeResult:
        """Extract metrics from WalkForwardResult.

        CRITICAL: Uses wf_result.median_sharpe_ratio for Sharpe, NOT profit_factor.
        This is the actual Sharpe ratio from backtest results, computed as median
        across all walk-forward windows.

        Args:
            pair: Trading pair symbol
            interval: Timeframe interval
            wf_result: Walk-forward validation result

        Returns:
            TimeframeResult with extracted metrics
        """
        # Calculate WFE = median_oos_pf / median_is_pf
        wfe = 0.0
        if wf_result.median_in_sample_pf > 0:
            wfe = wf_result.median_out_of_sample_pf / wf_result.median_in_sample_pf

        # Get sharpe_ratio from WalkForwardResult.median_sharpe_ratio
        # This is the median Sharpe across all OOS windows, extracted from backtest engine
        sharpe = wf_result.median_sharpe_ratio

        # Calculate trade count from all windows
        trade_count = sum(w.trade_count for w in wf_result.windows)

        # Check pass criteria: WFE >50%, Sharpe >1.0
        passed = wfe >= self.wfe_threshold and sharpe >= self.min_sharpe

        return TimeframeResult(
            pair=pair,
            interval=interval,
            sharpe_ratio=sharpe,
            wfe=wfe,
            profit_factor=wf_result.median_out_of_sample_pf,
            max_drawdown_pct=wf_result.median_degradation_pct,
            trade_count=trade_count,
            passed=passed,
        )

    async def optimize_pair(
        self,
        base_config,
        pair: str,
        data_end: int,
        total_days: int = 90,
    ) -> PairOptimizationResult:
        """Run validation for all timeframes on one pair.

        Iterates through TIMEFRAMES (5m, 15m, 1h), runs walk-forward validation
        on each, and selects the timeframe with highest Sharpe among passing.

        BTC-USDT has an additional PF >1.5 gate (TF-03).

        Args:
            base_config: Base controller configuration
            pair: Trading pair to optimize
            data_end: End timestamp for validation data
            total_days: Total days of data to use (default 90)

        Returns:
            PairOptimizationResult with optimal interval and all results
        """
        results = []

        for interval in TIMEFRAMES:
            config = self._create_config_with_interval(base_config, pair, interval)
            wf_result = await self.validator.validate(
                config=config,
                data_end=data_end,
                total_days=total_days,
            )
            tf_result = self._extract_metrics(pair, interval, wf_result)
            results.append(tf_result)

        # Select best timeframe: highest Sharpe among passing
        passing = [r for r in results if r.passed]

        # BTC-USDT has extra PF gate (TF-03)
        if pair == "BTC-USDT":
            passing = [r for r in passing if r.profit_factor >= self.btc_min_pf]

        if not passing:
            return PairOptimizationResult(
                pair=pair,
                optimal_interval=None,
                all_results=results,
                included_in_config=False,
            )

        best = max(passing, key=lambda r: r.sharpe_ratio)
        return PairOptimizationResult(
            pair=pair,
            optimal_interval=best.interval,
            all_results=results,
            included_in_config=True,
        )

    async def optimize_all_pairs(
        self,
        base_config,
        data_end: int,
        total_days: int = 90,
        pairs: Optional[List[str]] = None,
    ) -> List[PairOptimizationResult]:
        """Run optimization for all trading pairs.

        Args:
            base_config: Base controller configuration
            data_end: End timestamp for validation data
            total_days: Total days of data to use (default 90)
            pairs: Override list of pairs (defaults to PAIRS constant)

        Returns:
            List of PairOptimizationResult for each pair
        """
        target_pairs = pairs if pairs is not None else PAIRS
        results = []

        for pair in target_pairs:
            result = await self.optimize_pair(
                base_config=base_config,
                pair=pair,
                data_end=data_end,
                total_days=total_days,
            )
            results.append(result)

        return results


def write_optimization_report(
    results: List[PairOptimizationResult],
    output_dir: Path = Path("scripts/output"),
) -> Path:
    """Write JSON report with all optimization results.

    Creates a comprehensive report with:
    - Summary: total pairs, passing pairs, excluded pairs
    - Per-pair results: optimal interval, all timeframe comparisons

    Args:
        results: List of PairOptimizationResult from optimization.
        output_dir: Directory for output file (default: scripts/output/).

    Returns:
        Path to the written JSON file.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    excluded_pairs = [r.pair for r in results if not r.included_in_config]

    report = {
        "generated_at": datetime.utcnow().isoformat(),
        "summary": {
            "total_pairs": len(results),
            "passing_pairs": sum(1 for r in results if r.included_in_config),
            "excluded_pairs": excluded_pairs,
            "minimum_required": 3,  # Per user decision
            "gate_passed": sum(1 for r in results if r.included_in_config) >= 3,
        },
        "results": [
            {
                "pair": r.pair,
                "optimal_interval": r.optimal_interval,
                "included_in_config": r.included_in_config,
                "timeframe_comparison": [
                    {
                        "interval": tf.interval,
                        "sharpe_ratio": round(tf.sharpe_ratio, 4),
                        "wfe": round(tf.wfe, 4),
                        "profit_factor": round(tf.profit_factor, 4),
                        "max_drawdown_pct": round(tf.max_drawdown_pct, 2),
                        "trade_count": tf.trade_count,
                        "passed": tf.passed,
                    }
                    for tf in r.all_results
                ]
            }
            for r in results
        ],
    }

    filename = f"timeframe_optimization_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
    output_path = output_dir / filename
    output_path.write_text(json.dumps(report, indent=2))

    return output_path


def update_config_with_results(
    config,  # RegimeFlexV1ControllerConfig
    results: List[PairOptimizationResult],
):
    """Update config with per-pair optimal intervals.

    Creates new config instance with per_pair_intervals populated
    from optimization results. Only includes pairs that passed validation.

    Args:
        config: Base RegimeFlexV1ControllerConfig.
        results: List of PairOptimizationResult from optimization.

    Returns:
        New config instance with updated per_pair_intervals.
    """
    per_pair = {
        r.pair: r.optimal_interval
        for r in results
        if r.included_in_config and r.optimal_interval is not None
    }

    config_dict = config.model_dump()
    config_dict["per_pair_intervals"] = per_pair

    return type(config)(**config_dict)
