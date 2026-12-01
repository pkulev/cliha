"""Write the fish completion script: tables, runtime, registration."""

from __future__ import annotations

from collections.abc import Sequence

from cliha.emit._render import fish_quote, header, load_runtime, numbers, wrap
from cliha.emit._tables import Tables


def emit_fish(tables: Tables) -> str:
    prefix = tables.prefix

    def table(name: str, values: Sequence[str]) -> list[str]:
        return wrap(f"set -g {prefix}_{name}", values, continuation=" \\")

    def strings(values: Sequence[str]) -> list[str]:
        return [fish_quote(value) for value in values]

    def listing(names: Sequence[str], helps: Sequence[str]) -> list[str]:
        # What fish shows: the value, a tab, and its description.
        return strings(
            [f"{name}\t{help}" if help else name for name, help in zip(names, helps, strict=True)]
        )

    lines = [
        *header(tables.prog_name, "fish"),
        "",
        *table("name", strings([tables.prog_name])),
        *table("var", strings([tables.complete_var])),
        *table("cmd", strings([tables.fallback_command])),
        *table("nf", strings(tables.node_flags)),
        *table("nm", numbers(tables.node_maxn)),
        *table("sk", strings(tables.sub_keys)),
        *table("sv", numbers(tables.sub_ids)),
        *table("ok", strings(tables.opt_keys)),
        *table("oa", list(tables.opt_arity)),
        *table("oq", numbers(tables.opt_param)),
        *table("ow", numbers(tables.opt_nargs)),
        *table("cs", numbers(tables.cmd_start)),
        *table("cl", listing(tables.cmd_names, tables.cmd_helps)),
        *table("os", numbers(tables.optl_start)),
        *table("ol", listing(tables.optl_names, tables.optl_helps)),
        *table("op", numbers(tables.optl_params)),
        *table("as", numbers(tables.arg_start)),
        *table("ap", numbers(tables.arg_params)),
        *table("an", numbers(tables.arg_nargs)),
        *table("pf", strings(tables.param_flags)),
        *table("vs", numbers(tables.choice_start)),
        *table("vv", strings(tables.choice_values)),
        "",
        load_runtime("fish", prefix).rstrip("\n"),
        "",
        f"complete --no-files --command {fish_quote(tables.prog_name)}"
        f" --arguments '({prefix}_complete)'",
    ]
    return "\n".join(lines) + "\n"
