"""Configuration models for hybrid completion."""

from __future__ import annotations

from dataclasses import dataclass


ShellName = str


@dataclass(frozen=True, slots=True)
class HybridConfig:
    """Configuration for hybrid completion on a Click command or group."""

    enabled_shells: tuple[ShellName, ...] = ("bash", "zsh", "fish")
    static_mode: bool = True
    dynamic_mode: bool = True
    prog_name: str | None = None
    cache_version: str | None = None
    fallback_command: str | None = None
    completion_timeout_s: float | None = 2.0
    max_suggestions: int | None = 200


@dataclass(frozen=True, slots=True)
class DynamicCompletionConfig:
    """Configuration for a parameter resolved at completion runtime."""

    name: str | None = None
    help: str | None = None
