"""Render a :class:`DiffExplanation` as Markdown (PR or MR comments) or plain text."""

from __future__ import annotations

from .explain import DiffExplanation, plural
from .impact import CallerRef
from .symbols import ChangedSymbol
from .tests_to_run import run_command

_CHANGE_WORDS = {
    "added": "added",
    "removed": "removed",
    "renamed": "renamed",
    "signature": "signature changed",
    "body": "body changed",
}
#: Rows shown per section; the full counts are always printed.
_ROW_CAP = 15
#: Files listed under "Review these files first".
_RISK_ROWS = 8


def _code(text: str) -> str:
    return "`" + text.replace("`", "'") + "`"


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def _short(sha: str | None) -> str:
    return sha[:8] if sha else "working tree"


def _callers(refs: list[CallerRef], cap: int = 3) -> str:
    shown = ", ".join(f"{_code(r.qualname)} in {_code(r.path)}" for r in refs[:cap])
    more = len(refs) - cap
    return shown + (f" and {more} more" if more > 0 else "")


def _describe(symbol: ChangedSymbol) -> str:
    words = _CHANGE_WORDS[symbol.change]
    if symbol.change == "renamed" and symbol.old_qualname:
        words = f"renamed from {_code(symbol.old_qualname)}"
    if symbol.change == "signature" and symbol.signature_effect:
        words += f" ({symbol.signature_effect}: {symbol.signature_reason})"
    return words


def render_markdown(result: DiffExplanation) -> str:
    """A self-contained Markdown review guide."""
    s = result.stats
    lines = [
        "## Diff explanation",
        "",
        f"**{result.headline()}**",
        "",
        f"Base {_code(_short(result.base_sha))} → head {_code(_short(result.head_sha))} · "
        f"+{s.get('lines_added', 0)} −{s.get('lines_deleted', 0)} lines",
        "",
        "| Files changed | Symbols changed | Contracts changed | Outside callers | Independent groups |",
        "| ---: | ---: | ---: | ---: | ---: |",
        f"| {s.get('files_changed', 0)} | {s.get('symbols_changed', 0)} | {s.get('contracts_changed', 0)} "
        f"| {s.get('outside_callers', 0)} | {s.get('independent_groups', 0)} |",
        "",
    ]

    ranked = [r for r in result.risk if r.score > 0]
    if len(result.files) > 1 and ranked:
        lines += [
            "### Review these files first",
            "",
            "Priority from 0 to 10, from reach, complexity, churn and co-change history.",
            "",
            "| File | Priority | Why |",
            "| --- | ---: | --- |",
        ]
        for risk in ranked[:_RISK_ROWS]:
            why = "; ".join(risk.reasons) or "size of the change"
            lines.append(f"| {_code(risk.path)} | {risk.score:.1f} | {_cell(why)} |")
        lines.append("")

    breaking = result.breaking_symbols
    if breaking:
        lines += ["### May break callers outside this diff", ""]
        for symbol in breaking[:_ROW_CAP]:
            impact = result.impacts[symbol.key]
            lines.append(
                f"- {_code(symbol.qualname)} in {_code(symbol.path)} is {_describe(symbol)}; "
                f"called by {_callers(impact.outside_production)}"
            )
        lines.append("")

    if result.partners:
        lines += ["### Usually changes with these, but not in this diff", ""]
        for hint in result.partners[:_ROW_CAP]:
            lines.append(
                f"- {_code(hint.partner)} changed with {_code(hint.path)} in {hint.shared} of its "
                f"last {hint.commits} commits"
            )
        lines += ["", "Check whether these need the same update.", ""]

    if len(result.groups.groups) > 1:
        lines += ["### This diff is several independent changes", ""]
        for i, group in enumerate(result.groups.groups, 1):
            shown = ", ".join(_code(p) for p in group[:6]) + (f" and {len(group) - 6} more" if len(group) > 6 else "")
            lines.append(f"{i}. {plural(len(group), 'file')}: {shown}")
        lines += ["", "Nothing in the graph links these groups, so they could be reviewed or merged separately.", ""]
    if result.groups.tests:
        shown = ", ".join(_code(p) for p in result.groups.tests[:6])
        lines += [f"Tests changed alongside, not linked to one group by the graph: {shown}", ""]

    if result.reading_order:
        lines += [
            "### Suggested reading order",
            "",
            "Callees come before their callers, so each change is read after the code it relies on.",
            "",
            "| # | Symbol | File | Change | Outside callers |",
            "| ---: | --- | --- | --- | ---: |",
        ]
        for i, symbol in enumerate(result.reading_order[:_ROW_CAP], 1):
            impact = result.impacts.get(symbol.key)
            outside = len(impact.outside_production) if impact else 0
            lines.append(
                f"| {i} | {_code(symbol.qualname)} | {_code(symbol.path)} | {_cell(_describe(symbol))} | {outside} |"
            )
        if len(result.reading_order) > _ROW_CAP:
            lines.append(f"| | {len(result.reading_order) - _ROW_CAP} more | | | |")
        lines.append("")

    if result.tests.tests or result.tests.untested:
        lines += ["### Tests to run", ""]
        for test in result.tests.tests[:_ROW_CAP]:
            lines.append(f"- {_code(test.path)}: {_cell('; '.join(test.reasons))}")
        if len(result.tests.tests) > _ROW_CAP:
            lines.append(f"- and {len(result.tests.tests) - _ROW_CAP} more")
        command = run_command(result.tests)
        if command:
            lines += ["", "```bash", command, "```"]
        if result.tests.untested:
            shown = ", ".join(_code(p) for p in result.tests.untested[:6])
            more = len(result.tests.untested) - 6
            if result.tests.tests:
                lines.append("")
            lines.append(f"No test found for: {shown}" + (f" and {more} more" if more > 0 else ""))
        lines.append("")

    complex_symbols = result.complex_symbols
    if complex_symbols:
        lines += ["### Complex code touched", ""]
        for symbol in complex_symbols[:8]:
            lines.append(
                f"- {_code(symbol.qualname)} in {_code(symbol.path)}: cyclomatic complexity {symbol.complexity}"
            )
        lines.append("")

    gaps = [f"{name}: {lane.reason}" for name, lane in result.lanes.items() if lane.status != "available"]
    if gaps:
        lines += ["<details><summary>What was not checked</summary>", ""]
        lines += [f"- {_cell(g)}" for g in gaps]
        lines += ["", "</details>", ""]
    lines.append("<sub>Generated by `cdr explain-diff` from the CodeGraphContext index.</sub>")
    return "\n".join(lines)


def render_text(result: DiffExplanation) -> str:
    """Plain text for a terminal."""
    out = [result.headline(), ""]
    for symbol in result.reading_order:
        impact = result.impacts.get(symbol.key)
        outside = (
            f"  [{len(impact.outside_production)} outside callers]" if impact and impact.outside_production else ""
        )
        flag = "  BREAKING" if impact and impact.breaking else ""
        out.append(
            f"  {symbol.path}:{symbol.start}  {symbol.qualname}  {_describe(symbol).replace('`', '')}{outside}{flag}"
        )
    for hint in result.partners:
        out.append(f"  {hint.path}: usually changes with {hint.partner} ({hint.shared}/{hint.commits} commits)")
    command = run_command(result.tests)
    if command:
        out.append(f"  tests to run: {command}")
    elif result.tests.tests:
        out.append("  tests to run: " + " ".join(t.path for t in result.tests.tests))
    for name, lane in result.lanes.items():
        if lane.status != "available":
            out.append(f"  ({name} {lane.status}: {lane.reason})")
    return "\n".join(out)
