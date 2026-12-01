"""Resolve installed console script entry points for Click factories."""

from __future__ import annotations

import importlib.metadata
import shutil
import sysconfig
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ConsoleScript:
    """An installed ``[project.scripts]`` console entry point."""

    name: str
    target: str


def iter_console_scripts() -> tuple[ConsoleScript, ...]:
    """Return all installed console script entry points."""

    selected = importlib.metadata.entry_points().select(group="console_scripts")
    return tuple(ConsoleScript(name=ep.name, target=ep.value) for ep in selected)


def find_console_scripts_for_factory(factory: str) -> tuple[ConsoleScript, ...]:
    """Return console scripts whose target matches *factory* (``module:attr``)."""

    normalized = _normalize_factory(factory)
    return tuple(
        script
        for script in iter_console_scripts()
        if _normalize_factory(script.target) == normalized
    )


def resolve_prog_name(
    factory: str,
    command_name: str | None,
    *,
    explicit: str | None = None,
    from_config: str | None = None,
) -> str:
    """Pick the executable name used in generated completion scripts.

    Resolution order:
    1. explicit CLI ``--prog-name``
    2. ``HybridConfig.prog_name`` from the decorated command
    3. a unique matching ``[project.scripts]`` console entry point
    4. the Click command name, or ``"cli"``
    """

    if explicit is not None:
        return explicit
    if from_config is not None:
        return from_config

    scripts = find_console_scripts_for_factory(factory)
    if len(scripts) == 1:
        return scripts[0].name
    if len(scripts) > 1:
        for script in scripts:
            if script.name == command_name:
                return script.name

    if command_name:
        return command_name
    return "cli"


def resolve_console_script_path(script_name: str) -> str | None:
    """Return the filesystem path of an installed console script, if any.

    The scripts directory of the running environment is searched first, so a
    script installed in a virtual environment is found whether or not the
    environment is activated; ``PATH`` comes second.
    """

    scripts_dir = sysconfig.get_path("scripts")
    if scripts_dir:
        found = shutil.which(script_name, path=scripts_dir)
        if found is not None:
            return found
    return shutil.which(script_name)


def _normalize_factory(factory: str) -> str:
    return factory.strip()
