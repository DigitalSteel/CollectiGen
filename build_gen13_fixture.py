"""Create a fresh source-synthetic GEN-13 reviewed-evidence fixture."""
from __future__ import annotations

import argparse
from pathlib import Path

from gen13 import fixture


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    root = fixture.build(args.root)
    print(root)


if __name__ == "__main__":
    main()
