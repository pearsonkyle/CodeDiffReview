"""Co-change partners: files that usually change with the diff but are missing from it."""

from __future__ import annotations

from codegraphcontext.diff.history import CoChangeHint, missing_partners, read_history


def _history(git_repo, rounds: int = 4) -> None:
    git_repo.write("api/schema.py", "A = 0\n")
    git_repo.write("api/client.py", "B = 0\n")
    git_repo.write("docs/notes.md", "n\n")
    git_repo.commit("base")
    for i in range(1, rounds + 1):
        git_repo.write("api/schema.py", f"A = {i}\n")
        git_repo.write("api/client.py", f"B = {i}\n")
        git_repo.commit(f"schema and client {i}")
    git_repo.write("docs/notes.md", "changed alone\n")
    git_repo.commit("notes")


def test_read_history_counts_churn_and_commits(git_repo):
    _history(git_repo)
    history = read_history(git_repo.root, None)
    assert history.churn["api/schema.py"] == 5
    assert history.churn["docs/notes.md"] == 2
    assert len(history.commits) == 6


def test_partner_missing_from_the_diff_is_reported(git_repo):
    _history(git_repo)
    git_repo.write("api/schema.py", "A = 99\n")
    history = read_history(git_repo.root, None)
    hints = missing_partners(history, ["api/schema.py"], tracked={"api/schema.py", "api/client.py"})
    assert hints == [
        CoChangeHint(path="api/schema.py", partner="api/client.py", shared=5, commits=5),
    ]
    assert hints[0].confidence == 1.0
    assert hints[0].to_dict()["confidence"] == 1.0


def test_partner_already_in_the_diff_is_not_reported(git_repo):
    _history(git_repo)
    history = read_history(git_repo.root, None)
    hints = missing_partners(history, ["api/schema.py", "api/client.py"], tracked={"api/schema.py", "api/client.py"})
    assert hints == []


def test_weak_or_deleted_partners_are_left_out(git_repo):
    _history(git_repo, rounds=1)
    history = read_history(git_repo.root, None)
    # Two shared commits is below the default support of three.
    assert missing_partners(history, ["api/schema.py"], tracked={"api/client.py"}) == []
    _history_more = read_history(git_repo.root, None)
    # A partner no longer tracked at head is not something to go and edit.
    assert missing_partners(_history_more, ["api/schema.py"], tracked=set(), min_support=1) == []


def test_sweeping_commits_are_ignored(git_repo):
    git_repo.write("a.py", "x = 0\n")
    git_repo.commit("base")
    for i in range(4):
        for n in range(40):
            git_repo.write(f"bulk/f{n}.py", f"x = {i}\n")
        git_repo.write("a.py", f"x = {i}\n")
        git_repo.commit(f"format everything {i}")
    history = read_history(git_repo.root, None)
    tracked = {f"bulk/f{n}.py" for n in range(40)}
    assert missing_partners(history, ["a.py"], tracked=tracked) == []


def test_history_of_a_repo_without_commits_is_empty(tmp_path):
    history = read_history(tmp_path, None)
    assert history.commits == [] and not history.churn
