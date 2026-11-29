"""The explain_diff MCP tool: schema, routing and output shape."""

from __future__ import annotations

import asyncio

from codegraphcontext.server import MCPServer
from codegraphcontext.tool_definitions import TOOLS


def test_schema_is_declared():
    props = TOOLS["explain_diff"]["inputSchema"]["properties"]
    assert set(props) == {"revspec", "repo_path", "depth", "format"}
    assert props["format"]["enum"] == ["json", "markdown"]


def _server(graph_builder, cwd):
    server = MCPServer.__new__(MCPServer)
    server.db_manager = None
    server.graph_builder = graph_builder
    server.cwd = cwd
    server.disabled_tools = set()
    server._context_note_pending = False
    return server


def test_tool_returns_json_and_markdown(git_repo, graph_builder):
    git_repo.write("a.py", "def f(x):\n    return x\n")
    git_repo.commit("base")
    git_repo.write("a.py", "def f(x, y=1):\n    return x + y\n")
    git_repo.commit("head")
    server = _server(graph_builder, git_repo.root)

    as_json = server.explain_diff_tool(revspec="HEAD")
    assert as_json["success"] is True
    assert as_json["symbols"][0]["change"] == "signature"
    assert as_json["symbols"][0]["signature_effect"] == "compatible"
    assert as_json["lanes"]["impact"]["status"] == "unavailable"

    as_md = server.explain_diff_tool(revspec="HEAD", format="markdown")
    assert as_md["markdown"].startswith("## Diff explanation")


def test_tool_rejects_option_like_revspecs(git_repo, graph_builder):
    git_repo.write("a.py", "x = 1\n")
    git_repo.commit("base")
    out = _server(graph_builder, git_repo.root).explain_diff_tool(revspec="--output=/tmp/pwned")
    assert out["error_type"] == "invalid_arguments"


def test_handle_tool_call_routes_explain_diff(git_repo, graph_builder):
    git_repo.write("a.py", "def f():\n    return 1\n")
    git_repo.commit("base")
    git_repo.write("a.py", "def f():\n    return 2\n")
    server = _server(graph_builder, git_repo.root)
    result = asyncio.run(server.handle_tool_call("explain_diff", {"repo_path": str(git_repo.root)}))
    assert result["symbols"][0]["qualname"] == "f"
