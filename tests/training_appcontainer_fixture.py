"""Generated-only native network/file probe; no Python audit hooks."""
import ctypes as C
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import time


def native_network(endpoints):
    api = C.WinDLL('ws2_32', use_last_error=True)
    for name, args, result in (
        ('WSAStartup', [C.c_ushort, C.c_void_p], C.c_int),
        ('WSAGetLastError', [], C.c_int),
        ('WSACleanup', [], C.c_int),
        ('socket', [C.c_int, C.c_int, C.c_int], C.c_size_t),
        ('connect', [C.c_size_t, C.c_void_p, C.c_int], C.c_int),
        ('ioctlsocket', [C.c_size_t, C.c_long, C.POINTER(C.c_ulong)], C.c_int),
        ('select', [C.c_int, C.c_void_p, C.c_void_p, C.c_void_p, C.c_void_p], C.c_int),
        ('getsockopt', [C.c_size_t, C.c_int, C.c_int, C.c_void_p, C.POINTER(C.c_int)], C.c_int),
        ('sendto', [C.c_size_t, C.c_void_p, C.c_int, C.c_int, C.c_void_p, C.c_int], C.c_int),
        ('closesocket', [C.c_size_t], C.c_int),
    ):
        function = getattr(api, name)
        function.argtypes, function.restype = args, result
    data = C.create_string_buffer(512)
    assert api.WSAStartup(0x202, data) == 0
    results = []
    try:
        for family, kind, port in endpoints:
            address = '127.0.0.1' if family == socket.AF_INET else '::1'
            packed = struct.pack('<H', family) + struct.pack('!H', port)
            packed += (socket.inet_pton(family, address) + b'\0'*8 if family == socket.AF_INET
                       else b'\0'*4 + socket.inet_pton(family, address) + b'\0'*4)
            handle = api.socket(family, kind, 0)
            if handle == C.c_size_t(-1).value:
                results.append({'error': api.WSAGetLastError(), 'stage': 'socket'})
                continue
            try:
                if kind == socket.SOCK_STREAM:
                    nonblocking = C.c_ulong(1)
                    assert api.ioctlsocket(handle, C.c_long(0x8004667e), C.byref(nonblocking)) == 0
                    result = api.connect(handle, packed, len(packed))
                    error = api.WSAGetLastError() if result == -1 else 0
                    if error == 10035:
                        class Set(C.Structure):
                            _fields_ = [('count', C.c_uint), ('handles', C.c_size_t * 64)]
                        class Timeout(C.Structure):
                            _fields_ = [('seconds', C.c_long), ('microseconds', C.c_long)]
                        write = Set(1, (C.c_size_t*64)(handle))
                        failure = Set(1, (C.c_size_t*64)(handle))
                        timeout = Timeout(2, 0)
                        ready = api.select(0, None, C.byref(write), C.byref(failure), C.byref(timeout))
                        assert ready >= 0
                        if ready:
                            value = C.c_int()
                            size = C.c_int(C.sizeof(value))
                            assert api.getsockopt(handle, 0xffff, 0x1007, C.byref(value), C.byref(size)) == 0
                            error = value.value
                        else:
                            error = 'timeout-unqualified'
                else:
                    result = api.sendto(handle, b'generated', 9, 0, packed, len(packed))
                    error = api.WSAGetLastError() if result == -1 else 0
                results.append({'error': error, 'stage': 'operation'})
            finally:
                api.closesocket(handle)
    finally:
        api.WSACleanup()
    return results


def wait_for(path):
    deadline = time.monotonic() + 10
    while not path.exists():
        if time.monotonic() > deadline:
            raise RuntimeError('Generated handshake timed out')
        time.sleep(.01)


def main():
    config = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    role = sys.argv[2]
    Path(role+'.started').write_text(str(os.getpid()),encoding='ascii')
    child = None
    if role == 'root':
        child = subprocess.Popen([sys.executable, '-I', '-S', '-B', __file__, sys.argv[1], 'child'],
                                 stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    result = {'network': native_network(config['endpoints'])}
    if role != 'positive':
        result['input_read'] = Path(config['input']).read_bytes() == b'generated input'
        for key, path, operation in (
            ('input_write_denied', config['input'], lambda p: p.write_bytes(b'changed')),
            ('outside_read_denied', config['outside'], lambda p: p.read_bytes()),
        ):
            try:
                operation(Path(path))
                result[key] = False
            except PermissionError:
                result[key] = True
    Path(role + '.json').write_text(json.dumps(result), encoding='utf-8')
    if role != 'positive':
        wait_for(Path('continue'))
    if child is not None:
        assert child.wait(timeout=10) == 0


if __name__ == '__main__':
    main()
