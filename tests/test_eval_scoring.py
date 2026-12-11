import unittest

import numpy as np

from eval.scoring import score_track


class ForecastScoringTest(unittest.TestCase):
    def test_matched_mae_wql_and_interval_boundaries(self) -> None:
        levels = (.05, .10, .50, .90, .95)
        actual = np.array([[[2., 2., 6., 100., np.nan]]])
        forecast = np.broadcast_to([0., 1., 2., 6., 8.], (1, 1, 5, 5)).copy()
        rival = forecast.copy()
        rival[0, 0, 3, 0] = np.nan
        flags = np.zeros((1, 5), dtype=bool)
        scores = score_track(("tickets_total",), actual, {"one": forecast, "two": rival},
                             np.arange(5)[None], flags, flags, levels, 4)
        row = scores["7d"]["all"]["one"]["target:tickets_total"]
        self.assertEqual(row["n"], 3)
        self.assertFalse(row["conclusive"])
        self.assertAlmostEqual(row["mae"], 4 / 3)
        self.assertAlmostEqual(row["wql"], .188)
        self.assertEqual((row["coverage80"], row["width80"]), (1, 5))
        self.assertEqual((row["coverage90"], row["width90"]), (1, 8))
        self.assertEqual(row, scores["7d"]["all"]["two"]["target:tickets_total"])

    def test_event_week_does_not_mark_the_other_lead_block(self) -> None:
        actual = np.ones((2, 1, 14))
        predicted = actual[..., None]
        event = np.zeros((2, 14), dtype=bool)
        event[0, 9] = True
        dates = np.arange(14)[None] + np.array([[0], [7]])
        scores = score_track(("active_users",), actual, {"model": predicted}, dates, event,
                             np.zeros_like(event), (.5,), 1)
        self.assertEqual(scores["7d"]["known_event_week"]["model"]["track"]["n"], 0)
        self.assertEqual(scores["14d"]["known_event_week"]["model"]["track"]["n"], 7)
        self.assertEqual(scores["14d"]["known_event"]["model"]["track"]["n"], 1)
        self.assertEqual(scores["14d"]["all"]["model"]["track"]["n"], 28)

    def test_macro_does_not_hide_undefined_normalization(self) -> None:
        actual = np.array([[[0.], [50.]]])
        predicted = actual[..., None]
        flags = np.zeros((1, 1), dtype=bool)
        scores = score_track(("active_users", "mrr_proxy_usd"), actual, {"model": predicted},
                             np.array([[0]]), flags, flags, (.5,), 1)
        values = scores["7d"]["all"]["model"]
        self.assertIsNone(values["track"]["wql"])
        self.assertEqual(values["target:mrr_proxy_usd"]["wql"], 0)
