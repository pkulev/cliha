"""Write the bash completion script: tables, runtime, registration."""

from __future__ import annotations

from collections.abc import Sequence

from cliha.emit._render import header, load_runtime, numbers, sh_quote, wrap
from cliha.emit._tables import Tables


_VERSION_GUARD = """\
if [[ -z ${BASH_VERSINFO-} ]] ||
    ((BASH_VERSINFO[0] < 4 || (BASH_VERSINFO[0] == 4 && BASH_VERSINFO[1] < 4))); then
    return 0
fi"""


def emit_bash(tables: Tables) -> str:
    prefix = tables.prefix

    def scalar(name: str, value: str) -> list[str]:
        return [f"{prefix}_{name}={sh_quote(value)}"]

    def array(name: str, values: Sequence[str]) -> list[str]:
        # Index 0 is padding: every table is 1-based.
        return wrap(f"declare -ga {prefix}_{name}=(", ["''", *values], ")", tight=True)

    def mapping(name: str, keys: Sequence[str], values: Sequence[str]) -> list[str]:
        pairs = [f"[{sh_quote(key)}]={value}" for key, value in zip(keys, values, strict=True)]
        return wrap(f"declare -gA {prefix}_{name}=(", pairs, ")", tight=True)

    def strings(values: Sequence[str]) -> list[str]:
        return [sh_quote(value) for value in values]

    lines = [
        *header(tables.prog_name, "bash"),
        "# shellcheck shell=bash",
        "",
        "# The script needs bash 4.4; older shells keep their default completion.",
        _VERSION_GUARD,
        "",
        *scalar("name", tables.prog_name),
        *scalar("var", tables.complete_var),
        *scalar("cmd", tables.fallback_command),
        *array("nf", strings(tables.node_flags)),
        *array("nm", numbers(tables.node_maxn)),
        *mapping("sub", tables.sub_keys, numbers(tables.sub_ids)),
        *mapping("opt", tables.opt_keys, tables.opt_codes),
        *array("cs", numbers(tables.cmd_start)),
        *array("cn", strings(tables.cmd_names)),
        *array("os", numbers(tables.optl_start)),
        *array("on", strings(tables.optl_names)),
        *array("op", numbers(tables.optl_params)),
        *array("as", numbers(tables.arg_start)),
        *array("ap", numbers(tables.arg_params)),
        *array("an", numbers(tables.arg_nargs)),
        *array("pf", strings(tables.param_flags)),
        *array("vs", numbers(tables.choice_start)),
        *array("vv", strings(tables.choice_values)),
        *array("vk", strings(tables.choice_keys)),
        "",
        load_runtime("bash", prefix).rstrip("\n"),
        "",
        f"complete -o nosort -F {prefix}_complete {sh_quote(tables.prog_name)}",
    ]
    return "\n".join(lines) + "\n"
