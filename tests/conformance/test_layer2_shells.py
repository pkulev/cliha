"""Layer 2: every shell runtime against the resolver.

The resolver is checked against Click in layer 1. Here each runtime must give
the resolver's answer for every generated command line, deferrals included.
One shell process handles all the cases of a fixture.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from cliha.emit import ShellTarget, function_prefix
from cliha.resolve import resolve
from tests.conformance.cases import Case
from tests.conformance.shells import (
    SHELL_NAMES,
    expected_answer,
    has_locale,
    require_shell,
    resolve_in_shell,
    write_script,
)
from tests.conformance.support import FIXTURE_NAMES, load_fixture


@pytest.mark.parametrize("shell", SHELL_NAMES)
@pytest.mark.parametrize("name", FIXTURE_NAMES)
def test_runtime_agrees_with_resolver(name: str, shell: ShellTarget, tmp_path: Path) -> None:
    require_shell(shell)
    fixture = load_fixture(name)
    script = write_script(fixture, shell, tmp_path)

    answers = resolve_in_shell(shell, script, function_prefix(name), fixture.cases)

    mismatches: list[str] = []
    for case, answer in zip(fixture.cases, answers, strict=True):
        expected = expected_answer(resolve(fixture.model, case.words, case.incomplete), shell)
        if answer != expected:
            mismatches.append(
                f"{case} [{' '.join(case.rules)}]\n  {shell}: {answer}\n  cliha: {expected}"
            )

    assert not mismatches, f"{len(mismatches)} mismatches, first ones:\n" + "\n".join(
        mismatches[:15]
    )


# Words that mean something to a shell must stay plain text in the runtime.
_HOSTILE = (
    "$HOME",
    "$(echo x)",
    "`echo x`",
    "*",
    "?",
    "[a-z]",
    "a]b",
    "~",
    "!x",
    "{a,b}",
    "%s",
    "#",
)


@pytest.mark.parametrize("shell", SHELL_NAMES)
def test_runtime_treats_words_as_plain_text(shell: ShellTarget, tmp_path: Path) -> None:
    require_shell(shell)
    fixture = load_fixture("fx-tree")
    script = write_script(fixture, shell, tmp_path)

    cases: list[Case] = []
    for word in _HOSTILE:
        cases += [
            Case((), word),
            Case((word,), ""),
            Case(("my-group", word), "s"),
            Case(("my-group", "sub", "--sub-opt"), word),
            Case(("my-group", "sub", "--tag", word), "--"),
            Case(("my-group", "sub", f"--tag={word}"), "--t"),
            Case(("my-group", "sub", f"-{word}"), ""),
            Case(("my-group", "sub"), f"--sub-opt={word}"),
            Case(("plain", word), "-"),
        ]

    answers = resolve_in_shell(shell, script, function_prefix("fx-tree"), cases)

    for case, answer in zip(cases, answers, strict=True):
        expected = expected_answer(resolve(fixture.model, case.words, case.incomplete), shell)
        assert answer == expected, str(case)


@pytest.mark.parametrize("shell", SHELL_NAMES)
@pytest.mark.parametrize("locale", ["C", "tr_TR.UTF-8"])
def test_case_folding_does_not_depend_on_the_locale(
    shell: ShellTarget,
    locale: str,
    tmp_path: Path,
) -> None:
    """In a Turkish locale the lowercase of "I" is not "i"; in Python it always is."""

    require_shell(shell)
    if not has_locale(locale):
        pytest.skip(f"locale {locale} is not installed")
    fixture = load_fixture("values")
    script = write_script(fixture, shell, tmp_path)
    cases = [
        Case(("--level",), "I"),
        Case(("--level",), "INF"),
        Case(("--level",), "i"),
        Case(("--level",), "D"),
        Case(("--level",), "wA"),
        Case(("--short",), "S"),
    ]

    answers = resolve_in_shell(
        shell, script, function_prefix("values"), cases, env={"LC_ALL": locale}
    )

    for case, answer in zip(cases, answers, strict=True):
        expected = expected_answer(resolve(fixture.model, case.words, case.incomplete), shell)
        assert answer == expected, str(case)
    assert answers[0][0] == "cand"
