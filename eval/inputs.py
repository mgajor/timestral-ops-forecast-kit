"""Make dated holdout windows without exposing future actuals to forecasters."""

import csv
from dataclasses import dataclass
from datetime import date, datetime, time
from pathlib import Path

import numpy as np
import yaml

from data.calendar import DAY, REVOPS_EVENTS, SUPPORT_EVENTS, UTC, event_indicators, read_calendar, snapshot
from data.schema import CHANNELS, DATA_DIR, SUPPORT_PAST, SUPPORT_TARGETS, TIERS

PROTOCOL_PATH = Path(__file__).with_name("protocol.yaml")


@dataclass(frozen=True)
class Track:
    name: str
    targets: tuple[str, ...]
    past: tuple[str, ...]
    events: tuple[str, ...]


SUPPORT = Track("support", (*SUPPORT_TARGETS, *(f"{c}_{t}" for c in CHANNELS for t in TIERS)),
                SUPPORT_PAST, SUPPORT_EVENTS)
REVOPS = Track("revops", ("active_users", "mrr_proxy_usd", "tickets_total"),
               ("marketing_spend_usd", "trial_starts", "onboarding_completions"), REVOPS_EVENTS)
TRACKS = (SUPPORT, REVOPS)


@dataclass(frozen=True)
class Windows:
    track: Track
    history: np.ndarray  # (target, day) including holdout; feed only the origin slice to models
    origins: list[date]
    stops: np.ndarray  # first unseen day index at each origin
    context: np.ndarray  # (origin, target, context day)
    past: np.ndarray  # (origin, covariate, context day)
    known: np.ndarray  # (origin, covariate, context day + lead)
    actuals: np.ndarray  # (origin, target, lead)
    dates: np.ndarray  # (origin, lead)
    event_days: np.ndarray  # event on the scored date, as known at this origin
    shock_days: np.ndarray  # scored date lies in the synthetic shock period


def read_protocol() -> dict:
    return yaml.safe_load(PROTOCOL_PATH.read_text(encoding="utf-8"))


def load_windows(track: Track, protocol: dict, shock: dict, data_dir: Path = DATA_DIR) -> Windows:
    with (data_dir / f"{track.name}_daily.csv").open(newline="", encoding="utf-8") as file:
        records = list(csv.DictReader(file))
    dates = [date.fromisoformat(row["date"]) for row in records]
    if not dates or any(right - left != DAY for left, right in zip(dates, dates[1:])):
        raise ValueError(f"{track.name}: history must be nonempty, contiguous, ordered daily data")

    def columns(names: tuple[str, ...]) -> np.ndarray:
        return np.array([[float(row[name]) if row[name] else np.nan for row in records] for name in names],
                        dtype=np.float32)

    history = columns(track.targets)
    past = columns(track.past)
    events = read_calendar(data_dir / "event_calendar.csv")
    first = dates.index(protocol["holdout_start"])
    context = protocol["context_days"]
    horizon = protocol["horizon_days"]
    stops = np.arange(first, len(dates) - horizon + 1, protocol["stride_days"])
    if first < context or not len(stops):
        raise ValueError(f"{track.name}: insufficient dates for the configured context and holdout")
    origins = [dates[stop - 1] for stop in stops]
    known = np.stack([
        event_indicators(snapshot(events, datetime.combine(origin, time.max, UTC)),
                         dates[stop - context:stop + horizon], track.events)
        for origin, stop in zip(origins, stops, strict=True)
    ])
    scored_dates = np.array([dates[stop:stop + horizon] for stop in stops], dtype="datetime64[D]")
    shock_start = np.datetime64(shock["start"])
    shock_end = shock_start + np.timedelta64(shock["days"], "D")
    return Windows(
        track=track, history=history, origins=origins, stops=stops,
        context=np.stack([history[:, stop - context:stop] for stop in stops]),
        past=np.stack([past[:, stop - context:stop] for stop in stops]), known=known,
        actuals=np.stack([history[:, stop:stop + horizon] for stop in stops]), dates=scored_dates,
        event_days=known[..., -horizon:].any(axis=1), shock_days=(shock_start <= scored_dates) & (scored_dates < shock_end),
    )
