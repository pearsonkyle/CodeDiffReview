"""Layout algorithms behind the HTML maps."""

from __future__ import annotations

import math

import pytest

from codegraphcontext.viz.layout import (
    TreeNode,
    build_tree,
    pack_circles,
    pack_tree,
    spread_clusters,
    squarify,
    sunflower,
    treemap,
)


def test_squarify_fills_the_rectangle_proportionally():
    rects = squarify([("a", 6), ("b", 6), ("c", 4), ("d", 3), ("e", 2), ("f", 2), ("g", 1)], 0, 0, 600, 400)
    total = sum(r.w * r.h for r in rects)
    assert total == pytest.approx(600 * 400)
    by_key = {r.key: r for r in rects}
    assert by_key["a"].w * by_key["a"].h == pytest.approx(600 * 400 * 6 / 24)
    for r in rects:
        assert r.x >= -1e-6 and r.y >= -1e-6 and r.x + r.w <= 600 + 1e-6 and r.y + r.h <= 400 + 1e-6


def test_squarify_skips_zero_weights():
    assert [r.key for r in squarify([("a", 0), ("b", 1)], 0, 0, 10, 10)] == ["b"]


def test_build_tree_and_treemap_nest_directories():
    tree = build_tree({"src/a.py": 10, "src/b.py": 30, "docs/x.md": 20})
    assert tree.weight == 60
    assert sorted(c.name for c in tree.children) == ["docs", "src"]
    cells = treemap(tree, 0, 0, 300, 200, pad=2, header=14)
    leaves = [c for c in cells if c.is_leaf]
    assert sorted(c.path for c in leaves) == ["docs/x.md", "src/a.py", "src/b.py"]
    src = next(c for c in cells if c.path == "src")
    for leaf in leaves:
        if leaf.path.startswith("src/"):
            assert src.x <= leaf.x and leaf.x + leaf.w <= src.x + src.w + 1e-6
            assert src.y <= leaf.y and leaf.y + leaf.h <= src.y + src.h + 1e-6


def test_single_child_directories_are_collapsed():
    tree = build_tree({"a/b/c/x.py": 1, "a/b/c/y.py": 1})
    assert tree.children[0].name == "a/b/c"


def test_pack_circles_never_overlap():
    radii = [10, 8, 8, 6, 5, 5, 4, 3, 3, 2, 2, 1]
    centers = pack_circles(radii)
    for i, (xi, yi) in enumerate(centers):
        for j in range(i + 1, len(centers)):
            xj, yj = centers[j]
            assert math.hypot(xi - xj, yi - yj) >= radii[i] + radii[j] - 1e-6


def test_pack_tree_children_sit_inside_parents():
    tree = build_tree({"src/a.py": 100, "src/b.py": 50, "src/sub/c.py": 80, "lib/d.py": 40})
    nodes = pack_tree(tree, size=500, padding=3)
    by_path = {n.path: n for n in nodes}
    for node in nodes:
        if node.parent is None:
            continue
        parent = by_path[node.parent]
        dist = math.hypot(node.x - parent.x, node.y - parent.y)
        assert dist + node.r <= parent.r + 1e-6
    root = by_path[""]
    assert root.r == pytest.approx(250, rel=1e-6)


def test_sunflower_points_are_distinct_and_centered():
    pts = sunflower(50, spacing=4)
    assert len(set(pts)) == 50
    cx = sum(p[0] for p in pts) / 50
    cy = sum(p[1] for p in pts) / 50
    assert abs(cx) < 6 and abs(cy) < 6


def test_spread_clusters_is_deterministic_and_inside_bounds():
    sizes = {"a": 30, "b": 10, "c": 5, "d": 20}
    links = {("a", "b"): 10, ("b", "c"): 3}
    first = spread_clusters(sizes, links, width=800, height=600)
    second = spread_clusters(sizes, links, width=800, height=600)
    assert first == second
    for name, (x, y, r) in first.items():
        assert r <= x <= 800 - r + 1e-6 and r <= y <= 600 - r + 1e-6
    names = list(first)
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            (xa, ya, ra), (xb, yb, rb) = first[a], first[b]
            assert math.hypot(xa - xb, ya - yb) >= ra + rb - 1e-3


def test_tree_node_is_leaf():
    assert TreeNode(name="x", path="x", weight=1).is_leaf
