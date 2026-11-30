"""Real-world completion tests for cliha and Flask across bash, zsh, and fish."""

from __future__ import annotations

import contextlib
import io
from pathlib import Path

import click
import pytest

from cliha.__main__ import cli as cliha_cli
from cliha.emit import ShellTarget
from cliha.extract import extract_hybrid_metadata
from cliha.metadata import HybridMetadata
from cliha.resolve import resolve_static_completions
from tests.shell_harness import (
    SHELLS,
    allowed_click_extras,
    click_runtime_complete,
    emit_script,
    run_static_walker,
    venv_binary,
)


Case = tuple[list[str], str]

CLIHA_CASES: tuple[Case, ...] = (
    ([], ""),
    ([], "gen"),
    (["generate"], "--"),
    (["generate", "--shell"], ""),
    (["generate", "--shell"], "z"),
    (["install"], "--"),
    (["generate"], ""),
)

FLASK_CASES: tuple[Case, ...] = (
    ([], ""),
    ([], "ru"),
    (["routes"], "--"),
    (["routes", "--sort"], ""),
    (["routes", "--sort"], "m"),
    (["run"], "--"),
    (["run", "--cert"], ""),
    (["shell"], "--"),
)


@pytest.fixture(scope="module")
def cliha_metadata() -> HybridMetadata:
    return extract_hybrid_metadata(cliha_cli, prog_name="cliha")


@pytest.fixture(scope="module")
def flask_cli() -> click.Command:
    pytest.importorskip("flask")
    from flask.cli import cli as flask_group

    return flask_group


@pytest.fixture(scope="module")
def flask_metadata(flask_cli: click.Command) -> HybridMetadata:
    with contextlib.redirect_stderr(io.StringIO()):
        return extract_hybrid_metadata(flask_cli, prog_name="flask")


@pytest.fixture(scope="module")
def cliha_scripts() -> dict[str, str]:
    return {shell: emit_script(cliha_cli, prog_name="cliha", shell=shell) for shell in SHELLS}


@pytest.fixture(scope="module")
def flask_scripts(flask_cli: click.Command) -> dict[str, str]:
    with contextlib.redirect_stderr(io.StringIO()):
        return {shell: emit_script(flask_cli, prog_name="flask", shell=shell) for shell in SHELLS}


@pytest.mark.realworld
@pytest.mark.parametrize("shell", SHELLS)
@pytest.mark.parametrize(("args", "incomplete"), CLIHA_CASES)
def test_cliha_static_walker_matches_resolver(
    tmp_path: Path,
    cliha_metadata: HybridMetadata,
    cliha_scripts: dict[str, str],
    shell: ShellTarget,
    args: list[str],
    incomplete: str,
) -> None:
    _assert_static_matches_resolver(
        tmp_path=tmp_path,
        metadata=cliha_metadata,
        script=cliha_scripts[shell],
        prog_name="cliha",
        binary=venv_binary("cliha"),
        shell=shell,
        args=args,
        incomplete=incomplete,
    )


@pytest.mark.realworld
@pytest.mark.parametrize("shell", SHELLS)
@pytest.mark.parametrize(("args", "incomplete"), FLASK_CASES)
def test_flask_static_walker_matches_resolver(
    tmp_path: Path,
    flask_metadata: HybridMetadata,
    flask_scripts: dict[str, str],
    shell: ShellTarget,
    args: list[str],
    incomplete: str,
) -> None:
    _assert_static_matches_resolver(
        tmp_path=tmp_path,
        metadata=flask_metadata,
        script=flask_scripts[shell],
        prog_name="flask",
        binary=venv_binary("flask"),
        shell=shell,
        args=args,
        incomplete=incomplete,
    )


def _assert_static_matches_resolver(
    *,
    tmp_path: Path,
    metadata: HybridMetadata,
    script: str,
    prog_name: str,
    binary: Path,
    shell: ShellTarget,
    args: list[str],
    incomplete: str,
) -> None:
    expected = resolve_static_completions(metadata, args, incomplete)
    result = run_static_walker(
        shell=shell,
        script=script,
        prog_name=prog_name,
        args=args,
        incomplete=incomplete,
        tmp_path=tmp_path,
    )

    assert result.value_set == set(expected or ()), result.stderr
    if expected is None:
        assert result.returncode != 0, result.stderr
        return
    if expected:
        assert result.returncode == 0, result.stderr

    runtime = click_runtime_complete(
        binary,
        prog_name=prog_name,
        args=args,
        incomplete=incomplete,
    )
    extras = allowed_click_extras(metadata, args, incomplete)
    assert set(expected) <= set(runtime)
    assert set(runtime) - set(expected) <= extras
