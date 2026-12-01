"""Write the zsh completion script: tables, runtime, registration."""

from __future__ import annotations

from collections.abc import Sequence

from cliha.emit._render import header, load_runtime, numbers, sh_quote, wrap
from cliha.emit._tables import Tables


_REGISTRATION = """\
if [[ ${zsh_eval_context[-1]} == loadautofunc ]]; then
    # Autoloaded from fpath: this file is the body of the completion function.
    # Replace that body, so that the tables above are loaded only once.
    functions[${funcstack[1]}]='%(prefix)s_complete "$@"'
    %(prefix)s_complete "$@"
elif (( ${+functions[compdef]} )); then
    compdef %(prefix)s_complete %(prog_name)s
else
    print -u2 -r -- "cliha: completion for "%(prog_name)s" needs compinit to be run first"
fi"""


def emit_zsh(tables: Tables) -> str:
    prefix = tables.prefix

    def scalar(name: str, value: str) -> list[str]:
        return [f"typeset -g {prefix}_{name}={sh_quote(value)}"]

    def array(name: str, values: Sequence[str]) -> list[str]:
        return [
            f"typeset -ga {prefix}_{name}",
            *wrap(f"{prefix}_{name}=(", values, ")", tight=True),
        ]

    def mapping(name: str, keys: Sequence[str], values: Sequence[str]) -> list[str]:
        pairs = [f"{sh_quote(key)} {value}" for key, value in zip(keys, values, strict=True)]
        return [
            f"typeset -gA {prefix}_{name}",
            *wrap(f"{prefix}_{name}=(", pairs, ")", tight=True),
        ]

    def strings(values: Sequence[str]) -> list[str]:
        return [sh_quote(value) for value in values]

    lines = [
        f"#compdef {tables.prog_name}",
        *header(tables.prog_name, "zsh"),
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
        *array("ch", strings(tables.cmd_helps)),
        *array("os", numbers(tables.optl_start)),
        *array("on", strings(tables.optl_names)),
        *array("oh", strings(tables.optl_helps)),
        *array("op", numbers(tables.optl_params)),
        *array("as", numbers(tables.arg_start)),
        *array("ap", numbers(tables.arg_params)),
        *array("an", numbers(tables.arg_nargs)),
        *array("pf", strings(tables.param_flags)),
        *array("vs", numbers(tables.choice_start)),
        *array("vv", strings(tables.choice_values)),
        *array("vk", strings(tables.choice_keys)),
        "",
        load_runtime("zsh", prefix).rstrip("\n"),
        "",
        _REGISTRATION % {"prefix": prefix, "prog_name": sh_quote(tables.prog_name)},
    ]
    return "\n".join(lines) + "\n"
