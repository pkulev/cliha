from __future__ import annotations

import click
import pytest

from cliha import (
    DynamicCompletionConfig,
    HybridConfig,
    dynamic_commands,
    dynamic_completion,
    get_parameter_shell_complete,
    hybrid_completion,
    is_dynamic_completion,
    is_dynamic_parameter,
    resolve_hybrid_config,
)
from cliha._markers import get_dynamic_config, get_hybrid_config, has_dynamic_commands


def test_hybrid_completion_decorator_sets_marker() -> None:
    @hybrid_completion(HybridConfig(enabled_shells=("bash",)))
    @click.command()
    def cli() -> None:
        pass

    marker = get_hybrid_config(cli)
    assert marker is not None
    assert marker.enabled_shells == ("bash",)


def test_hybrid_completion_keyword_overrides() -> None:
    @hybrid_completion(shells=("fish",), prog_name="mycli", cache_version="1")
    @click.group()
    def cli() -> None:
        pass

    marker = get_hybrid_config(cli)
    assert marker is not None
    assert marker.enabled_shells == ("fish",)
    assert marker.prog_name == "mycli"
    assert marker.cache_version == "1"


def test_resolve_hybrid_config_inherits_from_parent_group() -> None:
    @hybrid_completion(HybridConfig(enabled_shells=("zsh",), fallback_command="mycli --complete"))
    @click.group()
    def cli() -> None:
        pass

    @cli.command()
    def sub() -> None:
        pass

    parent_ctx = click.Context(cli)
    sub_ctx = click.Context(sub, parent=parent_ctx, info_name="sub")
    resolved = resolve_hybrid_config(sub, ctx=sub_ctx)
    assert resolved.enabled_shells == ("zsh",)
    assert resolved.fallback_command == "mycli --complete"


def test_resolve_hybrid_config_uses_nearest_command_marker() -> None:
    @hybrid_completion(HybridConfig(enabled_shells=("bash",)))
    @click.group()
    def cli() -> None:
        pass

    @hybrid_completion(HybridConfig(enabled_shells=("fish",)))
    @cli.command()
    def sub() -> None:
        pass

    assert resolve_hybrid_config(sub).enabled_shells == ("fish",)


def test_resolve_hybrid_config_defaults_when_unmarked() -> None:
    @click.command()
    def cli() -> None:
        pass

    resolved = resolve_hybrid_config(cli)
    assert resolved.enabled_shells == ("bash", "zsh", "fish")
    assert resolved.static_mode is True
    assert resolved.dynamic_mode is True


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

    resolver = dynamic_completion(
        list_users,
        name="users",
        help="Available users",
    )

    assert is_dynamic_completion(resolver)
    config = get_dynamic_config(resolver)
    assert config is not None
    assert config.name == "users"
    assert config.help == "Available users"

    ctx = click.Context(click.Command("cli"))
    param = click.Option(["--user"])
    assert resolver(ctx, param, "al") == ["alice"]


def test_dynamic_completion_on_click_option() -> None:
    def complete_items(
        ctx: click.Context,
        param: click.Parameter,
        incomplete: str,
    ) -> list[str]:
        del ctx, param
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
    config = get_dynamic_config(resolver)
    assert config is not None
    assert config.name == "profiles"
    assert config.help == "Config profiles"
