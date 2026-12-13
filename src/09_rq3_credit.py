"""RQ3: how often do spec commits visibly credit an AI agent, and do agent-credited
changes name missing files more often?

Reads:  data/derived/agent_credit_commits.parquet, agent_credit_changes.parquet (stage 3),
        data/derived/refs_with_intent.parquet (stages 1-2), the pull_requests table.

Part 1, how often (all spec commits in the study window):
  - the share crediting an agent (and with the app builder Caffeine counted), the three labels
    side by side, the mean share per repository, and how concentrated the credit is
  - the credit by agent, by how it appears (author / trailer / marker) and by SDD tool
  - the quarterly share by SDD tool (Figure 5)
  - one sentence from the pull-request layer: branch prefixes claude/, codex/, copilot/
Part 2, credit and missing files (checked create and modify tasks):
  - the missing rate in agent-credited changes vs. other changes, per status and intent,
    and the create-minus-modify excess in each group, with repository-bootstrap intervals
  - the difference between the two excesses (agent-credited minus other)
  - the same inside repositories that have both kinds of change
  - the same again with agent credit taken only from non-archive commits (most changes have
    one spec commit, often the archive commit, so this checks that the archive commit does not drive it)

"Visible credit" is a lower bound: many people use agents without leaving a trace, and
unlabeled commits are reported as unknown, never as human. Credit on a change means an agent
was credited on a commit of the change's spec, not that it wrote the code.

Writes tables/table4_rq3_*.csv, tables/table4_rq3.md, figures/data/fig5.csv, logs/09_rq3_credit.json.
"""
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # so `import lib` works

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from lib import checks  # noqa: E402
from lib.db import connect  # noqa: E402
from lib.io import (load_config, output_dir, read_derived, write_csv, write_log,  # noqa: E402
                    write_text)

STATUSES = ["archived", "in progress"]
GROUPS = ["agent-credited", "other"]
INTENTS = ["create", "modify"]
MIN_QUARTER_COMMITS = 100   # plot a quarter for a tool only with at least this many commits
PARTIAL_QUARTER = "2026-Q3"  # the snapshot is Jul 14, so this quarter is incomplete


# ---------- small helpers ----------

def pct(x):
    return "" if pd.isna(x) else f"{100 * x:.1f}%"


def ci(values):
    """95% interval of bootstrap draws, ignoring draws where a rate was undefined."""
    values = values[~np.isnan(values)]
    if len(values) == 0:
        return np.nan, np.nan
    return float(np.percentile(values, 2.5)), float(np.percentile(values, 97.5))


def boot_weights(n_repos, draws, seed):
    """One row per resample: how many times each repository was drawn (resampling whole repositories)."""
    rng = np.random.default_rng(seed)
    return rng.multinomial(n_repos, np.full(n_repos, 1.0 / n_repos), size=draws).astype(float)


def to_markdown(df):
    try:
        return df.to_markdown(index=False)
    except Exception:  # tabulate missing
        return df.to_string(index=False)


# ---------- part 1: how often ----------

def prevalence(commits):
    credited = commits["agent_credited"]
    per_repo = commits.groupby("repo_name")["agent_credited"].agg(commits="size", credited="sum")
    big = per_repo[per_repo["commits"] >= 5]
    crediting = per_repo[per_repo["credited"] > 0].sort_values("credited", ascending=False)
    top = max(1, math.ceil(0.10 * len(crediting)))
    summary = {
        "spec commits in window": len(commits),
        "repositories": len(per_repo),
        "share crediting an agent (Caffeine not counted)": credited.mean(),
        "share crediting an agent (Caffeine counted)": commits["credited_with_caffeine"].mean(),
        "share labeled agent-credited": (commits["label"] == "agent-credited").mean(),
        "share labeled likely human": (commits["label"] == "likely human").mean(),
        "share labeled unknown": (commits["label"] == "unknown").mean(),
        "repositories with at least 5 commits": len(big),
        "mean per-repository agent share (repos with >= 5 commits)": (big["credited"] / big["commits"]).mean(),
        "repositories that credit an agent at least once": len(crediting),
        "share of credited commits held by the top 10% of crediting repositories":
            crediting["credited"].head(top).sum() / crediting["credited"].sum() if len(crediting) else np.nan,
    }
    return pd.DataFrame({"metric": list(summary), "value": list(summary.values())})


def by_agent(commits):
    sub = commits[commits["credit_group"].isin(["agent", "app_builder"])]
    t = sub.groupby(["credit_group", "agent"]).agg(
        commits=("commit_sha", "size"), repos=("repo_name", "nunique")).reset_index()
    t["share_of_all_commits"] = t["commits"] / len(commits)
    return t.sort_values("commits", ascending=False)


def by_via(commits):
    sub = commits[commits["agent_credited"]]
    t = sub.groupby("via").agg(commits=("commit_sha", "size")).reset_index()
    t["share_of_credited"] = t["commits"] / len(sub) if len(sub) else np.nan
    return t.sort_values("commits", ascending=False)


def by_tool(commits):
    t = commits.assign(spec_tool=commits["spec_tool"].fillna("unknown")).groupby("spec_tool").agg(
        commits=("commit_sha", "size"), repos=("repo_name", "nunique"),
        credited=("agent_credited", "sum"), credited_with_caffeine=("credited_with_caffeine", "sum")).reset_index()
    t["share"] = t["credited"] / t["commits"]
    t["share_with_caffeine"] = t["credited_with_caffeine"] / t["commits"]
    return t.sort_values("commits", ascending=False)


def quarterly(commits):
    """Figure 5 data: credited share per quarter, per SDD tool and over all tools."""
    q = commits.dropna(subset=["quarter"]).assign(spec_tool=lambda d: d["spec_tool"].fillna("unknown"))
    parts = [q.groupby(["quarter", "spec_tool"]).agg(n_commits=("agent_credited", "size"),
                                                     n_credited=("agent_credited", "sum")).reset_index(),
             q.groupby("quarter").agg(n_commits=("agent_credited", "size"),
                                      n_credited=("agent_credited", "sum")).reset_index().assign(spec_tool="all tools")]
    t = pd.concat(parts, ignore_index=True)
    t["share"] = t["n_credited"] / t["n_commits"]
    t["partial"] = t["quarter"].eq(PARTIAL_QUARTER)
    return t[t["n_commits"] >= MIN_QUARTER_COMMITS].sort_values(["spec_tool", "quarter"]).reset_index(drop=True)


def pr_branches(con):
    prs = con.execute("select head_branch from pull_requests where is_merged = 1").df()
    prefix = prs["head_branch"].fillna("").str.split("/").str[0]
    t = prefix[prefix.isin(["claude", "codex", "copilot"])].value_counts().rename_axis("branch_prefix")
    return t.reset_index(name="merged_prs")


# ---------- part 2: credit and missing files ----------

def checked_population():
    refs = read_derived("refs_with_intent")
    if "change_id" not in refs.columns and "artifact_path" in refs.columns:
        # the change folder is the artifact path without its file name (.../<change>/tasks.md)
        refs["change_id"] = refs["artifact_path"].str.replace(r"/[^/]+$", "", regex=True)
    need = {"repo_name", "change_id", "archived", "analyzable", "task_done", "intent", "missing"}
    if not need <= set(refs.columns):
        raise RuntimeError(f"refs_with_intent.parquet lacks the columns {sorted(need - set(refs.columns))}; "
                           f"its columns are {list(refs.columns)}. Run `python run.py rq1` first, "
                           "or send this message to Claude.")
    pop = refs[refs["analyzable"] & (refs["task_done"] == 1) & refs["intent"].isin(INTENTS)].copy()
    pop["status"] = np.where(pop["archived"], "archived", "in progress")
    pop["missing"] = pop["missing"].astype(int)
    return pop[["repo_name", "change_id", "status", "intent", "missing"]]


def attach_credit(pop, changes, column):
    """Add `group` (agent-credited or other) from a change-level 0/1 column. Returns (rows, share of changes found)."""
    m = pop.merge(changes[["repo_name", "change_id", column]], on=["repo_name", "change_id"], how="left")
    found = m[column].notna()
    m["group"] = np.where(m[column].fillna(0).astype(int) == 1, "agent-credited", "other")
    changes_in_pop = m[["repo_name", "change_id"]].drop_duplicates()
    matched = pop[["repo_name", "change_id"]].drop_duplicates().merge(
        changes[["repo_name", "change_id"]], on=["repo_name", "change_id"])
    return m, len(matched) / len(changes_in_pop), int((~found).sum())


def missing_by_credit(m, definition, draws, seed):
    """Rates per (status, group, intent), the excess in each group, and the difference of excesses."""
    per_repo = m.groupby(["repo_name", "status", "group", "intent"])["missing"].agg(n="size", k="sum").reset_index()
    per_repo["cell"] = per_repo["status"] + "|" + per_repo["group"] + "|" + per_repo["intent"]
    cells = [f"{s}|{g}|{i}" for s in STATUSES for g in GROUPS for i in INTENTS]
    wide = {v: per_repo.pivot_table(index="repo_name", columns="cell", values=v, aggfunc="sum", fill_value=0)
            .reindex(columns=cells, fill_value=0) for v in ("n", "k")}
    N, K = wide["n"].to_numpy(float), wide["k"].to_numpy(float)

    W = boot_weights(len(N), draws, seed)
    with np.errstate(divide="ignore", invalid="ignore"):
        point = K.sum(axis=0) / N.sum(axis=0)
        boot = (W @ K) / (W @ N)
    col = {c: j for j, c in enumerate(cells)}

    rate_rows = []
    for c, j in col.items():
        s, g, i = c.split("|")
        lo, hi = ci(boot[:, j])
        rate_rows.append({"definition": definition, "status": s, "group": g, "intent": i,
                          "n_refs": int(N[:, j].sum()), "n_repos": int((N[:, j] > 0).sum()),
                          "rate": point[j], "rate_lo": lo, "rate_hi": hi})

    excess, diff_rows, ex_point, ex_boot = [], [], {}, {}
    for s in STATUSES:
        for g in GROUPS:
            jc, jm = col[f"{s}|{g}|create"], col[f"{s}|{g}|modify"]
            ex_point[s, g] = point[jc] - point[jm]
            ex_boot[s, g] = boot[:, jc] - boot[:, jm]
            lo, hi = ci(ex_boot[s, g])
            excess.append({"definition": definition, "status": s, "group": g,
                           "excess": ex_point[s, g], "excess_lo": lo, "excess_hi": hi})
        d = ex_boot[s, "agent-credited"] - ex_boot[s, "other"]
        lo, hi = ci(d)
        diff_rows.append({"definition": definition, "status": s,
                          "excess_agent_credited": ex_point[s, "agent-credited"],
                          "excess_other": ex_point[s, "other"],
                          "difference": ex_point[s, "agent-credited"] - ex_point[s, "other"],
                          "difference_lo": lo, "difference_hi": hi})
    return pd.DataFrame(rate_rows), pd.DataFrame(excess), pd.DataFrame(diff_rows)


def within_repository(m, draws, seed):
    """Repositories with checked create tasks in both agent-credited and other changes."""
    create = m[m["intent"] == "create"]
    per = create.groupby(["status", "repo_name", "group"])["missing"].mean().unstack("group")
    rng = np.random.default_rng(seed)
    rows = []
    for s in STATUSES:
        both = per.xs(s, level="status").dropna() if s in per.index.get_level_values("status") else per.iloc[0:0]
        if not {"agent-credited", "other"} <= set(both.columns) or len(both) == 0:
            rows.append({"status": s, "repos": 0})
            continue
        d = (both["agent-credited"] - both["other"]).to_numpy()
        means = d[rng.integers(0, len(d), size=(draws, len(d)))].mean(axis=1)
        lo, hi = ci(means)
        rows.append({"status": s, "repos": len(d),
                     "mean_rate_agent_credited": both["agent-credited"].mean(),
                     "mean_rate_other": both["other"].mean(),
                     "mean_difference": d.mean(), "difference_lo": lo, "difference_hi": hi,
                     "repos_agent_credited_higher": int((d > 0).sum()),
                     "repos_agent_credited_lower": int((d < 0).sum()),
                     "repos_tied": int((d == 0).sum())})
    return pd.DataFrame(rows)


# ---------- main ----------

def main():
    started = time.time()
    config = load_config()
    draws, seed = config["bootstrap_draws"], config["seed"]
    out = output_dir("tables")

    commits = read_derived("agent_credit_commits")
    changes = read_derived("agent_credit_changes")

    # Part 1.
    summary = prevalence(commits)
    agents, via, tools, fig5 = by_agent(commits), by_via(commits), by_tool(commits), quarterly(commits)
    branches = pr_branches(connect(check=False))

    # Part 2.
    pop = checked_population()
    rates, excess, diffs, within = [], [], [], None
    found_share, no_change_row = {}, {}
    for definition, column in [("any spec commit", "agent_change"),
                               ("non-archive commits only", "agent_change_nonarchive")]:
        m, found_share[definition], no_change_row[definition] = attach_credit(pop, changes, column)
        r, e, d = missing_by_credit(m, definition, draws, seed)
        rates.append(r), excess.append(e), diffs.append(d)
        if definition == "any spec commit":
            within = within_repository(m, draws, seed)
    rates, excess, diffs = pd.concat(rates), pd.concat(excess), pd.concat(diffs)

    panels = {"summary": summary, "agents": agents, "via": via, "tools": tools, "branches": branches,
              "missing_rates": rates, "missing_excess": excess, "missing_difference": diffs,
              "within_repository": within}
    for name, table in panels.items():
        write_csv(table, out / f"table4_rq3_{name}.csv")
    write_csv(fig5, output_dir("figures/data") / "fig5.csv")
    write_text(out / "table4_rq3.md", "# Table 4: RQ3, visible AI-agent credit on spec commits\n\n" + "\n\n".join(
        f"## {name}\n\n{to_markdown(table)}" for name, table in panels.items()) + "\n")

    # Sanity checks (recorded in the log; they do not stop the run).
    labels = summary.set_index("metric")["value"]
    label_sum = labels["share labeled agent-credited"] + labels["share labeled likely human"] + labels["share labeled unknown"]
    checks.results.append({"check": "the three label shares add up to 1", "ok": bool(abs(label_sum - 1) < 1e-9),
                           "detail": f"{label_sum:.6f}"})
    checks.results.append({"check": "changes in the checked population found among spec-commit changes (expect ~99%+)",
                           "ok": bool(found_share["any spec commit"] >= 0.95),
                           "detail": f"{found_share['any spec commit']:.4f}"})
    counts = {
        "spec_commits": len(commits),
        "share_agent_credited": round(float(labels["share crediting an agent (Caffeine not counted)"]), 4),
        "checked_create_modify_refs": len(pop),
        "changes_found_share": round(found_share["any spec commit"], 4),
        "refs_without_a_matching_change": no_change_row["any spec commit"],
    }
    write_log("09_rq3_credit", counts, started)

    print(to_markdown(summary.assign(value=summary["value"].map(lambda v: pct(v) if isinstance(v, float) and v <= 1 else v))))
    print("\nCredit by agent:\n" + to_markdown(agents.head(12)))
    print("\nMissing rate, agent-credited vs other changes:\n" + to_markdown(
        rates[rates["definition"] == "any spec commit"].assign(rate=lambda d: d["rate"].map(pct))))
    print("\nDifference of excesses (agent-credited minus other):\n" + to_markdown(diffs))
    print("\nWithin repositories:\n" + to_markdown(within))


if __name__ == "__main__":
    main()
