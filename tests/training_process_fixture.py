"""Generated-data-only child process for lifecycle tests; never a real trainer."""
from pathlib import Path
import json
import os
import subprocess
import sys
import time


mode = sys.argv[1]
Path("started.pid").write_text(str(os.getpid()), encoding="ascii")
if mode == "success":
    print("Synthetic work complete", flush=True)
    Path("result.bin").write_bytes(b"synthetic result; not a model")
elif mode == "failure":
    print("Synthetic GPU out of memory", file=sys.stderr, flush=True)
    Path("partial.bin").write_bytes(b"partial")
    sys.exit(7)
elif mode == "prompt":
    input("Overwrite existing output? ")
elif mode == "environment":
    Path("environment.json").write_text(json.dumps(dict(os.environ)), encoding="utf-8")
    Path("stdin.txt").write_text(sys.stdin.read(), encoding="utf-8")
elif mode == "flood":
    sys.stdout.buffer.write(b"x" * (2 * 1024 * 1024)); sys.stdout.flush()
elif mode == "secret":
    print(sys.argv[2], flush=True)
elif mode in {"child", "orphan"}:
    child = subprocess.Popen([sys.executable, "-I", "-S", "-c", "import time; time.sleep(120)"],
        stdin=subprocess.DEVNULL, creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    Path("child.pid").write_text(str(child.pid), encoding="ascii")
    if mode == "child":
        child.wait()
elif mode == "wait":
    time.sleep(120)
else:
    raise ValueError("Unknown synthetic fixture mode")
