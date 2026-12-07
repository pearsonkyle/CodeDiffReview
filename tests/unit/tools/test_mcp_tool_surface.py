"""The MCP tool surface offers one tool per job.

``analyze_code_relationships`` used to accept ``dead_code`` and
``find_complexity`` too, which ran the same queries as ``find_dead_code`` and
``find_most_complex_functions`` without their options (decorator exclusions,
result limits). Agents saw two ways to do one thing; only the dedicated tools
remain.
"""

from __future__ import annotations

from unittest.mock import MagicMock

from codegraphcontext.tool_definitions import TOOLS
from codegraphcontext.tools.handlers.analysis_handlers import analyze_code_relationships

REMOVED = {"dead_code": "find_dead_code", "find_complexity": "find_most_complex_functions"}


def test_relationship_query_types_do_not_duplicate_dedicated_tools():
    query_types = TOOLS["analyze_code_relationships"]["inputSchema"]["properties"]["query_type"]["enum"]
    assert not set(REMOVED) & set(query_types)
    for tool in REMOVED.values():
        assert tool in TOOLS


def test_removed_query_types_point_at_the_dedicated_tool():
    finder = MagicMock()
    for query_type, tool in REMOVED.items():
        out = analyze_code_relationships(finder, query_type=query_type, target="x")
        assert "error" in out and tool in out["error"]
    finder.analyze_code_relationships.assert_not_called()


def test_supported_query_types_list_matches_the_schema():
    out = analyze_code_relationships(MagicMock(), query_type=None, target=None)
    schema = TOOLS["analyze_code_relationships"]["inputSchema"]["properties"]["query_type"]["enum"]
    assert out["supported_query_types"] == schema


def test_tool_descriptions_are_unique():
    descriptions = [t["description"].strip().lower() for t in TOOLS.values()]
    assert len(descriptions) == len(set(descriptions))
