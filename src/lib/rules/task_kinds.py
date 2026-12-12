"""Task kinds for RQ2, and what state each kind says the file should be in.

    task_kind("move", "target") -> "move (target)"    the file a move should produce
    task_kind("move", "source") -> "move (source)"    the file a move should take away
    task_kind("create", "")     -> "create"

A ticked task is "not as claimed" when its file is missing although it should be
present (create, modify, move target), or present although it should be gone
(delete, move source). Tasks of kind 'other' make no clear claim.

all_missing_repos flags repositories in which EVERY ticked create/modify ref names a
missing file (with at least min_refs such refs). These are typically spec-only
repositories whose code lives in another repository; RQ2 reports results with and
without them, and RQ3 examines why.
"""
SHOULD_BE_GONE = {"delete", "move (source)"}
SHOULD_EXIST = {"create", "modify", "move (target)"}


def task_kind(intent, move_role):
    if intent == "move":
        return "move (target)" if move_role == "target" else "move (source)"
    return intent


def not_as_claimed(kind, missing):
    """1 if the file is not in the state the ticked task claims, 0 if it is, None for kinds with no claim."""
    if kind in SHOULD_BE_GONE:
        return 1 - int(missing)
    if kind in SHOULD_EXIST:
        return int(missing)
    return None


def all_missing_repos(refs, min_refs=20):
    """Repositories where every ticked create/modify ref (archived or not) names a missing file.

    refs: a DataFrame with repo_name, task_done, intent and missing columns."""
    d = refs[(refs["task_done"] == 1) & refs["intent"].isin(["create", "modify"])]
    g = d.groupby("repo_name")["missing"].agg(["size", "mean"])
    return set(g.index[(g["size"] >= min_refs) & (g["mean"] == 1)])
