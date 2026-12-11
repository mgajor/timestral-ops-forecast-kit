"""Leakage-safe staffing thresholds and same-clock escalation policies."""

from datetime import date, datetime, time

import numpy as np

from data.calendar import DAY, UTC


def operator_threshold(context: np.ndarray, release: np.ndarray, major: np.ndarray, study: dict) -> np.ndarray:
    targets, length = context.shape
    horizon = len(release)
    limits = np.full((targets, horizon), np.nan)
    for lead in range(horizon):
        prior = context[:, (length + lead) % 7::7]
        for target, values in enumerate(prior):
            observed = values[np.isfinite(values)]
            if observed.size:
                buffer = (study["operator_major_rollout_buffer"] if major[lead] else
                          study["operator_release_buffer"] if release[lead] else study["routine_operator_buffer"])
                limits[target, lead] = observed[-1] * (1 + buffer)
    return limits


def calibrated_thresholds(raw: np.ndarray, actual: np.ndarray, major: np.ndarray, study: dict) -> np.ndarray:
    """Estimate a per-queue, per-lead correction from resolved, non-major forecasts only.

    Applies on routine/non-major days; a known major rollout retains raw p80 and an explicit review flag.
    Daily contiguous origins mean the outcome at origin index i, zero-based lead j,
    is resolved for a decision at origin r exactly when i + j < r.
    """
    adjusted = raw.copy()
    residuals = actual - raw
    _, targets, horizon = raw.shape
    for row in range(len(raw)):
        for target in range(targets):
            for lead in range(horizon):
                if major[row, lead]:
                    continue
                end = max(0, row - lead)
                prior = residuals[:end, target, lead]
                prior = prior[np.isfinite(prior) & ~major[:end, lead]]
                if prior.size < study["min_residuals"]:
                    adjusted[row, target, lead] = np.nan
                    continue
                rank = min(int(np.ceil((prior.size + 1) * study["planning_quantile"])), prior.size) - 1
                adjusted[row, target, lead] = max(0, raw[row, target, lead] + np.partition(prior, rank)[rank])
    return adjusted


def volume_alarm(history: np.ndarray, index: int, settings: dict) -> bool:
    if index < 7 * settings["matching_weekdays"]:
        return False
    prior = history[:, index - 7 * settings["matching_weekdays"]:index:7]
    votes = 0
    for current, comparable in zip(history[:, index], prior, strict=True):
        comparable = comparable[np.isfinite(comparable)]
        if np.isfinite(current) and comparable.size >= settings["min_weekdays"]:
            median = np.median(comparable)
            votes += int(median > 0 and current >= settings["volume_ratio"] * median)
    return votes >= settings["queues_required"]


def review_flags(day: date, publish: datetime, rate: float, volume: bool, announced: bool, threshold: float
                 ) -> tuple[bool, ...]:
    """Return noon and EOD flags for calendar+volume, then calendar+volume+telemetry."""
    noon = datetime.combine(day, time(12), UTC)
    close = datetime.combine(day, time.max, UTC)
    telemetry_alert = np.isfinite(rate) and rate >= threshold
    return (announced, announced or volume,
            announced or (publish <= noon and telemetry_alert),
            announced or volume or (publish <= close and telemetry_alert))


def first_delay(days: list[date], flags: list[tuple[bool, ...]], start: date, length: int,
                noon_column: int) -> int | None:
    for day, values in zip(days, flags, strict=True):
        if start <= day < start + length * DAY:
            if values[noon_column]:
                return (day - start).days * 24 + 12
            if values[noon_column + 1]:
                return (day - start).days * 24 + 24
    return None


def capacity_metrics(demand: np.ndarray, thresholds: np.ndarray, contacts_per_shift: float, study: dict) -> dict:
    capacity = np.ceil(thresholds / contacts_per_shift) * contacts_per_shift
    gap = demand - capacity
    idle = float(np.maximum(-gap, 0).mean())
    uncovered = float(np.maximum(gap, 0).mean())
    return {"n": len(demand), "threshold_coverage": float(np.mean(demand <= thresholds)),
            "staffed_coverage": float(np.mean(gap <= 0)), "idle_contacts_per_day": idle,
            "uncovered_contacts_per_day": uncovered,
            "relative_cost_per_day": study["idle_cost"] * idle + study["uncovered_cost"] * uncovered}
