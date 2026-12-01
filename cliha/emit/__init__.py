"""Completion script emitters.

A script is a set of lookup tables computed from the model, followed by the
fixed, hand-written runtime of the shell (``cliha/shell/runtime.*``) and one
registration line. No shell code is generated from the command tree.
"""

from __future__ import annotations

from typing import Literal, get_args

from cliha.emit._tables import Tables, build_tables, function_prefix
from cliha.emit.bash import emit_bash
from cliha.emit.fish import emit_fish
from cliha.emit.zsh import emit_zsh
from cliha.model import CompletionModel


ShellTarget = Literal["bash", "zsh", "fish"]

SHELLS: tuple[ShellTarget, ...] = get_args(ShellTarget)

_EMITTERS = {"bash": emit_bash, "zsh": emit_zsh, "fish": emit_fish}


def emit_completion_script(model: CompletionModel, shell: ShellTarget) -> str:
    """Return the completion script of *model* for *shell*."""

    try:
        emitter = _EMITTERS[shell]
    except KeyError:
        raise ValueError(f"Unsupported shell: {shell!r}") from None
    return emitter(build_tables(model))


__all__ = [
    "SHELLS",
    "ShellTarget",
    "Tables",
    "build_tables",
    "emit_completion_script",
    "function_prefix",
]
