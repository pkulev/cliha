"""Public package interface for cliha."""

from cliha.api import (
    dynamic_commands,
    dynamic_completion,
    get_parameter_shell_complete,
    hybrid_completion,
    is_dynamic_completion,
    is_dynamic_parameter,
    precomputed_values,
    resolve_hybrid_config,
)
from cliha.config import DynamicCompletionConfig, HybridConfig
from cliha.emit import emit_completion_script
from cliha.extract import extract_model
from cliha.model import CommandNode, CompletionModel, ModelError, Param, ValueSource
from cliha.resolve import (
    Answer,
    Candidate,
    Candidates,
    Defer,
    Dirs,
    Files,
    Nothing,
    Resolution,
    explain,
    resolve,
)


__all__ = [
    "Answer",
    "Candidate",
    "Candidates",
    "CommandNode",
    "CompletionModel",
    "Defer",
    "Dirs",
    "DynamicCompletionConfig",
    "Files",
    "HybridConfig",
    "ModelError",
    "Nothing",
    "Param",
    "Resolution",
    "ValueSource",
    "dynamic_commands",
    "dynamic_completion",
    "emit_completion_script",
    "explain",
    "extract_model",
    "get_parameter_shell_complete",
    "hybrid_completion",
    "is_dynamic_completion",
    "is_dynamic_parameter",
    "precomputed_values",
    "resolve",
    "resolve_hybrid_config",
]
