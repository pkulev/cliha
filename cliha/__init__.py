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
from cliha.extract import extract_model
from cliha.model import CommandNode, CompletionModel, ModelError, Param, ValueSource


__all__ = [
    "CommandNode",
    "CompletionModel",
    "DynamicCompletionConfig",
    "HybridConfig",
    "ModelError",
    "Param",
    "ValueSource",
    "dynamic_commands",
    "dynamic_completion",
    "emit_completion_script",
    "extract_model",
    "get_hybrid_shells",
    "get_parameter_shell_complete",
    "hybrid_completion",
    "is_dynamic_completion",
    "is_dynamic_parameter",
    "resolve_hybrid_config",
]
