"""Plot annual changes and weekday tradeoffs from the capacity replay."""
import json

import matplotlib.pyplot as plt
import numpy as np

from data.nyc311 import ROOT


def plot():
    folder = ROOT / "reports/capacity311"
    results = json.loads((folder / "scores.json").read_text())
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.4))
    fig.subplots_adjust(left=.07, right=.97, top=.70, bottom=.2, wspace=.24)
    navy = "#162d46"
    fig.text(.055, .88, "Same weekly capacity, different results", fontsize=22, weight="bold", color=navy)
    fig.text(.055, .81, "311 requests   /   363 matched weeks   /   Timestral 5M p80 vs. rolling weekday adjustment",
             fontsize=12, color=navy)
    for i, (city, color) in enumerate([("Chicago", "#05776f"), ("NYC", "#be521f")]):
        data = results[city]["Timestral 5M"]
        annual = [data[str(y)]["rolling"]["reduction_pct"] for y in range(2020, 2027)]
        common = data["common"]
        saved = np.subtract(common["p80"]["weekday_gap"], common["rolling"]["weekday_gap"])
        for ax, series in zip(axes, (annual, saved)):
            ax.bar(np.arange(7) + (i-.5)*.37, series, .35, color=color, label=city)
    for ax, title, labels in zip(axes, ["Reduction in uncovered demand (%)", "Fewer uncovered requests per day"],
                                 [range(2020, 2027), "Mon Tue Wed Thu Fri Sat Sun".split()]):
        ax.set_xticks(range(7), labels)
        ax.set_title(title, loc="left", fontsize=13, weight="bold", color=navy, pad=12)
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#dce4eb")
        ax.axhline(0, color=navy, lw=.9)
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, pad=6, colors=navy)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower left", bbox_to_anchor=(.05,.03),
               ncol=2, frameon=False)
    fig.text(.34, .065, "Negative values mean more shortfall. Most dates predate model release.", color=navy)
    fig.savefig(folder / "comparison.png", dpi=160)


if __name__ == "__main__":
    plot()
