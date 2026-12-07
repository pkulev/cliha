"""Public API surface for hybrid completion integration."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import TYPE_CHECKING, Any, TypeVar, cast

from cliha._markers import (
    get_dynamic_config,
    get_hybrid_config,
    mark_dynamic_commands,
    mark_precomputed_values,
    set_dynamic_config,
    set_hybrid_config,
)
from cliha.config import DynamicCompletionConfig, HybridConfig


if TYPE_CHECKING:
    import click
    from click.shell_completion import CompletionItem

Decorated = TypeVar("Decorated")

ShellCompleteCallback = Callable[
    ["click.Context", "click.Parameter", str],
    Iterable["CompletionItem | str"],
]


def hybrid_completion(
    config: HybridConfig | None = None,
    /,
    *,
    prog_name: str | None = None,
    fallback_command: str | None = None,
) -> Callable[[Decorated], Decorated]:
    """Configure hybrid completion for a Click command or group.

    Apply above ``@click.command`` / ``@click.group`` so the decorator receives
    the final ``click.Command`` instance::

        @hybrid_completion(prog_name="mycli")
        @click.group()
        def cli() -> None:
            ...
    """

    base = config or HybridConfig()
    resolved = HybridConfig(
        prog_name=prog_name if prog_name is not None else base.prog_name,
        fallback_command=(
            fallback_command if fallback_command is not None else base.fallback_command
        ),
    )

    def decorator(command: Decorated) -> Decorated:
        set_hybrid_config(cast(Any, command), resolved)
        return command

    return decorator


def precomputed_values(
    method: Decorated | None = None,
    *,
    case_sensitive: bool = True,
) -> Decorated | Callable[[Decorated], Decorated]:
    """Mark a method of a Click parameter type as its static choice list.

    Extraction calls the method on the type and records the strings it returns
    as choices, so the script completes them without asking the application.
    The type keeps its ``shell_complete`` for Click's own completion. The list
    is a snapshot taken while the model is built, in the order the method
    returns it; the script keeps the values that start with what was typed::

        class TopicType(click.ParamType):
            @precomputed_values
            def completion_values(self) -> list[str]:
                return list(TOPICS)

    A subclass inherits the method. Overriding the method without the marker
    drops the static list. A ``shell_complete`` callback set on the parameter
    itself still asks the application.
    """

    def mark(fn: Decorated) -> Decorated:
        mark_precomputed_values(fn, case_sensitive=case_sensitive)
        return fn

    if method is not None:
        return mark(method)
    return mark


def dynamic_commands(group: Decorated) -> Decorated:
    """Mark a Click group whose set of commands is not fixed.

    Use it on groups that load commands at run time (plugins, lazy loading
    from disk) or accept names they do not list (aliases, prefixes). The
    completion script then asks the application for that group's command
    names instead of trusting the list it was generated with::

        @dynamic_commands
        @click.group(cls=PluginGroup)
        def cli() -> None:
            ...

    It also works on a group defined elsewhere: ``dynamic_commands(their_cli)``.
    """

    if not callable(getattr(group, "list_commands", None)):
        msg = f"dynamic_commands expects a Click group, got {type(group).__name__}"
        raise TypeError(msg)
    mark_dynamic_commands(cast(Any, group))
    return group


def dynamic_completion(
    callback: ShellCompleteCallback,
    /,
    *,
    config: DynamicCompletionConfig | None = None,
    name: str | None = None,
    help: str | None = None,
) -> ShellCompleteCallback:
    """Wrap a Click ``shell_complete`` callback as an explicit dynamic resolver.

    Use as the ``shell_complete`` value on options and arguments whose values
    must be resolved at completion time::

        @click.option("--user", shell_complete=dynamic_completion(list_users))
        def cmd(user: str) -> None:
            ...
    """

    base = config or DynamicCompletionConfig()
    resolved = DynamicCompletionConfig(
        name=name if name is not None else base.name,
        help=help if help is not None else base.help,
    )

    def wrapped(
        ctx: click.Context,
        param: click.Parameter,
        incomplete: str,
    ) -> list[CompletionItem | str]:
        return list(callback(ctx, param, incomplete))

    set_dynamic_config(wrapped, resolved)
    return wrapped


def resolve_hybrid_config(
    command: click.Command,
    *,
    ctx: click.Context | None = None,
) -> HybridConfig:
    """Return the nearest hybrid config for a command, or library defaults.

    When *ctx* is provided, walk the Click context parent chain so subcommands can
    inherit configuration from ancestor groups.
    """

    current: click.Context | None = ctx
    while current is not None:
        config = get_hybrid_config(current.command)
        if config is not None:
            return config
        current = current.parent

    return get_hybrid_config(command) or HybridConfig()


def is_dynamic_completion(target: object) -> bool:
    """Return whether *target* is marked as a dynamic completion resolver."""

    return get_dynamic_config(target) is not None


def get_parameter_shell_complete(
    param: click.Parameter,
) -> ShellCompleteCallback | None:
    """Return the custom ``shell_complete`` callback registered on a parameter."""

    custom = getattr(param, "_custom_shell_complete", None)
    if custom is None:
        return None
    return cast(ShellCompleteCallback, custom)


def is_dynamic_parameter(param: click.Parameter) -> bool:
    """Return whether a Click parameter uses an explicit dynamic resolver."""

    custom = get_parameter_shell_complete(param)
    return custom is not None and is_dynamic_completion(custom)
