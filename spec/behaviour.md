# cliha completion behaviour

This document defines what a cliha completion script answers. It is the
source of truth: `cliha/resolve.py` is its executable form, and the three
shell runtimes in `cliha/shell/` are checked against that.

## The invariant

For every command line, the static script either gives **exactly the answer
Click would give**, or **defers to the application** through Click's own
`_{PROG}_COMPLETE` protocol. It never gives a different answer.

"The answer Click would give" means the result of
`click.shell_completion.ShellComplete.get_completions(words, incomplete)` for
the application the model was extracted from.

## Inputs

- A **model** of the command tree (see [model.md](model.md)).
- **words**: the complete words after the program name and before the word
  under the cursor.
- **incomplete**: the word under the cursor, possibly empty.

A word is **option-like** when it starts with `-`. This includes `-` and `--`.

## Answers

Exactly one of:

| Answer       | Meaning                                                        |
| ------------ | -------------------------------------------------------------- |
| `Candidates` | An ordered list of values, each with optional help text.       |
| `Files`      | Let the shell complete file names.                             |
| `Dirs`       | Let the shell complete directory names.                        |
| `Defer`      | Ask the application. The script cannot know the answer.        |
| `Nothing`    | No completions. An empty `Candidates` list is `Nothing`.       |

`Nothing` is a real answer: the application is not started to confirm it.

## Shell glue

These rules apply to the part of each script that talks to the shell, before
and after the resolver runs.

### G1 — Words are derived the way Click derives them

Each script computes `words` and `incomplete` from the same shell state Click's
own script hands to the application, with the same result Click's
`get_completion_args` would produce:

- bash: the non-empty elements of `COMP_WORDS`; `words` are elements
  `1 .. COMP_CWORD-1`, `incomplete` is element `COMP_CWORD` or empty.
- zsh: the non-empty elements of `words`; `words` are elements
  `2 .. CURRENT-1`, `incomplete` is element `CURRENT` or empty.
- fish: `commandline -cp` split on whitespace, without the first element;
  `incomplete` is `commandline -t`; if `incomplete` is non-empty and equals the
  last word, that word is dropped.

Shell-specific quirks therefore carry over unchanged. For example bash splits
words at `=` and `:` (`COMP_WORDBREAKS`), exactly as it does for Click, so in
bash `--name=va<TAB>` completes nothing with either script, and a command named
`db:migrate` can be completed but not entered.

### G2 — Quoted input defers

Click splits the line with shell-like quoting rules; the scripts do not
re-implement them. If the line contains `'`, `"` or `\`, the answer is `Defer`.
In fish, a command line that spans several lines also defers.

### G3 — Presentation

- `Candidates`: offered in order, unsorted. zsh and fish show help text.
- `Files` / `Dirs`: the shell's own path completion.
- `Defer`: the application is called with `_{PROG}_COMPLETE={shell}_complete`
  and its reply is presented as Click's script would present it.
- `Nothing`: nothing is offered and the application is not called.
- When `incomplete` has the form `--name=value` (R11), zsh and fish keep the
  `--name=` part and complete only the value. bash already splits at `=`.
  This is the one place where a script does not present an answer the way
  Click's own script does: Click's zsh script replaces the whole word with the
  value, and fish discards Click's candidates because they do not start with
  `--name=`. The answer itself is the same.

## The walk

The walk reads `words` left to right and tracks:

- the **current node**, starting at the root;
- **seen**: options given at the current node;
- **positionals**: the number of positional words at the current node;
- **raw**: whether option parsing has ended at the current node.

Entering a node resets `seen`, `positionals` and `raw`.

### R1 — Opaque nodes defer

If the root, or any node the walk enters, is opaque (M1 in
[model.md](model.md)), the answer is `Defer`.

### R2 — `--` ends option parsing at the current node

A word `--` that is read while `raw` is off turns `raw` on and is otherwise
ignored. While `raw` is on, every word is positional (R7–R10).

### R3 — Flag option

A word equal to a name of a flag option of the current node marks that option
seen.

### R4 — Value option

A word equal to a name of a value option with `nargs = n` of the current node:

- if at least `n` words follow, they are its values whatever they look like,
  and the option is marked seen;
- otherwise the walk ends here. The option is not marked seen.

### R5 — `--name=value`

A word `NAME=VALUE`, split at the first `=`, where `NAME` is longer than two
characters and names a value option with `nargs = 1` of the current node,
marks that option seen.

### R6 — Any other option-like word defers

While `raw` is off, an option-like word longer than one character that R2–R5
do not cover gives `Defer`. This covers unknown options, clusters of short
options (`-abc`), a value attached to a short option (`-ofile`, `-o=file`),
`=` on a flag or on a multi-value option, and irregular options (M2).

### R7 — Subcommand

At a group, a positional word that names a subcommand (hidden ones included)
makes that subcommand the current node.

### R8 — Unknown subcommand stops the walk

At a group that is not dynamic, a positional word that names no subcommand
ends the walk. The group stays the current node and the remaining words are
not read.

### R9 — Unknown subcommand of a dynamic group defers

At a dynamic group (M4), a positional word that names no known subcommand
gives `Defer`.

### R10 — Positional at a command

At a command that is not a group, a positional word increments `positionals`.
A lone `-` is positional.

## The decision

After the walk, the first rule that applies gives the answer.

### R11 — `=` in the incomplete word

- If `incomplete` is exactly `=`, it becomes empty.
- Otherwise, if `incomplete` is option-like and contains `=`, it is split at
  the first `=`: the left part is appended to `words` (for R12–R14 only; the
  walk is not repeated) and the right part becomes `incomplete`.

### R12 — Option-like incomplete word

If no word equals `--` and `incomplete` is option-like, the answer is command
completion (R17–R19).

Any word counts, including a `--` that R4 consumed as a value.

### R13 — Pending option value

Let `maxn` be the largest `nargs` of the value and irregular options of the
current node. Look at the last `maxn` words, nearest first. The *distance* of
the last word is 0.

An option-like word at distance `d` **reaches** if it names a value option of
the current node with `nargs > d`.

If the nearest option-like word reaches, and no other option-like word lies
within its `nargs` last words, the answer is the value completion (R20–R25) of
that option.

### R14 — Ambiguous pending window defers

Within those last `maxn` words, the answer is `Defer` if:

- an option-like word names an irregular option; or
- an option-like word other than the nearest one reaches; or
- the nearest option-like word reaches and another option-like word lies
  within its `nargs` last words.

Click 8.1 and Click 8.3+ disagree on these lines.

### R15 — First unfilled argument

At a command that is not a group, take its arguments in order with a running
total of their `nargs`. The first argument that is variadic (`nargs = -1`), or
whose total exceeds `positionals`, gives the answer: its value completion
(R20–R25).

### R16 — Partly filled multi-value argument defers

If the argument chosen by R15 has `nargs > 1` and has received some but not
all of its values, the answer is `Defer`. What Click does with a half-given
tuple is a detail of its parser, and the spec does not depend on it.

### R17 — Subcommand names

Command completion lists the visible subcommands of the current node whose
name starts with `incomplete`, in the group's listing order, with their short
help. A command that is not a group has none.

### R18 — Dynamic group listing defers

Command completion at a dynamic group gives `Defer` unless `incomplete` is
option-like.

### R19 — Option names

If `incomplete` is option-like, command completion also lists, after any
subcommands, the names of the current node's options that start with
`incomplete`. Options are taken in declaration order; for each, its names,
then its secondary names, with the option's help. Left out are:

- hidden options;
- options that are seen and not `multiple`.

Click keeps the names of its automatic help option in a set, so their order
in Click's answer changes from one process to the next. The script lists them
in the order of the context's `help_option_names` (see M5 in
[model.md](model.md)). This is the only place where the order of an answer is
not compared with Click's.

## Value completion

### R20 — Choices

A `choices` source lists the choices that start with `incomplete`, in order,
without help. If the source is not case sensitive, both sides are lowercased
before comparing.

### R21 — Non-ASCII, case-insensitive input defers

If the source is not case sensitive and `incomplete` contains a non-ASCII
character, the answer is `Defer`. Lowercasing is only guaranteed to agree with
Python's for ASCII.

### R22 — Files

A `files` source gives `Files`.

### R23 — Directories

A `dirs` source gives `Dirs`.

### R24 — Custom completion defers

A `defer` source gives `Defer`.

### R25 — Plain values

A `none` source gives `Nothing`.

## What the model has to guarantee

The invariant holds for applications whose commands parse with Click's stock
parser. Two things cannot be detected from the command tree and are the
application author's responsibility:

- A group that loads commands at run time, or accepts names it does not list
  (aliases, prefixes), must be marked with `cliha.dynamic_commands`.
- The script must be regenerated when the command tree changes.
- The script must also be regenerated when Click is upgraded: the model
  records what the installed Click completes (the spelling of `Enum` and
  case-insensitive choices differs between Click 8.1 and 8.2+).

## How this is checked

`tests/conformance` holds the suite. Its cases are generated from each
fixture's model: the same battery of command lines for every node, plus seeded
random ones. Every case records the rules above that decide it.

| Layer | Compares                                             | Requirement                          |
| ----- | ---------------------------------------------------- | ------------------------------------ |
| 1     | `cliha.resolve.resolve` with Click's `get_completions` | equal, or `Defer`                    |
| 2     | each shell runtime with `resolve`                    | equal, deferrals included            |
| 3     | the loaded script in bash, zsh and fish              | see below                            |

Layer 3 checks that the scripts parse and pass the linters, load without
output, define no name outside their prefix, coexist in one session, call the
application only for `Defer`, and that pressing TAB in a real terminal gives
what Click's own completion script gives.

Two tests keep the document and the code together: the rule ids in the
headings of this file must be exactly `cliha.resolve.RULES`, and every rule
must be exercised by at least one generated case.
