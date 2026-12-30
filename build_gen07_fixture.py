"""Build a fresh source-synthetic GEN-07 fixture root.

Usage: python -B build_gen07_fixture.py <target-dir>
"""
from __future__ import annotations

import sys
from pathlib import Path

from gen07 import fixture


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        print("usage: python -B build_gen07_fixture.py <target-dir>")
        return 2
    root = fixture.build(Path(args[0]))
    print(f"built GEN-07 synthetic fixture at {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
