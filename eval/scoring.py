"""Shared scoring contract for the M2 rolling-origin backtest.

:func:`score_track` converts matched rolling-origin forecasts for one track
into the score breakdown consumed by the report, the model-size matrix, and
the paired known-future ablation. Every method is scored on the identical
set of matched cells, so score differences reflect forecasts and not
bookkeeping.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import NamedTuple

import numpy as np

__all__ = ["score_track"]

LEAD_HORIZON = 14
WINDOW_LEADS = (("7d", 7), ("14d", LEAD_HORIZON))
SLICES = ("all", "ordinary", "shock", "known_event", "known_event_week")
MEDIAN_LEVEL = 0.5
# Central interval bands: (suffix, lower level, upper level).
CENTRAL_BANDS = (("80", 0.10, 0.90), ("90", 0.05, 0.95))
CHANNELS = ("tickets", "chats", "calls")
TIERS = ("free", "pro", "enterprise")
_LEVEL_TOL = 1e-9


class _SeriesStats(NamedTuple):
    """Aggregates for one target series inside one window/slice cell set."""

    k: int  # matched cells
    excluded: int  # cells of this slice dropped for every method
    wql: float | None  # normalized pinball loss; None for zero denominator
    mae: float | None  # mean absolute error of the 0.5-level (median) forecast; None when unavailable
    covered: tuple  # covered cell counts per central band; None entries for missing levels
    width_sum: tuple  # summed raw interval widths per central band; None for missing levels


def score_track(
    targets: tuple[str, ...],
    actuals: np.ndarray,
    predictions: dict[str, np.ndarray],
    dates: np.ndarray,
    event_days: np.ndarray,
    shock_days: np.ndarray,
    levels: tuple[float, ...],
    min_slice_n: int,
) -> dict:
    """Score matched forecasts for one track over windows, slices, groups, and methods.

    Parameters
    ----------
    targets:
        Target names in ``actuals``' target-axis order. Support names are
        channel totals and tier segments (``tickets_total``, ``tickets_free``,
        ...); RevOps names are e.g. ``active_users``, ``mrr_proxy_usd``,
        ``tickets_total``.
    actuals:
        Observations with shape ``(origin, target, lead=14)``. ``NaN`` marks
        an unobserved actual; observed zeros are values, never imputed here.
    predictions:
        Method name -> ``(origin, target, lead, quantile)`` array on the
        same origin/target/lead grid, quantile axis matching ``levels``.
        Any non-finite value at *any* quantile of a cell excludes that cell
        for **every** method (see joint mask below).
    dates:
        Forecast target dates, shape ``(origin, lead)``; unique within each
        origin.
    event_days, shock_days:
        Shape ``(origin, lead)`` flags. ``event_days`` is True only on dates
        with a scheduled event known at that origin; ``shock_days`` marks
        the predeclared shock period. Booleans or nonzero numbers; ``NaN``
        counts as unflagged.
    levels:
        Strictly increasing quantile levels in [0, 1] matching the
        predictions' last axis.
    min_slice_n:
        Minimum matched observations for a slice to count as conclusive.

    Returns
    -------
    ``{"7d": {slice: {method: {group: metrics}}}, "14d": ...}`` with slices
    ``all``, ``ordinary``, ``shock``, ``known_event``, ``known_event_week``
    in that order. Groups: ``track`` and ``tier:*`` macros, single-series
    ``channel:<c>`` and ``target:<name>``. Every metrics dict carries
    ``n``, ``conclusive``, ``excluded``, ``wql``, ``mae``, ``coverage80``,
    ``width80``, ``coverage90``, ``width90``; unavailable values are
    ``None``, never silently approximated or hidden. All values are plain
    Python scalars, so the result serializes to JSON as-is.

    Scoring and aggregation policies
    -------------------------------
    Observation unit and overlap.
        One observation is one series at one ``(origin, date)`` cell.
        Overlapping origins (weekly stride, 14-day horizon) share calendar
        dates; every such pair is scored and counted, so overlap is counted
        by (origin, date) and never deduplicated across origins. Dates must
        be unique within an origin. ``n`` counts matched cells (per series;
        macro ``n`` sums its members), and ``excluded`` counts the slice's
        cells dropped because the actual was unobserved or some method was
        non-finite at some quantile.

    Joint mask.
        A cell is scored only when the actual is finite and **all** methods
        are finite at **all** quantile levels of that cell. All methods are
        therefore compared on literally identical cells; a hole in one
        method's forecasts removes the cell for every method and surfaces in
        every method's ``excluded``.

    Windows.
        ``"7d"`` uses the first 7 leads, ``"14d"`` the first 14 (narrowed to
        the available leads when the harness supplies fewer). Cold
        long-horizon actuals simply drop out through the mask at both
        windows.

    Slices.
        ``all``: every cell of the window. ``shock``: cells flagged in
        ``shock_days``. ``known_event``: exactly the flagged event dates.
        ``known_event_week``: within each origin, any event at leads 1-7
        expands to that whole lead block and, independently, any event at
        leads 8-14 expands to that block; it isolates weekly event exposure
        for the paired known-future ablation. ``ordinary``: cells that are
        neither shock-flagged nor exact event dates — the complement of
        their union. The remaining slices may overlap (a shock week usually
        contains a scheduled release); only ``ordinary`` is disjoint from
        them.

    WQL.
        Per series, ``wql = 2 * total_pinball / (Q * sum(|actual|))`` over
        all matched cells and all ``Q`` quantile levels — the normalized
        form, so dollars and high-volume queues do not dominate cross-series
        averages. A zero denominator (all matched actuals exactly zero)
        yields ``wql=None`` for that series; it is surfaced, not hidden. A
        slice with no matched cells is also ``None``. Macro groups average
        the member series' normalized WQLs: a member with matched cells but
        undefined WQL makes the macro unavailable (``None``) instead of
        silently averaging the defined members away, while a member with
        zero matched cells is an absence — it contributes nothing to the
        macro mean and its dropped cells surface in ``excluded``.

    Group taxonomy.
        With support-shaped targets (any ``<channel>_<tier>`` name present):
        ``track`` is the macro over the direct channel totals only — tier
        members are never mixed in, since segment forecasts do not sum to
        total quantiles — plus ``channel:<c>`` totals, ``tier:<t>`` macros
        over the relevant segment series, and per-series
        ``target:<name>`` groups. With RevOps-shaped targets (no tier
        segments): ``track`` is the macro over all series, plus
        ``target:<name>`` groups.

    Macro aggregation.
        ``track``/``tier:*`` macro WQL is the mean of member WQLs per the
        rule above. Macro ``n`` and ``excluded`` sum over members only.
        Macro coverage is pooled: covered member cells over matched member
        cells. ``mae`` and interval widths are raw-unit metrics, reported
        only for single-series groups; macros report them as ``None`` rather
        than averaging unlike units.

    MAE.
        Mean of ``|actual - prediction|`` at the 0.5 level over matched
        cells, raw units; ``None`` when 0.5 is not in ``levels`` or no cells
        match.

    Coverage and width.
        Coverage is inclusive: ``lower <= actual <= upper``. Bands require
        their exact levels (0.10/0.90 for 80, 0.05/0.95 for 90, matched to
        1e-9); missing levels make that band's coverage/width ``None``
        rather than approximated. Widths are raw-unit upper-minus-lower
        means, single-series groups only.

    Sample rule.
        ``conclusive`` is ``n >= max(min_slice_n, 1)``; an empty slice is
        always inconclusive. Sparse slices keep their descriptive numbers:
        metrics are computed identically regardless of ``n``, and only
        ``conclusive`` flags adequacy.
    """
    targets = tuple(targets)
    levels_arr = np.asarray([float(level) for level in levels])
    actuals = np.asarray(actuals, dtype=np.float64)
    if actuals.ndim != 3:
        raise ValueError(f"actuals must be 3-D (origin, target, lead); got shape {actuals.shape}")
    n_origins, n_targets, n_leads = actuals.shape
    if n_origins == 0 or n_targets == 0 or n_leads == 0:
        raise ValueError("actuals must contain at least one origin, target, and lead")
    if len(targets) != n_targets:
        raise ValueError(f"expected {n_targets} target names for actuals; got {len(targets)}")
    if len(set(targets)) != len(targets):
        raise ValueError("target names must be unique")
    if levels_arr.size == 0:
        raise ValueError("levels must contain at least one quantile level")
    if (levels_arr < 0.0).any() or (levels_arr > 1.0).any():
        raise ValueError("quantile levels must lie in [0, 1]")
    if np.any(np.diff(levels_arr) <= 0.0):
        raise ValueError("quantile levels must be strictly increasing")

    if not isinstance(predictions, Mapping) or not predictions:
        raise ValueError("predictions must be a non-empty mapping of method name to array")
    expected = (n_origins, n_targets, n_leads, levels_arr.size)
    preds = {}
    for name, values in predictions.items():
        array = np.asarray(values, dtype=np.float64)
        if array.shape != expected:
            raise ValueError(f"predictions for method {name!r} must have shape {expected}; got {array.shape}")
        preds[name] = array

    dates_arr = np.asarray(dates)
    if dates_arr.shape != (n_origins, n_leads):
        raise ValueError(f"dates must have shape {(n_origins, n_leads)}; got {dates_arr.shape}")
    for origin in range(n_origins):
        row = dates_arr[origin].tolist()
        if len(set(row)) != n_leads:
            raise ValueError(f"dates must be unique within an origin; origin {origin} repeats a date")

    event_mask = _flag_mask(event_days, "event_days", (n_origins, n_leads))
    shock_mask = _flag_mask(shock_days, "shock_days", (n_origins, n_leads))

    if int(min_slice_n) != min_slice_n or min_slice_n < 0:
        raise ValueError("min_slice_n must be a non-negative integer")
    conclusive_min = max(int(min_slice_n), 1)

    matched = np.isfinite(actuals)
    for array in preds.values():
        matched &= np.isfinite(array).all(axis=3)

    idx_median = _level_index(levels_arr, MEDIAN_LEVEL)
    band_indices = []
    for _, low_level, high_level in CENTRAL_BANDS:
        low_index = _level_index(levels_arr, low_level)
        high_index = _level_index(levels_arr, high_level)
        band_indices.append(None if low_index is None or high_index is None else (low_index, high_index))
    band_indices = tuple(band_indices)

    slice_masks = {
        "all": np.ones((n_origins, n_leads), dtype=bool),
        "shock": shock_mask,
        "known_event": event_mask,
        "known_event_week": _event_week(event_mask),
    }
    slice_masks["ordinary"] = ~(slice_masks["shock"] | slice_masks["known_event"])

    group_defs = _group_definitions(targets)
    result = {}
    for window, full_leads in WINDOW_LEADS:
        lead_n = min(full_leads, n_leads)
        window_result = result[window] = {}
        window_mask = np.zeros((n_origins, n_leads), dtype=bool)
        window_mask[:, :lead_n] = True
        for slice_name in SLICES:
            cell = window_mask & slice_masks[slice_name]
            n_cells = int(np.count_nonzero(cell))
            slice_result = window_result[slice_name] = {}
            for method, pred in preds.items():
                series = [
                    _series_stats(pred[:, t], actuals[:, t], cell & matched[:, t],
                                  levels_arr, idx_median, band_indices, n_cells)
                    for t in range(n_targets)
                ]
                slice_result[method] = {
                    group: (
                        _macro_metrics([series[i] for i in members], conclusive_min)
                        if is_macro
                        else _single_metrics(series[members[0]], conclusive_min)
                    )
                    for group, members, is_macro in group_defs
                }
    return result


def _flag_mask(values, name: str, shape: tuple[int, int]) -> np.ndarray:
    array = np.asarray(values)
    if array.shape != shape:
        raise ValueError(f"{name} must have shape {shape}; got {array.shape}")
    if array.dtype == bool:
        return array
    try:
        numeric = array.astype(np.float64)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{name} must be boolean or numeric; got dtype {array.dtype}") from error
    return np.isfinite(numeric) & (numeric != 0.0)


def _level_index(levels: np.ndarray, wanted: float) -> int | None:
    for index, level in enumerate(levels):
        if abs(float(level) - wanted) <= _LEVEL_TOL:
            return index
    return None


def _group_definitions(targets: tuple[str, ...]):
    """``(group name, member target indices, is_macro)`` in report order."""
    index = {name: i for i, name in enumerate(targets)}
    all_indices = tuple(range(len(targets)))
    support_shaped = any(f"{channel}_{tier}" in index for channel in CHANNELS for tier in TIERS)
    if not support_shaped:
        groups = [("track", all_indices, True)]
    else:
        totals = tuple(index[f"{channel}_total"] for channel in CHANNELS if f"{channel}_total" in index)
        groups = [("track", totals if totals else all_indices, True)]
        for channel in CHANNELS:
            if f"{channel}_total" in index:
                groups.append((f"channel:{channel}", (index[f"{channel}_total"],), False))
        for tier in TIERS:
            members = tuple(index[f"{channel}_{tier}"] for channel in CHANNELS if f"{channel}_{tier}" in index)
            if members:
                groups.append((f"tier:{tier}", members, True))
    groups.extend((f"target:{name}", (index[name],), False) for name in targets)
    return groups


def _event_week(event_mask: np.ndarray) -> np.ndarray:
    """Expand exact event flags to their 7-day lead block, per origin.

    Leads 1-7 and leads 8-14 expand independently: an event at lead 3 never
    flags leads 8-14, and an event at lead 9 never flags leads 1-7.
    """
    _, n_leads = event_mask.shape
    week = np.zeros_like(event_mask)
    first_block = min(7, n_leads)
    week[:, :first_block] = event_mask[:, :first_block].any(axis=1, keepdims=True)
    if n_leads > 7:
        week[:, 7:] = event_mask[:, 7:].any(axis=1, keepdims=True)
    return week


def _series_stats(
    pred: np.ndarray, act: np.ndarray, sel: np.ndarray, levels: np.ndarray,
    idx_median: int | None, bands: tuple, n_cells: int,
) -> _SeriesStats:
    excluded = n_cells - int(np.count_nonzero(sel))
    covered = tuple(0 if band is not None else None for band in bands)
    width_sum = tuple(0.0 if band is not None else None for band in bands)
    if not sel.any():
        return _SeriesStats(0, excluded, None, None, covered, width_sum)
    y = act[sel]
    q = pred[sel]
    diff = y[:, None] - q
    pinball = float(np.where(diff >= 0.0, levels * diff, (levels - 1.0) * diff).sum())
    denominator = float(np.abs(y).sum())
    wql = 2.0 * pinball / (levels.size * denominator) if denominator > 0.0 else None
    mae = float(np.mean(np.abs(y - q[:, idx_median]))) if idx_median is not None else None
    covered = []
    width_sum = []
    for band in bands:
        if band is None:
            covered.append(None)
            width_sum.append(None)
            continue
        low, high = q[:, band[0]], q[:, band[1]]
        covered.append(int(np.count_nonzero((y >= low) & (y <= high))))
        width_sum.append(float((high - low).sum()))
    return _SeriesStats(int(y.size), excluded, wql, mae, tuple(covered), tuple(width_sum))


def _single_metrics(stats: _SeriesStats, conclusive_min: int) -> dict:
    metrics = {
        "n": stats.k,
        "conclusive": stats.k >= conclusive_min,
        "excluded": stats.excluded,
        "wql": stats.wql,
        "mae": stats.mae,
    }
    for (name, _, _), covered, width_sum in zip(CENTRAL_BANDS, stats.covered, stats.width_sum, strict=True):
        metrics[f"coverage{name}"] = covered / stats.k if covered is not None and stats.k > 0 else None
        metrics[f"width{name}"] = width_sum / stats.k if width_sum is not None and stats.k > 0 else None
    return metrics


def _macro_metrics(members: list, conclusive_min: int) -> dict:
    n = sum(stats.k for stats in members)
    defined = [stats.wql for stats in members if stats.k > 0 and stats.wql is not None]
    undefined = any(stats.k > 0 and stats.wql is None for stats in members)
    metrics = {
        "n": n,
        "conclusive": n >= conclusive_min,
        "excluded": sum(stats.excluded for stats in members),
        "wql": None if undefined or not defined else sum(defined) / len(defined),
        "mae": None,  # Raw-unit errors are not averaged across unlike series.
    }
    for band_i, (name, _, _) in enumerate(CENTRAL_BANDS):
        counts = [stats.covered[band_i] for stats in members]
        coverage = None
        if n > 0 and all(count is not None for count in counts):
            coverage = sum(counts) / n  # Pooled empirical coverage.
        metrics[f"coverage{name}"] = coverage
        metrics[f"width{name}"] = None  # Raw widths are not averaged across series.
    return metrics
