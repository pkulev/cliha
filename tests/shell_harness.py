"""Invoke generated completion walkers and Click's own completion protocol."""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import click
import pytest

from cliha.emit import ShellTarget, emit_completion_script
from cliha.extract import extract_hybrid_metadata
from cliha.metadata import HybridMetadata
from cliha.static_index import completion_func_name, completion_var


SHELLS: tuple[ShellTarget, ...] = ("bash", "zsh", "fish")


@dataclass(frozen=True, slots=True)
class ShellResult:
    returncode: int
    values: tuple[str, ...]
    stderr: str

    @property
    def value_set(self) -> set[str]:
        return set(self.values)


def require_shell(shell: str) -> None:
    if shutil.which(shell) is None:
        pytest.skip(f"{shell} is not installed")


def venv_binary(name: str) -> Path:
    candidate = Path(sys.executable).resolve().parent / name
    if candidate.exists():
        return candidate
    located = shutil.which(name)
    if located is None:
        pytest.skip(f"{name} executable is not available")
    return Path(located)


def click_runtime_complete(
    binary: Path,
    *,
    prog_name: str,
    args: list[str],
    incomplete: str,
) -> tuple[str, ...]:
    """Return Click bash-protocol plain completions for *args* + *incomplete*."""

    words = [prog_name, *args, incomplete]
    env = os.environ.copy()
    env["COMP_WORDS"] = " ".join(words)
    env["COMP_CWORD"] = str(len(words) - 1)
    env[completion_var(prog_name)] = "bash_complete"
    result = subprocess.run(
        [str(binary)],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    values: list[str] = []
    for line in result.stdout.splitlines():
        if not line.startswith("plain,"):
            continue
        values.append(line.split(",", 1)[1])
    return tuple(values)


def allowed_click_extras(metadata: HybridMetadata, args: list[str], incomplete: str) -> set[str]:
    """Click values that hybrid static completion is allowed to omit."""

    extras = {"--help"}
    if not incomplete.startswith("-"):
        return extras

    command = metadata.root
    path: tuple[str, ...] = ()
    pending: str | None = None
    for token in args:
        if pending is not None:
            pending = None
            continue
        if token.startswith("-"):
            for param in command.parameters:
                if token in param.opts or token in param.secondary_opts:
                    if param.takes_value:
                        pending = param.name
                    break
            continue
        if token in command.subcommands:
            path = (*path, token)
            next_command = metadata.command_by_path(path)
            if next_command is None:
                break
            command = next_command

    for param in command.parameters:
        extras.update(param.secondary_opts)
    return extras


def emit_script(command: click.Command, *, prog_name: str, shell: ShellTarget) -> str:
    metadata = extract_hybrid_metadata(command, prog_name=prog_name)
    return emit_completion_script(metadata, shell)


def run_static_walker(
    *,
    shell: ShellTarget,
    script: str,
    prog_name: str,
    args: list[str],
    incomplete: str,
    tmp_path: Path,
) -> ShellResult:
    require_shell(shell)
    script_path = tmp_path / f"{prog_name}.{shell}"
    script_path.write_text(script, encoding="utf-8")
    static_func = f"{completion_func_name(prog_name)}_static"
    quoted_args = " ".join(shlex.quote(arg) for arg in args)
    quoted_incomplete = shlex.quote(incomplete)

    if shell == "bash":
        command = f"""
            set -euo pipefail
            source {shlex.quote(str(script_path))}
            COMPREPLY=()
            set +e
            {static_func} {quoted_args} {quoted_incomplete}
            walker_rc=$?
            set -e
            printf 'STATUS:%s\\n' "$walker_rc"
            printf '%s\\n' "${{COMPREPLY[@]}}"
        """
    elif shell == "zsh":
        command = f"""
            set -e
            compdef() {{ : }}
            source {shlex.quote(str(script_path))}
            reply=()
            set +e
            {static_func} -- {quoted_args} {quoted_incomplete}
            walker_rc=$?
            set -e
            print -r -- STATUS:$walker_rc
            print -rl -- $reply
        """
    else:
        command = f"""
            source {shlex.quote(str(script_path))}
            set reply
            {static_func} {quoted_args} {quoted_incomplete}
            echo STATUS:$status
            printf '%s\\n' $reply
        """

    result = subprocess.run(
        [shell, "-c", command],
        capture_output=True,
        text=True,
        check=False,
    )
    status = result.returncode
    values: list[str] = []
    for line in result.stdout.splitlines():
        if line.startswith("STATUS:"):
            status = int(line.split(":", 1)[1] or "1")
            continue
        if line:
            values.append(line)
    return ShellResult(returncode=status, values=tuple(values), stderr=result.stderr)
