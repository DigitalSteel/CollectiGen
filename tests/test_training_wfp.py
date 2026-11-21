"""Generated-only ownership, transaction and recovery faults; no host policy writes."""
from contextlib import contextmanager
from copy import deepcopy
import ctypes as C
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import time
from types import SimpleNamespace
from uuid import uuid4

import pytest

from core import training_appcontainer as ac
from core import training_wfp as wfp
from core import training_wfp_policy as policy
from core import training_wfp_events as events
from core.training_process import TrainingProcessError, _bytes, _sha


class MemoryBackend:
    def __init__(self):
        self.rows, self.events = {}, []
        self.plan = None
        self.fail_add = None
        self.fail_delete = None
        self.fail_commit = False
        self.next_id = 100

    def bind(self, plan):
        if self.plan is not None and self.plan != plan:
            raise TrainingProcessError('changed memory owner')
        self.plan = plan

    @contextmanager
    def transaction(self, *, read_only=False):
        before = deepcopy(self.rows)
        self.events.append(('begin', read_only))
        try:
            yield
            if self.fail_commit:
                raise OSError('generated commit failure')
        except BaseException:
            self.rows = before
            self.events.append(('abort', read_only))
            raise
        else:
            self.events.append(('commit', read_only))

    def get(self, expected):
        return deepcopy(self.rows.get(expected['key']))

    def add(self, expected):
        if len(self.rows) == self.fail_add:
            raise OSError('generated add failure')
        assert expected['key'] not in self.rows
        row = deepcopy(expected)
        if row['kind'] == 'filter':
            self.next_id += 1
            row['filter_id'] = self.next_id
        self.rows[row['key']] = row
        self.events.append(('add', row['key']))

    def delete(self, expected):
        if expected['key'] == self.fail_delete:
            raise OSError('generated delete failure')
        del self.rows[expected['key']]
        self.events.append(('delete', expected['key']))


@pytest.fixture
def owner(tmp_path, monkeypatch):
    workspace = ac.AppContainerWorkspace(tmp_path, 'generated')
    nonce = uuid4().hex
    reserved = {'schema_version': 1, 'profile': ac.PROFILE, 'nonce': nonce,
        'name': ac.PREFIX+nonce, 'owner_name': 'Local\\CollectiGen.Trainer.'+uuid4().hex,
        'process_fingerprint': 'a'*64, 'workspace_identity': list(workspace.identity)}
    created = {**reserved, 'sid': 'S-1-15-2-1-2-3-4-5-6-7', 'reservation_sha256': _sha(_bytes(reserved))}
    for name, data in ((ac.RESERVED, reserved), (ac.CREATED, created)):
        (workspace.directory/name).write_bytes(_bytes(data))
    profile = SimpleNamespace(directory=workspace.directory, created=created,
        validate=workspace.validate, owner_active=False, owner_claimed_once=False, lease=True)
    monkeypatch.setattr(wfp.WindowsTrainingJob, 'active_named', lambda name: 0)
    return wfp.Owner(profile, MemoryBackend())


def test_persistent_exact_objects_install_verify_stop_delete_and_repeat(owner):
    receipt = owner.install()
    assert len(receipt['objects']) == 7 and receipt['execution_ready'] is False
    assert owner.verify() == receipt
    expected = owner.plan.objects()
    assert expected[0]['flags'] == 1
    assert [row['flags'] for row in expected[1:]] == [0x41]*4 + [1]*2
    assert {row['provider'] for row in expected} == {None}
    assert expected[0]['weight'] == 65534
    assert len({row['layer'] for row in expected[1:]}) == 6
    assert {row['sid'] for row in expected[1:]} == {owner.profile.created['sid']}
    owner.cleanup()
    assert not owner.backend.rows
    assert [key for action, key in owner.backend.events if action == 'delete'] == list(reversed(owner.plan.keys))
    owner.cleanup()
    with pytest.raises(TrainingProcessError):
        owner.install()


@pytest.mark.parametrize('index', range(7))
def test_add_failure_aborts_all_objects_and_never_emits_installed_receipt(owner, index):
    owner.backend.fail_add = index
    with pytest.raises(OSError):
        owner.install()
    assert not owner.backend.rows
    assert not (owner.directory/wfp.INSTALLED).exists()
    owner.cleanup()


def test_commit_failure_aborts_and_holds_launch(owner):
    owner.backend.fail_commit = True
    with pytest.raises(OSError):
        owner.install()
    assert not owner.backend.rows
    with pytest.raises((OSError, TrainingProcessError)):
        owner.verify()


@pytest.mark.parametrize('key', ['flags', 'provider', 'sid', 'condition', 'match', 'action', 'sublayer', 'weight'])
def test_policy_drift_prevents_verification_and_deletion(owner, key):
    owner.install()
    row = owner.backend.rows[owner.plan.keys[1]]
    row[key] = row[key]+1 if isinstance(row[key], int) else 'changed'
    before = deepcopy(owner.backend.rows)
    with pytest.raises(TrainingProcessError):
        owner.verify()
    with pytest.raises(TrainingProcessError):
        owner.cleanup()
    assert owner.backend.rows == before


def test_missing_filter_and_recreated_filter_id_hold_launch(owner):
    owner.install()
    key = owner.plan.keys[1]
    saved = owner.backend.rows.pop(key)
    with pytest.raises(TrainingProcessError, match='missing'):
        owner.verify()
    owner.backend.rows[key] = {**saved, 'filter_id': saved['filter_id']+10}
    with pytest.raises(TrainingProcessError, match='evidence changed'):
        owner.verify()


@pytest.mark.parametrize('active', ['profile', 'job', 'unknown_job'])
def test_live_or_unconfirmed_tree_cannot_remove_blocks(owner, monkeypatch, active):
    owner.install()
    if active == 'profile':
        owner.profile.owner_active = True
    else:
        monkeypatch.setattr(wfp.WindowsTrainingJob, 'active_named', lambda name: 1 if active == 'job' else None)
    before = deepcopy(owner.backend.rows)
    with pytest.raises(TrainingProcessError):
        owner.cleanup()
    assert owner.backend.rows == before
    assert not (owner.directory/wfp.DELETE_INTENT).exists()


def test_partial_delete_aborts_then_exact_recovery_succeeds(owner):
    owner.install()
    owner.backend.fail_delete = owner.plan.keys[3]
    before = deepcopy(owner.backend.rows)
    with pytest.raises(OSError):
        owner.cleanup()
    assert owner.backend.rows == before
    with pytest.raises(TrainingProcessError):
        owner.verify()
    owner.backend.fail_delete = None
    assert wfp.recover(owner.directory, owner.plan.digest, owner.backend)['owned_objects_absent']
    assert not owner.backend.rows


def test_missing_install_receipt_cannot_launch_but_recovers_exact_committed_objects(owner, monkeypatch):
    original = wfp._write_new
    def fail(path, raw):
        if path.name == wfp.INSTALLED:
            raise OSError('generated receipt persistence failure')
        return original(path, raw)
    monkeypatch.setattr(wfp, '_write_new', fail)
    with pytest.raises(OSError):
        owner.install()
    assert len(owner.backend.rows) == 7
    with pytest.raises((TrainingProcessError, OSError)):
        owner.verify()
    assert owner.cleanup()['owned_objects_absent']


@pytest.mark.parametrize('name', [wfp.INTENT, ac.CREATED, ac.RESERVED, wfp.INSTALLED])
def test_corrupted_receipts_hold_launch(owner, name):
    owner.install()
    (owner.directory/name).write_bytes(b'{}')
    with pytest.raises((TrainingProcessError, KeyError, ValueError)):
        owner.verify()
    assert len(owner.backend.rows) == 7


def test_foreign_collision_is_never_adopted_or_deleted(owner):
    key = owner.plan.keys[0]
    owner.backend.rows[key] = {'key': key, 'kind': 'sublayer', 'foreign': True}
    before = deepcopy(owner.backend.rows)
    with pytest.raises(TrainingProcessError):
        owner.install()
    with pytest.raises(TrainingProcessError):
        owner.cleanup()
    assert owner.backend.rows == before


@pytest.mark.parametrize('change', [lambda p: p.update(sid='S-1-15-3-1'),
    lambda p: p.update(schema_version=True), lambda p: p.update(keys=p['keys'][:6]),
    lambda p: p.update(keys=[p['keys'][0]]*7), lambda p: p.update(extra='unexpected'),
    lambda p: p.update(sid='S-1-15-2-1-2-3-4-5-6-4294967296')])
def test_plan_rejects_unscoped_or_ambiguous_identity(owner, change):
    record = owner.plan.record()
    change(record)
    with pytest.raises(TrainingProcessError):
        wfp.Plan.read(record)


def test_backend_refuses_unbound_or_changed_object_without_calling_windows(owner):
    backend = object.__new__(wfp.WindowsBackend)
    backend.plan = None
    with pytest.raises(TrainingProcessError):
        backend.require_object(owner.plan.objects()[0])
    backend.bind(owner.plan)
    backend.require_object(owner.plan.objects()[0])
    with pytest.raises(TrainingProcessError):
        backend.require_object({**owner.plan.objects()[1], 'sid': 'S-1-15-3-1'})


def test_x64_sdk_layout_and_guid_marshaling():
    assert C.sizeof(wfp.Guid) == 16 and C.alignment(wfp.Guid) == 4
    assert C.sizeof(wfp.Filter) == 200
    assert wfp.Filter.context.offset == 152 and wfp.Filter.filter_id.offset == 176
    assert C.sizeof(wfp.Sublayer) == 72 and wfp.Sublayer.weight.offset == 64
    assert C.sizeof(wfp.Condition) == 40 and C.sizeof(wfp.Session) == 72
    guid = wfp.Guid.parse(wfp.PACKAGE_CONDITION)
    assert guid.text() == wfp.PACKAGE_CONDITION
    assert bytes(guid)[:4] == bytes.fromhex('fa78bc71')
    assert wfp.sid_bytes('S-1-15-3-1') == bytes.fromhex('010200000000000f0300000001000000')


@pytest.mark.parametrize('fault', ['extra', 'missing', 'duplicate', 'disabled', 'expanded', 'bool', 'name', 'unknown'])
def test_capability_record_rejects_unreviewed_or_disabled_grants(fault):
    rows = [{'name': name, 'sid': sid, 'attributes': 4} for name, sid in policy.CAPABILITIES]
    if fault == 'extra':
        rows.append({'name': 'extra', 'sid': 'S-1-15-3-2', 'attributes': 4})
    elif fault == 'missing':
        rows.pop()
    elif fault == 'duplicate':
        rows[1] = dict(rows[0])
    elif fault in ('disabled', 'expanded', 'bool'):
        rows[1]['attributes'] = {'disabled': 0, 'expanded': 0x14, 'bool': True}[fault]
    elif fault == 'name':
        rows[1]['name'] = 'different'
    else:
        rows[1]['sid'] = 'S-1-15-3-2'
    with pytest.raises(TrainingProcessError):
        policy.token_record('generated', rows)


def test_capability_record_orders_only_the_two_exact_grants():
    rows = [{'name': name, 'sid': sid, 'attributes': 4} for name, sid in policy.CAPABILITIES]
    assert policy.token_record('generated', list(reversed(rows)))['capabilities'] == rows


def test_job_checks_policy_before_deriving_capabilities_or_creating_process(owner, monkeypatch):
    visited = []
    monkeypatch.setattr(policy.registry, 'derive', lambda: visited.append('derive'))
    with pytest.raises((TrainingProcessError, OSError)):
        policy.WindowsWfpJob('generated', owner.profile, owner)
    assert visited == []


def test_sdk_internet_capability_matches_exact_binary_and_frees_arrays(monkeypatch):
    from ctypes import wintypes as W
    application = C.create_string_buffer(wfp.sid_bytes(policy.INTERNET_SID))
    group = C.create_string_buffer(b'g'*48)
    groups = (W.LPVOID*1)(C.addressof(group))
    caps = (W.LPVOID*1)(C.addressof(application))
    freed = []
    def derive(name, group_rows, group_count, cap_rows, cap_count):
        assert name == 'internetClient'
        C.cast(group_rows, C.POINTER(C.POINTER(W.LPVOID)))[0] = C.cast(groups, C.POINTER(W.LPVOID))
        C.cast(cap_rows, C.POINTER(C.POINTER(W.LPVOID)))[0] = C.cast(caps, C.POINTER(W.LPVOID))
        C.cast(group_count, C.POINTER(W.DWORD))[0] = 1
        C.cast(cap_count, C.POINTER(W.DWORD))[0] = 1
        return True
    def free(pointer):
        freed.append(pointer if isinstance(pointer, int) else C.cast(pointer, W.LPVOID).value)
    api = {'kernelbase': SimpleNamespace(DeriveCapabilitySidsFromName=derive),
        'advapi32': SimpleNamespace(IsValidSid=lambda sid: True, GetLengthSid=lambda sid: 16),
        'kernel32': SimpleNamespace(LocalFree=free)}
    monkeypatch.setattr(policy.registry, '_apis', lambda: api)
    monkeypatch.setattr(policy.ac, '_sid_text', lambda *args: policy.INTERNET_SID)
    assert policy.internet_capability() == wfp.sid_bytes(policy.INTERNET_SID)
    assert freed == [C.addressof(group), C.addressof(groups), C.addressof(application), C.addressof(caps)]


@pytest.mark.parametrize('failure', ['body', 'commit'])
def test_native_abort_failure_retains_original_error_and_quarantines_connection(failure):
    backend = object.__new__(wfp.WindowsBackend)
    backend.handle, backend.in_transaction, backend.transaction_uncertain = 1, False, False
    events = []
    backend.api = SimpleNamespace(
        FwpmTransactionBegin0=lambda *args: events.append('begin') or 0,
        FwpmTransactionCommit0=lambda *args: events.append('commit') or 5,
        FwpmTransactionAbort0=lambda *args: events.append('abort') or 6)
    with pytest.raises(TrainingProcessError, match='abort also failed') as caught:
        with backend.transaction():
            if failure == 'body':
                raise OSError('original body failure')
    assert ('original body failure' if failure == 'body' else 'commit failed') in str(caught.value)
    assert '0x00000006' in str(caught.value) and caught.value.__cause__ is not None
    assert backend.transaction_uncertain and not backend.in_transaction
    before = list(events)
    with pytest.raises(TrainingProcessError):
        with backend.transaction():
            pytest.fail('uncertain connection must not be reused')
    assert events == before


def event_fixture(owner):
    app = (wfp.U8*4)(1, 2, 3, 4)
    sid = C.create_string_buffer(wfp.sid_bytes(owner.plan.sid))
    drop = events.Drop(filter_id=123, layer_id=48, loopback=1)
    header = events.Header(timestamp=events.FileTime.value(101), flags=0x431, protocol=6,
        remote_port=1234, app_id=wfp.Blob(4, app), package_sid=C.addressof(sid))
    value = events.Event(header=header, type=3, drop=C.pointer(drop))
    arguments = dict(app_id=bytes(app), sid=owner.plan.sid, protocol=6, port=1234,
        direction='remote', start=100, end=102, filters={123: {'layer': wfp.LAYERS[0][1]}})
    return value, arguments, (app, sid, drop)


def test_scoped_drop_binds_current_owned_filter_and_never_claims_readiness(owner):
    value, arguments, keepalive = event_fixture(owner)
    result = events.decode(value, **arguments)
    assert result['attributed'] and result['filter_id'] == 123
    value.drop.contents.filter_id = 456
    assert events.decode(value, **arguments) == {'attributed': False, 'reason': 'another_filter_blocked'}


@pytest.mark.parametrize('fault', ['flags', 'protocol', 'port', 'time', 'app', 'sid', 'loopback', 'kind', 'null_drop'])
def test_event_prefilter_escape_or_missing_identity_holds_attribution(owner, fault):
    value, arguments, keepalive = event_fixture(owner)
    if fault == 'flags': value.header.flags = 0x31
    elif fault == 'protocol': value.header.protocol = 17
    elif fault == 'port': value.header.remote_port += 1
    elif fault == 'time': value.header.timestamp = events.FileTime.value(99)
    elif fault == 'app': keepalive[0][0] = 9
    elif fault == 'sid': keepalive[1][8] = b'\x09'
    elif fault == 'loopback': value.drop.contents.loopback = 0
    elif fault == 'kind': value.type = 1
    else: value.drop = C.POINTER(events.Drop)()
    with pytest.raises(TrainingProcessError):
        events.decode(value, **arguments)


def test_event_abi_matches_sdk_x64_and_filetime_roundtrips():
    assert (C.sizeof(events.Header), C.sizeof(events.Drop), C.sizeof(events.Event), C.sizeof(events.Template)) == (104, 56, 120, 32)
    assert events.Header.package_sid.offset == 96
    assert events.Event.drop.offset == 112 and events.Drop.layer_id.offset == 8
    assert events.Template.conditions.offset == 24
    assert events.FileTime.value(123456789123456789).number() == 123456789123456789


@pytest.mark.parametrize('fault', [None, 'unowned', 'nonlisten', 'udp', 'pointer', 'app_flag', 'local_port_flag', 'address_flag', 'address', 'version'])
def test_listen_without_header_package_requires_exact_owned_package_filter(owner, fault):
    value, arguments, keepalive = event_fixture(owner)
    value.header.flags = 0x16f
    value.header.package_sid = None
    value.header.local_port = 1234
    value.header.local_address.v4 = 0x7f000001
    arguments.update(direction='local', filters={123: {'layer': wfp.LAYERS[4][1]}})
    if fault == 'unowned': arguments['filters'] = {}
    elif fault == 'nonlisten': arguments['filters'][123]['layer'] = wfp.LAYERS[0][1]
    elif fault == 'udp': value.header.protocol = arguments['protocol'] = 17
    elif fault == 'pointer': value.header.package_sid = C.addressof(keepalive[1])
    elif fault == 'app_flag': value.header.flags &= ~0x20
    elif fault == 'local_port_flag': value.header.flags &= ~8
    elif fault == 'address_flag': value.header.flags &= ~2
    elif fault == 'address': value.header.local_address.v4 = 0
    elif fault == 'version': value.header.version = 1
    if fault:
        with pytest.raises(TrainingProcessError):
            events.decode(value, **arguments)
    else:
        result = events.decode(value, **arguments)
        assert result['attributed'] and not result['header_package_id_set']
        assert result['package_identity_source'] == 'verified_owned_filter_condition'


@pytest.mark.parametrize('change', [{'executable': 'outside.exe'}, {'protocol': 1},
    {'port': 0}, {'port': True}, {'direction': 'any'}, {'start': -1}, {'end': 2**63}])
def test_event_scope_rejects_broad_or_outside_attempt_before_any_api(owner, change):
    path = owner.directory/'runtime/generated.exe'
    path.write_bytes(b'generated never-executed image')
    instant = events.now()
    args = dict(executable=path, protocol=6, port=1234, direction='remote', start=instant, end=instant)
    args.update(change)
    with pytest.raises(TrainingProcessError):
        events.validate_scope(owner, **args)


def test_old_drop_window_cannot_be_reused_as_a_current_attempt(owner):
    path = owner.directory/'runtime/generated.exe'
    path.write_bytes(b'generated never-executed image')
    old = events.now()-1_200_000_000
    with pytest.raises(TrainingProcessError):
        events.validate_scope(owner, path, 6, 1234, 'remote', old-10, old)


def test_event_cleanup_error_preserves_attribution_failure_and_requires_reconnect():
    backend = SimpleNamespace(handle=1, transaction_uncertain=False,
        api=SimpleNamespace(FwpmNetEventDestroyEnumHandle0=lambda *args: 6))
    original = TrainingProcessError('generated event identity mismatch')
    with pytest.raises(TrainingProcessError, match='identity mismatch.*cleanup also failed') as caught:
        events._destroy_handle(backend, 2, original)
    assert caught.value.__cause__ is original and backend.transaction_uncertain


@pytest.mark.skipif(os.name != 'nt' or os.environ.get('COLLECTIGEN_TEST_WFP_NATIVE') != '1',
    reason='Explicit generated native WFP policy/recovery opt-in required')
def test_native_persistent_rules_survive_owner_crash_and_recover_exactly(tmp_path):
    fixture = Path(__file__).with_name('training_wfp_owner_fixture.py')
    result = subprocess.run([sys.executable, '-I', '-B', str(fixture), str(tmp_path)],
        timeout=20, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    directory = tmp_path/'orphan'
    backend = wfp.WindowsBackend()
    raw = (directory/wfp.INTENT).read_bytes()
    plan = wfp.Plan.read(json.loads(raw))
    try:
        ready = json.loads((directory/'controller-ready.json').read_bytes())
        assert result.returncode == 23, result.stderr.decode('utf-8', errors='replace')
        assert ready['payload_started'] is False and ready['intent_sha256'] == plan.digest
        backend.bind(plan)
        with backend.transaction(read_only=True):
            rows = wfp._snapshot(plan, backend, complete=True)
        assert rows == ready['installed']['objects']
        (directory/'post-crash-readback.json').write_bytes(_bytes({'intent_sha256': plan.digest,
            'objects': rows, 'controller_exit_code': 23, 'payload_started': False}))
    finally:
        try:
            assert wfp.recover(directory, _sha(raw), backend)['owned_objects_absent']
            created_raw = (directory/ac.CREATED).read_bytes()
            assert ac.recover_profile(directory, _sha(created_raw))['profile_deleted']
        finally:
            backend.close()


@pytest.mark.skipif(os.name != 'nt' or os.environ.get('COLLECTIGEN_TEST_WFP_NATIVE') != '1'
    or not os.environ.get('COLLECTIGEN_TEST_WFP_RUNTIME'), reason='Explicit public runtime and native WFP crash opt-in required')
def test_native_controller_crash_stops_live_root_child_and_retains_rules_until_recovery(tmp_path):
    tool = Path(__file__).parents[1]/'tools/qualify_wfp_controls.py'
    parent = tmp_path/'controller-crash'
    result = subprocess.run([sys.executable, '-I', '-B', str(tool), '--python-base',
        os.environ['COLLECTIGEN_TEST_WFP_RUNTIME'], '--work-root', str(parent),
        '--mode', 'controller-crash', '--acknowledge-authorized-wfp'],
        timeout=180, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    directory = parent/'generated'
    backend = wfp.WindowsBackend()
    raw = (directory/wfp.INTENT).read_bytes()
    plan = wfp.Plan.read(json.loads(raw))
    try:
        assert result.returncode == 23, result.stderr.decode('utf-8', errors='replace')
        ready = json.loads((parent/'controller-ready.json').read_bytes())
        assert ready['payload_started'] is True and ready['intent_sha256'] == plan.digest
        assert ready['source_unchanged_verified'] is True
        assert set(ready['roles']) == {'root', 'child'} and ready['active_cleanup_refused']
        backend.bind(plan)
        with backend.transaction(read_only=True):
            rows = wfp._snapshot(plan, backend, complete=True)
        assert rows == ready['installed']['objects']
        created = json.loads((directory/ac.CREATED).read_bytes())
        deadline = time.monotonic()+10
        while wfp.WindowsTrainingJob.active_named(created['owner_name']) != 0 and time.monotonic() < deadline:
            time.sleep(.05)
        assert wfp.WindowsTrainingJob.active_named(created['owner_name']) == 0
        (parent/'post-crash-readback.json').write_bytes(_bytes({'intent_sha256': plan.digest,
            'objects': rows, 'controller_exit_code': 23, 'payload_started': True, 'tree_stopped': True}))
    finally:
        try:
            assert wfp.recover(directory, _sha(raw), backend)['owned_objects_absent']
            created_raw = (directory/ac.CREATED).read_bytes()
            assert ac.recover_profile(directory, _sha(created_raw))['profile_deleted']
        finally:
            backend.close()


def loading_fixture(owner):
    from tests.test_training_restricted_loading import report_fixture
    from core import training_restricted_loading_contract as contract
    owner.profile.plan = SimpleNamespace(fingerprint='a'*64)
    installed = owner.install()
    token = policy.token_record(owner.plan.sid, [
        {'name': name, 'sid': sid, 'attributes': 4} for name, sid in policy.CAPABILITIES])
    job = SimpleNamespace(wfp_owner=owner, profile=owner.profile,
        boundaries=[{'phase': phase, 'wfp_verified': True, 'loopback_exempt': False} for phase in
            ('before_create', 'root_suspended', 'before_resume', 'members_observed', 'after_exit')],
        token_checks=[token, token], member_tokens=(token,))
    deleted = owner.cleanup()
    receipt = policy.loading_receipt(job, installed, deleted)
    report, _ = report_fixture()
    report.update(schema_version=4, profile=contract.WFP_PROFILE,
        process_fingerprint=owner.profile.plan.fingerprint,
        appcontainer_created_sha256=owner.plan.created_sha256,
        least_privileged_policy=receipt, tokens=[token], root_token_checks=[token, token])
    return report, token


@pytest.mark.parametrize('fault', [None, 'schema', 'profile', 'capability', 'root', 'filter', 'filter_id',
    'duplicate_id', 'boundary', 'profile_hash', 'deletion', 'ready', 'extra', 'policy_shape'])
def test_loading_evidence_requires_its_exact_policy_cleanup_and_no_readiness(owner, fault):
    from core import training_restricted_loading_contract as contract
    report, token = loading_fixture(owner)
    report = deepcopy(report)
    receipt = report['least_privileged_policy']
    if fault == 'schema': report['schema_version'] = 3
    elif fault == 'profile': report['profile'] = contract.REGISTRY_PROFILE
    elif fault == 'capability': receipt['member_tokens'][0]['capabilities'].pop()
    elif fault == 'root': receipt['root_tokens'].pop()
    elif fault == 'filter': receipt['installed']['objects'][1]['action'] = 0x1002
    elif fault == 'filter_id': receipt['installed']['objects'][1]['filter_id'] = True
    elif fault == 'duplicate_id': receipt['installed']['objects'][2]['filter_id'] = receipt['installed']['objects'][1]['filter_id']
    elif fault == 'boundary': receipt['boundaries'].pop()
    elif fault == 'profile_hash': report['appcontainer_created_sha256'] = '9'*64
    elif fault == 'deletion': receipt['deleted']['tree_stopped'] = False
    elif fault == 'ready': receipt['offline_execution_verified'] = True
    elif fault == 'extra': receipt['unreviewed'] = True
    elif fault == 'policy_shape': report['least_privileged_policy'] = None
    if fault:
        with pytest.raises((TrainingProcessError, ValueError)):
            contract.validate_report(report, expected=report, token=token)
    else:
        assert contract.validate_report(report, expected=report, token=token) == report


@pytest.mark.parametrize('lpac,registry,candidate', [(False, False, True), (True, True, True), (True, False, 1)])
def test_wfp_loading_choice_is_checked_before_any_software_inspection(monkeypatch, lpac, registry, candidate):
    from core import training_restricted_loading as loading
    service = loading.ContainedRestrictedLoadingService()
    monkeypatch.setattr(service.helpers, 'preflight', lambda *args, **kwargs: pytest.fail('No inspection'))
    with pytest.raises(TrainingProcessError):
        service.qualify(None, None, None, None, None, least_privileged=lpac, registry_read=registry, wfp_candidate=candidate)


def test_controls_cli_requires_authorization_acknowledgement_before_inspection(tmp_path, monkeypatch):
    cli = runpy.run_path(str(Path(__file__).parents[1]/'tools/qualify_wfp_controls.py'))
    monkeypatch.setitem(cli['main'].__globals__, 'qualify', lambda *args, **kwargs: pytest.fail('No inspection'))
    with pytest.raises(SystemExit) as caught:
        cli['main'](['--python-base', str(tmp_path/'source'), '--work-root', str(tmp_path/'work')])
    assert caught.value.code == 2 and not (tmp_path/'work').exists()


@pytest.mark.parametrize('schema,profile,success', [(4, 'generated-sdxl-lpac-wfp-loading-v1', True),
    (3, 'generated-sdxl-lpac-registry-read-loading-v1', False),
    (4.0, 'generated-sdxl-lpac-wfp-loading-v1', False)])
def test_wfp_loading_cli_never_substitutes_old_candidate_evidence(tmp_path, monkeypatch, schema, profile, success):
    cli = runpy.run_path(str(Path(__file__).parents[1]/'tools/qualify_restricted_loading.py'))
    calls = []
    class Service:
        def qualify(self, *args, **kwargs):
            calls.append(kwargs)
            return {'status': 'generated_restricted_loading_checked',
                'generated_model_loading_in_appcontainer_verified': True,
                'schema_version': schema, 'profile': profile}, tmp_path
    monkeypatch.setattr(cli['loading'], 'ContainedRestrictedLoadingService', Service)
    arguments = ['--least-privileged', '--wfp-candidate', '--acknowledge-authorized-wfp']
    for name in ('source', 'environment', 'python-base', 'work-root', 'report'):
        arguments += ['--'+name, str(tmp_path/name)]
    assert cli['main'](arguments) == (0 if success else 2)
    assert len(calls) == 1 and calls[0]['wfp_candidate'] is True and not calls[0]['registry_read']


@pytest.mark.parametrize('fault', [None, 'observer', 'observer_and_policy', 'profile', 'backend', 'active'])
def test_loading_cleanup_cannot_be_skipped_by_observer_or_reporting_failure(fault):
    from core import training_restricted_loading as loading
    calls = []
    observer_error = OSError('generated observer close failure')
    policy_error = OSError('generated policy recovery failure')
    def call(name, result=None):
        calls.append(name)
        if name == 'observer' and fault in ('observer', 'observer_and_policy'):
            raise observer_error
        if name == 'rules' and fault == 'observer_and_policy':
            raise policy_error
        if name == fault and fault in ('profile', 'backend'):
            raise OSError('generated '+name+' close failure')
        return result
    observer = SimpleNamespace(close=lambda: call('observer'))
    profile = SimpleNamespace(owner_active=fault == 'active', cleanup=lambda: call('profile', 'profile receipt'),
                              close=lambda: call('lease'))
    backend = SimpleNamespace(transaction_uncertain=False, close=lambda: call('backend'))
    owner = SimpleNamespace(cleanup=lambda: call('rules', 'rule receipt'))
    if fault in (None, 'active'):
        result = loading._close_owned(observer, profile, owner, backend)
        assert result == ((None, None) if fault == 'active' else ('profile receipt', 'rule receipt'))
    else:
        with pytest.raises(OSError) as caught:
            loading._close_owned(observer, profile, owner, backend)
        if fault == 'observer': assert caught.value is observer_error
        if fault == 'observer_and_policy':
            assert caught.value is policy_error and caught.value.__context__ is observer_error
    expected = ['observer']
    if fault != 'active':
        expected += ['rules']+([] if fault == 'observer_and_policy' else ['profile'])+['lease']
    assert calls == expected+['backend']
