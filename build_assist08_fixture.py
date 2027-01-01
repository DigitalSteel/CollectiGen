"""Build a fresh source-synthetic ASSIST-08 fixture root."""
from __future__ import annotations

import sys
from pathlib import Path

from assist08 import fixture


def main() -> None:
    root = Path(sys.argv[1])
    fixture.build(root)
    print(root)


if __name__ == "__main__":
    main()
