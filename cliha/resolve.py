"""Resolve static completions without invoking the application."""

from __future__ import annotations

from cliha.metadata import CommandSpec, HybridMetadata, ParameterSpec
from cliha.static_index import StaticIndex, build_static_index


def resolve_static_completions(
    metadata: HybridMetadata,
    args: list[str],
    incomplete: str,
) -> tuple[str, ...] | None:
    """Return static completion values, or ``None`` to fall back to runtime."""

    index = build_static_index(metadata)
    return resolve_static_completions_index(index, metadata, args, incomplete)


def resolve_static_completions_index(
    index: StaticIndex,
    metadata: HybridMetadata,
    args: list[str],
    incomplete: str,
) -> tuple[str, ...] | None:
    command, pending_option = _walk_command(metadata, args)
    if command is None:
        return None

    node = index.node_for_path(command.path)
    if node is None:
        return None

    if pending_option is not None:
        param = _find_parameter(command, pending_option)
        if param is None or param.runtime_completion:
            return None
        if param.static_choices is None:
            return None
        return _filter_prefix(param.static_choices, incomplete)

    if incomplete.startswith("-"):
        opts = _option_candidates(node.options)
        return _filter_prefix(opts, incomplete)

    if node.subcommands:
        if not command.path and args:
            return None
        return _filter_prefix(node.subcommands, incomplete)

    return None


def _walk_command(
    metadata: HybridMetadata,
    args: list[str],
) -> tuple[CommandSpec | None, str | None]:
    path: tuple[str, ...] = ()
    command = metadata.root
    pending_option: str | None = None
    index = 0

    while index < len(args):
        token = args[index]

        if pending_option is not None:
            pending_option = None
            index += 1
            continue

        if token.startswith("-"):
            param = _match_option(command, token)
            if param is not None and param.takes_value:
                pending_option = param.name
            index += 1
            continue

        if token in command.subcommands:
            path = (*path, token)
            next_command = metadata.command_by_path(path)
            if next_command is None:
                return command, pending_option
            command = next_command
            index += 1
            continue

        index += 1

    return command, pending_option


def _match_option(command: CommandSpec, token: str) -> ParameterSpec | None:
    for param in command.parameters:
        if param.kind != "option":
            continue
        if token in param.opts or token in param.secondary_opts:
            return param
    return None


def _find_parameter(command: CommandSpec, name: str) -> ParameterSpec | None:
    for param in command.parameters:
        if param.name == name:
            return param
    return None


def _option_candidates(options: tuple[ParameterSpec, ...]) -> tuple[str, ...]:
    names: list[str] = []
    for param in options:
        names.extend(param.opts)
    return tuple(names)


def _filter_prefix(values: tuple[str, ...], incomplete: str) -> tuple[str, ...]:
    if not incomplete:
        return values
    return tuple(value for value in values if value.startswith(incomplete))
