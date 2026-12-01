from __future__ import annotations

import importlib.metadata
import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from cliha import CompletionModel, extract_model
from cliha.__main__ import cli
from cliha._sample_app import cli as sample_cli
from cliha.emit import emit_completion_script


SAMPLE = "cliha._sample_app:cli"


def test_version_command() -> None:
    result = CliRunner().invoke(cli, ["version"])

    assert result.exit_code == 0
    assert result.output.strip() == importlib.metadata.version("cliha")


def test_generate_command_auto_resolves_console_script_name() -> None:
    result = CliRunner().invoke(
        cli, ["generate", "--factory", "cliha.__main__:cli", "--shell", "bash", "--output", "-"]
    )

    assert result.exit_code == 0
    assert "complete -o nosort -F _cliha_cliha_complete 'cliha'" in result.output
    assert "_cliha_cliha_var='_CLIHA_COMPLETE'" in result.output


@pytest.mark.parametrize("shell", ["bash", "zsh", "fish"])
def test_generate_command_writes_the_script_of_the_model(shell: str, tmp_path: Path) -> None:
    output = tmp_path / "nested" / f"completions.{shell}"

    result = CliRunner().invoke(
        cli,
        ["generate", "--factory", SAMPLE, "--shell", shell, "--output", str(output)]
        + ["--prog-name", "mycli"],
    )

    assert result.exit_code == 0
    model = extract_model(sample_cli, prog_name="mycli")
    assert output.read_text(encoding="utf-8") == emit_completion_script(model, shell)  # type: ignore[arg-type]


def test_generate_command_accepts_the_shell_in_any_case() -> None:
    result = CliRunner().invoke(cli, ["generate", "--factory", SAMPLE, "--shell", "ZSH"])

    assert result.exit_code == 0
    assert result.output.startswith("#compdef cli\n")


def test_dump_command_prints_the_model() -> None:
    result = CliRunner().invoke(cli, ["dump", "--factory", SAMPLE, "--prog-name", "mycli"])

    assert result.exit_code == 0
    assert json.loads(result.output)["schema_version"] == 1
    assert CompletionModel.from_json(result.output) == extract_model(sample_cli, prog_name="mycli")


def test_path_command_uses_xdg_data_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))

    result = CliRunner().invoke(
        cli, ["path", "--factory", SAMPLE, "--shell", "bash", "--prog-name", "mycli"]
    )

    assert result.exit_code == 0
    expected = tmp_path / "cliha" / "completions" / "bash" / "mycli.bash.sh"
    assert result.output.strip() == str(expected)


def test_install_and_uninstall(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    arguments = ["--factory", SAMPLE, "--shell", "fish", "--prog-name", "mycli"]
    out_path = tmp_path / "cliha" / "completions" / "fish" / "mycli.fish.sh"

    installed = CliRunner().invoke(cli, ["install", *arguments])

    assert installed.exit_code == 0
    assert installed.output.strip() == str(out_path)
    assert "function _cliha_mycli_complete" in out_path.read_text(encoding="utf-8")

    removed = CliRunner().invoke(cli, ["uninstall", *arguments])

    assert removed.exit_code == 0
    assert not out_path.exists()
