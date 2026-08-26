"""
Regression tests for the multi-timeframe look-ahead in MACrossMTFController.

The controller used to align higher-timeframe moving averages onto the trading timeframe with
``pd.merge_asof(..., direction="backward")`` keyed on the raw ``timestamp`` column. Candle
timestamps are OPEN times, so a 15m bar opening at 10:00 received the MA of the 1h bar opening
at 10:00 -- a bar whose close does not exist until 11:00. Every trading bar carried up to a
full HTF interval of future data, which is what made every backtest in this project invalid.

These tests pin the fix with hand-computed values, so they fail on the old join rather than
merely describing the new one.

See docs/designs/gate-first-rebuild-ma-cross-validation.md
"""
import asyncio
from unittest.mock import MagicMock

import pandas as pd
import pytest

from controllers.directional_trading.ma_cross_mtf import MACrossMTFController, MACrossMTFControllerConfig

HOUR = 3600
QUARTER = 900
START = 1704067200  # 2024-01-01 00:00:00 UTC

# Twelve 1h bars with closes 100, 110, 120 ... 210. Round numbers so the SMAs below can be
# checked by hand.
HTF_CLOSES = [100.0 + 10.0 * i for i in range(12)]


def _ohlcv(timestamps, closes):
    return pd.DataFrame({
        "timestamp": timestamps,
        "open": closes,
        "high": [c * 1.001 for c in closes],
        "low": [c * 0.999 for c in closes],
        "close": closes,
        "volume": [1000.0] * len(closes),
    })


def _htf_frame():
    return _ohlcv([START + i * HOUR for i in range(12)], HTF_CLOSES)


def _ltf_frame():
    # 48 15m bars covering the same 12 hours. Closes are irrelevant to the alignment assertions
    # but must be present and finite.
    ts = [START + i * QUARTER for i in range(48)]
    return _ohlcv(ts, [100.0 + 0.5 * i for i in range(48)])


def _build_controller(**overrides):
    """
    Instantiate without running ControllerBase.__init__, which would want live connectors.
    ``update_processed_data`` touches only config, max_records, market_data_provider and
    processed_data, so wiring those four is enough and keeps the test on the alignment logic.
    """
    settings = dict(
        connector_name="binance_perpetual",
        trading_pair="BTC-USDT",
        candles_connector="binance_perpetual",
        candles_trading_pair="BTC-USDT",
        interval="15m",
        use_mtf=True,
        mtf_interval="1h",
        ma_type=1,          # SMA, so the expected values are plain means
        short_period=2,
        long_period=3,
    )
    settings.update(overrides)
    config = MACrossMTFControllerConfig(**settings)

    controller = MACrossMTFController.__new__(MACrossMTFController)
    controller.config = config
    controller.max_records = config.long_period + 60
    controller.processed_data = {}

    htf, ltf = _htf_frame(), _ltf_frame()

    def get_candles_df(connector_name, trading_pair, interval, max_records):
        return htf.copy() if interval == config.mtf_interval else ltf.copy()

    provider = MagicMock()
    provider.get_candles_df = MagicMock(side_effect=get_candles_df)
    controller.market_data_provider = provider
    return controller


def _features(controller):
    asyncio.run(controller.update_processed_data())
    return controller.processed_data["features"].set_index("timestamp")


class TestHTFAlignmentIsCausal:
    """
    With SMA(3) over closes 100, 110, 120, ...:

        HTF bar opening 00:00 -> SMA3 = NaN
        HTF bar opening 01:00 -> SMA3 = NaN
        HTF bar opening 02:00 -> SMA3 = mean(100, 110, 120) = 110, knowable only at 03:00
        HTF bar opening 03:00 -> SMA3 = mean(110, 120, 130) = 120, knowable only at 04:00
    """

    def test_ma_appears_only_after_its_bar_closes(self):
        feats = _features(_build_controller())

        # The 02:00 HTF bar closes at 03:00, so 03:00 is the first trading bar allowed to see
        # its MA of 110. The old join surfaced it a full hour early, at 02:00.
        assert feats.loc[START + 3 * HOUR, "long_ma"] == pytest.approx(110.0)
        assert feats.loc[START + 4 * HOUR, "long_ma"] == pytest.approx(120.0)

    def test_value_is_held_for_the_whole_htf_interval(self):
        feats = _features(_build_controller())
        for offset in range(4):  # 03:00, 03:15, 03:30, 03:45
            ts = START + 3 * HOUR + offset * QUARTER
            assert feats.loc[ts, "long_ma"] == pytest.approx(110.0), f"at offset {offset}"

    def test_no_ma_before_the_first_htf_bar_has_closed(self):
        feats = _features(_build_controller())
        # SMA3 is undefined until the 02:00 bar closes at 03:00. The controller zero-fills the
        # resulting NaNs, so every earlier trading bar must read exactly 0.0. Under the old
        # join, 02:00 through 02:45 already carried 110.0.
        for ts in range(START, START + 3 * HOUR, QUARTER):
            assert feats.loc[ts, "long_ma"] == 0.0, f"leak at {ts}"

    def test_short_ma_follows_the_same_rule(self):
        feats = _features(_build_controller())
        # SMA2 on the 02:00 bar = mean(110, 120) = 115, knowable at 03:00.
        assert feats.loc[START + 3 * HOUR, "short_ma"] == pytest.approx(115.0)
        assert feats.loc[START + 4 * HOUR, "short_ma"] == pytest.approx(125.0)

    def test_dropna_couples_the_two_ma_columns(self):
        """
        The controller drops HTF rows where EITHER MA is still warming up, so the shorter MA
        does not become visible before the longer one. SMA2 is defined on the 01:00 bar
        (mean(100, 110) = 105) but that row is discarded because SMA3 is not, and 02:00
        therefore reads the zero-fill rather than 105.
        """
        feats = _features(_build_controller())
        assert feats.loc[START + 2 * HOUR, "short_ma"] == 0.0


class TestPublishDelay:
    def test_delay_is_measured_from_frame_spacing(self):
        controller = _build_controller()
        assert controller._htf_publish_delay(_htf_frame()) == pytest.approx(HOUR)

    def test_millisecond_stamps_are_handled(self):
        """Spacing is read off the frame, so a feed stamping in ms needs no special case."""
        controller = _build_controller()
        ms = _htf_frame()
        ms["timestamp"] = ms["timestamp"] * 1000
        assert controller._htf_publish_delay(ms) == pytest.approx(HOUR * 1000)

    def test_unmeasurable_spacing_raises_rather_than_leaking(self):
        controller = _build_controller()
        single = _htf_frame().iloc[:1]
        # One row has no spacing; the declared interval carries it.
        assert controller._htf_publish_delay(single) == pytest.approx(HOUR)

        controller.config.mtf_interval = "7h"  # not in CandlesBase.interval_to_seconds
        with pytest.raises(ValueError, match="silent look-ahead"):
            controller._htf_publish_delay(single)

    def test_integer_timestamps_survive_the_shift(self):
        """A float offset on an int64 key would make merge_asof reject the merge outright."""
        feats = _features(_build_controller())
        assert len(feats) == 48


class TestSingleTimeframeUnaffected:
    def test_non_mtf_path_still_computes_mas_locally(self):
        controller = _build_controller(use_mtf=False)
        feats = _features(controller)
        # SMA2 of the 15m closes 100.0, 100.5 -> 100.25 on the second bar.
        assert feats.iloc[1]["short_ma"] == pytest.approx(100.25)
