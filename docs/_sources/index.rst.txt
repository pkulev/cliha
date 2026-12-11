cliha documentation
===================

``cliha`` generates shell completion scripts for Click applications that answer
from static data where they can, and ask the application where they cannot.

The guarantee
-------------

For every command line, the generated script either gives **exactly the answer
Click would give**, or it **asks the application** through Click's own
``_{PROG}_COMPLETE`` protocol. It never gives a different answer.

Answered by the script, without starting Python:

- subcommand and option names, with their help;
- values of ``click.Choice`` parameters;
- file and directory names for ``click.Path`` and ``click.File``;
- "nothing to complete here" for plain values.

Handed over to the application:

- parameters with a ``shell_complete`` callback or a custom type;
- groups marked with ``cliha.dynamic_commands``;
- commands the script cannot follow safely (chained groups, custom
  ``shell_complete`` on a command, ``token_normalize_func`` and similar);
- command lines that contain quotes or backslashes.

Quickstart
----------

Generate a completion script for an installed Click app::

  cliha generate --factory 'mypkg.cli:cli' --prog-name mytool --shell bash --output mytool.bash
  source mytool.bash

``--factory`` is ``module:attribute``: a Click command or group, or a function
without arguments that returns one. ``--shell`` is ``bash``, ``zsh`` or ``fish``.

Where to put the script:

- **bash** (4.4 or newer): ``source`` it from ``~/.bashrc``. On an older bash the
  script does nothing.
- **zsh**: ``source`` it after ``compinit``, or save it as ``_mytool`` in a
  directory of your ``fpath``.
- **fish**: save it as ``~/.config/fish/completions/mytool.fish``.

``cliha install`` writes the script into cliha's data directory and prints the
path; sourcing it is up to you. ``cliha path`` prints the path only.

Regenerate the script when the command tree changes and when Click is
upgraded: the script is a snapshot.

Marking what is dynamic
-----------------------

A ``shell_complete`` callback is asked at run time. A custom parameter type is
too, unless it declares the values it completes:

.. code-block:: python

  import click
  import cliha

  class TopicType(click.ParamType):
      @cliha.precomputed_values
      def completion_values(self) -> list[str]:
          return list(TOPICS)

The method returns the whole list, in completion order. The script keeps the
values that start with what was typed, and the type's own ``shell_complete``
stays in place for Click. The list is a snapshot, like the rest of the script.
A subclass inherits the method; overriding it without the decorator drops the
static list.

``dynamic_completion`` is an optional wrapper that makes a dynamic callback
explicit:

.. code-block:: python

  import click
  from cliha import dynamic_completion

  def list_users(ctx: click.Context, param: click.Parameter, incomplete: str) -> list[str]:
      ...

  @cli.command()
  @click.option("--user", shell_complete=dynamic_completion(list_users))
  def run(user: str) -> None:
      ...

A group whose list of commands is not fixed (plugins, lazy loading, aliases)
cannot be detected. Mark it, otherwise the script trusts the list it was
generated with:

.. code-block:: python

  import click
  from cliha import dynamic_commands

  @dynamic_commands
  @click.group(cls=PluginGroup)
  def cli() -> None:
      ...

It also works on a group defined elsewhere: ``dynamic_commands(their_cli)``.

The program name and the executable to ask can be set on the root command:

.. code-block:: python

  from cliha import hybrid_completion

  @hybrid_completion(prog_name="mytool", fallback_command="mytool")
  @click.group()
  def cli() -> None:
      ...

Python API
----------

.. code-block:: python

  import cliha

  model = cliha.extract_model(cli, prog_name="mytool")
  script = cliha.emit_completion_script(model, "zsh")

  cliha.resolve(model, ["deploy", "--env"], "pr")
  # Candidates(items=(Candidate(value='prod', help=None),))
  cliha.explain(model, ["deploy", "--env"], "pr").rules
  # ('R7', 'R4', 'R13', 'R20')

``resolve`` returns one of ``Candidates``, ``Files``, ``Dirs``, ``Nothing`` or
``Defer``. ``explain`` adds the rules of the specification that decided the
answer.

``cliha dump --factory 'mypkg.cli:cli'`` prints the model as JSON. It is
everything a script knows about the application.

Specification and tests
-----------------------

The behaviour is defined in ``spec/behaviour.md`` (numbered rules) and
``spec/model.md`` (the data a script is generated from). ``cliha/resolve.py``
is the specification in Python; ``cliha/shell/runtime.{bash,zsh,fish}`` are the
same rules written once per shell. A generated script is that fixed runtime
plus data tables, with every function and variable prefixed per program.

``tests/conformance`` checks, on generated command lines:

1. the Python resolver against Click: the same answer, or ``Defer``;
2. each shell runtime against the Python resolver;
3. the loaded scripts in real shells: quiet loading, no names outside the
   prefix, the application started only for ``Defer``, and the same result
   as Click's own script when TAB is pressed in a terminal.

Known limits
------------

- What Click's completion cannot do, cliha does not do either. In bash,
  ``--opt=val<TAB>`` completes nothing with either script.
- A group is static unless marked with ``dynamic_commands``.
- bash 4.4+, zsh and fish.
