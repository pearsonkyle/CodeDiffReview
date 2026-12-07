"""The self-contained HTML reports: payloads, escaping and structure."""

from __future__ import annotations

import json
import re

from codegraphcontext.diff.explain import DiffExplanation, FileSummary, Lane
from codegraphcontext.diff.impact import CallerRef, ChangeGroups, SymbolImpact
from codegraphcontext.diff.symbols import ChangedSymbol
from codegraphcontext.viz.reports import (
    complexity_band,
    diff_report_payload,
    render_diff_report,
    render_repo_map,
    repo_map_payload,
)
from codegraphcontext.viz.repo_data import FileInfo, FunctionInfo, RepoSnapshot


def snapshot(tmp_path):
    files = {
        "core/db.py": FileInfo("core/db.py", loc=400, functions=10, max_complexity=25, total_complexity=60, churn=9),
        "core/jobs.py": FileInfo("core/jobs.py", loc=200, functions=6, max_complexity=4, total_complexity=12, churn=2),
        "cli/main.py": FileInfo(
            "cli/main.py", loc=900, functions=30, max_complexity=48, total_complexity=200, churn=20
        ),
        "cli/</script><b>x.py": FileInfo(
            "cli/</script><b>x.py", loc=30, functions=1, max_complexity=1, total_complexity=1
        ),
        "README.md": FileInfo("README.md", loc=50),
    }
    functions = [FunctionInfo("cli/main.py", "index", None, 10, 48), FunctionInfo("core/db.py", "connect", "DB", 5, 25)]
    links = {("cli/main.py", "core/db.py"): 12, ("cli/main.py", "core/jobs.py"): 3, ("core/jobs.py", "core/db.py"): 1}
    return RepoSnapshot(root=tmp_path, files=files, functions=functions, links=links)


def extract_payload(html: str) -> dict:
    match = re.search(r'<script type="application/json" id="cgc-data">(.*?)</script>', html, re.S)
    assert match, "payload script missing"
    return json.loads(match.group(1))


def test_complexity_bands():
    assert complexity_band(0)["label"] == "No functions"
    assert complexity_band(3)["label"] == "Simple"
    assert complexity_band(15)["label"] == "Moderate"
    assert complexity_band(80)["label"] == "Very high"


def test_repo_map_payload_has_both_views(tmp_path):
    payload = repo_map_payload(snapshot(tmp_path), title="demo")
    arch = payload["architecture"]
    assert {c["name"] for c in arch["clusters"]} >= {"cli", "core"}
    assert len(arch["files"]) == 5
    assert any(b["w"] == 15 for b in arch["bands"])  # cli -> core: 12 + 3
    cx = {f["p"]: f["cx"] for f in arch["files"]}
    for f in arch["files"]:  # every file dot sits inside its cluster disc
        c = arch["clusters"][f["c"]]
        assert ((f["x"] - c["x"]) ** 2 + (f["y"] - c["y"]) ** 2) ** 0.5 + f["s"] <= c["r"] + 0.01
    assert cx["cli/main.py"] == 48
    health = payload["complexity"]
    assert any(n["p"] == "cli/main.py" and n["leaf"] for n in health["nodes"])
    db_index = [f["p"] for f in arch["files"]].index("core/db.py")
    callers = {arch["files"][i]["p"] for i in arch["callers"][str(db_index)]}
    assert callers == {"cli/main.py", "core/jobs.py"}
    assert payload["panel"]["complex"][0]["name"] == "index"


def test_repo_map_html_is_self_contained_and_escaped(tmp_path):
    html = render_repo_map(snapshot(tmp_path), title="demo <repo>")
    assert html.startswith("<!DOCTYPE html>")
    assert "<script src=" not in html and "https://" not in html.split("<body")[1].split("cgc-data")[0]
    assert "</script><b>" not in html  # the hostile file name cannot close the data block
    assert "demo &lt;repo&gt;" in html
    assert "innerHTML" not in html  # all text goes in through textContent
    payload = extract_payload(html)
    assert payload["kind"] == "repo-map"


def explanation():
    sym = ChangedSymbol(
        path="core/db.py",
        old_path="core/db.py",
        kind="function",
        name="connect",
        class_name="DB",
        change="signature",
        start=5,
        end=20,
        signature_effect="breaking",
        signature_reason="parameter 'timeout' removed",
        old_qualname=None,
        complexity=25,
    )
    impact = SymbolImpact(
        symbol=sym,
        outside_production=[CallerRef("cli/main.py", "index", None, 12)],
        outside_tests=[CallerRef("tests/test_db.py", "test_connect", None, 3)],
        transitive=[CallerRef("cli/main.py", "index", None, 12), CallerRef("core/jobs.py", "run", None, 4)],
    )
    return DiffExplanation(
        revspec="main..feature",
        base_sha="a" * 40,
        head_sha="b" * 40,
        files=[
            FileSummary("core/db.py", None, "modified", 10, 4, False, True),
            FileSummary("docs/new.md", None, "added", 3, 0, False, False),
        ],
        symbols=[sym],
        impacts={sym.key: impact},
        groups=ChangeGroups([["core/db.py"]], ["docs/new.md"]),
        reading_order=[sym],
        lanes={"symbols": Lane("available"), "impact": Lane("available")},
        stats={
            "files_changed": 2,
            "symbols_changed": 1,
            "contracts_changed": 1,
            "outside_callers": 1,
            "independent_groups": 1,
            "lines_added": 13,
            "lines_deleted": 4,
            "breaking": 1,
        },
    )


def test_diff_payload_marks_changed_callers_and_transitive_files(tmp_path):
    payload = diff_report_payload(explanation(), snapshot(tmp_path))
    roles = {c["p"]: c["role"] for c in payload["treemap"]["cells"] if c["leaf"]}
    assert roles["core/db.py"] == "changed"
    assert roles["cli/main.py"] == "caller"
    assert roles["core/jobs.py"] == "transitive"
    assert roles["docs/new.md"] == "changed"  # changed files missing from the index still show
    assert payload["impact"][0]["symbol"] == "DB.connect"
    assert payload["impact"][0]["callers"][0]["name"] == "index"
    assert payload["tiles"][0] == {"label": "Files changed", "value": 2, "note": "+13 / -4 lines"}


def test_diff_report_html(tmp_path):
    html = render_diff_report(explanation(), snapshot(tmp_path), title="Review")
    payload = extract_payload(html)
    assert payload["kind"] == "diff"
    assert "Blast radius" in html


def test_diff_payload_has_a_portrait_treemap_for_narrow_screens(tmp_path):
    payload = diff_report_payload(explanation(), snapshot(tmp_path))
    wide, narrow = payload["treemap"], payload["treemap_narrow"]
    assert wide["width"] > wide["height"]
    assert narrow["width"] < narrow["height"]
    roles = {c["p"]: c["role"] for c in narrow["cells"] if c["leaf"]}
    assert roles == {c["p"]: c["role"] for c in wide["cells"] if c["leaf"]}
    for cell in narrow["cells"]:
        assert 0 <= cell["x"] and cell["x"] + cell["w"] <= narrow["width"] + 0.01
        assert 0 <= cell["y"] and cell["y"] + cell["h"] <= narrow["height"] + 0.01


def test_pages_ship_touch_friendly_controls(tmp_path):
    for html in (render_repo_map(snapshot(tmp_path), "m"), render_diff_report(explanation(), snapshot(tmp_path), "d")):
        assert 'class="zoombar"' in html or "zoombar" in html  # +/-/reset buttons over every map
        assert "touch-action" in html  # pinch and drag are handled, page scroll still works
        assert "@media (max-width: 720px)" in html  # phone layout rules
        assert "readout" in html  # tapping a shape names it, since tooltips need a mouse


def test_plural_labels():
    from codegraphcontext.viz.report_assets import PAGE_TEMPLATE

    assert '" files"' not in PAGE_TEMPLATE  # counts go through plural(), so "1 file" not "1 files"
    assert "function plural(" in PAGE_TEMPLATE


def test_diff_report_draws_shipped_code_plus_everything_the_diff_touches(tmp_path):
    from codegraphcontext.cli.diff_commands import report_snapshot

    snap = snapshot(tmp_path)
    snap.files["tests/fixtures/app.py"] = FileInfo("tests/fixtures/app.py", loc=40)
    snap.files["vendor/lib.py"] = FileInfo("vendor/lib.py", loc=40)
    result = explanation()
    result.impacts[result.symbols[0].key].outside_production.append(CallerRef("vendor/lib.py", "use", None, 1))
    drawn = report_snapshot(result, snap)
    assert "tests/fixtures/app.py" not in drawn.files
    assert "vendor/lib.py" in drawn.files  # a caller of the change stays on the map
    assert "core/db.py" in drawn.files


def test_diff_payload_carries_priority_partners_and_tests(tmp_path):
    from codegraphcontext.diff.history import CoChangeHint
    from codegraphcontext.diff.risk import FileRisk
    from codegraphcontext.diff.tests_to_run import SelectedTest, TestSelection

    result = explanation()
    result.risk = [FileRisk("core/db.py", 7.5, ["may break 1 caller"]), FileRisk("docs/new.md", 0.0, [])]
    result.partners = [CoChangeHint("core/db.py", "core/schema.py", 4, 5)]
    result.tests = TestSelection(tests=[SelectedTest("tests/test_db.py", ["calls `DB.connect` (core/db.py)"])], untested=[])
    payload = diff_report_payload(result, snapshot(tmp_path))
    assert payload["priority"] == [{"path": "core/db.py", "score": 7.5, "reasons": ["may break 1 caller"]}]
    assert payload["partners"] == [
        {"path": "core/db.py", "partner": "core/schema.py", "shared_commits": 4, "commits": 5, "confidence": 0.8}
    ]
    assert payload["run_tests"]["command"] == "pytest tests/test_db.py"
    html = render_diff_report(result, snapshot(tmp_path), title="Review")
    assert "Review these files first" in html and "Tests to run" in html and "Usually changes with" in html
