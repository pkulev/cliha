"""Shell script emission entrypoints."""

from __future__ import annotations

from typing import Literal

from cliha.emit.bash import emit_bash_script
from cliha.emit.fish import emit_fish_script
from cliha.emit.zsh import emit_zsh_script
from cliha.metadata import HybridMetadata


ShellTarget = Literal["bash", "zsh", "fish"]


def emit_completion_script(metadata: HybridMetadata, shell: ShellTarget) -> str:
    """Generate a hybrid completion script for the requested shell."""

    if shell == "bash":
        return emit_bash_script(metadata)
    if shell == "zsh":
        return emit_zsh_script(metadata)
    if shell == "fish":
        return emit_fish_script(metadata)
    msg = f"Unsupported shell: {shell}"
    raise ValueError(msg)
