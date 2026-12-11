"""Naive predictive quantiles calibrated only on errors available at each origin."""

import numpy as np

LEVELS = (0.01, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50,
          0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 0.99)


def _historical_points(history: np.ndarray, horizon: int, context_days: int, average_days: int) -> dict:
    """For stop s, point forecasts use only history strictly before index s."""
    targets, days = history.shape
    seasonal = np.full((days, targets, horizon), np.nan, dtype=np.float32)
    average = np.full_like(seasonal, np.nan)
    last = np.full((targets, 7), -1)
    weekdays = np.arange(horizon) % 7
    target_indices = np.arange(targets)[:, None]
    observed = np.isfinite(history)
    values = np.where(observed, history, 0)
    sums = np.pad(values.cumsum(axis=1, dtype=np.float64), ((0, 0), (1, 0)))
    counts = np.pad(observed.cumsum(axis=1), ((0, 0), (1, 0)))
    for stop in range(1, days):
        day = stop - 1
        last[observed[:, day], day % 7] = day
        indices = last[:, (stop + weekdays) % 7]
        seasonal[stop] = np.where(indices >= max(0, stop - context_days), history[target_indices, indices], np.nan)
        start = max(0, stop - average_days)
        n = counts[:, stop] - counts[:, start]
        average[stop] = np.divide(sums[:, stop] - sums[:, start], n,
                                  out=np.full(targets, np.nan), where=n > 0)[:, None]
    return {"seasonal-naive": seasonal, "moving-average": average}


def naive_predictions(history: np.ndarray, stops: np.ndarray, protocol: dict) -> dict[str, np.ndarray]:
    """Return (origin, target, lead, quantile). Sparse calibration is left unavailable."""
    horizon = protocol["horizon_days"]
    points_by_method = _historical_points(history, horizon, protocol["context_days"],
                                           protocol["moving_average_days"])
    forecasts = {}
    for name, points in points_by_method.items():
        quantiles = np.full((*points[stops].shape, len(LEVELS)), np.nan)
        for i, stop in enumerate(stops):
            # For lead j (zero-based), a historical stop r resolves on day r+j.
            # Its actual is usable only if r+j < the current stop.
            first_actual = max(0, stop - protocol["residual_lookback_days"])
            for lead in range(horizon):
                first_stop = max(1, first_actual - lead)
                last_stop = stop - lead
                if first_stop >= last_stop:
                    continue
                errors = history[:, first_stop + lead:stop].T - points[first_stop:last_stop, :, lead]
                for target, point in enumerate(points[stop, :, lead]):
                    if not np.isfinite(point):
                        continue
                    residuals = errors[:, target]
                    residuals = residuals[np.isfinite(residuals)]
                    if residuals.size >= protocol["min_residuals_per_lead"]:
                        quantiles[i, target, lead] = np.maximum(0, point + np.quantile(residuals, LEVELS))
        forecasts[name] = quantiles
    return forecasts
