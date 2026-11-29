"""Collect what the repository maps draw: files, sizes, complexity, links, churn."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field, replace
from pathlib import PurePosixPath
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional

from ..diff.explain import file_churn

#: Directory names whose files support the code rather than ship with it:
#: test fixtures, vendored and generated code, examples, benches and build output.
SUPPORT_DIRS = frozenset(
    {
        "fixtures", "fixture", "__fixtures__", "testdata", "test_data", "sample_projects",
        "vendor", "vendored", "third_party", "node_modules", "site-packages", ".venv",
        "generated", "__generated__", "examples", "example", "benchmarks", "bench",
        "dist", "build",
    }
)  # fmt: skip


def is_support_path(path: str) -> bool:
    """True for a file under a fixture, vendored, generated, example, bench or build folder."""
    return any(part in SUPPORT_DIRS for part in PurePosixPath(path).parts[:-1])


#: Files larger than this are sized by their last indexed line instead of being read.
_MAX_READ_BYTES = 2_000_000


@dataclass
class FileInfo:
    path: str
    loc: int = 1
    functions: int = 0
    max_complexity: int = 0
    total_complexity: int = 0
    churn: int = 0

    @property
    def mean_complexity(self) -> float:
        return self.total_complexity / self.functions if self.functions else 0.0

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "loc": self.loc,
            "functions": self.functions,
            "max_complexity": self.max_complexity,
            "mean_complexity": round(self.mean_complexity, 2),
            "churn": self.churn,
        }


@dataclass(frozen=True)
class FunctionInfo:
    path: str
    name: str
    class_name: Optional[str]
    line: int
    complexity: int

    @property
    def qualname(self) -> str:
        return f"{self.class_name}.{self.name}" if self.class_name else self.name


@dataclass
class RepoSnapshot:
    root: Path
    files: dict[str, FileInfo]
    functions: list[FunctionInfo] = field(default_factory=list)
    links: dict[tuple[str, str], int] = field(default_factory=dict)
    #: How many files :meth:`shipped_only` left out.
    left_out: int = 0

    def shipped_only(self, keep: Iterable[str] = ()) -> "RepoSnapshot":
        """The same snapshot without support files (see :func:`is_support_path`), except ``keep``."""
        keep = set(keep)
        files = {p: f for p, f in self.files.items() if p in keep or not is_support_path(p)}
        return replace(
            self,
            files=files,
            functions=[f for f in self.functions if f.path in files],
            links={pair: n for pair, n in self.links.items() if pair[0] in files and pair[1] in files},
            left_out=len(self.files) - len(files),
        )

    def top_functions(self, n: int = 10) -> list[FunctionInfo]:
        return sorted(self.functions, key=lambda f: (-f.complexity, f.path, f.line))[:n]

    def callers_of(self, path: str) -> list[str]:
        return sorted(src for (src, dst) in self.links if dst == path)

    def hotspots(self, n: int = 10) -> list[FileInfo]:
        """Files that change often and are complex (churn x max complexity)."""
        ranked = [f for f in self.files.values() if f.churn and f.max_complexity]
        return sorted(ranked, key=lambda f: (-(f.churn * f.max_complexity), f.path))[:n]


def _relative(root: Path, absolute: Optional[str]) -> Optional[str]:
    if not absolute:
        return None
    try:
        return Path(absolute).resolve().relative_to(root).as_posix()
    except (ValueError, OSError):
        return None


def _line_count(path: Path) -> Optional[int]:
    try:
        if path.stat().st_size > _MAX_READ_BYTES:
            return None
        with path.open("rb") as handle:
            return max(sum(1 for _ in handle), 1)
    except OSError:
        return None


def snapshot_from_rows(
    root: Path,
    file_paths: Iterable[str],
    function_rows: Iterable[Mapping[str, Any]],
    link_rows: Iterable[Mapping[str, Any]],
    churn: Optional[Mapping[str, int]] = None,
) -> RepoSnapshot:
    """Build a snapshot from plain graph rows. Rows outside ``root`` are ignored."""
    root = Path(root).resolve()
    churn = churn or {}
    files: dict[str, FileInfo] = {}
    for absolute in file_paths:
        rel = _relative(root, absolute)
        if rel:
            files[rel] = FileInfo(path=rel, churn=int(churn.get(rel, 0)))

    functions: list[FunctionInfo] = []
    last_line: Counter = Counter()
    for row in function_rows:
        rel = _relative(root, row.get("path"))
        name = row.get("name")
        if not rel or not name or name == "<module>":
            continue
        info = files.setdefault(rel, FileInfo(path=rel, churn=int(churn.get(rel, 0))))
        complexity = int(row.get("complexity") or 1)
        info.functions += 1
        info.total_complexity += complexity
        info.max_complexity = max(info.max_complexity, complexity)
        last_line[rel] = max(last_line[rel], int(row.get("end_line") or row.get("line") or 1))
        functions.append(FunctionInfo(rel, name, row.get("class_name"), int(row.get("line") or 0), complexity))

    for rel, info in files.items():
        counted = _line_count(root / rel)
        info.loc = counted if counted is not None else max(last_line.get(rel, 1), 1)

    links: dict[tuple[str, str], int] = {}
    for row in link_rows:
        src, dst = _relative(root, row.get("src")), _relative(root, row.get("dst"))
        if src and dst and src != dst and src in files and dst in files:
            links[(src, dst)] = links.get((src, dst), 0) + int(row.get("n") or 1)
    return RepoSnapshot(root=root, files=files, functions=functions, links=links)


class GraphRepoSource:
    """Reads a :class:`RepoSnapshot` for one repository from CGC's graph."""

    def __init__(self, db_manager: Any, graph_name: Optional[str] = None) -> None:
        self._db = db_manager
        self._graph_name = graph_name

    def _run(self, query: str, **params: Any) -> list[dict]:
        from ..core.read_timeout import read_driver

        # read_driver applies the calling tool's read-time ceiling.
        with read_driver(self._db, self._graph_name).session() as session:
            result = session.run(query, **params)
            return [dict(r) for r in (result.data() if hasattr(result, "data") else result)]

    def collect(self, root: Path, churn_commits: int = 300) -> RepoSnapshot:
        root = Path(root).resolve()
        prefix = str(root).rstrip("/") + "/"
        files = [
            r["path"]
            for r in self._run("MATCH (f:File) WHERE f.path STARTS WITH $prefix RETURN f.path AS path", prefix=prefix)
        ]
        functions = self._run(
            "MATCH (fn:Function) WHERE fn.path STARTS WITH $prefix "
            "RETURN fn.path AS path, fn.name AS name, fn.class_context AS class_name, "
            "fn.line_number AS line, fn.end_line AS end_line, fn.cyclomatic_complexity AS complexity",
            prefix=prefix,
        )
        links = self._run(
            "MATCH (a:Function)-[:CALLS]->(b:Function) "
            "WHERE a.path STARTS WITH $prefix AND b.path STARTS WITH $prefix AND a.path <> b.path "
            "RETURN a.path AS src, b.path AS dst, count(*) AS n",
            prefix=prefix,
        )
        return snapshot_from_rows(root, files, functions, links, churn_relative_to(root, churn_commits))


def churn_relative_to(root: Path, commits: int = 300) -> Counter:
    """Recent churn per file, keyed relative to ``root`` even when it is a subdirectory."""
    from ..diff.git_diff import GitError, run_git

    try:
        top = Path(run_git(root, ["rev-parse", "--show-toplevel"]).strip()).resolve()
    except GitError:
        return Counter()
    try:
        prefix = root.resolve().relative_to(top).as_posix()
    except ValueError:
        return Counter()
    raw = file_churn(top, None, commits)
    if prefix in ("", "."):
        return raw
    out: Counter = Counter()
    for path, count in raw.items():
        if path.startswith(prefix + "/"):
            out[path[len(prefix) + 1 :]] = count
    return out


def snapshot_from_git(root: Path) -> RepoSnapshot:
    """A size-only snapshot from ``git ls-files`` for when no graph is indexed."""
    from ..diff.git_diff import GitError, run_git

    root = Path(root).resolve()
    try:
        listed = run_git(root, ["ls-files", "-z"]).split("\0")
    except GitError:
        listed = []
    paths = [str(root / p) for p in listed if p]
    return snapshot_from_rows(root, paths, [], [], churn_relative_to(root))
