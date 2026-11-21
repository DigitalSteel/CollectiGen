"""08C5 actual fixture capture -> original Help flow -> stock verified ZIP."""
from dataclasses import replace
import hashlib
import json
from pathlib import Path
from threading import Event, get_ident
import time
import zipfile

import pytest

from test_diagnostic_worker_candidate import (
    no_external_actions, setup, start, request_poll, settle, until, retire,
)
from suite_core.diagnostic_host_candidate import OperationState
from suite_core.diagnostic_review_candidate import ReviewStatus, ReviewIssue
from suite_core.diagnostics import Diagnostics, Component
from suite_core.manager.diagnostic_help_provider import ManagerDiagnosticsService
from suite_core.manager.diagnostic_help_candidate import DiagnosticsHelpFlow, HelpRequest, HelpAction
from suite_core.tests.fixtures.manager.async_test_fixtures import State


def captured(scope):
    bridge, fixture, state = setup(scope)
    try:
        start(bridge, fixture)
        fixture.raise_poll = True
        request_poll(bridge)
        settle(bridge, fixture)
        assert state['host'].receipts[-1].state is OperationState.FAILED
        state['retry'].set()  # Explicit source-fixture recovery decision.
        fixture.raise_poll = False
        fixture.next_state = State.EXITED
        request_poll(bridge)
        until(bridge, fixture, lambda: state['host'].receipts[-1].state is OperationState.SUCCEEDED)
        correlation = state['host'].receipts[-1].diagnostic_correlation
    finally:
        retire(bridge, fixture, state)
    assert bridge.fixture_diagnostic_status.relay.closed and not bridge._thread.is_alive()
    return scope/'generated-diagnostics', correlation


def help_flow(root):
    service = ManagerDiagnosticsService(root, '0.1.0-alpha.17')
    return service, DiagnosticsHelpFlow(service.provider())


def help_settled(flow):
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        flow.poll()
        if flow.pending is None and not flow.close_held:
            return
        time.sleep(.002)
    raise AssertionError('Original Help Future/thread failed bounded retirement')


def close_help(service, flow):
    flow.begin_close()
    help_settled(flow)
    assert service.closed and service.executor.closed and not service.close_held
    thread = service.executor._thread
    assert thread is None or not thread.is_alive()


def preview(flow):
    assert flow.preview()
    help_settled(flow)
    assert flow.state.status is ReviewStatus.READY
    assert not flow.state.selection_confirmed
    return flow.state.preview


def check_zip(destination, frozen, review):
    with zipfile.ZipFile(destination) as archive:
        assert set(archive.namelist()) == set(review.selected) | {'manifest.json'}
        manifest = json.loads(archive.read('manifest.json'))
        assert {row['name'] for row in manifest['files']} == set(review.selected)
        expected = dict(frozen.files)
        for row in manifest['files']:
            data = archive.read(row['name'])
            assert data == expected[row['name']] and len(data) == row['bytes']
            assert hashlib.sha256(data).hexdigest() == row['sha256']
        assert dict(review.hashes) == {
            name: hashlib.sha256(archive.read(name)).hexdigest() for name in archive.namelist()
        }
        assert b'SYNTHETIC_RAW_LOG_NEVER_READ' not in b''.join(archive.read(n) for n in archive.namelist())


def test_help_construction_is_inert_and_never_authorizes_capture(tmp_path, monkeypatch):
    import suite_core.manager.diagnostic_help_provider as backend
    calls = []
    def forbidden(*args, **kwargs):
        calls.append(True)
        raise AssertionError('Construction must not create reader/recorder')
    monkeypatch.setattr(backend, 'Diagnostics', forbidden)
    root = tmp_path/'absent-generated-root'
    service, flow = help_flow(root)
    try:
        assert not root.exists() and calls == []
        assert service.executor._thread is None and service._future is None
        assert not flow.can_export and flow.pending is None
    finally:
        close_help(service, flow)


@pytest.mark.parametrize('members', [('diagnostics.json',), ('diagnostics.json','runtime.json')])
def test_original_capture_reaches_help_and_stock_exact_selected_zip(tmp_path, monkeypatch, members):
    root, correlation = captured(tmp_path/'capture')
    raw = root/'logs'/'tagmanager.log'
    raw.write_text('SYNTHETIC_RAW_LOG_NEVER_READ', encoding='utf-8')
    original_open = Path.open
    def guarded_open(path, *args, **kwargs):
        assert path != raw, 'Raw log must not be read by Preview/export'
        return original_open(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'open', guarded_open)
    service, flow = help_flow(root)
    try:
        frozen = preview(flow)
        rows = json.loads(dict(frozen.files)['diagnostics.json'])['events']
        assert len(rows) == 1 and rows[0]['failure'][0]['type'] == 'RuntimeError'
        assert [r['outcome'] for r in rows[0]['recoveries']] == ['pending','succeeded']
        payloads = b''.join(payload for name, payload in frozen.files)
        assert str(root).encode() not in payloads and b'Synthetic missing observation' not in payloads
        assert correlation and not flow.can_export
        for name in members:
            assert flow.select(name, True)
        destination = tmp_path/'reviewed-selection.zip'
        assert flow.export(destination)
        help_settled(flow)
        assert flow.state.status is ReviewStatus.EXPORTED and flow.state.selected == members
        check_zip(destination, frozen, flow.state)
        assert service.executor._thread.ident != get_ident()
    finally:
        close_help(service, flow)


def test_later_records_cannot_mutate_or_replace_issued_preview(tmp_path):
    root, _ = captured(tmp_path/'capture')
    service, flow = help_flow(root)
    try:
        frozen = preview(flow)
        exact = dict(frozen.files)['diagnostics.json']
        assert flow.select('diagnostics.json', True)
        later = Diagnostics(root, component=Component.MANAGER, build='0.1.0-alpha.17')
        try:
            assert later.failure(RuntimeError('SYNTHETIC_LATER_PRIVATE_MESSAGE'))
        finally:
            later.close()
        destination = tmp_path/'original-review.zip'
        assert flow.export(destination)
        help_settled(flow)
        assert flow.state.status is ReviewStatus.EXPORTED and flow.state.preview is frozen
        check_zip(destination, frozen, flow.state)
        assert dict(frozen.files)['diagnostics.json'] == exact
        refreshed = preview(flow)
        assert refreshed is not frozen and dict(refreshed.files)['diagnostics.json'] != exact
        assert not flow.can_export  # New scope requires a new deliberate selection.
    finally:
        close_help(service, flow)


def test_cancel_and_no_clobber_preserve_review_source_and_existing_file(tmp_path):
    root, _ = captured(tmp_path/'capture')
    service, flow = help_flow(root)
    source = root/'logs'/'diagnostics-manager.jsonl'
    before = source.read_bytes()
    try:
        frozen = preview(flow)
        assert flow.select('diagnostics.json', True)
        assert not flow.export(None) and flow.state.status is ReviewStatus.CANCELLED
        assert flow.state.preview is frozen and flow.state.selected == ('diagnostics.json',)
        destination = tmp_path/'existing-review.zip'
        destination.write_bytes(b'GENERATED_EXISTING_FILE_PRESERVE')
        assert flow.export(destination)
        help_settled(flow)
        assert flow.state.status is ReviewStatus.FAILED and flow.state.issue is ReviewIssue.DESTINATION_EXISTS
        assert destination.read_bytes() == b'GENERATED_EXISTING_FILE_PRESERVE'
        assert source.read_bytes() == before and flow.state.preview is frozen
    finally:
        close_help(service, flow)


def test_foreign_or_unissued_review_scope_refuses_before_write(tmp_path):
    root, _ = captured(tmp_path/'capture')
    service, flow = help_flow(root)
    try:
        frozen = preview(flow)
        assert flow.select('diagnostics.json', True)
        target = tmp_path/'foreign-review.zip'
        clone = replace(flow.state, preview=replace(frozen))
        request = HelpRequest(service._sequence+1, HelpAction.EXPORT, clone, target)
        assert not service.submit(request) and service._future is None and not target.exists()
        other, other_flow = help_flow(tmp_path/'different-generated-scope')
        try:
            assert not other.submit(HelpRequest(1, HelpAction.EXPORT, flow.state, target))
            assert not target.exists() and other.executor._thread is None
        finally:
            close_help(other, other_flow)
        assert flow.export(tmp_path/'owned-review.zip')
        help_settled(flow)
        assert flow.state.status is ReviewStatus.EXPORTED
    finally:
        close_help(service, flow)


def test_cancelled_preview_and_close_wait_for_original_help_worker(tmp_path, monkeypatch):
    import suite_core.manager.diagnostic_help_provider as backend
    root, _ = captured(tmp_path/'capture')
    entered, release = Event(), Event()
    original_preview = backend.Diagnostics.preview
    def blocked(reader):
        entered.set()
        assert release.wait(timeout=3)
        return original_preview(reader)
    monkeypatch.setattr(backend.Diagnostics, 'preview', blocked)
    service, flow = help_flow(root)
    try:
        assert flow.preview() and entered.wait(timeout=2)
        assert flow.cancel_preview() and flow.close_held
        flow.begin_close()
        assert service.closed and flow.close_held and not flow.can_request
        release.set()
        help_settled(flow)
        assert flow.state.preview is None and not flow.can_export
        assert not service.close_held and not service.executor._thread.is_alive()
    finally:
        release.set()
        close_help(service, flow)
