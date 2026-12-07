"""The Docker entrypoint and the ``cdr-docker`` launcher, run against fake binaries.

No Docker daemon is needed: a stub ``cdr`` records what the entrypoint
executes, and a stub ``docker`` records what the launcher would run.
"""

from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
ENTRYPOINT = ROOT / "scripts" / "docker-entrypoint.sh"
LAUNCHER = ROOT / "scripts" / "cdr-docker"
DOCKERFILE = ROOT / "Dockerfile"

pytestmark = pytest.mark.skipif(os.name == "nt", reason="POSIX shell scripts")


def _stub(bin_dir: Path, name: str, body: str) -> None:
    path = bin_dir / name
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


@pytest.fixture
def stub_bin(tmp_path: Path) -> Path:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    _stub(bin_dir, "cdr", 'echo "cdr $*"\n')
    return bin_dir


def _entry(stub_bin: Path, *args: str, mode: str | None = None) -> subprocess.CompletedProcess:
    env = {"PATH": f"{stub_bin}:/usr/bin:/bin"}
    if mode:
        env["CGC_MODE"] = mode
    return subprocess.run(["bash", str(ENTRYPOINT), *args], capture_output=True, text=True, env=env, check=True)


def test_entrypoint_prefixes_cli_subcommands_with_cdr(stub_bin):
    assert _entry(stub_bin, "index", ".").stdout.strip() == "cdr index ."
    assert _entry(stub_bin, "explain-diff", "main..HEAD").stdout.strip() == "cdr explain-diff main..HEAD"
    assert _entry(stub_bin, "--version").stdout.strip() == "cdr --version"
    assert _entry(stub_bin).stdout.strip() == "cdr help"


def test_entrypoint_runs_other_programs_as_given(stub_bin):
    assert _entry(stub_bin, "sh", "-c", "echo plain").stdout.strip() == "plain"
    assert _entry(stub_bin, "cdr", "list").stdout.strip() == "cdr list"


def test_mcp_mode_keeps_stdout_for_json_rpc(stub_bin):
    # The image's default command must not leak into the MCP launch, and the
    # banner must go to stderr: stdout carries the protocol.
    out = _entry(stub_bin, "cdr", "help", mode="mcp")
    assert out.stdout.strip() == "cdr mcp start"
    assert "MCP" in out.stderr


def test_viz_mode_binds_all_interfaces(stub_bin):
    out = _entry(stub_bin, mode="viz")
    assert out.stdout.strip() == "cdr visualize --host 0.0.0.0 --port 8080"


def _launch(tmp_path: Path, *args: str, env: dict[str, str] | None = None, cwd: Path | None = None) -> list[str]:
    bin_dir = tmp_path / "dockerbin"
    bin_dir.mkdir(exist_ok=True)
    _stub(bin_dir, "docker", 'for a in "$@"; do printf "%s\\n" "$a"; done\n')
    full_env = {"PATH": f"{bin_dir}:/usr/bin:/bin", "HOME": str(tmp_path)}
    full_env.update(env or {})
    out = subprocess.run(
        ["bash", str(LAUNCHER), *args],
        capture_output=True,
        text=True,
        env=full_env,
        cwd=cwd or tmp_path,
        check=True,
        stdin=subprocess.DEVNULL,
    )
    return out.stdout.splitlines()


def _pairs(argv: list[str], flag: str) -> list[str]:
    return [argv[i + 1] for i, a in enumerate(argv[:-1]) if a == flag]


def test_launcher_mcp_mounts_every_repo_at_its_own_path(tmp_path):
    a, b = tmp_path / "code" / "a", tmp_path / "code" / "b"
    a.mkdir(parents=True)
    b.mkdir(parents=True)
    argv = _launch(tmp_path, "mcp", env={"CDR_REPOS": f"{a}:{b}"}, cwd=a)
    assert argv[:2] == ["run", "-i"]
    assert "-t" not in argv and "-it" not in argv
    volumes = _pairs(argv, "-v")
    assert f"{a}:{a}" in volumes and f"{b}:{b}" in volumes
    assert "cdr-data:/home/cgc/.codegraphcontext" in volumes
    assert f"CGC_ALLOWED_ROOTS={a}:{b}" in _pairs(argv, "-e")
    assert _pairs(argv, "-w") == [str(a)]
    assert "--user" in argv
    assert argv[-4:] == ["codediffreview:latest", "cdr", "mcp", "start"]


def test_launcher_defaults_to_the_current_directory_and_passes_cli_args(tmp_path):
    repo = tmp_path / "proj"
    repo.mkdir()
    argv = _launch(tmp_path, "explain-diff", "main..HEAD", "-f", "markdown", cwd=repo)
    assert f"{repo}:{repo}" in _pairs(argv, "-v")
    assert argv[-5:] == ["cdr", "explain-diff", "main..HEAD", "-f", "markdown"]


def test_launcher_read_only_image_and_volume_overrides(tmp_path):
    repo = tmp_path / "proj"
    repo.mkdir()
    argv = _launch(
        tmp_path,
        "list",
        env={"CDR_REPOS": str(repo), "CDR_READ_ONLY": "1", "CDR_DOCKER_IMAGE": "cdr:dev", "CDR_DATA_VOLUME": "/tmp/cdrdata"},
        cwd=repo,
    )
    assert f"{repo}:{repo}:ro" in _pairs(argv, "-v")
    assert "/tmp/cdrdata:/home/cgc/.codegraphcontext" in _pairs(argv, "-v")
    assert "cdr:dev" in argv


def test_launcher_passes_database_settings_by_name_only(tmp_path):
    repo = tmp_path / "proj"
    repo.mkdir()
    argv = _launch(tmp_path, "mcp", env={"NEO4J_PASSWORD": "s3cret", "DEFAULT_DATABASE": "neo4j"}, cwd=repo)
    envs = _pairs(argv, "-e")
    assert "NEO4J_PASSWORD" in envs and "DEFAULT_DATABASE" in envs
    assert not any("s3cret" in a for a in argv)


def test_launcher_skips_missing_repo_dirs(tmp_path):
    repo = tmp_path / "proj"
    repo.mkdir()
    argv = _launch(tmp_path, "list", env={"CDR_REPOS": f"{repo}:{tmp_path / 'gone'}"}, cwd=repo)
    assert all("gone" not in v for v in _pairs(argv, "-v"))


def test_dockerfile_ships_cdr_and_trusts_mounted_repos():
    text = DOCKERFILE.read_text()
    assert "/usr/local/bin/cdr" in text or "COPY --from=python-builder /usr/local/bin /usr/local/bin" in text
    assert "safe.directory" in text
    assert 'CMD ["cdr", "help"]' in text
