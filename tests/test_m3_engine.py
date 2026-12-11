import unittest
from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch

import numpy as np

from data.schema import SUPPORT_TARGETS, read_config
from service.contracts import ForecastError, ForecastRequest
from service.engine import ForecastEngine
from service.workflow import run_forecast

ORIGIN = date(2026, 11, 16)


def request(context, *, horizon=7, **options):
    length = np.shape(context)[-1]
    dates = [ORIGIN - timedelta(days=length - 1 - i) for i in range(length)]
    values = {"as_of": ORIGIN, "dates": dates, "context": context, "horizon": horizon, **options}
    return ForecastRequest.model_validate(values)


def codes(result):
    return {warning["code"] for warning in result["warnings"]}


class ForecastGuardrailsTest(unittest.TestCase):
    def setUp(self):
        self.engine = ForecastEngine("5M", "cpu")

    def test_short_context_returns_only_median_or_no_forecast(self):
        result = self.engine.forecast(request([12, 14, 11, 9, 10, 7, 8]))
        self.assertEqual(result["method"], "seasonal_naive")
        self.assertEqual(result["quantile_levels"], [0.5])
        self.assertEqual(result["median"], [[[12, 14, 11, 9, 10, 7, 8]]])
        self.assertIn("short_context", codes(result))
        self.assertIn("intervals_unavailable", codes(result))
        with self.assertRaises(ForecastError) as error:
            self.engine.forecast(request([7, 8]))
        self.assertEqual(error.exception.code, "no_usable_forecast")

    def test_stale_target_rejected_even_if_another_target_is_fresh(self):
        context = [[[4] * 7, [1] * 3 + [None] * 4]]
        with self.assertRaises(ForecastError) as error:
            self.engine.forecast(request(context, target_names=["fresh", "old"]))
        self.assertEqual(error.exception.code, "stale_data")
        self.assertIn("old", error.exception.payload()["error"]["message"])

    def test_missing_covariates_do_not_answer_a_scenario(self):
        result = self.engine.forecast(request([10] * 75, scenario="Release", past_covariates=[1] * 75))
        self.assertFalse(result["scenario_supported"])
        self.assertEqual(result["method"], "seasonal_naive")
        self.assertEqual(len(result["quantile_levels"]), 21)
        self.assertIn("missing_required_covariates", codes(result))
        result = self.engine.forecast(request([10] * 75, known_covariates=[0] * 82))
        self.assertIn("missing_optional_covariates", codes(result))
        self.assertEqual(result["method"], "seasonal_naive")

    def test_checkpoint_failure_is_labeled_and_reports_readiness(self):
        payload = request([10] * 75, past_covariates=[1] * 75, known_covariates=[0] * 82)
        self.assertEqual(self.engine.health()["model_status"], "cold")
        with patch("service.engine.TimestralForecaster.from_pretrained", side_effect=OSError):
            result = self.engine.forecast(payload)
        self.assertIn("checkpoint_unavailable", codes(result))
        self.assertEqual(result["method"], "seasonal_naive")
        self.assertIsNone(result["model_id"])
        self.assertEqual(self.engine.health()["model_status"], "unavailable")

    def test_review_only_uses_observed_published_signals(self):
        noon = datetime(2026, 11, 16, 12, tzinfo=timezone.utc)
        signals = {"telemetry": {"observed_at": noon, "published_at": noon + timedelta(days=1), "error_rate": .07},
                   "major_rollout_dates": [ORIGIN + timedelta(days=3)]}
        later = self.engine.forecast(request([10] * 7, signals=signals))
        self.assertIn("telemetry_not_available", codes(later))
        self.assertEqual(later["review_dates"], ["2026-11-19"])
        signals["telemetry"]["published_at"] = noon
        fresh = self.engine.forecast(request([10] * 7, signals=signals))
        self.assertIn("telemetry_anomaly", codes(fresh))
        self.assertEqual(fresh["review_dates"], fresh["dates"])
        signals["telemetry"]["observed_at"] = noon - timedelta(days=1)
        stale = self.engine.forecast(request([10] * 7, signals=signals))
        self.assertIn("stale_telemetry", codes(stale))
        self.assertEqual(stale["review_dates"], later["review_dates"])

    def test_intraday_payload_cannot_include_closed_day_observations(self):
        noon = datetime(2026, 11, 16, 12, tzinfo=timezone.utc)
        with self.assertRaises(ForecastError) as error:
            self.engine.forecast(request([10] * 8, issued_at=noon))
        self.assertEqual(error.exception.code, "invalid_request")
        signal = {"telemetry": {"observed_at": noon, "published_at": noon + timedelta(minutes=1), "error_rate": .07}}
        result = self.engine.forecast(request([10] * 7 + [None], issued_at=noon, signals=signal))
        self.assertFalse(result["review_required"])
        self.assertIn("telemetry_not_available", codes(result))

    def test_major_rollout_and_fresh_anomaly_do_not_recommend_shift_changes(self):
        staffing = read_config()["demo"]["staffing"]
        context = [[[100] * 75 for _ in SUPPORT_TARGETS]]
        signals = {"major_rollout_dates": [ORIGIN + timedelta(days=1)]}
        values = np.broadcast_to(500., (1, 3, 7, 3))
        args = dict(target_names=SUPPORT_TARGETS, staffing=staffing, signals=signals,
                    past_covariates=[1] * 75, known_covariates=[0] * 82)
        with patch.object(self.engine, "_inference", return_value=(values, (.5, .8, .9))):
            plan = run_forecast(self.engine, request(context, **args))["staffing_plan"]
            self.assertEqual(plan["status"], "review_required")
            self.assertIsNone(plan["days"][0]["queues"][0]["recommended_shifts"])
            self.assertGreater(plan["days"][1]["queues"][0]["recommended_shifts"], 0)
            noon = datetime(2026, 11, 16, 12, tzinfo=timezone.utc)
            signals["telemetry"] = {"observed_at": noon, "published_at": noon, "error_rate": .07}
            plan = run_forecast(self.engine, request(context, **args))["staffing_plan"]
            self.assertTrue(all(q["recommended_shifts"] is None for day in plan["days"] for q in day["queues"]))

    def test_quantiled_fallback_cannot_recommend_shifts_for_release(self):
        staffing = read_config()["demo"]["staffing"]
        request_data = request([[[100] * 75] * 3], target_names=SUPPORT_TARGETS, staffing=staffing,
                               scenario="Release", past_covariates=[1] * 75)
        result = run_forecast(self.engine, request_data)
        self.assertEqual(len(result["quantile_levels"]), 21)
        self.assertEqual(result["staffing_plan"]["status"], "unavailable")
        self.assertIsNone(result["staffing_plan"]["days"][0]["queues"][0]["recommended_shifts"])

    def test_invalid_alignment_rejected_instead_of_falling_back(self):
        with self.assertRaises(ForecastError) as error:
            self.engine.forecast(request([10] * 7, known_covariates=[0] * 7))
        self.assertEqual(error.exception.code, "invalid_request")

    def test_context_is_truncated_but_full_horizon_is_passed_through(self):
        class InferenceProbe(ForecastEngine):
            def _inference(self, context, past, known, horizon):
                if (context.shape, past.shape, known.shape, horizon) != ((1, 1, 32768), (1, 1, 32768),
                                                                       (1, 1, 33793), 1025):
                    raise AssertionError("context or known-covariate alignment was lost")
                return np.repeat(context[..., -1:, None], horizon, axis=-2), (.5,)

        payload = request([0] * 32768 + [42], past_covariates=[0] * 32769,
                          known_covariates=[0] * (32769 + 1025), horizon=1025)
        result = InferenceProbe("5M").forecast(payload)
        self.assertEqual(result["median"], [[[42] * 1025]])
        self.assertEqual(result["dates"][-1], (ORIGIN + timedelta(days=1025)).isoformat())
