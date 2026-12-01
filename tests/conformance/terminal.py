"""Press TAB in a real interactive shell and see what the command line becomes.

Nothing is stubbed here: the shell runs on a pseudo-terminal, the completion
script is loaded the way a user loads it, and the shell's own line editor
inserts the completion.
"""

from __future__ import annotations

import os
import re
import select
import shutil
import tempfile
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from tests.conformance.shells import require_shell, utf8_locale


#: How each shell is started and prepared; ``{script}`` is the completion script.
_SETUP: dict[str, tuple[tuple[str, ...], str]] = {
    "bash": (
        ("--noprofile", "--norc", "-i"),
        "source {script}",
    ),
    "zsh": (
        ("-f", "-i"),
        "autoload -Uz compinit && compinit -D -u && source {script}",
    ),
}

TERMINAL_SHELLS = tuple(_SETUP)

_READY = "cliha-terminal-ready"
_RESULT = re.compile(r"^<<(.*)>>\r?$", re.MULTILINE)
_TIMEOUT = 30.0


def press_tab(
    shell: str,
    script: Path,
    lines: Sequence[str],
    *,
    cwd: Path,
    env: Mapping[str, str] | None = None,
) -> list[str]:
    """Type each of *lines*, press TAB once, and return the resulting lines.

    The lines must not contain single quotes: the result is read back by
    turning the edited line into ``echo '<<line>>'`` and running it.
    """

    import pty

    flags, setup = _SETUP[shell]
    binary = require_shell(shell)
    # The shell must not leave files behind in *cwd*: they would be completed.
    home = tempfile.mkdtemp(prefix="cliha-home-")
    full_env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": home,
        "HISTFILE": "/dev/null",
        "LC_ALL": utf8_locale(),
        "TERM": "dumb",
        "PS1": "$ ",
    }
    full_env.update(env or {})

    pid, fd = pty.fork()
    if pid == 0:  # pragma: no cover - the child process
        os.chdir(cwd)
        os.execve(binary, [binary, *flags], full_env)

    try:
        os.write(fd, f"{setup.format(script=script)}; echo {_READY[:5]}''{_READY[5:]}\n".encode())
        started = _read_until(fd, lambda text: _READY in text)
        assert _READY in started, f"{shell} did not start:\n{started}"

        results: list[str] = []
        for line in lines:
            # TAB, then Ctrl-A and Ctrl-E to wrap whatever the line has become.
            os.write(fd, f"{line}\t\x01echo '<<\x05>>'\n".encode())
            output = _read_until(fd, lambda text: _RESULT.search(text) is not None)
            match = _RESULT.search(output)
            assert match is not None, f"no result for {line!r} in:\n{output}"
            results.append(match.group(1))
        return results
    finally:
        try:
            os.write(fd, b"\x03exit\n")
        except OSError:
            pass
        os.close(fd)
        os.waitpid(pid, 0)
        shutil.rmtree(home, ignore_errors=True)


def _read_until(fd: int, done: Callable[[str], bool]) -> str:
    deadline = time.monotonic() + _TIMEOUT
    data = b""
    while time.monotonic() < deadline:
        text = data.decode("utf-8", "replace")
        if done(text):
            return text
        ready, _, _ = select.select([fd], [], [], 0.1)
        if ready:
            try:
                chunk = os.read(fd, 65536)
            except OSError:
                break
            if not chunk:
                break
            data += chunk
    return data.decode("utf-8", "replace")
