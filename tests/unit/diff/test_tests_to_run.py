"""Which tests a change needs, and why each one is on the list."""

from __future__ import annotations

from codegraphcontext.diff.impact import CallerRef, SymbolImpact
from codegraphcontext.diff.symbols import ChangedSymbol
from codegraphcontext.diff.tests_to_run import run_command, select_tests


def _symbol(path: str, name: str, change: str = "body") -> ChangedSymbol:
    return ChangedSymbol(
        path=path,
        old_path=None,
        kind="function",
        name=name,
        class_name=None,
        change=change,
        start=1,
        end=3,
        signature_effect=None,
        signature_reason=None,
        old_qualname=None,
        complexity=1,
    )


def test_tests_calling_a_changed_symbol_are_selected():
    total = _symbol("shop/cart.py", "total")
    impact = SymbolImpact(symbol=total)
    impact.outside_tests.append(CallerRef(path="tests/test_checkout.py", name="test_pay", class_name=None, line=4))
    selection = select_tests(
        changed_paths=["shop/cart.py"],
        symbols=[total],
        impacts={total.key: impact},
        tracked=set(),
    )
    assert [t.path for t in selection.tests] == ["tests/test_checkout.py"]
    assert selection.tests[0].reasons == ["calls `total` (shop/cart.py)"]


def test_tests_named_after_a_changed_file_are_selected():
    tracked = {
        "tests/unit/test_cart.py",
        "src/shop/cart.test.ts",
        "src/shop/CartTest.java",
        "tests/test_other.py",
    }
    selection = select_tests(
        changed_paths=["shop/cart.py", "src/shop/cart.ts", "src/shop/Cart.java"],
        symbols=[],
        impacts={},
        tracked=tracked,
    )
    paths = [t.path for t in selection.tests]
    assert paths == ["src/shop/CartTest.java", "src/shop/cart.test.ts", "tests/unit/test_cart.py"]
    assert all(t.reasons[0].startswith("named after") for t in selection.tests)


def test_changed_tests_are_selected_first_and_reasons_merge():
    total = _symbol("shop/cart.py", "total")
    impact = SymbolImpact(symbol=total)
    impact.outside_tests.append(CallerRef(path="tests/test_cart.py", name="test_total", class_name=None, line=2))
    selection = select_tests(
        changed_paths=["shop/cart.py", "tests/test_new.py"],
        symbols=[total],
        impacts={total.key: impact},
        tracked={"tests/test_cart.py", "tests/test_new.py"},
    )
    assert [t.path for t in selection.tests] == ["tests/test_new.py", "tests/test_cart.py"]
    cart = selection.tests[1]
    assert cart.reasons == ["calls `total` (shop/cart.py)", "named after shop/cart.py"]
    assert selection.to_dict()["count"] == 2


def test_untested_changed_source_files_are_named():
    selection = select_tests(changed_paths=["shop/cart.py", "README.md"], symbols=[], impacts={}, tracked=set())
    assert selection.tests == []
    assert selection.untested == ["shop/cart.py"]


def test_run_command_for_python_and_mixed_suites():
    py = select_tests(
        changed_paths=["tests/test_a.py", "tests/test_b.py"], symbols=[], impacts={}, tracked=set()
    )
    assert run_command(py) == "pytest tests/test_a.py tests/test_b.py"
    mixed = select_tests(changed_paths=["tests/test_a.py", "web/a.test.ts"], symbols=[], impacts={}, tracked=set())
    assert run_command(mixed) is None
    assert run_command(select_tests(changed_paths=[], symbols=[], impacts={}, tracked=set())) is None
