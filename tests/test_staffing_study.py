import unittest
from datetime import date, datetime, timezone

import numpy as np

from eval.staffing_policy import calibrated_thresholds, capacity_metrics, first_delay, review_flags


class StaffingReplayTest(unittest.TestCase):
    def test_calibration_uses_only_resolved_errors_for_each_lead(self):
        raw = np.full((5, 1, 2), 10.)
        actual = raw.copy()
        actual[2:, :, 1] = 1000
        major = np.zeros((5, 2), dtype=bool)
        result = calibrated_thresholds(raw, actual, major, {"min_residuals": 2, "planning_quantile": .8})
        self.assertTrue(np.isnan(result[2, 0, 1]))
        self.assertEqual(result[3, 0, 1], 10.)  # Origin 2's lead-2 actual is not resolved yet.
        self.assertEqual(result[4, 0, 1], 1000.)
        major[4, 1] = True
        result = calibrated_thresholds(raw, actual, major, {"min_residuals": 2, "planning_quantile": .8})
        self.assertEqual(result[4, 0, 1], 10.)  # Explicitly review the raw scenario, not the calibrated routine rule.

    def test_telemetry_respects_publication_and_volume_waits_for_close(self):
        day = date(2026, 6, 22)
        after_noon = datetime(2026, 6, 22, 13, tzinfo=timezone.utc)
        flags = review_flags(day, after_noon, .05, False, False, .03)
        self.assertEqual(flags, (False, False, False, True))
        self.assertIsNone(first_delay([day], [flags], day, 1, 0))
        self.assertEqual(first_delay([day], [flags], day, 1, 2), 24)
        at_noon = after_noon.replace(hour=12)
        flags = review_flags(day, at_noon, .05, True, False, .03)
        self.assertEqual(first_delay([day], [flags], day, 1, 0), 24)
        self.assertEqual(first_delay([day], [flags], day, 1, 2), 12)

    def test_rounded_capacity_can_cover_more_than_threshold(self):
        result = capacity_metrics(np.array([59, 65]), np.array([55, 55]), 30, {"idle_cost": 1, "uncovered_cost": 4})
        self.assertEqual((result["threshold_coverage"], result["staffed_coverage"]), (0, .5))
        self.assertEqual((result["idle_contacts_per_day"], result["uncovered_contacts_per_day"]), (.5, 2.5))
        self.assertEqual(result["relative_cost_per_day"], 10.5)
