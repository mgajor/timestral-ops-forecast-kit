"""Non-overlapping Monday-Sunday capacity replay, including pre-release history."""
import argparse
import csv
import json
from datetime import date
from pathlib import Path

import numpy as np
import torch
import yaml
from timestral import TimestralForecaster

from data.history311 import SOURCES, END
from data.nyc311 import ROOT, require_daily, read_protocol
from eval.nyc311 import DAY, Fold, METHODS, predictions_for, snapshot

DATA = ROOT / "data/history311"
CONFIG = yaml.safe_load(Path(__file__).with_name("capacity311_protocol.yaml").read_text())


def load(names):
    days, values = [], []
    for name in names:
        _, _, start, end = SOURCES[name]
        dates, counts, _ = snapshot(DATA / name, dict(source_start=start, source_end_exclusive=end))
        days.extend(dates)
        values.extend(counts)
    require_daily(days, days[0], END)
    return days, np.array(values)


def plans(base, actual, weeks, strength):
    """Only weeks through i-2 are fully reported when planning week i."""
    start = weeks + 1
    budget = base[start:].sum(axis=1, keepdims=True)
    result = {"p80": base[start:], "uniform": np.repeat(budget / 7, 7, axis=1)}
    errors = actual - base
    for name in ("fixed", "rolling"):
        rows = []
        for i in range(start, len(base)):
            stop = weeks if name == "fixed" else i - 1
            bias = errors[stop-weeks:stop].mean(axis=0)
            proposed = np.maximum(0, base[i] + strength * (bias - bias.mean()))
            rows.append(proposed * (base[i].sum() / proposed.sum()) if proposed.sum() else base[i])
        result[name] = np.stack(rows)
    for plan in result.values():
        np.testing.assert_allclose(plan.sum(axis=1), budget[:, 0], rtol=0, atol=1e-7)
        if not np.all(plan >= 0):
            raise ValueError("Invalid capacity")
    return result


def summarize(actual, policies):
    n = len(actual)
    rng = np.random.default_rng(CONFIG["seed"])
    block = CONFIG["bootstrap_block_weeks"]
    starts = rng.integers(n, size=(CONFIG["bootstrap_draws"], (n + block - 1) // block))
    indices = ((starts[..., None] + np.arange(block)) % n).reshape(len(starts), -1)[:, :n]
    baseline = np.maximum(actual - policies["p80"], 0).sum(axis=1)
    out = {}
    for name, capacity in policies.items():
        gap = np.maximum(actual - capacity, 0)
        saved = baseline - gap.sum(axis=1)
        out[name] = dict(weeks=n, uncovered=float(gap.sum()), daily=float(gap.mean()),
                         miss_pct=float((gap > 0).mean()*100), worst=float(gap.max()),
                         weekday_gap=gap.mean(axis=0).tolist(),
                         reduction_pct=float(100*saved.sum()/baseline.sum()) if baseline.sum() else None,
                         saved_per_week=float(saved.mean()),
                         interval=np.quantile(saved[indices].mean(axis=1), [.025, .975]).tolist() if n >= 26 else None)
    return out


def run(output):
    config = read_protocol()
    checkpoint = config["checkpoint"]
    torch.set_num_threads(config["threads"])
    model = TimestralForecaster.from_pretrained(checkpoint["id"], revision=checkpoint["revision"], device="cpu")
    weeks = CONFIG["calibration_weeks"]
    lag = config["reporting_lag_days"]
    output.mkdir(parents=True, exist_ok=True)
    scores = {}
    with (output / "daily.csv").open("w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["city", "model", "issue", "date", "actual", "p80", "uniform", "fixed", "rolling"])
        for city, names in (("Chicago", ["chicago"]), ("NYC", ["nyc_archive", "nyc"])):
            days, values = load(names)
            # Explicitly retrospective. Leave the release guard in the original study intact.
            folds = [Fold(days[i]-DAY, slice(i-lag-CONFIG["history_days"], i-lag), slice(i, i+7))
                     for i in range(CONFIG["history_days"]+lag, len(days)-6) if days[i].weekday() == 0]
            forecasts, actual, _ = predictions_for(model, days, values, folds, config, include_booster=False)
            scored = folds[weeks+1:]
            mondays = np.array([fold.issue + DAY for fold in scored])
            masks = {"full": mondays >= days[0], "common": mondays >= CONFIG["common_start"],
                     "post_release": mondays > checkpoint["released"],
                     "new_december": mondays > date(2026, 11, 30)}
            masks.update({str(year): np.array([d.year == year for d in mondays])
                          for year in range(mondays[0].year, mondays[-1].year+1)})
            scores[city] = {}
            for method in (METHODS[2], METHODS[0]):
                base = np.maximum(0, forecasts[method][:, :, config["quantiles"].index(.8)].astype(float))
                policies = plans(base, actual, weeks, CONFIG["strength"])
                observed = actual[weeks+1:]
                for i, fold in enumerate(scored):
                    for j, day in enumerate(days[fold.target]):
                        writer.writerow([city, method, fold.issue, day, int(observed[i, j]),
                                         *(p[i, j] for p in policies.values())])
                scores[city][method] = {name: summarize(observed[mask], {k: v[mask] for k, v in policies.items()})
                                        for name, mask in masks.items()}
                print(city, method, mondays[0], mondays[-1], flush=True)
    (output / "scores.json").write_text(json.dumps(scores, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "reports/capacity311")
    run(parser.parse_args().output_dir)
