# Installing CodeDiffReview

CodeDiffReview is packaged as a standard Python utility. The CLI and server components are installed using Python package managers, straight from the fork's GitHub repository.

!!! note "Install from GitHub, not PyPI"
    The `codegraphcontext` package on PyPI is the upstream CodeGraphContext project. It does not include the `cdr` command, `cdr explain-diff` or `cdr map`. Install from `git+https://github.com/pearsonkyle/CodeDiffReview` as shown below.

---

## 1. CLI Installation

### Method A: Execution via `uvx` (Recommended)
If you use [uv](https://github.com/astral-sh/uv), you can run the CLI on demand without installing it globally:

```bash
uvx --from git+https://github.com/pearsonkyle/CodeDiffReview cdr --help
```

### Method B: Isolated Global Installation via `pipx`
To install the CLI in an isolated Python environment and make it globally available:

```bash
pipx install git+https://github.com/pearsonkyle/CodeDiffReview
```

### Method C: Standard Package Installation via `pip`
To install it in your active Python or virtual environment:

```bash
pip install git+https://github.com/pearsonkyle/CodeDiffReview
```

All three methods install the `cdr` command. The older `cgc` and `codegraphcontext` commands are installed too, as aliases, so existing scripts and MCP client configs keep working.

---

## 2. Database Driver Setup

A standard installation resolves the drivers permitted by its Python and platform dependency markers. Avoid independently upgrading native drivers past the declared bounds; [pyproject.toml](https://github.com/pearsonkyle/CodeDiffReview/blob/main/pyproject.toml) is authoritative.

On Windows and on Python 3.10/3.11, CGC includes and selects Relate by default. On Linux/macOS with Python 3.12+, CGC tries available FalkorDB Lite first. If Lite is unavailable there, it considers available KuzuDB and LadybugDB engines before configured graph servers. Kuzu is excluded from CGC installs on macOS/Windows with Python 3.14+, where Ladybug provides an embedded alternative. Saved choices and existing contexts are preserved. See [Database Backends](../concepts/backends.md) and run `cdr doctor` to verify the actual engine.

| Platform | Python 3.10 / 3.11 | Python 3.12+ |
| --- | --- | --- |
| Windows | Relate | Relate |
| Linux | Relate | FalkorDB Lite |
| macOS | Relate | FalkorDB Lite |

Native parser grammars can require a first-use download. Prepare them before an offline demo using the [grammar cache guidance](../reference/mcp-operating-notes.md#first-use-grammars-and-offline-work).

---

## 3. Configuring the Default Backend

Relate is included on Windows and Python 3.10/3.11. To use it on Linux/macOS with Python 3.12+, install `pip install 'codegraphcontext[relate]'`.
See the [Relate guide](../guides/relate.md) for persistent stores and process ownership.

Set your preferred default database backend in the global configuration:

```bash
cdr config db falkordb         # FalkorDB Lite (Unix default on Python 3.12+)
cdr config db kuzudb          # KuzuDB (where a compatible driver is available)
cdr config db ladybugdb       # LadybugDB
cdr config db relate          # Relate (Windows and Python 3.10/3.11 default)
cdr config db falkordb-remote # Remote FalkorDB server
cdr config db neo4j           # Neo4j
cdr config db nornic          # Nornic (Neo4j-compatible)
```

For server databases (FalkorDB Remote, Neo4j, Nornic), refer to the database connection properties in the [Configuration Reference](../reference/config.md).

---

## 4. Validating the Installation

Verify that the CLI and its database bindings are correctly loaded using the diagnostics tool:

```bash
# Verify the installed CLI version
cdr version

# Run the system diagnostics check
cdr doctor
```

The `doctor` command executes self-tests on the configuration, tests database drivers, and confirms directory permissions.

---

## 5. Next Steps

Once the CLI is verified, continue to index your project workspace.

**[Proceed to Quickstart →](quickstart.md)**
