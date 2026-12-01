"""Click applications the conformance suite runs against.

Each fixture exists to exercise specific rules of ``spec/behaviour.md`` and
``spec/model.md``. Names contain no whitespace or quotes so that the same
command lines can be fed to every shell.
"""

from __future__ import annotations

import enum
from collections.abc import Callable

import click
from click.shell_completion import CompletionItem

from cliha import dynamic_commands, dynamic_completion


class Color(enum.Enum):
    RED = "r"
    BLUE = "b"


class TokenType(click.ParamType):  # type: ignore[type-arg,unused-ignore]
    """A parameter type with its own completion."""

    name = "token"

    def shell_complete(
        self,
        ctx: click.Context,
        param: click.Parameter,
        incomplete: str,
    ) -> list[CompletionItem]:
        return [CompletionItem(f"{incomplete}tok")]


class LoudCommand(click.Command):
    """A command with its own completion."""

    def shell_complete(self, ctx: click.Context, incomplete: str) -> list[CompletionItem]:
        return [CompletionItem("loud", help="Custom command completion.")]


#: Commands that appear only after the completion script has been generated.
RUNTIME_PLUGINS: list[str] = []


class PluginGroup(click.Group):
    """A group whose commands are not all known when the script is generated."""

    def list_commands(self, ctx: click.Context) -> list[str]:
        return sorted([*super().list_commands(ctx), *RUNTIME_PLUGINS])

    def get_command(self, ctx: click.Context, cmd_name: str) -> click.Command | None:
        found = super().get_command(ctx, cmd_name)
        if found is None and cmd_name.startswith("plugin-"):
            return click.Command(cmd_name, params=[click.Option(["--plugin-opt"])])
        return found


def _complete_users(
    ctx: click.Context,
    param: click.Parameter,
    incomplete: str,
) -> list[str]:
    return [name for name in ("alice", "bob") if name.startswith(incomplete)]


def tree() -> click.Command:
    """Nested groups, awkward names, hidden commands and options, flags."""

    @click.group()
    @click.option("--root-flag", is_flag=True, help="A root flag.")
    @click.option("--config", type=click.Path(dir_okay=False), help="Config file.")
    @click.option("-v", "--verbose", count=True, help="More output.")
    def cli(**kwargs: object) -> None:
        """Tree fixture."""

    @cli.group("my-group")
    @click.option("--group-opt", type=click.Choice(["g1", "g2"]), help="Group option.")
    def my_group(**kwargs: object) -> None:
        """A group with a dash."""

    @my_group.command("sub")
    @click.option("--sub-opt", type=click.Choice(["a", "b", "ab"]), help="Sub option.")
    @click.option("--flag/--no-flag", default=False, help="A flag pair.")
    @click.option("--tag", multiple=True, help="Repeatable.")
    @click.option("-q", "--quiet", is_flag=True)
    def sub(**kwargs: object) -> None:
        """A nested command."""

    @my_group.group("deep")
    def deep() -> None:
        """Third level."""

    @deep.command("leaf-cmd")
    @click.option("--depth", type=int)
    def leaf_cmd(**kwargs: object) -> None:
        """Fourth level.

        With a second paragraph that never shows up in completions.
        """

    @cli.command("secret", hidden=True)
    @click.option("--secret-opt", type=click.Choice(["s1", "s2"]))
    @click.option("--hidden-opt", hidden=True, type=click.Choice(["h1", "h2"]))
    def secret(**kwargs: object) -> None:
        """Not listed."""

    @cli.group("db:migrate")
    def db_migrate() -> None:
        """A name with a colon."""

    @db_migrate.command("up")
    @click.option("--steps", type=click.Choice(["1", "2"]))
    def up(**kwargs: object) -> None:
        pass

    @cli.command("foo.bar")
    @click.option("--dotted", is_flag=True)
    def foo_bar(**kwargs: object) -> None:
        """A name with a dot."""

    @cli.command("under__score")
    @click.option("--scored", is_flag=True)
    def under_score(**kwargs: object) -> None:
        pass

    @cli.command("plain")
    @click.option("--debug/--no-debug", default=False, help="Debug mode.")
    @click.argument("src", type=click.Path())
    def plain(**kwargs: object) -> None:
        """Flag pair and a path."""

    return cli


def values() -> click.Command:
    """A single command with every kind of option value."""

    @click.command()
    @click.option("--color", type=click.Choice(Color), help="Enum choice.")  # type: ignore[arg-type,unused-ignore]
    @click.option(
        "--level",
        type=click.Choice(["DEBUG", "Info", "warn"], case_sensitive=False),
        help="Case-insensitive choice.",
    )
    @click.option("--path", type=click.Path(), help="Any path.")
    @click.option("--dir", type=click.Path(file_okay=False), help="A directory.")
    @click.option("--file", type=click.File(), help="A file.")
    @click.option("--num", type=int, help="A number.")
    @click.option("--point", nargs=2, type=click.Choice(["p1", "p2"]), help="Two values.")
    @click.option("--tri", nargs=3, help="Three values.")
    @click.option("--pair", nargs=2, type=(str, int), help="A tuple.")
    @click.option("--maybe", is_flag=False, flag_value="x", type=click.Choice(["m1", "m2"]))
    @click.option("--upper", "transform", flag_value="upper", help="Feature switch.")
    @click.option("--lower", "transform", flag_value="lower", help="Feature switch.")
    @click.option("--user", shell_complete=_complete_users, help="Callback completion.")
    @click.option("--token", type=TokenType(), help="Type completion.")
    @click.option("--dyn", shell_complete=dynamic_completion(_complete_users))
    @click.option("--multi", multiple=True, type=click.Choice(["x", "y"]), help="Repeatable.")
    @click.option("--hidden-val", hidden=True, type=click.Choice(["hv1", "hv2"]))
    @click.option("-s", "--short", type=click.Choice(["s1", "s2"]), help="Short and long.")
    @click.option("-x", is_flag=True, help="Short only.")
    @click.option("-y", is_flag=True)
    @click.option(
        "--accent",
        type=click.Choice(["été", "hiver"], case_sensitive=False),
        help="Non-ASCII, case-insensitive.",
    )
    @click.option("--exact", type=click.Choice(["été", "Hiver"]), help="Non-ASCII choice.")
    def cli(**kwargs: object) -> None:
        """Values fixture."""

    return cli


def arguments() -> click.Command:
    """Positional arguments of every shape."""

    @click.group()
    def cli() -> None:
        """Arguments fixture."""

    @cli.command("one")
    @click.argument("target", type=click.Choice(["x1", "x2", "y"]))
    def one(**kwargs: object) -> None:
        pass

    @cli.command("two")
    @click.argument("src", type=click.Path())
    @click.argument("dst", type=click.Path(file_okay=False))
    def two(**kwargs: object) -> None:
        pass

    @cli.command("pair")
    @click.argument("both", nargs=2, type=click.Choice(["a", "b"]))
    @click.argument("third", type=click.Choice(["c", "d"]))
    @click.argument("rest", nargs=-1, type=click.Choice(["r1", "r2"]))
    def pair(**kwargs: object) -> None:
        pass

    @cli.command("var-first")
    @click.argument("srcs", nargs=-1, type=click.Path())
    @click.argument("dst", type=click.Choice(["d1", "d2"]))
    def var_first(**kwargs: object) -> None:
        pass

    @cli.command("mixed")
    @click.option("--fmt", type=click.Choice(["json", "yaml"]))
    @click.option("--force", is_flag=True)
    @click.argument("name")
    @click.argument("file", type=click.File())
    def mixed(**kwargs: object) -> None:
        pass

    @cli.command("custom")
    @click.argument("user", shell_complete=_complete_users)
    @click.argument("kind", type=click.Choice(["k1", "k2"]))
    def custom(**kwargs: object) -> None:
        pass

    @cli.command("optional")
    @click.argument("maybe", required=False, type=click.Choice(["o1", "o2"]))
    def optional(**kwargs: object) -> None:
        pass

    @cli.command("noargs")
    def noargs() -> None:
        pass

    return cli


def opaque() -> click.Command:
    """Commands the walk must leave to the application (M1)."""

    @click.group()
    @click.option("--top", type=click.Choice(["t1", "t2"]))
    def cli(**kwargs: object) -> None:
        """Opaque fixture."""

    @cli.group("chain", chain=True)
    @click.option("--chain-opt", is_flag=True)
    def chain(**kwargs: object) -> None:
        pass

    @chain.command("step-a")
    @click.option("--a-opt", type=click.Choice(["a1", "a2"]))
    def step_a(**kwargs: object) -> None:
        pass

    @chain.command("step-b")
    def step_b() -> None:
        pass

    @cli.command("passthru", context_settings={"ignore_unknown_options": True})
    @click.option("--known", is_flag=True)
    @click.argument("rest", nargs=-1, type=click.UNPROCESSED)
    def passthru(**kwargs: object) -> None:
        pass

    @cli.command("plus")
    @click.option("+w/-w", default=False)
    @click.option("--regular", is_flag=True)
    def plus(**kwargs: object) -> None:
        pass

    @cli.command("loud", cls=LoudCommand)
    @click.option("--volume", type=click.Choice(["1", "11"]))
    def loud(**kwargs: object) -> None:
        pass

    @cli.group("grouparg")
    @click.argument("env", type=click.Choice(["dev", "prod"]))
    def grouparg(**kwargs: object) -> None:
        pass

    @grouparg.command("deploy")
    def deploy() -> None:
        pass

    @cli.command("nointer", context_settings={"allow_interspersed_args": False})
    @click.option("--early", is_flag=True)
    @click.argument("items", nargs=-1, type=click.Choice(["i1", "i2"]))
    def nointer(**kwargs: object) -> None:
        pass

    @cli.group("normalize", context_settings={"token_normalize_func": str.lower})
    def normalize() -> None:
        pass

    @normalize.command("inner")
    @click.option("--mode", type=click.Choice(["Fast", "Slow"]))
    def inner(**kwargs: object) -> None:
        pass

    @cli.command("shared")
    @click.option("--value", "thing")
    @click.argument("thing", type=click.Choice(["th1", "th2"]))
    def shared(**kwargs: object) -> None:
        pass

    @cli.command("normal")
    @click.option("--ok", type=click.Choice(["yes", "no"]))
    def normal(**kwargs: object) -> None:
        pass

    return cli


def dynamic() -> click.Command:
    """Groups whose commands are not fixed (M4)."""

    @dynamic_commands
    @click.group(cls=PluginGroup)
    @click.option("--profile", type=click.Choice(["dev", "prod"]))
    @click.option("--trace", is_flag=True)
    def cli(**kwargs: object) -> None:
        """Dynamic fixture."""

    @cli.command("builtin")
    @click.option("--builtin-opt", type=click.Choice(["b1", "b2"]))
    def builtin(**kwargs: object) -> None:
        pass

    @cli.group("static-group")
    def static_group() -> None:
        pass

    @static_group.command("leaf")
    @click.option("--leaf-opt", is_flag=True)
    def leaf(**kwargs: object) -> None:
        pass

    @dynamic_commands
    @static_group.group("plugins", cls=PluginGroup)
    def plugins() -> None:
        pass

    @plugins.command("known")
    def known() -> None:
        pass

    return cli


def helpnames() -> click.Command:
    """Help option variants (M5)."""

    @click.group(context_settings={"help_option_names": ["-h", "--help"]})
    @click.option("--host", type=click.Choice(["local", "remote"]))
    def cli(**kwargs: object) -> None:
        """Help names fixture."""

    @cli.command("inherits")
    @click.option("--plain", is_flag=True)
    def inherits(**kwargs: object) -> None:
        """Gets -h and --help from the parent context."""

    @cli.command("takes-h")
    @click.option("-h", "--host", type=click.Choice(["h1", "h2"]))
    def takes_h(**kwargs: object) -> None:
        """Uses -h itself, so only --help is left."""

    @cli.command("nohelp", add_help_option=False)
    @click.option("--only", is_flag=True)
    def nohelp(**kwargs: object) -> None:
        pass

    @cli.command("versioned")
    @click.version_option("1.2.3")
    def versioned() -> None:
        pass

    return cli


def cliha_cli() -> click.Command:
    """cliha's own command line."""

    from cliha.__main__ import cli

    return cli


def flask() -> click.Command:
    """Flask's command line: a real-world group with a custom class."""

    from flask.cli import cli

    return cli  # type: ignore[no-any-return,unused-ignore]


#: Fixture name (also the program name) to its builder.
FIXTURES: dict[str, Callable[[], click.Command]] = {
    "fx-tree": tree,
    "values": values,
    "arguments": arguments,
    "opaque": opaque,
    "dynamic": dynamic,
    "helpnames": helpnames,
    "cliha": cliha_cli,
    "flask": flask,
}

#: Fixtures whose imports may be missing; they are skipped locally, never in CI.
OPTIONAL_FIXTURES = frozenset({"flask"})

#: Words the case generator cannot guess from the model.
EXTRA_WORDS: dict[str, tuple[str, ...]] = {
    "dynamic": ("plugin-late", "plugin-x", "--plugin-opt"),
}
