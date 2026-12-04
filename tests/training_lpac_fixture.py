"""Generated LPAC root/child access controls; no network or broker calls."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

config = json.loads(Path(sys.argv[1]).read_bytes())
role = sys.argv[2]
child = None
if role == 'root':
    child = subprocess.Popen([sys.executable, '-I', '-S', '-B', __file__, sys.argv[1], 'child'],
                             stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
try:
    shared_access = Path(config['shared']).read_bytes() == b'generated shared resource'
except PermissionError:
    shared_access = False
packet = Path(role+'.pending')
packet.write_text(json.dumps({'pid':os.getpid(),'shared_access':shared_access}),encoding='utf-8')
packet.rename(role+'.json')
deadline = time.monotonic() + 15
while not Path('continue').exists():
    if time.monotonic() > deadline:
        raise RuntimeError('Generated LPAC handshake timed out')
    time.sleep(.01)
if child is not None:
    assert child.wait(timeout=5) == 0
