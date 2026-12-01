"""Internal marker attribute names and accessors."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast

from cliha.config import DynamicCompletionConfig, HybridConfig


if TYPE_CHECKING:
    import click

HYBRID_CONFIG_ATTR = "__cliha_hybrid_config__"
DYNAMIC_CONFIG_ATTR = "__cliha_dynamic_config__"
DYNAMIC_COMMANDS_ATTR = "__cliha_dynamic_commands__"


def set_hybrid_config(command: click.Command, config: HybridConfig) -> None:
    cast(Any, command).__cliha_hybrid_config__ = config


def get_hybrid_config(command: click.Command) -> HybridConfig | None:
    marker = getattr(command, HYBRID_CONFIG_ATTR, None)
    if marker is None:
        return None
    if not isinstance(marker, HybridConfig):
        msg = f"Invalid hybrid config marker on {command.name!r}"
        raise TypeError(msg)
    return marker


def set_dynamic_config(target: object, config: DynamicCompletionConfig) -> None:
    cast(Any, target).__cliha_dynamic_config__ = config


def get_dynamic_config(target: object) -> DynamicCompletionConfig | None:
    marker = getattr(target, DYNAMIC_CONFIG_ATTR, None)
    if marker is None:
        return None
    if not isinstance(marker, DynamicCompletionConfig):
        msg = f"Invalid dynamic config marker on {target!r}"
        raise TypeError(msg)
    return marker


def mark_dynamic_commands(group: click.Command) -> None:
    cast(Any, group).__cliha_dynamic_commands__ = True


def has_dynamic_commands(group: click.Command) -> bool:
    return getattr(group, DYNAMIC_COMMANDS_ATTR, False) is True
