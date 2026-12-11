"""Compare staffing decisions and escalation timing on two fresh synthetic histories."""

import argparse
import csv
import json
from datetime import datetime, time, timedelta
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

import numpy as np
import torch
from timestral import TimestralForecaster

from data.calendar import SUPPORT_EVENTS, UTC, read_calendar, snapshot
from data.schema import CHANNELS, DATA_DIR, read_config
from eval.inputs import load_windows, read_protocol
from eval.staffing_data import TRACK, generate_study, publish_inputs, read_study, telemetry
from eval.staffing_policy import (calibrated_thresholds, capacity_metrics, first_delay, operator_threshold,
                                  review_flags, volume_alarm)

REPORT_DIR = DATA_DIR.parent / "reports"
METHODS = ("Operator-style rule", "Raw 5M p80", "Calibrated 5M p80")


def _in_period(days: np.ndarray, periods: list) -> np.ndarray:
    result = np.zeros(days.shape, dtype=bool)
    for start, length, *_ in periods:
        first = np.datetime64(start)
        result |= (first <= days) & (days < first + np.timedelta64(length, "D"))
    return result


def replay_seed(model, study: dict, seed: int, directory: Path, publish_dir: Path) -> tuple[list, dict]:
    config = generate_study(study, seed, directory)
    publish_inputs(publish_dir / f"support-{seed}.csv", directory, seed, study)
    copyfile(directory / "event_calendar.csv", publish_dir / f"event-calendar-{seed}.csv")
    windows = load_windows(TRACK, {"holdout_start": study["calibration_start"], "stride_days": 1,
                                  "context_days": study["context_days"], "horizon_days": study["horizon_days"]},
                           config["shock"], directory)
    horizon = study["horizon_days"]
    major = windows.known[:, -1, -horizon:].astype(bool)
    release = windows.known[:, SUPPORT_EVENTS.index("release"), -horizon:].astype(bool)
    # Outcome labels select evaluation slices only. They are not policy inputs.
    surprise = _in_period(windows.dates, study["surprises"])
    raw = np.concatenate([
        model.forecast(windows.context[i:i + 8], prediction_length=horizon, past_covariates=windows.past[i:i + 8],
                       known_covariates=windows.known[i:i + 8]).quantile(study["planning_quantile"]).numpy()
        for i in range(0, len(windows.origins), 8)
    ])
    operator = np.stack([operator_threshold(ctx, rel, roll, study)
                         for ctx, rel, roll in zip(windows.context, release, major, strict=True)])
    calibrated = calibrated_thresholds(raw, windows.actuals, major, study)
    holdout = ((np.datetime64(study["holdout_start"]) <= windows.dates)
               & (windows.dates <= np.datetime64(study["holdout_end"])))
    matched = np.isfinite(windows.actuals) & np.isfinite(raw) & np.isfinite(operator) & np.isfinite(calibrated)
    rows = []
    for lead in study["score_leads"]:
        j = lead - 1
        for regime, membership in (("routine", ~major & ~surprise), ("major rollout", major & ~surprise),
                                   ("surprise", surprise & ~major)):
            for i, channel in enumerate(CHANNELS):
                use = matched[:, i, j] & holdout[:, j] & membership[:, j]
                rows.extend((seed, str(windows.dates[row, j]), lead, channel, regime,
                             float(windows.actuals[row, i, j]), float(operator[row, i, j]),
                             float(raw[row, i, j]), float(calibrated[row, i, j])) for row in np.flatnonzero(use))

    # Calendar + closed-day volume and the same rule plus telemetry run at the same replay ticks.
    first = study["holdout_start"]
    days = [first + timedelta(days=i) for i in range((study["holdout_end"] - first).days + 1)]
    dataset_dates = [config["start"] + timedelta(days=i) for i in range(config["days"])]
    rates, published = telemetry(study, seed, dataset_dates)
    truth = _in_period(np.array(days, dtype="datetime64[D]"), study["surprises"])
    settings = study["alerts"]
    calendar = read_calendar(directory / "event_calendar.csv")
    planned, flags = [], []
    for day in days:
        i = (day - config["start"]).days
        events = snapshot(calendar, datetime.combine(day, time(12), UTC))
        announced = any(event.kind == "major_rollout" and event.effective_date == day for event in events.values())
        planned.append(announced)
        flags.append(review_flags(day, published[i], rates[i], volume_alarm(windows.history, i, settings),
                                  announced, settings["telemetry_threshold"]))
    with (publish_dir / f"review-ticks-{seed}.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(("date", "major_rollout_known", "surprise_label", "volume_noon", "volume_close",
                         "enriched_noon", "enriched_close"))
        writer.writerows(zip(days, planned, truth, *zip(*flags, strict=True), strict=True))
    quiet = ~(truth | planned)
    flags_array = np.array(flags)
    alert = {"seed": seed, "routine_days": int(quiet.sum()),
             "volume_routine_reviews": int(flags_array[quiet, :2].any(axis=1).sum()),
             "telemetry_routine_reviews": int(flags_array[quiet, 2:].any(axis=1).sum()),
             "episodes": [{"start": start.isoformat(), "days": length,
                            "volume_hours": first_delay(days, flags, start, length, 0),
                            "telemetry_hours": first_delay(days, flags, start, length, 2)}
                           for start, length, *_ in study["surprises"]]}
    return rows, alert


def _report(rows: list, alerts: list, study: dict) -> tuple[str, list[dict]]:
    staffing = read_config()["demo"]["staffing"]
    text = ["# Staffing thresholds and incident review — synthetic replay", "",
            "Two fresh seeds; M2 is unchanged. This compares synthetic policies, not human staffing performance.", "",
            "We score matched queue-days at leads 1, 3, and 7. Routine includes ordinary scheduled releases, but excludes "
            "major rollouts and surprise episodes. The operator-style rule uses the last observed matching weekday plus "
            "a fixed buffer (10% routine, 30% release, 55% major rollout). It is not measured human judgment. "
            "Calibration uses resolved non-major forecast errors for the same queue and lead, including earlier holdout "
            "observations once available. On announced major rollouts, the calibrated policy retains raw p80 pending review.", "",
            "## Staffing outcomes", "",
            "Capacity is based on whole shifts in dedicated queues. Miss and idle counts are contacts per scored queue-day. "
            "The example loss is `4 × uncovered + idle` in relative cost units, not dollars. Coverage is one-sided; "
            "staffed coverage can exceed threshold coverage because shifts are rounded up. See JSON for thresholds, "
            "per-queue, per-seed and per-lead breakdowns; repeated dates and fixed episode schedules are not independent.", "",
            "| Regime | Lead | Policy | Queue-days | Staffed coverage | Uncovered/day | Idle/day | Relative cost/day |",
            "|---|---:|---|---:|---:|---:|---:|---:|"]
    scores = []
    for regime in ("routine", "major rollout", "surprise"):
        for lead in study["score_leads"]:
            for seed in (None, *study["seeds"]):
                for queue in (None, *CHANNELS):
                    groups = []
                    for channel in CHANNELS if queue is None else (queue,):
                        selected = [row[5:] for row in rows if row[2:5] == (lead, channel, regime)
                                    and (seed is None or row[0] == seed)]
                        if selected:
                            groups.append((channel, np.array(selected)))
                    for i, method in enumerate(METHODS, 1):
                        metrics = [capacity_metrics(values[:, 0], values[:, i],
                                                    staffing["productive_minutes_per_shift"] / staffing["handling_minutes"][channel],
                                                    study) for channel, values in groups]
                        n = sum(metric["n"] for metric in metrics)
                        if not n:
                            continue
                        result = {key: sum(metric[key] * metric["n"] for metric in metrics) / n
                                  for key in metrics[0] if key != "n"}
                        scores.append({"regime": regime, "lead": lead, "seed": seed, "queue": queue,
                                       "policy": method, "n": n, **result})
                        if seed is None and queue is None:
                            text.append(f"| {regime} | {lead} | {method} | {n} | {result['staffed_coverage']:.1%} | "
                                        f"{result['uncovered_contacts_per_day']:.1f} | {result['idle_contacts_per_day']:.1f} | "
                                        f"{result['relative_cost_per_day']:.1f} |")
    text.extend(["", "## Escalation replay", "",
                 "Compare the planned-rollout and closed-day volume rule with the same rule plus a noisy error-rate signal. "
                 "The synthetic clock assumes midnight onset; telemetry can arrive at noon and contact totals only at daily close. "
                 "A miss means no alert before the episode ended. Major rollouts are routed to review from the calendar, "
                 "and excluded from routine review counts. Telemetry flags review; it does not change staffing in this test.", "",
                 "| Seed | Surprise start | Calendar + volume (hours) | With telemetry (hours) |",
                 "|---:|---|---:|---:|"])
    for alert in alerts:
        for episode in alert["episodes"]:
            a, b = (episode[key] for key in ("volume_hours", "telemetry_hours"))
            text.append(f"| {alert['seed']} | {episode['start']} | {a if a is not None else 'miss'} | "
                        f"{b if b is not None else 'miss'} |")
    routine = sum(alert["routine_days"] for alert in alerts)
    volumes = sum(alert["volume_routine_reviews"] for alert in alerts)
    enriched = sum(alert["telemetry_routine_reviews"] for alert in alerts)
    text.extend(["", f"Routine days sent to review: **{volumes}/{routine}** with calendar + volume; "
                 f"**{enriched}/{routine}** with telemetry. Routine is a synthetic label, not a claim every review was useless.",
                 "", "The schedules repeat across seeds and the telemetry is deliberately correlated with some surprises. "
                 "These results demonstrate what the policy does when information arrives, not what real telemetry predicts. "
                 "The published inputs have timestamps; regime labels in the protocol are evaluation-only.", ""])
    return "\n".join(text), scores


def run(output_dir: Path) -> None:
    study = read_study()
    checkpoint = read_protocol()["checkpoints"]["timestral-5m"]
    torch.set_num_threads(study["threads"])
    torch.set_num_interop_threads(1)
    model = TimestralForecaster.from_pretrained(checkpoint["id"], revision=checkpoint["revision"], device="cpu")
    data_dir = output_dir / "staffing-data"
    data_dir.mkdir(parents=True, exist_ok=True)
    rows, alerts = [], []
    for seed in study["seeds"]:
        with TemporaryDirectory() as directory:
            print(f"Replaying synthetic seed {seed} ...", flush=True)
            scored, alert = replay_seed(model, study, seed, Path(directory), data_dir)
            rows.extend(scored)
            alerts.append(alert)
    with (data_dir / "matched-decisions.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(("seed", "date", "lead", "queue", "regime", "actual_contacts", "operator_threshold",
                         "raw_p80", "calibrated_p80"))
        writer.writerows(rows)
    report, scores = _report(rows, alerts, study)
    (output_dir / "staffing-study.md").write_text(report, encoding="utf-8")
    (output_dir / "staffing-study.json").write_text(json.dumps({"protocol": study, "checkpoint": checkpoint,
                                                              "scores": scores, "alerts": alerts},
                                                             default=lambda day: day.isoformat(), allow_nan=False,
                                                             indent=2) + "\n", encoding="utf-8")
    print(f"Wrote staffing study to {output_dir}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=REPORT_DIR)
    run(parser.parse_args().output_dir)
