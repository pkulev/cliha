"""Print the notes of a release: the section of CHANGELOG.md about that version.

    python tools/release_notes.py 1.0.0

The section is headed ``## <version> (<YYYY-MM-DD>)`` and ends at the next
heading of the same level.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path


CHANGELOG = Path(__file__).resolve().parents[1] / "CHANGELOG.md"


def release_notes(changelog: str, version: str) -> str:
    """Return the text under the dated heading of *version*, or nothing."""

    heading = re.compile(rf"^## {re.escape(version)} \(\d{{4}}-\d{{2}}-\d{{2}}\)$", re.MULTILINE)
    found = heading.search(changelog)
    if found is None:
        return ""
    section = re.split(r"^## ", changelog[found.end() :], maxsplit=1, flags=re.MULTILINE)[0]
    return section.strip()


def main() -> int:
    if len(sys.argv) != 2:
        sys.exit(f"usage: {Path(sys.argv[0]).name} VERSION")
    version = sys.argv[1]

    notes = release_notes(CHANGELOG.read_text(encoding="utf-8"), version)
    if not notes:
        sys.exit(f"error: {CHANGELOG.name} has no notes under `## {version} (YYYY-MM-DD)`")
    print(notes)
    return 0


if __name__ == "__main__":
    sys.exit(main())
