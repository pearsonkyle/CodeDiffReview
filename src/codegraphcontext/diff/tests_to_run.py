"""The tests a change needs, each with the reason it is on the list.

Three kinds of evidence, strongest first:

1. test files the diff itself adds or edits;
2. tests the graph shows calling a changed symbol;
3. tests named after a changed source file (``test_cart.py``,
   ``cart_test.go``, ``cart.test.ts``, ``CartTest.java`` for ``cart``).

The idea follows repowise's impacted-tests selection; this version uses only
the graph and file names, so it is fast and needs no test collection run.
Changed source files that no test reaches are listed as ``untested`` rather
than silently passing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Iterable, Optional

from .impact import SymbolImpact, is_test_path
from .symbols import ChangedSymbol

#: Source extensions that should have tests; docs, config and assets do not.
_SOURCE_SUFFIXES = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".go", ".rs", ".java", ".kt", ".scala",
    ".rb", ".php", ".cs", ".c", ".cc", ".cpp", ".h", ".hpp", ".swift", ".dart", ".ex", ".exs",
    ".hs", ".lua", ".pl", ".r", ".jl",
}
_FAMILIES = {
    ".js": "js", ".jsx": "js", ".ts": "js", ".tsx": "js", ".mjs": "js", ".cjs": "js",
    ".c": "c", ".cc": "c", ".cpp": "c", ".h": "c", ".hpp": "c",
    ".java": "jvm", ".kt": "jvm", ".scala": "jvm",
}
_STEM_PATTERNS = (
    re.compile(r"^test_(?P<stem>.+)$"),
    re.compile(r"^(?P<stem>.+)_test$"),
    re.compile(r"^(?P<stem>.+)_spec$"),
    re.compile(r"^(?P<stem>.+)\.(test|spec)$"),
    re.compile(r"^(?P<stem>.+?)Tests?$"),
)


@dataclass
class SelectedTest:
    path: str
    reasons: list[str] = field(default_factory=list)
    rank: int = 3

    def to_dict(self) -> dict:
        return {"path": self.path, "reasons": list(self.reasons)}


@dataclass
class TestSelection:
    tests: list[SelectedTest]
    untested: list[str]

    __test__ = False  # not a pytest class

    def to_dict(self) -> dict:
        return {
            "count": len(self.tests),
            "tests": [t.to_dict() for t in self.tests],
            "untested": list(self.untested),
            "command": run_command(self),
        }


def _subject_stem(test_path: str) -> Optional[str]:
    """``cart`` for ``tests/test_cart.py``; ``None`` when the name names nothing."""
    name = PurePosixPath(test_path).name
    stem = name.split(".", 1)[0] if not re.search(r"\.(test|spec)\.", name) else name.rsplit(".", 1)[0]
    for pattern in _STEM_PATTERNS:
        match = pattern.match(stem)
        if match and match.group("stem"):
            return match.group("stem").lower()
    return None


def _family(path: str) -> str:
    """Language family of a file, so ``cart.ts`` is not matched to ``test_cart.py``."""
    suffix = PurePosixPath(path).suffix.lower()
    return _FAMILIES.get(suffix, suffix)


def _is_source(path: str) -> bool:
    return PurePosixPath(path).suffix.lower() in _SOURCE_SUFFIXES and not is_test_path(path)


def select_tests(
    changed_paths: Iterable[str],
    symbols: Iterable[ChangedSymbol],
    impacts: dict[tuple[str, str], SymbolImpact],
    tracked: set[str],
) -> TestSelection:
    """Tests to run for a change, changed tests first, then callers, then name matches."""
    changed = list(dict.fromkeys(changed_paths))
    chosen: dict[str, SelectedTest] = {}

    def add(path: str, reason: str, rank: int) -> None:
        entry = chosen.setdefault(path, SelectedTest(path=path, rank=rank))
        entry.rank = min(entry.rank, rank)
        if reason not in entry.reasons:
            entry.reasons.append(reason)

    for path in changed:
        if is_test_path(path) and PurePosixPath(path).suffix.lower() in _SOURCE_SUFFIXES:
            add(path, "changed in this diff", 0)

    reached: set[str] = set()
    for symbol in symbols:
        impact = impacts.get(symbol.key)
        if impact is None:
            continue
        for caller in impact.outside_tests:
            add(caller.path, f"calls `{symbol.qualname}` ({symbol.path})", 1)
            reached.add(symbol.path)

    tests_by_stem: dict[tuple[str, str], list[str]] = {}
    for path in sorted(tracked | {p for p in changed if is_test_path(p)}):
        stem = _subject_stem(path) if is_test_path(path) else None
        if stem:
            tests_by_stem.setdefault((stem, _family(path)), []).append(path)
    for path in changed:
        if not _is_source(path):
            continue
        stem = PurePosixPath(path).stem.lower()
        for test in tests_by_stem.get((stem, _family(path)), []):
            add(test, f"named after {path}", 2)
            reached.add(path)

    tests = sorted(chosen.values(), key=lambda t: (t.rank, t.path))
    untested = [p for p in changed if _is_source(p) and p not in reached]
    return TestSelection(tests=tests, untested=untested)


def run_command(selection: TestSelection) -> Optional[str]:
    """A ``pytest`` line when every selected test is a Python file."""
    paths = [t.path for t in selection.tests]
    if paths and all(p.endswith(".py") for p in paths):
        return "pytest " + " ".join(paths)
    return None
