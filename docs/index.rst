cliha documentation
===================

`cliha` provides **hybrid shell completion** for Click applications:

- **static hot path**: known commands/options/choices are completed without importing or executing your app
- **dynamic fallback**: values that cannot be derived statically (e.g. `Path` types or explicitly marked dynamic resolvers) use Click's normal completion callback

Quickstart
-----------

Generate a completion script for an installed Click app::

  cliha generate --factory 'mypkg.cli:cli' --shell bash --output /tmp/mypkg-cli-complete.sh --prog-name mycli
  source /tmp/mypkg-cli-complete.sh

Or install into cliha's data dir::

  cliha install --factory 'mypkg.cli:cli' --shell zsh --prog-name mycli

Add a directory to your shell config (recommended) and `source` the generated script
from there.

Hybrid integration
-------------------

Decorate your root command/group with ``@hybrid_completion``:

.. code-block:: python

  from cliha import hybrid_completion
  import click

  @hybrid_completion(shells=("bash", "zsh"))
  @click.group()
  def cli() -> None:
      ...

Mark dynamic completion resolvers explicitly (these will use runtime fallback):

.. code-block:: python

  from cliha import dynamic_completion

  def list_users(ctx: click.Context, param: click.Parameter, incomplete: str) -> list[str]:
      ...

  @cli.command()
  @click.option(
      "--user",
      shell_complete=dynamic_completion(list_users, name="users"),
  )
  def run(user: str) -> None:
      ...

Script generation
------------------

Generated scripts contain a static lookup for commands/options/choices.
When a token requires dynamic resolution, the script falls back to invoking
the app using Click's ``_{PROG}_COMPLETE={shell}_complete`` protocol.

.. toctree::
   :maxdepth: 2

