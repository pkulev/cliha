from __future__ import annotations

import click

from cliha import HybridConfig, dynamic_completion, extract_hybrid_metadata, hybrid_completion


def test_extract_simple_command_with_static_choice() -> None:
    @click.command()
    @click.option("--format", type=click.Choice(["json", "yaml"]))
    def cli(format: str) -> None:
        del format

    metadata = extract_hybrid_metadata(cli, prog_name="mycli")

    assert metadata.prog_name == "mycli"
    assert metadata.root.path == ()
    assert metadata.root.subcommands == ()

    format_param = metadata.root.parameters[0]
    assert format_param.name == "format"
    assert format_param.kind == "option"
    assert format_param.opts == ("--format",)
    assert format_param.static_choices == ("json", "yaml")
    assert format_param.dynamic is None
    assert format_param.runtime_completion is False


def test_extract_group_with_subcommands() -> None:
    @click.group()
    def cli() -> None:
        pass

    @cli.command()
    def run() -> None:
        pass

    @cli.command("hidden-cmd", hidden=True)
    def hidden_cmd() -> None:
        pass

    metadata = extract_hybrid_metadata(cli)

    assert metadata.root.subcommands == ("hidden-cmd", "run")
    assert len(metadata.commands) == 3

    run_cmd = metadata.command_by_path(("run",))
    assert run_cmd is not None
    assert run_cmd.name == "run"
    assert run_cmd.path == ("run",)

    hidden = metadata.command_by_path(("hidden-cmd",))
    assert hidden is not None
    assert hidden.hidden is True


def test_extract_marks_dynamic_parameter() -> None:
    def list_users(
        ctx: click.Context,
        param: click.Parameter,
        incomplete: str,
    ) -> list[str]:
        del ctx, param, incomplete
        return []

    @click.command()
    @click.option("--user", shell_complete=dynamic_completion(list_users, name="users"))
    def cli(user: str) -> None:
        del user

    metadata = extract_hybrid_metadata(cli)
    user_param = metadata.root.parameters[0]

    assert user_param.static_choices is None
    assert user_param.dynamic is not None
    assert user_param.dynamic.name == "users"
    assert user_param.runtime_completion is True


def test_extract_marks_path_parameter_as_runtime() -> None:
    @click.command()
    @click.option("--config", type=click.Path(exists=False))
    def cli(config: str) -> None:
        del config

    metadata = extract_hybrid_metadata(cli)
    config_param = metadata.root.parameters[0]

    assert config_param.static_choices is None
    assert config_param.dynamic is None
    assert config_param.runtime_completion is True


def test_extract_nested_group_paths() -> None:
    @click.group()
    def cli() -> None:
        pass

    @cli.group()
    def db() -> None:
        pass

    @db.command()
    def migrate() -> None:
        pass

    metadata = extract_hybrid_metadata(cli)

    db_cmd = metadata.command_by_path(("db",))
    assert db_cmd is not None
    assert db_cmd.subcommands == ("migrate",)

    migrate_cmd = metadata.command_by_path(("db", "migrate"))
    assert migrate_cmd is not None
    assert migrate_cmd.path == ("db", "migrate")


def test_extract_includes_hybrid_config_from_root() -> None:
    @hybrid_completion(HybridConfig(enabled_shells=("bash",), cache_version="42"))
    @click.command()
    def cli() -> None:
        pass

    metadata = extract_hybrid_metadata(cli)

    assert metadata.hybrid_config.enabled_shells == ("bash",)
    assert metadata.hybrid_config.cache_version == "42"
    assert metadata.root.hybrid_config is not None
    assert metadata.root.hybrid_config.cache_version == "42"


def test_extract_skips_help_option() -> None:
    @click.command()
    def cli() -> None:
        pass

    metadata = extract_hybrid_metadata(cli)
    assert all(param.name != "help" for param in metadata.root.parameters)
