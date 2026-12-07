"""Shared helpers of the conformance suite."""

from __future__ import annotations

import functools
import os
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import click
import pytest
from click.shell_completion import ShellComplete

from cliha.extract import extract_model
from cliha.model import CompletionModel
from cliha.resolve import Answer, Candidate, Candidates, Dirs, Files, Nothing
from tests.conformance import fixtures
from tests.conformance.cases import Case, generate_cases
from tests.conformance.fixtures import EXTRA_WORDS, FIXTURES, OPTIONAL_FIXTURES


REPO_ROOT = Path(__file__).resolve().parents[2]
SPEC_PATH = REPO_ROOT / "spec" / "behaviour.md"

FIXTURE_NAMES = tuple(FIXTURES)

_RULE_HEADING = re.compile(r"^### (R\d+)\b", re.MULTILINE)


@dataclass(frozen=True)
class Fixture:
    """A fixture application, its model and its generated cases."""

    name: str
    command: click.Command
    model: CompletionModel
    cases: tuple[Case, ...]

    @functools.cached_property
    def help_names(self) -> frozenset[str]:
        """Names of the help options, anywhere in the tree."""

        return frozenset(
            name
            for node in self.model.nodes()
            for option in node.options
            if option.name == "help"
            for name in option.opts
        )


def in_ci() -> bool:
    return bool(os.environ.get("CI"))


def unavailable(what: str) -> None:
    """Skip when something optional is missing; in CI that is a failure."""

    if in_ci():
        pytest.fail(f"{what} is required in CI")
    pytest.skip(f"{what} is not available")


@functools.cache
def _build_fixture(name: str) -> Fixture | None:
    try:
        command = FIXTURES[name]()
    except ImportError:
        if name in OPTIONAL_FIXTURES:
            return None
        raise
    model = extract_model(command, prog_name=name)
    if name == "dynamic" and not fixtures.RUNTIME_PLUGINS:
        # The application learns about a command after its script was generated.
        fixtures.RUNTIME_PLUGINS.append("plugin-late")
    cases = generate_cases(model, extra_words=EXTRA_WORDS.get(name, ()))
    return Fixture(name, command, model, tuple(cases))


def load_fixture(name: str) -> Fixture:
    fixture = _build_fixture(name)
    if fixture is None:
        unavailable(f"fixture {name!r}")
        raise AssertionError("unreachable")
    return fixture


def click_answer(fixture: Fixture, words: Sequence[str], incomplete: str) -> Answer:
    """Ask Click itself, and express its reply as an answer of the spec."""

    completer = ShellComplete(fixture.command, {}, fixture.name, fixture.model.complete_var)
    items = completer.get_completions(list(words), incomplete)

    kinds = {item.type for item in items}
    if "file" in kinds:
        return Files()
    if "dir" in kinds:
        return Dirs()
    if not items:
        return Nothing()
    return Candidates(tuple(Candidate(item.value, item.help or None) for item in items))


def same_answer(fixture: Fixture, ours: Answer, theirs: Answer) -> bool:
    """Compare an answer with Click's, the order of help option names aside.

    Click builds the names of its help option from a set, so their order
    changes from one process to the next (R19).
    """

    if ours == theirs:
        return True
    return _help_names_sorted(fixture, ours) == _help_names_sorted(fixture, theirs)


def _help_names_sorted(fixture: Fixture, answer: Answer) -> Answer:
    if not isinstance(answer, Candidates):
        return answer
    items = list(answer.items)
    slots = [index for index, item in enumerate(items) if item.value in fixture.help_names]
    names = sorted((items[index] for index in slots), key=lambda item: item.value)
    for index, item in zip(slots, names, strict=True):
        items[index] = item
    return Candidates(tuple(items))


def spec_rule_ids() -> tuple[str, ...]:
    """Rule ids defined by headings of ``spec/behaviour.md``."""

    return tuple(_RULE_HEADING.findall(SPEC_PATH.read_text(encoding="utf-8")))
