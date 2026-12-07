# Quickstart Guide

This guide describes how to index a local repository and run your first code structure analysis queries.

With no configured backend, Windows and Python 3.10/3.11 use Relate; Linux/macOS
with Python 3.12+ use FalkorDB Lite. Saved backend choices and existing contexts
keep their engine. See the [installation matrix](installation.md#2-database-driver-setup)
or [Relate setup](../guides/relate.md) before choosing a different backend.

---

## 1. Index the Repository

Navigate to the root directory of the codebase you want to index. Run the `index` command to scan the codebase and populate the code graph.

```bash
cd /path/to/your/repository
cdr index
```

An already-indexed repository can be skipped when its discovered file count is satisfied. Use `cdr update .` to rebuild it after changes, or keep a watcher running. `cdr index . --force` explicitly deletes and rebuilds the repository index.

CGC scans your files, respects your `.gitignore` and `.cgcignore` configurations, runs Tree-sitter parsers to extract code elements, and links relationships.

---

## 2. Inspect Ingestion Statistics

Verify the indexed code structure by viewing database statistics:

```bash
cdr stats
```

The command returns metrics showing:

- Total number of files parsed
- Count of code nodes (functions, classes, modules)
- Count of resolved relationships (Containment, Invocations, Imports, Variables)

---

## 3. Query Symbol Relationships

Query the ingested graph relationships from the terminal. For example, to identify all callers of a function named `handle_request`:

```bash
cdr analyze callers handle_request
```

To see what other functions `handle_request` calls:

```bash
cdr analyze calls handle_request
```

To find a call chain/path between two functions (e.g., from `main` to `save_record`):

```bash
cdr analyze chain main save_record
```

---

## 4. Enable Real-Time Watchers

To keep your code graph updated as you write code, start a directory watcher in the foreground. The watcher monitors file writes and incrementally updates the graph database.

```bash
cdr watch
```

Press **Ctrl+C in the terminal running `cdr watch`** to stop it. The separate `cdr unwatch` and `cdr watching` CLI commands are unsupported. For watchers owned by a running MCP server, use its `unwatch_directory` and `list_watched_paths` tools.

---

## 5. Explain a Diff

Once the repository is indexed, ask what a change does and who it affects. With no argument, `cdr explain-diff` reads your uncommitted work:

```bash
cdr explain-diff                              # uncommitted work
cdr explain-diff main..HEAD -f markdown > review.md
cdr explain-diff HEAD -f html -o review.html  # offline report you can open on any screen
```

See [Explaining a Diff](../guides/diff-review.md) for the report format and options.

---

## 6. Draw a Repository Map

Write a self-contained architecture and complexity map of the indexed repository:

```bash
cdr map --open
```

By default the map shows shipped code only. Add `--all` to include tests, fixtures, vendored, generated and example files. See [Repository Maps](../guides/repo-maps.md).

---

## Next Steps

- **[MCP Server Setup](mcp-setup.md)**: Connect `cdr` to your AI assistant.
- **[Indexing Guide](../guides/indexing.md)**: Learn about ignore files and deep scans.
- **[Explaining a Diff](../guides/diff-review.md)**: Review changes and merge requests with the code graph.
- **[Repository Maps](../guides/repo-maps.md)**: Architecture and complexity maps for desktop and mobile.
- **[CLI Reference](../reference/cli.md)**: Full command reference manual.
