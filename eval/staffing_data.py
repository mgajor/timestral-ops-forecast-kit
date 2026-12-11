"""Build fresh workload histories and an independent, timestamped telemetry stream."""

import csv
from datetime import date, datetime, time
from pathlib import Path

import numpy as np
import yaml

from data.calendar import DAY, SUPPORT_EVENTS, UTC
from data.generate import generate
from data.schema import SUPPORT_PAST, SUPPORT_TARGETS, read_config
from eval.inputs import Track

PROTOCOL = Path(__file__).with_name("staffing_protocol.yaml")
TRACK = Track("support", SUPPORT_TARGETS, SUPPORT_PAST, (*SUPPORT_EVENTS, "major_rollout"))


def read_study() -> dict:
    return yaml.safe_load(PROTOCOL.read_text(encoding="utf-8"))


def generate_study(study: dict, seed: int, directory: Path) -> dict:
    config = read_config()
    config["seed"] = seed
    config["shock"]["days"] = 0  # Keep M2's original shock out of the new study.
    start = config["start"]
    multiplier = np.ones(config["days"])
    for day, days, uplift in study["major_rollouts"]:
        first = (day - start).days
        multiplier[first:first + days] *= uplift
        for offset in range(days):
            effective = day + offset * DAY
            config["calendar"]["plans"].append({"id": f"rollout-{effective}", "kind": "major_rollout",
                                                    "effective_date": effective, "known_as_of": day - 10 * DAY})
    for day, days, uplift, _ in study["surprises"]:
        first = (day - start).days
        multiplier[first:first + days] *= uplift
    generate(config, directory, extra_support_multiplier=multiplier)
    return config


def telemetry(study: dict, seed: int, dates: list[date]) -> tuple[np.ndarray, list[datetime]]:
    settings = study["alerts"]
    rng = np.random.default_rng([seed, 193])
    latent = np.array([any(start + delay * DAY <= day < start + days * DAY
                           for start, days, _, delay in study["surprises"]) for day in dates])
    rates = np.clip(rng.normal(settings["telemetry_mean"], settings["telemetry_noise"], len(dates))
                    + latent * settings["telemetry_uplift"], 0, 1)
    published = [datetime.combine(day, time(settings["telemetry_publish_hour"]), UTC) for day in dates]
    return rates, published


def publish_inputs(path: Path, directory: Path, seed: int, study: dict) -> None:
    """Publish the observed inputs; outcome regime truth lives separately in the protocol."""
    with (directory / "support_daily.csv").open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    dates = [date.fromisoformat(row["date"]) for row in rows]
    rates, published = telemetry(study, seed, dates)
    columns = ("date", *SUPPORT_TARGETS, *SUPPORT_PAST)
    writer_fields = (*columns, "telemetry_error_rate", "telemetry_published_at")
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(writer_fields)
        for row, rate, timestamp in zip(rows, rates, published, strict=True):
            writer.writerow((*(row[column] for column in columns), f"{rate:.6f}", timestamp.isoformat()))
