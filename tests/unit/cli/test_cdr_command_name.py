"""The command is ``cdr``; ``cgc`` stays as an alias so existing setups keep working."""

from __future__ import annotations

import tomllib
from pathlib import Path

import codegraphcontext
from codegraphcontext.cli.hook_manager import _hook_script
from codegraphcontext.cli.main import app

ROOT = Path(__file__).resolve().parents[3]


def _project() -> dict:
    with (ROOT / "pyproject.toml").open("rb") as handle:
        return tomllib.load(handle)


def test_cdr_is_the_command_and_cgc_an_alias():
    scripts = _project()["project"]["scripts"]
    assert scripts["cdr"] == "codegraphcontext.cli.main:app"
    assert scripts["cgc"] == scripts["cdr"]
    assert app.info.name == "cdr"


def test_versions_agree():
    assert _project()["project"]["version"] == codegraphcontext.__version__


def test_git_hook_prefers_cdr_then_cgc_then_python(tmp_path):
    script = _hook_script(tmp_path)
    cdr, cgc, py = script.index("command -v cdr"), script.index("command -v cgc"), script.index("python -m codegraphcontext")
    assert cdr < cgc < py


def test_html_outputs_default_to_cdr_names():
    source = (ROOT / "src/codegraphcontext/cli/diff_commands.py").read_text(encoding="utf-8")
    assert '"cdr-diff.html"' in source and '"cdr-map.html"' in source
    assert "cgc-diff.html" not in source and "cgc-map.html" not in source
