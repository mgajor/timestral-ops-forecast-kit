import importlib.util
import unittest
from datetime import date, timedelta

import numpy as np

from data.nyc311 import DIRECTORY, read_protocol, require_daily


class SnapshotCalendarTest(unittest.TestCase):
    def test_a_missing_or_duplicate_day_is_not_zero(self):
        start = date(2026, 10, 16)
        for invalid in ([start], [start, start]):
            with self.subTest(days=invalid), self.assertRaisesRegex(ValueError, 'exactly one aggregate'):
                require_daily(invalid, start, start + timedelta(days=2))


@unittest.skipUnless(importlib.util.find_spec("sklearn"), "install the public-data dependency group")
class PublicDemandEvaluationTest(unittest.TestCase):
    def test_short_and_long_contexts_use_the_same_folds_and_publication_gap(self):
        from eval.nyc311 import rolling_folds, snapshot

        config = read_protocol()
        days, counts, _ = snapshot(DIRECTORY, config)
        short, long = (rolling_folds(days, config, history) for history in (56, 365))
        self.assertEqual(len(short), 40)
        for fast, full in zip(short, long, strict=True):
            self.assertEqual((fast.issue, fast.target, fast.fit.stop), (full.issue, full.target, full.fit.stop))
            self.assertEqual(len(counts[fast.fit]), 56)
            self.assertEqual(len(counts[full.fit]), 365)
            self.assertEqual(fast.issue - days[fast.fit.stop - 1], timedelta(days=2))
        self.assertEqual(days[short[0].target.start], config['holdout_start'])
        self.assertEqual(days[short[-1].target.stop - 1], config['holdout_end_exclusive'] - timedelta(days=1))

    def test_seasonal_errors_switch_weeks_after_seven_effective_leads(self):
        from eval.nyc311 import seasonal_quantiles

        future = seasonal_quantiles(np.arange(28), np.arange(2, 9), (.5,))
        np.testing.assert_array_equal(future[:, 0], np.arange(30, 37))

    def test_booster_train_rows_cannot_see_unresolved_targets(self):
        from eval.nyc311 import booster_examples

        history = np.arange(18)
        train, outcomes, forecast = booster_examples(history, np.arange(22) % 7, np.array([2, 3]), read_protocol())
        np.testing.assert_array_equal(outcomes, [16, 17, 17])
        np.testing.assert_array_equal(train[:, 0], [13, 13, 14])
        np.testing.assert_array_equal(forecast[:, 0], [17, 17])
        np.testing.assert_array_equal(forecast[:, -1], [2, 3])

    def test_capacity_metrics_do_not_treat_spare_capacity_as_a_miss(self):
        from eval.nyc311 import decision_scores

        metrics = decision_scores(np.array([15, 10, 6]), np.array([10, 10, 10]))
        self.assertAlmostEqual(metrics['p80_coverage'], 2 / 3)
        self.assertAlmostEqual(metrics['p80_uncovered_per_day'], 5 / 3)
        self.assertAlmostEqual(metrics['p80_spare_per_day'], 4 / 3)
        self.assertEqual(metrics['p80_uncovered_on_miss'], 5)
