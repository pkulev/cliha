"""Layer 3, part one: the scripts as files a user loads into a shell.

They must parse, pass the linters, load without a word on stderr, define
nothing outside their own prefix, and leave other programs' scripts alone.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from cliha.emit import ShellTarget, function_prefix
from cliha.resolve import resolve
from tests.conformance.shells import (
    SHELL_NAMES,
    expected_answer,
    require_shell,
    resolve_in_shell,
    run_shell,
    write_script,
)
from tests.conformance.support import FIXTURE_NAMES, REPO_ROOT, load_fixture, unavailable


RUNTIMES = REPO_ROOT / "cliha" / "shell"
DRIVERS = REPO_ROOT / "tests" / "conformance" / "drivers"

_SYNTAX_CHECK: dict[str, tuple[str, ...]] = {
    "bash": ("-n",),
    "zsh": ("-n",),
    "fish": ("--no-execute",),
}


def _check_syntax(shell: str, path: Path) -> None:
    result = subprocess.run(
        [require_shell(shell), *_SYNTAX_CHECK[shell], str(path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""


def _shellcheck(*paths: Path) -> None:
    binary = shutil.which("shellcheck")
    if binary is None:
        unavailable("shellcheck")
        raise AssertionError("unreachable")
    result = subprocess.run(
        [binary, "--shell=bash", *(str(path) for path in paths)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("shell", SHELL_NAMES)
def test_runtime_and_drivers_parse(shell: str) -> None:
    _check_syntax(shell, RUNTIMES / f"runtime.{shell}")
    for driver in sorted(DRIVERS.glob(f"*.{shell}")):
        _check_syntax(shell, driver)


@pytest.mark.parametrize("shell", SHELL_NAMES)
@pytest.mark.parametrize("name", FIXTURE_NAMES)
def test_generated_script_parses(name: str, shell: ShellTarget, tmp_path: Path) -> None:
    _check_syntax(shell, write_script(load_fixture(name), shell, tmp_path))


def test_bash_runtime_passes_shellcheck() -> None:
    _shellcheck(RUNTIMES / "runtime.bash", *sorted(DRIVERS.glob("*.bash")))


@pytest.mark.parametrize("name", FIXTURE_NAMES)
def test_generated_bash_script_passes_shellcheck(name: str, tmp_path: Path) -> None:
    _shellcheck(write_script(load_fixture(name), "bash", tmp_path))


def test_bash_script_loads_quietly(tmp_path: Path) -> None:
    script = write_script(load_fixture("fx-tree"), "bash", tmp_path)

    # Twice, with "nounset" on: completion scripts get re-sourced by users.
    result = run_shell(
        "bash",
        ["-c", 'set -u; source "$1"; source "$1"; complete -p fx-tree', "bash", str(script)],
        cwd=tmp_path,
    )

    assert result.stderr == ""
    assert result.stdout.strip() == "complete -o nosort -F _cliha_fx_2dtree_complete fx-tree"


def test_bash_script_loads_inside_a_function(tmp_path: Path) -> None:
    """bash-completion sources completion files lazily, from within a function."""

    script = write_script(load_fixture("fx-tree"), "bash", tmp_path)
    code = (
        'loader() { source "$1"; }; loader "$1"; '
        '_cliha_fx_2dtree_resolve my; echo "$_cliha_fx_2dtree_kind ${_cliha_fx_2dtree_vals[*]}"'
    )

    result = run_shell("bash", ["-c", code, "bash", str(script)], cwd=tmp_path)

    assert result.stderr == ""
    assert result.stdout.strip() == "cand my-group"


def test_bash_script_is_inert_in_an_old_bash(tmp_path: Path) -> None:
    """macOS still ships bash 3.2, which cannot run the script or Click's own."""

    old_bash = Path("/bin/bash")
    version = subprocess.run(
        [str(old_bash), "-c", "echo ${BASH_VERSINFO[0]}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if version.returncode != 0 or int(version.stdout or 9) >= 4:
        pytest.skip("no bash older than 4 on this machine")
    script = write_script(load_fixture("fx-tree"), "bash", tmp_path)

    result = subprocess.run(
        [str(old_bash), "--noprofile", "--norc", "-c", 'source "$1"; complete -p fx-tree', "bash"]
        + [str(script)],
        capture_output=True,
        text=True,
        check=False,
    )

    assert "_cliha_fx_2dtree" not in result.stdout
    assert "syntax error" not in result.stderr
    assert "_cliha_fx_2dtree" not in result.stderr


def test_zsh_script_loads_quietly_when_sourced(tmp_path: Path) -> None:
    script = write_script(load_fixture("fx-tree"), "zsh", tmp_path)
    code = (
        "autoload -Uz compinit && compinit -D -u; "
        "source $1; source $1; print -r -- $_comps[fx-tree]"
    )

    result = run_shell("zsh", ["-c", code, "zsh", str(script)], cwd=tmp_path)

    assert result.stderr == ""
    assert result.stdout.strip() == "_cliha_fx_2dtree_complete"


def test_zsh_script_explains_itself_without_compinit(tmp_path: Path) -> None:
    script = write_script(load_fixture("fx-tree"), "zsh", tmp_path)

    result = run_shell("zsh", ["-c", "source $1; print loaded", "zsh", str(script)], cwd=tmp_path)

    assert result.stdout.strip() == "loaded"
    assert "compinit" in result.stderr
    assert "command not found" not in result.stderr


def test_zsh_script_autoloads_from_fpath_and_loads_its_tables_once(tmp_path: Path) -> None:
    functions_dir = tmp_path / "functions"
    functions_dir.mkdir()
    script = write_script(load_fixture("fx-tree"), "zsh", tmp_path)
    shutil.copy(script, functions_dir / "_fx-tree")
    code = """
        fpath=($1 $fpath)
        autoload -Uz compinit && compinit -D -u
        print -r -- "handler: $_comps[fx-tree]"
        compadd() { print -r -- "compadd: ${(P)@[-1]}" }
        _describe() { : }
        words=(fx-tree my-group sub --sub-opt '') CURRENT=5
        _fx-tree
        print -r -- "body:" $=functions[_fx-tree]
        _cliha_fx_2dtree_nf=()
        _fx-tree
        print -r -- "tables: $#_cliha_fx_2dtree_nf"
    """

    result = run_shell("zsh", ["-c", code, "zsh", str(functions_dir)], cwd=tmp_path)

    assert result.stderr == ""
    assert result.stdout.splitlines() == [
        "handler: _fx-tree",
        "compadd: a b ab",
        'body: _cliha_fx_2dtree_complete "$@"',
        # The second call did not run the file again, so the tables stayed as they were.
        "tables: 0",
    ]


def test_fish_script_loads_quietly(tmp_path: Path) -> None:
    script = write_script(load_fixture("fx-tree"), "fish", tmp_path)
    code = "source $argv[1]; source $argv[1]; complete --command fx-tree"

    result = run_shell("fish", ["-c", code, str(script)], cwd=tmp_path)

    assert result.stderr == ""
    assert "_cliha_fx_2dtree_complete" in result.stdout
    assert "--no-files" in result.stdout or " -f " in result.stdout


# Each snippet prints the functions and variables that loading and using the
# script added to the session.
_NEW_NAMES = {
    "bash": """
        names() { compgen -A function; compgen -v; }
        compopt() { :; }
        COMP_WORDS=(prog --level I) COMP_CWORD=2 COMPREPLY=()
        before=$(names)
        source "$1"
        "$2_resolve" I --level
        "$2_resolve" '' --nope
        "$2_complete" prog
        while IFS= read -r name; do
            [[ $'\\n'"$before"$'\\n' == *$'\\n'"$name"$'\\n'* ]] || printf '%s\\n' "$name"
        done < <(names)
    """,
    "zsh": """
        compdef() { : }; compadd() { : }; _describe() { : }; _path_files() { : }; compset() { : }
        typeset -ga words; words=(prog --level I)
        integer -g CURRENT=3
        typeset -ga before after
        before=(${(k)functions} ${(k)parameters})
        source $1
        $2_resolve I --level
        $2_resolve '' --nope
        $2_complete
        after=(${(k)functions} ${(k)parameters})
        print -l -- ${after:|before}
    """,
    "fish": """
        set -l before (functions --all --names) (set --names)
        source $argv[1]
        $argv[2]_resolve I --level
        $argv[2]_resolve '' --nope
        for name in (functions --all --names) (set --names)
            contains -- $name $before
            or echo $name
        end
    """,
}

# Names the snippets themselves create, and COMPREPLY, which is bash's protocol.
_SNIPPET_NAMES = {"before", "after", "names", "name", "COMPREPLY"}


@pytest.mark.parametrize("shell", SHELL_NAMES)
def test_script_defines_nothing_outside_its_prefix(shell: ShellTarget, tmp_path: Path) -> None:
    script = write_script(load_fixture("values"), shell, tmp_path)
    prefix = function_prefix("values")

    result = run_shell(
        shell,
        ["-c", _NEW_NAMES[shell], *(["sh"] if shell != "fish" else [])] + [str(script), prefix],
        cwd=tmp_path,
    )

    assert result.stderr == ""
    new_names = set(result.stdout.split()) - _SNIPPET_NAMES
    assert new_names, "the script defined nothing at all"
    assert sorted(name for name in new_names if not name.startswith(f"{prefix}_")) == []


@pytest.mark.parametrize("shell", SHELL_NAMES)
def test_two_programs_share_a_session(shell: ShellTarget, tmp_path: Path) -> None:
    """Each script keeps answering for its own program after the other is loaded."""

    names = ("fx-tree", "values", "arguments")
    fixtures = [load_fixture(name) for name in names]
    scripts = [write_script(fixture, shell, tmp_path) for fixture in fixtures]
    session = tmp_path / f"session.{shell}"
    session.write_text("".join(f"source '{script}'\n" for script in scripts), encoding="utf-8")

    for fixture in fixtures:
        cases = fixture.cases[::7]
        answers = resolve_in_shell(shell, session, function_prefix(fixture.name), cases)

        for case, answer in zip(cases, answers, strict=True):
            expected = expected_answer(resolve(fixture.model, case.words, case.incomplete), shell)
            assert answer == expected, f"{fixture.name}: {case}"


def test_prefixes_of_different_programs_never_collide() -> None:
    names = ["my-app", "my_app", "my.app", "my_2dapp", "my__app", "MY-APP", "my app", "myapp", "é"]

    prefixes = [function_prefix(name) for name in names]

    assert len(set(prefixes)) == len(names)
    for prefix in prefixes:
        assert prefix.isascii()
        assert prefix.replace("_", "a").isalnum()
