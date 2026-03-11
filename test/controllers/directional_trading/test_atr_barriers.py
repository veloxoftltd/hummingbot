"""Tests for ATR-based barrier calculations (RISK-01, RISK-02, RISK-05).

Test behaviors:
- Stop loss calculated as 2x ATR percentage
- Take profit = 2x stop loss (2:1 R:R)
- Trailing stop activates at 1R profit with 1.5x ATR delta
- Barriers scale with volatility (ATR)
"""

import numpy as np
import pandas as pd
import pytest
from decimal import Decimal


class TestATRStopLoss:
    """Test ATR-based stop loss calculation (RISK-01)."""

    def test_stop_loss_calculation(self):
        """Stop loss = 2x ATR / price per user decision.

        ATR=100, price=5000 -> stop_loss = 2*100/5000 = 0.04 (4%)
        """
        from controllers.directional_trading.risk_utils import calculate_atr_barriers

        # Create DataFrame with known ATR value
        np.random.seed(42)
        n = 20
        close_prices = [5000.0] * n
        high_prices = [5050.0] * n
        low_prices = [4950.0] * n  # TR = 100, so ATR should converge to ~100

        df = pd.DataFrame({
            "high": high_prices,
            "low": low_prices,
            "close": close_prices
        })

        result = calculate_atr_barriers(df, atr_length=14)

        assert result is not None
        # Stop loss should be approximately 2 * ATR / price
        # With TR=100 and price=5000: 2 * 100 / 5000 = 0.04
        assert isinstance(result["stop_loss"], Decimal)
        # Allow tolerance since ATR converges over time
        assert Decimal("0.03") <= result["stop_loss"] <= Decimal("0.05")

    def test_stop_loss_as_percentage(self):
        """Stop loss is returned as percentage (Decimal) suitable for TripleBarrierConfig."""
        from controllers.directional_trading.risk_utils import calculate_atr_barriers

        np.random.seed(42)
        n = 20
        df = pd.DataFrame({
            "high": [100.0] * n,
            "low": [98.0] * n,
            "close": [99.0] * n
        })

        result = calculate_atr_barriers(df)

        assert result is not None
        assert isinstance(result["stop_loss"], Decimal)
        # Stop loss as percentage should be between 0 and 1
        assert Decimal("0") < result["stop_loss"] < Decimal("1")


class TestATRTakeProfit:
    """Test ATR-based take profit calculation (RISK-02)."""

    def test_risk_reward_ratio(self):
        """Take profit = 2x stop loss distance (2:1 R:R) per user decision.

        stop_loss=0.04 -> take_profit = 0.08
        """
        from controllers.directional_trading.risk_utils import calculate_atr_barriers

        np.random.seed(42)
        n = 20
        df = pd.DataFrame({
            "high": [5050.0] * n,
            "low": [4950.0] * n,
            "close": [5000.0] * n
        })

        result = calculate_atr_barriers(df)

        assert result is not None
        assert isinstance(result["take_profit"], Decimal)
        # Take profit should be exactly 2x stop loss
        expected_tp = result["stop_loss"] * Decimal("2")
        assert result["take_profit"] == expected_tp


class TestATRTrailingStop:
    """Test ATR-based trailing stop (RISK-05)."""

    def test_trailing_activation(self):
        """Trailing activates when position reaches 1R profit.

        activation_price should equal stop_loss (1R = stop distance)
        """
        from controllers.directional_trading.risk_utils import calculate_atr_barriers
        from hummingbot.strategy_v2.executors.position_executor.data_types import TrailingStop

        np.random.seed(42)
        n = 20
        df = pd.DataFrame({
            "high": [5050.0] * n,
            "low": [4950.0] * n,
            "close": [5000.0] * n
        })

        result = calculate_atr_barriers(df)

        assert result is not None
        trailing = result["trailing_stop"]
        assert isinstance(trailing, TrailingStop)
        # Activation at 1R profit means activation_price == stop_loss
        assert trailing.activation_price == result["stop_loss"]

    def test_trailing_delta(self):
        """Trailing delta = 1.5x ATR / price per user decision.

        ATR=100, price=5000 -> delta = 1.5*100/5000 = 0.03 (3%)
        """
        from controllers.directional_trading.risk_utils import calculate_atr_barriers

        np.random.seed(42)
        n = 20
        df = pd.DataFrame({
            "high": [5050.0] * n,
            "low": [4950.0] * n,
            "close": [5000.0] * n
        })

        result = calculate_atr_barriers(df)

        assert result is not None
        trailing = result["trailing_stop"]
        # Trailing delta should be 1.5x ATR / price
        # 1.5 / 2.0 = 0.75 ratio to stop_loss
        expected_ratio = Decimal("0.75")
        actual_ratio = trailing.trailing_delta / result["stop_loss"]
        assert Decimal("0.7") <= actual_ratio <= Decimal("0.8")


class TestVolatilityScaling:
    """Test volatility adaptation (RISK-01, RISK-05)."""

    def test_volatility_scaling(self):
        """Higher ATR -> wider stops, lower ATR -> tighter stops."""
        from controllers.directional_trading.risk_utils import calculate_atr_barriers

        np.random.seed(42)
        n = 20

        # Low volatility: TR = 20
        df_low_vol = pd.DataFrame({
            "high": [5010.0] * n,
            "low": [4990.0] * n,
            "close": [5000.0] * n
        })

        # High volatility: TR = 200
        df_high_vol = pd.DataFrame({
            "high": [5100.0] * n,
            "low": [4900.0] * n,
            "close": [5000.0] * n
        })

        result_low = calculate_atr_barriers(df_low_vol)
        result_high = calculate_atr_barriers(df_high_vol)

        assert result_low is not None
        assert result_high is not None
        # Higher volatility should have wider stops
        assert result_high["stop_loss"] > result_low["stop_loss"]
        assert result_high["take_profit"] > result_low["take_profit"]
        assert result_high["trailing_stop"].trailing_delta > result_low["trailing_stop"].trailing_delta


class TestEdgeCases:
    """Test edge cases and error handling."""

    def test_atr_with_insufficient_data(self):
        """< 14 candles returns None (insufficient data for ATR calculation)."""
        from controllers.directional_trading.risk_utils import calculate_atr_barriers

        # Only 10 candles, but ATR needs 14 by default
        df = pd.DataFrame({
            "high": [100.0] * 10,
            "low": [98.0] * 10,
            "close": [99.0] * 10
        })

        result = calculate_atr_barriers(df, atr_length=14)
        assert result is None

    def test_atr_nan_handling(self):
        """If ATR is NaN, returns None."""
        from controllers.directional_trading.risk_utils import calculate_atr_barriers

        # DataFrame with NaN values
        df = pd.DataFrame({
            "high": [np.nan] * 20,
            "low": [np.nan] * 20,
            "close": [np.nan] * 20
        })

        result = calculate_atr_barriers(df)
        assert result is None

    def test_zero_price_raises(self):
        """If price is 0, raises ValueError."""
        from controllers.directional_trading.risk_utils import calculate_atr_barriers

        np.random.seed(42)
        df = pd.DataFrame({
            "high": [1.0] * 20,
            "low": [0.5] * 20,
            "close": [0.0] * 20  # Zero price
        })

        with pytest.raises(ValueError, match="price"):
            calculate_atr_barriers(df)


class TestATRBarrierConfig:
    """Test ATRBarrierConfig Pydantic model."""

    def test_default_config_values(self):
        """ATRBarrierConfig has sensible defaults per user decisions."""
        from controllers.directional_trading.risk_utils import ATRBarrierConfig

        config = ATRBarrierConfig()

        assert config.atr_length == 14
        assert config.stop_loss_atr_mult == 2.0
        assert config.take_profit_rr_ratio == 2.0
        assert config.trailing_delta_atr_mult == 1.5

    def test_custom_config(self):
        """ATRBarrierConfig accepts custom parameters."""
        from controllers.directional_trading.risk_utils import ATRBarrierConfig

        config = ATRBarrierConfig(
            atr_length=20,
            stop_loss_atr_mult=1.5,
            take_profit_rr_ratio=3.0,
            trailing_delta_atr_mult=1.0
        )

        assert config.atr_length == 20
        assert config.stop_loss_atr_mult == 1.5
        assert config.take_profit_rr_ratio == 3.0
        assert config.trailing_delta_atr_mult == 1.0
