"""Run the same pinned citywide demand evaluation at four history lengths in two cities."""

import argparse
import csv
import hashlib
import json
from datetime import date
from importlib.metadata import version
from pathlib import Path

import numpy as np
import torch
import yaml
from threadpoolctl import threadpool_limits
from timestral import TimestralForecaster

from data.chicago311 import DIRECTORY as CHICAGO
from data.nyc311 import DIRECTORY as NYC
from data.nyc311 import PROTOCOL as BASE_PROTOCOL
from data.nyc311 import ROOT, read_protocol
from eval.nyc311 import METHODS, booster_training_rows, predictions_for, rolling_folds, score, snapshot

PROTOCOL = Path(__file__).with_name("311_replication_protocol.yaml")


def decision(cities: dict, primary_lengths: list[int]) -> bool:
    for lengths in cities.values():
        for length in primary_lengths:
            stats = lengths[length]["all"]
            if any(method not in stats for method in METHODS):
                return False
            if not all(stats[METHODS[2]]["wql"] < stats[method]["wql"] for method in METHODS[:2]):
                return False
    return True


def run(output: Path) -> None:
    config = read_protocol() | yaml.safe_load(PROTOCOL.read_text(encoding="utf-8"))
    checkpoint = config["checkpoint"]
    levels = tuple(config["quantiles"])
    lag, horizon = config["reporting_lag_days"], config["horizon_days"]
    offsets = np.arange(lag, lag + horizon)
    min_rows = config["booster_min_leaves"] * config["booster"]["min_samples_leaf"]
    torch.set_num_threads(config["threads"])
    torch.set_num_interop_threads(1)
    model = TimestralForecaster.from_pretrained(checkpoint["id"], revision=checkpoint["revision"], device="cpu")
    output.mkdir(parents=True, exist_ok=True)
    cities, sources = {}, {}
    with (output / "311-replication-predictions.csv").open("w", encoding="utf-8", newline="") as file, \
            threadpool_limits(limits=config["threads"]):
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(("city", "history_days", "issue_date", "last_observation_date", "forecast_date", "lead", "actual",
                         "method", *(f"p{q * 100:g}" for q in levels)))
        for city, path in (("NYC", NYC), ("Chicago", CHICAGO)):
            days, counts, sources[city] = snapshot(path, config)
            lengths = cities[city] = {}
            for length in config["history_days"]:
                folds = rolling_folds(days, config, length)
                train_rows = booster_training_rows(length, offsets, config)
                predictions, actual, dates = predictions_for(model, days, counts, folds, config,
                                                             include_booster=train_rows >= min_rows)
                weekly = slice(None, None, horizon)
                window_scores = {"all": score(actual, dates, predictions, levels), "nonoverlapping":
                                 score(actual[weekly], dates[weekly], {k: p[weekly] for k, p in predictions.items()}, levels)}
                for method_scores in window_scores.values():
                    for metrics in method_scores.values():
                        metrics["threshold_loss"] = (config["shortfall_to_spare_ratio"] * metrics["p80_uncovered_per_day"]
                                                     + metrics["p80_spare_per_day"])
                lengths[length] = {**window_scores, "booster_training_rows": train_rows,
                                   "minimum_booster_training_rows": min_rows, "origins": len(folds),
                                   "nonoverlapping_origins": len(folds[weekly]), "unique_dates": int(np.unique(dates).size)}
                for row, fold in enumerate(folds):
                    for lead, day in enumerate(dates[row], 1):
                        for method, forecast in predictions.items():
                            writer.writerow((city, length, fold.issue, days[fold.fit.stop - 1], day, lead,
                                             int(actual[row, lead - 1]), method, *map(float, forecast[row, lead - 1])))
                print(f"Scored {city}: {length} history days, {len(folds)} matched origins.", flush=True)
    result = {"protocol": config, "protocol_sha256": {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                                                        for path in (BASE_PROTOCOL, PROTOCOL)}, "sources": sources,
              "dependencies": {name: version(name) for name in ("numpy", "scikit-learn", "torch", "timestral")},
              "short_history_wql_advantage_replicated": decision(cities, config["primary_history_days"]), "scores": cities}
    (output / "311-replication.json").write_text(json.dumps(result, default=date.isoformat, indent=2, allow_nan=False) + "\n",
                                                encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "reports")
    run(parser.parse_args().output_dir)
