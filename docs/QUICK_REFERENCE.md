# Quick Reference

```bash
cdr version
cdr doctor
cdr index .
cdr list
cdr stats
cdr find name my_function
cdr analyze callers my_function
cdr query "MATCH (f:Function) RETURN f.name LIMIT 10"
cdr watch . --sync-on-start
# Stop the foreground watcher with Ctrl+C.
```

For bundles, use names returned by the current registry:

```bash
cdr registry list --unique
cdr registry search flask
cdr bundle export project.cgc --repo /path/to/project
cdr bundle inspect project.cgc
cdr bundle verify project.cgc
cdr bundle import project.cgc
```

Import adds to the graph by default; `--clear` replaces existing graph data. Public artifact availability and load times vary.

[Full CLI reference](docs/reference/cli.md) · [Bundle guide](docs/guides/bundles.md) · [Website registry](https://cgc.codes/#bundle-registry) · [MCP workflows](docs/reference/mcp.md)
