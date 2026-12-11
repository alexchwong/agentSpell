"""Locate packaged resources (the generic agent and the examples)."""
from __future__ import annotations

from importlib import resources
from pathlib import Path


def resource_root() -> Path:
    return Path(str(resources.files("agentspell").joinpath("resources")))


def example_path(rel: str = "") -> Path:
    """Path inside the installed examples, e.g. ``example_path("reviewer/AGENT.md")``."""
    p = resource_root() / "examples" / rel
    if not p.exists():
        raise FileNotFoundError(f"no packaged example {rel!r}")
    return p
