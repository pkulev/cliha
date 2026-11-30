"""Extract static and dynamic completion metadata from Click commands."""

from __future__ import annotations

from typing import TYPE_CHECKING

import click
from click.types import Choice, Path

from cliha._markers import get_hybrid_config
from cliha.api import get_dynamic_config, get_parameter_shell_complete, resolve_hybrid_config
from cliha.config import DynamicCompletionConfig
from cliha.metadata import CommandSpec, HybridMetadata, ParameterKind, ParameterSpec


if TYPE_CHECKING:
    from collections.abc import Iterable


_RUNTIME_TYPE_NAMES = frozenset({"path", "filename", "file", "directory"})


def extract_hybrid_metadata(
    command: click.Command,
    *,
    prog_name: str | None = None,
) -> HybridMetadata:
    """Build a hybrid completion snapshot from a Click command tree."""

    resolved_prog_name = prog_name or command.name or "cli"
    root_ctx = click.Context(command, info_name=resolved_prog_name)
    commands = list(_iter_command_specs(command, root_ctx, path=()))
    root = commands[0]
    return HybridMetadata(
        prog_name=resolved_prog_name,
        hybrid_config=resolve_hybrid_config(command, ctx=root_ctx),
        root=root,
        commands=tuple(commands),
    )


def _iter_command_specs(
    command: click.Command,
    ctx: click.Context,
    *,
    path: tuple[str, ...],
) -> Iterable[CommandSpec]:
    current = _extract_command_spec(command, ctx, path=path)
    yield current

    if not isinstance(command, click.Group):
        return

    for subcommand_name in command.list_commands(ctx):
        subcommand = command.get_command(ctx, subcommand_name)
        if subcommand is None:
            continue

        sub_path = (*path, subcommand_name)
        sub_ctx = click.Context(
            subcommand,
            info_name=subcommand_name,
            parent=ctx,
        )
        yield from _iter_command_specs(subcommand, sub_ctx, path=sub_path)


def _extract_command_spec(
    command: click.Command,
    ctx: click.Context,
    *,
    path: tuple[str, ...],
) -> CommandSpec:
    command_name = path[-1] if path else (command.name or ctx.info_name or "cli")
    subcommands: tuple[str, ...] = ()
    if isinstance(command, click.Group):
        subcommands = tuple(command.list_commands(ctx))

    parameters = tuple(
        _extract_parameter_spec(param)
        for param in command.get_params(ctx)
        if not _is_help_parameter(param)
    )

    return CommandSpec(
        name=command_name,
        path=path,
        help=command.help,
        hidden=command.hidden,
        subcommands=subcommands,
        parameters=parameters,
        hybrid_config=get_hybrid_config(command),
    )


def _extract_parameter_spec(param: click.Parameter) -> ParameterSpec:
    kind: ParameterKind = "option" if isinstance(param, click.Option) else "argument"
    custom = get_parameter_shell_complete(param)
    static_choices = None if custom is not None else _extract_static_choices(param)
    dynamic = _extract_dynamic_config(param)
    runtime_completion = _requires_runtime_completion(param, dynamic)

    help_text = getattr(param, "help", None)
    hidden = getattr(param, "hidden", False)
    takes_value = _parameter_takes_value(param)

    return ParameterSpec(
        name=param.name,
        kind=kind,
        opts=tuple(param.opts),
        secondary_opts=tuple(param.secondary_opts),
        help=help_text,
        hidden=hidden,
        takes_value=takes_value,
        static_choices=static_choices,
        dynamic=dynamic,
        runtime_completion=runtime_completion,
    )


def _extract_static_choices(param: click.Parameter) -> tuple[str, ...] | None:
    if not isinstance(param.type, Choice):
        return None
    return tuple(str(choice) for choice in param.type.choices)


def _extract_dynamic_config(param: click.Parameter) -> DynamicCompletionConfig | None:
    custom = get_parameter_shell_complete(param)
    if custom is None:
        return None

    dynamic = get_dynamic_config(custom)
    if dynamic is not None:
        return dynamic

    return DynamicCompletionConfig(name=param.name)


def _requires_runtime_completion(
    param: click.Parameter,
    dynamic: DynamicCompletionConfig | None,
) -> bool:
    if dynamic is not None:
        return True

    if get_parameter_shell_complete(param) is not None:
        return True

    if isinstance(param.type, Path):
        return True

    return param.type.name in _RUNTIME_TYPE_NAMES


def _is_help_parameter(param: click.Parameter) -> bool:
    return isinstance(param, click.Option) and param.name == "help"


def _parameter_takes_value(param: click.Parameter) -> bool:
    if isinstance(param, click.Option) and (param.is_flag or param.count):
        return False
    return param.nargs != 0
