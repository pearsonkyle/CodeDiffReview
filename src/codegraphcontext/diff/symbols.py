"""Symbols a diff touches, and what kind of change each one is.

Spans come from the tree-sitter parse of each side of the diff (not from the
stored graph), so classification is right even when the index is stale.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable, Literal, Optional

SymbolKind = Literal["function", "class"]
ChangeKind = Literal["added", "removed", "renamed", "signature", "body"]
SignatureEffect = Literal["breaking", "compatible", "unknown"]

#: Receiver parameters that a caller never passes explicitly.
_RECEIVERS = {"self", "cls", "this"}
#: Bodies too generic to prove a rename (every stub looks like every other).
_TRIVIAL_BODIES = {"", "pass", "...", "return", "return none", "{}", "}"}


@dataclass(frozen=True)
class SymbolSpan:
    """A function or class and the lines it covers on one side of a diff."""

    kind: SymbolKind
    name: str
    class_name: Optional[str]
    path: str
    start: int
    end: int
    args: tuple[str, ...] = ()
    source: str = ""
    complexity: int = 1

    @property
    def qualname(self) -> str:
        return f"{self.class_name}.{self.name}" if self.class_name and self.kind == "function" else self.name

    @property
    def body_after_header(self) -> str:
        """Source without its first line, whitespace-normalized, for rename matching."""
        lines = self.source.splitlines()[1:]
        return "\n".join(line.strip() for line in lines if line.strip())


@dataclass(frozen=True)
class ChangedSymbol:
    """One symbol the diff changed. Line numbers are head-side, base-side for removals."""

    path: str
    old_path: Optional[str]
    kind: SymbolKind
    name: str
    class_name: Optional[str]
    change: ChangeKind
    start: int
    end: int
    signature_effect: Optional[SignatureEffect]
    signature_reason: Optional[str]
    old_qualname: Optional[str]
    complexity: int

    @property
    def qualname(self) -> str:
        return f"{self.class_name}.{self.name}" if self.class_name and self.kind == "function" else self.name

    @property
    def key(self) -> tuple[str, str]:
        return (self.path, self.qualname)

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "old_path": self.old_path,
            "kind": self.kind,
            "name": self.name,
            "qualname": self.qualname,
            "class_name": self.class_name,
            "change": self.change,
            "lines": [self.start, self.end],
            "signature_effect": self.signature_effect,
            "signature_reason": self.signature_reason,
            "old_qualname": self.old_qualname,
            "complexity": self.complexity,
        }


def spans_from_parsed(parsed: dict, path: str) -> list[SymbolSpan]:
    """Convert a ``GraphBuilder.parse_file`` result into spans."""
    spans: list[SymbolSpan] = []
    for fn in parsed.get("functions") or []:
        name = fn.get("name")
        if not name or name == "<module>" or not fn.get("line_number"):
            continue
        start = int(fn["line_number"])
        spans.append(
            SymbolSpan(
                kind="function",
                name=name,
                class_name=fn.get("class_context"),
                path=path,
                start=start,
                end=int(fn.get("end_line") or start),
                args=tuple(str(a) for a in fn.get("args") or ()),
                source=fn.get("source") or "",
                complexity=int(fn.get("cyclomatic_complexity") or 1),
            )
        )
    for cls in parsed.get("classes") or []:
        name = cls.get("name")
        if not name or not cls.get("line_number"):
            continue
        start = int(cls["line_number"])
        spans.append(
            SymbolSpan(
                kind="class",
                name=name,
                class_name=None,
                path=path,
                start=start,
                end=int(cls.get("end_line") or start),
                source=cls.get("source") or "",
            )
        )
    return spans


def symbols_touching(spans: Iterable[SymbolSpan], lines: set[int]) -> list[SymbolSpan]:
    """The innermost symbol around each line, deduplicated, in source order."""
    ordered = sorted(spans, key=lambda s: (s.start, -s.end))
    hit: dict[tuple[str, int], SymbolSpan] = {}
    for line in lines:
        best: Optional[SymbolSpan] = None
        for span in ordered:
            if span.start <= line <= span.end and (best is None or span.end - span.start < best.end - best.start):
                best = span
        if best is not None:
            hit[(best.qualname, best.start)] = best
    return sorted(hit.values(), key=lambda s: s.start)


def _callable_params(args: Iterable[str]) -> list[str]:
    params = []
    for arg in args:
        name = arg.strip().lstrip("*&").split(":")[0].split("=")[0].strip()
        if name and name not in _RECEIVERS:
            params.append(name)
    return params


def _has_default(param: str, header: str) -> bool:
    """Whether ``param`` is optional in a signature header (Python, JS/TS, Kotlin, C#)."""
    escaped = re.escape(param)
    return bool(re.search(rf"\b{escaped}\s*\?\s*:", header) or re.search(rf"\b{escaped}\b[^,()]*?=", header))


def signature_effect(old_args: Iterable[str], new_args: Iterable[str], new_header: str) -> tuple[SignatureEffect, str]:
    """What a parameter list change does to existing callers.

    Conservative: a removed, reordered or required new parameter is
    ``breaking``; a new parameter with a default is ``compatible``; anything
    else that differs is ``unknown`` and should be reviewed like a break.
    """
    old = _callable_params(old_args)
    new = _callable_params(new_args)
    removed = [p for p in old if p not in new]
    if removed:
        return "breaking", f"parameter {', '.join(repr(p) for p in removed)} removed or renamed"
    kept = [p for p in new if p in old]
    if kept != old:
        return "breaking", "parameters reordered"
    added = [p for p in new if p not in old]
    if not added:
        return "unknown", "parameter types or annotations changed"
    header = new_header.split("\n", 1)[0] if "\n" in new_header else new_header
    required = [p for p in added if not _has_default(p, header)]
    if required:
        return "breaking", f"required parameter {', '.join(repr(p) for p in required)} added"
    return "compatible", f"optional parameter {', '.join(repr(p) for p in added)} added"


def _header(source: str) -> str:
    """Signature text: up to the end of the parameter list, joined onto one line."""
    text = " ".join(line.strip() for line in source.splitlines()[:12])
    depth = 0
    for i, ch in enumerate(text):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return text[: i + 1]
    return text


def _is_trivial(body: str) -> bool:
    return body.strip().lower() in _TRIVIAL_BODIES


def _changed(span: SymbolSpan, change: ChangeKind, old_path: Optional[str], **extra: object) -> ChangedSymbol:
    return ChangedSymbol(
        path=span.path,
        old_path=old_path,
        kind=span.kind,
        name=span.name,
        class_name=span.class_name,
        change=change,
        start=span.start,
        end=span.end,
        signature_effect=extra.get("signature_effect"),  # type: ignore[arg-type]
        signature_reason=extra.get("signature_reason"),  # type: ignore[arg-type]
        old_qualname=extra.get("old_qualname"),  # type: ignore[arg-type]
        complexity=span.complexity,
    )


def classify_file_changes(
    path: str,
    old_path: Optional[str],
    base_spans: list[SymbolSpan],
    head_spans: list[SymbolSpan],
    added_lines: set[int],
    deleted_lines: set[int],
) -> list[ChangedSymbol]:
    """Classify every symbol a file's diff touched."""
    base_by_q = {s.qualname: s for s in sorted(base_spans, key=lambda s: s.start, reverse=True)}
    head_by_q = {s.qualname: s for s in sorted(head_spans, key=lambda s: s.start, reverse=True)}
    touched_head = {s.qualname for s in symbols_touching(head_spans, added_lines)}
    touched_base = {s.qualname for s in symbols_touching(base_spans, deleted_lines)}

    added = [q for q in head_by_q if q not in base_by_q]
    removed = [q for q in base_by_q if q not in head_by_q]

    renamed: dict[str, str] = {}
    for new_q in added:
        new = head_by_q[new_q]
        body = new.body_after_header
        if _is_trivial(body):
            continue
        for old_q in removed:
            old = base_by_q[old_q]
            if old_q in renamed.values() or old.kind != new.kind:
                continue
            if old.body_after_header == body and _callable_params(old.args) == _callable_params(new.args):
                renamed[new_q] = old_q
                break

    results: list[ChangedSymbol] = []
    for q in added:
        span = head_by_q[q]
        if q in renamed:
            results.append(_changed(span, "renamed", old_path, old_qualname=renamed[q]))
        else:
            results.append(_changed(span, "added", old_path))
    for q in removed:
        if q in renamed.values():
            continue
        results.append(_changed(base_by_q[q], "removed", old_path))
    for q, span in head_by_q.items():
        if q not in base_by_q or (q not in touched_head and q not in touched_base):
            continue
        old = base_by_q[q]
        if span.kind == "function" and _callable_params(old.args) != _callable_params(span.args):
            effect, reason = signature_effect(old.args, span.args, _header(span.source))
            results.append(_changed(span, "signature", old_path, signature_effect=effect, signature_reason=reason))
        elif span.kind == "class":
            # A class whose only changes are inside its methods is reported
            # through those methods; flag it only for class-level lines.
            results.append(_changed(span, "body", old_path))
        else:
            results.append(_changed(span, "body", old_path))
    results.sort(key=lambda c: (c.start, c.qualname))
    return results
