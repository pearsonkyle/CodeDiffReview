"""Deterministic layouts for the HTML maps: treemaps, circle packing, clusters.

Everything here is pure geometry with no I/O, so the HTML pages only draw
what Python already placed, and the same input always draws the same page.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Iterable, Optional

_GOLDEN_ANGLE = math.pi * (3 - math.sqrt(5))


@dataclass(frozen=True)
class Rect:
    key: str
    x: float
    y: float
    w: float
    h: float


@dataclass
class TreeNode:
    """A directory tree weighted by its leaves (files)."""

    name: str
    path: str
    weight: float = 0.0
    children: list["TreeNode"] = field(default_factory=list)

    @property
    def is_leaf(self) -> bool:
        return not self.children


def build_tree(weights: dict[str, float]) -> TreeNode:
    """Nest ``path -> weight`` into directories, merging single-child chains."""
    root = TreeNode(name="", path="")
    for path, weight in weights.items():
        if weight <= 0:
            continue
        parts = path.split("/")
        node = root
        for depth, part in enumerate(parts):
            sub_path = "/".join(parts[: depth + 1])
            child = next((c for c in node.children if c.name == part), None)
            if child is None:
                child = TreeNode(name=part, path=sub_path)
                node.children.append(child)
            node = child
        node.weight += weight

    def finish(node: TreeNode) -> float:
        if node.children:
            node.weight = sum(finish(c) for c in node.children)
            node.children.sort(key=lambda c: (-c.weight, c.name))
        return node.weight

    def collapse(node: TreeNode) -> None:
        for i, child in enumerate(node.children):
            while len(child.children) == 1 and not child.children[0].is_leaf:
                only = child.children[0]
                child = TreeNode(
                    name=f"{child.name}/{only.name}", path=only.path, weight=only.weight, children=only.children
                )
            node.children[i] = child
            collapse(child)

    finish(root)
    collapse(root)
    return root


def _worst(row: list[float], side: float) -> float:
    total = sum(row)
    if total <= 0 or side <= 0:
        return math.inf
    return max(max(side * side * r / (total * total), (total * total) / (side * side * r)) for r in row)


def squarify(items: Iterable[tuple[str, float]], x: float, y: float, w: float, h: float) -> list[Rect]:
    """Squarified treemap (Bruls, Huizing and van Wijk) of ``(key, weight)`` pairs."""
    items = sorted(((k, v) for k, v in items if v > 0), key=lambda kv: -kv[1])
    total = sum(v for _, v in items)
    if total <= 0 or w <= 0 or h <= 0:
        return []
    scale = w * h / total
    areas = [(k, v * scale) for k, v in items]
    out: list[Rect] = []
    while areas:
        side = min(w, h)
        row = [areas[0]]
        rest = areas[1:]
        while rest and _worst([a for _, a in row + [rest[0]]], side) <= _worst([a for _, a in row], side):
            row.append(rest.pop(0))
        areas = rest
        row_area = sum(a for _, a in row)
        if w >= h:
            col_w = row_area / h if h else 0
            cy = y
            for key, area in row:
                rh = area / col_w if col_w else 0
                out.append(Rect(key, x, cy, col_w, rh))
                cy += rh
            x, w = x + col_w, w - col_w
        else:
            row_h = row_area / w if w else 0
            cx = x
            for key, area in row:
                rw = area / row_h if row_h else 0
                out.append(Rect(key, cx, y, rw, row_h))
                cx += rw
            y, h = y + row_h, h - row_h
    return out


@dataclass(frozen=True)
class Cell:
    """One treemap rectangle: a directory (with its header band) or a file."""

    path: str
    name: str
    x: float
    y: float
    w: float
    h: float
    depth: int
    is_leaf: bool
    weight: float


def treemap(root: TreeNode, x: float, y: float, w: float, h: float, pad: float = 2, header: float = 14) -> list[Cell]:
    """Nested treemap. Directories reserve a ``header`` band for their label."""
    cells: list[Cell] = []

    def place(node: TreeNode, x: float, y: float, w: float, h: float, depth: int) -> None:
        if node.path:
            cells.append(Cell(node.path, node.name, x, y, w, h, depth, node.is_leaf, node.weight))
        if node.is_leaf:
            return
        top = header if node.path and h > header * 2.5 and w > 30 else (0 if not node.path else pad)
        ix, iy, iw, ih = x + pad, y + top, w - 2 * pad, h - top - pad
        if iw <= 1 or ih <= 1:
            return
        lookup = {c.path: c for c in node.children}
        for rect in squarify(((c.path, c.weight) for c in node.children), ix, iy, iw, ih):
            place(lookup[rect.key], rect.x, rect.y, rect.w, rect.h, depth + 1)

    place(root, x, y, w, h, 0)
    return cells


def _tangent_points(
    a: tuple[float, float, float], b: tuple[float, float, float], r: float
) -> list[tuple[float, float]]:
    """Centres of a circle of radius ``r`` touching circles ``a`` and ``b``."""
    ax, ay, ar = a
    bx, by, br = b
    da, db = ar + r, br + r
    dx, dy = bx - ax, by - ay
    d = math.hypot(dx, dy)
    if d == 0 or d > da + db or d < abs(da - db):
        return []
    along = (da * da - db * db + d * d) / (2 * d)
    off = math.sqrt(max(da * da - along * along, 0.0))
    mx, my = ax + along * dx / d, ay + along * dy / d
    return [(mx - off * dy / d, my + off * dx / d), (mx + off * dy / d, my - off * dx / d)]


def pack_circles(radii: list[float]) -> list[tuple[float, float]]:
    """Place circles without overlap, as close to the origin as possible.

    Greedy front placement: largest first, each new circle at the free spot
    tangent to two neighbours that is nearest the centre. Returns centres in
    the input order.
    """
    order = sorted(range(len(radii)), key=lambda i: -radii[i])
    placed: list[tuple[float, float, float]] = []
    centers: dict[int, tuple[float, float]] = {}
    eps = 1e-9
    for idx in order:
        r = radii[idx]
        if not placed:
            pos = (0.0, 0.0)
        elif len(placed) == 1:
            pos = (placed[0][0] + placed[0][2] + r, placed[0][1])
        else:
            best: Optional[tuple[float, float]] = None
            best_d = math.inf
            n = len(placed)
            for i in range(n):
                a = placed[i]
                for j in range(i + 1, n):
                    b = placed[j]
                    if math.hypot(a[0] - b[0], a[1] - b[1]) > a[2] + b[2] + 2 * r:
                        continue
                    for px, py in _tangent_points(a, b, r):
                        dist = math.hypot(px, py)
                        if dist >= best_d:
                            continue
                        if all(math.hypot(px - c[0], py - c[1]) >= c[2] + r - eps for c in placed):
                            best, best_d = (px, py), dist
            if best is None:  # fall back to the outside edge
                far = max(math.hypot(c[0], c[1]) + c[2] for c in placed)
                best = (far + r, 0.0)
            pos = best
        placed.append((pos[0], pos[1], r))
        centers[idx] = pos
    return [centers[i] for i in range(len(radii))]


def _enclose(circles: list[tuple[float, float, float]]) -> tuple[float, float, float]:
    """A small circle containing ``circles`` (bounding-box centre, then refined)."""
    if not circles:
        return (0.0, 0.0, 0.0)
    min_x = min(x - r for x, _, r in circles)
    max_x = max(x + r for x, _, r in circles)
    min_y = min(y - r for _, y, r in circles)
    max_y = max(y + r for _, y, r in circles)
    cx, cy = (min_x + max_x) / 2, (min_y + max_y) / 2
    for _ in range(40):  # nudge toward the farthest circle to shrink the radius
        far = max(circles, key=lambda c: math.hypot(c[0] - cx, c[1] - cy) + c[2])
        d = math.hypot(far[0] - cx, far[1] - cy)
        if d == 0:
            break
        cx += (far[0] - cx) / d * 0.05 * far[2]
        cy += (far[1] - cy) / d * 0.05 * far[2]
    r = max(math.hypot(x - cx, y - cy) + cr for x, y, cr in circles)
    return (cx, cy, r)


@dataclass(frozen=True)
class PackedNode:
    path: str
    name: str
    x: float
    y: float
    r: float
    depth: int
    parent: Optional[str]
    is_leaf: bool
    weight: float


def pack_tree(root: TreeNode, size: float, padding: float = 2) -> list[PackedNode]:
    """Circle-packing layout of a weighted tree, fitted into a ``size`` square."""
    local: dict[str, tuple[float, float, float]] = {}

    def measure(node: TreeNode) -> float:
        if node.is_leaf:
            r = math.sqrt(max(node.weight, 1e-9))
            local[node.path] = (0.0, 0.0, r)
            return r
        radii = [measure(c) + padding for c in node.children]
        centers = pack_circles(radii)
        cx, cy, er = _enclose([(x, y, r) for (x, y), r in zip(centers, radii)])
        for child, (x, y) in zip(node.children, centers):
            local[child.path] = (x - cx, y - cy, local[child.path][2])
        r = er + padding
        local[node.path] = (0.0, 0.0, r)
        return r

    root_r = measure(root)
    scale = (size / 2) / root_r if root_r else 1.0
    out: list[PackedNode] = []

    def emit(node: TreeNode, ox: float, oy: float, depth: int, parent: Optional[str]) -> None:
        lx, ly, r = local[node.path]
        x, y = ox + lx * scale, oy + ly * scale
        out.append(PackedNode(node.path, node.name, x, y, r * scale, depth, parent, node.is_leaf, node.weight))
        for child in node.children:
            emit(child, x, y, depth + 1, node.path)

    emit(root, size / 2, size / 2, 0, None)
    return out


def sunflower(n: int, spacing: float) -> list[tuple[float, float]]:
    """``n`` evenly spread points in a disc (Vogel's model)."""
    return [
        (
            round(spacing * math.sqrt(i + 0.5) * math.cos(i * _GOLDEN_ANGLE), 4),
            round(spacing * math.sqrt(i + 0.5) * math.sin(i * _GOLDEN_ANGLE), 4),
        )
        for i in range(n)
    ]


def spread_clusters(
    sizes: dict[str, int],
    links: dict[tuple[str, str], int],
    width: float,
    height: float,
    fill: float = 0.22,
    radii: Optional[dict[str, float]] = None,
) -> dict[str, tuple[float, float, float]]:
    """Place one disc per cluster: linked clusters pull together, none overlap.

    Disc area is proportional to the cluster's size and all discs together
    cover about ``fill`` of the canvas, unless explicit ``radii`` are given.
    A small deterministic force layout.
    """
    names = sorted(sizes, key=lambda n: (-sizes[n], n))
    if not names:
        return {}
    if radii is not None:
        radius = {n: float(radii[n]) for n in names}
    else:
        total = sum(max(sizes[n], 1) for n in names)
        unit = math.sqrt(fill * width * height / (math.pi * total))
        radius = {n: max(unit * math.sqrt(max(sizes[n], 1)), 6.0) for n in names}
    pos: dict[str, list[float]] = {}
    ring = min(width, height) * 0.32
    for i, n in enumerate(names):
        angle = 2 * math.pi * i / len(names)
        pos[n] = [width / 2 + ring * math.cos(angle), height / 2 + ring * math.sin(angle)]
    max_w = max(links.values()) if links else 1

    for step in range(300):
        cool = 1 - step / 300
        force = {n: [0.0, 0.0] for n in names}
        for i, a in enumerate(names):
            for b in names[i + 1 :]:
                dx, dy = pos[a][0] - pos[b][0], pos[a][1] - pos[b][1]
                d = max(math.hypot(dx, dy), 1e-3)
                push = 9000.0 * (radius[a] + radius[b]) / 60.0 / (d * d)
                force[a][0] += push * dx / d
                force[a][1] += push * dy / d
                force[b][0] -= push * dx / d
                force[b][1] -= push * dy / d
        for (a, b), w in links.items():
            if a not in pos or b not in pos or a == b:
                continue
            dx, dy = pos[b][0] - pos[a][0], pos[b][1] - pos[a][1]
            d = max(math.hypot(dx, dy), 1e-3)
            pull = 0.02 * d * (0.3 + w / max_w)
            force[a][0] += pull * dx / d
            force[a][1] += pull * dy / d
            force[b][0] -= pull * dx / d
            force[b][1] -= pull * dy / d
        for n in names:
            force[n][0] += (width / 2 - pos[n][0]) * 0.01
            force[n][1] += (height / 2 - pos[n][1]) * 0.01
            pos[n][0] += max(-20.0, min(20.0, force[n][0])) * cool
            pos[n][1] += max(-20.0, min(20.0, force[n][1])) * cool

    gap = 40.0
    for _ in range(2000):
        moved = False
        for i, a in enumerate(names):
            for b in names[i + 1 :]:
                dx, dy = pos[b][0] - pos[a][0], pos[b][1] - pos[a][1]
                d = math.hypot(dx, dy)
                need = radius[a] + radius[b] + gap
                if d < need:
                    if d == 0:
                        dx, dy, d = 1.0, 0.0, 1.0
                    shift = (need - d) / 2 + 1e-3
                    pos[a][0] -= shift * dx / d
                    pos[a][1] -= shift * dy / d
                    pos[b][0] += shift * dx / d
                    pos[b][1] += shift * dy / d
                    moved = True
        for n in names:
            r = radius[n]
            clamped_x = min(max(pos[n][0], r), width - r)
            clamped_y = min(max(pos[n][1], r), height - r)
            if (clamped_x, clamped_y) != (pos[n][0], pos[n][1]):
                pos[n][0], pos[n][1] = clamped_x, clamped_y
                moved = True
        if not moved:
            break
    return {n: (round(pos[n][0], 3), round(pos[n][1], 3), round(radius[n], 3)) for n in names}
