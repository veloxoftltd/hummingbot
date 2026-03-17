"""
ValidationCheckpoint for shadow mode validation.

Calculates daily checkpoint metrics from shadow P&L results:
- Sharpe ratio (annualized with sqrt(365) for crypto)
- Win rate (profitable trades / total trades)
- Max drawdown (largest peak-to-trough decline)
- Profit factor (gross profit / gross loss)
- Average win/loss ratio

Fires warning alerts when metrics approach thresholds (80% of target).
Requires minimum 50 trades before metrics are considered valid.
"""
import logging
import time
from dataclasses import dataclass
from typing import Any, Dict, List

import numpy as np
import pandas as pd

from controllers.portfolio_management.shadow_pnl_calculator import ShadowPnLResult


@dataclass
class CheckpointResult:
    """Result of a validation checkpoint run.

    Attributes:
        timestamp: Checkpoint time in milliseconds since epoch
        trade_count: Number of trades evaluated
        metrics: Dict containing sharpe_ratio, win_rate, max_drawdown, profit_factor, avg_win_loss_ratio
        alerts: List of warning alert messages
        is_valid: True if trade_count >= MIN_TRADES
    """
    timestamp: int
    trade_count: int
    metrics: Dict[str, float]
    alerts: List[str]
    is_valid: bool


class ValidationCheckpoint:
    """Calculates validation metrics from shadow P&L results.

    Per CONTEXT.md:
    - Sharpe >1.0, win rate >50%, drawdown <20% are pass thresholds
    - 80% of target as warning thresholds
    - Minimum 50 trades before metrics valid
    - Console notification for alerts

    Args:
        pnl_results: List of ShadowPnLResult from shadow P&L calculations

    Example:
        checkpoint = ValidationCheckpoint(pnl_results)
        result = checkpoint.run_checkpoint()
        if not result.is_valid:
            print("Not enough trades for valid metrics")
        for alert in result.alerts:
            print(alert)
    """

    # Target thresholds per CONTEXT.md
    TARGET_SHARPE = 1.0
    TARGET_WIN_RATE = 0.50
    TARGET_MAX_DRAWDOWN = 0.20

    # Warning thresholds (80% of target)
    # For Sharpe: 80% means warn when below 1.25 (approaching 1.0)
    # 1.0 / 0.8 = 1.25
    WARNING_SHARPE = 1.25
    # For win rate: 80% means warn when below 0.625 (approaching 0.50)
    # 0.50 / 0.8 = 0.625
    WARNING_WIN_RATE = 0.625
    # For drawdown: 80% means warn when above 0.16 (approaching 0.20)
    # 0.20 * 0.8 = 0.16
    WARNING_DRAWDOWN = 0.16

    # Minimum trades required for valid metrics
    MIN_TRADES = 50

    def __init__(self, pnl_results: List[ShadowPnLResult]):
        """Initialize checkpoint with P&L results.

        Args:
            pnl_results: List of ShadowPnLResult from shadow P&L calculations
        """
        self.pnl_results = pnl_results

    def run_checkpoint(self) -> CheckpointResult:
        """Run the validation checkpoint.

        Calculates all metrics, checks warning thresholds, generates alerts,
        and returns a complete CheckpointResult.

        Returns:
            CheckpointResult with metrics, alerts, and validity status
        """
        trade_count = len(self.pnl_results)
        is_valid = trade_count >= self.MIN_TRADES

        # Calculate metrics
        metrics = self._calculate_metrics()

        # Check thresholds and generate alerts
        alerts = self._check_alerts(metrics)

        # Log warnings
        for alert in alerts:
            logging.warning(alert)

        return CheckpointResult(
            timestamp=int(time.time() * 1000),
            trade_count=trade_count,
            metrics=metrics,
            alerts=alerts,
            is_valid=is_valid,
        )

    def _calculate_metrics(self) -> Dict[str, float]:
        """Calculate all validation metrics from P&L results.

        Returns:
            Dict with sharpe_ratio, win_rate, max_drawdown, profit_factor, avg_win_loss_ratio
        """
        if not self.pnl_results:
            return {
                "sharpe_ratio": 0.0,
                "win_rate": 0.0,
                "max_drawdown": 0.0,
                "profit_factor": 0.0,
                "avg_win_loss_ratio": 0.0,
            }

        # Extract weighted P&L values
        weighted_pnls = [r.weighted_pnl for r in self.pnl_results]

        # Win rate: count(weighted_pnl > 0) / total
        winning_trades = sum(1 for pnl in weighted_pnls if pnl > 0)
        win_rate = winning_trades / len(weighted_pnls) if weighted_pnls else 0.0

        # Profit factor: sum(positive_pnl) / abs(sum(negative_pnl))
        positive_pnl = sum(pnl for pnl in weighted_pnls if pnl > 0)
        negative_pnl = sum(pnl for pnl in weighted_pnls if pnl < 0)

        if negative_pnl < 0:
            profit_factor = positive_pnl / abs(negative_pnl)
        else:
            # No losing trades
            profit_factor = float("inf") if positive_pnl > 0 else 0.0

        # Average win/loss ratio
        winning_pnls = [pnl for pnl in weighted_pnls if pnl > 0]
        losing_pnls = [pnl for pnl in weighted_pnls if pnl < 0]

        avg_win = np.mean(winning_pnls) if winning_pnls else 0.0
        avg_loss = abs(np.mean(losing_pnls)) if losing_pnls else 0.0

        if avg_loss > 0:
            avg_win_loss_ratio = avg_win / avg_loss
        else:
            avg_win_loss_ratio = float("inf") if avg_win > 0 else 0.0

        # Sharpe ratio: annualized with sqrt(365)
        # Build daily P&L series from weighted_pnl aggregated by date
        sharpe_ratio = self._calculate_sharpe_ratio()

        # Max drawdown from cumulative P&L curve
        max_drawdown = self._calculate_max_drawdown()

        return {
            "sharpe_ratio": sharpe_ratio,
            "win_rate": win_rate,
            "max_drawdown": max_drawdown,
            "profit_factor": profit_factor if profit_factor != float("inf") else 999.0,
            "avg_win_loss_ratio": avg_win_loss_ratio if avg_win_loss_ratio != float("inf") else 999.0,
        }

    def _calculate_sharpe_ratio(self) -> float:
        """Calculate annualized Sharpe ratio from P&L results.

        Uses daily returns and annualizes with sqrt(365) for crypto markets.

        Returns:
            Annualized Sharpe ratio
        """
        if not self.pnl_results:
            return 0.0

        # Build DataFrame with exit timestamp and weighted P&L
        df = pd.DataFrame([
            {"timestamp": r.exit_timestamp, "weighted_pnl": r.weighted_pnl}
            for r in self.pnl_results
        ])

        # Convert timestamp to date
        df["date"] = pd.to_datetime(df["timestamp"], unit="ms").dt.date

        # Aggregate P&L by day
        daily_pnl = df.groupby("date")["weighted_pnl"].sum()

        if len(daily_pnl) < 2:
            # Not enough data points for meaningful Sharpe
            return 999.0 if daily_pnl.mean() > 0 else -999.0

        # Calculate daily returns as percentage of cumulative
        # For simplicity, use returns directly
        mean_return = daily_pnl.mean()
        std_return = daily_pnl.std()

        if std_return == 0 or pd.isna(std_return):
            # No variance - return high value if positive, low if negative
            return 999.0 if mean_return > 0 else -999.0

        # Annualize: Sharpe = (mean / std) * sqrt(365)
        sharpe_ratio = (mean_return / std_return) * np.sqrt(365)

        return float(sharpe_ratio)

    def _calculate_max_drawdown(self) -> float:
        """Calculate maximum drawdown from cumulative P&L curve.

        Returns:
            Max drawdown as a decimal (e.g., 0.15 = 15% drawdown)
        """
        if not self.pnl_results:
            return 0.0

        # Get weighted P&L sorted by exit timestamp
        sorted_results = sorted(self.pnl_results, key=lambda r: r.exit_timestamp)
        weighted_pnls = [r.weighted_pnl for r in sorted_results]

        # Build cumulative P&L series
        cumulative = np.cumsum(weighted_pnls)

        if len(cumulative) == 0:
            return 0.0

        # Calculate running maximum
        running_max = np.maximum.accumulate(cumulative)

        # Calculate drawdown at each point
        drawdowns = running_max - cumulative

        # Max drawdown as percentage of peak (avoid division by zero)
        max_dd = 0.0
        for i, dd in enumerate(drawdowns):
            if running_max[i] > 0:
                dd_pct = dd / running_max[i]
                if dd_pct > max_dd:
                    max_dd = dd_pct

        return float(max_dd)

    def _check_alerts(self, metrics: Dict[str, Any]) -> List[str]:
        """Check metrics against warning thresholds and generate alerts.

        Per CONTEXT.md:
        - Alert format: "[SHADOW VALIDATION WARNING] {metric} {value} approaching threshold {threshold}"
        - Warning thresholds are 80% of targets

        Args:
            metrics: Dict of calculated metrics

        Returns:
            List of alert strings
        """
        alerts = []

        # Check Sharpe ratio (warn if below 1.25, approaching 1.0)
        sharpe = metrics.get("sharpe_ratio", 0.0)
        if sharpe < self.WARNING_SHARPE:
            alerts.append(
                f"[SHADOW VALIDATION WARNING] Sharpe ratio {sharpe:.2f} "
                f"approaching threshold {self.TARGET_SHARPE:.1f}"
            )

        # Check win rate (warn if below 0.625, approaching 0.50)
        win_rate = metrics.get("win_rate", 0.0)
        if win_rate < self.WARNING_WIN_RATE:
            alerts.append(
                f"[SHADOW VALIDATION WARNING] Win rate {win_rate:.1%} "
                f"approaching threshold {self.TARGET_WIN_RATE:.0%}"
            )

        # Check max drawdown (warn if above 0.16, approaching 0.20)
        max_drawdown = metrics.get("max_drawdown", 0.0)
        if max_drawdown > self.WARNING_DRAWDOWN:
            alerts.append(
                f"[SHADOW VALIDATION WARNING] Max drawdown {max_drawdown:.2%} "
                f"approaching threshold {self.TARGET_MAX_DRAWDOWN:.0%}"
            )

        return alerts
