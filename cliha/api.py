"""Public API surface for hybrid completion integration."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, TypeVar, cast

from cliha._markers import (
    get_hybrid_config,
    mark_dynamic_commands,
    mark_precomputed_values,
    set_hybrid_config,
)
from cliha.config import HybridConfig


if TYPE_CHECKING:
    import click

Decorated = TypeVar("Decorated")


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


def resolve_hybrid_config(command: click.Command) -> HybridConfig:
    """Return the hybrid config set on *command*, or library defaults."""

    return get_hybrid_config(command) or HybridConfig()
