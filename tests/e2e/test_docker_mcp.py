"""End to end: the MCP server in Docker, launched by ``scripts/cdr-docker``.

Two git repositories are mounted at their host paths. Over stdio JSON-RPC the
test indexes both, searches them, explains a commit with ``explain_diff``
and checks that a path outside the mounts is refused. Every line the server
writes to stdout must be JSON: a stray banner would break a strict client.

Needs a running Docker daemon and a built image::

    docker build -t codediffreview .
    pytest tests/e2e/test_docker_mcp.py -v

``CDR_DOCKER_IMAGE`` selects another image tag.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Optional

import pytest

ROOT = Path(__file__).resolve().parents[2]
LAUNCHER = ROOT / "scripts" / "cdr-docker"
IMAGE = os.environ.get("CDR_DOCKER_IMAGE", "codediffreview:latest")

pytestmark = pytest.mark.e2e


def _docker_ready() -> bool:
    if not shutil.which("docker"):
        return False
    probe = subprocess.run(["docker", "image", "inspect", IMAGE], capture_output=True, check=False)
    return probe.returncode == 0


requires_image = pytest.mark.skipif(not _docker_ready(), reason=f"needs Docker and the {IMAGE} image")


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def _make_repo(path: Path) -> Path:
    path.mkdir(parents=True)
    _git(path, "init", "-q", "-b", "main")
    _git(path, "config", "user.email", "e2e@example.com")
    _git(path, "config", "user.name", "e2e")
    _git(path, "config", "commit.gpgsign", "false")
    return path


def _commit(repo: Path, files: dict[str, str], message: str) -> None:
    for rel, text in files.items():
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", message)


class Session:
    """A strict stdio JSON-RPC client: every stdout line must parse."""

    def __init__(self, proc: subprocess.Popen) -> None:
        self.proc = proc
        self.next_id = 0

    def request(self, method: str, params: Optional[dict] = None, timeout: float = 120) -> dict:
        self.next_id += 1
        msg: dict[str, Any] = {"jsonrpc": "2.0", "id": self.next_id, "method": method}
        if params is not None:
            msg["params"] = params
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            line = self.proc.stdout.readline()
            if not line:
                raise AssertionError(f"server exited; stderr:\n{self.proc.stderr.read()[-4000:]}")
            reply = json.loads(line)  # strict: a non-JSON line fails the test
            if reply.get("id") == self.next_id:
                return reply
        raise AssertionError(f"no reply to {method}")

    def notify(self, method: str) -> None:
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": method}) + "\n")
        self.proc.stdin.flush()

    def call(self, name: str, arguments: dict, timeout: float = 180) -> dict:
        reply = self.request("tools/call", {"name": name, "arguments": arguments}, timeout=timeout)
        assert "result" in reply, reply
        text = reply["result"]["content"][0]["text"]
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {"text": text}

    def index(self, path: Path) -> None:
        started = self.call("add_code_to_graph", {"path": str(path)})
        job_id = started.get("job_id")
        assert job_id, started
        deadline = time.monotonic() + 300
        while time.monotonic() < deadline:
            status = self.call("check_job_status", {"job_id": job_id})
            state = str(status.get("job", status).get("status", "")).lower()
            if state in ("completed", "failed", "cancelled"):
                assert state == "completed", status
                return
            time.sleep(1)
        raise AssertionError(f"indexing {path} did not finish")


@pytest.fixture
def repos(tmp_path: Path) -> tuple[Path, Path]:
    shop = _make_repo(tmp_path / "code" / "shop")
    _commit(
        shop,
        {
            "shop/cart.py": "def total(items, tax):\n    return sum(items) * tax\n",
            "shop/checkout.py": "from shop.cart import total\n\n\ndef pay(items):\n    return total(items, 1.2)\n",
            "tests/test_cart.py": "from shop.cart import total\n\n\ndef test_total():\n    assert total([1], 1) == 1\n",
        },
        "base",
    )
    _commit(shop, {"shop/cart.py": "def total(items):\n    return sum(items)\n"}, "drop tax")
    tools = _make_repo(tmp_path / "code" / "tools")
    _commit(tools, {"lint.py": "def lint_file(path):\n    return path.endswith('.py')\n"}, "base")
    return shop, tools


@pytest.fixture
def session(tmp_path: Path, repos: tuple[Path, Path]):
    shop, tools = repos
    data = tmp_path / "cdr-data"
    data.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CGC_", "NEO4J_", "FALKORDB_"))}
    env.pop("DEFAULT_DATABASE", None)
    env.update(CDR_REPOS=f"{shop}:{tools}", CDR_DATA_VOLUME=str(data), CDR_DOCKER_IMAGE=IMAGE)
    proc = subprocess.Popen(
        ["bash", str(LAUNCHER), "mcp"],
        cwd=shop,
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    client = Session(proc)
    init = client.request(
        "initialize",
        {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "e2e", "version": "0"}},
        timeout=180,
    )
    assert "result" in init, init
    client.notify("notifications/initialized")
    yield client
    proc.stdin.close()
    try:
        proc.wait(timeout=30)
    except subprocess.TimeoutExpired:
        proc.kill()


@requires_image
def test_mcp_in_docker_reaches_every_mounted_repo(session: Session, repos: tuple[Path, Path], tmp_path: Path):
    shop, tools = repos

    listed = session.request("tools/list")
    names = {t["name"] for t in listed["result"]["tools"]}
    assert {"explain_diff", "find_dead_code", "find_most_complex_functions", "add_code_to_graph"} <= names
    relationship_types = next(
        t for t in listed["result"]["tools"] if t["name"] == "analyze_code_relationships"
    )["inputSchema"]["properties"]["query_type"]["enum"]
    assert "dead_code" not in relationship_types

    session.index(shop)
    session.index(tools)

    repos_listed = json.dumps(session.call("list_indexed_repositories", {}))
    assert str(shop) in repos_listed and str(tools) in repos_listed

    assert "lint_file" in json.dumps(session.call("find_code", {"query": "lint_file"}))
    callers = session.call(
        "analyze_code_relationships", {"query_type": "find_callers", "target": "total", "repo_path": str(shop)}
    )
    assert "pay" in json.dumps(callers)

    explained = session.call(
        "explain_diff", {"repo_path": str(shop), "revspec": "HEAD", "format": "markdown"}, timeout=240
    )
    text = explained.get("text") or explained.get("markdown") or json.dumps(explained)
    assert "total" in text and "breaking" in text
    assert "shop/checkout.py" in text
    assert "tests/test_cart.py" in text

    outside = tmp_path / "elsewhere"
    outside.mkdir()
    refused = session.call("add_code_to_graph", {"path": str(outside)})
    assert "error" in json.dumps(refused).lower()
