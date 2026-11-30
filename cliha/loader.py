"""Load Click applications from a simple `module:attr` factory spec."""

from __future__ import annotations

import importlib
from typing import Any

import click


def load_click(factory: str) -> click.Command:
    """Load a :class:`click.Command` from ``"module:attr"``.

    The referenced object can be either:
    - a Click Command/Group instance, or
    - a zero-arg callable returning a Click Command/Group instance.
    """

    if ":" not in factory:
        raise click.ClickException("Invalid --factory spec. Expected format: module:attr")

    mod_name, attr = factory.split(":", 1)
    module = importlib.import_module(mod_name)
    obj: Any = getattr(module, attr)

    if isinstance(obj, click.Command):
        return obj

    if callable(obj):
        created = obj()
        if isinstance(created, click.Command):
            return created

    raise click.ClickException(
        f"--factory resolved to {type(obj)!r}, expected click.Command or callable"
    )
