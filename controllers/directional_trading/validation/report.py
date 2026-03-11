"""
Validation report generator for RegimeFlexV1 (VAL-01, VAL-02, VAL-03).

Generates markdown reports with:
- Pass/fail summary at top
- Walk-forward results table
- Sensitivity heatmaps (text-based)
- Recommendations section

Per user decision, report goes to .planning/phases/03-*/03-VALIDATION-REPORT.md
"""
from datetime import datetime
from typing import List
import os

from .walk_forward import WalkForwardResult, WindowResult
from .sensitivity import SensitivityResult


class ValidationReportGenerator:
    """Generate markdown validation reports."""

    def __init__(self, output_dir: str = ".planning/phases/03-validation-framework"):
        self.output_dir = output_dir

    def _timestamp_to_date(self, ts: int) -> str:
        """Convert Unix timestamp to date string."""
        return datetime.fromtimestamp(ts).strftime("%Y-%m-%d")

    def _generate_summary(
        self,
        wf_result: WalkForwardResult,
        sensitivity_results: List[SensitivityResult],
    ) -> List[str]:
        """Generate pass/fail summary section."""
        wf_passed = wf_result.overall_passed
        sens_passed = all(s.robust for s in sensitivity_results)
        overall = wf_passed and sens_passed

        status = "PASS" if overall else "FAIL"
        lines = [
            "## Summary",
            "",
            f"**Overall Status: {status}**",
            "",
            f"| Check | Status | Details |",
            f"|-------|--------|---------|",
            f"| Walk-Forward | {'PASS' if wf_passed else 'FAIL'} | {wf_result.pass_rate * 100:.0f}% windows passed |",
            f"| Sensitivity | {'PASS' if sens_passed else 'FAIL'} | {sum(1 for s in sensitivity_results if s.robust)}/{len(sensitivity_results)} params robust |",
            "",
        ]
        return lines

    def _generate_wf_table(self, wf_result: WalkForwardResult) -> List[str]:
        """Generate walk-forward results table."""
        lines = [
            "## Walk-Forward Results (VAL-01, VAL-02)",
            "",
            "| Window | Train Period | Test Period | IS PF | OOS PF | Degradation | Status |",
            "|--------|--------------|-------------|-------|--------|-------------|--------|",
        ]

        for w in wf_result.windows:
            train = f"{self._timestamp_to_date(w.train_start)} to {self._timestamp_to_date(w.train_end)}"
            test = f"{self._timestamp_to_date(w.test_start)} to {self._timestamp_to_date(w.test_end)}"
            status = "PASS" if w.passed else "FAIL"
            lines.append(
                f"| {w.window_num} | {train} | {test} | {w.in_sample_pf:.2f} | "
                f"{w.out_of_sample_pf:.2f} | {w.degradation_pct:.1f}% | {status} |"
            )

        lines.extend([
            "",
            f"**Median In-Sample PF:** {wf_result.median_in_sample_pf:.2f}",
            f"**Median Out-of-Sample PF:** {wf_result.median_out_of_sample_pf:.2f}",
            f"**Median Degradation:** {wf_result.median_degradation_pct:.1f}%",
            f"**Pass Rate:** {wf_result.pass_rate * 100:.0f}%",
            "",
        ])
        return lines

    def _generate_sensitivity_section(
        self,
        sensitivity_results: List[SensitivityResult],
    ) -> List[str]:
        """Generate sensitivity analysis section with text-based heatmaps."""
        lines = [
            "## Parameter Sensitivity (VAL-03)",
            "",
            "Robustness criteria: 3+ adjacent profitable values (PF > 1.0)",
            "",
        ]

        for result in sensitivity_results:
            status = "ROBUST" if result.robust else "NOT ROBUST"
            lines.extend([
                f"### {result.parameter_name} ({status})",
                "",
                "| Value | Profit Factor | Profitable |",
                "|-------|---------------|------------|",
            ])

            for val, pf in zip(result.grid_values, result.profit_factors):
                profitable = "Yes" if pf > 1.0 else "No"
                lines.append(f"| {val} | {pf:.2f} | {profitable} |")

            lines.extend([
                "",
                f"Adjacent profitable: {result.adjacent_profitable} (need 3+)",
                "",
            ])

        return lines

    def _generate_recommendations(
        self,
        overall_passed: bool,
        wf_result: WalkForwardResult,
        sensitivity_results: List[SensitivityResult],
    ) -> List[str]:
        """Generate recommendations section."""
        lines = [
            "## Recommendations",
            "",
        ]

        if overall_passed:
            lines.extend([
                "**Strategy validated for deployment to Phase 4 (testnet).**",
                "",
                "- Walk-forward validation confirms out-of-sample robustness",
                "- Parameter sensitivity shows strategy not overfit to exact values",
                "- Proceed with testnet deployment using current parameters",
                "",
            ])
        else:
            lines.append("**Strategy NOT validated. Address the following before Phase 4:**")
            lines.append("")

            if not wf_result.overall_passed:
                failed_windows = [w for w in wf_result.windows if not w.passed]
                lines.append(f"### Walk-Forward Issues ({len(failed_windows)} windows failed)")
                lines.append("")
                for w in failed_windows:
                    if w.out_of_sample_pf < 1.0:
                        lines.append(f"- Window {w.window_num}: OOS not profitable (PF={w.out_of_sample_pf:.2f})")
                    else:
                        lines.append(f"- Window {w.window_num}: Degradation too high ({w.degradation_pct:.1f}%)")
                lines.append("")

            non_robust = [s for s in sensitivity_results if not s.robust]
            if non_robust:
                lines.append(f"### Sensitivity Issues ({len(non_robust)} params not robust)")
                lines.append("")
                for s in non_robust:
                    lines.append(f"- {s.parameter_name}: Only {s.adjacent_profitable} adjacent profitable (need 3+)")
                lines.append("")

            lines.extend([
                "### Next Steps",
                "",
                "1. Review parameter values for non-robust parameters",
                "2. Consider wider or narrower grid ranges",
                "3. Analyze failing walk-forward windows for market conditions",
                "4. Re-run validation after adjustments",
                "",
            ])

        return lines

    def generate_report(
        self,
        wf_result: WalkForwardResult,
        sensitivity_results: List[SensitivityResult],
        trading_pair: str,
    ) -> str:
        """Generate complete validation report as markdown string."""
        overall_passed = wf_result.overall_passed and all(s.robust for s in sensitivity_results)

        lines = [
            "# Validation Report: RegimeFlexV1",
            "",
            f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"**Trading Pair:** {trading_pair}",
            "",
        ]

        lines.extend(self._generate_summary(wf_result, sensitivity_results))
        lines.extend(self._generate_wf_table(wf_result))
        lines.extend(self._generate_sensitivity_section(sensitivity_results))
        lines.extend(self._generate_recommendations(overall_passed, wf_result, sensitivity_results))

        lines.extend([
            "---",
            f"*Phase: 03-validation-framework*",
            f"*Report generated: {datetime.now().strftime('%Y-%m-%d')}*",
        ])

        return "\n".join(lines)

    def save_report(
        self,
        wf_result: WalkForwardResult,
        sensitivity_results: List[SensitivityResult],
        trading_pair: str,
    ) -> str:
        """Generate and save report, returning file path."""
        content = self.generate_report(wf_result, sensitivity_results, trading_pair)

        os.makedirs(self.output_dir, exist_ok=True)
        filepath = os.path.join(self.output_dir, "03-VALIDATION-REPORT.md")

        with open(filepath, "w") as f:
            f.write(content)

        return filepath
