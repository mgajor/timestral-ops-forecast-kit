"""Translate support quantiles into bounded daily staffing advice."""

from data.schema import CHANNELS
from decisions.staffing import plan_queue
from service.contracts import StaffingOptions


def support_plan(result: dict, staffing: StaffingOptions) -> dict:
    level = staffing.planning_quantile
    minutes = staffing.productive_minutes_per_shift
    levels = result["quantile_levels"]
    quantile_indices = {q: levels.index(q) for q in sorted({0.5, 0.8, 0.9, level}) if q in levels}
    scenario_unanswered = bool(result["scenario"]) and not result["scenario_supported"]
    usable = level in quantile_indices and result["method"] == "timestral" and not scenario_unanswered
    review_dates = set(result["review_dates"])
    days = []
    for day_index, day in enumerate(result["dates"]):
        status = "review_required" if day in review_dates else "recommended" if usable else "unavailable"
        queues = []
        for i, channel in enumerate(CHANNELS):
            values = result["quantiles"][0][i][day_index]
            bands = {f"central_{confidence}": [values[levels.index(lo)], values[levels.index(hi)]]
                     for confidence, lo, hi in ((80, .10, .90), (90, .05, .95)) if lo in levels and hi in levels}
            handling = staffing.handling_minutes[channel]
            scheduled = staffing.scheduled_staff[channel]
            plans = {q: plan_queue(values[index], handling, minutes, scheduled) for q, index in quantile_indices.items()}
            selected = plans.get(level)
            high = plans.get(0.9)
            queues.append({
                "channel": channel, "scheduled_shifts": scheduled, "scheduled_capacity": scheduled * minutes / handling,
                "median_demand": values[levels.index(.5)], "prediction_intervals": bands,
                "modeled_shifts_by_percentile": {f"p{q * 100:g}": plan.required_staff for q, plan in plans.items()},
                "recommended_shifts": selected.required_staff if status == "recommended" and selected else None,
                "additional_shifts": max(0, selected.required_staff - scheduled)
                if status == "recommended" and selected else None,
                "modeled_gap_contacts": selected.shortfall if selected else None,
                "one_extra_shift_capacity": minutes / handling,
                "modeled_gap_after_one_shift": selected.shortfall_after_one_shift if selected else None,
                "p90_exceeds_capacity": high.shortfall > 0 if high else None,
            })
        days.append({"date": day, "status": status, "queues": queues})
    if review_dates:
        status = "review_required"
        summary = "A rollout or observed anomaly needs human review. No shifts are recommended on flagged days."
    elif not usable:
        status = "unavailable"
        summary = ("The history-only fallback cannot answer this scenario; no shift changes are recommended."
                   if scenario_unanswered else "This forecast does not support a shift recommendation; use it for context only.")
    else:
        status = "recommended"
        peak = max(days, key=lambda day: max(q["additional_shifts"] for q in day["queues"]))
        queues = [q for q in peak["queues"] if q["additional_shifts"]]
        summary = (f"At p{level * 100:g} on {peak['date']}, consider "
                   + ", ".join(f"{q['additional_shifts']} extra for {q['channel']}" for q in queues)
                   + ". See the daily capacity and remaining gap below." if queues else
                   f"Scheduled capacity covers the modeled p{level * 100:g} across this window.")
    return {"status": status, "summary": summary, "as_of": result["as_of"], "planning_quantile": level,
            "assumptions": {"capacity": "Dedicated queues, whole shifts, daily capacity only; no intraday roster.",
                            "productive_minutes_per_shift": minutes, "handling_minutes": staffing.handling_minutes,
                            "unplanned_incidents": "Not assumed in the forecast. Review can override a plan."},
            "days": days}
