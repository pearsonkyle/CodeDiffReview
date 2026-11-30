# Complete CLI Command Reference

**All CodeDiffReview (`cdr`) CLI Commands - Comprehensive List**

The older `cgc` and `codegraphcontext` commands are aliases of `cdr`.

---

## 📋 **Table of Contents**

1. [Project Management](#1-project-management)
2. [Watching & Monitoring](#2-watching--monitoring)
3. [Code Analysis](#3-code-analysis)
4. [Discovery & Search](#4-discovery--search)
5. [Configuration & Setup](#5-configuration--setup)
6. [Bundle Management](#6-bundle-management)
7. [Bundle Registry](#7-bundle-registry)
8. [Utilities & Runtime](#8-utilities--runtime)
9. [Global Options](#global-options)
10. [Shortcuts](#shortcuts)

---

## 1. Project Management

| Command | Arguments | Description |
|---------|-----------|-------------|
| `cdr index` | `[path]` `--force` `--summarize` | Index a repository. Default: current directory. Use `--force` to re-index and `--summarize` to display a summary afterward. *(Alias: `cdr i`)* |
| `cdr list` | None | List all indexed repositories. *(Alias: `cdr ls`)* |
| `cdr delete` | `[path]` `--all` | Delete a repository from the graph. Use `--all` to wipe everything. *(Alias: `cdr rm`)* |
| `cdr stats` | `[path]` | Show indexing statistics for DB or specific repo. |
| `cdr clean` | None | Remove orphaned nodes and clean up the database. |
| `cdr add-package` | `<name> <lang>` | Manually add an external package node. |

`cdr index` / `cdr update` / `cdr add-package` end with an execution summary — counts and
**Index seconds (total)** — and an **Index phase timings** table (seconds and % of total per phase
that ran: discover, pre_scan, parse, write_nodes, write_imports, inheritance, type_links,
decorated_by, calls_resolve, calls_write, framework_links, …; SCIP: scip_index, supplement,
scip_calls). The old "Serialization seconds" row (everything after parsing) is replaced; the summary
dict keeps it as `post_parse_seconds` with `serialization_seconds` as a deprecated alias.

---

## 2. Watching & Monitoring

| Command | Arguments | Description |
|---------|-----------|-------------|
| `cdr watch` | `[path]` | Watch directory for changes and auto-reindex. *(Alias: `cdr w`)* |
| `cdr unwatch` | `<path>` | Stop watching a directory. |
| `cdr watching` | None | List all watched directories. |

---

## 3. Code Analysis

| Command | Arguments | Description |
|---------|-----------|-------------|
| `cdr analyze calls` | `<func>` `--file` | Show outgoing calls: what does this function call? |
| `cdr analyze callers` | `<func>` `--file` | Show incoming calls: who calls this function? |
| `cdr analyze chain` | `<start> <end>` `--depth` | Find call path between two functions. Default depth: 5. |
| `cdr analyze deps` | `<module>` `--no-external` | Inspect dependencies (imports/importers) for a module. |
| `cdr analyze tree` | `<class>` `--file` | Visualize class inheritance hierarchy. |
| `cdr analyze complexity` | `[path]` `--threshold` `--limit` | List functions with high cyclomatic complexity. Default threshold: 10. |
| `cdr analyze dead-code` | `--exclude` | Find potentially unused functions (0 callers). |
| `cdr analyze overrides` | `<function>` | Show implementations of a function across classes. |
| `cdr analyze variable` | `<var_name>` `--file` | Analyze variable usage and assignments. |
| `cdr explain-diff` | `[revspec]` `--format` `--output` `--depth` `--no-graph` | Explain a diff, commit or range (e.g. `main..HEAD`) with changed symbols, breaking signatures and callers. Formats: text, markdown, json, html. |
| `cdr map` | `--repo` `--output` `--open` `--all` | Write an offline architecture and complexity map (`cdr-map.html`). `--all` includes tests, vendored and generated files. |

---

## 4. Discovery & Search

| Command | Arguments | Description |
|---------|-----------|-------------|
| `cdr find name` | `<name>` `--type` `--fuzzy/--no-fuzzy` | Find code elements by name. Fuzzy matching is on by default (configurable via `FUZZY_SEARCH`). |
| `cdr find pattern` | `<pattern>` `--case-sensitive` | Find elements using fuzzy substring matching. |
| `cdr find type` | `<type>` `--limit` | List all nodes of a specific type (function, class, module). |
| `cdr find variable` | `<name>` | Find variables by name across the codebase. |
| `cdr find content` | `<text>` | Search for text content within code (docstrings, comments). |
| `cdr find decorator` | `<name>` | Find all functions/classes with a specific decorator. |
| `cdr find argument` | `<name-or-type>` | Find all functions that have a specific argument name or type. |

---

## 5. Configuration & Setup

| Command | Arguments | Description |
|---------|-----------|-------------|
| `cdr mcp setup` | None | Configure IDE/MCP Client. Creates `mcp.json`. *(Alias: `cdr m`)* |
| `cdr mcp start` | None | Start the MCP Server (used by IDEs). |
| `cdr mcp tools` | None | List all available MCP tools. |
| `cdr neo4j setup` | None | Configure Neo4j database connection. *(Alias: `cdr n`)* |
| `cdr config show` | None | Display current configuration values. |
| `cdr config set` | `<key> <value>` | Set a configuration value. |
| `cdr config reset` | None | Reset configuration to defaults. |
| `cdr config db` | `<backend>` | Quick switch between `kuzudb`, `ladybugdb`, `falkordb`, or `neo4j`. |

---

## 6. Bundle Management

| Command | Arguments | Description |
|---------|-----------|-------------|
| `cdr bundle export` | `<output.cgc>` `--repo` `--no-stats` | Export graph to portable .cgc bundle. *(Alias: `cdr export`)* |
| `cdr bundle import` | `<bundle.cgc>` `--clear` | Import a .cgc bundle into database. |
| `cdr bundle load` | `<name>` `--clear` | Load bundle (downloads from registry if needed). *(Alias: `cdr load`)* |

---

## 7. Bundle Registry

| Command | Arguments | Description |
|---------|-----------|-------------|
| `cdr registry list` | `--verbose` `-v` `--unique` `-u` | List all available bundles in the registry. Use `--unique` to show only most recent version per package. |
| `cdr registry search` | `<query>` | Search for bundles by name/repo/description. |
| `cdr registry download` | `<name>` `--output` `-o` `--load` `-l` | Download bundle from registry. |
| `cdr registry request` | `<github-url>` `--wait` | Request on-demand bundle generation. |

---

## 8. Utilities & Runtime

| Command | Arguments | Description |
|---------|-----------|-------------|
| `cdr doctor` | None | Run system diagnostics (DB, dependencies, permissions). |
| `cdr visualize` | `--repo` `--host` `--port` `--context` | Launch the local interactive graph UI server. *(Alias: `cdr v`)* |
| `cdr query` | `<query>` | Execute raw Cypher query against DB. |
| `cdr help` | None | Show main help message with all commands. |
| `cdr version` | None | Show application version. |
| `cdr start` | None | **Deprecated**. Use `cdr mcp start` instead. |

---

## Global Options

These work with any command:

| Option | Short | Description |
|--------|-------|-------------|
| `--database` | `-db` | Override database backend (`kuzudb`, `ladybugdb`, `falkordb`, or `neo4j`). |
| `--visual` / `--viz` | `-V` | Show results as interactive graph visualization. |
| `--help` | `-h` | Show help for any command. |
| `--version` | `-v` | Show version (root level only). |

---

## Shortcuts

Quick aliases for common commands:

| Shortcut | Full Command | Description |
|----------|--------------|-------------|
| `cdr m` | `cdr mcp setup` | MCP client setup |
| `cdr n` | `cdr neo4j setup` | Neo4j database setup |
| `cdr i` | `cdr index` | Index repository |
| `cdr ls` | `cdr list` | List repositories |
| `cdr rm` | `cdr delete` | Delete repository |
| `cdr v` | `cdr visualize` | Visualize graph |
| `cdr w` | `cdr watch` | Watch directory |
| `cdr export` | `cdr bundle export` | Export bundle |
| `cdr load` | `cdr bundle load` | Load bundle |

---

## Quick Examples

### Basic Workflow
```bash
cdr index .                          # Index current directory
cdr list                             # List indexed repos
cdr find name MyFunction             # Find a function
cdr analyze callers MyFunction       # See who calls it
```

### Bundle Workflow
```bash
cdr bundle export my-project.cgc --repo .  # Export graph
cdr registry list                          # Browse bundles
cdr load flask                             # Download & load
cdr registry search web                    # Search bundles
```

### Advanced Analysis
```bash
cdr analyze complexity --threshold 15      # Find complex code
cdr analyze chain start end --depth 10     # Find call path
cdr analyze tree MyClass --visual          # Visualize in browser
```

### Configuration
```bash
cdr config show                      # View config
cdr config set DEFAULT_DATABASE neo4j  # Switch to Neo4j
cdr config db falkordb               # Quick switch to FalkorDB
cdr doctor                           # Check system health
```

---

## Command Count Summary

**Total Commands: 57**

- Project Management: 6 commands
- Watching & Monitoring: 3 commands
- Code Analysis: 11 commands (adds `explain-diff` and `map`)
- Discovery & Search: 7 commands (added 4 new)
- Configuration & Setup: 8 commands
- Bundle Management: 3 commands
- Bundle Registry: 4 commands
- Utilities & Runtime: 6 commands
- Global Options: 4 options
- Shortcuts: 9 aliases

---

**All commands documented!** ✅

**Newly Added Commands:**
- `cdr analyze overrides` - Show method overrides
- `cdr analyze variable` - Analyze variable usage
- `cdr find variable` - Find variables by name
- `cdr find content` - Search text in code
- `cdr find decorator` - Find by decorator
- `cdr find argument` - Find by argument name or type
- Hidden: `cdr cypher` (deprecated, use `cdr query`)
