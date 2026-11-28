"""Shared fixtures for the diff explanation tests.

The fixtures build tiny throwaway git repositories in ``tmp_path`` so every
test runs against real ``git`` output rather than hand-written diff text.
"""

from __future__ import annotations

import asyncio
import subprocess
from pathlib import Path
from typing import Callable, Iterator

import pytest


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=repo, check=True, capture_output=True, text=True
    ).stdout


class GitRepo:
    """A minimal git repository helper for tests."""

    def __init__(self, root: Path) -> None:
        self.root = root
        root.mkdir(parents=True, exist_ok=True)
        _git(root, "init", "-q", "-b", "main")
        _git(root, "config", "user.email", "test@example.com")
        _git(root, "config", "user.name", "Test")
        _git(root, "config", "commit.gpgsign", "false")

    def write(self, rel: str, text: str) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def delete(self, rel: str) -> None:
        _git(self.root, "rm", "-q", rel)

    def move(self, old: str, new: str) -> None:
        (self.root / new).parent.mkdir(parents=True, exist_ok=True)
        _git(self.root, "mv", old, new)

    def commit(self, message: str) -> str:
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-q", "-m", message)
        return _git(self.root, "rev-parse", "HEAD").strip()

    def git(self, *args: str) -> str:
        return _git(self.root, *args)


@pytest.fixture
def git_repo(tmp_path: Path) -> GitRepo:
    return GitRepo(tmp_path / "repo")


class _Result:
    def data(self) -> list:
        return []

    def single(self) -> None:
        return None

    def consume(self) -> None:
        return None

    def __iter__(self) -> Iterator:
        return iter([])


class _Session:
    def __enter__(self) -> "_Session":
        return self

    def __exit__(self, *exc: object) -> bool:
        return False

    def run(self, *args: object, **kwargs: object) -> _Result:
        return _Result()

    def close(self) -> None:
        return None


class _Driver:
    def session(self, **kwargs: object) -> _Session:
        return _Session()


class StubDatabaseManager:
    """Just enough of a DatabaseManager for GraphBuilder to parse files."""

    def get_driver(self, *args: object, **kwargs: object) -> _Driver:
        return _Driver()

    def get_backend_type(self) -> str:
        return "kuzudb"


@pytest.fixture(scope="session")
def graph_builder():
    from codegraphcontext.core.jobs import JobManager
    from codegraphcontext.tools.graph_builder import GraphBuilder

    return GraphBuilder(StubDatabaseManager(), JobManager(), asyncio.new_event_loop())


@pytest.fixture
def source_parser(graph_builder) -> Callable:
    from codegraphcontext.diff.parsing import GraphBuilderSourceParser

    return GraphBuilderSourceParser(graph_builder)
