"""What a change reaches through the graph.

Callers come from the indexed graph through a small :class:`GraphReader`
interface, so the analysis is testable without a database and works on every
CGC backend.
"""

from __future__ import annotations

import re
from collections import defaultdict, deque
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Iterable, Optional, Protocol

from .symbols import ChangedSymbol

_TEST_DIR_PARTS = {"test", "tests", "__tests__", "spec", "specs", "testing"}
_TEST_FILE_RE = re.compile(r"(^test_.*|.*_test\.\w+$|.*\.(test|spec)\.\w+$|.*Tests?\.\w+$)")
#: Hard cap on caller lookups per explanation, so a huge MR stays bounded.
_MAX_LOOKUPS = 400


@dataclass(frozen=True)
class CallerRef:
    """A function that calls a changed symbol. ``path`` is repo-relative."""

    path: str
    name: str
    class_name: Optional[str]
    line: Optional[int]

    @property
    def qualname(self) -> str:
        return f"{self.class_name}.{self.name}" if self.class_name else self.name

    def to_dict(self) -> dict:
        return {"path": self.path, "name": self.qualname, "line": self.line}


class GraphReader(Protocol):
    def callers(self, path: str, name: str, class_name: Optional[str]) -> list[CallerRef]:
        """Direct callers of the symbol ``name`` defined in ``path``."""

    def file_links(self, paths: list[str]) -> set[tuple[str, str]]:
        """(caller file, callee file) pairs among ``paths``."""


def is_test_path(path: str) -> bool:
    parts = PurePosixPath(path).parts
    if any(part.lower() in _TEST_DIR_PARTS for part in parts[:-1]):
        return True
    return bool(parts) and bool(_TEST_FILE_RE.match(parts[-1]))


@dataclass
class SymbolImpact:
    """Callers of one changed symbol, split the way a reviewer needs them."""

    symbol: ChangedSymbol
    inside_diff: list[CallerRef] = field(default_factory=list)
    outside_production: list[CallerRef] = field(default_factory=list)
    outside_tests: list[CallerRef] = field(default_factory=list)
    transitive: list[CallerRef] = field(default_factory=list)

    @property
    def transitive_count(self) -> int:
        return len(self.transitive)

    @property
    def breaking(self) -> bool:
        """Removed, or signature not known to be safe, with production callers outside the diff."""
        risky = self.symbol.change == "removed" or (
            self.symbol.change in ("signature", "renamed") and self.symbol.signature_effect != "compatible"
        )
        return risky and bool(self.outside_production)

    def to_dict(self) -> dict:
        return {
            "symbol": self.symbol.qualname,
            "path": self.symbol.path,
            "breaking": self.breaking,
            "inside_diff": [c.to_dict() for c in self.inside_diff],
            "outside_production": [c.to_dict() for c in self.outside_production],
            "outside_tests": [c.to_dict() for c in self.outside_tests],
            "transitive_count": self.transitive_count,
        }


def _lookup_name(symbol: ChangedSymbol) -> tuple[str, str, Optional[str]]:
    if symbol.change == "renamed" and symbol.old_qualname:
        name = symbol.old_qualname.split(".")[-1]
        return (symbol.old_path or symbol.path, name, symbol.class_name)
    return (symbol.path, symbol.name, symbol.class_name)


def analyze_impact(
    symbols: Iterable[ChangedSymbol], reader: GraphReader, depth: int = 2
) -> dict[tuple[str, str], SymbolImpact]:
    """Callers for every changed symbol, with a bounded transitive walk.

    Added symbols are skipped: nothing outside the diff can call them yet.
    """
    symbols = list(symbols)
    changed_keys = {(s.path, s.name) for s in symbols}
    depth = max(1, min(int(depth), 5))
    lookups = 0
    cache: dict[tuple[str, str, Optional[str]], list[CallerRef]] = {}

    def callers_of(path: str, name: str, class_name: Optional[str]) -> list[CallerRef]:
        nonlocal lookups
        key = (path, name, class_name)
        if key not in cache:
            if lookups >= _MAX_LOOKUPS:
                return []
            lookups += 1
            cache[key] = reader.callers(path, name, class_name)
        return cache[key]

    impacts: dict[tuple[str, str], SymbolImpact] = {}
    for symbol in symbols:
        impact = SymbolImpact(symbol=symbol)
        impacts[symbol.key] = impact
        if symbol.change == "added":
            continue
        direct = callers_of(*_lookup_name(symbol))
        seen: set[tuple[str, str]] = {(symbol.path, symbol.name)}
        for caller in direct:
            if (caller.path, caller.qualname) in seen:
                continue
            seen.add((caller.path, caller.qualname))
            if (caller.path, caller.name) in changed_keys:
                impact.inside_diff.append(caller)
            elif is_test_path(caller.path):
                impact.outside_tests.append(caller)
            else:
                impact.outside_production.append(caller)
        frontier = deque((c, 1) for c in impact.outside_production)
        while frontier:
            caller, level = frontier.popleft()
            impact.transitive.append(caller)
            if level >= depth:
                continue
            for upstream in callers_of(caller.path, caller.name, caller.class_name):
                key = (upstream.path, upstream.qualname)
                if key in seen or is_test_path(upstream.path):
                    continue
                seen.add(key)
                frontier.append((upstream, level + 1))
        impact.transitive = _dedupe(impact.transitive)
    return impacts


def _dedupe(refs: list[CallerRef]) -> list[CallerRef]:
    out, seen = [], set()
    for ref in refs:
        key = (ref.path, ref.qualname)
        if key not in seen:
            seen.add(key)
            out.append(ref)
    return out


@dataclass
class ChangeGroups:
    """Changed files split into groups the graph connects."""

    groups: list[list[str]]
    ungrouped: list[str]
    tests: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"count": len(self.groups), "groups": self.groups, "ungrouped": self.ungrouped, "tests": self.tests}


def group_changed_files(
    changed_paths: list[str],
    symbols: list[ChangedSymbol],
    impacts: dict[tuple[str, str], SymbolImpact],
    reader: Optional[GraphReader],
) -> ChangeGroups:
    """Connected components of changed source files over call and caller links.

    Files with no parsed symbol (docs, config, assets) are listed as
    ungrouped instead of being claimed as changes of their own. Test files
    join the group they call into; a test the graph cannot link to any group
    is listed under ``tests``, never counted as an independent change.
    """
    code_files = sorted({s.path for s in symbols})
    parent = {p: p for p in code_files}

    def find(p: str) -> str:
        while parent[p] != p:
            parent[p] = parent[parent[p]]
            p = parent[p]
        return p

    def union(a: str, b: str) -> None:
        if a in parent and b in parent:
            parent[find(a)] = find(b)

    for impact in impacts.values():
        for caller in impact.inside_diff:
            union(caller.path, impact.symbol.path)
    if reader is not None and len(code_files) > 1:
        for a, b in reader.file_links(code_files):
            union(a, b)

    members: dict[str, list[str]] = defaultdict(list)
    for p in code_files:
        members[find(p)].append(p)
    groups, loose_tests = [], []
    for group in members.values():
        if all(is_test_path(p) for p in group):
            loose_tests.extend(group)
        else:
            groups.append(sorted(group))
    groups.sort(key=lambda g: (-len(g), g))
    ungrouped = sorted(p for p in changed_paths if p not in parent)
    return ChangeGroups(groups=groups, ungrouped=ungrouped, tests=sorted(loose_tests))


def reading_order(
    symbols: list[ChangedSymbol],
    impacts: dict[tuple[str, str], SymbolImpact],
    groups: Optional[ChangeGroups] = None,
) -> list[ChangedSymbol]:
    """Changed symbols with callees before their callers (Kahn's algorithm).

    With ``groups``, one group is read to the end before the next, largest
    group first. Ties, and symbols in a cycle, fall back to path then line.
    """
    group_of: dict[str, int] = {}
    for index, members in enumerate(groups.groups if groups else []):
        for path in members:
            group_of[path] = index
    by_name: dict[tuple[str, str], ChangedSymbol] = {(s.path, s.name): s for s in symbols}
    keys = [s.key for s in symbols]
    after: dict[tuple[str, str], set[tuple[str, str]]] = {k: set() for k in keys}
    indegree = {k: 0 for k in keys}
    for impact in impacts.values():
        for caller in impact.inside_diff:
            caller_symbol = by_name.get((caller.path, caller.name))
            if caller_symbol is None or caller_symbol.key == impact.symbol.key:
                continue
            if caller_symbol.key not in after[impact.symbol.key]:
                after[impact.symbol.key].add(caller_symbol.key)
                indegree[caller_symbol.key] += 1

    order_key = {s.key: (group_of.get(s.path, len(group_of)), s.path, s.start) for s in symbols}
    ready = sorted((k for k in keys if indegree[k] == 0), key=order_key.__getitem__)
    out: list[tuple[str, str]] = []
    while ready:
        current = ready.pop(0)
        out.append(current)
        for nxt in sorted(after[current], key=order_key.__getitem__):
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                ready.append(nxt)
                ready.sort(key=order_key.__getitem__)
    remaining = sorted((k for k in keys if k not in out), key=order_key.__getitem__)
    lookup = {s.key: s for s in symbols}
    return [lookup[k] for k in out + remaining]


class CypherGraphReader:
    """:class:`GraphReader` over CGC's graph. Graph paths are absolute; ours are relative."""

    def __init__(self, db_manager: Any, repo_root: Path, graph_name: Optional[str] = None) -> None:
        self._db = db_manager
        self._root = Path(repo_root).resolve()
        self._graph_name = graph_name

    def _abs(self, rel: str) -> str:
        return str(self._root / rel)

    def _rel(self, absolute: Optional[str]) -> Optional[str]:
        if not absolute:
            return None
        try:
            return Path(absolute).resolve().relative_to(self._root).as_posix()
        except ValueError:
            return None

    def _run(self, query: str, **params: Any) -> list[dict]:
        from ..core.read_timeout import read_driver

        # read_driver applies the calling tool's read-time ceiling.
        with read_driver(self._db, self._graph_name).session() as session:
            result = session.run(query, **params)
            return [dict(r) for r in (result.data() if hasattr(result, "data") else result)]

    def callers(self, path: str, name: str, class_name: Optional[str]) -> list[CallerRef]:
        rows = self._run(
            "MATCH (caller:Function)-[c:CALLS]->(target) "
            "WHERE target.path = $path AND target.name = $name "
            "RETURN DISTINCT caller.name AS name, caller.path AS path, "
            "caller.class_context AS class_name, caller.line_number AS line",
            path=self._abs(path),
            name=name,
        )
        refs = []
        for row in rows:
            rel = self._rel(row.get("path"))
            if rel is None or row.get("name") in (None, "<module>"):
                continue
            refs.append(CallerRef(path=rel, name=row["name"], class_name=row.get("class_name"), line=row.get("line")))
        return sorted(refs, key=lambda r: (r.path, r.line or 0))

    def file_links(self, paths: list[str]) -> set[tuple[str, str]]:
        absolute = [self._abs(p) for p in paths]
        rows = self._run(
            "MATCH (a:Function)-[:CALLS]->(b:Function) "
            "WHERE a.path IN $paths AND b.path IN $paths AND a.path <> b.path "
            "RETURN DISTINCT a.path AS src, b.path AS dst",
            paths=absolute,
        )
        links = set()
        for row in rows:
            src, dst = self._rel(row.get("src")), self._rel(row.get("dst"))
            if src and dst:
                links.add((src, dst))
        return links
