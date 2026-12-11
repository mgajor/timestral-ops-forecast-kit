"""CPU-first inference, history-only degradation, and review routing."""

import os
from datetime import datetime, time
from threading import Lock

import numpy as np
from huggingface_hub.errors import HfHubHTTPError, LocalEntryNotFoundError
from safetensors import SafetensorError
from timestral import TimestralForecaster

from data.calendar import DAY, UTC
from eval.staffing_data import read_study
from eval.staffing_policy import volume_alarm
from service.contracts import CONTEXT_LIMIT, MAX_HORIZON, QUANTILES, ForecastError, ForecastRequest

CHECKPOINTS = {
    "5M": "bdd20cfc15a3fea0e4cb5ccef37f8d3ca7aa335f",
    "28M": "49b26409ac87b5935539a5d8ffe7f397b720db47",
    "123M": "5a147287addda85f6acd8da3fb8858fe9af7e8f7",
    "209M": "9874d252ab0aae16f7f7c999f98f98d6ad7d8365",
}
MIN_CONTEXT = 32
MAX_OBSERVATION_AGE = 2
MIN_RESIDUALS = 30
RESIDUAL_LOOKBACK = 365
_MODEL_FAILURES = (OSError, ValueError, RuntimeError, HfHubHTTPError, LocalEntryNotFoundError, SafetensorError)


def _warning(code: str, message: str) -> dict:
    return {"code": code, "message": message}


def _seasonal(context: np.ndarray, horizon: int) -> tuple[np.ndarray, tuple[float, ...]]:
    """Use recent matching weekdays; estimate bands only from resolved errors per lead."""
    length = context.shape[-1]
    data = context.reshape(-1, length)
    index = np.arange(length)
    previous = np.full(data.shape, -1, dtype=int)
    for weekday in range(7):
        observed = np.isfinite(data[:, weekday::7])
        indices = index[weekday::7]
        previous[:, weekday::7] = np.maximum.accumulate(np.where(observed, indices, -1), axis=1)
    if length < 7 or (previous[:, -7:] < 0).any():
        raise ForecastError("no_usable_forecast", "History cannot supply a recent observation for every weekday.",
                            "Provide at least one observed value per weekday for each target.")
    latest = previous[:, -7:][:, np.arange(horizon) % 7]
    median = np.take_along_axis(data, latest, axis=1)
    raw = median.reshape(*context.shape[:2], horizon, 1)
    # For lead l (one-based), the latest same weekday at issuance is k weeks back.
    bands = np.empty((*median.shape, len(QUANTILES)))
    for lead in range(horizon):
        offset = 7 * (lead // 7 + 1)
        start = max(offset, length - RESIDUAL_LOOKBACK)
        if length - start < MIN_RESIDUALS:
            return raw, (0.5,)
        prev = previous[:, start - offset:length - offset]
        old = np.take_along_axis(data, prev, axis=1)
        errors = data[:, start:] - np.where(prev >= 0, old, np.nan)
        if (np.isfinite(errors).sum(axis=1) < MIN_RESIDUALS).any():
            return raw, (0.5,)
        bands[:, lead, :] = median[:, lead, None] + np.nanquantile(errors, QUANTILES, axis=1).T
    nonnegative = ~np.any(data < 0, axis=1)
    bands[nonnegative] = np.maximum(0, bands[nonnegative])
    return bands.reshape(*context.shape[:2], horizon, len(QUANTILES)), QUANTILES


class ForecastEngine:
    def __init__(self, size: str | None = None, device: str | None = None):
        self.size = (size or os.environ.get("TIMESTRAL_MODEL", "28M")).upper()
        if self.size not in CHECKPOINTS:
            raise ValueError(f"TIMESTRAL_MODEL must be one of {', '.join(CHECKPOINTS)}")
        self.device = device or os.environ.get("TIMESTRAL_DEVICE", "cpu")
        self.model_id = f"mistralai/Timestral-{self.size}"
        self.revision = CHECKPOINTS[self.size]
        self._model = None
        self._load_error = False
        self._lock = Lock()
        self._alert_settings = read_study()["alerts"]

    def health(self) -> dict:
        return {"status": "degraded" if self._load_error else "ok",
                "model_status": "ready" if self._model is not None else "unavailable" if self._load_error else "cold"}

    def info(self) -> dict:
        return {**self.health(), "model_id": self.model_id, "revision": self.revision, "device": self.device,
                "context_limit": CONTEXT_LIMIT, "min_observations_per_target": MIN_CONTEXT,
                "max_observation_age_days": MAX_OBSERVATION_AGE, "max_horizon": MAX_HORIZON,
                "native_horizon": 1024, "quantile_levels": QUANTILES}

    def _inference(self, context, past, known, horizon):
        with self._lock:
            if self._model is None:
                try:
                    self._model = TimestralForecaster.from_pretrained(self.model_id, revision=self.revision,
                                                                     device=self.device, max_context=CONTEXT_LIMIT)
                except _MODEL_FAILURES:
                    self._load_error = True
                    raise ForecastError("checkpoint_unavailable", "The configured checkpoint could not load.",
                                        "Check the cache, network, and configured device.") from None
                self._load_error = False
            forecast = self._model.forecast(context, prediction_length=horizon, past_covariates=past,
                                            known_covariates=known)
            return forecast.quantiles.cpu().numpy(), forecast.quantile_levels

    def forecast(self, request: ForecastRequest) -> dict:
        try:
            context, past, known = request.arrays()
        except ValueError as error:
            raise ForecastError("invalid_request", str(error), "Align dates, targets, and covariates with context.") from None
        horizon = request.horizon
        dates = [request.as_of + DAY * (i + 1) for i in range(horizon)]
        if request.dates[-1] != request.as_of:
            raise ForecastError("stale_data", "Context must include a dated row for the forecast origin.",
                                "Refresh the daily source and align covariates with the requested origin.")
        context = context[..., -CONTEXT_LIMIT:]
        valid = np.isfinite(context)
        names = request.target_names or [f"target_{i + 1}" for i in range(context.shape[1])]
        recent = valid[..., -(MAX_OBSERVATION_AGE + 1):].any(axis=-1)
        if not recent.all():
            stale = ", ".join(f"batch {batch + 1}: {names[var]}" for batch, var in np.argwhere(~recent))
            raise ForecastError("stale_data", f"No recent observation for {stale}.",
                                "Refresh each target. A newer timestamp or data in another queue does not make it fresh.")
        last = context.shape[-1] - 1 - valid[..., ::-1].argmax(axis=-1)
        last_dates = [[(request.as_of - DAY * int(context.shape[-1] - 1 - i)).isoformat() for i in row] for row in last]
        warnings: list[dict] = []
        if (valid.sum(axis=-1) < MIN_CONTEXT).any():
            warnings.append(_warning("short_context", f"Timestral requires {MIN_CONTEXT} observed days per target."))
        if known is None or not np.isfinite(known[..., -horizon:]).all():
            code = "missing_required_covariates" if request.scenario else "missing_optional_covariates"
            warnings.append(_warning(code, "Known-future covariates must cover every forecast date; missing is not zero."))
        if past is None or not np.isfinite(past[..., -CONTEXT_LIMIT:]).any(axis=-1).all():
            warnings.append(_warning("missing_optional_covariates", "Past covariate rows must contain observations."))

        review_dates, review_all = self._review(request, context, dates, warnings)
        method = "timestral"
        if not any(item["code"] in {"short_context", "missing_required_covariates", "missing_optional_covariates"}
                   for item in warnings):
            try:
                values, levels = self._inference(context, past[..., -CONTEXT_LIMIT:],
                                                 known[..., -(CONTEXT_LIMIT + horizon):], horizon)
                if not np.isfinite(values).all():
                    raise RuntimeError("non-finite quantiles")
            except ForecastError as error:
                warnings.append(_warning(error.code, str(error)))
                method = "seasonal_naive"
            except _MODEL_FAILURES:
                warnings.append(_warning("inference_unavailable", "Timestral could not produce usable quantiles."))
                method = "seasonal_naive"
        else:
            method = "seasonal_naive"
        if method == "seasonal_naive":
            values, levels = _seasonal(context, horizon)
            warnings.append(_warning("history_only", "Seasonal naive uses history only; it cannot answer a release scenario."))
            if len(levels) == 1:
                warnings.append(_warning("intervals_unavailable", "Too few resolved errors for comparable prediction bands."))
        warnings.append(_warning("unplanned_shocks_excluded", "Forecasts do not anticipate unobserved incidents; review unusual weeks."))
        return {"method": method, "model_id": self.model_id if method == "timestral" else None,
                "model_revision": self.revision if method == "timestral" else None, "as_of": request.as_of.isoformat(),
                "issued_at": (request.issued_at or datetime.combine(request.as_of, time.max, UTC)).isoformat(),
                "dates": [day.isoformat() for day in dates], "target_names": names, "last_observation_dates": last_dates,
                "median": values[..., levels.index(0.5)].tolist(), "quantile_levels": list(levels),
                "quantiles": values.tolist(), "warnings": warnings, "review_required": review_all or bool(review_dates),
                "review_dates": [day.isoformat() for day in dates if review_all or day in review_dates],
                "scenario": request.scenario, "scenario_supported": method == "timestral"}

    def _review(self, request, context, dates, warnings):
        signals = request.signals
        if signals is None:
            return set(), False
        review_dates = set(signals.major_rollout_dates).intersection(dates)
        if review_dates:
            warnings.append(_warning("major_rollout", "Announced major rollout: review before changing staffing."))
        review_all = False
        telemetry = signals.telemetry
        close = datetime.combine(request.as_of, time.max, UTC)
        cutoff = request.issued_at or close
        if telemetry is not None:
            if telemetry.published_at > cutoff:
                warnings.append(_warning("telemetry_not_available", "Telemetry was not published at the forecast origin."))
            elif telemetry.observed_at.astimezone(UTC).date() < request.as_of:
                warnings.append(_warning("stale_telemetry", "Telemetry is from an earlier UTC day and was not used."))
            elif telemetry.error_rate >= self._alert_settings["telemetry_threshold"]:
                review_all = True
                warnings.append(_warning("telemetry_anomaly", "Fresh error-rate telemetry crossed the review threshold."))
        if signals.check_closed_volume and cutoff < close:
            warnings.append(_warning("closed_volume_not_available", "The origin day's final volume is not available yet."))
        elif signals.check_closed_volume and volume_alarm(context[0], context.shape[-1] - 1, self._alert_settings):
            review_all = True
            warnings.append(_warning("volume_anomaly", "Closed-day volume exceeded the recent weekday baseline."))
        return review_dates, review_all
