# cliha completion model

The model is the only input of the resolver and the script emitters. It is
plain data: it can be written to JSON and read back without loss
(`cliha dump --factory MODULE:ATTR`).

## Shape

```json
{
  "schema_version": 1,
  "prog_name": "mycli",
  "complete_var": "_MYCLI_COMPLETE",
  "fallback_command": null,
  "root": {
    "id": 1,
    "name": "mycli",
    "help": "",
    "hidden": false,
    "group": true,
    "dynamic_commands": false,
    "opaque": null,
    "params": [
      {
        "name": "format",
        "kind": "option",
        "opts": ["--format"],
        "secondary_opts": [],
        "help": "Output format.",
        "hidden": false,
        "multiple": false,
        "arity": "value",
        "nargs": 1,
        "value": {"kind": "choices", "choices": ["json", "yaml"], "case_sensitive": true}
      }
    ],
    "commands": []
  }
}
```

### Model

| Field              | Meaning                                                                 |
| ------------------ | ----------------------------------------------------------------------- |
| `schema_version`   | `1`. Readers reject other versions.                                     |
| `prog_name`        | Executable name the script is registered for.                           |
| `complete_var`     | Environment variable of Click's completion protocol.                    |
| `fallback_command` | Executable to call on `Defer`; `null` means the program itself.         |
| `root`             | The root node.                                                          |

### Node

| Field              | Meaning                                                                 |
| ------------------ | ----------------------------------------------------------------------- |
| `id`               | Integer, unique in the model. Pre-order, root is `1`.                   |
| `name`             | The name the command is registered under in its parent.                 |
| `help`             | Short help shown next to the name; may be empty.                        |
| `hidden`           | Hidden commands are not listed but can be walked into.                  |
| `group`            | Whether the node has subcommands.                                       |
| `dynamic_commands` | The group's set of commands is not fixed (M4).                          |
| `opaque`           | `null`, or the reason everything at and below this node defers (M1).    |
| `params`           | Options and arguments in Click's declaration order.                     |
| `commands`         | Child nodes in the group's listing order.                               |

Node ids, not names, are what shell scripts use as keys. No command name ever
becomes part of a shell identifier.

### Param

| Field            | Meaning                                                                   |
| ---------------- | ------------------------------------------------------------------------- |
| `name`           | Click's parameter name. Informational.                                    |
| `kind`           | `option` or `argument`.                                                   |
| `opts`           | Option names. Empty for arguments.                                        |
| `secondary_opts` | Names of the "off" side of a boolean flag pair (`--no-x`).                |
| `help`           | Help text, or `null`.                                                     |
| `hidden`         | Hidden options are not listed but are understood by the walk.             |
| `multiple`       | The option may be repeated.                                               |
| `arity`          | Options: `flag`, `value` or `irregular` (M2). Arguments: `value`.         |
| `nargs`          | Number of values; `0` for flags; `-1` for a variadic argument.            |
| `value`          | Value source (M3).                                                        |

### Value source

| `kind`    | Extra fields                 | Answer                |
| --------- | ---------------------------- | --------------------- |
| `none`    |                              | `Nothing`             |
| `choices` | `choices`, `case_sensitive`  | `Candidates`          |
| `files`   |                              | `Files`               |
| `dirs`    |                              | `Dirs`                |
| `defer`   |                              | `Defer`               |

## Extraction rules

How `cliha/extract.py` fills the model from a Click command tree.

### M1 — Opaque nodes

A node is opaque, with a reason, when the walk cannot mirror how Click parses
or completes it:

- its class overrides `shell_complete`;
- it is a chained group (`chain=True`);
- it is a group that declares arguments;
- one of its option names does not start with `-`;
- its context sets `token_normalize_func` or `ignore_unknown_options`;
- its context changes `allow_interspersed_args` from the default (on for
  commands, off for groups);
- a parameter name is shared between an argument and another parameter;
- its parameters or subcommands cannot be read without an error.

An opaque node keeps no parameters and no subcommands in the model.

### M2 — Option arity

- `flag`: boolean flags, flag pairs, counters. Takes no value.
- `value`: takes exactly `nargs` values, `nargs >= 1`.
- `irregular`: an option the walk cannot follow. These are options whose value
  may be omitted (`is_flag=False` with `flag_value`, optional prompts), and
  options that share their parameter name with another option (feature
  switches).

### M3 — Value sources

- A parameter whose type has a method marked with `cliha.precomputed_values`:
  `choices`, the strings that method returns, in that order.
  `case_sensitive` comes from the marker and defaults to true. A source that
  is not case sensitive and has a non-ASCII choice becomes `defer`. A
  `shell_complete` callback set on the parameter itself still wins and gives
  `defer`. A method that returns something other than strings raises
  `ModelError` instead of making the node opaque.
- A parameter with a `shell_complete` callback, or whose class overrides
  `shell_complete`: `defer`.
- A parameter whose type overrides `shell_complete` outside Click: `defer`.
- Otherwise the type's own `shell_complete` is called once with an empty
  incomplete value, and its result is classified:
  - no items: `none`;
  - one item of type `file`: `files`; of type `dir`: `dirs`;
  - plain items: `choices`, with the values exactly as Click returns them.
    `case_sensitive` is taken from the type. A source that is not case
    sensitive and has a non-ASCII choice becomes `defer`.
  - an error, or anything else: `defer`.

### M4 — Dynamic groups

A group marked with `cliha.dynamic_commands` has `dynamic_commands: true`.
Its known subcommands are still in the model.

### M5 — Listing data

- `params` come from `Command.get_params`, so the help option is included when
  Click adds one. Its names are stored in the order of the context's
  `help_option_names`: Click keeps them in a set, and the same application
  must always give the same script.
- Subcommands come from `list_commands` and `get_command`, under the name they
  are listed with.
- A node's `help` is `Command.get_short_help_str()`.
