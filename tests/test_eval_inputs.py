import unittest
from datetime import date

import numpy as np

from data.schema import read_config
from eval.baselines import LEVELS, naive_predictions
from eval.inputs import SUPPORT, load_windows, read_protocol


class BacktestInputsTest(unittest.TestCase):
    def test_as_of_calendar_and_shock_stay_separate(self) -> None:
        windows = load_windows(SUPPORT, read_protocol(), read_config()["shock"])
        before = windows.origins.index(date(2026, 9, 13))
        after = windows.origins.index(date(2026, 9, 20))
        release = SUPPORT.events.index("release")
        release_dates = [
            windows.dates[fold][windows.known[fold, release, -14:].astype(bool)].tolist()
            for fold in (before, after)
        ]
        self.assertIn(date(2026, 9, 22), release_dates[0])
        self.assertNotIn(date(2026, 9, 22), release_dates[1])
        self.assertIn(date(2026, 9, 29), release_dates[1])
        shock = windows.origins.index(date(2026, 11, 15))
        self.assertEqual(windows.shock_days[shock].tolist(), [True] * 7 + [False] * 7)
        self.assertTrue(windows.known[shock, release, -13])
        self.assertFalse(windows.event_days[shock, 0])
        np.testing.assert_array_equal(windows.context[shock, :, -1], windows.history[:, windows.stops[shock] - 1])


class NaiveIntervalsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.protocol = {"horizon_days": 14, "context_days": 60, "moving_average_days": 7,
                         "residual_lookback_days": 60, "min_residuals_per_lead": 20}

    def test_unresolved_historical_forecast_errors_do_not_leak(self) -> None:
        history = np.arange(100, dtype=float)[None]
        stops = np.array([80])
        reference = naive_predictions(history, stops, self.protocol)
        history[:, 80:] = 100_000
        actual = naive_predictions(history, stops, self.protocol)
        for name in reference:
            self.assertTrue(np.isfinite(reference[name]).all())
            np.testing.assert_array_equal(reference[name], actual[name])
        np.testing.assert_allclose(actual["seasonal-naive"][0, 0, :, LEVELS.index(0.5)], np.arange(80, 94))

    def test_missing_weekday_uses_older_observation_and_sparse_residuals_are_unavailable(self) -> None:
        history = np.tile([10., 20., 30., 40., 50., 60., 70.], 12)[None]
        history[0, 63] = np.nan
        prior = naive_predictions(history, np.array([70]), self.protocol)
        self.assertEqual(prior["seasonal-naive"][0, 0, 0, LEVELS.index(0.5)], 10)
        sparse = naive_predictions(history, np.array([14]), self.protocol)
        self.assertTrue(all(np.isnan(values).all() for values in sparse.values()))
