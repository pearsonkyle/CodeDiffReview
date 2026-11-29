"""Read diffs and file contents from git without a shell.

Every git call goes through :func:`run_git`, which passes an argument list to
``subprocess`` (never a shell string) and refuses revision text that could be
read as an option.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Optional

FileStatus = Literal["added", "deleted", "modified", "renamed", "copied"]

#: Characters git allows in the revisions we accept: names, ``~`` ``^`` ``@``
#: ``{}`` suffixes, ``/`` in branch names and ``..`` / ``...`` ranges.
_REVSPEC_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_./~^@{}\-]*$")
_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
_EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
_GIT_TIMEOUT_SECONDS = 120


class GitError(RuntimeError):
    """A git command failed or was refused before running."""


@dataclass(frozen=True)
class Hunk:
    """One ``@@`` block: line ranges on the base (old) and head (new) side."""

    old_start: int
    old_count: int
    new_start: int
    new_count: int


@dataclass
class FileChange:
    """One file in a diff. ``path`` is None for a deletion, ``old_path`` for an addition."""

    path: Optional[str]
    old_path: Optional[str]
    status: FileStatus
    hunks: list[Hunk] = field(default_factory=list)
    added_lines: set[int] = field(default_factory=set)
    deleted_lines: set[int] = field(default_factory=set)
    binary: bool = False

    @property
    def added(self) -> int:
        return len(self.added_lines)

    @property
    def deleted(self) -> int:
        return len(self.deleted_lines)

    @property
    def display_path(self) -> str:
        return self.path or self.old_path or ""


@dataclass(frozen=True)
class RevisionPair:
    """What is being compared. ``head_sha`` None means the working tree."""

    base_sha: Optional[str]
    head_sha: Optional[str]
    revspec: Optional[str]

    @property
    def working_tree(self) -> bool:
        return self.head_sha is None


def validate_revspec(revspec: str) -> str:
    """Return ``revspec`` unchanged, or raise :class:`GitError` if it is unsafe.

    A revision may not start with ``-`` (git would read it as an option) and
    may only contain characters that appear in ref names and range syntax.
    """
    if not isinstance(revspec, str) or not revspec or not _REVSPEC_RE.match(revspec):
        raise GitError(f"Not a revision this tool accepts: {revspec!r}")
    return revspec


def run_git(repo: Path, args: list[str], *, check: bool = True) -> str:
    """Run git in ``repo`` and return stdout as text."""
    try:
        proc = subprocess.run(
            ["git", "-c", "core.quotepath=off", *args],
            cwd=str(repo),
            capture_output=True,
            text=True,
            errors="replace",
            timeout=_GIT_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise GitError(f"git {' '.join(args[:2])} failed: {exc}") from exc
    if check and proc.returncode != 0:
        raise GitError(proc.stderr.strip() or f"git {' '.join(args[:2])} exited {proc.returncode}")
    return proc.stdout


def _rev_parse(repo: Path, rev: str) -> str:
    return run_git(repo, ["rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}"]).strip()


def _first_parent(repo: Path, sha: str) -> Optional[str]:
    out = run_git(repo, ["rev-list", "--parents", "-n", "1", sha]).split()
    return out[1] if len(out) > 1 else None


def resolve_revisions(repo: Path, revspec: Optional[str]) -> RevisionPair:
    """Turn a revspec into a base and head commit.

    * ``None``: uncommitted work (staged and unstaged) against ``HEAD``.
    * ``A..B`` or ``A...B``: the merge base of A and B against B, which is
      what a pull or merge request shows.
    * ``X``: the commit X against its first parent, so a merge commit reads as
      the change its branch brought in.
    """
    repo = Path(repo)
    if revspec is None:
        try:
            head = _rev_parse(repo, "HEAD")
        except GitError as exc:
            raise GitError("The repository has no commits yet.") from exc
        return RevisionPair(base_sha=head, head_sha=None, revspec=None)

    validate_revspec(revspec)
    if ".." in revspec:
        left, _, right = revspec.partition("...") if "..." in revspec else revspec.partition("..")
        left, right = left or "HEAD", right or "HEAD"
        try:
            head = _rev_parse(repo, right)
            base = run_git(repo, ["merge-base", _rev_parse(repo, left), head]).strip()
        except GitError as exc:
            raise GitError(f"Unknown revision range {revspec!r}: {exc}") from exc
        return RevisionPair(base_sha=base or None, head_sha=head, revspec=revspec)

    try:
        head = _rev_parse(repo, revspec)
    except GitError as exc:
        raise GitError(f"Unknown revision {revspec!r}") from exc
    return RevisionPair(base_sha=_first_parent(repo, head), head_sha=head, revspec=revspec)


def unified_diff(repo: Path, pair: RevisionPair) -> str:
    """The zero-context unified diff for ``pair``, with renames detected."""
    base = pair.base_sha or _EMPTY_TREE
    args = ["diff", "--no-color", "--no-ext-diff", "--unified=0", "-M", base]
    if pair.head_sha:
        args.append(pair.head_sha)
    return run_git(Path(repo), args)


def read_blob(repo: Path, rev: Optional[str], path: str) -> Optional[str]:
    """File text at ``rev``, or from the working tree when ``rev`` is None."""
    repo = Path(repo)
    if rev is None:
        target = (repo / path).resolve()
        try:
            target.relative_to(repo.resolve())
        except ValueError:
            return None
        try:
            return target.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None
    out = subprocess.run(
        ["git", "cat-file", "-p", f"{rev}:{path}"],
        cwd=str(repo),
        capture_output=True,
        timeout=_GIT_TIMEOUT_SECONDS,
        check=False,
    )
    if out.returncode != 0:
        return None
    return out.stdout.decode("utf-8", errors="replace")


def _strip_prefix(raw: str) -> Optional[str]:
    raw = raw.strip()
    if raw == "/dev/null":
        return None
    if raw.startswith('"') and raw.endswith('"'):
        raw = raw[1:-1]
    return raw[2:] if raw[:2] in ("a/", "b/") else raw


def parse_unified_diff(text: str) -> list[FileChange]:
    """Parse ``git diff`` output into :class:`FileChange` records."""
    files: list[FileChange] = []
    current: Optional[FileChange] = None
    old_line = new_line = 0

    for line in text.splitlines():
        if line.startswith("diff --git "):
            match = re.match(r"^diff --git a/(.+) b/(.+)$", line)
            old, new = (match.group(1), match.group(2)) if match else (None, None)
            current = FileChange(path=new, old_path=old, status="modified")
            files.append(current)
            continue
        if current is None:
            continue
        if line.startswith("new file mode"):
            current.status, current.old_path = "added", None
        elif line.startswith("deleted file mode"):
            current.status, current.path = "deleted", None
        elif line.startswith("rename from "):
            current.status, current.old_path = "renamed", line[len("rename from ") :]
        elif line.startswith("rename to "):
            current.path = line[len("rename to ") :]
        elif line.startswith("copy from "):
            current.status, current.old_path = "copied", line[len("copy from ") :]
        elif line.startswith("copy to "):
            current.path = line[len("copy to ") :]
        elif line.startswith("Binary files ") or line.startswith("GIT binary patch"):
            current.binary = True
        elif line.startswith("--- ") and not current.hunks:
            if current.status != "added":
                current.old_path = _strip_prefix(line[4:]) or current.old_path
        elif line.startswith("+++ ") and not current.hunks:
            if current.status != "deleted":
                current.path = _strip_prefix(line[4:]) or current.path
        elif line.startswith("@@"):
            match = _HUNK_RE.match(line)
            if not match:
                continue
            hunk = Hunk(
                old_start=int(match.group(1)),
                old_count=int(match.group(2)) if match.group(2) is not None else 1,
                new_start=int(match.group(3)),
                new_count=int(match.group(4)) if match.group(4) is not None else 1,
            )
            current.hunks.append(hunk)
            old_line, new_line = hunk.old_start, hunk.new_start
        elif current.hunks:
            if line.startswith("+"):
                current.added_lines.add(new_line)
                new_line += 1
            elif line.startswith("-"):
                current.deleted_lines.add(old_line)
                old_line += 1
            elif line.startswith(" "):
                old_line += 1
                new_line += 1
    return files
