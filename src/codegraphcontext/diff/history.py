"""What git history says about a change: churn and co-change partners.

One ``git log --name-only`` walk gives both. A *co-change partner* of a file is
another file that changed in the same commits most of the time. When a diff
edits a file but leaves out a partner that nearly always changes with it, the
reviewer is told, because a missing schema, migration, client or test update
is a common reason a merge request needs a second round.

The idea follows repowise's change-risk co-change signal; this is a small,
dependency-free version of it that reads git directly.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional

from .git_diff import GitError, run_git

#: Commits read per explanation.
HISTORY_COMMITS = 500
#: Commits touching more files than this (formatting sweeps, vendoring,
#: renames) say nothing about which files belong together.
MAX_FILES_PER_COMMIT = 30
#: A pair must share at least this many commits to be reported.
MIN_SUPPORT = 3
#: Share of the changed file's commits that also touched the partner.
MIN_CONFIDENCE = 0.6
#: Partners reported per changed file, strongest first.
MAX_PARTNERS_PER_FILE = 3

_COMMIT_MARK = "\x1ecommit"


@dataclass
class History:
    """Per-file commit counts and each commit's file set, newest first."""

    churn: Counter = field(default_factory=Counter)
    commits: list[frozenset[str]] = field(default_factory=list)


@dataclass(frozen=True)
class CoChangeHint:
    """``partner`` changed with ``path`` in ``shared`` of its ``commits`` commits."""

    path: str
    partner: str
    shared: int
    commits: int

    @property
    def confidence(self) -> float:
        return round(self.shared / self.commits, 2) if self.commits else 0.0

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "partner": self.partner,
            "shared_commits": self.shared,
            "commits": self.commits,
            "confidence": self.confidence,
        }


def read_history(repo: Path, rev: Optional[str], limit: int = HISTORY_COMMITS) -> History:
    """Walk the last ``limit`` commits reachable from ``rev`` (``HEAD`` when ``None``)."""
    args = ["log", f"-n{int(limit)}", "--format=%x1ecommit", "--name-only", "--no-renames"]
    if rev:
        args.append(rev)
    try:
        out = run_git(Path(repo), args)
    except GitError:
        return History()
    history = History()
    for block in out.split(_COMMIT_MARK):
        paths = frozenset(line.strip() for line in block.splitlines() if line.strip())
        if not paths:
            continue
        history.commits.append(paths)
        history.churn.update(paths)
    return history


def missing_partners(
    history: History,
    changed_paths: Iterable[str],
    tracked: set[str],
    *,
    min_support: int = MIN_SUPPORT,
    min_confidence: float = MIN_CONFIDENCE,
    max_files_per_commit: int = MAX_FILES_PER_COMMIT,
    per_file: int = MAX_PARTNERS_PER_FILE,
) -> list[CoChangeHint]:
    """Strong co-change partners of ``changed_paths`` that the diff leaves out.

    ``tracked`` is the set of files that exist at head: a partner that was
    deleted since is not something the author forgot to edit.
    """
    changed = sorted(set(changed_paths))
    changed_set = set(changed)
    focused = [c for c in history.commits if len(c) <= max_files_per_commit]
    hints: list[CoChangeHint] = []
    for path in changed:
        own = [c for c in focused if path in c]
        if len(own) < min_support:
            continue
        together: Counter = Counter()
        for commit in own:
            together.update(p for p in commit if p != path)
        found = []
        for partner, shared in together.items():
            if partner in changed_set or partner not in tracked:
                continue
            hint = CoChangeHint(path=path, partner=partner, shared=shared, commits=len(own))
            if shared >= min_support and hint.confidence >= min_confidence:
                found.append(hint)
        found.sort(key=lambda h: (-h.confidence, -h.shared, h.partner))
        hints.extend(found[:per_file])
    return hints


def tracked_files(repo: Path, rev: Optional[str]) -> set[str]:
    """Files present at ``rev``, or in the index for the working tree."""
    args = ["ls-tree", "-r", "--name-only", rev] if rev else ["ls-files"]
    try:
        out = run_git(Path(repo), args)
    except GitError:
        return set()
    return {line.strip() for line in out.splitlines() if line.strip()}
