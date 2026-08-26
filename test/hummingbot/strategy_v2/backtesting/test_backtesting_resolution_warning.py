"""
The backtesting engine must warn when backtesting_resolution is finer than the interval the
controller's features were built on.

Feature rows carry their candle's OPEN time but are computed from its CLOSE, so a finer
resolution lets every intermediate backtesting bar inherit a signal that was not knowable until
the end of the feature bar - a look-ahead of up to one full feature interval, at prices the
simulation then trades on. It is easy to hit by accident because backtesting_resolution defaults
to "1m" while most controllers run slower.
"""
import logging
import unittest
from unittest.mock import MagicMock

import pandas as pd

from hummingbot.strategy_v2.backtesting.backtesting_engine_base import BacktestingEngineBase

MINUTE = 60


def features(spacing_seconds: int, rows: int = 20) -> pd.DataFrame:
    return pd.DataFrame({
        "timestamp": [1704067200 + i * spacing_seconds for i in range(rows)],
        "close": [100.0 + i for i in range(rows)],
        "signal": [0] * rows,
    })


class BacktestingResolutionWarningTests(unittest.TestCase):
    def setUp(self):
        self.engine = BacktestingEngineBase()
        self.engine.controller = MagicMock()

    def warnings_for(self, resolution: str, spacing: int):
        self.engine.backtesting_resolution = resolution
        with self.assertLogs("hummingbot.strategy_v2.backtesting.backtesting_engine_base",
                             level=logging.WARNING) as ctx:
            self.engine._warn_if_resolution_leaks(features(spacing))
            return ctx.output
        return []

    def test_warns_when_resolution_finer_than_features(self):
        """The default 1m resolution against a 15m controller is the accident to catch."""
        output = self.warnings_for("1m", 15 * MINUTE)
        self.assertEqual(1, len(output))
        self.assertIn("look-ahead", output[0])
        self.assertIn("900s", output[0])

    def test_silent_when_resolution_matches_features(self):
        self.engine.backtesting_resolution = "15m"
        with self.assertNoLogs("hummingbot.strategy_v2.backtesting.backtesting_engine_base",
                               level=logging.WARNING):
            self.engine._warn_if_resolution_leaks(features(15 * MINUTE))

    def test_silent_when_resolution_coarser_than_features(self):
        """Coarser is not a leak: each backtesting bar still maps to one feature row or fewer."""
        self.engine.backtesting_resolution = "1h"
        with self.assertNoLogs("hummingbot.strategy_v2.backtesting.backtesting_engine_base",
                               level=logging.WARNING):
            self.engine._warn_if_resolution_leaks(features(15 * MINUTE))

    def test_silent_on_frames_too_small_to_measure(self):
        self.engine.backtesting_resolution = "1m"
        with self.assertNoLogs("hummingbot.strategy_v2.backtesting.backtesting_engine_base",
                               level=logging.WARNING):
            self.engine._warn_if_resolution_leaks(features(15 * MINUTE, rows=2))

    def test_silent_when_features_have_no_timestamp(self):
        self.engine.backtesting_resolution = "1m"
        with self.assertNoLogs("hummingbot.strategy_v2.backtesting.backtesting_engine_base",
                               level=logging.WARNING):
            self.engine._warn_if_resolution_leaks(pd.DataFrame({"close": [1.0, 2.0, 3.0]}))

    def test_silent_on_unknown_resolution(self):
        self.engine.backtesting_resolution = "7h"
        with self.assertNoLogs("hummingbot.strategy_v2.backtesting.backtesting_engine_base",
                               level=logging.WARNING):
            self.engine._warn_if_resolution_leaks(features(15 * MINUTE))


if __name__ == "__main__":
    unittest.main()
