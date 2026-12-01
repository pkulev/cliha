"""The emitters: tables, quoting, and how a script is put together."""

from __future__ import annotations

from importlib import resources
from pathlib import Path

import click
import pytest

from cliha import extract_model
from cliha.emit import SHELLS, ShellTarget, build_tables, emit_completion_script, function_prefix
from cliha.emit._render import fish_quote, load_runtime, sh_quote, wrap
from cliha.emit._tables import PLACEHOLDER, one_line
from tests.conformance.shells import require_shell, run_shell
from tests.conformance.support import FIXTURE_NAMES, load_fixture


def _sample() -> click.Command:
    @click.group()
    @click.option("--verbose", "-v", count=True, help="More\n    output.")
    def cli(**kwargs: object) -> None:
        pass

    @cli.command()
    @click.option("--fmt", type=click.Choice(["json", "YAML"], case_sensitive=False))
    @click.option("--tag", multiple=True)
    @click.option("--pair", nargs=2)
    @click.option("--secret", hidden=True)
    @click.argument("src", type=click.Path())
    @click.argument("rest", nargs=-1)
    def run(**kwargs: object) -> None:
        """Run it."""

    @cli.command(hidden=True)
    def internal() -> None:
        pass

    return cli


def test_tables_of_a_small_tree() -> None:
    tables = build_tables(extract_model(_sample(), prog_name="my-tool"))

    assert tables.prefix == "_cliha_my_2dtool"
    assert tables.complete_var == "_MY_TOOL_COMPLETE"
    assert tables.fallback_command == ""
    # Nodes in id order: the group, then its commands as Click lists them.
    assert tables.node_flags == ("g", "", "")
    assert tables.node_maxn == (0, 0, 2)
    # Hidden commands can be entered, but are not listed.
    assert dict(zip(tables.sub_keys, tables.sub_ids, strict=True)) == {"1 internal": 2, "1 run": 3}
    assert tables.cmd_start == (1, 2, 2, 2)
    assert tables.cmd_names == ("run",)
    assert tables.cmd_helps == ("Run it.",)

    codes = dict(zip(tables.opt_keys, tables.opt_codes, strict=True))
    assert codes["1 --verbose"] == codes["1 -v"] == "f1"
    assert codes["3 --fmt"] == "v4:1"
    assert codes["3 --pair"] == "v6:2"
    # Hidden options are known to the walk, but are not listed.
    assert codes["3 --secret"] == "v7:1"
    assert "--secret" not in tables.optl_names

    listed = dict(zip(tables.optl_names, tables.optl_params, strict=True))
    # A repeatable option is listed under param 0: it is never "already given".
    assert listed["--tag"] == 0
    assert listed["--fmt"] == 4
    assert tables.optl_helps[0] == "More output."

    assert (tables.arg_params, tables.arg_nargs) == ((8, 9), (1, -1))
    assert tables.arg_start == (1, 1, 1, 3)
    assert tables.param_flags[3] == "ci"
    assert tables.param_flags[7] == "f"
    # Click decides how the choices are spelled; they are matched in lowercase.
    assert [value.lower() for value in tables.choice_values] == ["json", "yaml"]
    assert tables.choice_keys == ("json", "yaml")


def test_start_tables_have_one_entry_more_than_rows() -> None:
    for name in FIXTURE_NAMES:
        model = load_fixture(name).model
        tables = build_tables(model)
        nodes = len(model.nodes())

        assert len(tables.node_flags) == len(tables.node_maxn) == nodes
        assert len(tables.cmd_start) == len(tables.optl_start) == len(tables.arg_start) == nodes + 1
        assert len(tables.choice_start) == len(tables.param_flags) + 1
        assert tables.cmd_start[-1] == len(tables.cmd_names) + 1
        assert tables.optl_start[-1] == len(tables.optl_names) + 1
        assert tables.choice_start[-1] == len(tables.choice_values) + 1


def test_one_line() -> None:
    assert one_line("  Several\n   lines\tof help. ") == "Several lines of help."
    assert one_line(None) == ""


@pytest.mark.parametrize("shell", SHELLS)
def test_script_is_tables_plus_the_shipped_runtime(shell: ShellTarget) -> None:
    model = extract_model(_sample(), prog_name="my-tool")

    script = emit_completion_script(model, shell)

    runtime = resources.files("cliha.shell").joinpath(f"runtime.{shell}").read_text("utf-8")
    assert PLACEHOLDER in runtime
    assert PLACEHOLDER not in script
    assert runtime.replace(PLACEHOLDER, "_cliha_my_2dtool").rstrip("\n") in script
    assert load_runtime(shell, "_cliha_my_2dtool") in script + "\n"
    # Everything the script names is under the program's prefix.
    assert "_cliha_my_2dtool_complete" in script.splitlines()[-1] or shell == "zsh"
    assert script.endswith("\n")


def test_scripts_differ_only_by_tables_between_programs() -> None:
    """No shell code is generated from the command tree."""

    for shell in SHELLS:
        runtime = load_runtime(shell, "_cliha_X")
        for name in ("values", "arguments"):
            script = emit_completion_script(load_fixture(name).model, shell)
            assert runtime.replace("_cliha_X", function_prefix(name)).rstrip("\n") in script


def test_unsupported_shell() -> None:
    model = extract_model(_sample())

    with pytest.raises(ValueError, match="Unsupported shell"):
        emit_completion_script(model, "powershell")  # type: ignore[arg-type]


def test_zsh_script_starts_with_compdef() -> None:
    script = emit_completion_script(extract_model(_sample(), prog_name="my-tool"), "zsh")

    assert script.startswith("#compdef my-tool\n")


def test_wrap_breaks_long_tables() -> None:
    words = [f"'word{number}'" for number in range(40)]

    lines = wrap("name=(", words, ")", tight=True)
    fish_lines = wrap("set -g name", words, continuation=" \\")

    assert lines[0].startswith("name=('word0' ")
    assert lines[-1].endswith("'word39')")
    assert all(len(line) <= 100 for line in lines + fish_lines)
    assert all(line.endswith(" \\") for line in fish_lines[:-1])
    assert not fish_lines[-1].endswith("\\")
    assert wrap("name=(", [], ")", tight=True) == ["name=()"]
    assert wrap("set -g name", []) == ["set -g name"]


_AWKWARD = [
    "",
    "plain",
    "two words",
    "it's",
    'say "hi"',
    "back\\slash",
    "tab\there",
    "$HOME `id` $(id)",
    "!history",
    "*?[glob]",
    "été",
    "a'b\\'c",
    "semi;colon&pipe|",
    "#comment",
    "~tilde",
    "{a,b}",
]


@pytest.mark.parametrize("shell", SHELLS)
def test_quoting_round_trips_through_the_shell(shell: ShellTarget, tmp_path: Path) -> None:
    require_shell(shell)
    quote = fish_quote if shell == "fish" else sh_quote
    script = tmp_path / f"quote.{shell}"
    if shell == "fish":
        lines = [f"printf '%s\\n' {quote(text)}" for text in _AWKWARD]
    elif shell == "zsh":
        # The options that change how quotes are read must not matter.
        lines = ["setopt rc_quotes"] + [f"print -r -- {quote(text)}" for text in _AWKWARD]
    else:
        lines = [f"printf '%s\\n' {quote(text)}" for text in _AWKWARD]
    script.write_text("\n".join(lines) + "\n", encoding="utf-8")

    result = run_shell(shell, [str(script)], cwd=tmp_path)

    assert result.stderr == ""
    assert result.stdout.split("\n")[:-1] == _AWKWARD


def test_sh_quote_keeps_control_characters_out_of_the_script() -> None:
    assert sh_quote("a\nb") == "$'a\\nb'"
    assert sh_quote("bell\x07") == "$'bell\\x07'"
    assert sh_quote("plain") == "'plain'"


def test_awkward_names_survive_in_every_shell(tmp_path: Path) -> None:
    """Names with quotes and spaces are data in the tables, not code."""

    command = click.Group(
        "cli",
        commands=[
            click.Command("it's", help="Don't $(panic)."),
            click.Command("back\\slash"),
            click.Command("dollar$HOME"),
        ],
    )
    model = extract_model(command, prog_name="awk ward")
    prefix = function_prefix("awk ward")

    for shell in SHELLS:
        require_shell(shell)
        script = tmp_path / f"awkward.{shell}"
        script.write_text(emit_completion_script(model, shell), encoding="utf-8")
        if shell == "bash":
            code = f'source "$1"; {prefix}_resolve ""; printf "%s\\n" "${{{prefix}_vals[@]}}"'
            arguments = ["-c", code, "bash", str(script)]
        elif shell == "zsh":
            code = f'compdef() {{ : }}; source $1; {prefix}_resolve ""; print -rl -- ${prefix}_vals'
            arguments = ["-c", code, "zsh", str(script)]
        else:
            code = (
                f"source $argv[1]; {prefix}_resolve ''; "
                f"string replace -r '\\t.*' '' -- ${prefix}_vals"
            )
            arguments = ["-c", code, str(script)]

        result = run_shell(shell, arguments, cwd=tmp_path)

        assert result.stderr == "", shell
        assert result.stdout.splitlines() == ["back\\slash", "dollar$HOME", "it's"], shell
