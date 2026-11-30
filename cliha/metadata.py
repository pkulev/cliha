"""Extracted completion metadata models."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from cliha.config import DynamicCompletionConfig, HybridConfig


ParameterKind = Literal["option", "argument"]


@dataclass(frozen=True, slots=True)
class ParameterSpec:
    """Completion metadata for a Click option or argument."""

    name: str
    kind: ParameterKind
    opts: tuple[str, ...]
    secondary_opts: tuple[str, ...]
    help: str | None
    hidden: bool
    takes_value: bool
    static_choices: tuple[str, ...] | None
    dynamic: DynamicCompletionConfig | None
    runtime_completion: bool


@dataclass(frozen=True, slots=True)
class CommandSpec:
    """Completion metadata for a Click command or group."""

    name: str
    path: tuple[str, ...]
    help: str | None
    hidden: bool
    subcommands: tuple[str, ...]
    parameters: tuple[ParameterSpec, ...]
    hybrid_config: HybridConfig | None


@dataclass(frozen=True, slots=True)
class HybridMetadata:
    """Full hybrid completion snapshot for a Click application."""

    prog_name: str
    hybrid_config: HybridConfig
    root: CommandSpec
    commands: tuple[CommandSpec, ...]

    def command_by_path(self, path: tuple[str, ...]) -> CommandSpec | None:
        for command in self.commands:
            if command.path == path:
                return command
        return None
