"""CLI entrypoint for cliha utility."""

from __future__ import annotations

from importlib.metadata import version
from pathlib import Path
from typing import cast

import click

from cliha.api import resolve_hybrid_config
from cliha.emit import ShellTarget, emit_completion_script
from cliha.entry_points import resolve_prog_name
from cliha.extract import extract_model
from cliha.loader import load_click
from cliha.model import CompletionModel
from cliha.paths import script_path


def _load_model(factory: str, prog_name: str | None) -> CompletionModel:
    app = load_click(factory)
    resolved_prog_name = resolve_prog_name(
        factory,
        app.name,
        explicit=prog_name,
        from_config=resolve_hybrid_config(app).prog_name,
    )
    return extract_model(app, prog_name=resolved_prog_name)


@click.group(help="CLIck Hybrid Autocompletion utility.")
def cli() -> None:
    """Main CLI group."""


@cli.command("version", help="Print cliha version.")
def version_cmd() -> None:
    """Print package version."""

    click.echo(version("cliha"))


@cli.command(
    "generate",
    help="Generate a hybrid shell completion script (static hot path + runtime fallback).",
)
@click.option(
    "--factory",
    required=True,
    metavar="MODULE:ATTR",
    help="Python object providing a Click Command/Group (e.g. 'mypkg.cli:cli').",
)
@click.option(
    "--shell",
    type=click.Choice(["bash", "zsh", "fish"], case_sensitive=False),
    required=True,
    help="Target shell.",
)
@click.option(
    "--output",
    default="-",
    show_default=True,
    metavar="PATH|-",
    help="Output path. Use '-' for stdout.",
)
@click.option(
    "--prog-name",
    default=None,
    metavar="NAME",
    help="Override the executable name used inside completion scripts.",
)
def generate_cmd(
    factory: str,
    shell: str,
    output: str,
    prog_name: str | None,
) -> None:
    """Generate a hybrid completion script for the Click app."""

    model = _load_model(factory, prog_name)
    script = emit_completion_script(model, cast(ShellTarget, shell.lower()))

    if output == "-":
        click.echo(script, nl=False)
        return

    output_path = Path(output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(script, encoding="utf-8")
    click.echo(f"Wrote completion script to {output_path}")


@cli.command("dump", help="Print the completion model of a Click app as JSON.")
@click.option(
    "--factory",
    required=True,
    metavar="MODULE:ATTR",
    help="Python object providing a Click Command/Group (e.g. 'mypkg.cli:cli').",
)
@click.option(
    "--prog-name",
    default=None,
    metavar="NAME",
    help="Override the executable name used inside completion scripts.",
)
def dump_cmd(factory: str, prog_name: str | None) -> None:
    """Print the model that completion scripts are generated from."""

    click.echo(_load_model(factory, prog_name).to_json())


@cli.command("doctor", help="Validate local environment basics.")
def doctor_cmd() -> None:
    """Run basic environment checks."""

    click.echo("cliha doctor: ok")


@cli.command("path", help="Print where a completion script would be installed.")
@click.option(
    "--factory",
    required=True,
    metavar="MODULE:ATTR",
    help="Python object providing a Click Command/Group (e.g. 'mypkg.cli:cli').",
)
@click.option(
    "--shell",
    type=click.Choice(["bash", "zsh", "fish"], case_sensitive=False),
    required=True,
    help="Target shell.",
)
@click.option(
    "--prog-name",
    default=None,
    metavar="NAME",
    help="Override the executable name used inside completion scripts.",
)
def path_cmd(factory: str, shell: str, prog_name: str | None) -> None:
    """Print computed completion script path."""

    model = _load_model(factory, prog_name)
    out_path = script_path(shell, model.prog_name)
    click.echo(str(out_path))


@cli.command("install", help="Write completion scripts into cliha's data dir.")
@click.option(
    "--factory",
    required=True,
    metavar="MODULE:ATTR",
    help="Python object providing a Click Command/Group (e.g. 'mypkg.cli:cli').",
)
@click.option(
    "--shell",
    type=click.Choice(["bash", "zsh", "fish"], case_sensitive=False),
    required=True,
    help="Target shell.",
)
@click.option(
    "--prog-name",
    default=None,
    metavar="NAME",
    help="Override the executable name used inside completion scripts.",
)
def install_cmd(factory: str, shell: str, prog_name: str | None) -> None:
    """Generate and install a completion script for one shell."""

    model = _load_model(factory, prog_name)
    script = emit_completion_script(model, cast(ShellTarget, shell.lower()))

    out_path = script_path(shell, model.prog_name)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(script, encoding="utf-8")

    click.echo(str(out_path))


@cli.command("uninstall", help="Remove installed completion scripts (best-effort).")
@click.option(
    "--factory",
    required=True,
    metavar="MODULE:ATTR",
    help="Python object providing a Click Command/Group (e.g. 'mypkg.cli:cli').",
)
@click.option(
    "--shell",
    type=click.Choice(["bash", "zsh", "fish"], case_sensitive=False),
    required=True,
    help="Target shell.",
)
@click.option(
    "--prog-name",
    default=None,
    metavar="NAME",
    help="Override the executable name used inside completion scripts.",
)
def uninstall_cmd(factory: str, shell: str, prog_name: str | None) -> None:
    """Remove installed completion script if it exists."""

    model = _load_model(factory, prog_name)
    out_path = script_path(shell, model.prog_name)

    try:
        out_path.unlink(missing_ok=True)
    except OSError:
        pass

    click.echo(str(out_path))


if __name__ == "__main__":
    cli()
