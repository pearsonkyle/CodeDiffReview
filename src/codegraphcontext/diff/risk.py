"""Which changed files deserve the closest read in a large merge request.

Each file gets a 0 to 10 review priority from signals the explanation
already holds, and the plain reasons behind it, so a reviewer of a 60-file
MR knows where to start. The signals follow repowise's change-risk review:
reach (callers outside the diff and contracts that may break them), the
complexity of the code touched, how often the file changes, and co-change
partners left out of the diff.

It is a ranking aid, not a defect prediction: the weights are fixed and the
reasons are printed so a reader can disagree with them.
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Iterable

from .history import CoChangeHint
from .impact import SymbolImpact
from .symbols import ChangedSymbol

if TYPE_CHECKING:
    from .explain import FileSummary

#: Points per signal before the 0..10 clamp. Each signal saturates on a log scale.
_WEIGHTS = {"breaking": 4.0, "callers": 2.5, "complexity": 1.5, "churn": 1.0, "partners": 1.0, "size": 0.5}
_COMPLEXITY_NOTE = 10
_CHURN_NOTE = 10


@dataclass
class FileRisk:
    path: str
    score: float
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"path": self.path, "score": self.score, "reasons": list(self.reasons)}


def _saturate(value: float, full: float) -> float:
    """0 at 0, 1 at ``full`` and beyond, rising on a log curve in between."""
    if value <= 0:
        return 0.0
    return min(1.0, math.log1p(value) / math.log1p(full))


def _plural(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 's'}"


def rank_files(
    files: Iterable["FileSummary"],
    symbols: Iterable[ChangedSymbol],
    impacts: dict[tuple[str, str], SymbolImpact],
    partners: Iterable[CoChangeHint],
) -> list[FileRisk]:
    """Changed files, highest review priority first."""
    by_file: dict[str, list[ChangedSymbol]] = defaultdict(list)
    for symbol in symbols:
        by_file[symbol.path].append(symbol)
    partners_of: dict[str, list[CoChangeHint]] = defaultdict(list)
    for hint in partners:
        partners_of[hint.path].append(hint)

    ranked: list[FileRisk] = []
    for summary in files:
        path = summary.path
        file_impacts = [impacts[s.key] for s in by_file.get(path, []) if s.key in impacts]
        breaking_callers = {
            (c.path, c.qualname) for i in file_impacts if i.breaking for c in i.outside_production
        }
        callers = {(c.path, c.qualname) for i in file_impacts for c in i.outside_production}
        complexity = max((s.complexity for s in by_file.get(path, []) if s.change != "removed"), default=0)
        hints = partners_of.get(path, [])
        lines = summary.added + summary.deleted

        score = (
            _WEIGHTS["breaking"] * _saturate(len(breaking_callers), 10)
            + _WEIGHTS["callers"] * _saturate(len(callers), 25)
            + _WEIGHTS["complexity"] * _saturate(max(complexity - 1, 0), 30)
            + _WEIGHTS["churn"] * _saturate(summary.churn, 40)
            + _WEIGHTS["partners"] * _saturate(len(hints), 3)
            + _WEIGHTS["size"] * _saturate(lines, 400)
        )
        reasons: list[str] = []
        if breaking_callers:
            reasons.append(f"may break {_plural(len(breaking_callers), 'caller')}")
        elif callers:
            reasons.append(f"{_plural(len(callers), 'caller')} outside the diff")
        if complexity >= _COMPLEXITY_NOTE:
            reasons.append(f"complexity {complexity}")
        if summary.churn >= _CHURN_NOTE:
            reasons.append(f"changed in {summary.churn} recent commits")
        reasons.extend(f"usually changes with {h.partner}" for h in hints)
        ranked.append(FileRisk(path=path, score=round(min(score, 10.0), 1), reasons=reasons))
    ranked.sort(key=lambda r: (-r.score, r.path))
    return ranked
