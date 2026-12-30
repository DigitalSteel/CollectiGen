"""Write the labelled synthetic qualified comparison record to argv[1]."""
from __future__ import annotations

import sys
from pathlib import Path

from assist09 import fixture

if __name__ == "__main__":
    path = Path(sys.argv[1])
    path.write_bytes(fixture.canonical(fixture.qualified_comparison()))
    print(path)
