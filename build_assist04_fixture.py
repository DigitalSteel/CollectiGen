"""Build a fresh source-synthetic ASSIST-04 fixture at the given path."""
from __future__ import annotations

import sys
from pathlib import Path

from assist04 import fixture


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: python -B build_assist04_fixture.py <new-root>", file=sys.stderr)
        return 2
    root = fixture.build(Path(sys.argv[1]))
    print(root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
