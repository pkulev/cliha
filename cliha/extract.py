"""Build a completion model from a Click command tree.

The rules are in ``spec/model.md`` (M1-M5).
"""

from __future__ import annotations

import itertools
from collections import Counter
from collections.abc import Iterator
from typing import cast

import click

from cliha._markers import get_hybrid_config, has_dynamic_commands, precomputed_values_of
from cliha.model import (
    Arity,
    CommandNode,
    CompletionModel,
    ModelError,
    Param,
    ValueSource,
    completion_var,
)


_DEFER = ValueSource(kind="defer")
_NONE = ValueSource(kind="none")


def extract_model(
    command: click.Command,
    *,
    prog_name: str | None = None,
) -> CompletionModel:
    """Describe *command* and everything below it as a completion model.

    The program name is, in order: *prog_name*, the name set with
    ``hybrid_completion``, the command's own name, or ``"cli"``.
    """

    config = get_hybrid_config(command)
    configured_name = config.prog_name if config is not None else None
    resolved = prog_name or configured_name or command.name or "cli"
    root = _build_node(command, resolved, None, itertools.count(1))
    return CompletionModel(
        prog_name=resolved,
        complete_var=completion_var(resolved),
        fallback_command=config.fallback_command if config is not None else None,
        root=root,
    )


def _build_node(
    command: click.Command,
    name: str,
    parent: click.Context | None,
    ids: Iterator[int],
) -> CommandNode:
    node_id = next(ids)
    group = _is_group(command)
    help_text = ""
    params: tuple[Param, ...] = ()
    children: list[CommandNode] = []
    opaque: str | None

    try:
        help_text = command.get_short_help_str()
        ctx = _make_context(command, name, parent)
        click_params = command.get_params(ctx)
        opaque = _opaque_reason(command, ctx, click_params, group=group)
        if opaque is None:
            shared = _shared_names(click_params)
            params = tuple(_build_param(param, ctx, shared) for param in click_params)
            if group:
                children = _build_children(cast(click.Group, command), ctx, ids)
    except ModelError:
        # A marked type that returns something other than strings is a mistake
        # in the application, not a node the script should give up on.
        raise
    except Exception as error:
        # M1: a node that cannot be inspected is left to the application.
        opaque = f"cannot be inspected ({type(error).__name__}: {error})"
        params = ()
        children = []

    return CommandNode(
        id=node_id,
        name=name,
        help=help_text,
        hidden=bool(command.hidden),
        group=group,
        dynamic_commands=group and has_dynamic_commands(command),
        opaque=opaque,
        params=params,
        commands=tuple(children),
    )


def _build_children(
    group: click.Group,
    ctx: click.Context,
    ids: Iterator[int],
) -> list[CommandNode]:
    children: list[CommandNode] = []
    for name in dict.fromkeys(group.list_commands(ctx)):
        subcommand = group.get_command(ctx, name)
        if subcommand is None:
            continue
        children.append(_build_node(subcommand, name, ctx, ids))
    return children


def _make_context(
    command: click.Command,
    name: str,
    parent: click.Context | None,
) -> click.Context:
    """Create the context Click would create for *command*, without parsing."""

    settings = dict(command.context_settings)
    settings.setdefault("resilient_parsing", True)
    return command.context_class(command, info_name=name, parent=parent, **settings)


def _is_group(command: click.Command) -> bool:
    # Duck-typed so that Click 8.1's ``MultiCommand`` counts as well.
    return callable(getattr(command, "list_commands", None)) and callable(
        getattr(command, "get_command", None)
    )


def _is_stock(obj: object, method: str, module: str) -> bool:
    """Return whether ``type(obj).method`` is Click's own implementation."""

    func = getattr(type(obj), method, None)
    return getattr(func, "__module__", None) == module


def _opaque_reason(
    command: click.Command,
    ctx: click.Context,
    params: list[click.Parameter],
    *,
    group: bool,
) -> str | None:
    """Return why the walk cannot mirror Click for this command (M1), if so."""

    if not _is_stock(command, "shell_complete", "click.core"):
        return "command overrides shell_complete"
    if group and getattr(command, "chain", False):
        return "chained group"
    if ctx.token_normalize_func is not None:
        return "context sets token_normalize_func"
    if ctx.ignore_unknown_options:
        return "context sets ignore_unknown_options"
    # Click's default: commands take options anywhere, groups only before
    # the subcommand name.
    if ctx.allow_interspersed_args != (not group):
        return "context changes allow_interspersed_args"

    names = Counter(param.name for param in params)
    for param in params:
        if isinstance(param, click.Argument):
            if group:
                return "group declares arguments"
            if names[param.name] > 1:
                return f"parameter name {param.name!r} is shared with an argument"
        for opt in (*param.opts, *param.secondary_opts):
            if isinstance(param, click.Option) and not opt.startswith("-"):
                return f"option name {opt!r} does not start with '-'"
    return None


def _shared_names(params: list[click.Parameter]) -> frozenset[str | None]:
    names = Counter(param.name for param in params)
    return frozenset(name for name, count in names.items() if count > 1)


def _build_param(
    param: click.Parameter,
    ctx: click.Context,
    shared: frozenset[str | None],
) -> Param:
    name = param.name or ""

    if not isinstance(param, click.Option):
        return Param(
            name=name,
            kind="argument",
            nargs=param.nargs,
            value=_value_source(param, ctx),
        )

    takes_value = not (param.is_flag or param.count)
    arity: Arity
    if param.name in shared or getattr(param, "_flag_needs_value", False):
        # M2: feature switches and options whose value may be omitted.
        arity = "irregular"
    elif takes_value:
        arity = "value"
    else:
        arity = "flag"

    # Every option keeps the order Click declares it in, except the help
    # option: Click builds its names from a set, so that order changes between
    # processes and would make two runs emit different scripts.
    opts = param.opts
    if set(opts) <= set(ctx.help_option_names):
        opts = [name for name in ctx.help_option_names if name in opts]

    return Param(
        name=name,
        kind="option",
        opts=tuple(opts),
        secondary_opts=tuple(param.secondary_opts),
        help=param.help or None,
        hidden=bool(param.hidden),
        multiple=bool(param.multiple),
        arity=arity,
        nargs=param.nargs if takes_value else 0,
        value=_value_source(param, ctx) if takes_value else _NONE,
    )


def _value_source(param: click.Parameter, ctx: click.Context) -> ValueSource:
    """Classify how Click completes the values of *param* (M3)."""

    # A callback on the parameter itself is the author's last word.
    if getattr(param, "_custom_shell_complete", None) is not None:
        return _DEFER

    # M3: a type can name its values up front and keep shell_complete for Click.
    precomputed = precomputed_values_of(param.type)
    if precomputed is not None:
        choices, case_sensitive = precomputed
        if not case_sensitive and not all(choice.isascii() for choice in choices):
            return _DEFER
        return ValueSource(kind="choices", choices=choices, case_sensitive=case_sensitive)

    if not _is_stock(param, "shell_complete", "click.core"):
        return _DEFER
    if not _is_stock(param.type, "shell_complete", "click.types"):
        return _DEFER

    try:
        items = param.type.shell_complete(ctx, param, "")
    except Exception:
        return _DEFER

    if not items:
        return _NONE

    kinds = {item.type for item in items}
    if kinds == {"plain"} and all(item.help is None for item in items):
        choices = tuple(str(item.value) for item in items)
        case_sensitive = bool(getattr(param.type, "case_sensitive", True))
        if not case_sensitive and not all(choice.isascii() for choice in choices):
            return _DEFER
        return ValueSource(kind="choices", choices=choices, case_sensitive=case_sensitive)
    if len(items) == 1 and kinds == {"file"}:
        return ValueSource(kind="files")
    if len(items) == 1 and kinds == {"dir"}:
        return ValueSource(kind="dirs")
    return _DEFER
