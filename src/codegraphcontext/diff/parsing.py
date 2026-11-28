"""Parse one side of a diff with CGC's own tree-sitter parsers, off the graph.

Base-side text never exists on disk in the working tree, so each blob is
written to a private temporary directory, parsed with
``GraphBuilder.parse_file`` and thrown away. Nothing is written to the graph.
"""

from __future__ import annotations

import hashlib
import tempfile
import threading
from pathlib import Path, PurePosixPath
from typing import Any, Optional, Protocol

from .symbols import SymbolSpan, spans_from_parsed

#: Markup and style formats CGC indexes for links, not for callable code.
_MARKUP_SUFFIXES = {".html", ".htm", ".css", ".scss", ".sass", ".less", ".vue", ".svelte", ".md", ".mdx"}
#: Cached parses kept per parser instance (one entry per distinct file text).
_CACHE_LIMIT = 2048


class SourceParser(Protocol):
    def __call__(self, path: str, text: str) -> Optional[list[SymbolSpan]]:
        """Spans for ``text`` as if it lived at repo-relative ``path``; None if unsupported."""


def _safe_relative(path: str) -> Optional[PurePosixPath]:
    rel = PurePosixPath(path)
    if rel.is_absolute() or any(part in ("..", "") for part in rel.parts):
        return None
    return rel


class GraphBuilderSourceParser:
    """Adapter from (path, text) to spans using a ``GraphBuilder``'s parsers.

    Thread-safe: the MCP server runs tool calls on worker threads, so the
    shared cache is guarded by ``_cache_lock``.
    """

    def __init__(self, graph_builder: Any) -> None:
        self._builder = graph_builder
        self._cache: dict[tuple[str, str], Optional[list[SymbolSpan]]] = {}
        self._cache_lock = threading.Lock()

    def supports(self, path: str) -> bool:
        suffix = PurePosixPath(path).suffix.lower()
        return suffix not in _MARKUP_SUFFIXES and suffix in getattr(self._builder, "parsers", {})

    def __call__(self, path: str, text: str) -> Optional[list[SymbolSpan]]:
        rel = _safe_relative(path)
        if rel is None or not self.supports(path):
            return None
        key = (path, hashlib.sha1(text.encode("utf-8", "replace")).hexdigest())
        with self._cache_lock:
            if key in self._cache:
                return self._cache[key]

        spans = self._parse(rel, text)

        with self._cache_lock:
            if len(self._cache) >= _CACHE_LIMIT:
                self._cache.clear()
            self._cache[key] = spans
        return spans

    def _parse(self, rel: PurePosixPath, text: str) -> Optional[list[SymbolSpan]]:
        with tempfile.TemporaryDirectory(prefix="cgc-diff-") as tmp:
            root = Path(tmp)
            target = root.joinpath(*rel.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
            try:
                parsed = self._builder.parse_file(root, target)
            except Exception:  # a parser crash on one file must not sink the review
                return None
        if not isinstance(parsed, dict) or parsed.get("error"):
            return None
        return spans_from_parsed(parsed, str(rel))
