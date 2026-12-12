import pandas as pd

from lib.rules.task_kinds import all_missing_repos, not_as_claimed, task_kind


def test_task_kind():
    assert task_kind("move", "target") == "move (target)"
    assert task_kind("move", "source") == "move (source)"
    assert task_kind("move", "") == "move (source)"   # a move with no role: the named file is the one moved away
    assert task_kind("create", "") == "create"
    assert task_kind("delete", "") == "delete"


def test_not_as_claimed():
    assert not_as_claimed("create", 1) == 1          # should exist, missing
    assert not_as_claimed("modify", 0) == 0          # should exist, present
    assert not_as_claimed("move (target)", 1) == 1
    assert not_as_claimed("delete", 0) == 1          # should be gone, still there
    assert not_as_claimed("delete", 1) == 0
    assert not_as_claimed("move (source)", 0) == 1
    assert not_as_claimed("other", 1) is None


def refs_of(repo, n, n_missing, intent="create", done=1):
    return pd.DataFrame({"repo_name": repo, "task_done": done, "intent": intent,
                         "missing": [1] * n_missing + [0] * (n - n_missing)})


def test_all_missing_repos():
    refs = pd.concat([
        refs_of("a/all-missing", 25, 25),
        refs_of("b/one-present", 25, 24),
        refs_of("c/too-small", 5, 5),
        refs_of("d/mixed-intents", 10, 10),
        refs_of("d/mixed-intents", 10, 10, intent="modify"),
        refs_of("e/unticked-only", 30, 30, done=0),
        refs_of("f/deletes", 30, 30, intent="delete"),
    ])
    assert all_missing_repos(refs, min_refs=20) == {"a/all-missing", "d/mixed-intents"}
    assert all_missing_repos(refs, min_refs=5) == {"a/all-missing", "c/too-small", "d/mixed-intents"}
