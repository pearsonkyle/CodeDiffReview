"""``cgc explain-diff`` and ``cgc map``: thin CLI wrappers over diff/ and viz/."""

from __future__ import annotations

import json
import webbrowser
from pathlib import Path
from typing import Any, Optional

from rich.console import Console

from ..diff.explain import DiffExplanation, plural
from ..diff.git_diff import GitError
from ..diff.render import render_markdown, render_text
from ..diff.service import explain_diff, git_toplevel, graph_covers
from ..viz.repo_data import GraphRepoSource, RepoSnapshot, snapshot_from_git
from ..viz.reports import render_diff_report, render_repo_map

FORMATS = ("text", "markdown", "json", "html")


def repo_snapshot(db_manager: Any, root: Path) -> RepoSnapshot:
    """The graph's view of ``root`` when indexed, else sizes from git."""
    indexed = graph_covers(db_manager, root) if db_manager is not None else None
    if indexed is None:
        return snapshot_from_git(root)
    snapshot = GraphRepoSource(db_manager).collect(root)
    return snapshot if snapshot.files else snapshot_from_git(root)


def report_snapshot(result: DiffExplanation, snapshot: RepoSnapshot) -> RepoSnapshot:
    """Shipped code, plus every file the diff changes or reaches, even fixtures or vendored code."""
    touched = {f.path for f in result.files}
    for impact in result.impacts.values():
        touched.update(c.path for c in impact.outside_production + impact.outside_tests + impact.transitive)
    return snapshot.shipped_only(keep=touched)


def format_explanation(result: DiffExplanation, fmt: str, db_manager: Any, root: Path) -> str:
    if fmt == "json":
        return json.dumps(result.to_dict(), indent=2)
    if fmt == "markdown":
        return render_markdown(result)
    if fmt == "html":
        title = f"Diff explanation · {root.name} · {result.revspec or 'working tree'}"
        return render_diff_report(result, report_snapshot(result, repo_snapshot(db_manager, root)), title=title)
    return render_text(result)


def run_explain_diff(
    console: Console,
    db_manager: Any,
    graph_builder: Any,
    revspec: Optional[str],
    repo: Optional[str],
    fmt: str,
    output: Optional[str],
    depth: int,
    use_graph: bool,
) -> int:
    fmt = fmt.lower()
    if fmt not in FORMATS:
        console.print(f"[red]Unknown --format '{fmt}' (expected one of {', '.join(FORMATS)})[/red]")
        return 2
    try:
        root = git_toplevel(Path(repo or ".").resolve())
        result = explain_diff(db_manager, graph_builder, root, revspec, depth=depth, use_graph=use_graph)
    except GitError as exc:
        console.print(f"[red]{exc}[/red]")
        return 1
    text = format_explanation(result, fmt, db_manager if use_graph else None, root)
    if output:
        Path(output).write_text(text, encoding="utf-8")
        console.print(f"[green]✓[/green] {result.headline()} Wrote {fmt} to [bold]{output}[/bold]")
    elif fmt == "html":
        target = Path("cgc-diff.html")
        target.write_text(text, encoding="utf-8")
        console.print(f"[green]✓[/green] {result.headline()} Wrote [bold]{target}[/bold]")
    else:
        print(text)
    return 0


def run_map(
    console: Console,
    db_manager: Any,
    repo: Optional[str],
    output: Optional[str],
    open_browser: bool,
    include_all: bool = False,
) -> int:
    root = Path(repo or ".").resolve()
    if repo is None:
        try:
            root = git_toplevel(root)
        except GitError:
            pass
    if graph_covers(db_manager, root) is None:
        console.print(f"[red]{root} is not indexed.[/red] Run [bold]cgc index {root}[/bold] first.")
        return 1
    snapshot = GraphRepoSource(db_manager).collect(root)
    if not include_all:
        snapshot = snapshot.shipped_only()
    try:
        top = git_toplevel(root)
        label = top.name if top == root else f"{top.name}/{root.relative_to(top).as_posix()}"
    except (GitError, ValueError):
        label = root.name
    html = render_repo_map(snapshot, title=f"{label} · code map")
    target = Path(output or "cgc-map.html")
    target.write_text(html, encoding="utf-8")
    console.print(
        f"[green]✓[/green] Mapped {plural(len(snapshot.files), 'file')} and {plural(len(snapshot.links), 'call link')} to [bold]{target}[/bold]"
    )
    if snapshot.left_out:
        console.print(
            f"Left out {plural(snapshot.left_out, 'fixture, vendored or generated file')}; pass --all to draw them."
        )
    if open_browser:
        webbrowser.open(target.resolve().as_uri())
    return 0
