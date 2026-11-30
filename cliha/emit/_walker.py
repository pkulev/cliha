"""Generated shell walker helpers for static completion."""

from __future__ import annotations

from typing import Literal

from cliha.emit._codegen import (
    choice_entries,
    option_lookup_entries,
    shell_node_key,
    shell_quote,
    subcommand_path,
)
from cliha.metadata import HybridMetadata
from cliha.static_index import ROOT_PATH_KEY, path_key


ShellDialect = Literal["bash", "zsh"]


def emit_walker_helpers(
    metadata: HybridMetadata,
    static_func: str,
    *,
    reply_array: str,
    dialect: ShellDialect = "bash",
) -> str:
    count_expr = f"((${{#{reply_array}[@]}}))"
    read_helper = _emit_read_helper(dialect)
    static_header = _emit_static_func_header(static_func, dialect)
    walk_loop = _emit_walk_loop(dialect)

    lines: list[str] = [
        read_helper,
        "",
        *static_header,
        f'    local path="{ROOT_PATH_KEY}"',
        '    local pending=""',
        *walk_loop,
        '    if [[ -n "$pending" ]]; then',
        '        _cliha_emit_choices "$path" "$pending" "$incomplete" && return 0',
        "        return 1",
        "    fi",
        '    if [[ "$incomplete" == -* ]]; then',
        '        _cliha_emit_opts "$path" "$incomplete" && return 0',
        "        return 1",
        "    fi",
        '    if _cliha_has_any_subcommand "$path"; then',
        '        _cliha_emit_subcmds "$path" "$incomplete" && return 0',
        "        return 1",
        "    fi",
        "    return 1",
        "}",
        "",
        "_cliha_has_any_subcommand() {",
        '    local key="$1"',
        "    local values",
        '    values="$(_cliha_read "CLIHA_SUBCMDS_${key}")"',
        '    [[ -n "$values" ]]',
        "}",
        "",
        "_cliha_has_subcommand() {",
        '    local key="$1" token="$2"',
        "    local values",
        '    values="$(_cliha_read "CLIHA_SUBCMDS_${key}")"',
        '    [[ " ${values} " == *" ${token} "* ]]',
        "}",
        "",
        "_cliha_sub_path() {",
        '    case "$1:$2" in',
    ]

    for command in metadata.commands:
        key = path_key(command.path)
        for subcommand in command.subcommands:
            child = shell_node_key(subcommand_path(key, subcommand))
            lines.append(
                f"        {shell_quote(f'{key}:{subcommand}')}) echo {shell_quote(child)} ;;"
            )

    lines.extend(
        [
            '        *) echo "$1" ;;',
            "    esac",
            "}",
            "",
            "_cliha_opt_name() {",
            '    case "$1:$2" in',
        ]
    )

    for key, opt, param in option_lookup_entries(metadata):
        shell_key = shell_node_key(key)
        lines.append(
            f"        {shell_quote(f'{shell_key}:{opt}')}) echo {shell_quote(param.name)} ;;"
        )

    lines.extend(
        [
            '        *) echo "" ;;',
            "    esac",
            "}",
            "",
            "_cliha_opt_takes_value() {",
            '    case "$1:$2" in',
        ]
    )

    for key, opt, param in option_lookup_entries(metadata):
        if param.takes_value:
            shell_key = shell_node_key(key)
            lines.append(f"        {shell_quote(f'{shell_key}:{opt}')}) return 0 ;;")

    lines.extend(
        [
            "        *) return 1 ;;",
            "    esac",
            "}",
            "",
            *_emit_prefixed_list_emitter(
                dialect,
                reply_array,
                count_expr,
                var_prefix="CLIHA_SUBCMDS",
                func_name="_cliha_emit_subcmds",
            ),
            "",
            *_emit_prefixed_list_emitter(
                dialect,
                reply_array,
                count_expr,
                var_prefix="CLIHA_OPTS",
                func_name="_cliha_emit_opts",
            ),
            "",
            "_cliha_emit_choices() {",
            '    local key="$1" param="$2" prefix="$3"',
            '    case "${key}:${param}" in',
        ]
    )

    for key, name, choices in choice_entries(metadata):
        shell_key = shell_node_key(key)
        words = " ".join(shell_quote(choice) for choice in choices)
        lines.append(f"        {shell_quote(f'{shell_key}:{name}')})")
        lines.append(f"            local -a values=({words})")
        lines.append("            local item")
        lines.append(f"            {reply_array}=()")
        lines.append('            for item in "${values[@]}"; do')
        lines.append(f'                [[ "$item" == "$prefix"* ]] && {reply_array}+=("$item")')
        lines.append("            done")
        lines.append(f"            {count_expr}")
        lines.append("            ;;")

    lines.extend(["        *) return 1 ;;", "    esac", "}"])
    return "\n".join(lines)


def _emit_prefixed_list_emitter(
    dialect: ShellDialect,
    reply_array: str,
    count_expr: str,
    *,
    var_prefix: str,
    func_name: str,
) -> list[str]:
    read_call = f'_cliha_read "{var_prefix}_${{key}}")'
    if dialect == "zsh":
        return [
            f"{func_name}() {{",
            '    local key="$1" prefix="$2"',
            "    local values items item",
            f'    values="$({read_call}"',
            "    items=(${=values})",
            f"    {reply_array}=()",
            "    for item in $items; do",
            f'        [[ "$item" == "$prefix"* ]] && {reply_array}+=("$item")',
            "    done",
            f"    {count_expr}",
            "}",
        ]
    return [
        f"{func_name}() {{",
        '    local key="$1" prefix="$2"',
        "    local values",
        "    local _cliha_saved_ifs=$IFS",
        "    IFS=' '",
        f'    values="$({read_call}"',
        "    local item",
        f"    {reply_array}=()",
        "    for item in $values; do",
        f'        [[ "$item" == "$prefix"* ]] && {reply_array}+=("$item")',
        "    done",
        "    IFS=$_cliha_saved_ifs",
        f"    {count_expr}",
        "}",
    ]


def _emit_walk_loop(dialect: ShellDialect) -> list[str]:
    if dialect == "zsh":
        return [
            "    local index=1",
            "    while (( index <= ${#args[@]} )); do",
            '        local token="${args[index]}"',
            '        if [[ -n "$pending" ]]; then',
            '            pending=""',
            "            index=$((index + 1))",
            "            continue",
            "        fi",
            '        if [[ "$token" == -* ]]; then',
            "            local opt_name",
            '            opt_name=$(_cliha_opt_name "$path" "$token")',
            '            if [[ -n "$opt_name" ]] && _cliha_opt_takes_value "$path" "$token"; then',
            '                pending="$opt_name"',
            "            fi",
            "            index=$((index + 1))",
            "            continue",
            "        fi",
            '        if _cliha_has_subcommand "$path" "$token"; then',
            '            path=$(_cliha_sub_path "$path" "$token")',
            "            index=$((index + 1))",
            "            continue",
            "        fi",
            "        index=$((index + 1))",
            "    done",
        ]
    return [
        "    local index=0",
        "    while (( index < ${#args[@]} )); do",
        '        local token="${args[index]}"',
        '        if [[ -n "$pending" ]]; then',
        '            pending=""',
        "            index=$((index + 1))",
        "            continue",
        "        fi",
        '        if [[ "$token" == -* ]]; then',
        "            local opt_name",
        '            opt_name=$(_cliha_opt_name "$path" "$token")',
        '            if [[ -n "$opt_name" ]] && _cliha_opt_takes_value "$path" "$token"; then',
        '                pending="$opt_name"',
        "            fi",
        "            index=$((index + 1))",
        "            continue",
        "        fi",
        '        if _cliha_has_subcommand "$path" "$token"; then',
        '            path=$(_cliha_sub_path "$path" "$token")',
        "            index=$((index + 1))",
        "            continue",
        "        fi",
        "        index=$((index + 1))",
        "    done",
    ]


def _emit_static_func_header(static_func: str, dialect: ShellDialect) -> list[str]:
    if dialect == "zsh":
        return [
            f"{static_func}() {{",
            '    [[ "$1" == "--" ]] && shift',
            '    local -a args=("$@")',
            '    local incomplete=""',
            "    if (( ${#args[@]} )); then",
            '        incomplete="${args[-1]}"',
            "        args[-1]=()",
            "    fi",
        ]
    return [
        f"{static_func}() {{",
        '    local -a args=("$@")',
        '    local incomplete="${args[-1]}"',
        "    unset 'args[${#args[@]}-1]'",
    ]


def _emit_read_helper(dialect: ShellDialect) -> str:
    if dialect == "bash":
        return """_cliha_read() {
    local varname="$1"
    printf '%s' "${!varname}"
}"""
    return """_cliha_read() {
    local varname="$1"
    print -r -- ${(P)varname}
}"""
