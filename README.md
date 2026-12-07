# 🔍 CodeDiffReview

**CodeDiffReview is a fork of [CodeGraphContext](https://github.com/CodeGraphContext/CodeGraphContext) (MIT) that adds graph-backed diff review and repository maps:** [`cdr explain-diff`](#-explain-a-diff-or-merge-request) and [`cdr map`](#️-map-the-repository). The command, the Python package and everything below are CodeGraphContext's, so its docs and links still apply.

---

# 🏗️ CodeGraphContext (CGC)

**Turn code repositories into a queryable graph for AI agents.**

🌐 **Languages:**
- 🇬🇧 [English](README.md)
- 🇨🇳 [中文](docs/translations/README.zh-CN.md)
- 🇰🇷 [한국어](docs/translations/README.kor.md)
- 🇺🇦 [Українська](docs/translations/README.uk.md)
- 🇷🇺 [Русский](docs/translations/README.ru-RU.md)
- 🇯🇵 [日本語](docs/translations/README.ja.md)
- 🇮🇳 [தமிழ்](docs/translations/README.ta.md)
- 🇮🇳 [हिन्दी](docs/translations/README.hi.md)
- 🇪🇸 [Español (parcial)](./docs/translations/README.es.md)

🌍 **Help translate CodeGraphContext to your language by raising an issue & PR on [GitHub Issues](https://github.com/CodeGraphContext/CodeGraphContext/issues)!**

<p align="center">
  <br>
  <b>Bridge the gap between deep code graphs and AI context.</b>
  <br><br>
  <a href="https://pypi.org/project/codegraphcontext/">
    <img src="https://img.shields.io/pypi/v/codegraphcontext?style=flat-square&logo=pypi" alt="PyPI Version">
  </a>
  <a href="https://pypi.org/project/codegraphcontext/">
    <img src="https://img.shields.io/pypi/dm/codegraphcontext?style=flat-square" alt="PyPI Downloads">
  </a>
  <a href="LICENSE">
    <img src="https://img.shields.io/github/license/CodeGraphContext/CodeGraphContext?style=flat-square" alt="License">
  </a>
  <img src="https://img.shields.io/badge/MCP-Compatible-green?style=flat-square" alt="MCP Compatible">
  <a href="https://discord.com/invite/dR4QY32uYQ">
    <img src="https://img.shields.io/discord/1421769154507309150?label=Discord&logo=discord&logoColor=white&style=flat-square">
  </a>
  <br><br>
  <a href="https://github.com/CodeGraphContext/CodeGraphContext">
    <img src="https://img.shields.io/github/stars/CodeGraphContext/CodeGraphContext?style=flat-square&logo=github" alt="Stars">
  </a>
  <a href="https://github.com/CodeGraphContext/CodeGraphContext/network/members">
    <img src="https://img.shields.io/github/forks/CodeGraphContext/CodeGraphContext?style=flat-square&logo=github" alt="Forks">
  </a>
  <a href="https://github.com/CodeGraphContext/CodeGraphContext/issues">
    <img src="https://img.shields.io/github/issues-raw/CodeGraphContext/CodeGraphContext?style=flat-square&logo=github" alt="Issues">
  </a>
  <a href="https://github.com/CodeGraphContext/CodeGraphContext/pulls">
    <img src="https://img.shields.io/github/issues-pr/CodeGraphContext/CodeGraphContext?style=flat-square&logo=github" alt="PRs">
  </a>
  <a href="https://github.com/CodeGraphContext/CodeGraphContext/graphs/contributors">
    <img src="https://img.shields.io/github/contributors/CodeGraphContext/CodeGraphContext?style=flat-square&logo=github" alt="Contributors">
  </a>
<br><br>
  <a href="https://github.com/CodeGraphContext/CodeGraphContext/actions/workflows/test.yml">
    <img src="https://github.com/CodeGraphContext/CodeGraphContext/actions/workflows/test.yml/badge.svg" alt="Tests">
  </a>
  <a href="https://github.com/CodeGraphContext/CodeGraphContext/actions/workflows/e2e-tests.yml">
    <img src="https://github.com/CodeGraphContext/CodeGraphContext/actions/workflows/e2e-tests.yml/badge.svg" alt="E2E Tests">
  </a>
  <a href="https://cgc.codes/">
    <img src="https://img.shields.io/badge/website-up-brightgreen?style=flat-square" alt="Website">
  </a>
  <a href="https://codegraphcontext.github.io/">
    <img src="https://img.shields.io/badge/docs-GitHub%20Pages-blue?style=flat-square" alt="Docs">
  </a>
  <a href="https://youtu.be/KYYSdxhg1xU">
    <img src="https://img.shields.io/badge/YouTube-Watch%20Demo-red?style=flat-square&logo=youtube" alt="YouTube Demo">
  </a>
</p>


CodeGraphContext indexes source code into a property graph of files, symbols, calls, imports, and inheritance. Query it from the **CLI**, connect an AI assistant through **MCP**, or use the **HTTP gateway** and interactive graph viewer.

[Website & playground](https://cgc.codes/) · [Documentation](https://codegraphcontext.github.io/) · [CLI reference](docs/docs/reference/cli.md) · [MCP tool schemas](https://codegraphcontext.github.io/reference/mcp-catalog/) · [Troubleshooting](docs/docs/reference/troubleshooting.md)

## Quick navigation

- [Quick start](#quick-start)
- [Connect an AI assistant](#connect-an-ai-assistant)
- [Features and workflows](#features-and-workflows)
- [Explain a diff or merge request](#-explain-a-diff-or-merge-request)
- [Map the repository](#️-map-the-repository)
- [Supported languages and formats](#supported-languages-and-formats)
- [Database options](#database-options)
- [SCIP indexing](#scip-indexing-optional)
- [Portable bundles](#portable-bundles)
- [Visualization and HTTP API](#visualization-and-http-api)
- [Docker](#docker)
- [Development and contributing](#development-and-contributing)

## Quick start

Use **Python 3.10+**. Install in an active virtual environment:

```bash
pip install git+https://github.com/pearsonkyle/CodeDiffReview
cdr version
cdr doctor

cd /path/to/your/project
cdr index .
cdr list
cdr stats
cdr find name main
cdr analyze callers main
```

Replace `main` with a symbol in your project. `cdr`, `cgc` and `codegraphcontext` are equivalent entry points. The `codegraphcontext` package on PyPI is the upstream project and does not include `cdr explain-diff` or `cdr map`, so install from this repository. For an isolated CLI installation use `pipx install git+https://github.com/pearsonkyle/CodeDiffReview`; the MCP server launches with `cdr mcp start`. See the [installation guide](docs/docs/getting-started/installation.md).

A standard install includes and selects **Relate** on Windows and on Python 3.10/3.11. Linux/macOS with Python 3.12+ default to usable **FalkorDB Lite**, with available KuzuDB, LadybugDB, or configured servers as fallbacks. Saved backend selections and existing contexts keep their engine. Run `cdr doctor` to check your environment; see the [default matrix](#database-options) and [selection rules](docs/docs/concepts/backends.md#selection-and-fallback-order).

If your shell cannot find `cdr`, check the active environment and its scripts directory (`command -v cdr` on Linux/macOS, `where cdr` in Windows Command Prompt). IDEs may need the executable's absolute path.

## Connect an AI assistant

Run the interactive client setup:

```bash
cdr mcp setup
```

The client normally starts the stdio server itself. Its launch command is:

```bash
cdr mcp start
```

For clients using an `mcpServers` configuration (such as Cursor or Claude Desktop), merge this entry into the client's existing configuration:

```json
{
  "mcpServers": {
    "CodeGraphContext": {
      "command": "cdr",
      "args": ["mcp", "start"]
    }
  }
}
```

Use an absolute `command` path if the client cannot find your installation. VS Code and other clients can use different configuration schemas; follow the [MCP setup guide](docs/docs/getting-started/mcp-setup.md) for the correct destination. Database credentials are needed only for the selected server backend.

Try these requests in the connected assistant:

- “Index `/absolute/path/to/project`, wait for the indexing job to finish, and show the repository statistics.”
- “Find `process_payment` and show its direct callers in this repository.”
- “Trace the call chain from `main` to `save_record`.”
- “Watch this repository for changes.”

An indexing job ID acknowledges work; poll `check_job_status` before querying the completed graph. Watchers and jobs belong to their running server. See [MCP workflows](docs/docs/reference/mcp.md) and the [generated input schemas](https://codegraphcontext.github.io/reference/mcp-catalog/).

## Features and workflows

| Task | Example |
| --- | --- |
| Index or refresh source | `cdr index .`, `cdr update .` |
| Search symbols and source | `cdr find name MyClass`, `cdr find content payment` |
| Trace calls | `cdr analyze callers my_function`, `cdr analyze calls my_function` |
| Trace a call chain | `cdr analyze chain main save_record` |
| Inspect imports or inheritance | `cdr analyze deps my_module`, `cdr analyze tree BaseController` |
| Review complexity or unused-code candidates | `cdr analyze complexity --threshold 10`, `cdr analyze dead-code` |
| Keep an index current | `cdr watch . --sync-on-start` |
| Generate a scoped report | `cdr report --repo . --output CGC_REPORT.md` |
| Export a diagram | `cdr diagram . --format mermaid --output architecture.mmd` |
| Isolate workspaces | `cdr context create my-project`, `cdr index . --context my-project` |
| Ingest database schemas | `cdr datasource --help` |
| Explore architectural metrics | `cdr simulate --help` |

`cdr watch` runs in the foreground; press **Ctrl+C in its terminal** to stop it. Use `--poll` for Docker bind mounts or network filesystems when native events do not arrive. `cdr unwatch` and `cdr watching` cannot manage a separate CLI process; MCP clients use `unwatch_directory` and `list_watched_paths` on the owning server.

Tree-sitter extraction and reference resolution vary by language and construct. Dynamic calls can be unresolved, inferred links can be ambiguous, and “dead code” means a candidate without indexed callers. Confirm findings against source and tests. See [operating notes](docs/docs/reference/mcp-operating-notes.md).

### Ignoring files

CGC applies default exclusions, `.gitignore`, and `.cgcignore` rules. For example, place this in the repository root:

```gitignore
build/
dist/
node_modules/
.venv/
*.log
```

Context-level ignore files and configuration also affect scope. See the [indexing guide](docs/docs/guides/indexing.md).

## 🔍 Explain a diff or merge request
> `cdr explain-diff` reads a commit, a branch range or your uncommitted work and explains it with the graph: what changed at the symbol level, who calls it from outside the diff, what may break, and which order to read it in. No LLM is involved.

```bash
cdr explain-diff                         # uncommitted work
cdr explain-diff main..HEAD -f markdown  # paste into a PR or MR description
cdr explain-diff HEAD -f html -o review.html
```

![Scrolling through a diff explanation: five headline numbers, a treemap of every indexed file with the changed files lit amber and their callers violet, then who calls what changed, the reading order and the independent changes](images/cgc-explain-diff-demo.gif)

The blast radius up close. Every indexed file is a cell sized by lines; changed files are amber, files that call them are violet and files further up the call chain are shaded:

![A diff explanation: five headline numbers, then every indexed file as a treemap with the changed files lit amber and the files that call them marked violet](images/cgc-explain-diff.png)

Every changed symbol with callers outside the diff, so a reviewer sees what the change reaches before reading it:

![Changed symbols on the right, each joined to the functions outside the diff that call it](images/cgc-explain-diff-callers.png)

What it reports:

- **Symbol changes.** Each changed line is mapped to its function or class and classified as added, removed, renamed, signature changed or body changed. Signature changes are judged for callers: a removed, reordered or required new parameter is `breaking`; a new parameter with a default is `compatible`.
- **Callers outside the diff.** Production callers and test callers are listed separately, with a bounded walk further up the call chain (`--depth`).
- **Independent changes.** When nothing in the graph links two groups of changed files, the diff is reported as separate changes that could be reviewed or merged on their own.
- **Reading order.** Callees before callers, one group at a time.
- **What was not checked.** A part that could not run (no index, a file that failed to parse) says so instead of looking empty.
- **Review these files first, tests to run, and files left out.** For big merge requests each changed file gets a 0 to 10 review priority with its reasons, the tests to run are listed with why each one matters, and files that usually change together with the diff (from git history) but are missing from it are named.

The same explanation is available to AI assistants as the `explain_diff` MCP tool (JSON or Markdown).

## 🗺️ Map the repository
> `cdr map --open` writes one self-contained HTML file with two views of an indexed repository.

The **architecture map** groups files by directory and joins areas whose code calls each other. Click a file to light up every file that calls into it, zoom in to read the smaller areas, and drag to move around:

![Clicking core/database.py lights up the 13 files that call it, then the map zooms, pans, resets and switches to the complexity view](images/cgc-map-demo.gif)

The **complexity map** nests folders as discs, sizes files by lines and colours them by their most complex function, with the hardest functions and the busiest complex files listed beside it:

![Complexity map: nested discs per folder, files coloured from simple to very high cyclomatic complexity, with a side panel of the most complex functions and hotspots](images/cgc-map-complexity.png)

The map draws the code you ship. Test fixtures, vendored, generated, example and build folders are left out; `cdr map --all` draws them too.

Both pages work on phones and tablets. The maps zoom with a pinch or the + and − buttons, a tap names a file, the treemap switches to a portrait layout, and the caller diagram becomes a list:

<p align="center"><img src="images/cgc-phone-demo.gif" width="300" alt="On a phone: zooming the architecture map, tapping a file to see its callers, then scrolling a diff explanation with its portrait treemap and caller lists"></p>

Both pages work offline: no CDN, no external fonts, and repository names reach the page only as text. To refresh these screenshots and GIFs after changing the pages, see [scripts/visuals](scripts/visuals/README.md).


---

## Supported languages and formats

The Python indexing pipeline dispatches the following parsers:

| Language / format | Language / format | Language / format |
| --- | --- | --- |
| Python (including Jupyter notebooks) | JavaScript | TypeScript |
| TSX | Java | C |
| C++ | C# | Go |
| Rust | Ruby | PHP |
| Swift | Kotlin | Dart |
| Perl | Lua | Scala |
| Haskell | Elixir | Emacs Lisp (`elisp`) |
| HTML | CSS | Svelte |
| Vue | Solidity | HCL (Terraform / Terragrunt) |

Build metadata extraction also handles Maven `pom.xml` and Gradle build files. The website's browser parser has its own WASM grammar set and does not provide the full Python/SCIP indexing pipeline. See [language support and extension guidance](docs/docs/contributing_languages.md).

**HCL notes:** `.tf`, `.tfvars` and `.hcl` cover Terraform, OpenTofu and Terragrunt. HCL declares
rather than calls, so it contributes blocks, variables and cross-configuration imports but no
function calls. See [HCL coverage](docs/docs/contributing_languages.md#hcl-limitations-v1).

**Solidity notes:** `.sol` uses Tree-sitter via `tree-sitter-language-pack` (no SCIP). Supports Foundry remappings, modifier invocations, `using Lib for T`, and `emit` / custom-error `revert` as CALLS. See [Solidity coverage](docs/docs/contributing_languages.md#solidity-limitations-v1).

**Kotlin notes:** Annotations are recorded on functions and classes as `decorators`, retaining
their arguments (`@Preview(showBackground = true)`). This makes `find_dead_code`'s
`exclude_decorated_with` usable on Kotlin and Android codebases — for example excluding
`Composable`, `Preview`, `Test` and `Provides`. That filter matches on functions, so class-level
annotations do not affect it. Annotations on interfaces, objects, constructors, parameters and
properties are not yet recorded.

---

## Database options

Fresh installations and new global, named, or per-repository contexts use these defaults unless a backend is configured:

| Platform | Python 3.10 / 3.11 | Python 3.12+ |
| --- | --- | --- |
| Windows | **Relate** | **Relate** |
| Linux | **Relate** | **FalkorDB Lite** |
| macOS | **Relate** | **FalkorDB Lite** |

Relate is included in the standard install wherever it is the default. On Linux/macOS with Python 3.12+, install `pip install 'codegraphcontext[relate]'` to opt in. Existing contexts and explicit saved choices, including KuzuDB, are preserved; changing the default does not migrate an existing graph.

| Backend | Identifier | Deployment and availability |
| --- | --- | --- |
| Relate | `relate` | Native in-process Cypher graph; default on Windows and Python 3.10/3.11. Optional elsewhere through the `relate` extra. |
| FalkorDB Lite | `falkordb` | Local worker; typical default on Linux/macOS with Python 3.12+ and a usable `falkordblite` installation. |
| KuzuDB | `kuzudb` | Local native alternative or fallback where its driver is available. CGC excludes it on macOS/Windows with Python 3.14+. |
| LadybugDB | `ladybugdb` | Local native property graph; an explicit option or fallback when Kuzu is unavailable. |
| FalkorDB Remote | `falkordb-remote` | FalkorDB server selected with its host, port, authentication, and graph settings. |
| Neo4j | `neo4j` | Bolt server; configure an existing instance or run `cdr neo4j setup`. |
| Nornic DB | `nornic` | Neo4j-compatible Bolt server configured through `NORNIC_*` settings. |

Select a default with `cdr config db <identifier>`. Use root options before the command for a temporary override:

```bash
cdr --database relate --db-path ./code-graph index ./src
cdr --database relate --db-path ./code-graph analyze callers my_function
```

Engine storage formats differ; use [bundle migration](docs/docs/guides/migrate-between-backends.md) to move an indexed graph. Relate uses a persistent directory, permits one writer with concurrent read-only snapshots, and requires the graph to fit in memory. See the [Relate guide](docs/docs/guides/relate.md), [change-impact example](examples/relate_impact/README.md), and [reproducible database timing suite](benchmarks/databases/README.md). For KuzuDB/LadybugDB, `CGC_EMBEDDED_BUFFER_POOL_MB` defaults to `4096` MiB; `0` uses the library default. This controls the native buffer pool, not total process memory.

See [Database Backends](docs/docs/concepts/backends.md), [Configuration](docs/docs/reference/config.md), and [contexts](docs/docs/guides/contexts.md) for fallback rules, connection keys, and storage paths. Performance depends on the workload and environment; the backend list is not a speed ranking.

## SCIP indexing (optional)

Enable compiler-backed symbol resolution for eligible languages:

```bash
cdr config set SCIP_INDEXER true
cdr setup-scip
cdr index .
```

External SCIP tools require their own language toolchains. C/C++ use `scip-clang` with a real `compile_commands.json` (for example, generated by CMake with `-DCMAKE_EXPORT_COMPILE_COMMANDS=ON` or [Bear](https://github.com/rizsotto/Bear)). CGC also searches `build/` and `cmake-build-*/`. If it is missing, CGC warns and falls back to Tree-sitter. C# uses `scip-dotnet` and normal `.csproj`/`.sln` restore requirements. SCIP selection is independent of the graph backend. See the [indexing guide](docs/docs/guides/indexing.md).

## Portable bundles

Share or load an indexed graph without parsing the source again:

```bash
cdr bundle export my-project.cgc --repo /path/to/project
cdr bundle inspect my-project.cgc
cdr bundle verify my-project.cgc
cdr bundle import my-project.cgc

cdr registry list
cdr registry search flask
# Use a name returned by the registry:
cdr bundle load flask
```

Import adds to the active graph by default. `--clear` replaces existing graph data and asks for confirmation; use `--yes` only when that replacement is intended. Verification, HMAC signing, password encryption, diffing, merging, and migration are available under `cdr bundle --help`. Availability and age of public bundles depend on the registry; no refresh schedule or fixed load time is guaranteed.

See the [bundle guide](docs/docs/guides/bundles.md) for supported options and the [public bundle browser](https://cgc.codes/#bundle-registry).

## Visualization and HTTP API

```bash
# Local interactive viewer (default: http://127.0.0.1:8000)
cdr visualize --repo /path/to/project

# Visualize results from a specific query
cdr analyze calls my_function --viz

# HTTP gateway, REST bridge, and MCP Streamable HTTP
cdr api start --host 127.0.0.1 --port 8080
```

The local viewer and HTTP gateway are separate servers; choose distinct ports if running both. The gateway exposes `/docs`, `/health`, and `/api/v1/mcp`. `CGC_API_KEY` enables API-key authentication. See [visualization](docs/docs/guides/visualization.md) and the [HTTP API reference](docs/docs/reference/api.md).

The [web playground](https://cgc.codes/explore) can inspect uploaded code or bundles without installing Python. Browser parsing and server-generated bundles have different capabilities; see the [playground guide](docs/docs/guides/playground.md).

### Optional GCF output

```bash
pip install "codegraphcontext[gcf]"
CGC_OUTPUT_FORMAT=gcf cdr mcp start
```

This enables GCF serialization for stdio tool responses. JSON remains the default and the fallback when the optional encoder is unavailable. Savings vary with the response; HTTP responses use JSON.

## Docker

Build the image, then run the MCP server with every repository under a folder mounted at its own path:

```bash
docker build -t codediffreview .
CDR_REPOS="$HOME/code" scripts/cdr-docker mcp          # stdio MCP server
CDR_REPOS="$HOME/code" scripts/cdr-docker index ~/code/shop
scripts/cdr-docker explain-diff main..HEAD -f markdown
```

In an MCP client config, use `/absolute/path/to/scripts/cdr-docker` as the command, `["mcp"]` as its arguments and set `CDR_REPOS` in its `env`. The [Docker guide](docs/DOCKER.md) covers the settings, Compose profiles and database connections.

## Development and contributing

```bash
git clone https://github.com/pearsonkyle/CodeDiffReview.git
cd CodeDiffReview
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cdr --help
```

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1`. See [contributing](.github/CONTRIBUTING.md), the [code tour](docs/docs/guides/onboarding-codebase.md), [testing](docs/TESTING.md), and [updating the documentation](docs/UPDATING_DOCS.md).

Translations are community maintained and may trail the current English README. The documentation header shows its source version; use `cdr version` for your installed package and [PyPI](https://pypi.org/project/codegraphcontext/) for the published release.

## Maintainer and community

Created and maintained by **Shashank Shekhar Singh**.

- [GitHub](https://github.com/Shashankss1205) · [LinkedIn](https://www.linkedin.com/in/shashank-shekhar-singh-a67282228/) · [Email](mailto:shashankshekharsingh1205@gmail.com)
- [Discord](https://discord.com/invite/dR4QY32uYQ) · [Issues](https://github.com/CodeGraphContext/CodeGraphContext/issues) · [Demo video](https://youtu.be/KYYSdxhg1xU)
- [Roadmap](docs/docs/roadmap.md) · [MIT License](LICENSE)
