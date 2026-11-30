"""Static completion index built from extracted metadata."""

from __future__ import annotations

from dataclasses import dataclass

from cliha.metadata import HybridMetadata, ParameterSpec


ROOT_PATH_KEY = "_root_"


@dataclass(frozen=True, slots=True)
class StaticNode:
    """Static completion data for one command path."""

    path_key: str
    subcommands: tuple[str, ...]
    options: tuple[ParameterSpec, ...]


@dataclass(frozen=True, slots=True)
class StaticIndex:
    """Lookup table for static shell completion."""

    prog_name: str
    complete_var: str
    fallback_command: str
    nodes: dict[str, StaticNode]

    def node_for_path(self, path: tuple[str, ...]) -> StaticNode | None:
        return self.nodes.get(path_key(path))


def build_static_index(metadata: HybridMetadata) -> StaticIndex:
    """Create a static completion index from hybrid metadata."""

    prog_name = metadata.hybrid_config.prog_name or metadata.prog_name
    fallback = metadata.hybrid_config.fallback_command or prog_name
    nodes: dict[str, StaticNode] = {}

    for command in metadata.commands:
        key = path_key(command.path)
        visible_subcommands = tuple(
            name
            for name in command.subcommands
            if not _is_hidden_subcommand(metadata, (*command.path, name))
        )
        visible_options = tuple(
            param for param in command.parameters if param.kind == "option" and not param.hidden
        )
        nodes[key] = StaticNode(
            path_key=key,
            subcommands=visible_subcommands,
            options=visible_options,
        )

    return StaticIndex(
        prog_name=prog_name,
        complete_var=completion_var(prog_name),
        fallback_command=fallback,
        nodes=nodes,
    )


def path_key(path: tuple[str, ...]) -> str:
    if not path:
        return ROOT_PATH_KEY
    return "__".join(path)


def completion_var(prog_name: str) -> str:
    safe = prog_name.replace("-", "_").replace(".", "_").upper()
    return f"_{safe}_COMPLETE"


def completion_func_name(prog_name: str) -> str:
    safe = "".join(char if char.isalnum() else "_" for char in prog_name)
    return f"_cliha_{safe}_completion"


def _is_hidden_subcommand(metadata: HybridMetadata, path: tuple[str, ...]) -> bool:
    command = metadata.command_by_path(path)
    return command is not None and command.hidden
