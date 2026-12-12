"""Figures 3 and 4 of the paper (RQ2), drawn from the tables 06 wrote.

Figure 3  ticked tasks whose file is NOT in the state the task claims, per task kind,
          archived vs in-progress changes, with 95% intervals. For create, modify and
          move targets that means the file is missing; for delete and move sources it
          means the file is still there.
Figure 4  create excess over the modify noise floor (archived, ticked) per band of each
          repository characteristic, with 95% intervals: all repositories (hollow) and
          without the all-missing repositories (filled). The dashed line is the overall excess.

Writes figures/fig3_rq2_task_kind.png/.pdf and figures/fig4_rq2_repo_excess.png/.pdf.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # so `import lib` works

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from lib.io import output_dir  # noqa: E402

# Same colors as figures_rq1.py: blue = the main series, orange = the contrasting one.
COLORS = {"archived": "#3B6EA8", "in progress": "#D08C3B", "all": "#8A97A6", "excl": "#3B6EA8"}
KINDS = ["create", "modify", "move (target)", "delete", "move (source)"]
KIND_LABEL = {"create": "create", "modify": "modify", "move (target)": "move\ntarget",
              "delete": "delete", "move (source)": "move\nsource"}
XLIM = (-8, 16)  # Figure 4 excess axis, in points
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})


def save(fig, name):
    out = output_dir("figures")
    for ext in ("png", "pdf"):
        fig.savefig(out / f"{name}.{ext}", dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"wrote figures/{name}.png/.pdf")


def figure3(t):
    kinds = [k for k in KINDS if k in set(t["kind"])]
    fig, ax = plt.subplots(figsize=(5.6, 2.8))
    for k, status in enumerate(["archived", "in progress"]):
        d = t[t["status"] == status].set_index("kind").reindex(kinds)
        x = np.arange(len(kinds)) + (k - 0.5) * 0.38
        rate = d["mismatch"].to_numpy() * 100
        err = np.vstack([rate - d["mismatch_ci_lo"].to_numpy() * 100, d["mismatch_ci_hi"].to_numpy() * 100 - rate])
        ax.bar(x, rate, 0.36, yerr=err, color=COLORS[status], capsize=2, label=status,
               error_kw={"elinewidth": 0.8})
        for xi, ri, ti in zip(x, rate, rate + err[1]):
            if not np.isnan(ri):
                ax.text(xi, ti + 1.2, f"{ri:.0f}", ha="center", va="bottom", fontsize=7)
    ax.axvline(2.5, color="#999999", lw=0.6, ls=":")
    ax.text(1.0, 99, "file should exist", ha="center", va="top", fontsize=7.5, color="#555555")
    ax.text(3.5, 99, "file should be gone", ha="center", va="top", fontsize=7.5, color="#555555")
    ax.set_xticks(range(len(kinds)), [KIND_LABEL[k] for k in kinds])
    ax.set_ylim(0, 100)
    ax.set_ylabel("Ticked tasks, file not as claimed (%)")
    ax.legend(frameon=False, fontsize=8, loc="center left")
    fig.tight_layout()
    save(fig, "fig3_rq2_task_kind")


def figure4(f, fx, overall):
    features = list(dict.fromkeys(f["feature"]))
    ncol = 4
    nrow = int(np.ceil(len(features) / ncol))
    fig, axes = plt.subplots(nrow, ncol, figsize=(7.2, 1.9 * nrow + 0.4), sharex=True)
    axes = np.atleast_1d(axes).ravel()
    for ax, feat in zip(axes, features):
        d = f[f["feature"] == feat].reset_index(drop=True)
        dx = fx[fx["feature"] == feat].set_index("band").reindex(d["band"]).reset_index()
        y = np.arange(len(d))[::-1]
        for frame, color, offset, filled, label in [(d, COLORS["all"], 0.16, False, "all repositories"),
                                                    (dx, COLORS["excl"], -0.16, True, "without all-missing repositories")]:
            e = frame["excess"].to_numpy() * 100
            lo, hi = frame["excess_ci_lo"].to_numpy() * 100, frame["excess_ci_hi"].to_numpy() * 100
            ax.errorbar(e, y + offset, xerr=[e - lo, hi - e], fmt="o", ms=4, color=color, lw=0.9, capsize=0,
                        mfc=color if filled else "white", mec=color, label=label)
            for ei, yi in zip(e, y + offset):  # a point beyond the axis: an arrow at the edge with its value
                if ei < XLIM[0] or ei > XLIM[1]:
                    edge = XLIM[0] if ei < XLIM[0] else XLIM[1]
                    ax.annotate(f"{ei:+.0f}", (edge, yi), xytext=(edge + (1.2 if ei < XLIM[0] else -1.2), yi),
                                fontsize=6.5, color=color, va="center", ha="left" if ei < XLIM[0] else "right")
                    ax.plot(edge, yi, marker="<" if ei < XLIM[0] else ">", ms=4, color=color, clip_on=False)
        ax.axvline(0, color="#999999", lw=0.6)
        ax.axvline(overall * 100, color="#3B6EA8", lw=0.6, ls="--")
        ax.set_yticks(y, d["band"], fontsize=7)
        ax.set_title(d["label"].iloc[0], fontsize=8.5)
        ax.set_xlim(*XLIM)
    for ax in axes[len(features):]:
        ax.axis("off")
    for ax in axes[-ncol:]:
        ax.set_xlabel("Create excess (pts)", fontsize=8)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, frameon=False, fontsize=8, loc="lower center", ncol=2, bbox_to_anchor=(0.5, -0.02))
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    save(fig, "fig4_rq2_repo_excess")


def main():
    tables = output_dir("tables")
    figure3(pd.read_csv(tables / "rq2_task_kind.csv"))
    robust = pd.read_csv(tables / "rq2_robustness.csv")
    overall = robust.loc[robust["version"].str.startswith("without the") & robust["version"].str.endswith("all-missing repositories"),
                         "excess"].iloc[0]
    figure4(pd.read_csv(tables / "rq2_repo_features.csv"),
            pd.read_csv(tables / "rq2_repo_features_without_all_missing.csv"), overall)


if __name__ == "__main__":
    main()
