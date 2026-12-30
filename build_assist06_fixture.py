"""Build a fresh source-synthetic ASSIST-06 fixture. Usage: python -B build_assist06_fixture.py <root>"""
from __future__ import annotations

import sys
from pathlib import Path

from assist06 import fixture

if __name__ == "__main__":
    root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path("assist06-fixture")
    print(fixture.build(root))
