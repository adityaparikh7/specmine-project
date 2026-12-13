"""Stage 3: which spec commits visibly credit an AI agent? (RQ3, and a feature for RQ2)

Reads:  spec_file_commits and spec_files (SpecMine tables, through DuckDB)
Writes: data/derived/agent_credit_commits.parquet   one row per spec commit
        data/derived/agent_credit_changes.parquet   one row per (repo_name, change_id)
        tables/agent_unmatched_signals.csv          bot logins and trailer emails the rules did not recognise
        logs/03_agent_credit.json

Steps:
  1. Join every spec commit to its spec file (inner join: commits of files that
     SpecMine kept in spec_files), then make one row per (repo_name, commit_sha).
  2. Keep commits dated inside the study window (2024-01-01 to the snapshot, 2026-07-14).
  3. Find the credit with lib/rules/agent_rules.py: agent author, Co-authored-by
     trailer, or "Generated with" line.
  4. Give each commit one of three labels:
       agent-credited  an agent is visibly credited
       likely human    no credit, a User account, and one of: committed before 2025,
                       or its repository never credits an agent and has no agent-tool spec
                       folder, or its repository credits an agent on at least half its commits
       unknown         everything else (empty or Bot author type, review bots,
                       automation, the app builder Caffeine). Unlabeled is never "human".
  5. Roll the commits up to changes. A change's spec deltas sit at
     <change folder>/specs/<capability>/spec.md, so the change folder is the part of the
     path before /specs/ (only paths inside a changes/ folder).
     A change is agent-credited when at least one of its spec commits is.
"""
import re
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # so `import lib` works

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from lib import checks  # noqa: E402
from lib.db import connect  # noqa: E402
from lib.io import is_sample, output_dir, write_csv, write_derived, write_log  # noqa: E402
from lib.rules import agent_rules  # noqa: E402

# Study window; the end is the snapshot date (config.yaml's snapshot date).
WINDOW_START = pd.Timestamp("2024-01-01", tz="UTC")
WINDOW_END = pd.Timestamp("2026-07-14 23:59:59", tz="UTC")
HUMAN_BEFORE = pd.Timestamp("2025-01-01", tz="UTC")

# SDD tools whose spec folders belong to a coding agent.
AGENT_TOOLS = {"claude_code", "trae", "codex", "opencode", "cursor", "moai", "kilocode"}

# the part of a spec-delta path before /specs/, only inside a changes/ folder
CHANGE_FOLDER = re.compile(r"^((?:.*/)?changes/.+?)/specs/")


def load_tables(con):
    """Three small queries; the heavy lifting happens in pandas below."""
    pairs = con.execute(
        "select c.repo_name as repo_name, c.commit_sha as commit_sha, "
        "c.file_path as file_path, f.spec_tool as spec_tool "
        "from spec_file_commits c join spec_files f on c.file_url_sha16 = f.file_url_sha16").df()
    commits = con.execute(
        "select repo_name, commit_sha, message, author_login, author_name, author_type, committed_at "
        "from spec_file_commits").df()
    tools = con.execute("select distinct repo_name, spec_tool from spec_files").df()
    return pairs, commits, tools


def commit_table(pairs, commits):
    """One row per (repo_name, commit_sha) that has a spec file, with its most common spec tool."""
    keys = ["repo_name", "commit_sha"]
    per_tool = pairs.groupby(keys + ["spec_tool"], dropna=False).size().reset_index(name="n")
    per_tool = per_tool.sort_values(keys + ["n", "spec_tool"], ascending=[True, True, False, True])
    tool = per_tool.drop_duplicates(keys)[keys + ["spec_tool"]]
    n_files = pairs.groupby(keys).size().reset_index(name="n_files")

    df = commits.drop_duplicates(keys).merge(tool, on=keys).merge(n_files, on=keys)
    df["committed_at"] = pd.to_datetime(df["committed_at"], utc=True, errors="coerce")
    return df


def find_credit(df):
    """Add agent, via, credit_group, trailer_agent and the yes/no columns."""
    found = [agent_rules.classify(login, name, message)
             for login, name, message in zip(df["author_login"], df["author_name"], df["message"])]
    found = pd.DataFrame(found, columns=["agent", "via", "credit_group"], index=df.index)
    df = df.join(found)
    df["trailer_agent"] = [agent_rules.trailer_agent(m) for m in df["message"]]
    df["agent_credited"] = df["credit_group"].eq("agent")
    df["credited_with_caffeine"] = df["credit_group"].isin(["agent", "app_builder"])
    df["is_archive_commit"] = df["message"].fillna("").str.contains("archive", case=False)
    return df


def add_labels(df, tools):
    """agent-credited / likely human / unknown (rules in the module docstring)."""
    repo = df.groupby("repo_name")["agent_credited"].agg(repo_credited="sum", repo_commits="size")
    repo["repo_share"] = repo["repo_credited"] / repo["repo_commits"]
    df = df.merge(repo, left_on="repo_name", right_index=True)

    agent_tool_repos = set(tools.loc[tools["spec_tool"].isin(AGENT_TOOLS), "repo_name"])
    never_credits = df["repo_credited"].eq(0) & ~df["repo_name"].isin(agent_tool_repos)
    human_rule = (df["committed_at"] < HUMAN_BEFORE) | never_credits | (df["repo_share"] >= 0.5)
    likely_human = df["credit_group"].eq("none") & df["author_type"].eq("User") & human_rule

    df["label"] = np.select([df["agent_credited"], likely_human], ["agent-credited", "likely human"],
                            default="unknown")
    return df


def unmatched_signals(df):
    """The most common bot logins and trailer emails no rule recognised: candidates to add."""
    bots = df.loc[df["author_type"].eq("Bot") & df["credit_group"].eq("none"), "author_login"]
    rows = [("bot login", login, int(n)) for login, n in bots.value_counts().head(50).items()]
    emails = Counter()
    for message in df["message"]:
        for email in agent_rules.trailer_emails(message):
            e = email.strip().lower()
            if agent_rules.agent_from_email(e) is None:
                if e.endswith("@users.noreply.github.com") and "[bot]" not in e:
                    continue  # a person's GitHub noreply address
                emails[e] += 1
    rows += [("trailer email", e, n) for e, n in emails.most_common(50)]
    return pd.DataFrame(rows, columns=["kind", "value", "n_commits"])


def change_table(pairs, commits):
    """One row per (repo_name, change_id): how many of its spec commits credit an agent."""
    pairs = pairs.copy()
    pairs["change_id"] = pairs["file_path"].str.extract(CHANGE_FOLDER)[0]
    pairs = pairs.dropna(subset=["change_id"]).drop_duplicates(["repo_name", "change_id", "commit_sha"])
    keep = ["repo_name", "commit_sha", "agent_credited", "is_archive_commit"]
    m = pairs[["repo_name", "change_id", "commit_sha"]].merge(commits[keep], on=["repo_name", "commit_sha"])
    m["credited_nonarchive"] = m["agent_credited"] & ~m["is_archive_commit"]

    changes = m.groupby(["repo_name", "change_id"]).agg(
        n_commits=("commit_sha", "size"),
        n_credited=("agent_credited", "sum"),
        n_credited_nonarchive=("credited_nonarchive", "sum"),
        n_archive_commits=("is_archive_commit", "sum"),
    ).reset_index()
    changes["agent_change"] = (changes["n_credited"] >= 1).astype("int8")
    changes["agent_change_nonarchive"] = (changes["n_credited_nonarchive"] >= 1).astype("int8")
    changes["credited_share"] = changes["n_credited"] / changes["n_commits"]
    return changes


def main():
    started = time.time()
    con = connect()

    # Step 1. Join and de-duplicate.
    pairs, raw_commits, tools = load_tables(con)
    df = commit_table(pairs, raw_commits)
    n_commits_all = len(df)

    # Step 2. Study window.
    n_unparsed = int(df["committed_at"].isna().sum())
    df = df[(df["committed_at"] >= WINDOW_START) & (df["committed_at"] <= WINDOW_END)].copy()
    df["quarter"] = df["committed_at"].dt.year.astype(str) + "-Q" + df["committed_at"].dt.quarter.astype(str)

    # Steps 3-4. Credit and labels.
    df = find_credit(df)
    df = add_labels(df, tools)

    # Diagnostics: what did the rules miss?
    missed = unmatched_signals(df)
    write_csv(missed, output_dir("tables") / "agent_unmatched_signals.csv")

    # Step 5. Changes.
    changes = change_table(pairs, df)

    # Checks against the numbers Phase 1 found on the full data (recorded, they do not stop the run).
    n = len(df)
    trailer_share = df["trailer_agent"].notna().mean()
    trailer_no_caffeine = (df["trailer_agent"].notna() & df["trailer_agent"].ne("Caffeine")).mean()
    claude_trailer = df["trailer_agent"].eq("Claude").mean()
    if not is_sample():
        for name, got, want, tol in [
            ("commit-file rows after the inner join", len(pairs), 739165, 0),
            ("distinct commits", n_commits_all, 349159, 0),
            ("agent trailer share, without Caffeine", trailer_no_caffeine, 0.227, 0.02),
            ("agent trailer share, with Caffeine", trailer_share, 0.313, 0.02),
            ("Claude trailer share", claude_trailer, 0.204, 0.02),
        ]:
            checks.results.append({"check": name, "ok": bool(abs(got - want) <= tol),
                                   "detail": f"got {got:.4f}, Phase 1 found {want}"})

    # Outputs.
    keep = ["repo_name", "commit_sha", "committed_at", "quarter", "spec_tool", "n_files",
            "author_login", "author_type", "agent", "via", "credit_group", "trailer_agent",
            "agent_credited", "credited_with_caffeine", "label", "is_archive_commit"]
    commits_out = df[keep].sort_values(["repo_name", "commit_sha"]).reset_index(drop=True)
    changes = changes.sort_values(["repo_name", "change_id"]).reset_index(drop=True)
    write_derived(commits_out, "agent_credit_commits")
    write_derived(changes, "agent_credit_changes")

    counts = {
        "commit_file_rows": len(pairs),
        "distinct_commits": n_commits_all,
        "commits_dated_unparseable": n_unparsed,
        "commits_in_window": n,
        "share_agent_credited": round(float(df["agent_credited"].mean()), 4),
        "share_with_caffeine": round(float(df["credited_with_caffeine"].mean()), 4),
        "share_trailer_without_caffeine": round(float(trailer_no_caffeine), 4),
        "share_likely_human": round(float((df["label"] == "likely human").mean()), 4),
        "share_unknown": round(float((df["label"] == "unknown").mean()), 4),
        "changes": len(changes),
        "agent_changes": int(changes["agent_change"].sum()),
    }
    write_log("03_agent_credit", counts, started)

    print(df["label"].value_counts(normalize=True).round(4).to_string())
    print("\nAgents credited:\n" + df.loc[df["credit_group"].isin(["agent", "app_builder"]), "agent"]
          .value_counts().head(15).to_string())
    print("\nNot recognised (candidates to add to lib/rules/agent_rules.py):\n" + missed.head(20).to_string(index=False))


if __name__ == "__main__":
    main()
