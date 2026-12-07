"""Internal marker attribute names and accessors."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast

from cliha.config import DynamicCompletionConfig, HybridConfig
from cliha.model import ModelError


if TYPE_CHECKING:
    import click

HYBRID_CONFIG_ATTR = "__cliha_hybrid_config__"
DYNAMIC_CONFIG_ATTR = "__cliha_dynamic_config__"
DYNAMIC_COMMANDS_ATTR = "__cliha_dynamic_commands__"
PRECOMPUTED_VALUES_ATTR = "__cliha_precomputed_values__"
PRECOMPUTED_CASE_ATTR = "__cliha_precomputed_case_sensitive__"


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


def mark_precomputed_values(method: object, *, case_sensitive: bool) -> None:
    setattr(method, PRECOMPUTED_VALUES_ATTR, True)
    setattr(method, PRECOMPUTED_CASE_ATTR, case_sensitive)


def _is_precomputed(attr: object) -> bool:
    return getattr(attr, PRECOMPUTED_VALUES_ATTR, False) is True


def precomputed_values_of(param_type: object) -> tuple[tuple[str, ...], bool] | None:
    """Return the static choices of a parameter type, and their case sensitivity.

    The choices come from the most specific method marked with
    ``precomputed_values``. A subclass that overrides that method without the
    marker is not precomputed. ``None`` means the type declares nothing.
    """

    cls = type(param_type)
    marked: list[Any] = []
    seen: set[str] = set()
    for base in cls.__mro__:
        for name, attr in vars(base).items():
            if name in seen or not _is_precomputed(attr):
                continue
            seen.add(name)
            resolved = getattr(cls, name, None)
            if _is_precomputed(resolved):
                marked.append(resolved)

    if not marked:
        return None
    if len(marked) > 1:
        names = ", ".join(getattr(method, "__name__", "?") for method in marked)
        msg = f"{cls.__name__} has more than one precomputed_values method: {names}"
        raise ModelError(msg)

    method = marked[0]
    values = tuple(method(param_type))
    bad = next((value for value in values if not isinstance(value, str)), None)
    if bad is not None:
        msg = (
            f"{cls.__name__}.{getattr(method, '__name__', 'precomputed_values')} "
            f"must return strings, got {type(bad).__name__}"
        )
        raise ModelError(msg)

    case_sensitive = getattr(method, PRECOMPUTED_CASE_ATTR, True)
    return values, case_sensitive is True
