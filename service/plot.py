"""Render the support forecast and staffing thresholds without a display."""

from pathlib import Path
from typing import TYPE_CHECKING

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt

from data.schema import CHANNELS
from decisions.staffing import plan_queue

if TYPE_CHECKING:
    from timestral import Forecast

    from service.forecast import SupportInputs


def write_support_chart(path: Path, inputs: "SupportInputs", forecast: "Forecast", staffing: dict) -> None:
    fig, axes = plt.subplots(len(CHANNELS), figsize=(10, 8.4), sharex=True)
    fig.subplots_adjust(left=0.09, right=0.98, top=0.79, bottom=0.10, hspace=0.33)
    fig.set_facecolor("#f8fafc")
    origin = inputs.history_dates[-1]
    level = staffing["planning_quantile"]
    days = inputs.forecast_dates
    history = inputs.history_dates[-14:]
    minutes = staffing["productive_minutes_per_shift"]
    quantiles = {q: forecast.quantile(q)[0].numpy() for q in {0.05, 0.10, 0.50, 0.90, 0.95, level}}
    release_index = days.index(inputs.release_date)
    for i, (ax, channel) in enumerate(zip(axes, CHANNELS, strict=True)):
        ax.set_title(channel.capitalize(), loc="left", fontweight="bold")
        ax.set_ylabel("Contacts / day")
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", alpha=0.2)
        ax.set_axisbelow(True)
        ax.axvline(origin, color="#64748b", linewidth=0.8, linestyle=":")
        ax.axvline(inputs.release_date, color="#b45309", linewidth=1.1, alpha=0.75)
        ax.fill_between(days, quantiles[0.05][i], quantiles[0.95][i], color="#dbeafe", label="90% interval")
        ax.fill_between(days, quantiles[0.10][i], quantiles[0.90][i], color="#bfdbfe", label="80% interval")
        ax.plot(history, inputs.context[0, i, -len(history):], color="#334155", label="Observed history")
        ax.plot(days, quantiles[0.50][i], color="#1d4ed8", linewidth=1.8, label="Forecast median")
        release_demand = quantiles[level][i, release_index]
        plan = plan_queue(release_demand, staffing["handling_minutes"][channel], minutes,
                          staffing["scheduled_staff"][channel])
        ax.hlines(plan.scheduled_capacity, days[0], days[-1], colors="#9a3412", linestyles="--",
                  label="Scheduled capacity")
        release_x = mdates.date2num(inputs.release_date)
        ax.hlines(plan.scheduled_capacity + plan.one_extra_shift_capacity, release_x - 0.25, release_x + 0.25,
                  colors="#047857", linewidth=3, label="Capacity with one extra shift")
        ax.scatter(inputs.release_date, release_demand, zorder=5, color="#9a3412",
                   edgecolors="white", linewidths=0.6, label=f"Release p{level * 100:g}")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper left", bbox_to_anchor=(0.015, 0.915),
               ncols=4, frameon=False, fontsize=9)
    axes[-1].xaxis.set_major_locator(mdates.DayLocator(interval=3))
    axes[-1].xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    axes[-1].set_xlabel(f"{origin.year} · {minutes} productive minutes per shift · dedicated queues")
    fig.suptitle(f"{inputs.release_date:%A} release: will support have enough capacity?",
                 fontsize=16, fontweight="bold", ha="left", x=0.02, y=0.98)
    fig.text(0.02, 0.94, f"Synthetic · Timestral-28M on CPU · Issued {origin:%b %d, %Y} · Not yet backtested",
             fontsize=10, color="#334155", va="top")
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fig.savefig(path, dpi=150)
    finally:
        plt.close(fig)
