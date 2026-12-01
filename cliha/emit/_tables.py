"""Flatten a completion model into the lookup tables the shell runtimes read.

The tables are the same for every shell; each emitter only spells them in its
own syntax. All indexes are 1-based, and ``*_start`` tables carry one extra
entry so that the slice of row ``n`` is ``start[n] .. start[n + 1] - 1``.
"""

from __future__ import annotations

from dataclasses import dataclass

from cliha.model import CompletionModel


PLACEHOLDER = "_cliha_PROG"


@dataclass(frozen=True, slots=True)
class Tables:
    """Everything a runtime needs to know about one program."""

    prefix: str
    prog_name: str
    complete_var: str
    fallback_command: str

    #: Per node: ``g`` group, ``d`` dynamic commands, ``x`` opaque.
    node_flags: tuple[str, ...]
    #: Per node: the largest ``nargs`` among its options that take values.
    node_maxn: tuple[int, ...]

    #: ``"<node> <name>"`` to the id of that subcommand (hidden ones too).
    sub_keys: tuple[str, ...]
    sub_ids: tuple[int, ...]

    #: ``"<node> <option name>"`` to arity (``f``, ``v``, ``i``), param id, nargs.
    opt_keys: tuple[str, ...]
    opt_arity: tuple[str, ...]
    opt_param: tuple[int, ...]
    opt_nargs: tuple[int, ...]

    #: Visible subcommands of each node, in listing order.
    cmd_start: tuple[int, ...]
    cmd_names: tuple[str, ...]
    cmd_helps: tuple[str, ...]

    #: Visible option names of each node, in listing order. The param id is 0
    #: for repeatable options, which are offered even after they were seen.
    optl_start: tuple[int, ...]
    optl_names: tuple[str, ...]
    optl_helps: tuple[str, ...]
    optl_params: tuple[int, ...]

    #: Arguments of each node, in declaration order.
    arg_start: tuple[int, ...]
    arg_params: tuple[int, ...]
    arg_nargs: tuple[int, ...]

    #: Per param: ``n`` nothing, ``f`` files, ``d`` dirs, ``x`` defer,
    #: ``c`` choices, ``ci`` case-insensitive choices.
    param_flags: tuple[str, ...]
    choice_start: tuple[int, ...]
    choice_values: tuple[str, ...]
    #: What a choice is matched by: itself, or its lowercase form.
    choice_keys: tuple[str, ...]

    @property
    def opt_codes(self) -> tuple[str, ...]:
        """Option entries packed into one word: ``f<p>``, ``v<p>:<nargs>``, ``i``."""

        codes: list[str] = []
        for arity, param, nargs in zip(self.opt_arity, self.opt_param, self.opt_nargs, strict=True):
            if arity == "f":
                codes.append(f"f{param}")
            elif arity == "v":
                codes.append(f"v{param}:{nargs}")
            else:
                codes.append("i")
        return tuple(codes)


_VALUE_FLAGS = {"none": "n", "files": "f", "dirs": "d", "defer": "x"}
_ARITY_CODES = {"flag": "f", "value": "v", "irregular": "i"}


def function_prefix(prog_name: str) -> str:
    """Return the prefix of every shell name that belongs to *prog_name*.

    The mapping is injective, so two programs never share a name.
    """

    parts: list[str] = []
    for char in prog_name:
        if char.isascii() and char.isalnum():
            parts.append(char)
        elif char == "_":
            parts.append("__")
        elif ord(char) < 0x100:
            parts.append(f"_{ord(char):02x}")
        else:
            parts.append(f"_u{ord(char):06x}")
    return "_cliha_" + "".join(parts)


def one_line(text: str | None) -> str:
    """Collapse help text to a single line."""

    return " ".join((text or "").split())


def build_tables(model: CompletionModel) -> Tables:
    node_flags: list[str] = []
    node_maxn: list[int] = []
    sub: dict[str, int] = {}
    opt: dict[str, tuple[str, int, int]] = {}
    cmd_start: list[int] = []
    cmd_names: list[str] = []
    cmd_helps: list[str] = []
    optl_start: list[int] = []
    optl_names: list[str] = []
    optl_helps: list[str] = []
    optl_params: list[int] = []
    arg_start: list[int] = []
    arg_params: list[int] = []
    arg_nargs: list[int] = []
    param_flags: list[str] = []
    choice_start: list[int] = []
    choice_values: list[str] = []
    choice_keys: list[str] = []

    for expected_id, node in enumerate(model.nodes(), start=1):
        if node.id != expected_id:
            raise ValueError(f"Node ids must be consecutive, got {node.id} at {expected_id}")

        flags = ""
        if node.group:
            flags += "g"
            if node.dynamic_commands:
                flags += "d"
        if node.opaque is not None:
            flags += "x"
        node_flags.append(flags)
        node_maxn.append(
            max((param.nargs for param in node.options if param.arity != "flag"), default=0)
        )

        cmd_start.append(len(cmd_names) + 1)
        for child in node.commands:
            sub[f"{node.id} {child.name}"] = child.id
            if not child.hidden:
                cmd_names.append(child.name)
                cmd_helps.append(one_line(child.help))

        optl_start.append(len(optl_names) + 1)
        arg_start.append(len(arg_params) + 1)
        for param in node.params:
            param_id = len(param_flags) + 1
            source = param.value
            if source.kind == "choices":
                param_flags.append("c" if source.case_sensitive else "ci")
            else:
                param_flags.append(_VALUE_FLAGS[source.kind])
            choice_start.append(len(choice_values) + 1)
            for choice in source.choices:
                choice_values.append(choice)
                choice_keys.append(choice if source.case_sensitive else choice.lower())

            if param.kind == "argument":
                arg_params.append(param_id)
                arg_nargs.append(param.nargs)
                continue

            for name in param.names:
                # Click keeps the last option registered under a name.
                opt[f"{node.id} {name}"] = (_ARITY_CODES[param.arity], param_id, param.nargs)
                if not param.hidden:
                    optl_names.append(name)
                    optl_helps.append(one_line(param.help))
                    optl_params.append(0 if param.multiple else param_id)

    cmd_start.append(len(cmd_names) + 1)
    optl_start.append(len(optl_names) + 1)
    arg_start.append(len(arg_params) + 1)
    choice_start.append(len(choice_values) + 1)

    return Tables(
        prefix=function_prefix(model.prog_name),
        prog_name=model.prog_name,
        complete_var=model.complete_var,
        fallback_command=model.fallback_command or "",
        node_flags=tuple(node_flags),
        node_maxn=tuple(node_maxn),
        sub_keys=tuple(sub),
        sub_ids=tuple(sub.values()),
        opt_keys=tuple(opt),
        opt_arity=tuple(entry[0] for entry in opt.values()),
        opt_param=tuple(entry[1] for entry in opt.values()),
        opt_nargs=tuple(entry[2] for entry in opt.values()),
        cmd_start=tuple(cmd_start),
        cmd_names=tuple(cmd_names),
        cmd_helps=tuple(cmd_helps),
        optl_start=tuple(optl_start),
        optl_names=tuple(optl_names),
        optl_helps=tuple(optl_helps),
        optl_params=tuple(optl_params),
        arg_start=tuple(arg_start),
        arg_params=tuple(arg_params),
        arg_nargs=tuple(arg_nargs),
        param_flags=tuple(param_flags),
        choice_start=tuple(choice_start),
        choice_values=tuple(choice_values),
        choice_keys=tuple(choice_keys),
    )
