"""Authorized, generated-only LPAC capability comparison; not a trainer policy.

Keep production zero-capability owners unchanged. Only registryRead and lpacCom
are admitted here. Native allocations are copied into owned Python buffers and
freed before launch; those buffers outlive the creation attribute list.
"""
import ctypes as C
from ctypes import wintypes as W
import re

from core import training_appcontainer as ac
from core import training_offline_policy as policy
from core.training_process import TrainingProcessError, _bytes, _sha
from core.training_process_windows import WindowsTrainingJob

PROFILE = 'generated-lpac-capability-comparison-v1'
CHOICES = ((), ('registryRead',), ('lpacCom',), ('registryRead', 'lpacCom'))


def validate_names(names):
    if type(names) is not tuple or names not in CHOICES:
        raise TrainingProcessError('Choose only the authorized capability comparison.')
    return names


def _apis():
    apis = ac._apis()
    apis['kernelbase'] = C.WinDLL('kernelbase', use_last_error=True)
    for library, name, args, result in (
        ('kernelbase', 'DeriveCapabilitySidsFromName', [W.LPCWSTR,
            C.POINTER(C.POINTER(W.LPVOID)), C.POINTER(W.DWORD),
            C.POINTER(C.POINTER(W.LPVOID)), C.POINTER(W.DWORD)], W.BOOL),
        ('advapi32', 'IsValidSid', [W.LPVOID], W.BOOL),
        ('advapi32', 'GetLengthSid', [W.LPVOID], W.DWORD),
    ):
        function = getattr(apis[library], name)
        function.argtypes, function.restype = args, result
    return apis


def derive(name):
    validate_names((name,))
    apis = _apis()
    groups, capabilities = C.POINTER(W.LPVOID)(), C.POINTER(W.LPVOID)()
    group_count, capability_count = W.DWORD(), W.DWORD()
    success = apis['kernelbase'].DeriveCapabilitySidsFromName(name, C.byref(groups),
        C.byref(group_count), C.byref(capabilities), C.byref(capability_count))
    try:
        ac._check(success)
        if group_count.value != 1 or capability_count.value != 1 or not groups or not capabilities:
            raise TrainingProcessError('Capability derivation returned an unexpected shape.')
        for rows in (groups, capabilities):
            if not rows[0] or not apis['advapi32'].IsValidSid(rows[0]):
                raise TrainingProcessError('Capability derivation returned an invalid SID.')
        sid = ac._sid_text(apis, capabilities[0])
        if not re.fullmatch(r'S-1-15-3-1024(?:-\d+){8}', sid):
            raise TrainingProcessError('The derived SID is not a named application capability.')
        length = apis['advapi32'].GetLengthSid(capabilities[0])
        if length != 48:
            raise TrainingProcessError('The derived named capability has an unexpected size.')
        return {'name': name, 'sid': sid, 'bytes': C.string_at(capabilities[0], length)}
    finally:
        # Normal SDK results contain one SID per array. A malformed oversized
        # count must never drive unbounded native pointer traversal.
        for rows, count in ((groups, group_count.value), (capabilities, capability_count.value)):
            if rows:
                for index in range(count if 0 <= count <= 4 else 0):
                    if rows[index]: apis['kernel32'].LocalFree(rows[index])
                apis['kernel32'].LocalFree(rows)


class TokenGroups(C.Structure):
    _fields_ = [('count', W.DWORD), ('groups', policy.SidAndAttributes * 1)]


def validate_capabilities(observed, expected):
    if len(observed) != len(expected) or len(observed) > 2:
        raise TrainingProcessError('The comparison token has a different capability count.')
    if {row['sid'] for row in observed} != set(expected) or len({row['sid'] for row in observed}) != len(observed):
        raise TrainingProcessError('The comparison token has different capability identities.')
    # TOKEN_GROUPS documents enabled/default/mandatory bits. Never admit disabled,
    # deny-only, owner, integrity, resource or otherwise unexpected attributes.
    if any(type(row['attributes']) is not int or row['attributes'] & 4 == 0
           or row['attributes'] & ~7 for row in observed):
        raise TrainingProcessError('The comparison capability is disabled or has unsupported attributes.')
    return sorted(observed, key=lambda row: row['sid'])


def observe(process, profile, records):
    value = ac.token_profile(process, include_lpac=True)
    if value != {'appcontainer': True, 'capability_count': len(records),
            'sid': profile.created['sid'], 'low_integrity': True, 'least_privileged': True}:
        raise TrainingProcessError('The comparison root token differs from its LPAC profile.')
    apis = _apis(); token = W.HANDLE()
    ac._check(apis['advapi32'].OpenProcessToken(process, 8, C.byref(token)))
    try:
        raw = C.create_string_buffer(4096); size = W.DWORD()
        ac._check(apis['advapi32'].GetTokenInformation(token, 30, raw, len(raw), C.byref(size)))
        offset = TokenGroups.groups.offset
        if not offset <= size.value <= len(raw):
            raise TrainingProcessError('Capability token data exceeds its bound.')
        count = W.DWORD.from_buffer(raw).value
        if count != len(records) or count > 2 or offset + count * C.sizeof(policy.SidAndAttributes) > size.value:
            raise TrainingProcessError('Capability token entries exceed their bound.')
        rows = (policy.SidAndAttributes * count).from_buffer(raw, offset)
        low, high = C.addressof(raw) + offset + count * C.sizeof(policy.SidAndAttributes), C.addressof(raw) + size.value
        observed = []
        for row in rows:
            address = row.sid or 0
            if not low <= address <= high - 8:
                raise TrainingProcessError('A token capability SID is outside its returned buffer.')
            length = 8 + 4 * C.c_ubyte.from_address(address + 1).value
            if length > 68 or address + length > high or not apis['advapi32'].IsValidSid(address):
                raise TrainingProcessError('A token capability SID is invalid or oversized.')
            observed.append({'sid': ac._sid_text(apis, address), 'attributes': row.attributes})
        capabilities = validate_capabilities(observed, [row['sid'] for row in records])
        return {'profile': PROFILE, 'sid_sha256': _sha(profile.created['sid'].encode()),
            'appcontainer': True, 'low_integrity': True, 'least_privileged': True,
            'token_control': policy.TOKEN_CONTROL, 'capabilities': capabilities}
    finally:
        apis['kernel32'].CloseHandle(token)


class ComparisonJob(ac.WindowsAppContainerJob):
    """Keep the shared Job/profile owner; use separate exact capability checks."""
    def __init__(self, name, profile, names):
        self.names = validate_names(names)
        self.records = tuple(derive(value) for value in names)
        self.buffers = tuple(C.create_string_buffer(row['bytes']) for row in self.records)
        self.entries = (policy.SidAndAttributes * len(names))(*(
            policy.SidAndAttributes(C.cast(buffer, W.LPVOID), 4) for buffer in self.buffers))
        self.capabilities = ac.SecurityCapabilities(profile.sid,
            C.cast(self.entries, W.LPVOID) if names else None, len(names), 0)
        self.opt_out = W.DWORD(1)
        self.boundaries = []
        super().__init__(name, profile)

    def check(self, phase):
        self.profile.validate()
        if phase != ('before_create', 'root_suspended', 'before_resume')[len(self.boundaries)]:
            raise TrainingProcessError('The comparison policy boundary is out of order.')
        if policy.loopback_exempt(self.profile.sid):
            raise TrainingProcessError('The comparison profile has a loopback exemption.')
        self.boundaries.append({'boundary': phase, 'loopback_exempt': False})

    def creation_attributes(self):
        self.check('before_create')
        return ((0x20009, self.capabilities), (0x2000f, self.opt_out))

    def spawn_suspended(self, command, cwd, environment):
        if tuple(command) != self.profile.plan.command:
            raise TrainingProcessError('The comparison command changed.')
        self.profile.grant_work(cwd)
        WindowsTrainingJob.spawn_suspended(self, command, cwd, self.profile.environment(environment))
        self.token_checks.append(observe(self.process, self.profile, self.records))
        self.check('root_suspended')

    def resume(self):
        self.check('before_resume')
        self.token_checks.append(observe(self.process, self.profile, self.records))
        WindowsTrainingJob.resume(self)

    def observe_tokens(self):
        raise TrainingProcessError('This startup-only comparison does not qualify live descendants.')
