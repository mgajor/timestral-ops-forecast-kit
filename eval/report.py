"""Render the frozen M2 scorecard, paired differences, and chart."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

METHODS = {
    "seasonal-naive": "Seasonal naive", "moving-average": "Moving average",
    "timestral-5m": "Timestral 5M", "timestral-28m": "Timestral 28M", "timestral-209m": "Timestral 209M",
}
BASELINES = ("seasonal-naive", "moving-average")
CHART = "m2-backtest.png"
SLICE_LABELS = {"all": "All dates", "ordinary": "Ordinary dates", "shock": "Shock week",
                "known_event": "Origin-known event dates", "known_event_week": "Origin-known event weeks"}
TRACK_LABELS = {"support": "Support", "revops": "RevOps"}


def _fmt(value, format_spec=".3f") -> str:
    return "—" if value is None else format(value, format_spec)


def _score(rows: dict, method: str, group: str = "track") -> dict:
    return rows[method][group]


def _lines(headers: tuple, rows) -> list[str]:
    return ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |",
            *("| " + " | ".join(map(str, row)) + " |" for row in rows), ""]


def _metric_cells(values: dict) -> tuple:
    n = str(values["n"]) + (" (sparse)" if not values["conclusive"] else "")
    return (n, _fmt(values["wql"]), _fmt(values["mae"], ".1f"), _fmt(values["coverage80"], ".1%"),
            _fmt(values["width80"], ".1f"), _fmt(values["coverage90"], ".1%"), _fmt(values["width90"], ".1f"))


def _plot_values(values) -> np.ndarray:
    return np.asarray(list(values), dtype=float)  # None becomes a gap, not zero.


def _headline(scores: dict) -> list[str]:
    lines = []
    for track, windows in scores.items():
        rows = windows["14d"]["all"]
        baseline = min((name for name in BASELINES if _score(rows, name)["wql"] is not None),
                       key=lambda name: _score(rows, name)["wql"], default=None)
        model = min((name for name in METHODS if name not in BASELINES and _score(rows, name)["wql"] is not None),
                    key=lambda name: _score(rows, name)["wql"], default=None)
        if baseline is None or model is None:
            lines.append(f"- **{TRACK_LABELS[track]}:** not enough matched scores for a comparison.")
            continue
        b, m = _score(rows, baseline)["wql"], _score(rows, model)["wql"]
        relation = "lower than" if m < b else "higher than" if m > b else "equal to"
        lines.append(f"- **{TRACK_LABELS[track]}:** {METHODS[model]} WQL {_fmt(m)} was {relation} the strongest naive "
                     f"baseline, {METHODS[baseline]} ({_fmt(b)}; model minus baseline `{m - b:+.4f}`).")
    support = scores["support"]["14d"]
    ticket90 = _score(support["all"], "timestral-28m", "channel:tickets")["coverage90"]
    lines.append(f"- **Staffing risk:** 28M ticket coverage was {_fmt(ticket90, '.1%')} for the nominal 90% band.")
    shock = [_score(support["shock"], method)["coverage90"] for method in METHODS if method not in BASELINES]
    if all(value == 0 for value in shock):
        lines.append("- **Shock week:** None of the Timestral checkpoints covered any scored Support channel "
                     "totals with their 90% bands. This is one injected shock, not an estimate for future outages.")
    return lines


def _baseline(payload: dict) -> str:
    metadata, scores = payload["metadata"], payload["scores"]
    protocol = metadata["protocol"]
    lines = ["# M2 baseline — synthetic Support and RevOps", "", "## What the backtest found", "",
             *_headline(scores), "",
             "These are descriptive results, not statistically independent forecasts or evidence of live-data accuracy. "
             "A model's rank does not establish that its intervals are reliable enough for staffing.", "",
             f"![Track quantile loss and interval coverage by support queue]({CHART})", "",
             "## Scorecard", "",
             f"{len(metadata['origin_dates'])} weekly origins; holdout {protocol['holdout_start']} through "
             f"{protocol['last_scored_date']}; {protocol['context_days']} days of history. The 7-day view uses leads "
             "1–7 of the 14-day run. Overlapping dates count once per origin, so a date can appear at different leads.", "",
             f"All methods share the same observed target cells. Slices below {protocol['min_slice_n']} matched cells "
             "are descriptive (sparse). Ordinary dates exclude the shock and origin-known event dates. Event weeks "
             "are seven-lead blocks containing an origin-known event; the two blocks are evaluated separately.", "",
             "WQL normalizes each series before averaging across members. Support track scores use direct channel "
             "totals; tier coverage pools matched cells for that tier. MAE is mean absolute error of the forecast "
             "median, and widths are mean band widths in target units. Neither is pooled across targets. A dash "
             "means unavailable or not applicable. See [methodology](../methodology.md) and [full JSON](baseline.json).", ""]
    headers = ("Method", "n", "WQL ↓", "MAE ↓", "Cov. 80%", "Width 80%", "Cov. 90%", "Width 90%")
    for track, windows in scores.items():
        lines.extend([f"### {TRACK_LABELS[track]}", ""])
        lines.extend(_lines(("Window", "Slice", *headers), (
            (window, SLICE_LABELS[slice_name], METHODS[method], *_metric_cells(_score(rows, method)))
            for window, slices in windows.items() for slice_name in ("all", "ordinary", "shock")
            for rows in (slices[slice_name],) for method in METHODS
        )))
        for window, slices in windows.items():
            rows = slices["all"]
            groups = _score_groups(rows, track)
            lines.extend(["<details>", f"<summary>{window} calibration and errors by {track} target</summary>", ""])
            lines.extend(_lines(("Target / segment", *headers), (
                (group.split(":", 1)[-1], METHODS[method], *_metric_cells(_score(rows, method, group)))
                for group in groups for method in METHODS
            )))
            lines.extend(["</details>", ""])
    env = payload["benchmark_environment"]
    lines.extend(["## CPU checkpoint tradeoffs", "",
                  f"{env['cpu']} · {env['platform']} · PyTorch {metadata['dependencies']['torch']} · "
                  f"{env['threads']} intra-op and {env['interop_threads']} inter-op threads. First Support origin "
                  f"{env['probe_origin']}, shapes context `{list(env['context_shape'])}`, past `{list(env['past_shape'])}`, "
                  f"known `{list(env['known_shape'])}`; horizon {env['horizon']}. Separate process per checkpoint, "
                  f"{env['warmups']} warmups and {env['repetitions']} timed calls. Peak RSS includes cached model load "
                  "and the probe; warm latency excludes both loading and checkpoint retrieval.", ""])
    lines.extend(_lines(("Checkpoint", "Support 14d WQL", "RevOps 14d WQL", "Weights MB", "Peak RSS MiB",
                         "Local load ms", "Warm median ms", "Retrieval s", "Already cached"), (
        (METHODS[method], *(_fmt(_score(scores[track]["14d"]["all"], method)["wql"]) for track in scores),
         f"{values['weights_bytes'] / 1e6:.1f}", f"{values['peak_rss_bytes'] / 2**20:.1f}",
         f"{values['cached_load_ms']:.1f}", f"{values['warm_median_ms']:.1f}", f"{values['cache_fetch_s']:.3f}",
         "yes" if values["checkpoint_was_cached"] else "no") for method, values in payload["benchmarks"].items()
    )))
    lines.extend(["Retrieval is from the current cache state, not an estimate of cold download latency. "
                  "Keep the strongest naive baseline as a reference and 28M as the demo default. For a CPU-first "
                  "trial, start with 5M if it scores comparably on the target; move up only if a larger checkpoint "
                  "earns its latency and memory cost on representative data. Keep manual review for unusual weeks.", "",
                  "See the [paired known-event ablation](ablation-known-future.md).", ""])
    return "\n".join(lines)


def _score_groups(rows: dict, track: str) -> list[str]:
    keys = next(iter(rows.values()))
    return [key for key in keys if key != "track" and not (track == "support" and key.startswith("target:")
                                                           and key.endswith("_total"))]


def _ablation(payload: dict) -> tuple[str, dict]:
    lines = ["# M2 paired ablation — remove known-event covariates", "",
             "Both runs use Timestral 28M, the same origins and observed cells, identical targets and past-only inputs. "
             "The ablation drops calendar covariates from context and horizon. Positive Δ WQL means removing them "
             "made the score worse; negative means it improved. Neither is a causal release effect.", ""]
    rows = []
    for track, windows in payload["ablation_scores"].items():
        for window, slices in windows.items():
            for name, methods in slices.items():
                full, removed = (_score(methods, method) for method in ("timestral-28m", "timestral-28m-no-future"))
                before, after = full["wql"], removed["wql"]
                cov, ablated_cov = full["coverage90"], removed["coverage90"]
                rows.append({"track": track, "window": window, "slice": name, "n": full["n"],
                             "conclusive": full["conclusive"], "full_wql": before, "ablated_wql": after,
                             "delta_wql": None if None in (before, after) else after - before,
                             "full_coverage90": cov, "ablated_coverage90": ablated_cov,
                             "delta_coverage90_pp": None if None in (cov, ablated_cov) else 100 * (ablated_cov - cov)})
    lines.extend(_lines(("Track", "Window", "Slice", "n", "Full WQL", "Without events", "Δ WQL", "Δ 90% cov. (pp)"), (
        (row["track"], row["window"], SLICE_LABELS[row["slice"]],
         str(row["n"]) + (" (sparse)" if not row["conclusive"] else ""), _fmt(row["full_wql"], ".4f"),
         _fmt(row["ablated_wql"], ".4f"), _fmt(row["delta_wql"], "+.4f"), _fmt(row["delta_coverage90_pp"], "+.1f"))
        for row in rows
    )))
    lines.extend(["Event weeks are seven-lead blocks that include at least one event known at that origin; "
                  "event dates use only the marked days. Track-level summaries do not establish benefit for every "
                  "segment. See [paired JSON](ablation-known-future.json) for the differences and raw scores.", ""])
    return "\n".join(lines), {"metadata": payload["metadata"], "differences": rows, "scores": payload["ablation_scores"]}


def _chart(scores: dict, path: Path) -> None:
    fig, (loss, calibration) = plt.subplots(1, 2, figsize=(12, 4.8), layout="constrained")
    colors = ("#64748b", "#94a3b8", "#0e7490", "#1d4ed8", "#4338ca")
    positions = np.arange(3)
    for i, (method, color) in enumerate(zip(METHODS, colors, strict=True)):
        offset = (i - 2) * .15
        loss.bar(positions[:2] + offset, _plot_values(
            _score(scores[track]["14d"]["all"], method)["wql"] for track in ("support", "revops")
        ), width=.15, color=color, label=METHODS[method])
        calibration.bar(positions + offset, _plot_values(
            _score(scores["support"]["14d"]["all"], method, f"channel:{channel}")["coverage90"]
            for channel in ("tickets", "chats", "calls")
        ), width=.15, color=color)
    calibration.axhline(.90, color="#9a3412", linestyle="--", label="Nominal 90%")
    calibration.set_ylim(0, 1.05)
    calibration.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(xmax=1))
    loss.set(xticks=positions[:2], xticklabels=("Support", "RevOps"), ylabel="WQL (lower is better)",
             title="Accuracy across tracks")
    calibration.set(xticks=positions, xticklabels=("Tickets", "Chats", "Calls"), ylabel="Empirical coverage",
                    title="90% interval coverage by channel")
    loss.legend(fontsize=8, ncols=2)
    calibration.legend(fontsize=8, loc="lower right")
    fig.suptitle("14-day rolling backtest · synthetic data", fontsize=15, fontweight="bold")
    try:
        fig.savefig(path, dpi=150)
    finally:
        plt.close(fig)


def write_reports(payload: dict, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    ablation, diff = _ablation(payload)
    for name, value in (("baseline.json", payload), ("ablation-known-future.json", diff)):
        (output_dir / name).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    (output_dir / "baseline.md").write_text(_baseline(payload), encoding="utf-8")
    (output_dir / "ablation-known-future.md").write_text(ablation, encoding="utf-8")
    _chart(payload["scores"], output_dir / CHART)
