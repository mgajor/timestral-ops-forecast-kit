"""Run the pinned 28M checkpoint for the synthetic support release scenario."""

import argparse
import csv
from dataclasses import dataclass
from datetime import date, datetime, time
from pathlib import Path

import numpy as np
from timestral import Forecast, TimestralForecaster

from data.calendar import DAY, SUPPORT_EVENTS, UTC, event_indicators, read_calendar, snapshot
from data.schema import CHANNELS, DATA_DIR, SUPPORT_PAST, SUPPORT_TARGETS, read_config
from decisions.staffing import plan_queue

MODEL_ID = "mistralai/Timestral-28M"
MODEL_REVISION = "49b26409ac87b5935539a5d8ffe7f397b720db47"
CHART_PATH = DATA_DIR.parent / "reports" / "m1-support-release.png"


@dataclass(frozen=True)
class SupportInputs:
    history_dates: list[date]
    forecast_dates: list[date]
    context: np.ndarray
    past_covariates: np.ndarray
    known_covariates: np.ndarray
    release_date: date


def prepare_support(demo: dict, horizon: int, data_dir: Path = DATA_DIR) -> SupportInputs:
    origin = demo["as_of"]
    length = demo["context_days"]
    history_dates = [origin - i * DAY for i in range(length - 1, -1, -1)]
    forecast_dates = [origin + i * DAY for i in range(1, horizon + 1)]
    with (data_dir / "support_daily.csv").open(newline="", encoding="utf-8") as file:
        start, end = history_dates[0].isoformat(), origin.isoformat()
        rows = [row for row in csv.DictReader(file) if start <= row["date"] <= end]
    if [row["date"] for row in rows] != [day.isoformat() for day in history_dates]:
        raise ValueError(f"Support history must contain every day from {start} through {end} exactly once.")

    def columns(names: tuple[str, ...]) -> np.ndarray:
        return np.array([[float(row[name]) if row[name] else np.nan for row in rows] for name in names],
                        dtype=np.float32)[None]

    events = snapshot(read_calendar(data_dir / "event_calendar.csv"), datetime.combine(origin, time.max, UTC))
    release = events.get(demo["release_id"])
    if release is None or release.kind != "release" or release.effective_date not in forecast_dates:
        raise ValueError("The demo release must be known at the forecast origin and fall inside the horizon.")
    return SupportInputs(
        history_dates, forecast_dates, columns(SUPPORT_TARGETS), columns(SUPPORT_PAST),
        event_indicators(events, history_dates + forecast_dates, SUPPORT_EVENTS)[None], release.effective_date,
    )


def forecast_support(inputs: SupportInputs) -> Forecast:
    forecaster = TimestralForecaster.from_pretrained(MODEL_ID, revision=MODEL_REVISION, device="cpu")
    forecast = forecaster.forecast(
        inputs.context, prediction_length=len(inputs.forecast_dates), past_covariates=inputs.past_covariates,
        known_covariates=inputs.known_covariates,
    )
    if not forecast.quantiles.isfinite().all():
        raise ValueError("Timestral returned non-finite quantiles; no staffing plan was produced.")
    return forecast


def print_release_plan(inputs: SupportInputs, forecast: Forecast, staffing: dict) -> None:
    release_index = inputs.forecast_dates.index(inputs.release_date)
    quantile = staffing["planning_quantile"]
    demand = forecast.quantile(quantile)[0, :, release_index].tolist()
    p90 = forecast.quantile(0.90)[0, :, release_index].tolist()
    minutes = staffing["productive_minutes_per_shift"]
    print(f"Synthetic forecast | {MODEL_ID} on CPU | as of {inputs.history_dates[-1]}")
    print(f"Scheduled release: {inputs.release_date:%A, %Y-%m-%d} | plan to p{quantile * 100:g}")
    print(f"Assumptions: dedicated queues, {minutes} productive minutes per shift; daily capacity, not a roster.")
    for channel, value, high in zip(CHANNELS, demand, p90, strict=True):
        handling = staffing["handling_minutes"][channel]
        scheduled = staffing["scheduled_staff"][channel]
        plan = plan_queue(value, handling, minutes, scheduled)
        print(f"  {channel}: p{quantile * 100:g} demand {value:.1f}; "
              f"{plan.required_staff} shifts needed vs {scheduled} scheduled at {handling} min/contact.")
        if plan.shortfall:
            print(f"    Gap {plan.shortfall:.1f} contacts; one extra shift adds {plan.one_extra_shift_capacity:g} "
                  f"and leaves {plan.shortfall_after_one_shift:.1f} uncovered.")
        else:
            print("    Scheduled capacity covers the planning quantile; no extra shift needed at this target.")
        if high > plan.scheduled_capacity:
            print(f"    At p90, demand exceeds scheduled capacity by {high - plan.scheduled_capacity:.1f} contacts.")
    print("One modeled week, assuming the release ships as planned and no unplanned outage. Not yet backtested.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--track", choices=("support",), default="support")
    parser.add_argument("--horizon", type=int, choices=(7, 14), default=7)
    parser.add_argument("--chart", type=Path, default=CHART_PATH)
    args = parser.parse_args()
    demo = read_config()["demo"]
    inputs = prepare_support(demo, args.horizon)
    forecast = forecast_support(inputs)
    from service.plot import write_support_chart

    write_support_chart(args.chart, inputs, forecast, demo["staffing"])
    print_release_plan(inputs, forecast, demo["staffing"])
    print(f"Chart: {args.chart}")


if __name__ == "__main__":
    main()
