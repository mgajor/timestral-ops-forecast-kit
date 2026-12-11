"""Compare two explicit plans without interpreting marginal quantiles as joint risk."""

from service.contracts import StaffingOptions


def _series(result: dict) -> dict:
    levels = result["quantile_levels"]
    return {name: {"median": result["median"][0][i], **{
        f"interval{confidence}": [[row[levels.index(lo)], row[levels.index(hi)]] for row in result["quantiles"][0][i]]
        for confidence, lo, hi in ((80, .10, .90), (90, .05, .95)) if lo in levels and hi in levels
    }} for i, name in enumerate(result["target_names"])}


def revops_brief(ship: dict, delay: dict, staffing: StaffingOptions) -> dict:
    first, second = _series(ship), _series(delay)
    capacity = staffing.scheduled_staff["tickets"] * staffing.productive_minutes_per_shift / staffing.handling_minutes["tickets"]
    paired = (ship["scenario_supported"] and delay["scenario_supported"] and ship["as_of"] == delay["as_of"]
              and ship["dates"] == delay["dates"] and first.keys() == second.keys()
              and .9 in ship["quantile_levels"] and .9 in delay["quantile_levels"])
    comparisons = []
    if paired:
        ticket_index = ship["target_names"].index("tickets_total")
        ship90 = ship["quantile_levels"].index(.9)
        delay90 = delay["quantile_levels"].index(.9)
        for i, day in enumerate(ship["dates"]):
            before = ship["quantiles"][0][ticket_index][i][ship90]
            after = delay["quantiles"][0][ticket_index][i][delay90]
            comparisons.append({"date": day, "delay_minus_ship_ticket_median":
                                second["tickets_total"]["median"][i] - first["tickets_total"]["median"][i],
                                "ship_p90_capacity_gap": max(0, before - capacity),
                                "delay_p90_capacity_gap": max(0, after - capacity)})
        peak = max(comparisons, key=lambda day: abs(day["delay_minus_ship_ticket_median"]))
        summary = (f"The largest modeled difference in median ticket load is on {peak['date']} "
                   f"(delay minus ship: {peak['delay_minus_ship_ticket_median']:+.1f} tickets). "
                   "The capacity gaps compare ticket p90 with scheduled capacity, not with usage p90.")
    else:
        summary = "No supported scenario comparison. A history-only forecast cannot estimate the effect of delaying a release."
    return {"status": "modeled_comparison" if paired else "unavailable", "summary": summary, "as_of": ship["as_of"],
            "dates": ship["dates"], "ticket_capacity_per_day": capacity, "ticket_capacity_comparison": comparisons,
            "ship_series": first, "delay_series": second,
            "what_to_watch": "Watch usage, MRR proxy, and support load separately; compare the ticket band with capacity.",
            "what_invalidates_it": "Refresh if release timing or source data changes, or if an incident changes observed demand.",
            "if_intervals_widen": "Review coverage capacity and refresh the latest data before committing extra staffing.",
            "limits": "Synthetic, modeled scenario only. These are marginal bands, not joint probabilities or causal effects."}
