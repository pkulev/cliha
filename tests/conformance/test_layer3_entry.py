"""Layer 3, part two: the entry points the shells call, and real terminals.

Layer 2 checked the resolver function of each runtime. Here the registered
completion function is driven the way the shell drives it (``COMP_WORDS`` in
bash, ``words`` in zsh, ``complete -C`` in fish), and then TAB is pressed in
real interactive shells, against the program's own Click completion.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from pathlib import Path

import pytest
from click.shell_completion import get_completion_class

from cliha.emit import ShellTarget
from cliha.resolve import Candidates, Defer, Nothing, resolve
from tests.conformance.cases import Case
from tests.conformance.shells import (
    SHELL_NAMES,
    bash_words,
    complete_in_shell,
    expected_at_entry_point,
    install_fake_program,
    install_fixture_program,
    require_shell,
    write_script,
)
from tests.conformance.support import Fixture, click_answer, load_fixture
from tests.conformance.terminal import TERMINAL_SHELLS, press_tab


def _line(name: str, case: Case) -> str:
    return " ".join([name, *case.words, case.incomplete])


def _path_env(bin_dir: Path, log: Path | None = None) -> dict[str, str]:
    import os

    env = {"PATH": f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '/usr/bin:/bin')}"}
    if log is not None:
        env["CLIHA_TEST_LOG"] = str(log)
    return env


def _split_like(shell: str, case: Case) -> Case:
    """Return the request the resolver sees when *case* is typed into *shell*.

    bash hands ``--name=value`` over in pieces; the other shells do not.
    """

    if shell != "bash":
        return case
    *words, incomplete = bash_words(_line("prog", case))[1:]
    return Case(tuple(words), incomplete)


STATIC_LINES = [
    Case((), ""),
    Case((), "my"),
    Case((), "-"),
    Case(("my-group",), ""),
    Case(("my-group", "sub"), "--"),
    Case(("my-group", "sub", "--flag"), "--"),
    Case(("my-group", "sub", "--sub-opt"), ""),
    Case(("my-group", "sub", "--sub-opt"), "a"),
    Case(("my-group", "sub"), "--sub-opt="),
    Case(("my-group", "sub"), "--sub-opt=a"),
    Case(("my-group", "sub", "--sub-opt=a"), "--s"),
    Case(("secret", "--secret-opt"), "s"),
    Case(("db:migrate", "up", "--steps"), ""),
    Case(("my-group", "deep", "leaf-cmd", "--depth", "3"), ""),
    Case(("nope",), "foo"),
]


@pytest.mark.parametrize("shell", SHELL_NAMES)
def test_static_answers_do_not_start_the_program(shell: ShellTarget, tmp_path: Path) -> None:
    require_shell(shell)
    fixture = load_fixture("fx-tree")
    script = write_script(fixture, shell, tmp_path)
    log = tmp_path / "requests.log"
    install_fake_program(tmp_path / "bin", "fx-tree", fixture.model.complete_var)

    answers = complete_in_shell(
        shell,
        script,
        "fx-tree",
        [_line("fx-tree", case) for case in STATIC_LINES],
        cwd=tmp_path,
        env=_path_env(tmp_path / "bin", log),
    )

    for case, answer in zip(STATIC_LINES, answers, strict=True):
        seen = _split_like(shell, case)
        static = resolve(fixture.model, seen.words, seen.incomplete)
        assert not isinstance(static, Defer), str(case)
        expected = expected_at_entry_point(static, shell)
        if shell == "fish":
            # G3: fish is given "--name=value" candidates in full.
            front = case.incomplete.partition("=")[0] + "=" if "=" in case.incomplete else ""
            expected = sorted(front + item for item in expected)
            answer = sorted(answer)
        elif shell == "zsh" and "=" in case.incomplete:
            front = case.incomplete.partition("=")[0] + "="
            expected = [item.replace("plain\x1e", f"plain\x1e{front}", 1) for item in expected]
        assert answer == expected, str(case)

    assert not log.exists(), log.read_text()


DEFERRED_LINES = [
    # R6: an option the model does not know.
    "fx-tree --nope ",
    # G2: quoting is left to the application.
    'fx-tree "my-gr',
    "fx-tree my-group sub --tag a\\ b --",
]


@pytest.mark.parametrize("shell", SHELL_NAMES)
def test_deferred_answers_come_from_the_program(shell: ShellTarget, tmp_path: Path) -> None:
    require_shell(shell)
    fixture = load_fixture("fx-tree")
    script = write_script(fixture, shell, tmp_path)
    log = tmp_path / "requests.log"
    install_fake_program(tmp_path / "bin", "fx-tree", fixture.model.complete_var)

    answers = complete_in_shell(
        shell, script, "fx-tree", DEFERRED_LINES, cwd=tmp_path, env=_path_env(tmp_path / "bin", log)
    )

    expected = {
        "bash": ["", "dyn-one", "dyn-two"],
        "zsh": ["plain\x1edyn-one\x1eFirst.", "plain\x1edyn-two\x1e"],
        "fish": ["dyn-one\tFirst.", "dyn-two"],
    }[shell]
    # fish matches candidates against the word being completed itself.
    checked = answers[:1] if shell == "fish" else answers
    assert checked == [expected] * len(checked)

    requests = [line.split("|") for line in log.read_text().splitlines()]
    assert [request[0] for request in requests] == [f"{shell}_complete"] * len(DEFERRED_LINES)
    # The program is told what Click's own script would tell it.
    words, cword = requests[0][1:]
    if shell == "bash":
        assert (words.split(), cword) == (["fx-tree", "--nope"], "2")
    elif shell == "zsh":
        assert (words.split(), cword) == (["fx-tree", "--nope"], "2")
    else:
        assert (words.strip(), cword) == ("fx-tree --nope", "")


def test_fish_reads_both_reply_formats_of_click(tmp_path: Path) -> None:
    """Click 8.4.0 and 8.4.1 reply with three lines per candidate."""

    require_shell("fish")
    fixture = load_fixture("fx-tree")
    script = write_script(fixture, "fish", tmp_path)
    install_fake_program(tmp_path / "bin", "fx-tree", fixture.model.complete_var)
    env = _path_env(tmp_path / "bin", tmp_path / "requests.log")

    commas = complete_in_shell(
        "fish", script, "fx-tree", ["fx-tree --nope "], cwd=tmp_path, env=env
    )
    lines = complete_in_shell(
        "fish",
        script,
        "fx-tree",
        ["fx-tree --nope "],
        cwd=tmp_path,
        env={**env, "CLIHA_TEST_FISH_REPLY": "lines"},
    )

    assert commas == lines == [["dyn-one\tFirst.", "dyn-two"]]


def test_fallback_command_is_what_gets_asked(tmp_path: Path) -> None:
    from dataclasses import replace

    fixture = load_fixture("fx-tree")
    log = tmp_path / "requests.log"
    program = install_fake_program(tmp_path / "elsewhere", "real-tree", fixture.model.complete_var)
    relocated = replace(fixture, model=replace(fixture.model, fallback_command=str(program)))

    for shell in SHELL_NAMES:
        require_shell(shell)
        script = write_script(relocated, shell, tmp_path)
        answers = complete_in_shell(
            shell,
            script,
            "fx-tree",
            ["fx-tree --nope "],
            cwd=tmp_path,
            env={"CLIHA_TEST_LOG": str(log)},
        )
        assert any("dyn-one" in item for item in answers[0]), shell

    assert len(log.read_text().splitlines()) == len(SHELL_NAMES)


@pytest.mark.parametrize("shell", SHELL_NAMES)
def test_files_and_directories_are_left_to_the_shell(shell: ShellTarget, tmp_path: Path) -> None:
    require_shell(shell)
    fixture = load_fixture("values")
    script = write_script(fixture, shell, tmp_path)
    work = tmp_path / "work"
    (work / "subdir").mkdir(parents=True)
    (work / "file.txt").write_text("")

    answers = complete_in_shell(
        shell,
        script,
        "values",
        [
            "values --path ",
            "values --dir ",
            "values --file fi",
            "values --dir=",
            "values --path=fi",
        ],
        cwd=work,
    )

    if shell == "bash":
        # bash splits "--dir=" into two words, and Click then sees no pending option.
        assert answers == [["-o default"], ["-o dirnames"], ["-o default"], ["-o dirnames"], [""]]
    elif shell == "zsh":
        assert answers == [
            ["files"],
            ["dirs"],
            ["files"],
            ["compset -P 1 *=", "dirs"],
            ["compset -P 1 *=", "files"],
        ]
    else:
        # fish adds its own descriptions to paths.
        offered = [sorted(item.partition("\t")[0] for item in answer) for answer in answers]
        assert offered == [
            ["file.txt", "subdir/"],
            ["subdir/"],
            ["file.txt"],
            ["--dir=subdir/"],
            ["--path=file.txt"],
        ]


# ---------------------------------------------------------------------------
# Real terminals.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("shell", TERMINAL_SHELLS)
def test_tab_in_a_real_terminal(shell: ShellTarget, tmp_path: Path) -> None:
    require_shell(shell)
    fixture = load_fixture("fx-tree")
    script = write_script(fixture, shell, tmp_path)
    install_fake_program(tmp_path / "bin", "fx-tree", fixture.model.complete_var)
    work = tmp_path / "work"
    work.mkdir()
    (work / "settings.toml").write_text("")
    log = tmp_path / "requests.log"

    typed = {
        "fx-tree my-": "fx-tree my-group",
        "fx-tree my-group sub --fl": "fx-tree my-group sub --flag",
        "fx-tree db": "fx-tree db:migrate",
        "fx-tree my-group sub --tag x --ta": "fx-tree my-group sub --tag x --tag",
        # --quiet was given already, so there is nothing to complete.
        "fx-tree my-group sub -q --qu": "fx-tree my-group sub -q --qu",
        # Ambiguous: a, ab.
        "fx-tree my-group sub --sub-opt a": "fx-tree my-group sub --sub-opt a",
        "fx-tree --config sett": "fx-tree --config settings.toml",
        "fx-tree plain sett": "fx-tree plain settings.toml",
    }
    if shell == "zsh":
        typed["fx-tree my-group --group-opt=g"] = "fx-tree my-group --group-opt=g"
        typed["fx-tree secret --secret-opt=s"] = "fx-tree secret --secret-opt=s"
        typed["fx-tree --config=sett"] = "fx-tree --config=settings.toml"

    results = press_tab(shell, script, list(typed), cwd=work, env=_path_env(tmp_path / "bin", log))

    assert [result.rstrip() for result in results] == list(typed.values())
    assert not log.exists(), "a static completion started the program"

    deferred = press_tab(
        shell, script, ["fx-tree --nope d"], cwd=work, env=_path_env(tmp_path / "bin", log)
    )

    # The stand-in program offers dyn-one and dyn-two.
    assert deferred[0].rstrip() == "fx-tree --nope dyn-"
    assert len(log.read_text().splitlines()) == 1


def _click_script(fixture: Fixture, shell: str) -> str:
    completer = get_completion_class(shell)
    assert completer is not None
    instance = completer(fixture.command, {}, fixture.name, fixture.model.complete_var)
    # Not .source(): for bash it inspects whichever bash is first on PATH.
    return instance.source_template % instance.source_vars()


def _sample(fixture: Fixture, count: int, *, seed: int = 7) -> list[Case]:
    eligible = [case for case in fixture.cases if "é" not in _line("", case)]
    return random.Random(seed).sample(eligible, count)


@pytest.mark.parametrize("shell", TERMINAL_SHELLS)
@pytest.mark.parametrize("name", ["fx-tree", "values"])
def test_tab_does_what_click_does(name: str, shell: ShellTarget, tmp_path: Path) -> None:
    """The whole pipeline, static or deferred, against Click's own script."""

    require_shell(shell)
    fixture = load_fixture(name)
    install_fixture_program(tmp_path / "bin", name)
    ours = write_script(fixture, shell, tmp_path)
    theirs = tmp_path / f"click-{name}.{shell}"
    theirs.write_text(_click_script(fixture, shell), encoding="utf-8")
    work = tmp_path / "work"
    work.mkdir()
    (work / "settings.toml").write_text("")
    (work / "subdir").mkdir()

    cases = _sample(fixture, 40)
    if shell == "zsh":
        # G3: for "--name=value" Click's zsh script drops "--name=". See below.
        cases = [case for case in cases if "=" not in case.incomplete]
    lines = [_line(name, case) for case in cases]
    env = _path_env(tmp_path / "bin")

    expected = press_tab(shell, theirs, lines, cwd=work, env=env)
    actual = press_tab(shell, ours, lines, cwd=work, env=env)

    assert dict(zip(lines, actual, strict=True)) == dict(zip(lines, expected, strict=True))
    static = [
        case
        for case in cases
        if not isinstance(resolve(fixture.model, *_request(shell, case)), Defer)
    ]
    assert len(static) > len(cases) // 2


def _request(shell: str, case: Case) -> tuple[Sequence[str], str]:
    seen = _split_like(shell, case)
    return seen.words, seen.incomplete


@pytest.mark.parametrize("name", ["fx-tree", "values", "arguments", "dynamic"])
def test_fish_offers_what_click_offers(name: str, tmp_path: Path) -> None:
    """``complete -C`` is fish's own completion engine; Click is asked in Python."""

    require_shell("fish")
    fixture = load_fixture(name)
    install_fixture_program(tmp_path / "bin", name)
    script = write_script(fixture, "fish", tmp_path)

    cases = []
    for case in _sample(fixture, 150):
        answer = click_answer(fixture, case.words, case.incomplete)
        if "=" in case.incomplete or not isinstance(answer, (Candidates, Nothing)):
            continue
        if isinstance(answer, Candidates) and not all(
            value.lower().startswith(case.incomplete.lower()) for value in answer.values
        ):
            # fish itself drops candidates that do not match the word.
            continue
        cases.append(case)
    cases = cases[:60]
    assert len(cases) > 30

    answers = complete_in_shell(
        "fish",
        script,
        name,
        [_line(name, case) for case in cases],
        cwd=tmp_path,
        env=_path_env(tmp_path / "bin"),
    )

    deferred = 0
    for case, answer in zip(cases, answers, strict=True):
        theirs = click_answer(fixture, case.words, case.incomplete)
        expected = set(theirs.values) if isinstance(theirs, Candidates) else set()
        assert {item.partition("\t")[0] for item in answer} == expected, str(case)
        deferred += isinstance(resolve(fixture.model, case.words, case.incomplete), Defer)
    assert 0 < deferred < len(cases)
