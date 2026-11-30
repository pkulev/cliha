"""Shared helpers for shell script emission."""

from __future__ import annotations

import json
import shlex

from cliha.metadata import HybridMetadata, ParameterSpec
from cliha.static_index import ROOT_PATH_KEY, path_key


def shell_node_key(key: str) -> str:
    """Make a path key safe for shell variable names."""

    return key.replace("-", "_")


def shell_quote(value: str) -> str:
    return shlex.quote(value)


def serialize_json(data: object) -> str:
    return json.dumps(data, separators=(",", ":"), ensure_ascii=True)


def iter_command_paths(metadata: HybridMetadata) -> list[tuple[str, ...]]:
    return [command.path for command in metadata.commands]


def option_lookup_entries(metadata: HybridMetadata) -> list[tuple[str, str, ParameterSpec]]:
    entries: list[tuple[str, str, ParameterSpec]] = []
    for command in metadata.commands:
        key = path_key(command.path)
        for param in command.parameters:
            if param.kind != "option":
                continue
            for opt in (*param.opts, *param.secondary_opts):
                entries.append((key, opt, param))
    return entries


def choice_entries(metadata: HybridMetadata) -> list[tuple[str, str, tuple[str, ...]]]:
    entries: list[tuple[str, str, tuple[str, ...]]] = []
    for command in metadata.commands:
        key = path_key(command.path)
        for param in command.parameters:
            if param.static_choices is None or param.runtime_completion:
                continue
            entries.append((key, param.name, param.static_choices))
    return entries


def subcommand_path(parent_key: str, subcommand: str) -> str:
    if parent_key == ROOT_PATH_KEY:
        return path_key((subcommand,))
    parent_path = tuple(parent_key.split("__"))
    return path_key((*parent_path, subcommand))
