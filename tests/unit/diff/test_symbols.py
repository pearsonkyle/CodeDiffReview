"""Mapping changed lines onto symbols and classifying the change."""

from __future__ import annotations

from codegraphcontext.diff.symbols import (
    SymbolSpan,
    classify_file_changes,
    signature_effect,
    symbols_touching,
)


def span(name, start, end, *, cls=None, args=(), body="", kind="function", complexity=1):
    return SymbolSpan(
        kind=kind,
        name=name,
        class_name=cls,
        path="m.py",
        start=start,
        end=end,
        args=tuple(args),
        source=body,
        complexity=complexity,
    )


def test_innermost_symbol_wins():
    klass = span("Box", 1, 20, kind="class")
    method = span("size", 3, 6, cls="Box", args=("self",))
    assert [s.qualname for s in symbols_touching([klass, method], {4})] == ["Box.size"]
    assert [s.qualname for s in symbols_touching([klass, method], {10})] == ["Box"]
    assert symbols_touching([klass, method], {30}) == []


def test_signature_effect_rules():
    assert signature_effect(("a", "b"), ("a",), "def f(a):")[0] == "breaking"
    assert signature_effect(("a", "b"), ("b", "a"), "def f(b, a):")[0] == "breaking"
    assert signature_effect(("self", "a"), ("self", "a", "b"), "def f(self, a, b=None):")[0] == "compatible"
    assert signature_effect(("a",), ("a", "b"), "def f(a, b):")[0] == "breaking"
    assert signature_effect(("a",), ("a", "b"), "function f(a, b?: number) {")[0] == "compatible"
    effect, reason = signature_effect(("a",), ("a", "b"), "def f(a, b):")
    assert "b" in reason


def test_classifies_added_removed_renamed_signature_and_body():
    base = [
        span("keep", 1, 3, args=("x",), body="def keep(x):\n    return x\n"),
        span("old_name", 5, 7, args=(), body="def old_name():\n    return 42\n"),
        span("gone", 9, 10, body="def gone():\n    pass\n"),
        span("sig", 12, 13, args=("a", "b"), body="def sig(a, b):\n    return a\n"),
    ]
    head = [
        span("keep", 1, 3, args=("x",), body="def keep(x):\n    return x + 1\n"),
        span("new_name", 5, 7, args=(), body="def new_name():\n    return 42\n"),
        span("sig", 9, 10, args=("a",), body="def sig(a):\n    return a\n"),
        span("fresh", 12, 13, body="def fresh():\n    pass\n"),
    ]
    changes = classify_file_changes(
        path="m.py",
        old_path="m.py",
        base_spans=base,
        head_spans=head,
        added_lines={2, 5, 9, 12, 13},
        deleted_lines={2, 5, 9, 10, 12},
    )
    by_name = {c.qualname: c for c in changes}
    assert by_name["keep"].change == "body"
    assert by_name["new_name"].change == "renamed" and by_name["new_name"].old_qualname == "old_name"
    assert by_name["gone"].change == "removed"
    assert by_name["sig"].change == "signature" and by_name["sig"].signature_effect == "breaking"
    assert by_name["fresh"].change == "added"
    assert "old_name" not in by_name


def test_untouched_symbols_are_not_reported():
    base = [span("a", 1, 2, body="def a(): pass")]
    head = [span("a", 1, 2, body="def a(): pass")]
    assert classify_file_changes("m.py", "m.py", base, head, added_lines={5}, deleted_lines=set()) == []
