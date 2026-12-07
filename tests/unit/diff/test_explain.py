"""End to end: a real git repo, the real tree-sitter parser, a fake graph."""

from __future__ import annotations

import json

from codegraphcontext.diff.explain import DiffExplainer
from codegraphcontext.diff.impact import CallerRef
from codegraphcontext.diff.render import render_markdown, render_text

BASE = """\
def total(items, tax):
    return sum(items) * tax


def report(items):
    return f"{total(items, 1.1)}"


def legacy():
    return "old"
"""

HEAD = """\
def total(items):
    subtotal = sum(items)
    return subtotal


def report(items):
    return f"{total(items)}"


def fresh():
    return "new"
"""


class Reader:
    def callers(self, path, name, class_name):
        if (path, name) == ("shop/cart.py", "total"):
            return [
                CallerRef(path="shop/cart.py", name="report", class_name=None, line=7),
                CallerRef(path="shop/checkout.py", name="pay", class_name=None, line=3),
                CallerRef(path="tests/test_cart.py", name="test_total", class_name=None, line=2),
            ]
        return []

    def file_links(self, paths):
        return set()


def build(git_repo):
    git_repo.write("shop/cart.py", BASE)
    git_repo.write("shop/checkout.py", "from shop.cart import total\n\ndef pay(x):\n    return total(x, 1)\n")
    git_repo.write("README.md", "hi\n")
    git_repo.commit("base")
    git_repo.write("shop/cart.py", HEAD)
    git_repo.write("README.md", "hello\n")
    git_repo.commit("change cart")


def test_explains_a_commit(git_repo, source_parser):
    build(git_repo)
    result = DiffExplainer(git_repo.root, source_parser, Reader()).explain("HEAD", depth=2)

    by_name = {s.qualname: s for s in result.symbols}
    assert by_name["total"].change == "signature"
    assert by_name["total"].signature_effect == "breaking"
    assert by_name["report"].change == "body"
    assert by_name["fresh"].change == "added"
    assert by_name["legacy"].change == "removed"

    total = result.impacts[("shop/cart.py", "total")]
    assert [c.path for c in total.outside_production] == ["shop/checkout.py"]
    assert result.breaking_symbols == [by_name["total"]]
    assert result.lanes["symbols"].status == "available"
    assert result.lanes["impact"].status == "available"
    assert result.stats["files_changed"] == 2
    assert result.stats["outside_callers"] == 1
    assert [s.qualname for s in result.reading_order][:1] == ["total"]

    payload = result.to_dict()
    json.dumps(payload)
    assert payload["stats"]["symbols_changed"] == 4
    assert payload["lanes"]["impact"]["status"] == "available"

    md = render_markdown(result)
    assert "## Diff explanation" in md
    assert "`total`" in md and "breaking" in md
    assert "shop/checkout.py" in md
    text = render_text(result)
    assert "total" in text


def test_without_graph_reports_impact_unavailable(git_repo, source_parser):
    build(git_repo)
    result = DiffExplainer(git_repo.root, source_parser, None).explain("HEAD")
    assert result.lanes["impact"].status == "unavailable"
    assert result.impacts == {}
    assert result.symbols  # symbol lane still works without a graph


def test_working_tree_changes(git_repo, source_parser):
    build(git_repo)
    git_repo.write("shop/cart.py", HEAD.replace("subtotal = sum(items)", "subtotal = sum(items) or 0"))
    result = DiffExplainer(git_repo.root, source_parser, Reader()).explain(None)
    assert result.working_tree is True
    assert [s.qualname for s in result.symbols] == ["total"]
    assert result.symbols[0].change == "body"


def test_markup_files_are_listed_but_not_parsed(git_repo, source_parser):
    build(git_repo)
    git_repo.write("site/index.html", "<div class='a'></div>\n")
    git_repo.commit("page")
    result = DiffExplainer(git_repo.root, source_parser, Reader()).explain("HEAD")
    assert result.symbols == []
    assert [f.path for f in result.files] == ["site/index.html"]
    assert result.lanes["symbols"].status == "available"


def test_counts_read_as_english():
    from codegraphcontext.diff.explain import plural

    assert plural(1, "file") == "1 file"
    assert plural(0, "file") == "0 files"
    assert plural(3, "symbol") == "3 symbols"


def test_headline_uses_singular_for_one(git_repo, source_parser):
    git_repo.write("solo.py", "def a(x):\n    return x\n")
    git_repo.commit("one")
    git_repo.write("solo.py", "def a(x, y):\n    return x + y\n")
    result = DiffExplainer(git_repo.root, source_parser, None).explain(None)
    assert result.headline().startswith("1 file and 1 symbol changed")


def test_explanation_carries_review_priority_tests_and_partners(git_repo, source_parser):
    git_repo.write("shop/cart.py", BASE)
    git_repo.write("shop/checkout.py", "from shop.cart import total\n\ndef pay(x):\n    return total(x, 1)\n")
    git_repo.write("shop/prices.json", "{}\n")
    git_repo.write("tests/test_cart.py", "def test_total():\n    assert True\n")
    git_repo.commit("base")
    for i in range(3):
        git_repo.write("shop/cart.py", BASE + f"\n# rev {i}\n")
        git_repo.write("shop/prices.json", f'{{"rev": {i}}}\n')
        git_repo.commit(f"cart and prices {i}")
    git_repo.write("shop/cart.py", HEAD)
    git_repo.write("CHANGELOG.md", "cart total drops tax\n")
    git_repo.commit("change cart without prices")

    result = DiffExplainer(git_repo.root, source_parser, Reader()).explain("HEAD")

    assert [h.partner for h in result.partners] == ["shop/prices.json"]
    assert result.lanes["history"].status == "available"
    assert [t.path for t in result.tests.tests] == ["tests/test_cart.py"]
    assert result.risk[0].path == "shop/cart.py" and "may break 1 caller" in result.risk[0].reasons
    assert result.stats["tests_to_run"] == 1
    assert result.stats["missing_partners"] == 1

    payload = result.to_dict()
    json.dumps(payload)
    assert payload["tests"]["command"] == "pytest tests/test_cart.py"
    assert payload["co_change"][0]["partner"] == "shop/prices.json"
    assert payload["review_priority"][0]["path"] == "shop/cart.py"

    md = render_markdown(result)
    assert "### Review these files first" in md
    assert "### Usually changes with these, but not in this diff" in md
    assert "### Tests to run" in md and "pytest tests/test_cart.py" in md
    text = render_text(result)
    assert "tests to run: pytest tests/test_cart.py" in text
    assert "usually changes with shop/prices.json" in text


def test_untested_files_are_named_without_a_gap(git_repo, source_parser):
    git_repo.write("solo.py", "def a(x):\n    return x\n")
    git_repo.commit("one")
    git_repo.write("solo.py", "def a(x, y):\n    return x + y\n")
    md = render_markdown(DiffExplainer(git_repo.root, source_parser, None).explain(None))
    assert "### Tests to run\n\nNo test found for: `solo.py`" in md
