"""Wire the diff explainer to a live CGC database. Shared by the CLI and MCP server."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from .explain import DiffExplainer, DiffExplanation
from .git_diff import GitError, run_git
from .impact import CypherGraphReader
from .parsing import GraphBuilderSourceParser


def git_toplevel(path: Path) -> Path:
    """The working tree root that contains ``path``."""
    try:
        return Path(run_git(Path(path), ["rev-parse", "--show-toplevel"]).strip()).resolve()
    except GitError as exc:
        reason = str(exc)
        if "dubious ownership" in reason:
            raise GitError(
                f"git refuses to read {path}: {reason}. Run `git config --global --add safe.directory {path}` "
                "or run cdr as the repository's owner."
            ) from exc
        raise GitError(f"{path} is not inside a git repository") from exc


def indexed_roots(db_manager: Any) -> list[Path]:
    """Repository roots present in the graph."""
    from ..core.read_timeout import read_driver

    with read_driver(db_manager).session() as session:
        result = session.run("MATCH (r:Repository) RETURN r.path AS path")
        rows = result.data() if hasattr(result, "data") else [dict(r) for r in result]
    return [Path(r["path"]).resolve() for r in rows if r.get("path")]


def _safe_indexed_roots(db_manager: Any) -> list[Path]:
    try:
        return indexed_roots(db_manager)
    except Exception:  # an unreachable graph means "not indexed", not a crash
        return []


def _overlap(roots: list[Path], root: Path) -> Optional[Path]:
    for indexed in roots:
        if indexed == root or root in indexed.parents or indexed in root.parents:
            return indexed
    return None


def graph_covers(db_manager: Any, root: Path) -> Optional[Path]:
    """The indexed root that overlaps ``root`` (equal, inside it, or containing it)."""
    return _overlap(_safe_indexed_roots(db_manager), Path(root).resolve())


def explain_diff(
    db_manager: Any,
    graph_builder: Any,
    repo: Path,
    revspec: Optional[str] = None,
    depth: int = 2,
    use_graph: bool = True,
) -> DiffExplanation:
    """Explain ``revspec`` in the repository at ``repo`` using the graph when it is indexed."""
    # Read the graph first: a read that times out must surface as a timeout
    # even when the repository argument turns out to be wrong.
    roots = _safe_indexed_roots(db_manager) if use_graph and db_manager is not None else []
    root = git_toplevel(Path(repo))
    reader = None
    if roots and _overlap(roots, root) is not None:
        reader = CypherGraphReader(db_manager, root)
    result = DiffExplainer(root, GraphBuilderSourceParser(graph_builder), reader).explain(revspec, depth=depth)
    if use_graph and reader is None and db_manager is not None:
        from .explain import Lane

        result.lanes["impact"] = Lane("unavailable", f"{root} is not indexed; run `cdr index {root}` to see callers")
    return result
