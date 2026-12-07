# Introduction to CodeDiffReview

CodeDiffReview is a fork of [CodeGraphContext](https://github.com/CodeGraphContext/CodeGraphContext) (MIT) that adds change review on top of the code graph: `cdr explain-diff` explains what a diff or merge request changes and who depends on it, and `cdr map` draws offline architecture and complexity maps of a repository. The command is `cdr`; the old `cdr` command still works as an alias.

Underneath, it is a high-performance, developer-focused **Code Intelligence Engine** that transforms source repositories into semantic, queryable property graphs. Tree-sitter and optional SCIP indexers extract symbols; CGC resolves calls, imports, and inheritance into a graph you can query from the CLI, MCP tools, or the HTTP API gateway.

The version in the header identifies this documentation's source build. Run `cdr version` for your installed package. The `codegraphcontext` package on PyPI is the upstream project and does not include `cdr`; see [Installation](getting-started/installation.md) to install this fork.

Relationship coverage depends on the language, indexer and source construct. Treat inferred links and dead-code results as evidence to verify against source and tests. See [MCP operating notes](reference/mcp-operating-notes.md) for practical limits.

---

## Core Capabilities

- **Diff and merge request explanation**: `cdr explain-diff` lists the functions and classes a change touches, flags breaking signature changes, and shows the callers each change affects, as text, Markdown, JSON or an offline HTML report. See [Explaining a Diff](guides/diff-review.md).
- **Repository maps**: `cdr map` writes an offline page with a zoomable architecture map and a complexity map that work with a mouse or touch, on desktop and phone screens. See [Repository Maps](guides/repo-maps.md).
- **Semantic AST Extraction**: Utilizes tree-sitter for syntax analysis and SCIP (Sourcegraph Code Intelligence Protocol) for static symbol resolution across multiple directories.
- **Model Context Protocol (MCP) Integration**: Built-in MCP server support allows AI models and IDE agents (Cursor, Claude, VS Code, Windsurf) to query the codebase context dynamically.
- **Pluggable Database Architecture**: Relate by default on Windows and Python 3.10/3.11; FalkorDB Lite on Linux/macOS with Python 3.12+; KuzuDB and LadybugDB alternatives; configured FalkorDB Remote, Nornic, and Neo4j servers. See the [default matrix and selection rules](reference/config.md#default-database-backend).
- **Filesystem Synchronization**: Integrated directory watchers monitor file updates and update the graph incrementally.
- **Portable Code Graphs**: Supports exporting and importing serialized graph representations as `.cgc` bundles for offline sharing and registry integration.

---

## Architectural Layout

CodeDiffReview acts as the translation layer between source code parsing engines, graph datastores, and consumer clients.

```mermaid
graph TD
    src[Source Code] --> parse[Tree-sitter & SCIP Ingestion]
    parse --> builder[Graph Builder & Linker]
    builder --> db[Selected graph backend]
    db --> cli[cdr CLI]
    cli --> review[Diff Reports & Repo Maps]
    db --> mcp[MCP Server Gateway]
    mcp --> ai[AI Assistant Interfaces]
```

---

## Documentation Roadmap

To get started with CodeDiffReview, follow the structured sections below:

1. **[Getting Started](getting-started/prerequisites.md)**: Explore prerequisites, installation steps, quickstart tutorials, and MCP setup.
2. **[Core Concepts](concepts/architecture.md)**: Deep dive into the architecture, graph model schemas, database backends, and parser designs.
3. **[User Guides](guides/indexing.md)**: Explain diffs, draw repository maps, and learn indexing strategies, workspaces contexts, bundles distribution, custom visualizers, and database schema mappings.
4. **[Reference Manual](reference/cli.md)**: CLI commands, [HTTP API](reference/api.md), MCP tool schemas, and configuration variables.
5. **[Community Portal](contributing.md)**: Guidelines for contributing code, extending languages support, and the project roadmap.

## Project links

[Website and playground](https://cgc.codes/) · [GitHub](https://github.com/CodeGraphContext/CodeGraphContext) · [MCP cookbook](cookbook.md) · [PyPI](https://pypi.org/project/codegraphcontext/)
