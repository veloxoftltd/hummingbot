#!/usr/bin/env python3
"""
Run timeframe optimization for all trading pairs (TF-01, TF-04).

Iterates over PAIRS, tests each against TIMEFRAMES (5m, 15m, 1h),
selects optimal timeframe per pair using walk-forward validation,
and outputs JSON report with full metrics.

Usage:
    python scripts/run_timeframe_optimization.py [--total-days 90] [--output-dir scripts/output]

Per user decisions (LOCKED):
- WFE >50% threshold for overfitting prevention
- Sharpe >1.0 minimum for selection
- BTC-USDT has extra PF >1.5 gate
- Minimum 3 pairs must pass to proceed
- Excluded pairs flagged for quarterly re-evaluation
"""
import argparse
import asyncio
import logging
import sys
import time
from decimal import Decimal
from pathlib import Path

from controllers.directional_trading.regime_flex_v1 import RegimeFlexV1ControllerConfig
from controllers.directional_trading.validation import (
    PAIRS,
    TIMEFRAMES,
    PairOptimizationResult,
    TimeframeOptimizer,
    update_config_with_results,
    write_optimization_report,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


async def run_optimization(
    total_days: int = 90,
    output_dir: Path = Path("scripts/output"),
) -> int:
    """Run timeframe optimization for all pairs.

    Args:
        total_days: Days of data for walk-forward validation.
        output_dir: Directory for JSON report output.

    Returns:
        Exit code: 0 if >= 3 pairs pass, 1 otherwise.
    """
    logger.info(f"Starting timeframe optimization for {len(PAIRS)} pairs")
    logger.info(f"Timeframes to test: {TIMEFRAMES}")
    logger.info(f"Total days for validation: {total_days}")

    # Create base config (will be modified per pair/timeframe)
    base_config = RegimeFlexV1ControllerConfig(
        connector_name="binance_perpetual",
        trading_pair="LINK-USDT",  # Placeholder, will be overridden
        total_amount_quote=Decimal("500"),  # $500 per-symbol limit per user decision
    )

    # Get current timestamp as data_end (most recent data)
    data_end = int(time.time())

    # Create optimizer
    optimizer = TimeframeOptimizer(
        min_sharpe=1.0,
        wfe_threshold=0.5,
        btc_min_pf=1.5,
    )

    # Run optimization for each pair
    results = []
    for pair in PAIRS:
        logger.info(f"Optimizing {pair}...")
        try:
            result = await optimizer.optimize_pair(
                base_config=base_config,
                pair=pair,
                data_end=data_end,
                total_days=total_days,
            )
            results.append(result)

            if result.included_in_config:
                logger.info(f"  {pair}: optimal={result.optimal_interval}")
            else:
                logger.warning(f"  {pair}: EXCLUDED (all timeframes failed)")

        except Exception as e:
            logger.error(f"  {pair}: ERROR - {e}")
            # Create failed result for this pair
            results.append(PairOptimizationResult(
                pair=pair,
                optimal_interval=None,
                all_results=[],
                included_in_config=False,
            ))

    # Write JSON report
    report_path = write_optimization_report(results, output_dir=output_dir)
    logger.info(f"Report written to: {report_path}")

    # Check minimum pairs gate
    passing_count = sum(1 for r in results if r.included_in_config)
    logger.info(f"Results: {passing_count}/{len(PAIRS)} pairs passed")

    if passing_count < 3:
        logger.error("GATE FAILED: Less than 3 pairs passed validation")
        logger.error("Investigate why before proceeding to Phase 14")
        return 1

    # Update config with results
    updated_config = update_config_with_results(base_config, results)
    logger.info(f"Config updated with per_pair_intervals: {updated_config.per_pair_intervals}")

    # Log excluded pairs for quarterly re-evaluation
    excluded = [r.pair for r in results if not r.included_in_config]
    if excluded:
        logger.warning(f"Excluded pairs (flag for quarterly re-evaluation): {excluded}")

    logger.info("Optimization complete")
    return 0


def main():
    parser = argparse.ArgumentParser(
        description="Run per-pair timeframe optimization"
    )
    parser.add_argument(
        "--total-days",
        type=int,
        default=90,
        help="Days of data for walk-forward validation (default: 90)"
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("scripts/output"),
        help="Directory for JSON report output (default: scripts/output)"
    )

    args = parser.parse_args()

    exit_code = asyncio.run(run_optimization(
        total_days=args.total_days,
        output_dir=args.output_dir,
    ))
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
