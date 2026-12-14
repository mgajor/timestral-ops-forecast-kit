"""Score pinned zero-shot, weekday naive, and boosted quantiles on NYC 311 demand."""

import argparse
import csv
import hashlib
import json
from dataclasses import dataclass
from datetime import date, timedelta
from importlib.metadata import version
from pathlib import Path

import numpy as np
import torch
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits
from timestral import TimestralForecaster

from data.nyc311 import DIRECTORY, FIELDS, PROTOCOL, ROOT, read_protocol, require_daily
from eval.scoring import score_track

DAY = timedelta(days=1)
METHODS = ("Seasonal naive", "Boosted quantiles", "Timestral 5M")


@dataclass(frozen=True)
class Fold:
    issue: date
    fit: slice
    target: slice


def rolling_folds(days: list[date], config: dict, history_days: int) -> list[Fold]:
    start = days.index(config["holdout_start"])
    end = min((config["holdout_end_exclusive"] - days[0]).days, len(days))
    horizon, lag = config["horizon_days"], config["reporting_lag_days"]
    if days[start] <= config["checkpoint"]["released"] or start - lag < history_days or end - start < horizon:
        raise ValueError("Need full dated history and a full post-release holdout window.")
    return [Fold(days[first] - DAY, slice(first - lag - history_days, first - lag), slice(first, first + horizon))
            for first in range(start, end - horizon + 1)]


def seasonal_quantiles(history: np.ndarray, offsets: np.ndarray, levels: tuple) -> np.ndarray:
    """Calibrate the same-weekday point rule using only matching-lead resolved errors."""
    result = []
    for offset in offsets:
        prior_weeks = 7 * (offset // 7 + 1)
        errors = history[prior_weeks:] - history[:-prior_weeks]
        result.append(history[-7 + offset % 7] + np.quantile(errors, levels))
    return np.maximum(0, np.stack(result))


def _history_features(history: np.ndarray, stops: np.ndarray, config: dict) -> np.ndarray:
    lags = history[stops[:, None] - 1 - np.array(config["history_lags"])]
    mean_days = config["history_mean_days"]
    means = history[stops[:, None] - np.arange(1, mean_days + 1)].mean(axis=1)
    return np.column_stack((lags, means))


def booster_examples(history: np.ndarray, weekdays: np.ndarray, offsets: np.ndarray, config: dict
                     ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Train rows are pseudo-origins whose targets resolved within the history slice."""
    length = len(history)
    warmup = _booster_warmup(config)
    stops, lead = np.meshgrid(np.arange(warmup, length), offsets, indexing="ij")
    valid = stops + lead < length
    stops, lead = stops[valid], lead[valid]
    targets = stops + lead
    calendar = np.eye(7)[weekdays]
    train = np.column_stack((_history_features(history, stops, config), calendar[targets], lead))
    score = np.column_stack((_history_features(history, np.full(len(offsets), length), config),
                            calendar[length + offsets], offsets))
    return train, history[targets], score


def booster_training_rows(history_days: int, offsets: np.ndarray, config: dict) -> int:
    warmup = _booster_warmup(config)
    return int(np.maximum(0, history_days - warmup - offsets).sum())


def _booster_warmup(config: dict) -> int:
    return max(max(config["history_lags"]) + 1, config["history_mean_days"])


def boosted_quantiles(history: np.ndarray, weekdays: np.ndarray, offsets: np.ndarray, levels: tuple,
                      config: dict) -> np.ndarray:
    train, actual, score = booster_examples(history, weekdays, offsets, config)
    predictions = np.stack([
        HistGradientBoostingRegressor(loss="quantile", quantile=level, early_stopping=False, **config["booster"])
        .fit(train, actual).predict(score) for level in levels
    ], axis=-1)
    # Independently fit quantiles can cross; rearrange monotonically before scoring.
    return np.maximum(0, np.sort(predictions, axis=-1))


def snapshot(directory: Path, config: dict) -> tuple[list[date], np.ndarray, dict]:
    metadata = json.loads((directory / "snapshot.json").read_text(encoding="utf-8"))
    data = directory / "daily.csv"
    if hashlib.sha256(data.read_bytes()).hexdigest() != metadata["sha256"]:
        raise ValueError("Public-data snapshot checksum does not match daily.csv.")
    with data.open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError("NYC 311 snapshot must contain only date and requests.")
        rows = list(reader)
    days = [date.fromisoformat(row["date"]) for row in rows]
    require_daily(days, config["source_start"], config["source_end_exclusive"])
    counts = np.array([int(row["requests"]) for row in rows], dtype=np.float32)
    if (counts <= 0).any():
        raise ValueError("Nonpositive citywide aggregate: check source completeness before scoring.")
    return days, counts, metadata


def predictions_for(model: TimestralForecaster, days: list[date], counts: np.ndarray,
                    folds: list[Fold], config: dict, *, include_booster: bool = True
                    ) -> tuple[dict, np.ndarray, np.ndarray]:
    horizon, lag = config["horizon_days"], config["reporting_lag_days"]
    levels = tuple(config["quantiles"])
    offsets = np.arange(lag, lag + horizon)
    weekdays = np.array([day.weekday() for day in days])
    histories = np.stack([counts[fold.fit] for fold in folds])
    calendars = [weekdays[fold.fit.start:fold.target.stop] for fold in folds]
    timestral = []
    level_idx = [model.quantile_levels.index(level) for level in levels]
    for i in range(0, len(histories), 8):
        calendar = np.eye(7, dtype=np.float32)[np.stack(calendars[i:i + 8])].transpose(0, 2, 1)
        forecast = model.forecast(histories[i:i + 8], prediction_length=lag + horizon, known_covariates=calendar)
        timestral.append(np.take(forecast.quantiles.cpu().numpy()[:, 0, lag:], level_idx, axis=-1))
    predictions = {METHODS[0]: np.stack([seasonal_quantiles(history, offsets, levels) for history in histories])}
    if include_booster:
        predictions[METHODS[1]] = np.stack([boosted_quantiles(history, weekdays, offsets, levels, config)
                                            for history, weekdays in zip(histories, calendars, strict=True)])
    predictions[METHODS[2]] = np.concatenate(timestral)
    actual = np.stack([counts[fold.target] for fold in folds])
    dates = np.array([days[fold.target] for fold in folds], dtype="datetime64[D]")
    if any(array.shape != (*actual.shape, len(levels)) or not np.isfinite(array).all()
           for array in predictions.values()):
        raise ValueError("Every method must supply finite quantiles for every matched origin and lead.")
    return predictions, actual, dates


def decision_scores(actual: np.ndarray, threshold: np.ndarray) -> dict:
    gap = actual - threshold
    uncovered, idle = np.maximum(0, gap), np.maximum(0, -gap)
    return {"p80_coverage": float(np.mean(gap <= 0)), "p80_uncovered_per_day": float(np.mean(uncovered)),
            "p80_spare_per_day": float(np.mean(idle)),
            "p80_uncovered_on_miss": float(np.mean(gap[gap > 0])) if (gap > 0).any() else None}


def score(actual: np.ndarray, dates: np.ndarray, predictions: dict, levels: tuple) -> dict:
    flags = np.zeros_like(actual, dtype=bool)
    groups = score_track(("requests",), actual[:, None, :], {k: p[:, None, :, :] for k, p in predictions.items()},
                         dates, flags, flags, levels, min_slice_n=1)["7d"]["all"]
    return {method: {**groups[method]["target:requests"], **decision_scores(actual, forecast[..., levels.index(.8)])}
            for method, forecast in predictions.items()}


def run(directory: Path, output: Path) -> None:
    config = read_protocol()
    days, counts, metadata = snapshot(directory, config)
    checkpoint = config["checkpoint"]
    torch.set_num_threads(config["threads"])
    torch.set_num_interop_threads(1)
    model = TimestralForecaster.from_pretrained(checkpoint["id"], revision=checkpoint["revision"], device="cpu")
    levels = tuple(config["quantiles"])
    output.mkdir(parents=True, exist_ok=True)
    scores = {}
    with (output / "nyc311-predictions.csv").open("w", encoding="utf-8", newline="") as file, \
            threadpool_limits(limits=config["threads"]):
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(("history_days", "issue_date", "last_observation_date", "forecast_date", "lead", "actual",
                         "method", *(f"p{q * 100:g}" for q in levels)))
        for length in config["history_days"]:
            folds = rolling_folds(days, config, length)
            predictions, actual, dates = predictions_for(model, days, counts, folds, config)
            subset = slice(None, None, config["horizon_days"])
            scores[length] = {"all": score(actual, dates, predictions, levels),
                              "nonoverlapping": score(actual[subset], dates[subset],
                                                      {key: value[subset] for key, value in predictions.items()}, levels),
                              "origins": len(folds), "nonoverlapping_origins": len(folds[subset]),
                              "unique_dates": int(np.unique(dates).size)}
            for row, fold in enumerate(folds):
                for lead, day in enumerate(dates[row], 1):
                    for method, forecast in predictions.items():
                        writer.writerow((length, fold.issue, days[fold.fit.stop - 1], day, lead, int(actual[row, lead - 1]),
                                         method, *map(float, forecast[row, lead - 1])))
    results = {"protocol": config, "protocol_sha256": hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
               "snapshot": metadata, "dependencies": {k: version(k) for k in ("numpy", "scikit-learn", "torch", "timestral")},
               "scores": scores}
    (output / "nyc311-transfer.json").write_text(json.dumps(results, default=date.isoformat, indent=2, allow_nan=False) + "\n",
                                               encoding="utf-8")
    print(f"Wrote NYC 311 scores and scored predictions to {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot-dir", type=Path, default=DIRECTORY)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "reports")
    args = parser.parse_args()
    run(args.snapshot_dir, args.output_dir)
