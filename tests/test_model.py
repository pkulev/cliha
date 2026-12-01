from __future__ import annotations

import json

import click
import pytest

from cliha import CommandNode, CompletionModel, ModelError, Param, ValueSource, extract_model
from cliha.model import SCHEMA_VERSION, completion_var
from tests.conformance.support import FIXTURE_NAMES, load_fixture


@pytest.mark.parametrize("name", FIXTURE_NAMES)
def test_model_round_trips_through_json(name: str) -> None:
    model = load_fixture(name).model

    assert CompletionModel.from_json(model.to_json()) == model
    assert CompletionModel.from_json(model.to_json(indent=None)) == model


def test_model_json_matches_the_documented_shape() -> None:
    @click.group()
    def cli() -> None:
        """Top."""

    @cli.command()
    @click.option("--fmt", type=click.Choice(["json", "yaml"]), help="Format.")
    @click.argument("src", type=click.Path())
    def run(**kwargs: object) -> None:
        """Run it."""

    data = json.loads(extract_model(cli, prog_name="tool").to_json())

    assert data["schema_version"] == SCHEMA_VERSION == 1
    assert (data["prog_name"], data["complete_var"]) == ("tool", "_TOOL_COMPLETE")
    assert data["fallback_command"] is None
    run_node = data["root"]["commands"][0]
    assert {key: run_node[key] for key in ("id", "name", "help", "group", "opaque")} == {
        "id": 2,
        "name": "run",
        "help": "Run it.",
        "group": False,
        "opaque": None,
    }
    assert run_node["params"][0] == {
        "name": "fmt",
        "kind": "option",
        "opts": ["--fmt"],
        "secondary_opts": [],
        "help": "Format.",
        "hidden": False,
        "multiple": False,
        "arity": "value",
        "nargs": 1,
        "value": {"kind": "choices", "choices": ["json", "yaml"], "case_sensitive": True},
    }
    assert run_node["params"][1]["value"] == {"kind": "files"}


def test_node_ids_are_consecutive_in_pre_order() -> None:
    model = load_fixture("fx-tree").model

    assert [node.id for node in model.nodes()] == list(range(1, len(model.nodes()) + 1))
    assert model.root.id == 1
    for node in model.nodes():
        assert all(child.id > node.id for child in node.commands)


def test_node_lookup_by_path() -> None:
    model = load_fixture("fx-tree").model

    leaf = model.node(("my-group", "deep", "leaf-cmd"))

    assert leaf is not None
    assert leaf.name == "leaf-cmd"
    assert model.node(()) is model.root
    assert model.node(("my-group", "nope")) is None


def test_option_lookup_keeps_the_last_option_registered_under_a_name() -> None:
    node = CommandNode(
        id=1,
        name="cli",
        params=(
            Param(name="first", kind="option", opts=("--same",)),
            Param(name="second", kind="option", opts=("--same",)),
        ),
    )

    found = node.option("--same")

    assert found is not None
    assert found.name == "second"
    assert node.option("--other") is None


def test_other_schema_versions_are_rejected() -> None:
    data = load_fixture("values").model.to_dict()
    data["schema_version"] = SCHEMA_VERSION + 1

    with pytest.raises(ModelError, match="schema version"):
        CompletionModel.from_dict(data)


def test_broken_model_data_is_rejected() -> None:
    data = load_fixture("values").model.to_dict()
    del data["root"]["params"][0]["arity"]
    with pytest.raises(ModelError, match="arity"):
        CompletionModel.from_dict(data)

    data = load_fixture("values").model.to_dict()
    data["root"]["params"][0]["value"] = {"kind": "telepathy"}
    with pytest.raises(ModelError, match="telepathy"):
        CompletionModel.from_dict(data)


def test_value_source_serialises_only_what_its_kind_uses() -> None:
    assert ValueSource().to_dict() == {"kind": "none"}
    assert ValueSource(kind="choices", choices=("a",), case_sensitive=False).to_dict() == {
        "kind": "choices",
        "choices": ["a"],
        "case_sensitive": False,
    }


@pytest.mark.parametrize(
    ("prog_name", "expected"),
    [
        ("flask", "_FLASK_COMPLETE"),
        ("my-tool", "_MY_TOOL_COMPLETE"),
        ("tool.py", "_TOOL_PY_COMPLETE"),
    ],
)
def test_completion_var_is_the_one_click_reads(
    prog_name: str,
    expected: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert completion_var(prog_name) == expected

    # With that variable set, Click answers the request instead of running the command.
    monkeypatch.setenv(expected, "zsh_source")
    with pytest.raises(SystemExit):
        click.Command("x", callback=lambda: None).main(args=[], prog_name=prog_name)

    assert capsys.readouterr().out.startswith(f"#compdef {prog_name}")
