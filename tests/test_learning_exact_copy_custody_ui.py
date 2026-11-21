"""Memory returns through real local wrappers; no model or registry operations."""
from dataclasses import replace
from types import SimpleNamespace
import os

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtGui import QFont, QFontDatabase, QGuiApplication
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog
from shiboken6 import isValid

from core.model_resource_registry import ResourceRecoveryRequired
from test_learning_exact_copy_admission_ui import review, begin, memory_preview, IDENTITY, PHASES, source_app
from test_learning_focused_help_ui import capture
from test_learning_known_folders_admission_ui import STOCK


def operation(o, phase, *, value='default', error=None, snapshot_error=False, selected_path=None):
    calls = []
    def returned(kind, result):
        def run(*a, **kw):
            calls.append(kind)
            if error is not None: raise error
            return result
        return run
    preview = memory_preview()
    result = preview if phase == 'preview' else IDENTITY if phase == 'attach' else 'committed'
    if value != 'default': result = value
    o.d.workspace.preview_exact_location = returned('preview', result)
    o.d.workspace.attach_exact_location = returned('attach', result)
    o.owner.registry.recover = returned('recover', result)
    if snapshot_error:
        def snapshot(): raise OSError('Synthetic post-reconciliation snapshot failure')
        o.owner.registry.snapshot = snapshot
    elif phase == 'recover': o.owner.registry.snapshot = lambda: ({'resources': {}}, 'next-revision')
    if phase == 'preview' and selected_path is not None:
        o.d.preview_path(selected_path); task = o.state.tasks[-1]
    else: task = begin(o, phase)
    job = SimpleNamespace(cancel_requested=False, update=lambda *args: None)
    try: packet = task.function(job)
    except InterruptedError: packet = (False, 'Synthetic cancellation', False)
    return SimpleNamespace(task=task, record=task._copy_outcome, packet=packet, calls=calls, value=result)


def terminal(op, kind='complete'):
    op.task._observer = ''
    if kind == 'complete': op.task.signals.complete.emit(op.packet)
    elif kind == 'failed': op.task.signals.failed.emit('Synthetic coordinator failure after return')
    else: op.task.signals.cancelled.emit()


def blocked(o, op):
    count = len(o.state.tasks)
    o.d._choose(); o.d.preview_path('must-not-read.safetensors')
    o.d._apply(); o.d._recover()
    o.d._run('Must not replay', lambda _: pytest.fail('Replay'), lambda _: None, phase='attach')
    assert len(o.state.tasks) == count and len(op.calls) == 1


@pytest.mark.parametrize('phase', PHASES)
@pytest.mark.parametrize('kind', ['complete', 'failed', 'cancelled'])
def test_returned_fact_precedes_terminal_classification(qt_test_scope, monkeypatch, phase, kind):
    with review(qt_test_scope, monkeypatch, mode='confirmed') as o:
        op = operation(o, phase)
        assert op.record['returned'] and not op.record['ack_attempted']
        raw = op.record['value']; terminal(op, kind)
        assert op.record['value'] is raw and op.record['ack_attempted'] and op.record['validated']
        assert not op.record['ack_error'] and o.d._task is None and op.calls == [phase]
        if phase == 'attach':
            assert o.d.attached and o.d._effect_hold
            if kind != 'complete': assert o.d.isVisible() and not o.state.returns
            blocked(o, op)
        elif phase == 'recover':
            assert o.d.revision == 'next-revision'
            if kind != 'complete': assert o.d._effect_hold; blocked(o, op)
            else: assert o.d.choose.isEnabled() and not o.d.recover.isVisible()
        elif kind == 'complete': assert o.d._preview is raw and o.d.apply.isEnabled()
        else: assert o.d._preview is None and o.d.choose.isEnabled()
        op.task.signals.cancelled.emit()
        assert op.record['value'] is raw and op.calls == [phase]


@pytest.mark.parametrize('phase', PHASES)
@pytest.mark.parametrize('value', [None, '', False])
def test_falsey_invalid_return_is_retained_and_held(qt_test_scope, monkeypatch, phase, value):
    with review(qt_test_scope, monkeypatch, mode='confirmed') as o:
        op = operation(o, phase, value=value); terminal(op)
        assert op.record['returned']
        if phase != 'recover': assert op.record['value'] is value
        else: assert op.record['reconciliation']['returned'] and op.record['reconciliation']['outcome'] is value
        assert op.record['ack_attempted'] and op.record['ack_error'] and o.d._effect_hold
        assert o.d._preview is None and not o.d.attached
        blocked(o, op)


@pytest.mark.parametrize('field', ['resource_id', 'registry_token', 'path', 'inspection_identity'])
def test_preview_matches_original_model_revision_and_selected_copy(qt_test_scope, monkeypatch, field):
    with review(qt_test_scope, monkeypatch, mode='confirmed') as o:
        preview = memory_preview()
        if field == 'resource_id': preview = replace(preview, resource_id='sha256:'+'b'*64)
        elif field == 'registry_token': preview = replace(preview, registry_token='different-revision')
        elif field == 'path': preview = memory_preview('different-copy.safetensors')
        else: preview = replace(preview, inspection=replace(preview.inspection, resource_id='sha256:'+'c'*64))
        op = operation(o, 'preview', value=preview); terminal(op)
        assert op.record['value'] is preview and op.record['ack_error'] and o.d._effect_hold
        blocked(o, op)


def test_preview_binding_uses_canonical_lexical_path_normalization(qt_test_scope, monkeypatch):
    from pathlib import Path
    with review(qt_test_scope, monkeypatch, mode='confirmed') as o:
        chosen = Path.cwd()/'synthetic-parent'/'..'/'synthetic-selected-copy.safetensors'
        op = operation(o, 'preview', selected_path=str(chosen)); terminal(op)
        assert not op.record['ack_error'] and o.d._preview is op.record['value']


@pytest.mark.parametrize('outcome', ['committed', 'unchanged', 'nothing_pending'])
def test_recovery_return_before_snapshot_failure_is_not_replayed(qt_test_scope, monkeypatch, outcome):
    with review(qt_test_scope, monkeypatch, mode='confirmed') as o:
        op = operation(o, 'recover', value=outcome, snapshot_error=True)
        recovery = op.record['reconciliation']
        assert recovery['returned'] and recovery['outcome'] == outcome and not recovery['snapshot_returned']
        assert recovery['snapshot_error'] and not op.record['returned']
        terminal(op)
        assert op.record['ack_error'] and o.d._effect_hold and not o.d.recover.isVisible()
        assert o.d.revision == 'revision' and 'revision is unconfirmed' in o.d.status.text()
        blocked(o, op)


@pytest.mark.parametrize('phase', ['preview', 'attach', 'recover', 'recover_partial'])
def test_captured_entry_overrides_apparent_stock_no_admission(qt_test_scope, monkeypatch, phase):
    from qt_app import workers
    with review(qt_test_scope, monkeypatch, mode='confirmed') as o:
        actual_phase = 'recover' if phase == 'recover_partial' else phase
        o.d.workspace.preview_exact_location = lambda *a, **kw: memory_preview()
        o.d.workspace.attach_exact_location = lambda *a, **kw: IDENTITY
        o.owner.registry.recover = lambda: 'committed'
        if phase == 'recover_partial':
            def snapshot(): raise OSError('Synthetic snapshot after recovery')
            o.owner.registry.snapshot = snapshot
        def start(task):
            assert not task.job_id and not task._observer
            task.function(SimpleNamespace(cancel_requested=False, update=lambda *a: None))
            raise RuntimeError(STOCK[0])
        monkeypatch.setattr(workers.CoordinatedCallTask, 'start', start)
        task = begin(o, actual_phase); record = task._copy_outcome
        assert record['entered'] and o.d._task is task and o.d._admission_unconfirmed
        assert not task._cancelled and not o.state.detached
        task.signals.cancelled.emit()
        assert record['ack_attempted'] and o.d._task is None
        if phase == 'attach': assert o.d.attached
        elif phase == 'recover_partial': assert record['ack_error'] and record['reconciliation']['returned']


@pytest.mark.parametrize('phase', ['attach', 'recover'])
@pytest.mark.parametrize('error', [InterruptedError('Synthetic cancellation'), ValueError('Synthetic later failure')])
def test_no_return_does_not_assert_no_mutation(qt_test_scope, monkeypatch, phase, error):
    with review(qt_test_scope, monkeypatch, mode='confirmed') as o:
        op = operation(o, phase, error=error); terminal(op)
        assert not op.record['returned'] and o.d._effect_hold
        assert 'not fully confirmed' in o.d.status.text() and 'No location was added' not in o.d.status.text()
        blocked(o, op)


def test_known_pending_recovery_is_explicit_separate_branch(qt_test_scope, monkeypatch):
    with review(qt_test_scope, monkeypatch, mode='confirmed') as o:
        op = operation(o, 'attach', error=ResourceRecoveryRequired('Synthetic retained publication'))
        terminal(op)
        assert o.d._effect_hold and o.d._recovery_required and o.d.recover.isEnabled()
        calls = []
        o.owner.registry.recover = lambda: calls.append('explicit-recover') or 'unchanged'
        o.owner.registry.snapshot = lambda: ({'resources': {}}, 'current-after-recovery')
        QTest.mouseClick(o.d.recover, Qt.LeftButton)
        task = o.state.tasks[-1]; packet = task.function(SimpleNamespace(cancel_requested=False))
        task.signals.complete.emit(packet)
        assert calls == ['explicit-recover'] and not o.d._effect_hold and o.d.choose.isEnabled()
        assert o.d.revision == 'current-after-recovery' and not o.d.recover.isVisible()
        assert len(op.calls) == 1


@pytest.mark.parametrize('moment', ['before', 'after'])
def test_acknowledgement_exception_retains_once_and_blocks_replay(qt_test_scope, monkeypatch, moment):
    with review(qt_test_scope, monkeypatch, mode='confirmed') as o:
        op = operation(o, 'attach'); real = o.d._acknowledge_copy_outcome; calls = []
        def acknowledge(record):
            calls.append(record)
            if moment == 'after': real(record)
            raise ValueError('Synthetic acknowledgement projection failure')
        monkeypatch.setattr(o.d, '_acknowledge_copy_outcome', acknowledge)
        terminal(op); terminal(op, 'cancelled')
        assert calls == [op.record] and op.record['ack_attempted'] and op.record['ack_error']
        assert op.record['returned'] and op.record['value'] == IDENTITY and o.d._effect_hold
        assert o.d.attached == (moment == 'after'); blocked(o, op)


@pytest.mark.parametrize('parent_kind', ['models', 'selector'])
@pytest.mark.parametrize('presentation', ['veto', 'error'])
def test_effect_acknowledgement_survives_unaccepted_or_failed_presentation(qt_test_scope, monkeypatch, parent_kind, presentation):
    with review(qt_test_scope, monkeypatch, mode='confirmed', parent_kind=parent_kind) as o:
        op = operation(o, 'attach')
        def accept():
            if presentation == 'error': raise ValueError('Synthetic presentation failure')
        monkeypatch.setattr(o.d, 'accept', accept)
        terminal(op)
        assert o.d.isVisible() and o.d.attached and o.d._effect_hold and not o.state.returns
        assert op.record['validated'] and not op.record['ack_error']
        assert bool(op.record['presentation_error']) == (presentation == 'error')
        blocked(o, op); o.d.reject()
        assert o.state.returns == ['reload'] and o.d.attached
        if parent_kind == 'selector': assert o.owner._restore_unavailable_after_reload == 'synthetic-unavailable-choice'


@pytest.mark.parametrize('parent_kind', ['models', 'selector'])
def test_parent_close_acknowledges_return_before_single_continuation(qt_test_scope, monkeypatch, parent_kind):
    with review(qt_test_scope, monkeypatch, mode='confirmed', parent_kind=parent_kind) as o:
        op = operation(o, 'attach')
        assert not o.d.request_parent_close(lambda: o.state.continuations.append((o.d.attached, op.record['ack_attempted'])))
        ticket = o.d._close_parent; terminal(op, 'cancelled'); ticket(); terminal(op)
        assert o.state.continuations == [(True, True)] and o.d._close_parent is None
        assert o.d.attached and not o.d.isVisible() and op.calls == ['attach']


@pytest.mark.parametrize('change', ['owner', 'child', 'deleted_owner'])
def test_original_raw_return_survives_unavailable_or_replaced_owner(qt_test_scope, monkeypatch, change):
    with review(qt_test_scope, monkeypatch, mode='confirmed') as o:
        op = operation(o, 'attach')
        if change == 'owner': o.d.owner = QDialog()
        elif change == 'child': o.owner._exact_copy_dialog = object()
        else:
            o.d.setParent(None); o.owner.deleteLater()
            QCoreApplication.sendPostedEvents(o.owner, QEvent.DeferredDelete)
            assert not isValid(o.owner)
        terminal(op, 'cancelled')
        assert op.record['returned'] and op.record['value'] == IDENTITY and op.record['ack_attempted']
        assert op.record['presentation_error'] and not o.state.returns and o.d._task is None
        if change == 'owner': o.d.owner = o.owner


def test_terminal_conflict_preserves_valid_return_but_cannot_autoaccept(qt_test_scope, monkeypatch):
    with review(qt_test_scope, monkeypatch, mode='confirmed') as o:
        op = operation(o, 'attach')
        op.packet = (True, 'sha256:'+'d'*64, False); terminal(op)
        assert o.d.attached and o.d.isVisible() and op.record['value'] == IDENTITY
        assert op.record['presentation_error'] and not o.state.returns
        blocked(o, op)


@pytest.mark.parametrize('packet', [None, False, ('bad',), (False, 'bad', 'not-a-flag')])
def test_malformed_terminal_retains_original_fact_and_holds(qt_test_scope, monkeypatch, packet):
    with review(qt_test_scope, monkeypatch, mode='confirmed') as o:
        op = operation(o, 'attach'); op.packet = packet; terminal(op)
        assert o.d.attached and o.d.isVisible() and op.record['value'] == IDENTITY
        assert op.record['presentation_error'] and o.d._effect_hold
        blocked(o, op)


@pytest.mark.parametrize('field', ['registry', 'inspection'])
def test_attachment_return_cannot_acknowledge_invalid_original_preview(qt_test_scope, monkeypatch, field):
    with review(qt_test_scope, monkeypatch, mode='confirmed') as o:
        op = operation(o, 'attach'); original = op.record['preview']
        op.record['preview'] = replace(original, registry_token='foreign') if field == 'registry' else replace(original, inspection=replace(original.inspection, resource_id='foreign'))
        terminal(op)
        assert op.record['ack_error'] and not o.d.attached and o.d._effect_hold
        blocked(o, op)


def test_stale_old_result_cannot_retire_or_acknowledge_replacement(qt_test_scope, monkeypatch):
    with review(qt_test_scope, monkeypatch, mode='confirmed') as o:
        old = operation(o, 'preview'); terminal(old, 'cancelled')
        new = operation(o, 'preview'); terminal(old)
        assert o.d._task is new.task and not new.record['ack_attempted']
        terminal(new); assert o.d._preview is new.record['value']


def test_reentrant_acknowledgement_cannot_clear_replacement_task(qt_test_scope, monkeypatch):
    with review(qt_test_scope, monkeypatch, mode='confirmed') as o:
        old = operation(o, 'preview'); replacement = object(); real = o.d._acknowledge_copy_outcome
        def acknowledge(record): real(record); o.d._task = replacement
        monkeypatch.setattr(o.d, '_acknowledge_copy_outcome', acknowledge)
        terminal(old); assert o.d._task is replacement and old.record['ack_attempted']
        o.d._task = None


@pytest.mark.parametrize('change', ['delete_child', 'replace_owner'])
def test_reentrant_presentation_keeps_fact_without_touching_replaced_qt_context(qt_test_scope, monkeypatch, change):
    with review(qt_test_scope, monkeypatch, mode='confirmed') as o:
        op = operation(o, 'attach')
        def accept():
            if change == 'delete_child':
                o.d.deleteLater(); QCoreApplication.sendPostedEvents(o.d, QEvent.DeferredDelete)
            else: o.d.owner = QDialog()
            raise ValueError('Synthetic reentrant presentation failure')
        monkeypatch.setattr(o.d, 'accept', accept); terminal(op)
        assert op.record['validated'] and op.record['value'] == IDENTITY and op.record['presentation_error']
        assert not o.state.returns
        if change == 'replace_owner': o.d.owner = o.owner


@pytest.mark.parametrize('theme', ['dark', 'light'])
def test_visible_return_after_cancel_and_partial_recovery(source_app, qt_test_scope, monkeypatch, theme):
    if os.environ.get('LRN_FOCUS_CAPTURE_DIR'): assert QGuiApplication.platformName() == 'windows'
    font = QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf'); assert font >= 0
    qt_test_scope.app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))
    try:
        with review(qt_test_scope, monkeypatch, mode='confirmed', theme=theme) as o:
            preview = operation(o, 'preview'); terminal(preview)
            op = operation(o, 'attach'); terminal(op, 'cancelled')
            capture(o.d, theme+'-custody', '01_returned_attachment')
            assert o.d.attached and not o.d.apply.isEnabled() and not o.d.choose.isEnabled()
            QTest.mouseClick(o.d.back, Qt.LeftButton)
            assert not o.d.isVisible() and o.state.returns == ['reload']
        with review(qt_test_scope, monkeypatch, mode='confirmed', theme=theme) as o:
            preview = operation(o, 'preview'); terminal(preview)
            pending = operation(o, 'attach', error=ResourceRecoveryRequired('Synthetic retained publication')); terminal(pending)
            op = operation(o, 'recover', snapshot_error=True); terminal(op)
            capture(o.d, theme+'-custody', '02_partial_recovery')
            assert o.d._effect_hold and not o.d.recover.isVisible()
            QTest.mouseClick(o.d.back, Qt.LeftButton)
            assert o.state.returns == ['reload']
        with review(qt_test_scope, monkeypatch, mode='confirmed', theme=theme) as o:
            preview = operation(o, 'preview'); terminal(preview)
            op = operation(o, 'attach', value='wrong-returned-identity'); terminal(op)
            capture(o.d, theme+'-custody', '03_invalid_return')
            assert op.record['ack_error'] and not o.d.attached
    finally: assert QFontDatabase.removeApplicationFont(font)
