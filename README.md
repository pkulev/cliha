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

## How do I?

There are two ways to integrate:
- Decorator `cliha.hybrid_completion`.
- A handy CLI tool `cliha` and its `generate` subcommand.

While both ways are supported from day one, the preffered is to slap the decorator onto your
main CLI handler, on a subcommand of your choice (e.g. `mytool completion`).

## Development

Create and sync an environment with uv:

```bash
uv venv .venv
uv sync --all-extras
```

Run checks using poe (install to your system or call via `uv poe <task>`):

```bash
poe ci  # (this is a combination of format, lint, typecheck and test)
poe docs-preview
```
