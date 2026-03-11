"""
Validation script for RegimeFlexV1 controller.

Runs walk-forward optimization and parameter sensitivity analysis
to validate the strategy is robust (not overfit) before deployment.

Per user decisions (Phase 3):
- 90 days of data, 70/15/15 split, 7-day rolling advancement
- 15% max degradation, PF > 1.0 required
- 5 grid values per parameter, 3+ adjacent profitable = robust

Usage:
    python scripts/validate_regime_flex_v1.py
    python scripts/validate_regime_flex_v1.py --dry-run
    python scripts/validate_regime_flex_v1.py --pair ETH-USDT
"""
import asyncio
import argparse
import time
from decimal import Decimal
from datetime import datetime

# Import validation modules
try:
    from controllers.directional_trading.validation import (
        WalkForwardValidator,
        ParameterSensitivityAnalyzer,
        ValidationReportGenerator,
    )
    from controllers.directional_trading.regime_flex_v1 import (
        RegimeFlexV1ControllerConfig,
    )
except ImportError:
    import sys
    sys.path.insert(0, '.')
    from controllers.directional_trading.validation import (
        WalkForwardValidator,
        ParameterSensitivityAnalyzer,
        ValidationReportGenerator,
    )
    from controllers.directional_trading.regime_flex_v1 import (
        RegimeFlexV1ControllerConfig,
    )


# Configuration matching existing backtest_regime_flex_v1.py
EXCHANGE = "binance_perpetual"
DEFAULT_PAIR = "ETH-USDT"
TOTAL_AMOUNT = Decimal("1000")
LEVERAGE = 10
TOTAL_DAYS = 90  # Per user decision


def create_config(trading_pair: str) -> RegimeFlexV1ControllerConfig:
    """Create controller config with current parameters."""
    return RegimeFlexV1ControllerConfig(
        controller_name="regime_flex_v1",
        controller_type="directional_trading",
        connector_name=EXCHANGE,
        trading_pair=trading_pair,
        total_amount_quote=TOTAL_AMOUNT,
        leverage=LEVERAGE,
        # Entry timeframe: 5m per user decision
        interval="5m",
        # Multi-timeframe
        trend_interval="1h",
        direction_interval="4h",
        # ADX regime detection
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
        stop_loss=Decimal("0.02"),
        take_profit=Decimal("0.04"),
        time_limit=3600 * 4,
    )


async def run_validation(trading_pair: str, dry_run: bool = False) -> bool:
    """Run complete validation pipeline."""
    print("=" * 60)
    print("RegimeFlexV1 Validation Framework")
    print("=" * 60)
    print(f"\nTrading Pair: {trading_pair}")
    print(f"Data Period: {TOTAL_DAYS} days")
    print(f"Dry Run: {dry_run}")

    if dry_run:
        print("\n[DRY RUN] Validation would run with above config")
        print("[DRY RUN] Walk-forward: ~5 windows (90 days, 7-day step)")
        print("[DRY RUN] Sensitivity: 5 parameters x 5 values = 25 backtests")
        return True

    config = create_config(trading_pair)
    data_end = int(time.time())
    data_start = data_end - (TOTAL_DAYS * 86400)

    # Phase 1: Walk-forward validation
    print("\n" + "=" * 60)
    print("Phase 1: Walk-Forward Validation (VAL-01, VAL-02)")
    print("=" * 60)

    validator = WalkForwardValidator()
    print(f"\nRunning walk-forward with {TOTAL_DAYS} days of data...")
    start_time = datetime.now()

    try:
        wf_result = await validator.validate(config, data_end, TOTAL_DAYS)
    except Exception as e:
        print(f"\nERROR: Walk-forward failed: {e}")
        return False

    duration = (datetime.now() - start_time).total_seconds()
    print(f"Completed in {duration:.1f}s")

    print(f"\nResults:")
    print(f"  Windows: {len(wf_result.windows)}")
    print(f"  Median IS PF: {wf_result.median_in_sample_pf:.2f}")
    print(f"  Median OOS PF: {wf_result.median_out_of_sample_pf:.2f}")
    print(f"  Median Degradation: {wf_result.median_degradation_pct:.1f}%")
    print(f"  Pass Rate: {wf_result.pass_rate * 100:.0f}%")
    print(f"  Overall: {'PASS' if wf_result.overall_passed else 'FAIL'}")

    # Phase 2: Sensitivity analysis
    print("\n" + "=" * 60)
    print("Phase 2: Parameter Sensitivity (VAL-03)")
    print("=" * 60)

    analyzer = ParameterSensitivityAnalyzer()
    print(f"\nAnalyzing {len(analyzer.PARAMETER_GRIDS)} parameters...")
    start_time = datetime.now()

    try:
        sensitivity_results = await analyzer.analyze_all(config, data_start, data_end)
    except Exception as e:
        print(f"\nERROR: Sensitivity analysis failed: {e}")
        return False

    duration = (datetime.now() - start_time).total_seconds()
    print(f"Completed in {duration:.1f}s")

    print(f"\nResults:")
    for result in sensitivity_results:
        status = "ROBUST" if result.robust else "NOT ROBUST"
        print(f"  {result.parameter_name}: {result.adjacent_profitable} adjacent ({status})")

    all_robust = all(r.robust for r in sensitivity_results)
    print(f"  Overall: {'PASS' if all_robust else 'FAIL'}")

    # Generate report
    print("\n" + "=" * 60)
    print("Generating Report")
    print("=" * 60)

    generator = ValidationReportGenerator()
    report_path = generator.save_report(wf_result, sensitivity_results, trading_pair)
    print(f"\nReport saved to: {report_path}")

    # Final verdict
    overall_passed = wf_result.overall_passed and all_robust

    print("\n" + "=" * 60)
    print("VALIDATION COMPLETE")
    print("=" * 60)

    if overall_passed:
        print("\n  STATUS: PASSED - Ready for Phase 4 (testnet deployment)")
    else:
        print("\n  STATUS: FAILED - Review report and address issues")
        print("  See recommendations in validation report")

    return overall_passed


def main():
    """Entry point for script."""
    parser = argparse.ArgumentParser(description="Validate RegimeFlexV1 controller")
    parser.add_argument(
        "--pair",
        type=str,
        default=DEFAULT_PAIR,
        help=f"Trading pair to validate (default: {DEFAULT_PAIR})"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print configuration without running validation"
    )
    args = parser.parse_args()

    result = asyncio.run(run_validation(args.pair, args.dry_run))
    return 0 if result else 1


if __name__ == "__main__":
    exit(main())
