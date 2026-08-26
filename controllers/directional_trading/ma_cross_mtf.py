"""
MA Cross MTF Controller - Directional Trading

Vectorized Moving Average Cross strategy for the V2 backtesting engine.
Ported from ChartArt's TradingView MA Cross indicator.

Supports: SMA, EMA, WMA, Linear Regression
Supports: Multi-timeframe MA calculation (e.g., 1h MAs on a 5m chart)
"""
from typing import List, Optional

import numpy as np
import pandas as pd
import pandas_ta as ta  # noqa: F401
from pydantic import Field, model_validator

from hummingbot.data_feed.candles_feed.candles_base import CandlesBase
from hummingbot.data_feed.candles_feed.candles_factory import CandlesConfig
from hummingbot.strategy_v2.controllers.directional_trading_controller_base import (
    DirectionalTradingControllerBase,
    DirectionalTradingControllerConfigBase,
)


class MACrossMTFControllerConfig(DirectionalTradingControllerConfigBase):
    """Configuration for the MA Cross MTF controller."""

    controller_name: str = "ma_cross_mtf"
    candles_config: List[CandlesConfig] = []
    candles_connector: Optional[str] = None
    candles_trading_pair: Optional[str] = None

    # Timeframe
    interval: str = Field(default="5m", description="Trading/chart timeframe")
    use_mtf: bool = Field(default=False, description="Compute MAs from a higher timeframe")
    mtf_interval: str = Field(default="1h", description="Higher timeframe for MA calculation")

    # Moving average settings
    ma_type: int = Field(default=2, ge=1, le=4, description="1=SMA, 2=EMA, 3=WMA, 4=Linear Regression")
    short_period: int = Field(default=50, gt=0)
    long_period: int = Field(default=100, gt=0)
    price_source: str = Field(default="close", description="close, hl2, hlc3, ohlc4")

    @model_validator(mode="after")
    def set_candles_defaults(self):
        if self.candles_connector is None:
            self.candles_connector = self.connector_name
        if self.candles_trading_pair is None:
            self.candles_trading_pair = self.trading_pair
        return self


MA_TYPE_NAMES = {1: "SMA", 2: "EMA", 3: "WMA", 4: "LINREG"}


class MACrossMTFController(DirectionalTradingControllerBase):
    """
    MA Cross with Multi-Timeframe Option.

    Buy:  Short MA crosses above Long MA AND close > prev close
    Sell: Short MA crosses below Long MA AND close < prev close
    """

    def __init__(self, config: MACrossMTFControllerConfig, *args, **kwargs):
        self.max_records = config.long_period + 60  # Buffer for warmup

        if len(config.candles_config) == 0:
            config.candles_config = [
                CandlesConfig(
                    connector=config.candles_connector,
                    trading_pair=config.candles_trading_pair,
                    interval=config.interval,
                    max_records=self.max_records
                ),
            ]
            if config.use_mtf:
                config.candles_config.append(CandlesConfig(
                    connector=config.candles_connector,
                    trading_pair=config.candles_trading_pair,
                    interval=config.mtf_interval,
                    max_records=self.max_records
                ))

        super().__init__(config, *args, **kwargs)
        self.config = config

    @staticmethod
    def _get_price_series(df: pd.DataFrame, source: str) -> pd.Series:
        source = source.lower()
        if source == "hl2":
            return (df["high"] + df["low"]) / 2
        elif source == "hlc3":
            return (df["high"] + df["low"] + df["close"]) / 3
        elif source == "ohlc4":
            return (df["open"] + df["high"] + df["low"] + df["close"]) / 4
        return df["close"]

    @staticmethod
    def _compute_ma(series: pd.Series, period: int, ma_type: int) -> pd.Series:
        if ma_type == 1:
            return ta.sma(series, length=period)
        elif ma_type == 2:
            return ta.ema(series, length=period)
        elif ma_type == 3:
            return ta.wma(series, length=period)
        elif ma_type == 4:
            return MACrossMTFController._linreg(series, period)
        return ta.ema(series, length=period)

    @staticmethod
    def _linreg(series: pd.Series, period: int) -> pd.Series:
        """Vectorized linear regression (Pine Script ta.linreg equivalent)."""
        result = pd.Series(np.nan, index=series.index)
        values = series.values
        x = np.arange(period, dtype=float)
        x_mean = x.mean()
        x_var = ((x - x_mean) ** 2).sum()
        for i in range(period - 1, len(values)):
            window = values[i - period + 1:i + 1]
            if np.any(np.isnan(window)):
                continue
            y_mean = window.mean()
            slope = ((x * (window - y_mean)).sum()) / x_var
            intercept = y_mean - slope * x_mean
            result.iloc[i] = slope * (period - 1) + intercept
        return result

    def _htf_publish_delay(self, df_htf: pd.DataFrame) -> float:
        """
        How long after an HTF bar's open time its MA becomes knowable: one full interval,
        because the MA depends on that bar's close.

        Measured from the frame's own median spacing rather than the declared interval, so the
        result is correct whether the feed stamps candles in seconds or milliseconds. The
        declared interval is the fallback for a frame too short to measure. Median is used
        because it shrugs off gaps.
        """
        spacing = df_htf["timestamp"].diff().median()
        if pd.notna(spacing) and spacing > 0:
            return float(spacing)

        declared = CandlesBase.interval_to_seconds.get(self.config.mtf_interval)
        if declared:
            return float(declared)

        raise ValueError(
            f"Cannot determine the publish delay for mtf_interval="
            f"{self.config.mtf_interval!r}: the HTF frame has no usable spacing and the "
            f"interval is not in CandlesBase.interval_to_seconds. Refusing to join, because "
            f"a zero offset here is a silent look-ahead."
        )

    async def update_processed_data(self):
        """Vectorized MA cross signal computation."""

        df = self.market_data_provider.get_candles_df(
            connector_name=self.config.candles_connector,
            trading_pair=self.config.candles_trading_pair,
            interval=self.config.interval,
            max_records=self.max_records
        )

        if df is None or len(df) < self.config.long_period + 5:
            self.processed_data = {"signal": 0, "features": pd.DataFrame()}
            return

        # Determine which data to compute MAs on
        if self.config.use_mtf:
            df_ma = self.market_data_provider.get_candles_df(
                connector_name=self.config.candles_connector,
                trading_pair=self.config.candles_trading_pair,
                interval=self.config.mtf_interval,
                max_records=self.max_records
            )
            if df_ma is None or len(df_ma) < self.config.long_period + 5:
                self.processed_data = {"signal": 0, "features": pd.DataFrame()}
                return

            # Compute MAs on the higher timeframe
            price_htf = self._get_price_series(df_ma, self.config.price_source)
            df_ma["short_ma"] = self._compute_ma(price_htf, self.config.short_period, self.config.ma_type)
            df_ma["long_ma"] = self._compute_ma(price_htf, self.config.long_period, self.config.ma_type)

            # Align HTF MAs onto the trading timeframe.
            #
            # Candle timestamps are OPEN times (Binance kline row[0]; Hyperliquid "t", with
            # "T" the close). The MA of the HTF bar opening at t is computed from that bar's
            # close, which does not exist until t + mtf_interval. Joining on the raw open time
            # hands every trading bar up to a full HTF interval of future data -- the defect
            # that produced every invalid backtest in this project (see
            # docs/designs/gate-first-rebuild-ma-cross-validation.md).
            #
            # Shifting the HTF frame forward by one interval means merge_asof can only match a
            # bar that has actually closed. It also makes live agree with backtest: the still-
            # forming HTF bar lands in the future and is skipped instead of being read early.
            htf_ma = df_ma[["timestamp", "short_ma", "long_ma"]].dropna().copy()
            offset = self._htf_publish_delay(df_ma)
            htf_ma["timestamp"] = (htf_ma["timestamp"] + offset).astype(df["timestamp"].dtype)
            df = pd.merge_asof(  # causal-ok: htf_ma was shifted forward one interval above
                df.sort_values("timestamp"),
                htf_ma.sort_values("timestamp"),
                on="timestamp",
                direction="backward"
            )
        else:
            # Compute MAs on the trading timeframe directly
            price = self._get_price_series(df, self.config.price_source)
            df["short_ma"] = self._compute_ma(price, self.config.short_period, self.config.ma_type)
            df["long_ma"] = self._compute_ma(price, self.config.long_period, self.config.ma_type)

        # Vectorized crossover detection
        short_prev = df["short_ma"].shift(1)
        long_prev = df["long_ma"].shift(1)

        cross_up = (short_prev <= long_prev) & (df["short_ma"] > df["long_ma"])
        cross_down = (short_prev >= long_prev) & (df["short_ma"] < df["long_ma"])

        # Price confirmation
        close_up = df["close"] > df["close"].shift(1)
        close_down = df["close"] < df["close"].shift(1)

        # Signal: 1 = long, -1 = short, 0 = no signal
        df["signal"] = 0
        df.loc[cross_up & close_up, "signal"] = 1
        df.loc[cross_down & close_down, "signal"] = -1

        # Trend direction (for display)
        df["trend"] = 0
        df.loc[df["short_ma"] > df["long_ma"], "trend"] = 1
        df.loc[df["short_ma"] < df["long_ma"], "trend"] = -1

        # Clean NaN
        for col in ["signal", "trend", "short_ma", "long_ma"]:
            if col in df.columns:
                df[col] = df[col].fillna(0)

        self.processed_data["signal"] = int(df["signal"].iloc[-1])
        self.processed_data["features"] = df
        self.processed_data["short_ma"] = float(df["short_ma"].iloc[-1])
        self.processed_data["long_ma"] = float(df["long_ma"].iloc[-1])
        self.processed_data["trend"] = int(df["trend"].iloc[-1])
        self.processed_data["ma_type"] = MA_TYPE_NAMES.get(self.config.ma_type, "EMA")
