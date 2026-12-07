"""Unified diff parsing and revision resolution."""

from __future__ import annotations

import pytest

from codegraphcontext.diff.git_diff import (
    GitError,
    parse_unified_diff,
    read_blob,
    resolve_revisions,
    unified_diff,
    validate_revspec,
)

SAMPLE = """\
diff --git a/app/service.py b/app/service.py
index 1111111..2222222 100644
--- a/app/service.py
+++ b/app/service.py
@@ -3,2 +3,3 @@ def total(items):
-    return sum(items)
+    subtotal = sum(items)
+    return subtotal
@@ -10 +11,0 @@ def unused():
-    pass
diff --git a/old.py b/new.py
similarity index 90%
rename from old.py
rename to new.py
index 3333333..4444444 100644
--- a/old.py
+++ b/new.py
@@ -1 +1 @@
-x = 1
+x = 2
diff --git a/gone.py b/gone.py
deleted file mode 100644
index 5555555..0000000
--- a/gone.py
+++ /dev/null
@@ -1,2 +0,0 @@
-def bye():
-    pass
diff --git a/fresh.py b/fresh.py
new file mode 100644
index 0000000..6666666
--- /dev/null
+++ b/fresh.py
@@ -0,0 +1 @@
+def hello(): pass
diff --git a/logo.png b/logo.png
index 7777777..8888888 100644
Binary files a/logo.png and b/logo.png differ
"""


def test_parses_statuses_paths_and_counts():
    files = {(f.old_path, f.path): f for f in parse_unified_diff(SAMPLE)}
    modified = files[("app/service.py", "app/service.py")]
    assert modified.status == "modified"
    assert modified.added == 2 and modified.deleted == 2
    assert [(h.old_start, h.old_count, h.new_start, h.new_count) for h in modified.hunks] == [
        (3, 2, 3, 3),
        (10, 1, 11, 0),
    ]
    assert modified.added_lines == {3, 4}
    assert modified.deleted_lines == {3, 10}

    renamed = files[("old.py", "new.py")]
    assert renamed.status == "renamed"

    deleted = files[("gone.py", None)]
    assert deleted.status == "deleted" and deleted.deleted_lines == {1, 2}

    added = files[(None, "fresh.py")]
    assert added.status == "added" and added.added_lines == {1}

    binary = files[("logo.png", "logo.png")]
    assert binary.binary is True and binary.hunks == []


def test_display_path_prefers_head_side():
    files = parse_unified_diff(SAMPLE)
    assert {f.display_path for f in files} == {"app/service.py", "new.py", "gone.py", "fresh.py", "logo.png"}


@pytest.mark.parametrize("bad", ["--output=/tmp/x", "-p", "HEAD;rm -rf /", "a b", "$(whoami)", ""])
def test_validate_revspec_rejects_options_and_shell_text(bad):
    with pytest.raises(GitError):
        validate_revspec(bad)


@pytest.mark.parametrize("good", ["HEAD", "main..HEAD", "origin/main...feature/x", "HEAD~3", "abc123^", "v1.2.0"])
def test_validate_revspec_accepts_git_revisions(good):
    assert validate_revspec(good) == good


def test_resolve_single_commit_range_and_worktree(git_repo):
    git_repo.write("a.py", "def a():\n    return 1\n")
    first = git_repo.commit("first")
    git_repo.git("checkout", "-q", "-b", "feature")
    git_repo.write("a.py", "def a():\n    return 2\n")
    second = git_repo.commit("second")

    single = resolve_revisions(git_repo.root, "HEAD")
    assert (single.base_sha, single.head_sha, single.working_tree) == (first, second, False)

    ranged = resolve_revisions(git_repo.root, "main...feature")
    assert (ranged.base_sha, ranged.head_sha) == (first, second)

    git_repo.write("a.py", "def a():\n    return 3\n")
    worktree = resolve_revisions(git_repo.root, None)
    assert worktree.working_tree is True and worktree.base_sha == second and worktree.head_sha is None

    text = unified_diff(git_repo.root, worktree)
    assert "+    return 3" in text
    assert read_blob(git_repo.root, None, "a.py") == "def a():\n    return 3\n"
    assert read_blob(git_repo.root, first, "a.py") == "def a():\n    return 1\n"
    assert read_blob(git_repo.root, first, "missing.py") is None


def test_root_commit_diffs_against_empty_tree(git_repo):
    git_repo.write("a.py", "x = 1\n")
    git_repo.commit("root")
    pair = resolve_revisions(git_repo.root, "HEAD")
    assert pair.base_sha is None
    files = parse_unified_diff(unified_diff(git_repo.root, pair))
    assert [(f.status, f.path) for f in files] == [("added", "a.py")]


def test_unknown_revision_raises(git_repo):
    git_repo.write("a.py", "x = 1\n")
    git_repo.commit("root")
    with pytest.raises(GitError):
        resolve_revisions(git_repo.root, "does-not-exist")


def test_toplevel_error_keeps_gits_reason(tmp_path, monkeypatch):
    import pytest

    from codegraphcontext.diff import service
    from codegraphcontext.diff.git_diff import GitError

    def refuse(repo, args, **kwargs):
        raise GitError("detected dubious ownership in repository at '/x'")

    monkeypatch.setattr(service, "run_git", refuse)
    with pytest.raises(GitError) as err:
        service.git_toplevel(tmp_path)
    assert "dubious ownership" in str(err.value)
    assert "safe.directory" in str(err.value)
