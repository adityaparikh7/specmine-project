"""Figure 5: the share of spec commits that visibly credit an AI agent, per quarter and SDD tool.

Reads:  figures/data/fig5.csv (written by 09_rq3_credit.py)
Writes: figures/fig5_rq3.png

Only quarters with at least 100 commits for a tool are drawn. The last quarter
(2026-Q3) is incomplete, because SpecMine was collected on Jul 14, so it is drawn as an open marker.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # so `import lib` works

import matplotlib  # noqa: E402

matplotlib.use("Agg")  # draw to a file, no window
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from lib.io import output_dir  # noqa: E402


def main():
    fig5 = pd.read_csv(output_dir("figures/data") / "fig5.csv")
    quarters = sorted(fig5["quarter"].unique())
    position = {q: i for i, q in enumerate(quarters)}

    fig, ax = plt.subplots(figsize=(8, 4.5))
    for tool, rows in fig5.groupby("spec_tool"):
        rows = rows.sort_values("quarter")
        x = [position[q] for q in rows["quarter"]]
        y = 100 * rows["share"]
        is_all = tool == "all tools"
        line, = ax.plot(x, y, marker="o", linewidth=3 if is_all else 1.5,
                        color="black" if is_all else None, label=tool, zorder=3 if is_all else 2)
        partial = rows["partial"].to_numpy()
        if partial.any():  # open marker for the incomplete quarter
            ax.plot([xi for xi, p in zip(x, partial) if p], [yi for yi, p in zip(y, partial) if p],
                    marker="o", linestyle="none", markerfacecolor="white", markeredgecolor=line.get_color(),
                    markersize=8, zorder=4)

    ax.set_xticks(range(len(quarters)))
    ax.set_xticklabels(quarters, rotation=45, ha="right")
    ax.set_ylabel("Spec commits crediting an agent (%)")
    ax.set_title("Visible AI-agent credit on spec commits, by quarter")
    ax.grid(axis="y", alpha=0.3)
    ax.legend(title="SDD tool (quarters with 100+ commits)", fontsize=8, loc="upper left")
    ax.text(0.99, 0.02, "open marker = incomplete quarter (data ends Jul 14, 2026)",
            transform=ax.transAxes, ha="right", fontsize=8, color="gray")
    fig.tight_layout()
    out = output_dir("figures") / "fig5_rq3.png"
    fig.savefig(out, dpi=200)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
