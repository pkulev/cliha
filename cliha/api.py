"""Public API surface for hybrid completion integration."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import TYPE_CHECKING, Any, TypeVar, cast, overload

from cliha._markers import (
    get_dynamic_config,
    get_hybrid_config,
    mark_dynamic_commands,
    set_dynamic_config,
    set_hybrid_config,
)
from cliha.config import DynamicCompletionConfig, HybridConfig, ShellName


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
    shells: Iterable[ShellName] | None = None,
    static_mode: bool | None = None,
    dynamic_mode: bool | None = None,
    prog_name: str | None = None,
    cache_version: str | None = None,
    fallback_command: str | None = None,
    completion_timeout_s: float | None = None,
    max_suggestions: int | None = None,
) -> Callable[[Decorated], Decorated]:
    """Decorate a Click command or group for hybrid completion.

    Apply above ``@click.command`` / ``@click.group`` so the decorator receives
    the final ``click.Command`` instance::

        @hybrid_completion(shells=("bash", "zsh"))
        @click.group()
        def cli() -> None:
            ...
    """

    resolved = _resolve_hybrid_config(
        config,
        shells=shells,
        static_mode=static_mode,
        dynamic_mode=dynamic_mode,
        prog_name=prog_name,
        cache_version=cache_version,
        fallback_command=fallback_command,
        completion_timeout_s=completion_timeout_s,
        max_suggestions=max_suggestions,
    )

    def decorator(command: Decorated) -> Decorated:
        set_hybrid_config(cast(Any, command), resolved)
        return command

    return decorator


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

    resolved = _resolve_dynamic_config(config, name=name, help=help)

    def wrapped(
        ctx: click.Context,
        param: click.Parameter,
        incomplete: str,
    ) -> list[CompletionItem | str]:
        return list(callback(ctx, param, incomplete))

    set_dynamic_config(wrapped, resolved)
    return wrapped


@overload
def resolve_hybrid_config(command: click.Command, *, ctx: None = ...) -> HybridConfig: ...


@overload
def resolve_hybrid_config(command: click.Command, *, ctx: click.Context) -> HybridConfig: ...


def resolve_hybrid_config(
    command: click.Command,
    *,
    ctx: click.Context | None = None,
) -> HybridConfig:
    """Return the nearest hybrid config for a command, or library defaults.

    When *ctx* is provided, walk the Click context parent chain so subcommands can
    inherit configuration from ancestor groups.
    """

    if ctx is not None:
        current_ctx: click.Context | None = ctx
        while current_ctx is not None:
            config = get_hybrid_config(current_ctx.command)
            if config is not None:
                return config
            current_ctx = current_ctx.parent
        return HybridConfig()

    config = get_hybrid_config(command)
    return config if config is not None else HybridConfig()


def get_hybrid_shells(config: HybridConfig) -> Iterable[ShellName]:
    """Return configured shells for integration code paths."""

    return config.enabled_shells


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


def _resolve_hybrid_config(
    config: HybridConfig | None,
    *,
    shells: Iterable[ShellName] | None,
    static_mode: bool | None,
    dynamic_mode: bool | None,
    prog_name: str | None,
    cache_version: str | None,
    fallback_command: str | None,
    completion_timeout_s: float | None,
    max_suggestions: int | None,
) -> HybridConfig:
    base = config or HybridConfig()
    overrides: dict[str, object] = {}

    if shells is not None:
        overrides["enabled_shells"] = tuple(shells)
    if static_mode is not None:
        overrides["static_mode"] = static_mode
    if dynamic_mode is not None:
        overrides["dynamic_mode"] = dynamic_mode
    if prog_name is not None:
        overrides["prog_name"] = prog_name
    if cache_version is not None:
        overrides["cache_version"] = cache_version
    if fallback_command is not None:
        overrides["fallback_command"] = fallback_command
    if completion_timeout_s is not None:
        overrides["completion_timeout_s"] = completion_timeout_s
    if max_suggestions is not None:
        overrides["max_suggestions"] = max_suggestions

    if not overrides:
        return base

    return HybridConfig(
        enabled_shells=cast(
            tuple[ShellName, ...],
            overrides.get("enabled_shells", base.enabled_shells),
        ),
        static_mode=cast(bool, overrides.get("static_mode", base.static_mode)),
        dynamic_mode=cast(bool, overrides.get("dynamic_mode", base.dynamic_mode)),
        prog_name=cast(str | None, overrides.get("prog_name", base.prog_name)),
        cache_version=cast(str | None, overrides.get("cache_version", base.cache_version)),
        fallback_command=cast(str | None, overrides.get("fallback_command", base.fallback_command)),
        completion_timeout_s=cast(
            float | None,
            overrides.get("completion_timeout_s", base.completion_timeout_s),
        ),
        max_suggestions=cast(int | None, overrides.get("max_suggestions", base.max_suggestions)),
    )


def _resolve_dynamic_config(
    config: DynamicCompletionConfig | None,
    *,
    name: str | None,
    help: str | None,
) -> DynamicCompletionConfig:
    base = config or DynamicCompletionConfig()
    return DynamicCompletionConfig(
        name=name if name is not None else base.name,
        help=help if help is not None else base.help,
    )
