"""Public package interface for cliha."""

from cliha.api import (
    dynamic_commands,
    dynamic_completion,
    get_hybrid_shells,
    get_parameter_shell_complete,
    hybrid_completion,
    is_dynamic_completion,
    is_dynamic_parameter,
    resolve_hybrid_config,
)
from cliha.config import DynamicCompletionConfig, HybridConfig
from cliha.emit import emit_completion_script
from cliha.extract import extract_hybrid_metadata
from cliha.metadata import CommandSpec, HybridMetadata, ParameterSpec
from cliha.resolve import resolve_static_completions
from cliha.static_index import StaticIndex, build_static_index


__all__ = [
    "CommandSpec",
    "DynamicCompletionConfig",
    "HybridConfig",
    "HybridMetadata",
    "ParameterSpec",
    "StaticIndex",
    "build_static_index",
    "dynamic_commands",
    "dynamic_completion",
    "emit_completion_script",
    "extract_hybrid_metadata",
    "get_hybrid_shells",
    "get_parameter_shell_complete",
    "hybrid_completion",
    "is_dynamic_completion",
    "is_dynamic_parameter",
    "resolve_hybrid_config",
    "resolve_static_completions",
]
