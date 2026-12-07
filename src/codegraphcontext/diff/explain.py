"""Orchestrate one diff explanation: git, parse, classify, graph impact."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Optional

from .git_diff import FileChange, RevisionPair, parse_unified_diff, read_blob, resolve_revisions, run_git, unified_diff
from .history import CoChangeHint, missing_partners, read_history, tracked_files
from .impact import ChangeGroups, GraphReader, SymbolImpact, analyze_impact, group_changed_files, reading_order
from .parsing import SourceParser
from .risk import FileRisk, rank_files
from .symbols import ChangedSymbol, classify_file_changes
from .tests_to_run import TestSelection, select_tests

LaneStatus = Literal["available", "partial", "unavailable", "skipped"]

#: Files bigger than this are listed but not parsed.
_MAX_PARSE_BYTES = 1_000_000
#: Commits read for churn ("how often has this file changed lately").
_CHURN_COMMITS = 300
#: A function at or above this cyclomatic complexity is flagged for review.
COMPLEXITY_FLAG = 10


def plural(count: int, word: str) -> str:
    """``1 file``, ``2 files``: a count with its noun in the right number."""
    return f"{count} {word}{'' if count == 1 else 's'}"


@dataclass(frozen=True)
class Lane:
    """Whether one part of the explanation was computed, and why not.

    ``unavailable`` with no rows is a different claim from ``available`` with
    no rows: the first means nobody checked.
    """

    status: LaneStatus
    reason: Optional[str] = None

    def to_dict(self) -> dict:
        return {"status": self.status, "reason": self.reason}


@dataclass
class FileSummary:
    path: str
    old_path: Optional[str]
    status: str
    added: int
    deleted: int
    binary: bool
    parsed: bool
    churn: int = 0

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "old_path": self.old_path,
            "status": self.status,
            "added": self.added,
            "deleted": self.deleted,
            "binary": self.binary,
            "parsed": self.parsed,
            "churn": self.churn,
        }


@dataclass
class DiffExplanation:
    """Everything known about one change, as data. Renderers format it."""

    revspec: Optional[str]
    base_sha: Optional[str]
    head_sha: Optional[str]
    files: list[FileSummary]
    symbols: list[ChangedSymbol]
    impacts: dict[tuple[str, str], SymbolImpact]
    groups: ChangeGroups
    reading_order: list[ChangedSymbol]
    lanes: dict[str, Lane]
    stats: dict[str, int] = field(default_factory=dict)
    tests: TestSelection = field(default_factory=lambda: TestSelection(tests=[], untested=[]))
    partners: list[CoChangeHint] = field(default_factory=list)
    risk: list[FileRisk] = field(default_factory=list)

    @property
    def working_tree(self) -> bool:
        return self.head_sha is None

    @property
    def breaking_symbols(self) -> list[ChangedSymbol]:
        return [i.symbol for i in self.impacts.values() if i.breaking]

    @property
    def complex_symbols(self) -> list[ChangedSymbol]:
        return sorted(
            (s for s in self.symbols if s.change != "removed" and s.complexity >= COMPLEXITY_FLAG),
            key=lambda s: -s.complexity,
        )

    def headline(self) -> str:
        """One plain sentence a reviewer can act on."""
        files = plural(self.stats.get("files_changed", 0), "file")
        parts = [f"{files} and {plural(self.stats.get('symbols_changed', 0), 'symbol')} changed"]
        breaking = len(self.breaking_symbols)
        if breaking:
            callers = sum(len(self.impacts[s.key].outside_production) for s in self.breaking_symbols)
            parts.append(f"{breaking} may break {plural(callers, 'caller')} outside this diff")
        groups = len(self.groups.groups)
        if groups > 1:
            parts.append(f"the code splits into {groups} independent changes")
        return "; ".join(parts) + "."

    def to_dict(self) -> dict:
        return {
            "contract_version": 1,
            "revspec": self.revspec,
            "base": self.base_sha,
            "head": self.head_sha or "WORKING_TREE",
            "headline": self.headline(),
            "stats": dict(self.stats),
            "lanes": {k: v.to_dict() for k, v in self.lanes.items()},
            "files": [f.to_dict() for f in self.files],
            "symbols": [s.to_dict() for s in self.symbols],
            "impact": [i.to_dict() for i in self.impacts.values() if i.symbol.change != "added"],
            "breaking": [s.to_dict() for s in self.breaking_symbols],
            "complex": [s.to_dict() for s in self.complex_symbols],
            "groups": self.groups.to_dict(),
            "reading_order": [{"path": s.path, "symbol": s.qualname, "change": s.change} for s in self.reading_order],
            "review_priority": [r.to_dict() for r in self.risk],
            "tests": self.tests.to_dict(),
            "co_change": [h.to_dict() for h in self.partners],
        }


def file_churn(repo: Path, rev: Optional[str], limit: int = _CHURN_COMMITS) -> Counter:
    """How many of the last ``limit`` commits touched each path."""
    args = ["log", f"-n{int(limit)}", "--format=", "--name-only", "--no-renames"]
    if rev:
        args.append(rev)
    try:
        out = run_git(repo, args)
    except Exception:
        return Counter()
    return Counter(line.strip() for line in out.splitlines() if line.strip())


class DiffExplainer:
    """Explain a revision range against a repository and, optionally, its graph."""

    def __init__(self, repo_root: Path, parser: SourceParser, reader: Optional[GraphReader]) -> None:
        self.repo_root = Path(repo_root).resolve()
        self.parser = parser
        self.reader = reader

    def _parseable(self, path: str) -> bool:
        supports = getattr(self.parser, "supports", None)
        return bool(supports(path)) if callable(supports) else True

    def _blob(self, rev: Optional[str], path: Optional[str]) -> Optional[str]:
        if not path:
            return None
        text = read_blob(self.repo_root, rev, path)
        if text is None or len(text) > _MAX_PARSE_BYTES:
            return None
        return text

    def _symbols_for(self, pair: RevisionPair, change: FileChange) -> tuple[Optional[list[ChangedSymbol]], bool]:
        if change.binary:
            return None, False
        base_text = self._blob(pair.base_sha, change.old_path) if pair.base_sha else None
        head_text = self._blob(pair.head_sha, change.path)
        base_spans = self.parser(change.old_path, base_text) if base_text is not None and change.old_path else []
        head_spans = self.parser(change.path, head_text) if head_text is not None and change.path else []
        if base_spans is None and head_spans is None:
            return None, False
        symbols = classify_file_changes(
            path=change.path or change.old_path or "",
            old_path=change.old_path,
            base_spans=base_spans or [],
            head_spans=head_spans or [],
            added_lines=change.added_lines,
            deleted_lines=change.deleted_lines,
        )
        return symbols, True

    def explain(self, revspec: Optional[str] = None, depth: int = 2) -> DiffExplanation:
        pair = resolve_revisions(self.repo_root, revspec)
        changes = parse_unified_diff(unified_diff(self.repo_root, pair))
        history = read_history(self.repo_root, pair.base_sha)
        churn = history.churn

        files: list[FileSummary] = []
        symbols: list[ChangedSymbol] = []
        unparsed = 0
        for change in changes:
            found, parsed = self._symbols_for(pair, change)
            if found:
                symbols.extend(found)
            if not parsed and not change.binary and self._parseable(change.display_path):
                unparsed += 1
            files.append(
                FileSummary(
                    path=change.display_path,
                    old_path=change.old_path if change.status in ("renamed", "copied") else None,
                    status=change.status,
                    added=change.added,
                    deleted=change.deleted,
                    binary=change.binary,
                    parsed=parsed,
                    churn=churn.get(change.old_path or change.display_path, 0),
                )
            )

        lanes: dict[str, Lane] = {}
        if not changes:
            lanes["symbols"] = Lane("available", "empty diff")
        elif unparsed:
            lanes["symbols"] = Lane("partial", f"{unparsed} changed source files could not be parsed")
        else:
            lanes["symbols"] = Lane("available")

        impacts: dict[tuple[str, str], SymbolImpact] = {}
        if self.reader is None:
            lanes["impact"] = Lane("unavailable", "no indexed graph; run `cdr index` to see callers")
        else:
            try:
                impacts = analyze_impact(symbols, self.reader, depth=depth)
                lanes["impact"] = Lane("available")
            except Exception as exc:  # a graph failure degrades one lane, not the review
                lanes["impact"] = Lane("unavailable", f"graph query failed: {exc}")

        groups = group_changed_files([f.path for f in files], symbols, impacts, self.reader if impacts else None)
        order = reading_order(symbols, impacts, groups)

        changed_paths = [f.path for f in files]
        tracked = tracked_files(self.repo_root, pair.head_sha)
        partners = missing_partners(history, changed_paths, tracked)
        if not history.commits:
            lanes["history"] = Lane("unavailable", "no git history before this change")
        else:
            lanes["history"] = Lane("available")
        tests = select_tests(changed_paths, symbols, impacts, tracked)
        if self.reader is None or lanes["impact"].status != "available":
            lanes["tests"] = Lane("partial", "tests matched by file name only; index the repository to add callers")
        else:
            lanes["tests"] = Lane("available")
        risk = rank_files(files, symbols, impacts, partners)

        outside = {(c.path, c.qualname) for i in impacts.values() for c in i.outside_production}
        stats = {
            "files_changed": len(files),
            "lines_added": sum(f.added for f in files),
            "lines_deleted": sum(f.deleted for f in files),
            "symbols_changed": len(symbols),
            "symbols_added": sum(1 for s in symbols if s.change == "added"),
            "symbols_removed": sum(1 for s in symbols if s.change == "removed"),
            "contracts_changed": sum(1 for s in symbols if s.change in ("signature", "removed", "renamed")),
            "outside_callers": len(outside),
            "breaking": sum(1 for i in impacts.values() if i.breaking),
            "independent_groups": len(groups.groups),
            "tests_to_run": len(tests.tests),
            "missing_partners": len(partners),
        }
        return DiffExplanation(
            revspec=revspec,
            base_sha=pair.base_sha,
            head_sha=pair.head_sha,
            files=files,
            symbols=symbols,
            impacts=impacts,
            groups=groups,
            reading_order=order,
            lanes=lanes,
            stats=stats,
            tests=tests,
            partners=partners,
            risk=risk,
        )
