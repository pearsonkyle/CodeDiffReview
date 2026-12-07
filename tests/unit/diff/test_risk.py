"""Per-file review priority: which changed files deserve the closest read."""

from __future__ import annotations

from dataclasses import replace

from codegraphcontext.diff.explain import FileSummary
from codegraphcontext.diff.history import CoChangeHint
from codegraphcontext.diff.impact import CallerRef, SymbolImpact
from codegraphcontext.diff.risk import rank_files
from codegraphcontext.diff.symbols import ChangedSymbol


def _file(path: str, added: int = 5, deleted: int = 1, churn: int = 0) -> FileSummary:
    return FileSummary(
        path=path, old_path=None, status="modified", added=added, deleted=deleted, binary=False, parsed=True, churn=churn
    )


def _symbol(path: str, name: str, change: str = "body", complexity: int = 1) -> ChangedSymbol:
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
        complexity=complexity,
    )


def test_breaking_change_with_callers_ranks_first_with_reasons():
    risky = _symbol("core/db.py", "connect", change="removed")
    impact = SymbolImpact(symbol=risky)
    impact.outside_production.extend(
        CallerRef(path=f"app/m{i}.py", name="run", class_name=None, line=1) for i in range(3)
    )
    calm = _symbol("docs_gen.py", "fmt")
    ranked = rank_files(
        files=[_file("docs_gen.py"), _file("core/db.py")],
        symbols=[calm, risky],
        impacts={risky.key: impact, calm.key: SymbolImpact(symbol=calm)},
        partners=[],
    )
    assert [r.path for r in ranked] == ["core/db.py", "docs_gen.py"]
    top = ranked[0]
    assert 0 < top.score <= 10
    assert "may break 3 callers" in top.reasons
    assert ranked[1].score < top.score


def test_complexity_churn_and_missing_partners_raise_the_score():
    plain = rank_files(files=[_file("a.py")], symbols=[_symbol("a.py", "f")], impacts={}, partners=[])[0]
    busy = rank_files(
        files=[_file("a.py", churn=30)],
        symbols=[_symbol("a.py", "f", complexity=25)],
        impacts={},
        partners=[CoChangeHint(path="a.py", partner="b.py", shared=6, commits=8)],
    )[0]
    assert busy.score > plain.score
    assert "complexity 25" in busy.reasons
    assert "changed in 30 recent commits" in busy.reasons
    assert "usually changes with b.py" in busy.reasons


def test_scores_are_bounded_and_serializable():
    sym = _symbol("x.py", "f", change="signature", complexity=80)
    sym = replace(sym, signature_effect="breaking")
    impact = SymbolImpact(symbol=sym)
    impact.outside_production.extend(CallerRef(path=f"c{i}.py", name="g", class_name=None, line=1) for i in range(500))
    ranked = rank_files(
        files=[_file("x.py", added=5000, deleted=5000, churn=999)],
        symbols=[sym],
        impacts={sym.key: impact},
        partners=[CoChangeHint(path="x.py", partner=f"p{i}.py", shared=9, commits=9) for i in range(10)],
    )
    assert ranked[0].score == 10.0
    assert ranked[0].to_dict()["path"] == "x.py"


def test_binary_and_unparsed_files_still_rank():
    ranked = rank_files(files=[_file("logo.png", added=0, deleted=0)], symbols=[], impacts={}, partners=[])
    assert ranked[0].score == 0.0 and ranked[0].reasons == []
