"""Turning graph rows into the snapshot the maps are drawn from."""

from __future__ import annotations

from codegraphcontext.viz.repo_data import snapshot_from_rows


def test_snapshot_aggregates_functions_links_and_sizes(tmp_path):
    root = tmp_path / "repo"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "a.py").write_text("x\n" * 40)
    (root / "pkg" / "b.py").write_text("y\n" * 10)
    functions = [
        {"path": str(root / "pkg/a.py"), "name": "f", "class_name": None, "line": 1, "end_line": 20, "complexity": 12},
        {"path": str(root / "pkg/a.py"), "name": "g", "class_name": "A", "line": 21, "end_line": 40, "complexity": 3},
        {"path": str(root / "pkg/b.py"), "name": "h", "class_name": None, "line": 1, "end_line": 10, "complexity": 1},
        {"path": "/elsewhere/x.py", "name": "z", "class_name": None, "line": 1, "end_line": 2, "complexity": 99},
        {
            "path": str(root / "pkg/b.py"),
            "name": "<module>",
            "class_name": None,
            "line": 1,
            "end_line": 10,
            "complexity": 1,
        },
    ]
    links = [
        {"src": str(root / "pkg/b.py"), "dst": str(root / "pkg/a.py"), "n": 3},
        {"src": str(root / "pkg/b.py"), "dst": "/elsewhere/x.py", "n": 1},
    ]
    files = [str(root / "pkg/a.py"), str(root / "pkg/b.py"), str(root / "pkg/missing.py")]
    snap = snapshot_from_rows(root, files, functions, links, churn={"pkg/a.py": 7})

    assert set(snap.files) == {"pkg/a.py", "pkg/b.py", "pkg/missing.py"}
    a = snap.files["pkg/a.py"]
    assert (a.loc, a.functions, a.max_complexity, a.churn) == (40, 2, 12, 7)
    assert snap.files["pkg/missing.py"].loc == 1
    assert snap.links == {("pkg/b.py", "pkg/a.py"): 3}
    assert [f.qualname for f in snap.top_functions(1)] == ["f"]
    assert snap.callers_of("pkg/a.py") == ["pkg/b.py"]
    assert snap.hotspots(1)[0].path == "pkg/a.py"
