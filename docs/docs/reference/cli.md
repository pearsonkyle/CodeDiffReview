# CLI Command Reference

The `cdr` command-line interface is the entry point for indexing code, running graph queries, managing contexts, and administering database backends.

Run `cdr --help` or `cdr help` for the live command tree on your installed version.

The older `cgc` and `codegraphcontext` commands are installed as aliases of `cdr`, so every command below also works under those names.

---

## Global Options

These flags apply to most subcommands:

| Option | Shorthand | Description |
| :--- | :--- | :--- |
| `--database` | `--db`, `-db` | Override the active backend for this invocation (`neo4j`, `falkordb`, `falkordb-remote`, `kuzudb`, `nornic`, `ladybugdb`). |
| `--db-path` | | Override the on-disk storage directory for embedded engines. |
| `--context` | `-c` | Target a named context workspace. |
| `--visual` | `--viz`, `-V` | Open results in the interactive graph visualization UI. |
| `--version` | `-v` | Print package version and exit. |
| `--help` | `-h` | Show help and exit. |

Use `cdr version` (or `cdr --version`) to print your installed package version. This may differ from the documentation source version shown in the header.

---

## Core Index & Lifecycle

The `clean`, `delete`, and `rm` commands are disabled by default because they remove data. Before using them, enable `ALLOW_DB_DELETION` as described in [Destructive Operation Safety](config.md#destructive-operation-safety).

Run `cdr delete` (or `cdr rm`) in an interactive terminal to search the indexed repository names and paths, select one, and confirm its deletion. Escape, Ctrl-C, or EOF cancels without deleting. Selection uses the stored graph path, so moved or missing repositories can still be removed. Scripts must supply an explicit path or `--all`; `--yes` without a path does not select a target. Existing explicit-path and `--all` confirmations are unchanged.

| Command | Usage | Notes |
| :--- | :--- | :--- |
| **`index`** | `cdr index [PATH] [--force] [--summarize]` | Shortcut: `cdr i`. Incremental by default; `--force` rebuilds from scratch; `--summarize` displays a summary after indexing. |
| **`clean`** | `cdr clean` | Purges orphaned nodes and dangling relationships. |
| **`stats`** | `cdr stats` | Repository and node counts for the active context. |
| **`delete`** | `cdr delete [repo_path]` | Shortcut: `cdr rm`. Removes one indexed repository; omit the path in a terminal to select by name and full indexed path. |
| **`list`** | `cdr list` | Shortcut: `cdr ls`. Lists indexed repositories. |
| **`add-package`** | `cdr add-package <name> <language>` | Indexes an installed third-party package as a dependency graph. |

#### Index summary

A full index (`cdr index`, `cdr update`, `cdr add-package`) ends with the **CGC Index Execution
Summary** (files, function / class nodes, CALLS edges, **Index seconds (total)**) followed by an
**Index phase timings** table: one row per phase that ran, in pipeline order, with its seconds and
share of the total — `discover`, `pre_scan`, `parse` (concurrent wall time), `write_nodes`,
`write_imports`, `inheritance`, `type_links`, `decorated_by`, `calls_resolve`, `calls_write`,
`framework_links` and the opt-in resolution passes when enabled (`embeddings`,
`inherit_reresolve`); a SCIP run reports `scip_index`, `supplement` and `scip_calls`
instead of `parse`. Phases are exclusive: `write_imports` is not part of `write_nodes`, and the rows
never add up to more than the total (the remainder is untimed bookkeeping between phases).

The former "Serialization seconds" row is gone: it measured everything after parsing (writes,
inheritance, CALLS, framework passes), not serialization. The summary dict keeps that
window as `post_parse_seconds`; `serialization_seconds` is a deprecated alias of it, to be removed
in a later release.

---

## Search (`find`)

```bash
cdr find <subcommand> [args] [options]
```

| Subcommand | Description |
| :--- | :--- |
| `find name <symbol>` | Search by symbol name. Options: `--type function\|class\|file\|module`, `--fuzzy` / `--no-fuzzy`. |
| `find pattern <regex>` | Regex search across indexed source. |
| `find type <node_type>` | List nodes of a given label (e.g. `Function`, `Class`). |
| `find content <text>` | Full-text / substring search in source and docstrings. Neo4j uses Lucene; embedded backends use portable substring matching. |
| `find decorator <name>` | Functions with a given decorator. |
| `find argument <name-or-type>` | Functions declaring a parameter with the given name or type. |
| `find variable <name>` | Variable references and assignments. |

---

## Analysis (`analyze`)

```bash
cdr analyze <subcommand> [args] [options]
```

| Subcommand | Description |
| :--- | :--- |
| `analyze callers <function>` | Direct callers of a function. |
| `analyze calls <function>` | Direct callees of a function. |
| `analyze chain <source> <target>` | Call paths between two symbols; depth and result limits apply. |
| `analyze deps <module>` | Module import dependencies. |
| `analyze tree <class>` | Class inheritance tree. |
| `analyze complexity <function>` | Cyclomatic complexity for one function. |
| `analyze dead-code` | Functions without indexed callers, as candidates for review (with optional filters). |
| `analyze overrides <function>` | Implementations of a function across classes. |
| `analyze variable <name>` | Variable scope and modification sites. |
| `analyze kotlin-call-audit` | Kotlin-specific call resolution audit. |

---

## Querying & Reports

#### `query`
Execute a read-only Cypher query.

```bash
cdr query "MATCH (f:Function) RETURN f.name LIMIT 10"
cdr query "MATCH (n)-[r]->(m) RETURN n,r,m LIMIT 50" --visual
```

`cdr cypher` still works as a hidden alias but prints a deprecation warning—prefer `cdr query`.

#### `report`
Generate `CGC_REPORT.md` with god-node, complexity, and coupling metrics.

```bash
cdr report [--java]
```

#### `visualize`
Launch the React force-directed graph UI (shortcut: `cdr v`).

```bash
cdr visualize [--repo <path>] [--port 8000]
```

---

## Change Review & Maps

#### `explain-diff`
Explain a diff, commit or merge request using the code graph. It maps each changed line to its function or class, classifies the change (added, removed, renamed, signature, body), lists callers outside the diff, splits unrelated changes apart and suggests a reading order. No LLM is involved.

```bash
cdr explain-diff                                   # uncommitted work
cdr explain-diff main..HEAD -f markdown > review.md
cdr explain-diff HEAD -f html -o review.html
```

| Option | Shorthand | Description |
| :--- | :--- | :--- |
| `[revspec]` | | A commit (reviewed against its first parent) or a range such as `main..HEAD`. Omit for uncommitted work. |
| `--repo` | `-r` | Repository path. Defaults to the current directory. |
| `--format` | `-f` | `text` (default), `markdown`, `json` or `html`. |
| `--output` | `-o` | Write to a file instead of stdout. The `html` format writes `cdr-diff.html` when no path is given. |
| `--depth` | `-d` | Caller levels to walk, 1 to 5. Default 2. |
| `--no-graph` | | Skip the graph: symbols only, no callers. Works on an unindexed repository. |
| `--context` | `-c` | Named context to use. |

See [Explaining a Diff](../guides/diff-review.md).

#### `map`
Write one self-contained HTML file with an architecture map and a complexity map of an indexed repository. It needs no network access to view and works with a mouse or touch.

```bash
cdr map --open
cdr map -r ~/src/project -o project-map.html
cdr map --all
```

| Option | Shorthand | Description |
| :--- | :--- | :--- |
| `--repo` | `-r` | Repository path. Defaults to the current directory. |
| `--output` | `-o` | HTML file to write. Default `cdr-map.html`. |
| `--open` | | Open the map in a browser. |
| `--all` | | Also draw test fixtures, vendored, generated, example and build files. By default only shipped code is drawn. |
| `--context` | `-c` | Named context to use. |

See [Repository Maps](../guides/repo-maps.md).

---

## Context Workspaces (`context`)

Manage isolation modes and named workspaces. See [Configuration Contexts](../guides/contexts.md).

```bash
cdr context list
cdr context mode <global|per-repo|named>
cdr context create <name> [--database kuzudb] [--db-path /path]
cdr context delete <name>
cdr context default <name>
```

---

## Configuration (`config`)

```bash
cdr config show
cdr config set <KEY> <VALUE>
cdr config db <backend>
cdr config reset
```

Valid backends: `kuzudb`, `ladybugdb`, `falkordb`, `falkordb-remote`, `neo4j`, `nornic`. See [Configuration Reference](config.md).

---

## MCP & Neo4j Setup

```bash
cdr mcp setup          # Interactive IDE wizard (shortcut: cdr m)
cdr mcp start          # Start stdio MCP server
cdr mcp tools          # List registered MCP tools

cdr neo4j setup        # Neo4j connection wizard (shortcut: cdr n)
```

---

## Portable Bundles (`bundle`)

```bash
cdr bundle export <output.cgc> [--repo PATH] [--no-stats] [--context NAME]
cdr bundle import <file.cgc> [--clear] [--yes|-y] [--context NAME]
cdr bundle load <name> [--clear] [--yes|-y]

# Shortcuts
cdr export my-project.cgc --repo /path/to/project
cdr load numpy
```

Use `--yes` / `-y` with `--clear` to skip the destructive-import confirmation (required in CI/non-interactive shells).

#### `registry`
Browse and download pre-indexed bundles.

```bash
cdr registry list [--verbose] [--unique]
cdr registry search <query>
cdr registry download <name> [--output DIR] [--load]
cdr registry request <github_url>
```

---

## Real-Time Watchers

```bash
cdr watch [PATH]          # Shortcut: cdr w
# Press Ctrl+C in this terminal to stop.
```

`cdr watch` runs in the foreground. `cdr unwatch` and `cdr watching` cannot reach another process's watcher and currently exit with an unsupported-operation error. For MCP-owned watchers, use `unwatch_directory` and `list_watched_paths` on the same running server.

With `--sync-on-start`, watchers reconcile the graph with the filesystem (add missing files, remove deleted paths) before monitoring changes. This is off by default.

---

## Git Hooks (`hook`)

Keep the graph in sync on commit:

```bash
cdr hook install [PATH] [--force]
cdr hook uninstall [PATH]
cdr hook status [PATH]
```

---

## HTTP API Gateway (`api`)

```bash
cdr api start [--host 0.0.0.0] [--port 8000] [--reload]
```

Exposes REST endpoints under `/api/v1` and a liveness probe at `GET /health`. See [HTTP API Reference](api.md).

---

## External Datasources (`datasource`)

```bash
cdr datasource mysql
cdr datasource cassandra
cdr datasource redis
```

---

## SCIP Setup

```bash
cdr setup-scip
```

Installs or verifies external SCIP indexers when `SCIP_INDEXER=true`. C/C++ require `compile_commands.json`; see the README SCIP section.

---

## System Diagnostics

```bash
cdr doctor
```

Checks configuration, database connectivity, Tree-sitter parsers, dependencies, and file permissions.

---

## Command Shortcuts

| Shortcut | Full command |
| :--- | :--- |
| `cdr i` | `cdr index` |
| `cdr ls` | `cdr list` |
| `cdr rm` | `cdr delete` |
| `cdr v` | `cdr visualize` |
| `cdr w` | `cdr watch` |
| `cdr m` | `cdr mcp` |
| `cdr n` | `cdr neo4j` |
| `cdr export` | `cdr bundle export` |
| `cdr load` | `cdr bundle load` |
