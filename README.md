<p align="center">
  <img src="https://raw.githubusercontent.com/pkulev/cliha/main/sphinx/_static/cliha-logo.svg" alt="cliha" width="293">
</p>

<p align="center">
  <a href="https://pypi.org/project/cliha/"><img src="https://img.shields.io/pypi/v/cliha" alt="PyPI version"></a>
</p>

## cliha - CLIck Hybrid Autocompletion

`cliha` is a Python library and CLI utility for building hybrid shell completion for Click
applications.

### Why click?

I just love its design, flexibility and overall look of CLI handlers.

### What is `hybrid`?

I think there are two kinds of values we can complete:
- **static** - subcommands, option names, pre-computed known option choices (e.g. `--shell bash`)
- **dynamic** - usually option values, that can be loaded from config, DB, Internet, but sometimes
  even subcommands or option names could be taken from some storage.

### What problem this library solves?

Default click shell completion generation is nice and clean. There's no any specific data in that
script, because every time user hits TAB - shell asks completion list from your application.
It works on small scale, but when your project gets bigger, has many subcommands, plugins and
requires too much stuff to import: it gets *really* slow. Every TAB python interpreter initializes,
import a lot of code, builds the CLI handler tree, completes the incomplete and quits.

I think it's too much movement to just complete a subcommand, `--help` flag. The script handles
pathes though.

### Finally, what is the solution?

It's quite straightforward, if you think about it a little: just dump everything static, bake it
to the completion script, move the burden of updating the completions to your users and package
repository mantainers!

That's it, it just dumps everything known by default as a data into the completion scripts and
fires up the application only for specifically marked dynamic data.

## What does it promise?

One thing, and the whole project is built around it:

> For every command line, the generated script either gives **exactly the answer Click would
> give**, or it **asks your application** through Click's own completion protocol.
> It never gives a different answer.

So a `cliha` script is a drop-in replacement for the one Click generates. Whatever it knows for
sure, it answers itself. Whatever it cannot know, it hands over to the application, the same way
Click's script does on every TAB.

Answered by the script, without starting Python:
- subcommand names, at any depth, with their help;
- option names, with their help;
- values of `click.Choice` options and arguments (case-insensitive ones too);
- file and directory names for `click.Path` and `click.File`, with the shell's own completion;
- "nothing to complete here", for plain values like `--name <TAB>`.

Handed over to the application:
- parameters with a `shell_complete` callback or a custom type;
- groups marked with `cliha.dynamic_commands` (plugins, lazy loading, aliases);
- commands the script cannot follow safely: chained groups, custom `shell_complete` on a command,
  `token_normalize_func`, `ignore_unknown_options`, and a few more;
- command lines with quotes or backslashes in them.

For scale: completing `flask run --de<TAB>` costs about 90 ms through Click on my laptop, nearly
all of it starting Python and importing Flask. The static script answers the same question in
well under a millisecond.

## How do I?

Generate a script and load it the way you load any completion script:

```bash
cliha generate --factory mypkg.cli:cli --prog-name mytool --shell bash --output mytool.bash
source mytool.bash
```

`--factory` is `module:attribute`, where the attribute is a Click command or group, or a function
without arguments that returns one. `--shell` is `bash`, `zsh` or `fish`.

Where to put the script:
- **bash** (4.4 or newer): `source` it from `~/.bashrc`. On an older bash, such as `/bin/bash` on
  macOS, the script does nothing.
- **zsh**: `source` it after `compinit`, or save it as `_mytool` in a directory of your `fpath`.
- **fish**: save it as `~/.config/fish/completions/mytool.fish`.

`cliha install` writes the script to `cliha`'s own data directory and prints the path
(`cliha path` only prints it); sourcing that file is up to you.

**Regenerate the script when the command tree changes, and when Click is upgraded.** The script
is a snapshot. This is the price of not starting the application: ship the script with your
package, or generate it at install time.

### Telling cliha what is dynamic

Most of it is found automatically. A `shell_complete` callback is asked at run time. A custom
parameter type is too, unless it declares the values it completes:

```python
import click
import cliha


class TopicType(click.ParamType):
    @cliha.precomputed_values
    def completion_values(self) -> list[str]:
        return list(TOPICS)
```

The method returns the whole list, in completion order. The script keeps the values that start
with what was typed, and the type's own `shell_complete` stays in place for Click. The list is a
snapshot, like the rest of the script. A subclass inherits the method; overriding it without the
decorator drops the static list.

One thing cannot be seen from outside: a group whose list of commands is not fixed. Mark it,
otherwise the script will trust the list it was generated with:

```python
import click
import cliha


@cliha.dynamic_commands
@click.group(cls=PluginGroup)
def cli() -> None: ...
```

It works on a group you do not own as well: `cliha.dynamic_commands(flask.cli.cli)`.

The program name and the executable to ask can be set on the root command, so that
`cliha generate` does not need `--prog-name`:

```python
@cliha.hybrid_completion(prog_name="mytool", fallback_command="mytool")
@click.group()
def cli() -> None: ...
```

### From Python

```python
import cliha

model = cliha.extract_model(cli, prog_name="mytool")
script = cliha.emit_completion_script(model, "zsh")

cliha.resolve(model, ["deploy", "--env"], "pr")
# Candidates(items=(Candidate(value='prod', help=None),))
cliha.explain(model, ["deploy", "--env"], "pr").rules
# ('R7', 'R4', 'R13', 'R20'), the rules of the spec that decided the answer
```

`cliha dump --factory mypkg.cli:cli` prints the model as JSON. It is everything the script knows
about your application, so it is the first thing to look at when a completion surprises you.

## How it is built

`cliha` is developed from a specification:

- [`spec/behaviour.md`](spec/behaviour.md) defines the answer for any command line as a list of
  numbered rules. [`spec/model.md`](spec/model.md) defines the data a script is generated from.
- `cliha/resolve.py` is the specification in Python.
- `cliha/shell/runtime.{bash,zsh,fish}` are the same rules written by hand once per shell.
  A generated script is that fixed runtime plus tables of data. No shell code is generated from
  your command names, and every function and variable carries a per-program prefix, so scripts
  of different programs do not collide.

The tests in `tests/conformance` hold the pieces together:

1. the Python resolver is compared with Click itself on thousands of generated command lines:
   it must give the same answer or defer;
2. each shell runtime is compared with the Python resolver on the same command lines;
3. the scripts are loaded into real shells: no output on load, nothing defined outside the
   prefix, the application is started only when the answer is "ask the application", and
   pressing TAB in a real terminal does what Click's own script does.

CI runs this against the oldest supported Click (8.1.7) and the latest one.

## Known limits

- Everything Click's completion cannot do, `cliha` cannot do either, on purpose. For example in
  bash `--opt=val<TAB>` completes nothing, with Click's script and with this one.
- A group is treated as static unless it is marked. An unmarked plugin group will not offer
  commands that appeared after the script was generated.
- bash 4.4+, zsh and fish. No PowerShell.

## Development

Create and sync an environment with uv:

```bash
uv venv .venv
uv sync --all-extras
```

Run checks using poe (install to your system or call via `uv poe <task>`):

```bash
poe ci  # (this is a combination of format-check, lint, lint-shell, typecheck and test)
poe docs-preview
```

The documentation is published from the `gh-pages` branch. `poe docs-publish` checks the branch
out into `_site`, rebuilds the documentation there, commits and pushes it to `origin`.

### Releasing

Releases are made from the maintainer's machine:

1. Set the version in `pyproject.toml`, date its section in `CHANGELOG.md`, commit and push.
2. Make sure that CI is green for that commit and that PyPI does not have the version yet.
3. Export the PyPI token as `UV_PUBLISH_TOKEN` and run `poe release`.

`poe release` is a sequence of smaller tasks, and each can be run on its own:

| Task             | What it does                                                                |
|------------------|-----------------------------------------------------------------------------|
| `release-check`  | `ci`, `release-notes`, `release-build`, `release-verify`; publishes nothing |
| `release-upload` | uploads `dist/` to PyPI; the only step that cannot be undone                |
| `release-tag`    | tags the commit with the version and pushes the tag                         |
| `release-github` | creates the GitHub release with the files of `dist/` and the notes          |
| `docs-publish`   | rebuilds and publishes the documentation                                    |

If a step after the upload fails, fix the cause and run the remaining tasks by hand. Do not run
`release-build` in between: it would replace the files that were uploaded.

The shell tests need `bash` 4.4+, `zsh`, `fish` and `shellcheck`. Locally a test is skipped when
its tool is missing; with `CI` set it fails instead. A shell outside `PATH` can be given with
`CLIHA_TEST_BASH`, `CLIHA_TEST_ZSH` or `CLIHA_TEST_FISH`.
