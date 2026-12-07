#!/bin/bash
# Entrypoint for the CodeDiffReview image.
#
#   docker run IMAGE index .            -> cdr index .
#   docker run IMAGE explain-diff HEAD  -> cdr explain-diff HEAD
#   docker run IMAGE bash               -> bash
#   CGC_MODE=mcp  -> cdr mcp start      (stdio MCP; stdout is the protocol)
#   CGC_MODE=viz  -> cdr visualize on 0.0.0.0:8080
#   CGC_MODE=api  -> cdr api start on 0.0.0.0:8000
#   CGC_MODE=shell -> bash
set -e

# Messages go to stderr so an MCP client never reads them as JSON-RPC.
say() { echo "$*" >&2; }

case "${CGC_MODE:-cli}" in
    mcp)
        # The image's default CMD (`cdr help`) is not an argument to the server.
        say "Starting the CodeDiffReview MCP server (stdio)..."
        exec cdr mcp start
        ;;
    viz)
        say "Starting the visualization server on :8080..."
        exec cdr visualize --host 0.0.0.0 --port 8080
        ;;
    api)
        say "Starting the HTTP gateway on :8000..."
        exec cdr api start --host 0.0.0.0 --port 8000
        ;;
    shell)
        exec /bin/bash "$@"
        ;;
esac

if [ $# -eq 0 ]; then
    exec cdr help
fi

# A flag, or anything that is not a program on PATH, is a cdr subcommand.
if [ "${1#-}" != "$1" ] || ! command -v "$1" >/dev/null 2>&1; then
    set -- cdr "$@"
fi
exec "$@"
