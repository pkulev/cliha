"""Extraction rules M1-M5 of ``spec/model.md``."""

from __future__ import annotations

import enum
import warnings

import click
import pytest
from click.shell_completion import CompletionItem

from cliha import (
    Candidates,
    CommandNode,
    ModelError,
    Param,
    ValueSource,
    dynamic_commands,
    extract_model,
    precomputed_values,
    resolve,
)
from tests.conformance.support import load_fixture


def _node(name: str, *path: str) -> CommandNode:
    node = load_fixture(name).model.node(path)
    assert node is not None
    return node


def _param(node: CommandNode, name: str) -> Param:
    return next(param for param in node.params if param.name == name)


def test_program_name_resolution_order() -> None:
    command = click.Command("from-command")

    assert extract_model(command, prog_name="explicit").prog_name == "explicit"
    assert extract_model(command).prog_name == "from-command"
    assert extract_model(click.Command(None)).prog_name == "cli"


def test_children_are_named_as_registered_and_listed_in_click_order() -> None:
    root = _node("fx-tree")

    # Click lists commands sorted by name, hidden ones included.
    assert [child.name for child in root.commands] == [
        "db:migrate",
        "foo.bar",
        "my-group",
        "plain",
        "secret",
        "under__score",
    ]
    assert [child.name for child in root.commands if child.hidden] == ["secret"]
    assert [child.group for child in root.commands] == [True, False, True, False, False, False]


def test_help_is_the_short_help_click_shows() -> None:
    assert _node("fx-tree", "my-group", "deep", "leaf-cmd").help == "Fourth level."
    assert _node("fx-tree", "db:migrate", "up").help == ""


# M1 ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("command", "reason"),
    [
        ("chain", "chained group"),
        ("passthru", "ignore_unknown_options"),
        ("plus", "does not start with '-'"),
        ("loud", "overrides shell_complete"),
        ("grouparg", "group declares arguments"),
        ("nointer", "allow_interspersed_args"),
        ("normalize", "token_normalize_func"),
        ("shared", "shared with an argument"),
    ],
)
def test_m1_opaque_nodes(command: str, reason: str) -> None:
    node = _node("opaque", command)

    assert node.opaque is not None
    assert reason in node.opaque
    # An opaque node keeps nothing the resolver could walk into.
    assert node.params == ()
    assert node.commands == ()


def test_m1_ordinary_nodes_are_not_opaque() -> None:
    assert _node("opaque").opaque is None
    assert _node("opaque", "normal").opaque is None
    assert all(node.opaque is None for node in load_fixture("flask").model.nodes())


def test_m1_a_node_that_cannot_be_inspected_is_opaque() -> None:
    class Broken(click.Command):
        def get_params(self, ctx: click.Context) -> list[click.Parameter]:
            raise RuntimeError("boom")

    group = click.Group("cli", commands=[Broken("broken"), click.Command("fine")])

    model = extract_model(group)

    broken, fine = model.root.commands
    assert broken.opaque is not None
    assert "RuntimeError: boom" in broken.opaque
    assert fine.opaque is None


def test_m1_click_81_multicommand_counts_as_a_group() -> None:
    with warnings.catch_warnings():
        # Deprecated since Click 8.2, and the only base class there is in 8.1.
        warnings.simplefilter("ignore", DeprecationWarning)
        base = getattr(click, "MultiCommand", click.Group)

    class Lazy(base):  # type: ignore[misc,valid-type]
        def list_commands(self, ctx: click.Context) -> list[str]:
            return ["only"]

        def get_command(self, ctx: click.Context, cmd_name: str) -> click.Command | None:
            return click.Command("only") if cmd_name == "only" else None

    model = extract_model(Lazy("lazy"))

    assert model.root.group
    assert [child.name for child in model.root.commands] == ["only"]


# M2 ------------------------------------------------------------------------


def test_m2_arity() -> None:
    node = _node("values")

    assert _param(node, "color").arity == "value"
    assert (_param(node, "point").arity, _param(node, "point").nargs) == ("value", 2)
    assert (_param(node, "x").arity, _param(node, "x").nargs) == ("flag", 0)
    # An option whose value may be left out.
    assert _param(node, "maybe").arity == "irregular"
    # Two options feeding one parameter.
    assert [param.arity for param in node.params if param.name == "transform"] == [
        "irregular",
        "irregular",
    ]


def test_m2_counts_and_flag_pairs_are_flags() -> None:
    root = _node("fx-tree")
    sub = _node("fx-tree", "my-group", "sub")

    assert _param(root, "verbose").arity == "flag"
    flag = _param(sub, "flag")
    assert (flag.arity, flag.opts, flag.secondary_opts) == ("flag", ("--flag",), ("--no-flag",))
    assert flag.names == ("--flag", "--no-flag")
    assert _param(sub, "tag").multiple


def test_m2_arguments_keep_their_nargs() -> None:
    pair = _node("arguments", "pair")

    assert [(param.name, param.kind, param.nargs) for param in pair.arguments] == [
        ("both", "argument", 2),
        ("third", "argument", 1),
        ("rest", "argument", -1),
    ]


# M3 ------------------------------------------------------------------------


def test_m3_value_sources() -> None:
    node = _node("values")

    assert _param(node, "path").value == ValueSource(kind="files")
    assert _param(node, "file").value == ValueSource(kind="files")
    assert _param(node, "dir").value == ValueSource(kind="dirs")
    assert _param(node, "num").value == ValueSource(kind="none")
    assert _param(node, "short").value == ValueSource(kind="choices", choices=("s1", "s2"))
    assert _param(node, "level").value.case_sensitive is False
    # Flags complete nothing, whatever their type.
    assert _param(node, "x").value == ValueSource(kind="none")


def test_m3_custom_completion_defers() -> None:
    node = _node("values")

    assert _param(node, "user").value == ValueSource(kind="defer")
    assert _param(node, "token").value == ValueSource(kind="defer")
    assert _param(node, "dyn").value == ValueSource(kind="defer")


def test_m3_non_ascii_case_insensitive_choices_defer() -> None:
    node = _node("values")

    assert _param(node, "accent").value == ValueSource(kind="defer")
    assert _param(node, "exact").value == ValueSource(kind="choices", choices=("été", "Hiver"))


def test_m3_choices_are_what_click_itself_completes() -> None:
    """Enum choices are spelled differently by different versions of Click."""

    fixture = load_fixture("values")
    option = next(param for param in fixture.command.params if param.name == "color")
    ctx = click.Context(fixture.command, resilient_parsing=True)

    expected = tuple(item.value for item in option.type.shell_complete(ctx, option, ""))

    assert _param(fixture.model.root, "color").value.choices == expected


def test_m3_a_subclass_that_keeps_clicks_completion_is_static() -> None:
    class Flaky(click.Choice):  # type: ignore[type-arg,unused-ignore]
        pass

    command = click.Command("cli", params=[click.Option(["--flaky"], type=Flaky(["a", "b"]))])

    assert _param(extract_model(command).root, "flaky").value.kind == "choices"


def test_m3_a_type_whose_completion_fails_defers() -> None:
    def boom(
        self: object,
        ctx: click.Context,
        param: click.Parameter,
        incomplete: str,
    ) -> list[CompletionItem]:
        raise RuntimeError("boom")

    # Pass for one of Click's own methods, so that only the failure matters.
    boom.__module__ = "click.types"

    class Explosive(click.ParamType):  # type: ignore[type-arg,unused-ignore]
        name = "explosive"
        shell_complete = boom  # type: ignore[assignment,unused-ignore]

    command = click.Command("cli", params=[click.Option(["--bang"], type=Explosive())])

    assert _param(extract_model(command).root, "bang").value == ValueSource(kind="defer")


def test_m3_enum_choice_values_follow_click() -> None:
    class Shade(enum.Enum):
        DARK = 1
        LIGHT = 2

    command = click.Command("cli", params=[click.Option(["--shade"], type=click.Choice(Shade))])  # type: ignore[arg-type,unused-ignore]
    model = extract_model(command)
    option = command.params[0]
    ctx = click.Context(command, resilient_parsing=True)

    assert _param(model.root, "shade").value.choices == tuple(
        item.value for item in option.type.shell_complete(ctx, option, "")
    )


# M4 ------------------------------------------------------------------------


def test_m4_groups_are_static_unless_marked() -> None:
    model = load_fixture("dynamic").model

    assert model.root.dynamic_commands
    static_group = model.node(("static-group",))
    plugins = model.node(("static-group", "plugins"))
    assert static_group is not None and not static_group.dynamic_commands
    assert plugins is not None and plugins.dynamic_commands
    # Flask's group loads commands from the application, but nobody marked it.
    assert not load_fixture("flask").model.root.dynamic_commands


def test_m4_only_groups_can_be_dynamic() -> None:
    group = dynamic_commands(click.Group("cli", commands=[click.Command("leaf")]))

    model = extract_model(group)

    assert model.root.dynamic_commands
    assert not model.root.commands[0].dynamic_commands


# M5 ------------------------------------------------------------------------


def test_m3_precomputed_values_are_static_choices() -> None:
    class Topic(click.ParamType):  # type: ignore[type-arg,unused-ignore]
        def __init__(self, topics: list[str]) -> None:
            self.topics = topics

        @precomputed_values
        def completion_values(self) -> list[str]:
            return self.topics

        def shell_complete(
            self,
            ctx: click.Context,
            param: click.Parameter,
            incomplete: str,
        ) -> list[CompletionItem]:
            return [CompletionItem(topic) for topic in self.topics if topic.startswith(incomplete)]

    @click.command()
    @click.argument("topic", type=Topic(["components", "components/api", "stand"]))
    def cli(topic: str) -> None:
        del topic

    model = extract_model(cli, prog_name="c2")

    assert _param(model.root, "topic").value == ValueSource(
        kind="choices",
        choices=("components", "components/api", "stand"),
    )
    answer = resolve(model, (), "comp")
    assert isinstance(answer, Candidates)
    assert [item.value for item in answer.items] == ["components", "components/api"]


def test_m3_precomputed_values_are_inherited_until_overridden() -> None:
    class Parent(click.ParamType):  # type: ignore[type-arg,unused-ignore]
        @precomputed_values
        def completion_values(self) -> list[str]:
            return ["bash", "zsh"]

        def shell_complete(
            self,
            ctx: click.Context,
            param: click.Parameter,
            incomplete: str,
        ) -> list[CompletionItem]:
            del ctx, param, incomplete
            return [CompletionItem("bash")]

    class Child(Parent):
        def completion_values(self) -> list[str]:
            return ["fish"]

    @click.command()
    @click.option("--shell", type=Parent())
    @click.option("--other", type=Child())
    def cli(shell: str, other: str) -> None:
        del shell, other

    model = extract_model(cli)

    assert _param(model.root, "shell").value.kind == "choices"
    assert _param(model.root, "shell").value.choices == ("bash", "zsh")
    assert _param(model.root, "other").value.kind == "defer"


def test_m3_parameter_callback_wins_over_precomputed_values() -> None:
    class Topic(click.ParamType):  # type: ignore[type-arg,unused-ignore]
        @precomputed_values
        def completion_values(self) -> list[str]:
            return ["components"]

    @click.command()
    @click.argument("topic", type=Topic(), shell_complete=lambda *_args: [])
    def cli(topic: str) -> None:
        del topic

    assert _param(extract_model(cli).root, "topic").value.kind == "defer"


def test_m3_precomputed_values_must_be_strings() -> None:
    class Topic(click.ParamType):  # type: ignore[type-arg,unused-ignore]
        @precomputed_values
        def completion_values(self) -> list[int]:
            return [1]

    @click.command()
    @click.argument("topic", type=Topic())
    def cli(topic: str) -> None:
        del topic

    with pytest.raises(ModelError, match="must return strings"):
        extract_model(cli)


def test_m5_help_option_follows_the_context() -> None:
    # The help option is found by its names: Click 8.5 calls the parameter
    # "_click_default_help", older versions call it "help".
    def help_names(*path: str) -> list[str]:
        params = _node("helpnames", *path).params
        return sorted(opt for param in params if "--help" in param.opts for opt in param.opts)

    assert help_names() == ["--help", "-h"]
    assert help_names("inherits") == ["--help", "-h"]
    # -h is taken by an option of the command itself.
    assert help_names("takes-h") == ["--help"]
    assert help_names("nohelp") == []


def test_m5_hidden_options_are_kept_and_marked() -> None:
    secret = _node("fx-tree", "secret")

    assert _param(secret, "hidden_opt").hidden
    assert not _param(secret, "secret_opt").hidden
