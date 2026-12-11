"""Generate both daily CSVs and their versioned calendar from a single seed."""

import csv
from datetime import datetime, time
from pathlib import Path

import numpy as np

from data.calendar import DAY, SUPPORT_EVENTS, UTC, build_calendar, event_indicators, snapshot, write_calendar
from data.schema import CHANNELS, DATA_DIR, SUPPORT_PAST, SUPPORT_TARGETS, TIERS, read_config


def _write_daily(path: Path, dates: list, columns: dict[str, np.ndarray]) -> None:
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(("date", *columns))
        for day, *values in zip(dates, *columns.values(), strict=True):
            writer.writerow((day, *(round(float(value), 2) if np.isfinite(value) else "" for value in values)))


def _lag(values: np.ndarray, days: int) -> np.ndarray:
    indices = np.maximum(np.arange(len(values)) - days, 0)
    return values[indices]


def generate(config: dict, output_dir: Path, *, extra_support_multiplier: np.ndarray | None = None) -> None:
    rng = np.random.default_rng(config["seed"])
    n = config["days"]
    t = np.arange(n)
    dates = [config["start"] + i * DAY for i in range(n)]
    events = build_calendar(config["calendar"], dates[0], dates[-1])
    settled = snapshot(events, datetime.combine(dates[-1], time.max, UTC))
    holiday, release, promo, maintenance, pricing, renewal = event_indicators(
        settled, dates, (*SUPPORT_EVENTS, "pricing", "renewal")
    )
    shape = config["shape"]
    support_config = config["support"]
    revops = config["revops"]
    weekday = np.array([shape["weekday"][day.weekday()] for day in dates])
    trend = 1 + shape["annual_growth"] * t / 365.25
    annual = 1 + shape["annual_amplitude"] * np.sin(2 * np.pi * t / 365.25)
    calendar_shape = trend * annual * weekday * np.where(holiday, shape["holiday_multiplier"], 1)

    usage_signal = (revops["promo_usage_effect"] * promo + revops["release_usage_effect"] * release
                    + rng.normal(0, revops["usage_noise"], n))
    active_users = np.rint(revops["base_active_users"] * calendar_shape * (1 + usage_signal))
    mrr = revops["base_mrr_proxy_usd"] * trend * (
        1 + 0.15 * np.cumsum(pricing) + 0.035 * annual + 0.015 * _lag(usage_signal, 7)
        + 0.008 * renewal + rng.normal(0, 0.004, n)
    )
    marketing = revops["base_marketing_spend_usd"] * trend * (1 + 0.75 * promo + rng.uniform(-0.1, 0.1, n))
    sessions = np.rint(active_users * rng.uniform(1.4, 1.7, n))
    trials = rng.poisson(np.maximum(1, active_users * (0.006 + 0.003 * promo)))
    onboardings = rng.binomial(_lag(trials, 3), 0.55)

    shock = config["shock"]
    shock_multiplier = np.where(
        [shock["start"] <= day < shock["start"] + shock["days"] * DAY for day in dates],
        shock["support_multiplier"],
        1,
    )
    if extra_support_multiplier is not None:
        shock_multiplier *= extra_support_multiplier
    common = (
        calendar_shape * shock_multiplier
        * (1 + support_config["usage_sensitivity"] * _lag(usage_signal, support_config["usage_lag_days"])
           + rng.normal(0, support_config["shared_noise"], n))
    )
    support_columns = {}
    for channel, total_name in zip(CHANNELS, SUPPORT_TARGETS, strict=True):
        intensity = common * (
            1 + support_config["channel_release_effect"][channel] * release
            + support_config["promo_effect"] * promo + support_config["maintenance_effect"] * maintenance
        )
        intensity *= np.where(rng.random(n) < shape["outlier_rate"], shape["outlier_multiplier"], 1)
        rates = [support_config["base"][channel][tier] for tier in TIERS]
        counts = rng.poisson(np.maximum(np.asarray(rates)[:, None] * intensity, 0))
        # The aggregate feed observes the same underlying contacts independently of the segment feed.
        total = counts.sum(axis=0)
        observed_total = np.where(rng.random(n) < shape["missing_rate"], np.nan, total)
        observed_segments = np.where(rng.random(counts.shape) < shape["segment_missing_rate"], np.nan, counts)
        support_columns[total_name] = observed_total
        for tier, values in zip(TIERS, observed_segments, strict=True):
            support_columns[f"{channel}_{tier}"] = values

    observed_tickets = support_columns["tickets_total"]
    typical_ticket_capacity = sum(support_config["base"]["tickets"].values())
    backlog = np.full(n, np.nan)
    backlog[7:] = np.maximum(observed_tickets[:-7] - typical_ticket_capacity, 0)
    support_columns.update(zip(SUPPORT_PAST, (marketing, sessions, backlog), strict=True))
    revops_columns = {
        "active_users": np.where(rng.random(n) < shape["missing_rate"], np.nan, active_users),
        "mrr_proxy_usd": np.where(rng.random(n) < shape["missing_rate"], np.nan, mrr),
        "tickets_total": observed_tickets,
        "marketing_spend_usd": marketing,
        "trial_starts": trials,
        "onboarding_completions": onboardings,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    _write_daily(output_dir / "support_daily.csv", dates, support_columns)
    _write_daily(output_dir / "revops_daily.csv", dates, revops_columns)
    write_calendar(output_dir / "event_calendar.csv", events)


def main() -> None:
    generate(read_config(), DATA_DIR)
    print("Wrote data/support_daily.csv, data/revops_daily.csv, and data/event_calendar.csv")


if __name__ == "__main__":
    main()
