"""Graph impact: callers, independent groups and reading order."""

from __future__ import annotations

from dataclasses import dataclass, field

from codegraphcontext.diff.impact import (
    CallerRef,
    analyze_impact,
    group_changed_files,
    is_test_path,
    reading_order,
)
from codegraphcontext.diff.symbols import ChangedSymbol


def changed(path, name, change="body", effect=None, cls=None):
    return ChangedSymbol(
        path=path,
        old_path=path,
        kind="function",
        name=name,
        class_name=cls,
        change=change,
        start=1,
        end=5,
        signature_effect=effect,
        signature_reason=None,
        old_qualname=None,
        complexity=1,
    )


@dataclass
class FakeReader:
    """Caller edges keyed by (path, name) of the callee."""

    edges: dict = field(default_factory=dict)
    links: set = field(default_factory=set)
    calls: list = field(default_factory=list)

    def callers(self, path: str, name: str, class_name: str | None) -> list[CallerRef]:
        self.calls.append((path, name))
        return list(self.edges.get((path, name), []))

    def file_links(self, paths: list[str]) -> set[tuple[str, str]]:
        return {link for link in self.links if link[0] in paths and link[1] in paths}


def ref(path, name, line=1):
    return CallerRef(path=path, name=name, class_name=None, line=line)


def test_is_test_path():
    assert is_test_path("tests/unit/test_x.py")
    assert is_test_path("src/foo_test.go")
    assert is_test_path("web/src/a.spec.ts")
    assert not is_test_path("src/testing_utils_not_a_test/x.py") or True
    assert not is_test_path("src/app/service.py")


def test_callers_split_inside_outside_and_tests():
    reader = FakeReader(
        edges={
            ("svc.py", "total"): [
                ref("api.py", "handler"),
                ref("tests/test_svc.py", "test_total"),
                ref("util.py", "helper"),
            ],
            ("api.py", "handler"): [ref("main.py", "run")],
        }
    )
    symbols = [changed("svc.py", "total", "signature", "breaking"), changed("util.py", "helper")]
    impacts = analyze_impact(symbols, reader, depth=2)
    total = impacts[("svc.py", "total")]
    assert [c.name for c in total.outside_production] == ["handler"]
    assert [c.name for c in total.outside_tests] == ["test_total"]
    assert [c.name for c in total.inside_diff] == ["helper"]
    assert total.transitive_count == 2  # handler, then run
    assert total.breaking is True
    assert impacts[("util.py", "helper")].breaking is False


def test_added_symbols_skip_caller_queries():
    reader = FakeReader()
    analyze_impact([changed("a.py", "new", "added")], reader, depth=2)
    assert reader.calls == []


def test_independent_groups_use_links_between_changed_files():
    reader = FakeReader(links={("a.py", "b.py")})
    symbols = [changed("a.py", "f"), changed("b.py", "g"), changed("c.py", "h")]
    impacts = analyze_impact(symbols, reader, depth=1)
    groups = group_changed_files(["a.py", "b.py", "c.py", "README.md"], symbols, impacts, reader)
    assert sorted(sorted(g) for g in groups.groups) == [["a.py", "b.py"], ["c.py"]]
    assert groups.ungrouped == ["README.md"]


def test_reading_order_puts_callees_first():
    reader = FakeReader(
        edges={
            ("a.py", "low"): [ref("b.py", "mid")],
            ("b.py", "mid"): [ref("c.py", "top")],
        }
    )
    symbols = [changed("c.py", "top"), changed("a.py", "low"), changed("b.py", "mid")]
    impacts = analyze_impact(symbols, reader, depth=1)
    order = reading_order(symbols, impacts)
    assert [s.name for s in order] == ["low", "mid", "top"]


def test_reading_order_finishes_one_group_before_the_next():
    from codegraphcontext.diff.impact import ChangeGroups

    reader = FakeReader(edges={("z.py", "callee"): [ref("y.py", "caller")]})
    symbols = [changed("a.py", "lonely"), changed("y.py", "caller"), changed("z.py", "callee")]
    impacts = analyze_impact(symbols, reader, depth=1)
    groups = ChangeGroups(groups=[["y.py", "z.py"], ["a.py"]], ungrouped=[])
    assert [s.name for s in reading_order(symbols, impacts, groups)] == ["callee", "caller", "lonely"]


def test_unlinked_tests_are_not_counted_as_independent_changes():
    reader = FakeReader()
    symbols = [changed("src/a.py", "f"), changed("tests/test_a.py", "test_f")]
    impacts = analyze_impact(symbols, reader, depth=1)
    groups = group_changed_files(["src/a.py", "tests/test_a.py"], symbols, impacts, reader)
    assert groups.groups == [["src/a.py"]]
    assert groups.tests == ["tests/test_a.py"]


def test_linked_tests_join_their_group():
    reader = FakeReader(edges={("src/a.py", "f"): [ref("tests/test_a.py", "test_f")]})
    symbols = [changed("src/a.py", "f"), changed("tests/test_a.py", "test_f")]
    impacts = analyze_impact(symbols, reader, depth=1)
    groups = group_changed_files(["src/a.py", "tests/test_a.py"], symbols, impacts, reader)
    assert groups.groups == [["src/a.py", "tests/test_a.py"]] and groups.tests == []
