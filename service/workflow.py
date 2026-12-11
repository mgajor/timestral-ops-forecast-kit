"""Application workflows used by both local transports."""

import csv
from dataclasses import replace
from datetime import date, datetime, time
from typing import Literal

from data.calendar import DAY, REVOPS_EVENTS, SUPPORT_EVENTS, UTC, event_indicators, read_calendar, snapshot
from data.schema import DATA_DIR, SUPPORT_PAST, SUPPORT_TARGETS, read_config
from decisions.revops_brief import revops_brief
from decisions.support_plan import support_plan
from service.contracts import ForecastError, ForecastRequest, ReviewSignals, StaffingOptions
from service.engine import ForecastEngine

_REVOPS_TARGETS = ("active_users", "mrr_proxy_usd", "tickets_total")
_REVOPS_PAST = ("marketing_spend_usd", "trial_starts", "onboarding_completions")


def _demo_inputs(track: str, horizon: int) -> tuple[dict, dict, dict]:
    settings = read_config()["demo"]
    origin = settings["as_of"]
    first = origin - DAY * (settings["context_days"] - 1)
    forecast_dates = [origin + DAY * i for i in range(1, horizon + 1)]
    with (DATA_DIR / f"{track}_daily.csv").open(newline="", encoding="utf-8") as source:
        rows = [r for r in csv.DictReader(source) if first.isoformat() <= r["date"] <= origin.isoformat()]
    history_dates = [date.fromisoformat(row["date"]) for row in rows]
    events = snapshot(read_calendar(DATA_DIR / "event_calendar.csv"), datetime.combine(origin, time.max, UTC))
    targets, past, kinds = ((SUPPORT_TARGETS, SUPPORT_PAST, SUPPORT_EVENTS) if track == "support" else
                            (_REVOPS_TARGETS, _REVOPS_PAST, REVOPS_EVENTS))

    def columns(names: tuple[str, ...]) -> list:
        return [[[float(row[name]) if row[name] else None for row in rows] for name in names]]

    def known(schedule: dict) -> list:
        return event_indicators(schedule, history_dates + forecast_dates, kinds)[None].tolist()

    release_id = settings["release_id"]
    release = events[release_id]
    delayed = {**events, release_id: replace(release, effective_date=release.effective_date + 7 * DAY)}
    base = {"as_of": origin, "dates": history_dates, "target_names": targets, "context": columns(targets),
            "past_covariates": columns(past), "horizon": horizon}
    ship = {**base, "known_covariates": known(events), "scenario": f"Ship on {release.effective_date}"}
    delay = {**base, "known_covariates": known(delayed), "scenario": f"Delay to {delayed[release_id].effective_date}"}
    return ship, delay, settings


def run_forecast(engine: ForecastEngine, request: ForecastRequest) -> dict:
    result = engine.forecast(request)
    if request.staffing is not None:
        result["staffing_plan"] = support_plan(result, request.staffing)
    return result


def support_demo(engine: ForecastEngine, horizon: Literal[7, 14] = 7) -> dict:
    ship, _, settings = _demo_inputs("support", horizon)
    result = run_forecast(engine, ForecastRequest(**ship, staffing=StaffingOptions(**settings["staffing"]),
                                                  signals=ReviewSignals(check_closed_volume=True)))
    return {"synthetic": True, **result}


def revops_demo(engine: ForecastEngine, horizon: Literal[7, 14] = 14) -> dict:
    ship, delay, settings = _demo_inputs("revops", horizon)
    ship_result = engine.forecast(ForecastRequest(**ship))
    delay_result = engine.forecast(ForecastRequest(**delay))
    return {"synthetic": True, "ship": ship_result, "delay": delay_result,
            "brief": revops_brief(ship_result, delay_result, StaffingOptions(**settings["staffing"]))}


def explain_forecast(result: dict) -> dict:
    """Explain the evidence carried by a tool response, not model internals or causal effects."""
    core = result.get("ship", result)
    if not isinstance(core, dict) or core.get("method") not in {"timestral", "seasonal_naive"}:
        raise ForecastError("invalid_request", "Expected a prior forecast result.", "Pass the JSON from a forecast tool.")
    levels = core.get("quantile_levels", [])
    return {"method": core["method"], "as_of": core.get("as_of"),
            "scenario_supported": core.get("scenario_supported", False),
            "review_required": core.get("review_required", False), "warnings": core.get("warnings", []),
            "decision": result.get("brief") or core.get("staffing_plan"),
            "interpretation": [
                "Median is the middle forecast; p80 is a one-sided planning threshold, not an 80% interval.",
                "Intervals describe one series and day at a time, not the probability all queues stay within bounds.",
                ("Central 80% and 90% intervals use p10–p90 and p05–p95." if 0.10 in levels else
                 "No prediction intervals are available; do not use the median for percentile staffing."),
                "Treat modeled scenarios as conditional on their inputs, not causal estimates. Unseen shocks may be missed."
            ]}
