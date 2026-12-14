from __future__ import annotations

import dataclasses

import click
import pytest

from cliha import (
    HybridConfig,
    dynamic_commands,
    extract_model,
    hybrid_completion,
    resolve_hybrid_config,
)
from cliha._markers import get_hybrid_config, has_dynamic_commands


def test_hybrid_config_has_only_the_fields_that_are_used() -> None:
    assert [field.name for field in dataclasses.fields(HybridConfig)] == [
        "prog_name",
        "fallback_command",
    ]


def test_hybrid_completion_decorator_sets_marker() -> None:
    @hybrid_completion(HybridConfig(prog_name="mycli"))
    @click.command()
    def cli() -> None:
        pass

    assert get_hybrid_config(cli) == HybridConfig(prog_name="mycli")


def test_hybrid_completion_keywords_override_the_config_object() -> None:
    @hybrid_completion(
        HybridConfig(prog_name="base", fallback_command="/opt/base"),
        prog_name="mycli",
    )
    @click.group()
    def cli() -> None:
        pass

    assert get_hybrid_config(cli) == HybridConfig(prog_name="mycli", fallback_command="/opt/base")


def test_hybrid_completion_feeds_the_model() -> None:
    @hybrid_completion(prog_name="my-cli", fallback_command="/opt/my-cli")
    @click.group()
    def cli() -> None:
        pass

    model = extract_model(cli)

    assert model.prog_name == "my-cli"
    assert model.complete_var == "_MY_CLI_COMPLETE"
    assert model.fallback_command == "/opt/my-cli"


def test_resolve_hybrid_config_reads_the_marker_of_the_command_itself() -> None:
    @hybrid_completion(prog_name="outer")
    @click.group()
    def cli() -> None:
        pass

    @hybrid_completion(prog_name="inner")
    @cli.command()
    def sub() -> None:
        pass

    assert resolve_hybrid_config(sub).prog_name == "inner"
    assert resolve_hybrid_config(cli).prog_name == "outer"


def test_resolve_hybrid_config_defaults_when_unmarked() -> None:
    @click.command()
    def cli() -> None:
        pass

    assert resolve_hybrid_config(cli) == HybridConfig()


def test_dynamic_commands_marks_a_group() -> None:
    @dynamic_commands
    @click.group()
    def cli() -> None:
        pass

    @cli.group()
    def plain() -> None:
        pass

    assert has_dynamic_commands(cli)
    assert not has_dynamic_commands(plain)

    model = extract_model(cli)
    assert model.root.dynamic_commands
    assert not model.root.commands[0].dynamic_commands


def test_dynamic_commands_marks_a_group_defined_elsewhere() -> None:
    their_cli = click.Group("theirs")

    assert dynamic_commands(their_cli) is their_cli
    assert has_dynamic_commands(their_cli)


def test_dynamic_commands_rejects_a_plain_command() -> None:
    with pytest.raises(TypeError, match="expects a Click group"):
        dynamic_commands(click.Command("leaf"))
