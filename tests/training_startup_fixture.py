"""Generated x64 startup controls; no compiler, runtime copy or private inputs.

The PE imports only three kernel32 functions. It opens a generated manifest,
calls CreateActCtxW, or loads an explicitly selected public DLL, then returns
zero or GetLastError. DLL loading executes trusted software initialization.
This is a finite compatibility fixture, never an application/trainer launcher.
"""
from pathlib import Path, PureWindowsPath
import struct


def library_bytes() -> bytes:
    """An inert generated DLL: no entry point or imported dependencies."""
    value = bytearray(executable('read', PureWindowsPath('C:/CollectiGen.Generated/inert.dll'), explicit_directory=False))
    struct.pack_into('<H', value, 150, 0x2022)  # IMAGE_FILE_DLL plus the existing image flags.
    struct.pack_into('<I', value, 152 + 16, 0)  # No DllMain or other initialization.
    for index in (1, 12):
        struct.pack_into('<II', value, 152 + 112 + index * 8, 0, 0)
    return bytes(value)


def manifest_bytes(common_controls: bool) -> bytes:
    if type(common_controls) is not bool:
        raise ValueError('Choose an explicit generated manifest variant.')
    dependency = (
        '<dependency><dependentAssembly><assemblyIdentity type="win32" '
        'name="Microsoft.Windows.Common-Controls" version="6.0.0.0" '
        'processorArchitecture="*" publicKeyToken="6595b64144ccf1df" '
        'language="*"/></dependentAssembly></dependency>' if common_controls else '')
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0">'
        '<assemblyIdentity type="win32" name="CollectiGen.Generated.StartupControl" '
        'version="1.0.0.0" processorArchitecture="amd64"/>'
        + dependency + '</assembly>').encode('utf-8')


def executable(operation: str, manifest: Path, *, explicit_directory: bool) -> bytes:
    """Build a fixed read-only operation against the caller's generated file.

    PE32+ layout follows Microsoft's PE format; Windows validates/loading
    executes it in the native tests. RX code and RW data are separate, with
    NX, ASLR/high-entropy VA and the required DIR64 relocation entries.
    """
    if operation not in ('read', 'activate', 'load_library') or type(explicit_directory) is not bool:
        raise ValueError('Choose a supported generated operation.')
    if not manifest.is_absolute() or '\0' in str(manifest) or len(str(manifest)) > 380:
        raise ValueError('Use one bounded absolute generated-manifest path.')
    headers = bytearray(512)
    headers[:2] = b'MZ'
    struct.pack_into('<I', headers, 60, 128)
    headers[128:132] = b'PE\0\0'
    struct.pack_into('<HHIIIHH', headers, 132, 0x8664, 2, 0, 0, 0, 240, 0x22)
    optional = 152
    struct.pack_into('<H', headers, optional, 0x20b)
    struct.pack_into('<IIII', headers, optional + 4, 512, 4096, 0, 0x1000)
    struct.pack_into('<IQII', headers, optional + 20, 0x1000, 0x140000000, 4096, 512)
    struct.pack_into('<HH', headers, optional + 40, 6, 0)
    struct.pack_into('<HH', headers, optional + 48, 6, 0)
    struct.pack_into('<II', headers, optional + 56, 0x3000, 512)
    struct.pack_into('<HH', headers, optional + 68, 3, 0x160)
    struct.pack_into('<QQQQII', headers, optional + 72, 0x100000, 4096, 0x100000, 4096, 0, 16)
    for index, rva, size in ((1, 0x2000, 40), (5, 0x21c0, 12), (12, 0x2060, 32)):
        struct.pack_into('<II', headers, optional + 112 + index * 8, rva, size)
    for index, (name, rva, offset, size, flags) in enumerate((
            (b'.text', 0x1000, 512, 512, 0x60000020),
            (b'.data', 0x2000, 1024, 4096, 0xc0000040))):
        struct.pack_into('<8sIIIIIIHHI', headers, 392 + index * 40,
            name, size, rva, size, offset, 0, 0, 0, 0, flags)
    data = bytearray(4096)
    struct.pack_into('<IIIII', data, 0, 0x2040, 0, 0, 0x20a0, 0x2060)
    for offset in (0x40, 0x60):
        struct.pack_into('<QQQQ', data, offset, 0x20b0, 0x20d0, 0x20f0, 0)
    data[0xa0:0xad] = b'kernel32.dll\0'
    api = {'read':b'CreateFileW','activate':b'CreateActCtxW','load_library':b'LoadLibraryExW'}[operation]
    for offset, name in ((0xb0, api), (0xd0, b'GetLastError'), (0xf0, b'ExitProcess')):
        data[offset:offset + len(name) + 3] = b'\0\0' + name + b'\0'
    for offset, value in ((0x400, str(manifest)), (0x800, str(manifest.parent))):
        encoded = (value + '\0').encode('utf-16-le')
        data[offset:offset + len(encoded)] = encoded
    # ACTCTXW: source at +8; optional private-assembly directory at +24.
    struct.pack_into('<IIQ', data, 0x300, 56, 4 if explicit_directory else 0, 0x140002400)
    struct.pack_into('<Q', data, 0x318, 0x140002800 if explicit_directory else 0)
    struct.pack_into('<IIHH', data, 0x1c0, 0x2000, 12, 0xa308,
        0xa318 if explicit_directory else 0)
    code = bytearray(b'\x48\x83\xec\x48')  # x64 shadow space, stack args, alignment
    def rip(prefix, target):
        code.extend(prefix)
        code.extend(struct.pack('<i', target - (0x1000 + len(code) + 4)))
    rip(b'\x48\x8d\x0d', 0x2300 if operation == 'activate' else 0x2400)
    if operation == 'read':
        # GENERIC_READ, all sharing, no security attributes; OPEN_EXISTING;
        # FILE_ATTRIBUTE_NORMAL; no template. Never writes or creates a file.
        code.extend(b'\xba\x00\x00\x00\x80\x41\xb8\x07\x00\x00\x00\x45\x31\xc9')
        code.extend(b'\xc7\x44\x24\x20\x03\x00\x00\x00')
        code.extend(b'\xc7\x44\x24\x28\x80\x00\x00\x00')
        code.extend(b'\x48\xc7\x44\x24\x30\x00\x00\x00\x00')
    elif operation == 'load_library':
        # Match the trainer's LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | DEFAULT_DIRS.
        code.extend(b'\x31\xd2\x41\xb8\x00\x11\x00\x00')
    rip(b'\xff\x15', 0x2060)
    code.extend(b'\x48\x85\xc0\x75\x0a' if operation == 'load_library'
        else b'\x48\x83\xf8\xff\x75\x0a')  # NULL versus INVALID_HANDLE_VALUE
    rip(b'\xff\x15', 0x2068)  # failed: GetLastError -> ExitProcess argument
    code.extend(b'\x89\xc1\xeb\x02\x31\xc9')  # otherwise zero
    rip(b'\xff\x15', 0x2070)
    code.extend(b'\xcc')  # ExitProcess must not return
    return bytes(headers + code.ljust(512, b'\0') + data)
