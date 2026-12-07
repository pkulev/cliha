"""Layer 1: the resolver against Click.

For every generated command line the resolver must give exactly Click's
answer, or defer. This is the invariant of ``spec/behaviour.md``.
"""

from __future__ import annotations

import pytest

from cliha.model import CommandNode, CompletionModel
from cliha.resolve import RULES, Answer, Candidate, Candidates, Defer, Dirs, Files, Nothing, resolve
from tests.conformance.support import (
    FIXTURE_NAMES,
    click_answer,
    load_fixture,
    same_answer,
    spec_rule_ids,
)


def _c(*values: str) -> Candidates:
    return Candidates(tuple(Candidate(value) for value in values))


def _values(answer: Answer) -> tuple[str, ...] | Answer:
    return answer.values if isinstance(answer, Candidates) else answer


@pytest.mark.parametrize("name", FIXTURE_NAMES)
def test_resolver_agrees_with_click_or_defers(name: str) -> None:
    fixture = load_fixture(name)
    assert len(fixture.cases) > 100

    mismatches: list[str] = []
    for case in fixture.cases:
        ours = resolve(fixture.model, case.words, case.incomplete)
        if isinstance(ours, Defer):
            continue
        theirs = click_answer(fixture, case.words, case.incomplete)
        if not same_answer(fixture, ours, theirs):
            mismatches.append(
                f"{case} [{' '.join(case.rules)}]\n  cliha: {ours}\n  click: {theirs}"
            )

    assert not mismatches, f"{len(mismatches)} mismatches, first ones:\n" + "\n".join(
        mismatches[:15]
    )


def test_spec_and_resolver_define_the_same_rules() -> None:
    assert spec_rule_ids() == RULES


def test_every_rule_is_exercised() -> None:
    exercised: set[str] = set()
    for name in FIXTURE_NAMES:
        for case in load_fixture(name).cases:
            exercised.update(case.rules)

    assert sorted(set(RULES) - exercised) == []
    assert exercised <= set(RULES)


@pytest.mark.parametrize("name", ["fx-tree", "arguments", "helpnames", "cliha", "flask"])
def test_plain_lines_are_answered_statically(name: str) -> None:
    """Deferring everything would satisfy the invariant; this forbids it."""

    fixture = load_fixture(name)
    deferred: list[str] = []

    def check(words: tuple[str, ...], incomplete: str) -> None:
        answer = resolve(fixture.model, words, incomplete)
        if isinstance(answer, Defer):
            deferred.append(f"{' '.join(words)!r} + {incomplete!r}: {answer.reason}")

    for path, node in _static_nodes(fixture.model):
        check(path, "-")
        check(path, "--")
        if node.group or not node.arguments or node.arguments[0].value.kind != "defer":
            check(path, "")
        for option in node.options:
            if option.arity == "value" and option.value.kind != "defer":
                check((*path, option.opts[0]), "")
                check(path, f"{option.opts[-1]}=")

    assert not deferred, "\n".join(deferred[:15])
    static = sum(
        not isinstance(resolve(fixture.model, case.words, case.incomplete), Defer)
        for case in fixture.cases
    )
    assert static / len(fixture.cases) > 0.5


def _static_nodes(model: CompletionModel) -> list[tuple[tuple[str, ...], CommandNode]]:
    """Nodes the walk can reach without deferring, with the words leading to them."""

    found: list[tuple[tuple[str, ...], CommandNode]] = []

    def visit(path: tuple[str, ...], node: CommandNode) -> None:
        if node.opaque is not None or node.dynamic_commands:
            return
        found.append((path, node))
        for child in node.commands:
            visit((*path, child.name), child)

    visit((), model.root)
    return found


# Hand-written examples. Click is the oracle above; these pin down what the
# spec says in a form a reader can check by eye.
EXAMPLES: list[tuple[str, tuple[str, ...], str, tuple[str, ...] | Answer]] = [
    # R17: visible subcommands in listing order; hidden ones are left out.
    ("fx-tree", (), "", ("db:migrate", "foo.bar", "my-group", "plain", "under__score")),
    ("fx-tree", (), "db", ("db:migrate",)),
    ("fx-tree", (), "sec", Nothing()),
    # R7: a hidden command can still be entered.
    ("fx-tree", ("secret",), "--", ("--secret-opt", "--help")),
    ("fx-tree", ("secret", "--secret-opt"), "", ("s1", "s2")),
    ("fx-tree", ("secret", "--hidden-opt"), "h", ("h1", "h2")),
    # R19: option names in declaration order, secondary names after primary.
    (
        "fx-tree",
        ("my-group", "sub"),
        "--",
        ("--sub-opt", "--flag", "--no-flag", "--tag", "--quiet", "--help"),
    ),
    (
        "fx-tree",
        ("my-group", "sub"),
        "-",
        ("--sub-opt", "--flag", "--no-flag", "--tag", "-q", "--quiet", "--help"),
    ),
    # R3, R19: a seen flag is not offered again; a repeatable option is.
    ("fx-tree", ("my-group", "sub", "--flag"), "--", ("--sub-opt", "--tag", "--quiet", "--help")),
    ("fx-tree", ("my-group", "sub", "--tag", "v"), "--t", ("--tag",)),
    # R4, R13, R20.
    ("fx-tree", ("my-group", "sub", "--sub-opt"), "", ("a", "b", "ab")),
    ("fx-tree", ("my-group", "sub", "--sub-opt"), "a", ("a", "ab")),
    ("fx-tree", ("my-group", "sub", "--sub-opt", "a"), "", Nothing()),
    # R5, R11.
    ("fx-tree", ("my-group", "sub"), "--sub-opt=", ("a", "b", "ab")),
    ("fx-tree", ("my-group", "sub", "--sub-opt=a"), "--sub", Nothing()),
    # Options of a group before its subcommand.
    ("fx-tree", ("--root-flag", "my-group", "--group-opt", "g1"), "", ("deep", "sub")),
    ("fx-tree", ("my-group", "--group-opt"), "", ("g1", "g2")),
    # R8: an unknown word at a static group ends the walk there.
    ("fx-tree", ("nope",), "", ("db:migrate", "foo.bar", "my-group", "plain", "under__score")),
    # R2, R12: no option names after "--".
    ("fx-tree", ("plain", "--"), "-", Files()),
    ("fx-tree", ("plain",), "", Files()),
    ("fx-tree", ("plain", "x"), "", Nothing()),
    # R22, R23, R25.
    ("fx-tree", ("--config",), "", Files()),
    ("values", ("--dir",), "", Dirs()),
    ("values", ("--num",), "", Nothing()),
    # R20: case-insensitive choices match whatever the case of the input.
    ("values", ("--level",), "W", ("warn",)),
    ("values", ("--level",), "wA", ("warn",)),
    ("values", ("--short",), "S", Nothing()),
    # R13: multi-value options.
    ("values", ("--point",), "", ("p1", "p2")),
    ("values", ("--point", "p1"), "", ("p1", "p2")),
    ("values", ("--point", "p1", "p2"), "", Nothing()),
    # R14, R21, R24, R6.
    ("values", ("--maybe",), "", Defer()),
    ("values", ("--upper",), "--", Defer()),
    ("values", ("--accent",), "é", Defer()),
    ("values", ("--user",), "", Defer()),
    ("values", ("--token",), "", Defer()),
    ("values", ("-xy",), "--", Defer()),
    ("values", ("--nope",), "", Defer()),
    # R15, R16.
    ("arguments", ("one",), "x", ("x1", "x2")),
    ("arguments", ("one", "x1"), "", Nothing()),
    ("arguments", ("two", "a"), "", Dirs()),
    ("arguments", ("pair",), "", ("a", "b")),
    ("arguments", ("pair", "a"), "", Defer()),
    ("arguments", ("pair", "a", "b"), "", ("c", "d")),
    ("arguments", ("pair", "a", "b", "c", "r1"), "", ("r1", "r2")),
    ("arguments", ("mixed", "--fmt", "json", "n"), "", Files()),
    ("arguments", ("mixed", "n", "--fmt"), "", ("json", "yaml")),
    ("arguments", ("custom",), "", Defer()),
    ("arguments", ("custom", "bob"), "", ("k1", "k2")),
    # R1.
    ("opaque", ("chain",), "", Defer()),
    ("opaque", ("loud",), "", Defer()),
    ("opaque", ("normal", "--ok"), "", ("yes", "no")),
    (
        "opaque",
        (),
        "",
        (
            "chain",
            "grouparg",
            "loud",
            "nointer",
            "normal",
            "normalize",
            "passthru",
            "plus",
            "shared",
        ),
    ),
    # R9, R18.
    ("dynamic", (), "", Defer()),
    ("dynamic", (), "--", ("--profile", "--trace", "--help")),
    ("dynamic", ("plugin-x",), "", Defer()),
    ("dynamic", ("builtin", "--builtin-opt"), "", ("b1", "b2")),
    ("dynamic", ("static-group",), "", ("leaf", "plugins")),
    ("dynamic", ("static-group", "plugins"), "", Defer()),
    # M5: help option names.
    ("helpnames", ("inherits",), "--", ("--plain", "--help")),
    ("helpnames", ("inherits",), "-", ("--plain", "-h", "--help")),
    ("helpnames", ("inherits",), "-h", ("-h",)),
    ("helpnames", ("takes-h",), "-", ("-h", "--host", "--help")),
    ("helpnames", ("takes-h", "-h"), "", ("h1", "h2")),
    ("helpnames", ("nohelp",), "-", ("--only",)),
]


@pytest.mark.parametrize(("name", "words", "incomplete", "expected"), EXAMPLES)
def test_examples(
    name: str,
    words: tuple[str, ...],
    incomplete: str,
    expected: tuple[str, ...] | Answer,
) -> None:
    fixture = load_fixture(name)
    answer = resolve(fixture.model, words, incomplete)

    assert _values(answer) == expected
    if not isinstance(answer, Defer):
        assert same_answer(fixture, answer, click_answer(fixture, words, incomplete))


def test_help_text_matches_click() -> None:
    fixture = load_fixture("fx-tree")

    assert resolve(fixture.model, (), "my") == Candidates(
        (Candidate("my-group", "A group with a dash."),)
    )
    assert resolve(fixture.model, ("my-group", "deep"), "") == Candidates(
        (Candidate("leaf-cmd", "Fourth level."),)
    )
    assert resolve(fixture.model, (), "--root") == Candidates(
        (Candidate("--root-flag", "A root flag."),)
    )
