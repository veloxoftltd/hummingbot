"""Test Kelly Criterion position sizing (RISK-03).

Tests for Half Kelly position sizing with MTF multiplier stacking.

User Decisions (from 02-CONTEXT.md):
- Half Kelly sizing (50% of optimal Kelly fraction)
- Win rate and R:R from backtest: 50% win rate, 2:1 R:R
- Kelly position size multiplied by MTF multiplier (stacked)
- No artificial bounds - let Kelly determine position size freely
- Formula: Kelly% = (win_rate * rr - (1 - win_rate)) / rr, then halve it
"""
import pytest
from decimal import Decimal

from controllers.directional_trading.risk_utils.kelly_sizer import (
    KellySizerConfig,
    calculate_half_kelly,
    calculate_position_size,
)


class TestHalfKellyCalculation:
    """Test Half Kelly position sizing calculation (RISK-03).

    Kelly formula: Kelly% = (W * R - L) / R
    Where: W = win rate, L = loss rate (1 - W), R = risk-reward ratio

    Half Kelly: final_size = Kelly% * 0.5
    """

    def test_half_kelly_calculation(self):
        """Kelly% = (W * R - L) / R * 0.5 per user decision.

        Given:
            win_rate = 0.6
            risk_reward = 2.0
            # Full Kelly = (0.6 * 2 - 0.4) / 2 = 0.8 / 2 = 0.4 = 40%

        Expected:
            half_kelly = 0.2  # 20% position size
        """
        result = calculate_half_kelly(win_rate=0.6, reward_risk_ratio=2.0)
        # Full Kelly = (0.6 * 2 - 0.4) / 2 = 0.4
        # Half Kelly = 0.4 * 0.5 = 0.2
        assert abs(result - 0.2) < 0.001, f"Expected 0.2, got {result}"

    def test_kelly_with_phase1_params(self):
        """Kelly with Phase 1 backtest results: 50% win rate, 2:1 R:R.

        Given:
            win_rate = 0.5
            risk_reward = 2.0
            # Full Kelly = (0.5 * 2 - 0.5) / 2 = 0.5 / 2 = 0.25 = 25%

        Expected:
            half_kelly = 0.125  # 12.5% position size
        """
        result = calculate_half_kelly(win_rate=0.5, reward_risk_ratio=2.0)
        # Full Kelly = (0.5 * 2 - 0.5) / 2 = 0.25
        # Half Kelly = 0.25 * 0.5 = 0.125
        assert abs(result - 0.125) < 0.001, f"Expected 0.125, got {result}"

    def test_kelly_zero_edge(self):
        """Kelly returns 0 when no edge exists (break-even strategy).

        Given:
            win_rate = 0.5
            risk_reward = 1.0
            # Full Kelly = (0.5 * 1 - 0.5) / 1 = 0 = 0%

        Expected:
            kelly = 0.0  # No position - no edge
        """
        result = calculate_half_kelly(win_rate=0.5, reward_risk_ratio=1.0)
        assert result == 0.0, f"Expected 0.0, got {result}"

    def test_kelly_negative_edge(self):
        """Kelly returns 0 for negative edge (not negative position size).

        Given:
            win_rate = 0.3
            risk_reward = 2.0
            # Full Kelly = (0.3 * 2 - 0.7) / 2 = -0.1 / 2 = -0.05

        Expected:
            kelly = 0.0  # No position - negative edge
        """
        result = calculate_half_kelly(win_rate=0.3, reward_risk_ratio=2.0)
        assert result == 0.0, f"Expected 0.0 (negative edge), got {result}"

    def test_no_artificial_bounds(self):
        """Kelly > 50% is allowed per user decision (no artificial cap).

        Given:
            win_rate = 0.8
            risk_reward = 3.0
            # Full Kelly = (0.8 * 3 - 0.2) / 3 = 2.2 / 3 = 0.7333 = 73.33%

        Expected:
            half_kelly = 0.3667  # ~36.67% - no cap applied
        """
        result = calculate_half_kelly(win_rate=0.8, reward_risk_ratio=3.0)
        # Full Kelly = (0.8 * 3 - 0.2) / 3 = 2.2 / 3 = 0.7333...
        # Half Kelly = 0.7333... * 0.5 = 0.3666...
        expected = ((0.8 * 3 - 0.2) / 3) * 0.5
        assert abs(result - expected) < 0.001, f"Expected {expected}, got {result}"
        # Verify it's above 0.3 (no artificial cap at 0.3 or 0.25)
        assert result > 0.3, f"Kelly should be > 0.3, got {result}"

    def test_full_kelly_option(self):
        """Allow full Kelly (kelly_fraction=1.0) instead of half.

        Given:
            win_rate = 0.5
            risk_reward = 2.0
            kelly_fraction = 1.0

        Expected:
            full_kelly = 0.25  # 25% position size (no halving)
        """
        result = calculate_half_kelly(win_rate=0.5, reward_risk_ratio=2.0, kelly_fraction=1.0)
        assert abs(result - 0.25) < 0.001, f"Expected 0.25 (full Kelly), got {result}"


class TestKellyMultiplierStacking:
    """Test Kelly + MTF multiplier stacking (RISK-03).

    Final position size = Kelly% * MTF_multiplier
    MTF multipliers from Phase 1: 1.0 (full), 0.5 (one disagree), 0.25 (two disagree)
    """

    def test_multiplier_stacking_full_alignment(self):
        """Kelly * 1.0 when all timeframes align.

        Given:
            base_amount = 1000
            half_kelly = 0.125
            mtf_multiplier = 1.0

        Expected:
            final_position = 125.0  # 12.5% of 1000, unchanged
        """
        result = calculate_position_size(
            base_amount=Decimal("1000"),
            kelly_fraction=0.125,
            mtf_multiplier=1.0
        )
        assert result == Decimal("125"), f"Expected 125, got {result}"

    def test_multiplier_stacking_one_disagree(self):
        """Kelly * 0.5 when one timeframe disagrees.

        Given:
            base_amount = 1000
            half_kelly = 0.125
            mtf_multiplier = 0.5

        Expected:
            final_position = 62.5  # 6.25% of 1000
        """
        result = calculate_position_size(
            base_amount=Decimal("1000"),
            kelly_fraction=0.125,
            mtf_multiplier=0.5
        )
        assert result == Decimal("62.5"), f"Expected 62.5, got {result}"

    def test_multiplier_stacking_two_disagree(self):
        """Kelly * 0.25 when two timeframes disagree.

        Given:
            base_amount = 1000
            half_kelly = 0.125
            mtf_multiplier = 0.25

        Expected:
            final_position = 31.25  # 3.125% of 1000
        """
        result = calculate_position_size(
            base_amount=Decimal("1000"),
            kelly_fraction=0.125,
            mtf_multiplier=0.25
        )
        assert result == Decimal("31.25"), f"Expected 31.25, got {result}"

    def test_output_as_decimal(self):
        """Output position size as Decimal for precise calculations."""
        result = calculate_position_size(
            base_amount=Decimal("1000"),
            kelly_fraction=0.125,
            mtf_multiplier=0.5
        )
        assert isinstance(result, Decimal), f"Expected Decimal, got {type(result)}"


class TestKellySizerConfig:
    """Test KellySizerConfig Pydantic model."""

    def test_default_config(self):
        """Default config uses Phase 1 backtest parameters."""
        config = KellySizerConfig()
        assert config.win_rate == 0.50
        assert config.reward_risk_ratio == 2.0
        assert config.kelly_fraction == 0.5

    def test_custom_config(self):
        """Custom config overrides defaults."""
        config = KellySizerConfig(
            win_rate=0.6,
            reward_risk_ratio=3.0,
            kelly_fraction=0.25
        )
        assert config.win_rate == 0.6
        assert config.reward_risk_ratio == 3.0
        assert config.kelly_fraction == 0.25
