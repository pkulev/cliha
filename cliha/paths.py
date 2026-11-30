"""Filesystem location helpers for generated completion scripts."""

from __future__ import annotations

import os
from pathlib import Path


def xdg_data_home() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))


def completion_base_dir() -> Path:
    """Base dir for cliha-generated completion scripts."""

    return xdg_data_home() / "cliha" / "completions"


def script_path(shell: str, prog_name: str, *, base_dir: Path | None = None) -> Path:
    root = base_dir or completion_base_dir()
    # Keep per-shell namespaces to simplify uninstalling.
    return root / shell / f"{prog_name}.{shell}.sh"
