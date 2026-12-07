"""Self-contained HTML reports: a repository map and a diff review page.

Python computes every position (see :mod:`.layout`); the page's script only
draws. The page loads nothing from the network, and every name from the
repository reaches the DOM through ``textContent``, never as markup.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from html import escape
from pathlib import PurePosixPath
from statistics import median
from typing import Any, Optional

from ..diff.explain import DiffExplanation
from .layout import TreeNode, build_tree, pack_circles, pack_tree, spread_clusters, treemap
from .report_assets import PAGE_TEMPLATE
from .repo_data import RepoSnapshot

#: Max cyclomatic complexity bands, low to high.
#: Thresholds follow the common McCabe reading: 10 and under is low risk,
#: over 50 is very hard to test.
_BANDS = [
    (5, "Simple", "#2dd4bf"),
    (10, "Low", "#4ade80"),
    (20, "Moderate", "#facc15"),
    (50, "High", "#fb923c"),
    (math.inf, "Very high", "#f87171"),
]
_NO_FUNCTIONS = {"label": "No functions", "color": "#3a3f47", "max": 0}
_CLUSTER_COLORS = [
    "#f4a582",
    "#92c5de",
    "#b8e186",
    "#fdb863",
    "#c2a5cf",
    "#80cdc1",
    "#f1b6da",
    "#d9ef8b",
    "#a6dba0",
    "#fddbc7",
    "#9ecae1",
    "#fdd0a2",
    "#bcbddc",
    "#c7e9c0",
]
_ARCH_W, _ARCH_H = 1200, 760
_PACK_SIZE = 760
_TREE_W, _TREE_H = 1160, 560
# Portrait layout for phones, so cells stay tall enough to see and tap.
_NARROW_W, _NARROW_H = 420, 640


def complexity_band(max_complexity: int) -> dict:
    if not max_complexity:
        return dict(_NO_FUNCTIONS)
    for upper, label, color in _BANDS:
        if max_complexity <= upper:
            return {"label": label, "color": color, "max": upper if upper != math.inf else None}
    return dict(_NO_FUNCTIONS)  # unreachable


def _json_for_script(data: Any) -> str:
    """JSON that cannot end its ``<script>`` element or open a comment."""
    text = json.dumps(data, separators=(",", ":"), ensure_ascii=False)
    return (
        text.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _page(kind: str, title: str, payload: dict) -> str:
    payload = {**payload, "kind": kind, "title": title}
    return PAGE_TEMPLATE.replace("{{TITLE}}", escape(title)).replace("{{DATA}}", _json_for_script(payload))


def _common_prefix(paths: list[str]) -> str:
    parts = [PurePosixPath(p).parts[:-1] for p in paths]
    if not parts:
        return ""
    prefix = []
    for column in zip(*parts):
        if len(set(column)) != 1:
            break
        prefix.append(column[0])
    return "/".join(prefix)


def _cluster_of(path: str, prefix: str, depth: int) -> str:
    rel = path[len(prefix) + 1 :] if prefix and path.startswith(prefix + "/") else path
    dirs = PurePosixPath(rel).parts[:-1]
    return "/".join(dirs[:depth]) if dirs else "(root)"


def _choose_clusters(paths: list[str]) -> tuple[str, dict[str, str]]:
    prefix = _common_prefix(paths)
    chosen: dict[str, str] = {}
    for depth in range(1, 5):
        chosen = {p: _cluster_of(p, prefix, depth) for p in paths}
        if len(set(chosen.values())) >= 10:
            break
    return prefix, chosen


def _display(path: str, prefix: str) -> str:
    return path[len(prefix) + 1 :] if prefix and path.startswith(prefix + "/") else path


def repo_map_payload(snapshot: RepoSnapshot, title: str) -> dict:
    """Positions and side-panel data for the architecture and complexity views."""
    paths = sorted(snapshot.files)
    prefix, cluster_of = _choose_clusters(paths)
    sizes: dict[str, int] = {}
    for p in paths:
        sizes[cluster_of[p]] = sizes.get(cluster_of[p], 0) + 1
    cluster_links: dict[tuple[str, str], int] = {}
    for (src, dst), n in snapshot.links.items():
        a, b = sorted((cluster_of[src], cluster_of[dst]))
        if a != b:
            cluster_links[(a, b)] = cluster_links.get((a, b), 0) + n
    dot_r = {p: min(2.2 + math.sqrt(snapshot.files[p].loc) / 6.5, 11.0) for p in paths}
    blobs: dict[str, list[tuple[str, float, float]]] = {}
    blob_r: dict[str, float] = {}
    for name in sizes:
        members = sorted((p for p in paths if cluster_of[p] == name), key=lambda p: (-dot_r[p], p))
        centers = pack_circles([dot_r[p] + 0.9 for p in members])
        mx = sum(x for x, _ in centers) / len(centers)
        my = sum(y for _, y in centers) / len(centers)
        blobs[name] = [(p, x - mx, y - my) for p, (x, y) in zip(members, centers)]
        blob_r[name] = max(math.hypot(x - mx, y - my) + dot_r[p] for p, (x, y) in zip(members, centers)) + 4
    # Fit the blobs to about a sixth of the canvas, so the map reads the
    # same for 50 files or 5,000.
    total_area = sum(math.pi * r * r for r in blob_r.values())
    scale = math.sqrt(0.16 * _ARCH_W * _ARCH_H / total_area) if total_area else 1.0
    discs = spread_clusters(sizes, cluster_links, _ARCH_W, _ARCH_H, radii={n: r * scale for n, r in blob_r.items()})
    names = list(discs)
    color = {n: _CLUSTER_COLORS[i % len(_CLUSTER_COLORS)] for i, n in enumerate(names)}

    files_out: list[dict] = []
    index_of: dict[str, int] = {}
    for name in names:
        cx, cy, _ = discs[name]
        for p, dx, dy in blobs[name]:
            info = snapshot.files[p]
            index_of[p] = len(files_out)
            files_out.append(
                {
                    "p": p,
                    "c": names.index(name),
                    "x": round(cx + dx * scale, 2),
                    "y": round(cy + dy * scale, 2),
                    "s": round(dot_r[p] * scale, 2),
                    "cx": info.max_complexity,
                    "fn": info.functions,
                    "loc": info.loc,
                }
            )
    callers: dict[str, list[int]] = {}
    for src, dst in snapshot.links:
        callers.setdefault(str(index_of[dst]), []).append(index_of[src])
    for key in callers:
        callers[key] = sorted(set(callers[key]))

    max_band = max(cluster_links.values()) if cluster_links else 1
    bands = [
        {"a": names.index(a), "b": names.index(b), "w": n, "width": round(2 + 12 * math.sqrt(n / max_band), 2)}
        for (a, b), n in sorted(cluster_links.items(), key=lambda kv: kv[1])[-28:]
    ]

    tree = build_tree({p: snapshot.files[p].loc for p in paths})
    packed = pack_tree(tree, _PACK_SIZE, padding=2.5)
    nodes = []
    dir_stats: dict[str, list[int]] = {}
    for p in paths:
        parts = PurePosixPath(p).parts
        for i in range(1, len(parts)):
            dir_stats.setdefault("/".join(parts[:i]), []).append(snapshot.files[p].max_complexity)
    for node in packed:
        if not node.path:
            continue
        entry = {
            "p": node.path,
            "n": node.name,
            "x": round(node.x, 2),
            "y": round(node.y, 2),
            "r": round(node.r, 2),
            "d": node.depth,
            "leaf": node.is_leaf,
        }
        if node.is_leaf:
            info = snapshot.files.get(node.path)
            entry["cx"] = info.max_complexity if info else 0
            entry["loc"] = info.loc if info else 0
        else:
            scores = [s for s in dir_stats.get(node.path, []) if s]
            entry["avg"] = round(sum(scores) / len(scores), 1) if scores else 0
        nodes.append(entry)

    with_functions = [f for f in snapshot.files.values() if f.functions]
    dir_rank = []
    for directory, scores in dir_stats.items():
        scored = [s for s in scores if s]
        if len(scored) >= 3:
            dir_rank.append(
                {
                    "path": _display(directory, prefix) or directory,
                    "files": len(scores),
                    "mean": round(sum(scored) / len(scored), 1),
                }
            )
    dir_rank.sort(key=lambda d: (-d["mean"], d["path"]))
    return {
        "subtitle": f"{len(paths)} files · {len(snapshot.functions)} functions · {len(snapshot.links)} file-to-file call links",
        "prefix": prefix,
        "summary": {
            "files": len(paths),
            "functions": len(snapshot.functions),
            "median_max": median([f.max_complexity for f in with_functions]) if with_functions else 0,
        },
        "bands": [
            {"label": label, "color": c, "max": None if upper == math.inf else upper} for upper, label, c in _BANDS
        ]
        + [_NO_FUNCTIONS],
        "architecture": {
            "width": _ARCH_W,
            "height": _ARCH_H,
            "clusters": [
                {"name": n, "count": sizes[n], "x": discs[n][0], "y": discs[n][1], "r": discs[n][2], "color": color[n]}
                for n in names
            ],
            "files": files_out,
            "bands": bands,
            "callers": callers,
        },
        "complexity": {"size": _PACK_SIZE, "nodes": nodes},
        "panel": {
            "attention": dir_rank[:5],
            "complex": [
                {"name": f.qualname, "path": _display(f.path, prefix), "line": f.line, "cx": f.complexity}
                for f in snapshot.top_functions(8)
            ],
            "hotspots": [
                {"path": _display(f.path, prefix), "churn": f.churn, "cx": f.max_complexity}
                for f in snapshot.hotspots(6)
            ],
        },
    }


def render_repo_map(snapshot: RepoSnapshot, title: str) -> str:
    return _page("repo-map", title, repo_map_payload(snapshot, title))


def _short(sha: Optional[str]) -> str:
    return sha[:8] if sha else "working tree"


@dataclass(frozen=True)
class _LeafRoles:
    """Which files a diff changes, and which call into the change."""

    changed: set[str]
    callers: set[str]
    transitive: set[str]

    @property
    def hot_dirs(self) -> set[str]:
        return {str(PurePosixPath(p).parent) for p in self.changed}

    def leaf(self, path: str) -> str:
        if path in self.changed:
            return "changed"
        if path in self.callers:
            return "caller"
        if path in self.transitive:
            return "transitive"
        return "none"

    def directory(self, path: str, hot_dirs: set[str]) -> str:
        if path in hot_dirs:
            return "hotdir"
        if any(d.startswith(path + "/") for d in hot_dirs):
            return "hot"
        return "dir"


def _treemap_cells(tree: TreeNode, width: float, height: float, roles: _LeafRoles) -> list[dict]:
    """Lay the file tree out in a ``width`` x ``height`` box and tag each cell."""
    hot_dirs = roles.hot_dirs
    cells = []
    for cell in treemap(tree, 0, 0, width, height, pad=2, header=15):
        role = roles.leaf(cell.path) if cell.is_leaf else roles.directory(cell.path, hot_dirs)
        cells.append(
            {
                "p": cell.path,
                "n": cell.name,
                "x": round(cell.x, 2),
                "y": round(cell.y, 2),
                "w": round(cell.w, 2),
                "h": round(cell.h, 2),
                "leaf": cell.is_leaf,
                "d": cell.depth,
                "role": role,
            }
        )
    return cells


def diff_report_payload(result: DiffExplanation, snapshot: RepoSnapshot) -> dict:
    """Treemap roles, impact rows and tables for one diff."""
    changed = {f.path for f in result.files}
    caller_files: set[str] = set()
    transitive_files: set[str] = set()
    for impact in result.impacts.values():
        caller_files.update(c.path for c in impact.outside_production + impact.outside_tests)
        transitive_files.update(c.path for c in impact.transitive)

    weights = {p: info.loc for p, info in snapshot.files.items()}
    for f in result.files:
        if f.path not in weights and f.status != "deleted":
            weights[f.path] = max(f.added, 1)
    tree = build_tree(weights)
    roles = _LeafRoles(changed, caller_files, transitive_files)
    wide = _treemap_cells(tree, _TREE_W, _TREE_H, roles)
    narrow = _treemap_cells(tree, _NARROW_W, _NARROW_H, roles)

    ranked = sorted(
        (i for i in result.impacts.values() if i.symbol.change != "added"),
        key=lambda i: (not i.breaking, -(len(i.outside_production) + len(i.outside_tests)), i.symbol.path),
    )
    impact_rows = []
    for impact in ranked[:6]:
        refs = impact.outside_production + impact.outside_tests
        if not refs:
            continue
        impact_rows.append(
            {
                "symbol": impact.symbol.qualname,
                "path": impact.symbol.path,
                "change": impact.symbol.change,
                "effect": impact.symbol.signature_effect,
                "breaking": impact.breaking,
                "callers": [
                    {"name": c.qualname, "path": c.path, "line": c.line, "test": c in impact.outside_tests}
                    for c in refs[:5]
                ],
                "more": max(len(refs) - 5, 0),
            }
        )

    s = result.stats
    return {
        "headline": result.headline(),
        "range": f"{_short(result.base_sha)} → {_short(result.head_sha)}",
        "tiles": [
            {
                "label": "Files changed",
                "value": s.get("files_changed", 0),
                "note": f"+{s.get('lines_added', 0)} / -{s.get('lines_deleted', 0)} lines",
            },
            {"label": "Symbols changed", "value": s.get("symbols_changed", 0), "note": "functions and classes"},
            {
                "label": "Contracts changed",
                "value": s.get("contracts_changed", 0),
                "note": "removed, renamed or signature",
            },
            {
                "label": "Outside callers",
                "value": s.get("outside_callers", 0),
                "note": "production code not in this diff",
            },
            {
                "label": "Independent changes",
                "value": s.get("independent_groups", 0),
                "note": "groups the graph does not link",
            },
        ],
        "treemap": {"width": _TREE_W, "height": _TREE_H, "cells": wide},
        "treemap_narrow": {"width": _NARROW_W, "height": _NARROW_H, "cells": narrow},
        "impact": impact_rows,
        "breaking": [
            {
                "symbol": sym.qualname,
                "path": sym.path,
                "reason": sym.signature_reason or sym.change,
                "callers": len(result.impacts[sym.key].outside_production),
            }
            for sym in result.breaking_symbols
        ],
        "groups": result.groups.groups,
        "ungrouped": result.groups.ungrouped,
        "tests": result.groups.tests,
        "order": [
            {
                "symbol": sym.qualname,
                "path": sym.path,
                "line": sym.start,
                "change": sym.change,
                "outside": len(result.impacts[sym.key].outside_production) if sym.key in result.impacts else 0,
            }
            for sym in result.reading_order[:40]
        ],
        "order_total": len(result.reading_order),
        "priority": [r.to_dict() for r in result.risk if r.score > 0][:10],
        "partners": [h.to_dict() for h in result.partners[:12]],
        "run_tests": result.tests.to_dict(),
        "lanes": [{"name": k, "status": v.status, "reason": v.reason} for k, v in result.lanes.items()],
    }


def render_diff_report(result: DiffExplanation, snapshot: RepoSnapshot, title: str) -> str:
    return _page("diff", title, diff_report_payload(result, snapshot))
