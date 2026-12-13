"""Figure 5: the share of spec commits that visibly credit an AI agent, per quarter.

Reads:  figures/data/fig5.csv (written by 09_rq3_credit.py)
Writes: figures/fig5_rq3.png

The thick black line is all spec commits. The coloured lines are the five SDD tools with the
most commits; all 19 tools are in fig5.csv and in tables/table4_rq3_tools.csv. Only quarters with at
least 100 commits for a tool are drawn. The last quarter (2026-Q3) is incomplete because SpecMine
was collected on Jul 14, so it is drawn as an open marker.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # so `import lib` works

import matplotlib  # noqa: E402

matplotlib.use("Agg")  # draw to a file, no window
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from lib.io import output_dir  # noqa: E402

TOP_TOOLS = 5
COLORS = ["#1f77b4", "#ff7f0e", "#2ca02c", "#9467bd", "#d62728"]  # five distinct colours
FIRST_QUARTER = "2025-Q1"  # almost nothing is credited before this, so start here


def main():
    fig5 = pd.read_csv(output_dir("figures/data") / "fig5.csv")
    fig5 = fig5[fig5["quarter"] >= FIRST_QUARTER]
    quarters = sorted(fig5["quarter"].unique())
    position = {q: i for i, q in enumerate(quarters)}

    totals = fig5[fig5["spec_tool"] != "all tools"].groupby("spec_tool")["n_commits"].sum()
    tools = list(totals.sort_values(ascending=False).head(TOP_TOOLS).index)

    fig, ax = plt.subplots(figsize=(9, 4.5))
    for tool, color in [("all tools", "black")] + list(zip(tools, COLORS)):
        rows = fig5[fig5["spec_tool"] == tool].sort_values("quarter")
        if rows.empty:
            continue
        x = [position[q] for q in rows["quarter"]]
        y = 100 * rows["share"]
        is_all = tool == "all tools"
        ax.plot(x, y, marker="o", linewidth=3.5 if is_all else 1.6, color=color,
                label=tool, zorder=3 if is_all else 2)
        partial = rows["partial"].to_numpy()
        if partial.any():  # open marker for the incomplete quarter
            ax.plot([xi for xi, p in zip(x, partial) if p], [yi for yi, p in zip(y, partial) if p],
                    marker="o", linestyle="none", markerfacecolor="white", markeredgecolor=color,
                    markersize=9, zorder=4)

    ax.set_xticks(range(len(quarters)))
    ax.set_xticklabels(quarters, rotation=45, ha="right")
    ax.set_ylabel("Spec commits crediting an agent (%)")
    ax.set_title("Visible AI-agent credit on spec commits, by quarter")
    ax.set_ylim(bottom=0)
    ax.grid(axis="y", alpha=0.3)
    ax.legend(title="SDD tool (5 largest)", fontsize=9, loc="center left", bbox_to_anchor=(1.01, 0.5),
              frameon=False)
    ax.text(0, -0.32, "Open marker = incomplete quarter (data ends Jul 14, 2026). "
                      "Quarters with fewer than 100 commits for a tool are not drawn.",
            transform=ax.transAxes, fontsize=8, color="gray")
    fig.tight_layout()
    out = output_dir("figures") / "fig5_rq3.png"
    fig.savefig(out, dpi=200, bbox_inches="tight")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
