"""Read only BFE-prefiltered events for one fresh generated executable/attempt.

Never enables global logging, enumerates unrelated events, or infers containment
from absent events. This is finite filter attribution, not offline readiness.
"""
from __future__ import annotations

import ctypes as C
from pathlib import Path
import time

from . import training_wfp as wfp
from .training_process import ProcessInput, TrainingProcessError
from .training_source_io import _assert_unredirected

APP_ID = 'd78e1e87-8644-4ea5-9437-d809ecefc971'
EVENT_TYPE = '206e9996-490e-40cf-b831-b38641eb6fcb'
PROTOCOL = '3971ef2b-623e-4f9a-8cb1-6e79b806b9a7'
LOCAL_PORT = '0c1ba1af-5765-453f-af22-a8f791ac775b'
REMOTE_PORT = 'c35a604d-d22b-4e1a-91b4-68f674ee674b'


class FileTime(C.Structure):
    _fields_ = [('low', wfp.U32), ('high', wfp.U32)]

    @classmethod
    def value(cls, number):
        return cls(number & 0xffffffff, number >> 32)

    def number(self):
        return (self.high << 32) | self.low


def now():
    return 116444736000000000 + time.time_ns()//100


class Address(C.Union):
    _fields_ = [('v4', wfp.U32), ('v6', wfp.U8*16)]


class Header(C.Structure):
    _fields_ = [('timestamp', FileTime), ('flags', wfp.U32), ('version', wfp.U32),
        ('protocol', wfp.U8), ('local_address', Address), ('remote_address', Address),
        ('local_port', wfp.U16), ('remote_port', wfp.U16), ('scope_id', wfp.U32),
        ('app_id', wfp.Blob), ('user_id', C.c_void_p), ('address_family', wfp.U32), ('package_sid', C.c_void_p)]


class Drop(C.Structure):
    _fields_ = [('filter_id', wfp.U64), ('layer_id', wfp.U16), ('reauth_reason', wfp.U32),
        ('original_profile', wfp.U32), ('current_profile', wfp.U32), ('direction', wfp.U32),
        ('loopback', C.c_int32), ('vswitch_id', wfp.Blob), ('source_port', wfp.U32), ('destination_port', wfp.U32)]


class Event(C.Structure):
    _fields_ = [('header', Header), ('type', wfp.U32), ('drop', C.POINTER(Drop))]


class Template(C.Structure):
    _fields_ = [('start', FileTime), ('end', FileTime), ('count', wfp.U32), ('conditions', C.POINTER(wfp.Condition))]


def validate_scope(owner, executable, protocol, port, direction, start, end):
    if type(owner) is not wfp.Owner:
        raise TrainingProcessError('Bind event inspection to one exact WFP owner.')
    executable = Path(executable).absolute()
    observed_now = now()
    if (not executable.is_relative_to(owner.directory/'runtime') or executable.suffix.lower() != '.exe'
            or type(protocol) is not int or protocol not in (6, 17)
            or type(port) is not int or not 1 <= port <= 65535
            or direction not in ('local', 'remote') or type(start) is not int or type(end) is not int
            or not 0 < start <= end <= observed_now+20_000_000
            or end < observed_now-600_000_000 or end-start > 1_200_000_000):
        raise TrainingProcessError('Event inspection requires a fresh owned executable and bounded exact attempt.')
    _assert_unredirected(executable)
    return executable


def decode(event, *, app_id, sid, protocol, port, direction, start, end, filters):
    """Return only generated attribution fields; reject any escaped prefilter."""
    header = event.header
    required = 0x20 | 1 | (8 if direction == 'local' else 16)
    checks = {'event_type': event.type == 3, 'field_flags': header.flags & required == required,
        'protocol': header.protocol == protocol, 'time': start <= header.timestamp.number() <= end,
        'port': getattr(header, direction+'_port') == port,
        'app_id': header.app_id.size == len(app_id) and bool(header.app_id.data)
            and C.string_at(header.app_id.data, len(app_id)) == app_id}
    if not all(checks.values()):
        raise TrainingProcessError('A WFP event does not match its bounded generated attempt ('+
            ', '.join(key for key, matched in checks.items() if not matched)+
            f'; flags=0x{header.flags:x}, required=0x{required:x}).')
    if not event.drop:
        raise TrainingProcessError('A WFP drop record is unavailable.')
    drop = event.drop.contents
    matched = filters.get(drop.filter_id)
    package = wfp.sid_bytes(sid)
    package_set = bool(header.flags & 0x400)
    identity_source = 'event_header'
    if package_set:
        if (not header.package_sid or C.string_at(header.package_sid, 2) != package[:2]
                or C.string_at(header.package_sid, len(package)) != package):
            raise TrainingProcessError('A WFP event belongs to a different or unavailable sandbox.')
    elif (header.package_sid or not matched or protocol != 6 or direction != 'local'
            or matched['layer'] not in {layer for name, layer in wfp.LAYERS if name.startswith('listen_')}):
        raise TrainingProcessError('A WFP event has no independently verified sandbox identity.')
    else:
        # Observed Windows LISTEN records omit duplicate package metadata. Only
        # the exact currently verified package-SID block can establish identity;
        # never infer it from an executable, absent traffic or an unknown filter.
        family = 0 if matched['layer'] == dict(wfp.LAYERS)['listen_v4'] else 1
        local_loopback = (header.local_address.v4 == 0x7f000001 if family == 0
                          else bytes(header.local_address.v6) == b'\0'*15+b'\1')
        if header.flags & 0x102 != 0x102 or header.version != family or not local_loopback:
            raise TrainingProcessError('The generated LISTEN event has no exact loopback bind identity.')
        identity_source = 'verified_owned_filter_condition'
    if drop.loopback != 1:
        raise TrainingProcessError('The generated loopback event is not a verified loopback observation.')
    if matched is None:
        return {'attributed': False, 'reason': 'another_filter_blocked'}
    # Match the exact current runtime filter ID to its already-verified layer.
    return {'attributed': True, 'filter_id': drop.filter_id, 'layer': matched['layer'],
        'runtime_layer_id': drop.layer_id, 'protocol': protocol, 'port': port,
        'port_role': direction, 'time': header.timestamp.number(), 'loopback': bool(drop.loopback),
        'package_identity_source': identity_source, 'header_package_id_set': package_set,
        'header_flags': header.flags}


def _destroy_handle(backend, handle, primary=None):
    code = backend.api.FwpmNetEventDestroyEnumHandle0(backend.handle, handle)
    if code:
        backend.transaction_uncertain = True
        detail = f'{primary} ' if primary is not None else ''
        raise TrainingProcessError(detail+f'WFP scoped event cleanup also failed with Windows code '
            f'0x{code:08x}; reconnect before exact recovery.') from primary


def inspect(owner, executable, *, protocol, port, direction, start, end):
    executable = validate_scope(owner, executable, protocol, port, direction, start, end)
    before = ProcessInput.capture(executable)
    installed = owner.verify()
    backend = owner.backend
    if type(backend) is not wfp.WindowsBackend or backend.in_transaction or backend.transaction_uncertain:
        raise TrainingProcessError('Use the exact owned Windows connection outside a transaction for event inspection.')
    if not backend.event_collection_enabled():
        return {'status': 'unavailable', 'reason': 'global_collection_disabled', 'events': [], 'qualified': False}
    if (C.sizeof(Header), C.sizeof(Drop), C.sizeof(Event), C.sizeof(Template)) != (104, 56, 120, 32):
        raise TrainingProcessError('The WFP event ABI differs from the reviewed SDK layout.')
    api = backend.api
    for name, args in {
        'FwpmGetAppIdFromFileName0': [C.c_wchar_p, C.POINTER(C.POINTER(wfp.Blob))],
        'FwpmNetEventCreateEnumHandle0': [C.c_void_p, C.POINTER(Template), C.POINTER(C.c_void_p)],
        'FwpmNetEventEnum2': [C.c_void_p, C.c_void_p, wfp.U32, C.POINTER(C.POINTER(C.POINTER(Event))), C.POINTER(wfp.U32)],
        'FwpmNetEventDestroyEnumHandle0': [C.c_void_p, C.c_void_p],
    }.items():
        function = getattr(api, name)
        function.argtypes, function.restype = args, wfp.U32
    app = C.POINTER(wfp.Blob)()
    handle = C.c_void_p()
    rows = C.POINTER(C.POINTER(Event))()
    count = wfp.U32()
    primary = None
    try:
        backend.check(api.FwpmGetAppIdFromFileName0(str(executable), C.byref(app)), 'generated app identity')
        if not app or not 2 <= app.contents.size <= 65536 or not app.contents.data:
            raise TrainingProcessError('The generated executable app ID exceeds its bound.')
        app_id = C.string_at(app.contents.data, app.contents.size)
        conditions = (wfp.Condition*4)(
            wfp.Condition(wfp.Guid.parse(APP_ID), 0, wfp.Value(type=12, pointer=C.cast(app, C.c_void_p))),
            wfp.Condition(wfp.Guid.parse(EVENT_TYPE), 0, wfp.Value(type=3, u32=3)),
            wfp.Condition(wfp.Guid.parse(PROTOCOL), 0, wfp.Value(type=1, u8=protocol)),
            wfp.Condition(wfp.Guid.parse(LOCAL_PORT if direction == 'local' else REMOTE_PORT), 0,
                          wfp.Value(type=2, u16=port)))
        template = Template(FileTime.value(start), FileTime.value(end), 4, conditions)
        # This API snapshots past events. Never create its handle before the probe.
        backend.check(api.FwpmNetEventCreateEnumHandle0(backend.handle, C.byref(template), C.byref(handle)), 'scoped event handle')
        backend.check(api.FwpmNetEventEnum2(backend.handle, handle, 33, C.byref(rows), C.byref(count)), 'scoped event read')
        if count.value > 32 or (count.value and not rows):
            raise TrainingProcessError('Generated WFP events exceed their bound; attribution remains held.')
        filters = {row['filter_id']: row for row in installed['objects'] if row['kind'] == 'filter'}
        result = []
        for index in range(count.value):
            if not rows[index]:
                raise TrainingProcessError('An unavailable event prevents complete attribution.')
            result.append(decode(rows[index].contents, app_id=app_id, sid=owner.plan.sid,
                protocol=protocol, port=port, direction=direction, start=start, end=end, filters=filters))
        if ProcessInput.capture(executable) != before or owner.verify() != installed:
            raise TrainingProcessError('The generated executable or filter identity changed during event inspection.')
        return {'status': 'checked', 'events': result, 'qualified': False,
                'attributed_count': sum(row['attributed'] for row in result)}
    except BaseException as error:
        primary = error
        raise
    finally:
        if rows:
            api.FwpmFreeMemory0(C.cast(C.byref(rows), C.POINTER(C.c_void_p)))
        try:
            if handle:
                _destroy_handle(backend, handle, primary)
        finally:
            if app:
                api.FwpmFreeMemory0(C.cast(C.byref(app), C.POINTER(C.c_void_p)))
