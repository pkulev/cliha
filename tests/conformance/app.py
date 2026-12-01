"""Run a fixture as a program: ``python -m tests.conformance.app NAME [ARG...]``."""

from __future__ import annotations

import sys

from tests.conformance import fixtures


def main() -> None:
    name = sys.argv[1]
    command = fixtures.FIXTURES[name]()
    if name == "dynamic":
        # See tests.conformance.support: known to the program, not to its script.
        fixtures.RUNTIME_PLUGINS.append("plugin-late")
    command.main(args=sys.argv[2:], prog_name=name)


if __name__ == "__main__":
    main()
