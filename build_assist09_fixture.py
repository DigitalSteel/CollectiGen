"""Build a fresh source-synthetic ASSIST-09 fixture at the path in argv[1]."""
from __future__ import annotations

import sys
from pathlib import Path

from assist09 import fixture

if __name__ == "__main__":
    root = fixture.build(Path(sys.argv[1]))
    print(root)
