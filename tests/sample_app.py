"""Sample Click app for the tests of the cliha command line."""

from __future__ import annotations

import click


@click.group()
def cli() -> None:
    """Sample app for cliha tests."""


@cli.command("run")
@click.option("--format", type=click.Choice(["json", "yaml"]))
@click.option("--verbose", is_flag=True)
def run(format: str, verbose: bool) -> None:  # noqa: A002
    del format, verbose


@cli.command("list-items")
def list_items() -> None:
    pass
