"""Configuration models for hybrid completion."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class HybridConfig:
    """Configuration for hybrid completion on a Click command or group."""

    #: Executable name the completion script is registered for.
    prog_name: str | None = None
    #: Executable called when the script defers to the application.
    fallback_command: str | None = None


@dataclass(frozen=True, slots=True)
class DynamicCompletionConfig:
    """Configuration for a parameter resolved at completion runtime."""

    name: str | None = None
    help: str | None = None
