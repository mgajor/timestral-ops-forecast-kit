"""Versioned event plans and origin-safe forecast features."""

import csv
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

import numpy as np

DAY = timedelta(days=1)
UTC = timezone.utc
EVENT_FIELDS = ("event_id", "kind", "effective_date", "known_as_of")
SUPPORT_EVENTS = ("holiday", "release", "promo", "maintenance")
REVOPS_EVENTS = ("release", "promo", "pricing", "renewal")


@dataclass(frozen=True)
class Event:
    event_id: str
    kind: str
    effective_date: date
    known_as_of: datetime


def _event(event_id: str, kind: str, effective: date, announced: date) -> Event:
    return Event(event_id, kind, effective, datetime.combine(announced, time(12), UTC))


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    first = date(year, month, 1)
    return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


def _observed(day: date) -> date:
    return day + timedelta(days={5: -1, 6: 1}.get(day.weekday(), 0))


def _holidays(year: int) -> tuple[date, ...]:
    return (
        _observed(date(year, 1, 1)),
        _nth_weekday(year, 1, 0, 3),
        _nth_weekday(year, 2, 0, 3),
        date(year, 5, 31) - timedelta(days=date(year, 5, 31).weekday()),
        _observed(date(year, 6, 19)),
        _observed(date(year, 7, 4)),
        _nth_weekday(year, 9, 0, 1),
        _nth_weekday(year, 10, 0, 2),
        _observed(date(year, 11, 11)),
        _nth_weekday(year, 11, 3, 4),
        _observed(date(year, 12, 25)),
    )


def build_calendar(config: dict, start: date, end: date) -> list[Event]:
    events = [
        _event(f"holiday-{day}", "holiday", day, start - DAY)
        for year in range(start.year, end.year + 2)
        for day in _holidays(year)
        if start <= day <= end
    ]
    for kind, plan in config["recurring"].items():
        effective = plan["first"]
        cadence = timedelta(days=plan["every_days"])
        notice = timedelta(days=plan["notice_days"])
        while effective <= end:
            if effective >= start:
                events.append(_event(f"{kind}-{effective}", kind, effective, effective - notice))
            effective += cadence
    for plan in config["plans"]:
        events.append(_event(plan["id"], plan["kind"], plan["effective_date"], plan["known_as_of"]))
    return sorted(events, key=lambda event: (event.event_id, event.known_as_of))


def snapshot(events: list[Event], as_of: datetime) -> dict[str, Event]:
    visible: dict[str, Event] = {}
    for event in events:
        previous = visible.get(event.event_id)
        if event.known_as_of <= as_of and (previous is None or event.known_as_of > previous.known_as_of):
            visible[event.event_id] = event
    return visible


def event_indicators(
    events: dict[str, Event], dates: list[date], kinds: tuple[str, ...]
) -> np.ndarray:
    columns = {day: i for i, day in enumerate(dates)}
    rows = {kind: i for i, kind in enumerate(kinds)}
    result = np.zeros((len(kinds), len(dates)), dtype=np.float32)
    for event in events.values():
        if event.kind in rows and event.effective_date in columns:
            result[rows[event.kind], columns[event.effective_date]] = 1
    return result


def write_calendar(path: Path, events: list[Event]) -> None:
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(EVENT_FIELDS)
        for event in events:
            writer.writerow((event.event_id, event.kind, event.effective_date, event.known_as_of.isoformat()))


def read_calendar(path: Path) -> list[Event]:
    with path.open(newline="", encoding="utf-8") as file:
        return [
            Event(row["event_id"], row["kind"], date.fromisoformat(row["effective_date"]),
                  datetime.fromisoformat(row["known_as_of"]))
            for row in csv.DictReader(file)
        ]
