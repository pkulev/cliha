"""Resolve a completion from the model alone, without the application.

This module is the executable form of ``spec/behaviour.md``. Every rule id
used here (``R1`` ... ``R25``) is defined there, and the shell runtimes in
``cliha/shell`` are checked against this implementation.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import TypeAlias

from cliha.model import CommandNode, CompletionModel, Param


RULES: tuple[str, ...] = tuple(f"R{number}" for number in range(1, 26))


@dataclass(frozen=True, slots=True)
class Candidate:
    """One completion value and the help shown next to it."""

    value: str
    help: str | None = None


@dataclass(frozen=True, slots=True)
class Candidates:
    """An ordered, non-empty list of values."""

    items: tuple[Candidate, ...]

    @property
    def values(self) -> tuple[str, ...]:
        return tuple(item.value for item in self.items)


@dataclass(frozen=True, slots=True)
class Files:
    """Let the shell complete file names."""


@dataclass(frozen=True, slots=True)
class Dirs:
    """Let the shell complete directory names."""


@dataclass(frozen=True, slots=True)
class Nothing:
    """There is nothing to complete."""


@dataclass(frozen=True, slots=True)
class Defer:
    """Only the application knows the answer."""

    reason: str = field(default="", compare=False)


Answer: TypeAlias = Candidates | Files | Dirs | Nothing | Defer


@dataclass(frozen=True, slots=True)
class Resolution:
    """An answer together with the spec rules that produced it."""

    answer: Answer
    rules: tuple[str, ...]


def resolve(model: CompletionModel, words: Sequence[str], incomplete: str) -> Answer:
    """Return the completion for *incomplete* after the complete *words*."""

    return explain(model, words, incomplete).answer


def explain(model: CompletionModel, words: Sequence[str], incomplete: str) -> Resolution:
    """Like :func:`resolve`, and also report which spec rules were applied."""

    trace = _Trace()
    answer = _resolve(model, list(words), incomplete, trace)
    return Resolution(answer=answer, rules=tuple(trace.rules))


class _Trace:
    def __init__(self) -> None:
        self.rules: list[str] = []

    def rule(self, rule_id: str) -> None:
        if rule_id not in self.rules:
            self.rules.append(rule_id)

    def defer(self, rule_id: str, reason: str) -> Defer:
        self.rule(rule_id)
        return Defer(f"{rule_id}: {reason}")


@dataclass(slots=True)
class _State:
    """What the walk knows about the current node."""

    node: CommandNode
    seen: set[int] = field(default_factory=set)
    positionals: int = 0
    raw: bool = False


def _resolve(
    model: CompletionModel,
    words: list[str],
    incomplete: str,
    trace: _Trace,
) -> Answer:
    state = _walk(model, words, trace)
    if isinstance(state, Defer):
        return state
    node = state.node

    # R11: "=" in the incomplete word.
    tail = list(words)
    if incomplete == "=":
        trace.rule("R11")
        incomplete = ""
    elif incomplete.startswith("-") and "=" in incomplete:
        trace.rule("R11")
        name, _, incomplete = incomplete.partition("=")
        tail.append(name)

    # R12: option-like incomplete word.
    if "--" not in tail and incomplete.startswith("-"):
        trace.rule("R12")
        return _complete_command(state, incomplete, trace)

    # R13, R14: pending option value.
    pending = _pending_option(node, tail, trace)
    if isinstance(pending, Defer):
        return pending
    if pending is not None:
        trace.rule("R13")
        return _complete_value(pending, incomplete, trace)

    # R15, R16: first unfilled argument.
    if not node.group:
        total = 0
        for param in node.arguments:
            if param.nargs < 0:
                trace.rule("R15")
                return _complete_value(param, incomplete, trace)
            if state.positionals < total + param.nargs:
                if param.nargs > 1 and state.positionals > total:
                    return trace.defer("R16", f"argument {param.name!r} is partly filled")
                trace.rule("R15")
                return _complete_value(param, incomplete, trace)
            total += param.nargs

    return _complete_command(state, incomplete, trace)


def _walk(model: CompletionModel, words: list[str], trace: _Trace) -> _State | Defer:
    """Follow *words* through the tree (R1-R10)."""

    if model.root.opaque is not None:
        return trace.defer("R1", model.root.opaque)

    state = _State(model.root)
    index = 0
    while index < len(words):
        word = words[index]
        index += 1

        if not state.raw:
            if word == "--":
                trace.rule("R2")
                state.raw = True
                continue

            if len(word) > 1 and word.startswith("-"):
                name, equals, _ = word.partition("=")
                found = _find_option(state.node, name)

                if equals:
                    if (
                        found is not None
                        and len(name) > 2
                        and found[1].arity == "value"
                        and found[1].nargs == 1
                    ):
                        trace.rule("R5")
                        state.seen.add(found[0])
                        continue
                    return trace.defer("R6", f"cannot follow {word!r}")

                if found is None or found[1].arity == "irregular":
                    return trace.defer("R6", f"cannot follow {word!r}")

                position, option = found
                if option.arity == "flag":
                    trace.rule("R3")
                    state.seen.add(position)
                    continue

                trace.rule("R4")
                if len(words) - index < option.nargs:
                    break
                index += option.nargs
                state.seen.add(position)
                continue

        if state.node.group:
            child = state.node.command(word)
            if child is None:
                if state.node.dynamic_commands:
                    return trace.defer("R9", f"{word!r} may be a dynamic command")
                trace.rule("R8")
                break
            trace.rule("R7")
            if child.opaque is not None:
                return trace.defer("R1", child.opaque)
            state = _State(child)
        else:
            trace.rule("R10")
            state.positionals += 1

    return state


def _find_option(node: CommandNode, name: str) -> tuple[int, Param] | None:
    """Return the position and the option answering to *name* at *node*."""

    found: tuple[int, Param] | None = None
    for position, param in enumerate(node.params):
        if param.kind == "option" and name in param.names:
            # Click keeps the last option registered under a name.
            found = (position, param)
    return found


def _pending_option(node: CommandNode, tail: list[str], trace: _Trace) -> Param | Defer | None:
    """Return the option whose value is being typed, if any (R13, R14)."""

    max_nargs = max((param.nargs for param in node.options if param.arity != "flag"), default=0)
    nearest_found = False
    reaching: Param | None = None

    for distance in range(min(max_nargs, len(tail))):
        word = tail[-1 - distance]
        if not word.startswith("-"):
            continue

        option = node.option(word)
        nargs = 0
        if option is not None:
            if option.arity == "irregular":
                return trace.defer("R14", f"{word!r} is an irregular option")
            if option.arity == "value" and word in option.opts:
                nargs = option.nargs

        if not nearest_found:
            nearest_found = True
            if nargs > distance:
                reaching = option
            continue

        if nargs > distance:
            return trace.defer("R14", f"{word!r} may still be waiting for values")
        if reaching is not None and distance < reaching.nargs:
            return trace.defer("R14", f"{word!r} lies among the values of another option")

    return reaching


def _complete_command(state: _State, incomplete: str, trace: _Trace) -> Answer:
    """Complete subcommand and option names at the current node (R17-R19)."""

    node = state.node
    option_like = incomplete.startswith("-")
    items: list[Candidate] = []

    if node.group and node.dynamic_commands and not option_like:
        return trace.defer("R18", f"{node.name!r} has dynamic commands")

    trace.rule("R17")
    for child in node.commands:
        if not child.hidden and child.name.startswith(incomplete):
            items.append(Candidate(child.name, child.help or None))

    if option_like:
        trace.rule("R19")
        for position, param in enumerate(node.params):
            if param.kind != "option" or param.hidden:
                continue
            if position in state.seen and not param.multiple:
                continue
            items.extend(
                Candidate(name, param.help or None)
                for name in param.names
                if name.startswith(incomplete)
            )

    return Candidates(tuple(items)) if items else Nothing()


def _complete_value(param: Param, incomplete: str, trace: _Trace) -> Answer:
    """Complete a value of *param* (R20-R25)."""

    source = param.value
    if source.kind == "files":
        trace.rule("R22")
        return Files()
    if source.kind == "dirs":
        trace.rule("R23")
        return Dirs()
    if source.kind == "defer":
        return trace.defer("R24", f"{param.name!r} has custom completion")
    if source.kind == "none":
        trace.rule("R25")
        return Nothing()

    if source.case_sensitive:
        matches = [choice for choice in source.choices if choice.startswith(incomplete)]
    else:
        if not incomplete.isascii():
            return trace.defer("R21", "non-ASCII input for a case-insensitive choice")
        prefix = incomplete.lower()
        matches = [choice for choice in source.choices if choice.lower().startswith(prefix)]

    trace.rule("R20")
    return Candidates(tuple(Candidate(choice) for choice in matches)) if matches else Nothing()
