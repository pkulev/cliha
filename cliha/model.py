"""The completion model: plain data describing a Click command tree.

See ``spec/model.md``. The model is the only input of the resolver and the
script emitters, and it round-trips through JSON.
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from typing import Any, Literal, cast


SCHEMA_VERSION = 1

ParamKind = Literal["option", "argument"]
Arity = Literal["flag", "value", "irregular"]
ValueKind = Literal["none", "choices", "files", "dirs", "defer"]

_PARAM_KINDS: frozenset[str] = frozenset({"option", "argument"})
_ARITIES: frozenset[str] = frozenset({"flag", "value", "irregular"})
_VALUE_KINDS: frozenset[str] = frozenset({"none", "choices", "files", "dirs", "defer"})


class ModelError(ValueError):
    """Raised when serialised model data cannot be read."""


@dataclass(frozen=True, slots=True)
class ValueSource:
    """Where the values of a parameter come from."""

    kind: ValueKind = "none"
    choices: tuple[str, ...] = ()
    case_sensitive: bool = True

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {"kind": self.kind}
        if self.kind == "choices":
            data["choices"] = list(self.choices)
            data["case_sensitive"] = self.case_sensitive
        return data

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> ValueSource:
        kind = data["kind"]
        if kind not in _VALUE_KINDS:
            raise ModelError(f"Unknown value source kind: {kind!r}")
        return cls(
            kind=cast(ValueKind, kind),
            choices=tuple(data.get("choices", ())),
            case_sensitive=bool(data.get("case_sensitive", True)),
        )


@dataclass(frozen=True, slots=True)
class Param:
    """An option or argument of a command."""

    name: str
    kind: ParamKind
    opts: tuple[str, ...] = ()
    secondary_opts: tuple[str, ...] = ()
    help: str | None = None
    hidden: bool = False
    multiple: bool = False
    arity: Arity = "value"
    nargs: int = 1
    value: ValueSource = ValueSource()

    @property
    def names(self) -> tuple[str, ...]:
        """Every name the option answers to, in listing order."""

        return (*self.opts, *self.secondary_opts)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "kind": self.kind,
            "opts": list(self.opts),
            "secondary_opts": list(self.secondary_opts),
            "help": self.help,
            "hidden": self.hidden,
            "multiple": self.multiple,
            "arity": self.arity,
            "nargs": self.nargs,
            "value": self.value.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Param:
        kind = data["kind"]
        arity = data["arity"]
        if kind not in _PARAM_KINDS:
            raise ModelError(f"Unknown parameter kind: {kind!r}")
        if arity not in _ARITIES:
            raise ModelError(f"Unknown option arity: {arity!r}")
        return cls(
            name=data["name"],
            kind=cast(ParamKind, kind),
            opts=tuple(data["opts"]),
            secondary_opts=tuple(data["secondary_opts"]),
            help=data["help"],
            hidden=bool(data["hidden"]),
            multiple=bool(data["multiple"]),
            arity=cast(Arity, arity),
            nargs=int(data["nargs"]),
            value=ValueSource.from_dict(data["value"]),
        )


@dataclass(frozen=True, slots=True)
class CommandNode:
    """A command or group in the tree."""

    id: int
    name: str
    help: str = ""
    hidden: bool = False
    group: bool = False
    dynamic_commands: bool = False
    opaque: str | None = None
    params: tuple[Param, ...] = ()
    commands: tuple[CommandNode, ...] = ()

    @property
    def options(self) -> tuple[Param, ...]:
        return tuple(param for param in self.params if param.kind == "option")

    @property
    def arguments(self) -> tuple[Param, ...]:
        return tuple(param for param in self.params if param.kind == "argument")

    def option(self, name: str) -> Param | None:
        """Return the option that answers to *name*, if any."""

        found: Param | None = None
        for param in self.options:
            if name in param.names:
                # Click keeps the last option registered under a name.
                found = param
        return found

    def command(self, name: str) -> CommandNode | None:
        for child in self.commands:
            if child.name == name:
                return child
        return None

    def walk(self) -> Iterator[CommandNode]:
        """Yield this node and every node below it, in id order."""

        yield self
        for child in self.commands:
            yield from child.walk()

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "help": self.help,
            "hidden": self.hidden,
            "group": self.group,
            "dynamic_commands": self.dynamic_commands,
            "opaque": self.opaque,
            "params": [param.to_dict() for param in self.params],
            "commands": [child.to_dict() for child in self.commands],
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> CommandNode:
        return cls(
            id=int(data["id"]),
            name=data["name"],
            help=data["help"],
            hidden=bool(data["hidden"]),
            group=bool(data["group"]),
            dynamic_commands=bool(data["dynamic_commands"]),
            opaque=data["opaque"],
            params=tuple(Param.from_dict(item) for item in data["params"]),
            commands=tuple(cls.from_dict(item) for item in data["commands"]),
        )


@dataclass(frozen=True, slots=True)
class CompletionModel:
    """Everything a completion script knows about one program."""

    prog_name: str
    complete_var: str
    root: CommandNode
    fallback_command: str | None = None
    schema_version: int = SCHEMA_VERSION

    def nodes(self) -> tuple[CommandNode, ...]:
        """Return every node in id order."""

        return tuple(self.root.walk())

    def node(self, path: tuple[str, ...]) -> CommandNode | None:
        """Return the node reached by following subcommand names from the root."""

        current = self.root
        for name in path:
            found = current.command(name)
            if found is None:
                return None
            current = found
        return current

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "prog_name": self.prog_name,
            "complete_var": self.complete_var,
            "fallback_command": self.fallback_command,
            "root": self.root.to_dict(),
        }

    def to_json(self, *, indent: int | None = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> CompletionModel:
        version = data.get("schema_version")
        if version != SCHEMA_VERSION:
            raise ModelError(
                f"Unsupported model schema version {version!r}, expected {SCHEMA_VERSION}"
            )
        try:
            return cls(
                prog_name=data["prog_name"],
                complete_var=data["complete_var"],
                fallback_command=data["fallback_command"],
                root=CommandNode.from_dict(data["root"]),
            )
        except KeyError as error:
            raise ModelError(f"Model data is missing field {error.args[0]!r}") from error

    @classmethod
    def from_json(cls, text: str) -> CompletionModel:
        return cls.from_dict(json.loads(text))


def completion_var(prog_name: str) -> str:
    """Name of the environment variable Click reads completion requests from."""

    safe = prog_name.replace("-", "_").replace(".", "_")
    return f"_{safe}_COMPLETE".upper()
