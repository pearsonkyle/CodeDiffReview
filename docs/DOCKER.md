# Docker Guide

The image packages the `cdr` CLI (with the `cgc` and `codegraphcontext` aliases), the MCP server, git and the built website assets. The upstream `codegraphcontext/codegraphcontext` images do not contain `cdr explain-diff` or `cdr map`, so build this checkout:

```bash
docker build -t codediffreview .
docker run --rm codediffreview version
```

## Run the MCP server with your repositories

`scripts/cdr-docker` starts the container the way an MCP client needs it:

- every directory in `CDR_REPOS` (separated by `:`; default: the current directory) is mounted at **the same path it has on your machine**, so the paths an assistant sends, the paths stored in the graph and the paths in your editor all agree;
- those directories become the server's allowed roots (`CGC_ALLOWED_ROOTS`), so indexing, watching and `explain_diff` work on any repository under them and nowhere else;
- the container runs as your user, so git trusts the checkouts and any file it writes (hooks, reports) belongs to you;
- the graph and configuration live in the `cdr-data` volume and survive restarts;
- `DEFAULT_DATABASE`, `NEO4J_*`, `FALKORDB_*` and `CGC_*` from your environment are passed by name (secrets never appear on the command line), and a database running on your machine is reachable as `host.docker.internal`.

Mount the folder that holds all your repositories to give the assistant every one of them:

```bash
CDR_REPOS="$HOME/code" scripts/cdr-docker mcp
```

In an MCP client configuration (Claude Desktop, Claude Code, Cursor and others use this shape):

```json
{
  "mcpServers": {
    "CodeDiffReview": {
      "command": "/absolute/path/to/CodeDiffReview/scripts/cdr-docker",
      "args": ["mcp"],
      "env": { "CDR_REPOS": "/Users/you/code:/Users/you/work" }
    }
  }
}
```

Then ask the assistant to index a repository by its normal path (for example `/Users/you/code/shop`) and to explain a branch with `explain_diff`.

| Setting | Default | Meaning |
| --- | --- | --- |
| `CDR_REPOS` | current directory | Directories to mount at their own path, separated by `:` |
| `CDR_READ_ONLY` | `0` | `1` mounts them read-only (indexing and `explain_diff` only read) |
| `CDR_DOCKER_IMAGE` | `codediffreview:latest` | Image to run |
| `CDR_DATA_VOLUME` | `cdr-data` | Volume or host directory for the graph and configuration |
| `CDR_DOCKER_ARGS` | empty | Extra `docker run` arguments |

Never add `-t` to an MCP launch: a terminal would corrupt the JSON-RPC stream. In MCP mode the entrypoint writes its own messages to stderr, so stdout carries only the protocol. One container owns the embedded graph store; do not open the same `cdr-data` volume from two servers at once.

## CLI commands

The same launcher runs any `cdr` command:

```bash
scripts/cdr-docker index .
scripts/cdr-docker list
scripts/cdr-docker explain-diff main..HEAD -f markdown > review.md
scripts/cdr-docker map -o cdr-map.html
scripts/cdr-docker shell        # bash in the image
scripts/cdr-docker viz          # graph viewer on http://127.0.0.1:8080
```

`scripts/docker-run.sh` still works and now calls `scripts/cdr-docker`.

Without the launcher, the equivalent of `cdr-docker mcp` is:

```bash
docker run -i --rm --init \
  -v "$HOME/code:$HOME/code" \
  -v cdr-data:/home/cgc/.codegraphcontext \
  -e CGC_ALLOWED_ROOTS="$HOME/code" \
  --user "$(id -u):$(id -g)" \
  -w "$HOME/code" \
  codediffreview cdr mcp start
```

## Compose

The application service in `docker-compose.yml` is **`codegraphcontext`**. It builds this checkout (or uses `CDR_DOCKER_IMAGE`). The file loads `.env` and interpolates `NEO4J_PASSWORD`; create `.env` from the tracked example and replace its placeholders before running Compose. Use service names as database hosts inside the Compose network.

```bash
cp .env.example .env
# Edit .env before starting services.
docker compose build codegraphcontext
docker compose run --rm codegraphcontext cdr index .
```

For remote FalkorDB, start only its service and explicitly route the application to it:

```bash
docker compose --profile falkordb up -d falkordb
docker compose run --rm \
  -e DEFAULT_DATABASE=falkordb-remote -e FALKORDB_HOST=falkordb \
  codegraphcontext cdr index .
```

For Neo4j, use the password configured in `.env`:

```bash
docker compose --profile neo4j up -d neo4j
docker compose run --rm \
  -e DEFAULT_DATABASE=neo4j -e NEO4J_URI=bolt://neo4j:7687 \
  codegraphcontext cdr index .
```

To point `cdr-docker` at the Compose Neo4j instead, publish it on the host (the profile binds `127.0.0.1:7687`) and run `DEFAULT_DATABASE=neo4j NEO4J_URI=bolt://host.docker.internal:7687 NEO4J_PASSWORD=... scripts/cdr-docker mcp`.

Starting a database profile does not change the application's backend selection automatically.

## Entrypoint modes

| `CGC_MODE` | Runs |
| --- | --- |
| `cli` (default) | The command given; a first word that is not a program is a `cdr` subcommand (`index .` runs `cdr index .`) |
| `mcp` | `cdr mcp start` (stdio) |
| `viz` | `cdr visualize --host 0.0.0.0 --port 8080` |
| `api` | `cdr api start --host 0.0.0.0 --port 8000` (HTTP gateway) |
| `shell` | `bash` |

In the `mcp`, `viz` and `api` modes the image's default command is ignored, so `-e CGC_MODE=mcp` alone is enough.

## Watching mounted repositories

Use `cdr watch --poll <path>` when bind-mounted source edits do not produce native filesystem events (common with Docker Desktop on macOS and Windows). `--sync-on-start` also reconciles changes made while the watcher was stopped. See [indexing](docs/guides/indexing.md), [backends](docs/concepts/backends.md), and [HTTP API](docs/reference/api.md).

## Testing the image

```bash
docker build -t codediffreview .
pytest tests/unit/docker -v              # entrypoint and launcher, no daemon needed
pytest tests/e2e/test_docker_mcp.py -v   # the MCP server in Docker over stdio
```

The end-to-end test mounts two git repositories, indexes both over MCP, runs `find_code`, `analyze_code_relationships` and `explain_diff`, checks that a path outside the mounts is refused, and fails if the server writes anything but JSON to stdout.
