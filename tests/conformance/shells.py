"""Find and run the shells the conformance suite needs."""

from __future__ import annotations

import functools
import os
import re
import shlex
import shutil
import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from cliha.emit import SHELLS, ShellTarget, emit_completion_script
from cliha.emit._tables import one_line
from cliha.resolve import Answer, Candidates, Defer, Dirs, Files
from tests.conformance.cases import Case
from tests.conformance.support import REPO_ROOT, Fixture, unavailable


DRIVERS = Path(__file__).parent / "drivers"

SHELL_NAMES: tuple[ShellTarget, ...] = SHELLS

#: Where package managers put shells that are newer than the system ones.
_EXTRA_DIRS = ("/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin")

#: How to start each shell without reading the user's configuration.
_FLAGS: dict[str, tuple[str, ...]] = {
    "bash": ("--noprofile", "--norc"),
    "zsh": ("-f",),
    "fish": ("--no-config",),
}

_SEPARATOR = "\x1f"


@functools.cache
def find_shell(name: str) -> str | None:
    """Return a usable binary of the shell, or None.

    ``CLIHA_TEST_BASH`` and friends override the search. macOS ships bash 3.2,
    which is older than what Click and cliha support, so it is passed over.
    """

    override = os.environ.get(f"CLIHA_TEST_{name.upper()}")
    if override:
        return override

    directories = [*os.environ.get("PATH", "").split(os.pathsep), *_EXTRA_DIRS]
    for directory in dict.fromkeys(directories):
        candidate = shutil.which(name, path=directory) if directory else None
        if candidate and (name != "bash" or _bash_is_supported(candidate)):
            return candidate
    return None


def _bash_is_supported(binary: str) -> bool:
    probe = subprocess.run(
        [binary, "--noprofile", "--norc", "-c", 'echo "${BASH_VERSINFO[0]} ${BASH_VERSINFO[1]}"'],
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        major, minor = (int(part) for part in probe.stdout.split())
    except ValueError:
        return False
    return (major, minor) >= (4, 4)


@functools.cache
def _installed_locales() -> frozenset[str]:
    try:
        listing = subprocess.run(["locale", "-a"], capture_output=True, text=True, check=False)
    except OSError:
        return frozenset()
    # glibc spells the codeset "utf8", the BSDs "UTF-8".
    return frozenset(
        line.strip().lower().replace("utf-8", "utf8") for line in listing.stdout.split()
    )


def has_locale(name: str) -> bool:
    return name in ("C", "POSIX") or name.lower().replace("utf-8", "utf8") in _installed_locales()


@functools.cache
def utf8_locale() -> str:
    """Return a UTF-8 locale that exists on this machine."""

    override = os.environ.get("CLIHA_TEST_LOCALE")
    if override:
        return override
    for name in ("en_US.UTF-8", "C.UTF-8"):
        if has_locale(name):
            return name
    return "C"


def require_shell(name: str) -> str:
    """Return the shell binary; skip the test without it, or fail in CI."""

    binary = find_shell(name)
    if binary is None:
        unavailable(f"shell {name!r}")
        raise AssertionError("unreachable")
    return binary


def run_shell(
    name: str,
    args: Sequence[str],
    *,
    stdin: str = "",
    env: Mapping[str, str] | None = None,
    cwd: Path | None = None,
    timeout: float = 120,
) -> subprocess.CompletedProcess[str]:
    """Run the shell with a clean configuration and a UTF-8 locale."""

    full_env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(cwd) if cwd is not None else os.environ.get("HOME", "/"),
        "LC_ALL": utf8_locale(),
        "TERM": "dumb",
    }
    full_env.update(env or {})
    return subprocess.run(
        [require_shell(name), *_FLAGS[name], *args],
        input=stdin,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=full_env,
        cwd=cwd,
        timeout=timeout,
        check=False,
    )


def write_script(fixture: Fixture, shell: ShellTarget, directory: Path) -> Path:
    """Write the completion script of *fixture* for *shell* into *directory*."""

    path = directory / f"{fixture.name}.{shell}"
    path.write_text(emit_completion_script(fixture.model, shell), encoding="utf-8")
    return path


ShellAnswer = tuple[str, tuple[tuple[str, str], ...]]


def expected_answer(answer: Answer, shell: str) -> ShellAnswer:
    """Express an answer of the resolver the way the shell driver reports it."""

    if isinstance(answer, Candidates):
        # bash has nowhere to show help, so its tables carry none.
        return "cand", tuple(
            (item.value, "" if shell == "bash" else one_line(item.help)) for item in answer.items
        )
    if isinstance(answer, Files):
        return "files", ()
    if isinstance(answer, Dirs):
        return "dirs", ()
    if isinstance(answer, Defer):
        return "defer", ()
    return "none", ()


def resolve_in_shell(
    shell: ShellTarget,
    script: Path,
    prefix: str,
    cases: Sequence[Case],
    *,
    env: Mapping[str, str] | None = None,
) -> list[ShellAnswer]:
    """Resolve every case in one process of *shell* and return its answers."""

    lines = [
        _SEPARATOR.join([str(index), case.incomplete, *case.words])
        for index, case in enumerate(cases)
    ]
    result = run_shell(
        shell,
        [str(DRIVERS / f"resolve.{shell}"), str(script), prefix],
        stdin="".join(f"{line}\n" for line in lines),
        env=env,
    )
    assert result.returncode == 0, result.stderr
    assert result.stderr == "", result.stderr

    answers: list[ShellAnswer] = []
    # Not splitlines(): the record separator in zsh answers is a line boundary to it.
    for index, line in enumerate(result.stdout.removesuffix("\n").split("\n")):
        number, kind, *items = line.split(_SEPARATOR)
        assert int(number) == index, f"answers out of order at line {index}: {line!r}"
        answers.append((kind, tuple(_split_item(item, shell) for item in items)))
    assert len(answers) == len(cases), f"{len(answers)} answers for {len(cases)} cases"
    return answers


def _split_item(item: str, shell: str) -> tuple[str, str]:
    if shell == "bash":
        return item, ""
    value, _, help_text = item.partition("\x1e" if shell == "zsh" else "\t")
    return value, help_text


def bash_words(line: str) -> list[str]:
    """Split a command line into ``COMP_WORDS``, as bash does for plain lines.

    bash also breaks words at ``=`` and ``:`` (``COMP_WORDBREAKS``), and the
    word under the cursor is empty after a space.
    """

    words: list[str] = []
    for chunk in line.split():
        words.extend(part for part in re.split(r"([=:]+)", chunk) if part)
    if not line or line[-1].isspace():
        words.append("")
    return words


def zsh_words(line: str) -> list[str]:
    """Split a command line into ``words``, as zsh does for plain lines."""

    words = line.split()
    if not line or line[-1].isspace():
        words.append("")
    return words


def complete_in_shell(
    shell: ShellTarget,
    script: Path,
    prog_name: str,
    lines: Sequence[str],
    *,
    cwd: Path,
    env: Mapping[str, str] | None = None,
) -> list[list[str]]:
    """Complete each command line through the entry point the shell would call.

    Returns, per line, what the driver in ``drivers/complete.*`` recorded.
    """

    requests: list[str] = []
    for index, line in enumerate(lines):
        if shell == "bash":
            words = bash_words(line)
            fields = [str(len(words) - 1), *words]
        elif shell == "zsh":
            words = zsh_words(line)
            fields = [str(len(words)), *words]
        else:
            fields = [line]
        requests.append(_SEPARATOR.join([str(index), *fields]))

    arguments = [str(DRIVERS / f"complete.{shell}"), str(script)]
    if shell != "fish":
        arguments.append(prog_name)
    result = run_shell(
        shell,
        arguments,
        stdin="".join(f"{request}\n" for request in requests),
        env=env,
        cwd=cwd,
    )
    assert result.returncode == 0, result.stderr

    answers: list[list[str]] = []
    for index, line in enumerate(result.stdout.removesuffix("\n").split("\n")):
        number, *items = line.split(_SEPARATOR)
        assert int(number) == index, f"answers out of order at line {index}: {line!r}"
        answers.append(items)
    assert len(answers) == len(lines), f"{len(answers)} answers for {len(lines)} lines"
    return answers


def expected_at_entry_point(answer: Answer, shell: str) -> list[str]:
    """What ``complete_in_shell`` reports when the script gives *answer* statically."""

    kind, items = expected_answer(answer, shell)
    assert kind != "defer", "a deferred answer comes from the program"

    if shell == "bash":
        option = {"files": "-o default", "dirs": "-o dirnames"}.get(kind, "")
        return [option, *(value for value, _ in items)]
    if shell == "zsh":
        if kind in ("files", "dirs"):
            return [kind]
        # Described candidates are added first, as in Click's own script.
        described = [f"plain\x1e{value}\x1e{help_text}" for value, help_text in items if help_text]
        bare = [f"plain\x1e{value}\x1e" for value, help_text in items if not help_text]
        return described + bare

    assert kind in ("cand", "none"), "fish lists real files"
    return sorted(f"{value}\t{help_text}" if help_text else value for value, help_text in items)


def install_program(directory: Path, name: str, body: str) -> Path:
    """Write an executable called *name* into *directory*."""

    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text(body, encoding="utf-8")
    path.chmod(0o755)
    return path


def install_fixture_program(directory: Path, name: str) -> Path:
    """Make the fixture *name* runnable as a command, completion protocol included."""

    return install_program(
        directory,
        name,
        "#!/bin/sh\n"
        f"PYTHONPATH={shlex.quote(str(REPO_ROOT))} PYTHONDONTWRITEBYTECODE=1 "
        f"exec {shlex.quote(sys.executable)} -m tests.conformance.app {shlex.quote(name)} "
        '"$@"\n',
    )


def install_fake_program(directory: Path, name: str, complete_var: str) -> Path:
    """Install a stand-in for the application.

    It appends ``instruction|COMP_WORDS|COMP_CWORD`` to ``$CLIHA_TEST_LOG`` for
    every completion request and answers with two fixed candidates, in the
    reply format Click uses for the shell that asks.
    """

    return install_program(
        directory,
        name,
        f"""#!/bin/sh
instruction=${complete_var}
words=$(printf '%s' "$COMP_WORDS" | tr '\\n' ' ')
printf '%s|%s|%s\\n' "$instruction" "$words" "$COMP_CWORD" >>"$CLIHA_TEST_LOG"
case $instruction in
    bash_complete)
        printf 'plain,dyn-one\\nplain,dyn-two\\n'
        ;;
    zsh_complete)
        printf 'plain\\ndyn-one\\nFirst.\\nplain\\ndyn-two\\n_\\n'
        ;;
    fish_complete)
        if [ "$CLIHA_TEST_FISH_REPLY" = lines ]; then
            printf 'plain\\ndyn-one\\nFirst.\\nplain\\ndyn-two\\n_\\n'
        else
            printf 'plain,dyn-one\\tFirst.\\nplain,dyn-two\\n'
        fi
        ;;
esac
""",
    )
