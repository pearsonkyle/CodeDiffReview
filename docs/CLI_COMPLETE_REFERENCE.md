# CLI Command Reference

The maintained reference is [CLI Command Reference](docs/reference/cli.md). It covers the fork commands `cdr explain-diff` and `cdr map` too. The older `cgc` and `codegraphcontext` commands are aliases of `cdr`.

Run `cdr --help` and `cdr <command> --help` for your installed version. Root database/path flags precede the command; command-specific options follow it:

```bash
cdr --database ladybugdb --db-path /path/to/store index .
cdr analyze callers my_function --context my-workspace
```

See [installation](docs/getting-started/installation.md), [configuration](docs/reference/config.md), [MCP setup](docs/getting-started/mcp-setup.md), and [bundles](docs/guides/bundles.md) for complete workflows. This path remains as a compatibility entry point rather than maintaining a second command list.
