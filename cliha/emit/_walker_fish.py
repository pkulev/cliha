"""Generated fish walker helpers for static completion."""

from __future__ import annotations

from cliha.emit._codegen import (
    choice_entries,
    option_lookup_entries,
    shell_node_key,
    shell_quote,
    subcommand_path,
)
from cliha.metadata import HybridMetadata
from cliha.static_index import ROOT_PATH_KEY, StaticNode, build_static_index, path_key


def emit_fish_walker_helpers(metadata: HybridMetadata, static_func: str) -> str:
    subcommands_by_key = _subcommands_by_key(metadata)
    lines: list[str] = [
        f"function {static_func}",
        "    set -l args $argv",
        "    set -l incomplete $args[-1]",
        "    set -e args[-1]",
        f'    set -l path "{ROOT_PATH_KEY}"',
        '    set -l pending ""',
        "    set -l index 1",
        "    while test $index -le (count $args)",
        "        set -l token $args[$index]",
        '        if test -n "$pending"',
        '            set pending ""',
        "            set index (math $index + 1)",
        "            continue",
        "        end",
        '        if string match -q -- "-*" $token',
        "            set -l opt_name (_cliha_opt_name $path $token)",
        '            if test -n "$opt_name"; and _cliha_opt_takes_value $path $token',
        "                set pending $opt_name",
        "            end",
        "            set index (math $index + 1)",
        "            continue",
        "        end",
        "        if _cliha_has_subcommand $path $token",
        "            set path (_cliha_sub_path $path $token)",
        "            set index (math $index + 1)",
        "            continue",
        "        end",
        "        set index (math $index + 1)",
        "    end",
        '    if test -n "$pending"',
        "        _cliha_emit_choices $path $pending $incomplete",
        "        and return 0",
        "        return 1",
        "    end",
        '    if string match -q -- "-*" $incomplete',
        "        _cliha_emit_opts $path $incomplete",
        "        and return 0",
        "        return 1",
        "    end",
        "    if _cliha_has_any_subcommand $path",
        "        _cliha_emit_subcmds $path $incomplete",
        "        and return 0",
        "        return 1",
        "    end",
        "    return 1",
        "end",
        "",
        "function _cliha_has_any_subcommand",
        "    switch $argv[1]",
    ]

    for key, subcommands in subcommands_by_key.items():
        if subcommands:
            lines.append(f"        case {shell_quote(key)}")
            lines.append("            return 0")

    lines.extend(
        [
            "    end",
            "    return 1",
            "end",
            "",
            "function _cliha_has_subcommand",
            "    switch $argv[1]",
        ]
    )

    for key, subcommands in subcommands_by_key.items():
        quoted = " ".join(shell_quote(name) for name in subcommands)
        lines.append(f"        case {shell_quote(key)}")
        lines.append(f"            contains -- $argv[2] {quoted}")
        lines.append("            return $status")

    lines.extend(
        [
            "    end",
            "    return 1",
            "end",
            "",
            "function _cliha_sub_path",
            "    switch $argv[1]:$argv[2]",
        ]
    )

    for command in metadata.commands:
        key = path_key(command.path)
        for subcommand in command.subcommands:
            child = shell_node_key(subcommand_path(key, subcommand))
            lines.append(f"        case {shell_quote(f'{shell_node_key(key)}:{subcommand}')}")
            lines.append(f"            echo {shell_quote(child)}")
            lines.append("            return")

    lines.extend(
        [
            "    end",
            "    echo $argv[1]",
            "end",
            "",
            "function _cliha_opt_name",
            "    switch $argv[1]:$argv[2]",
        ]
    )

    for key, opt, param in option_lookup_entries(metadata):
        shell_key = shell_node_key(key)
        lines.append(f"        case {shell_quote(f'{shell_key}:{opt}')}")
        lines.append(f"            echo {shell_quote(param.name)}")
        lines.append("            return")

    lines.extend(
        ["    end", "end", "", "function _cliha_opt_takes_value", "    switch $argv[1]:$argv[2]"]
    )

    for key, opt, param in option_lookup_entries(metadata):
        if param.takes_value:
            shell_key = shell_node_key(key)
            lines.append(f"        case {shell_quote(f'{shell_key}:{opt}')}")
            lines.append("            return 0")

    lines.extend(
        [
            "    end",
            "    return 1",
            "end",
            "",
            "function _cliha_emit_subcmds",
            "    set -l key $argv[1]",
            "    set -l prefix $argv[2]",
            "    set -l values",
            "    switch $key",
        ]
    )

    for key, node in _nodes(metadata):
        if node.subcommands:
            quoted = " ".join(shell_quote(name) for name in node.subcommands)
            lines.append(f"        case {shell_quote(shell_node_key(key))}")
            lines.append(f"            set values {quoted}")

    lines.extend(
        [
            *_emit_fish_prefix_filter(),
            "",
            "function _cliha_emit_opts",
            "    set -l key $argv[1]",
            "    set -l prefix $argv[2]",
            "    set -l values",
            "    switch $key",
        ]
    )

    for key, node in _nodes(metadata):
        opts = [opt for param in node.options for opt in param.opts]
        if opts:
            quoted = " ".join(shell_quote(opt) for opt in opts)
            lines.append(f"        case {shell_quote(shell_node_key(key))}")
            lines.append(f"            set values {quoted}")

    lines.extend(
        [
            *_emit_fish_prefix_filter(),
            "",
            "function _cliha_emit_choices",
            "    switch $argv[1]:$argv[2]",
        ]
    )

    for key, name, choices in choice_entries(metadata):
        quoted = " ".join(shell_quote(choice) for choice in choices)
        lines.append(f"        case {shell_quote(f'{shell_node_key(key)}:{name}')}")
        lines.append("            set -l prefix $argv[3]")
        lines.append(f"            set -l values {quoted}")
        lines.append("            set reply")
        lines.append("            for item in $values")
        lines.append('                if string match -q -- "$prefix*" $item')
        lines.append("                    set -a reply $item")
        lines.append("                end")
        lines.append("            end")
        lines.append("            test (count $reply) -gt 0")
        lines.append("            return $status")

    lines.extend(["    end", "    return 1", "end"])
    return "\n".join(lines)


def _emit_fish_prefix_filter() -> list[str]:
    return [
        "    end",
        "    set reply",
        "    for item in $values",
        '        if string match -q -- "$prefix*" $item',
        "            set -a reply $item",
        "        end",
        "    end",
        "    test (count $reply) -gt 0",
        "end",
    ]


def _subcommands_by_key(metadata: HybridMetadata) -> dict[str, tuple[str, ...]]:
    grouped: dict[str, tuple[str, ...]] = {}
    for command in metadata.commands:
        key = shell_node_key(path_key(command.path))
        if command.subcommands:
            grouped[key] = command.subcommands
    return grouped


def _nodes(metadata: HybridMetadata) -> list[tuple[str, StaticNode]]:
    index = build_static_index(metadata)
    return sorted(index.nodes.items())
