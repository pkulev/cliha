"""Generate command lines to complete, systematically, from a model.

Every node of the tree gets the same battery of lines: empty, ``-``, ``--``,
prefixes of every name, the state after each option, ``--opt=``, after ``--``,
unknown words, and positional counts. A seeded random walk adds combinations
nobody thought of. Each case records the spec rules the resolver applied to
it, so the suite can prove that every rule is exercised.
"""

from __future__ import annotations

import itertools
import random
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass

from cliha.model import CommandNode, CompletionModel, Param
from cliha.resolve import explain


#: Words are fed to shells line by line, separated by control characters.
_UNSAFE = frozenset(" \t\r\n'\"\\\x1e\x1f")

_PAIR_LIMIT = 6
_FUZZ_WORDS = ("--", "-", "=", "v", "p", "zzz", "--zzz", "-z", "-zz", "--x=y", "-1")


@dataclass(frozen=True, slots=True)
class Case:
    """One completion request and the spec rules that decide it."""

    words: tuple[str, ...]
    incomplete: str
    rules: tuple[str, ...] = ()

    def __str__(self) -> str:
        return f"{' '.join(self.words)!r} + {self.incomplete!r}"


def generate_cases(
    model: CompletionModel,
    *,
    seed: int = 0,
    fuzz: int = 400,
    extra_words: Sequence[str] = (),
) -> list[Case]:
    """Return the deduplicated cases for *model*, each tagged with its rules.

    *extra_words* are words the model does not contain, such as the names of
    commands a dynamic group resolves at run time.
    """

    lines: dict[tuple[tuple[str, ...], str], None] = {}

    def add(words: Iterable[str], incomplete: str) -> None:
        key = (tuple(words), incomplete)
        if all(_is_safe(word) for word in (*key[0], incomplete)):
            lines.setdefault(key)

    for base, node in _paths(model.root, ()):
        for words, incomplete in _node_lines(node):
            add((*base, *words), incomplete)
        for extra in extra_words:
            for incomplete in ("", "-", "--", extra[:3]):
                add((*base, extra), incomplete)
                add((*base, extra, "p"), incomplete)

    for words, incomplete in _fuzz_lines(model, random.Random(seed), fuzz, extra_words):
        add(words, incomplete)

    return [
        Case(words, incomplete, explain(model, words, incomplete).rules)
        for words, incomplete in lines
    ]


def _is_safe(word: str) -> bool:
    return not (_UNSAFE & set(word))


def _paths(
    node: CommandNode,
    base: tuple[str, ...],
) -> Iterator[tuple[tuple[str, ...], CommandNode]]:
    yield base, node
    for child in node.commands:
        yield from _paths(child, (*base, child.name))


def _prefixes(name: str) -> list[str]:
    return list(
        dict.fromkeys([name[:1], name[:2], name[: max(1, len(name) // 2)], name[:-1], name])
    )


def _node_lines(node: CommandNode) -> Iterator[tuple[tuple[str, ...], str]]:
    # Bare node.
    for incomplete in ("", "-", "--", "zz", "_", "="):
        yield (), incomplete

    # Subcommand names.
    for child in node.commands:
        for prefix in _prefixes(child.name):
            yield (), prefix
        yield (child.name,), ""
        yield (child.name,), "-"

    # Options.
    for option in node.options:
        yield from _option_lines(node, option)

    # After "--".
    for incomplete in ("", "-", "--", "x"):
        yield ("--",), incomplete
    yield ("--", "p"), ""
    yield ("--", "p"), "-"
    yield ("--", "--"), "-"
    for option in node.options[:3]:
        yield ("--", option.names[0]), ""
        yield ("--", option.names[0]), "-"

    # Unknown words.
    for words in (("zzz",), ("--zzz",), ("-z",), ("-zzz",), ("-",), ("zzz", "--"), ("zzz", "zzz")):
        for incomplete in ("", "-", "--"):
            yield words, incomplete

    # Positional words.
    wanted = sum(max(argument.nargs, 1) for argument in node.arguments) + 2
    starts = {choice[:1] for argument in node.arguments for choice in argument.value.choices}
    for count in range(1, wanted + 1):
        words = ("p",) * count
        for incomplete in ("", "-", *sorted(starts)):
            yield words, incomplete
    for start in sorted(starts):
        yield (), start

    # Two options in a row, and an option between positional words.
    names = [option.names[0] for option in node.options[:_PAIR_LIMIT]]
    for first, second in itertools.product(names, repeat=2):
        for incomplete in ("", "--"):
            yield (first, second), incomplete
            yield (first, "v", second), incomplete
            yield ("p", first, second), incomplete

    # Clusters of short options.
    shorts = [name[1] for option in node.options for name in option.names if len(name) == 2]
    for first, second in itertools.product(shorts[:3], repeat=2):
        yield (f"-{first}{second}",), "--"

    # Options of a group before one of its subcommands.
    for child in node.commands[:4]:
        for name in names:
            yield (name, child.name), ""
            yield (name, child.name), "--"
            yield (name, "v", child.name), ""
            yield (name, "v", child.name), "--"


def _option_lines(node: CommandNode, option: Param) -> Iterator[tuple[tuple[str, ...], str]]:
    choices = option.value.choices[:3]
    for name in option.names:
        for prefix in _prefixes(name):
            yield (), prefix
        for incomplete in ("", "-", "--", "v", "="):
            yield (name,), incomplete
        yield (name, "="), "v"
        yield (f"{name}=v",), ""
        yield (f"{name}=v",), "--"
        yield (), f"{name}="
        yield (), f"{name}=zz"
        yield (), f"{name}=-"
        yield (name, "--"), ""
        yield (name, "--"), "--"
        yield (name, "-1"), ""
        yield (name, "-1"), "--"

        for count in range(1, max(option.nargs, 1) + 2):
            values = ("v",) * count
            yield (name, *values), ""
            yield (name, *values), "--"
            yield (name, *values, "--"), "-"

        for choice in choices:
            for incomplete in (choice[:1], choice[:1].swapcase(), choice, choice.upper(), "é"):
                yield (name,), incomplete
                yield (), f"{name}={incomplete}"
            yield (name, choice), ""
            yield (name, choice), "--"
            if option.nargs > 1:
                yield (name, choice), choice[:1]
                yield (name, choice, choice), choice[:1]

    # The same option twice: seen, unless it is repeatable.
    name = option.names[0]
    yield (name, name), "--"
    yield (name, "v", name, "v"), "--"
    for other in node.options[:_PAIR_LIMIT]:
        yield (other.names[0], "v", name), ""


def _fuzz_lines(
    model: CompletionModel,
    rng: random.Random,
    count: int,
    extra_words: Sequence[str],
) -> Iterator[tuple[tuple[str, ...], str]]:
    nodes = model.nodes()
    paths = {node.id: base for base, node in _paths(model.root, ())}

    for _ in range(count):
        node = rng.choice(nodes)
        vocabulary = [*_vocabulary(node), *extra_words]
        words = list(paths[node.id])

        # Sometimes slip an option of an ancestor in before a path element.
        if words and rng.random() < 0.2:
            position = rng.randrange(len(words))
            ancestor = model.node(tuple(words[:position]))
            if ancestor is not None and ancestor.options:
                words.insert(position, rng.choice(ancestor.options).names[0])

        for _ in range(rng.randrange(5)):
            words.append(rng.choice(vocabulary))

        pick = rng.choice(vocabulary)
        incomplete = rng.choice(
            ["", "", "-", "--", pick, pick[: rng.randrange(len(pick) + 1)], f"{pick}=", f"{pick}=v"]
        )
        yield tuple(words), incomplete


def _vocabulary(node: CommandNode) -> list[str]:
    words: list[str] = list(_FUZZ_WORDS)
    words.extend(child.name for child in node.commands)
    for param in node.params:
        words.extend(param.names)
        words.extend(param.value.choices)
        words.extend(f"{name}=v" for name in param.names[:1])
    return words
