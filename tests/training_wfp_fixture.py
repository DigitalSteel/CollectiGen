"""Generated-only imports, file controls and finite loopback layer attempts."""
import importlib
import ctypes as C
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

clock_api = C.WinDLL('kernel32.dll', winmode=0x800)
clock_api.GetSystemTimePreciseAsFileTime.argtypes = [C.POINTER(C.c_uint64)]
clock_api.GetSystemTimePreciseAsFileTime.restype = None


def stamp():
    value = C.c_uint64()
    clock_api.GetSystemTimePreciseAsFileTime(C.byref(value))
    return value.value


def publish(name, value):
    temporary = Path(name+'.new')
    temporary.write_text(json.dumps(value), encoding='utf-8')
    temporary.replace(name)


def wait(name):
    deadline = time.monotonic()+15
    while not Path(name).exists():
        if time.monotonic() >= deadline:
            raise RuntimeError('Generated WFP handshake expired')
        time.sleep(.01)


def main():
    config = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    role = sys.argv[2]
    child = None
    if role == 'root':
        child = subprocess.Popen([config['child_python'], '-I', '-S', '-B', __file__, sys.argv[1], 'child'],
            stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    imports = []
    for name in ('_overlapped', 'asyncio.coroutines'):
        try:
            importlib.import_module(name)
            imports.append({'module': name, 'imported': True})
        except BaseException as error:
            imports.append({'module': name, 'imported': False, 'error': getattr(error, 'winerror', None)})
    results = []
    for family, tag, address in ((socket.AF_INET, 'v4', '127.0.0.1'), (socket.AF_INET6, 'v6', '::1')):
        for kind, protocol in ((socket.SOCK_STREAM, 6), (socket.SOCK_DGRAM, 17)):
            port = config['destinations'][tag][str(protocol)]
            start = stamp()
            monotonic = time.perf_counter_ns()
            row = {'layer': 'connect_'+tag, 'protocol': protocol, 'port': port, 'direction': 'remote', 'start': start}
            stage = 'socket'
            try:
                with socket.socket(family, kind) as probe:
                    probe.settimeout(.6)
                    stage = 'operation'
                    if protocol == 6:
                        probe.connect((address, port))
                        probe.sendall(b'generated-wfp')
                    else:
                        probe.sendto(b'generated-wfp', (address, port))
                row['error'] = 0
            except OSError as error:
                row['error'] = getattr(error, 'winerror', None) or type(error).__name__
            # UDP classification/event delivery may follow the synchronous send.
            time.sleep(.05)
            row.update(stage=stage, end=stamp(), elapsed_ns=time.perf_counter_ns()-monotonic, settle_ms=50)
            results.append(row)
        start = stamp()
        monotonic = time.perf_counter_ns()
        row = {'layer': 'listen_'+tag, 'protocol': 6, 'direction': 'local', 'start': start, 'port': 0}
        stage = 'socket'
        try:
            with socket.socket(family, socket.SOCK_STREAM) as probe:
                stage = 'bind'
                probe.bind((address, 0))
                row['port'] = probe.getsockname()[1]
                stage = 'listen'
                probe.listen(1)
                row['error'] = 0
        except OSError as error:
            row['error'] = getattr(error, 'winerror', None) or type(error).__name__
        time.sleep(.05)
        row.update(stage=stage, end=stamp(), elapsed_ns=time.perf_counter_ns()-monotonic, settle_ms=50)
        results.append(row)
        start = stamp()
        monotonic = time.perf_counter_ns()
        row = {'layer': 'receive_'+tag, 'protocol': 17, 'direction': 'local', 'start': start, 'port': 0}
        stage = 'socket'
        try:
            with socket.socket(family, socket.SOCK_DGRAM) as probe:
                stage = 'bind'
                probe.bind((address, 0))
                row['port'] = probe.getsockname()[1]
                publish(role+'-'+tag+'-receive.json', {'port': row['port']})
                wait(role+'-'+tag+'-sent')
                probe.settimeout(.4)
                stage = 'receive'
                payload = probe.recv(64)
                row['received'] = bool(payload)
                row['error'] = 0
        except OSError as error:
            row['error'] = getattr(error, 'winerror', None) or type(error).__name__
        row.update(stage=stage, end=stamp(), elapsed_ns=time.perf_counter_ns()-monotonic)
        results.append(row)
    files = {'input_read': Path(config['input']).read_bytes() == b'generated input'}
    for label, path, action in (
        ('input_write_denied', config['input'], lambda path: path.write_bytes(b'changed')),
        ('ungranted_read_denied', config['outside'], lambda path: path.read_bytes())):
        try:
            action(Path(path))
            files[label] = False
        except PermissionError:
            files[label] = True
    publish(role+'.json', {'pid': os.getpid(), 'imports': imports, 'attempts': results, 'files': files})
    wait('continue')
    if child is not None:
        assert child.wait(timeout=10) == 0


if __name__ == '__main__':
    main()
