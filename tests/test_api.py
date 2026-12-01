from __future__ import annotations

import dataclasses

import click
import pytest

from cliha import (
    DynamicCompletionConfig,
    HybridConfig,
    dynamic_commands,
    dynamic_completion,
    extract_model,
    get_parameter_shell_complete,
    hybrid_completion,
    is_dynamic_completion,
    is_dynamic_parameter,
    resolve_hybrid_config,
)
from cliha._markers import get_dynamic_config, get_hybrid_config, has_dynamic_commands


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


def test_resolve_hybrid_config_inherits_from_parent_group() -> None:
    @hybrid_completion(fallback_command="/opt/mycli")
    @click.group()
    def cli() -> None:
        pass

    @cli.command()
    def sub() -> None:
        pass

    parent_ctx = click.Context(cli)
    sub_ctx = click.Context(sub, parent=parent_ctx, info_name="sub")

    assert resolve_hybrid_config(sub, ctx=sub_ctx).fallback_command == "/opt/mycli"


def test_resolve_hybrid_config_uses_nearest_command_marker() -> None:
    @hybrid_completion(prog_name="outer")
    @click.group()
    def cli() -> None:
        pass

    @hybrid_completion(prog_name="inner")
    @cli.command()
    def sub() -> None:
        pass

    assert resolve_hybrid_config(sub).prog_name == "inner"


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


def test_dynamic_completion_marks_callback_and_delegates() -> None:
    def list_users(
        ctx: click.Context,
        param: click.Parameter,
        incomplete: str,
    ) -> list[str]:
        del ctx, param
        return [value for value in ("alice", "bob") if value.startswith(incomplete)]

    resolver = dynamic_completion(list_users, name="users", help="Available users")

    assert is_dynamic_completion(resolver)
    assert get_dynamic_config(resolver) == DynamicCompletionConfig("users", "Available users")

    ctx = click.Context(click.Command("cli"))
    param = click.Option(["--user"])
    assert resolver(ctx, param, "al") == ["alice"]


def test_dynamic_completion_on_click_option() -> None:
    def complete_items(
        ctx: click.Context,
        param: click.Parameter,
        incomplete: str,
    ) -> list[str]:
        del ctx, param, incomplete
        return ["one", "two"]

    @click.command()
    @click.option("--item", shell_complete=dynamic_completion(complete_items, name="items"))
    def cli(item: str) -> None:
        del item

    option = next(param for param in cli.params if param.name == "item")
    custom = get_parameter_shell_complete(option)

    assert custom is not None
    assert is_dynamic_completion(custom)
    assert is_dynamic_parameter(option)


def test_dynamic_completion_config_object() -> None:
    def complete(
        ctx: click.Context,
        param: click.Parameter,
        incomplete: str,
    ) -> list[str]:
        del ctx, param, incomplete
        return []

    resolver = dynamic_completion(
        complete,
        config=DynamicCompletionConfig(name="profiles", help="Config profiles"),
    )

    assert get_dynamic_config(resolver) == DynamicCompletionConfig("profiles", "Config profiles")
