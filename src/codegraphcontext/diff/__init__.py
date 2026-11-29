"""Explain a git diff or merge request using the code graph.

The package turns a revision range into a structured
:class:`~codegraphcontext.diff.explain.DiffExplanation`: which symbols changed
and how, who calls them from outside the change, whether the diff is really
several unrelated changes, and an order to read it in. Analysis returns data
only; :mod:`codegraphcontext.diff.render` and the HTML report format it.

Nothing here calls an LLM or the network.
"""

from __future__ import annotations

__all__ = ["DiffExplainer", "DiffExplanation"]


def __getattr__(name: str):
    # Lazy so ``import codegraphcontext.diff.git_diff`` stays light and the
    # package never imports the CLI or server layers at import time.
    if name in __all__:
        from . import explain

        return getattr(explain, name)
    raise AttributeError(name)
