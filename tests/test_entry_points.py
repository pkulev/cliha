from __future__ import annotations

import importlib.metadata
from unittest.mock import patch

import pytest

from cliha.entry_points import (
    ConsoleScript,
    find_console_scripts_for_factory,
    iter_console_scripts,
    resolve_console_script_path,
    resolve_prog_name,
)


def test_iter_console_scripts_includes_cliha() -> None:
    scripts = iter_console_scripts()
    assert any(
        script.name == "cliha" and script.target == "cliha.__main__:cli" for script in scripts
    )


def test_find_console_scripts_for_factory() -> None:
    scripts = find_console_scripts_for_factory("cliha.__main__:cli")
    assert len(scripts) >= 1
    assert any(script.name == "cliha" for script in scripts)


def test_resolve_prog_name_prefers_explicit_override() -> None:
    assert (
        resolve_prog_name(
            "cliha.__main__:cli",
            "cli",
            explicit="custom-name",
            from_config="config-name",
        )
        == "custom-name"
    )


def test_resolve_prog_name_uses_hybrid_config_before_entry_point() -> None:
    assert (
        resolve_prog_name(
            "cliha.__main__:cli",
            "cli",
            from_config="config-name",
        )
        == "config-name"
    )


def test_resolve_prog_name_uses_console_script_name() -> None:
    assert resolve_prog_name("cliha.__main__:cli", "cli") == "cliha"


def test_resolve_prog_name_falls_back_to_command_name() -> None:
    assert resolve_prog_name("cliha._sample_app:cli", "cli") == "cli"


def test_resolve_prog_name_falls_back_to_cli() -> None:
    assert resolve_prog_name("missing.module:attr", None) == "cli"


def test_resolve_prog_name_disambiguates_multiple_entry_points() -> None:
    scripts = (
        ConsoleScript(name="tool-a", target="pkg.cli:main"),
        ConsoleScript(name="tool-b", target="pkg.cli:main"),
    )
    with patch("cliha.entry_points.find_console_scripts_for_factory", return_value=scripts):
        assert resolve_prog_name("pkg.cli:main", "tool-b") == "tool-b"


def test_resolve_console_script_path_finds_installed_cliha() -> None:
    scripts = find_console_scripts_for_factory("cliha.__main__:cli")
    assert scripts
    path = resolve_console_script_path(scripts[0].name)
    assert path is not None
    assert path.endswith("cliha")


def test_find_console_scripts_for_unknown_factory() -> None:
    assert find_console_scripts_for_factory("definitely.not.a.real.module:attr") == ()


@pytest.fixture
def fake_console_scripts(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeEntryPoints:
        def select(self, *, group: str) -> tuple[importlib.metadata.EntryPoint, ...]:
            if group != "console_scripts":
                return ()
            return (
                importlib.metadata.EntryPoint(
                    name="python-config-view",
                    value="python_config.viewer.cli:main",
                    group="console_scripts",
                ),
            )

    monkeypatch.setattr(importlib.metadata, "entry_points", lambda: FakeEntryPoints())


def test_resolve_prog_name_for_python_config_style_entry_point(
    fake_console_scripts: None,
) -> None:
    assert resolve_prog_name("python_config.viewer.cli:main", "main") == "python-config-view"
