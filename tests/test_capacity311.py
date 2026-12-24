import unittest

import numpy as np

import importlib.util

if importlib.util.find_spec("sklearn"):
    from eval.capacity311 import CONFIG, load, plans


@unittest.skipUnless(importlib.util.find_spec("sklearn"), "install the public-data dependency group")
class CapacityReplay(unittest.TestCase):
    def test_unreported_week_and_future_do_not_affect_plan(self):
        base = np.full((20, 7), 100.)
        actual = base.copy()
        actual[:13, 0] += 70
        original = plans(base, actual, 13, .5)
        self.assertEqual(original["rolling"][0, 0], 130.)
        actual[13:, 1:] = 500
        revised = plans(base, actual, 13, .5)
        for key in original:
            np.testing.assert_array_equal(original[key][0], revised[key][0])
        np.testing.assert_array_equal(original["fixed"], revised["fixed"])
        self.assertLess(revised["rolling"][1, 0], original["rolling"][1, 0])

    def test_extreme_errors_preserve_weekly_budget(self):
        rng = np.random.default_rng(311)
        base = rng.uniform(0, 100, (50, 7))
        base[-1] = 0
        actual = rng.uniform(0, 10000, base.shape)
        for policy in plans(base, actual, 13, .5).values():
            self.assertTrue((policy >= 0).all())
            np.testing.assert_allclose(policy.sum(axis=1), base[14:].sum(axis=1), atol=1e-8)

    def test_daily_sources_match(self):
        for names in [["nyc_archive", "nyc"], ["chicago"]]:
            dates, values = load(names)
            self.assertEqual(len(dates), len(values))
            self.assertIn(CONFIG["common_start"], dates)
            self.assertEqual(dates[-1].weekday(), 6)
