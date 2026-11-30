from __future__ import annotations

import shlex
import subprocess
from pathlib import Path

import click

from cliha import dynamic_completion, emit_completion_script, extract_hybrid_metadata
from cliha.resolve import resolve_static_completions
from cliha.static_index import completion_func_name
from tests.shell_harness import require_shell


def _sample_cli() -> click.Group:
    @click.group()
    def cli() -> None:
        pass

    @cli.command()
    @click.option("--format", type=click.Choice(["json", "yaml"]))
    @click.option("--verbose", is_flag=True)
    def run(format: str, verbose: bool) -> None:
        del format, verbose

    @cli.command()
    def list_items() -> None:
        pass

    return cli


def test_resolve_static_subcommands() -> None:
    metadata = extract_hybrid_metadata(_sample_cli())
    assert resolve_static_completions(metadata, [], "") == ("list-items", "run")


def test_resolve_static_subcommand_prefix() -> None:
    metadata = extract_hybrid_metadata(_sample_cli())
    assert resolve_static_completions(metadata, [], "ru") == ("run",)


def test_resolve_static_options() -> None:
    metadata = extract_hybrid_metadata(_sample_cli())
    assert resolve_static_completions(metadata, ["run"], "--") == ("--format", "--verbose")


def test_resolve_static_choices() -> None:
    metadata = extract_hybrid_metadata(_sample_cli())
    assert resolve_static_completions(metadata, ["run", "--format"], "") == ("json", "yaml")
    assert resolve_static_completions(metadata, ["run", "--format"], "y") == ("yaml",)


def test_resolve_returns_none_for_dynamic_option() -> None:
    def complete_users(
        ctx: click.Context,
        param: click.Parameter,
        incomplete: str,
    ) -> list[str]:
        # If the completion callback is called during static resolution,
        # we'd lose the whole "don't import/execute the app on hot path" goal.
        raise AssertionError("dynamic completion callback was called")

    @click.command()
    @click.option("--user", shell_complete=dynamic_completion(complete_users))
    def cli(user: str) -> None:
        del user

    metadata = extract_hybrid_metadata(cli)
    assert resolve_static_completions(metadata, ["--user"], "") is None


def test_emit_bash_contains_static_and_fallback() -> None:
    metadata = extract_hybrid_metadata(_sample_cli(), prog_name="mycli")
    script = emit_completion_script(metadata, "bash")

    assert "CLIHA_SUBCMDS__root_=" in script
    assert "CLIHA_OPTS_run=" in script
    assert '_cliha_read "CLIHA_SUBCMDS_${key}"' in script
    assert "${!varname}" in script
    assert "_MYCLI_COMPLETE=bash_complete" in script
    assert "complete -o nosort -F" in script


def test_emit_zsh_and_fish() -> None:
    metadata = extract_hybrid_metadata(_sample_cli(), prog_name="mycli")
    zsh = emit_completion_script(metadata, "zsh")
    fish = emit_completion_script(metadata, "fish")

    assert "#compdef mycli" in zsh
    assert "_MYCLI_COMPLETE=zsh_complete" in zsh
    assert "print -r -- ${(P)varname}" in zsh
    assert "args[-1]=()" in zsh
    assert '[[ "$1" == "--" ]] && shift' in zsh
    assert '_static -- "${cli_args[@]}" "$incomplete"' in zsh
    assert "words[@]:1:$((CURRENT-2))" in zsh
    assert "complete --no-files --command mycli" in fish
    assert "_MYCLI_COMPLETE=fish_complete" in fish


def test_bash_static_walker_sources_and_completes(tmp_path: Path) -> None:
    require_shell("bash")
    metadata = extract_hybrid_metadata(_sample_cli(), prog_name="mycli")
    script_path = tmp_path / "complete.bash"
    script_path.write_text(emit_completion_script(metadata, "bash"), encoding="utf-8")
    static_func = f"{completion_func_name('mycli')}_static"

    cases = [
        ([], "", {"list-items", "run"}),
        (["run"], "--", {"--format", "--verbose"}),
        (["run", "--format"], "", {"json", "yaml"}),
    ]

    for args, incomplete, expected in cases:
        args_part = " ".join(shlex.quote(arg) for arg in args)
        command = f"""
            set -euo pipefail
            source {shlex.quote(str(script_path))}
            COMPREPLY=()
            {static_func} {args_part} {shlex.quote(incomplete)}
            printf '%s\\n' "${{COMPREPLY[@]}}"
        """
        result = subprocess.run(
            ["bash", "-c", command],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr
        assert "bad substitution" not in result.stderr
        assert set(result.stdout.split()) == expected


def test_resolve_static_subcommands_not_repeated_after_selection() -> None:
    metadata = extract_hybrid_metadata(_sample_cli())
    assert resolve_static_completions(metadata, ["generate"], "") is None
    assert resolve_static_completions(metadata, ["run"], "") is None


def test_bash_static_walker_splits_with_newline_ifs(tmp_path: Path) -> None:
    require_shell("bash")
    metadata = extract_hybrid_metadata(_sample_cli(), prog_name="mycli")
    script_path = tmp_path / "complete.bash"
    script_path.write_text(emit_completion_script(metadata, "bash"), encoding="utf-8")
    static_func = f"{completion_func_name('mycli')}_static"

    command = f"""
        set -euo pipefail
        IFS=$'\\n'
        source {shlex.quote(str(script_path))}
        COMPREPLY=()
        {static_func} "" ""
        printf '%s|' "${{COMPREPLY[@]}}"
    """
    result = subprocess.run(
        ["bash", "-c", command],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == "list-items|run|"


def test_zsh_static_walker_sources_and_completes(tmp_path: Path) -> None:
    require_shell("zsh")
    metadata = extract_hybrid_metadata(_sample_cli(), prog_name="mycli")
    script_path = tmp_path / "complete.zsh"
    script_path.write_text(emit_completion_script(metadata, "zsh"), encoding="utf-8")
    static_func = f"{completion_func_name('mycli')}_static"

    cases = [
        ([], "", {"list-items", "run"}),
        (["run"], "--", {"--format", "--verbose"}),
        (["run", "--format"], "", {"json", "yaml"}),
    ]

    for args, incomplete, expected in cases:
        args_part = " ".join(shlex.quote(arg) for arg in args)
        command = f"""
            set -e
            compdef() {{ : }}
            source {shlex.quote(str(script_path))}
            reply=()
            {static_func} -- {args_part} {shlex.quote(incomplete)}
            print -rl -- $reply
        """
        result = subprocess.run(
            ["zsh", "-c", command],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr
        assert "invalid subscript range" not in result.stderr
        assert set(result.stdout.split()) == expected


def test_zsh_static_walker_handles_empty_incomplete_argument(tmp_path: Path) -> None:
    require_shell("zsh")
    metadata = extract_hybrid_metadata(_sample_cli(), prog_name="mycli")
    script_path = tmp_path / "complete.zsh"
    script_path.write_text(emit_completion_script(metadata, "zsh"), encoding="utf-8")
    static_func = f"{completion_func_name('mycli')}_static"

    command = f"""
        set -e
        compdef() {{ : }}
        source {shlex.quote(str(script_path))}
        reply=()
        {static_func} -- ""
        print -l $reply
    """
    result = subprocess.run(
        ["zsh", "-c", command],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "invalid subscript range" not in result.stderr
    assert set(result.stdout.split()) == {"list-items", "run"}


def test_zsh_static_walker_skips_sibling_subcommands_after_selection(tmp_path: Path) -> None:
    require_shell("zsh")
    metadata = extract_hybrid_metadata(_sample_cli(), prog_name="mycli")
    script_path = tmp_path / "complete.zsh"
    script_path.write_text(emit_completion_script(metadata, "zsh"), encoding="utf-8")
    static_func = f"{completion_func_name('mycli')}_static"

    command = f"""
        set -e
        compdef() {{ : }}
        source {shlex.quote(str(script_path))}
        words=(mycli run "")
        CURRENT=3
        cli_args=()
        if (( CURRENT > 2 )); then
            cli_args=("${{words[@]:1:$((CURRENT-2))}}")
        fi
        incomplete="${{words[CURRENT]}}"
        reply=()
        {static_func} -- "${{cli_args[@]}}" "$incomplete"
        print -rl -- $reply
    """
    result = subprocess.run(
        ["zsh", "-c", command],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1, result.stderr
    assert result.stdout.strip() == ""


def test_fish_static_walker_sources_and_completes(tmp_path: Path) -> None:
    require_shell("fish")
    metadata = extract_hybrid_metadata(_sample_cli(), prog_name="mycli")
    script_path = tmp_path / "complete.fish"
    script_path.write_text(emit_completion_script(metadata, "fish"), encoding="utf-8")
    static_func = f"{completion_func_name('mycli')}_static"

    cases = [
        ([], "", {"list-items", "run"}),
        (["run"], "--", {"--format", "--verbose"}),
        (["run", "--format"], "", {"json", "yaml"}),
    ]

    for args, incomplete, expected in cases:
        args_part = " ".join(shlex.quote(arg) for arg in args)
        command = f"""
            source {shlex.quote(str(script_path))}
            set reply
            {static_func} {args_part} {shlex.quote(incomplete)}
            printf '%s\\n' $reply
        """
        result = subprocess.run(
            ["fish", "-c", command],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr
        assert set(result.stdout.split()) == expected
