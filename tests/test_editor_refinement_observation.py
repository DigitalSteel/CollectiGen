"""Public prepared-editor initial-read integration; final staging remains original."""
from pathlib import Path
import os
import threading
import time

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from tests.test_relation_native_editor_ui import native_editor, capture_ui
from suite_core.tests.test_encyclopedia_editing_ui import modal_driver


def wait(scope,predicate):
    deadline=time.monotonic()+5
    while time.monotonic()<deadline:
        scope.settle()
        if predicate():return
        QTest.qWait(5)
    assert predicate()


@pytest.fixture
def coordinated(native_editor,monkeypatch,qt_test_scope):
    import qt_app.image_data_editor as module
    from core.background_jobs import BackgroundJobManager
    jobs=BackgroundJobManager(limits={'io':1})
    original=module.ImageDataEditor
    def construct(*args,**kwargs):return original(*args,background_jobs=jobs,**kwargs)
    monkeypatch.setattr(module,'ImageDataEditor',construct)
    yield (*native_editor,jobs)
    jobs.shutdown(wait=True);qt_test_scope.settle()


def click_review(editor,scope):
    chip=next(c for c in editor.tag_chips._chips if c.value=='white footwear')
    QTest.mouseClick(chip,Qt.LeftButton);scope.settle()
    QTest.mouseClick(editor.refine_selected_tag_button,Qt.LeftButton)


def choose_detail(dialog,scope):
    dialog.occurrence.setFocus();QTest.keyClick(dialog.occurrence,Qt.Key_Home)
    assert dialog.occurrence.currentData().owner_id=='a'
    item=next(dialog.choices.topLevelItem(i) for i in range(dialog.choices.topLevelItemCount())
              if dialog.choices.topLevelItem(i).data(0,Qt.UserRole)=='boots')
    QTest.mouseClick(dialog.choices.viewport(),Qt.LeftButton,pos=dialog.choices.visualItemRect(item).center())
    QTest.keyClick(dialog.choices,Qt.Key_Space)
    capture_ui(dialog,'coordinated-choice')
    QTest.mouseClick(dialog.replace_button,Qt.LeftButton)


@pytest.mark.parametrize('action',['cancel','close'])
def test_delayed_initial_read_paints_and_retains_cancel_close(coordinated,qt_test_scope,monkeypatch,action):
    import qt_app.refinement_observation as module
    open_editor,image,_profile,jobs=coordinated;editor=open_editor()
    before=editor.record.sidecar_path.read_bytes();pixels=image.read_bytes()
    entered=threading.Event();release=threading.Event();original=module.observe_native_request
    def delayed(request,**kwargs):
        entered.set();assert release.wait(5)
        return original(request,**kwargs)
    monkeypatch.setattr(module,'observe_native_request',delayed)
    heartbeats=[];timer=QTimer(editor);timer.setInterval(10);timer.timeout.connect(lambda:heartbeats.append(1));timer.start()
    try:
        click_review(editor,qt_test_scope);wait(qt_test_scope,entered.is_set)
        flow=editor._refinement_observation
        assert flow.busy and not flow._scope.physically_drained()
        assert not editor.tabs.isEnabled()
        QTest.qWait(1100)
        assert len(heartbeats)>5 and 'Elapsed 1s' in flow._progress.bar.format()
        capture_ui(editor,'coordinated-wait-'+action)
        if action=='close':assert not editor.close()
        else:QTest.mouseClick(flow._progress.stop,Qt.LeftButton)
        assert flow.busy and editor.isVisible()
        release.set();wait(qt_test_scope,lambda:not flow.busy)
        assert flow._scope.physically_drained()
        assert editor.record.sidecar_path.read_bytes()==before and image.read_bytes()==pixels
        assert not editor._pending_scoped_tag_additions
        if action=='close':assert not editor.isVisible()
        else:
            assert editor.isVisible();capture_ui(editor,'coordinated-cancelled')
            assert editor.close()
    finally:release.set();timer.stop()


def test_initial_read_never_reads_files_on_editor_thread(coordinated,qt_test_scope,monkeypatch):
    from qt_app.tag_identity_review import RetiredImageTagDialog
    open_editor,image,_profile,jobs=coordinated;editor=open_editor()
    owner=threading.get_ident();original=Path.read_bytes
    def guarded(path):
        assert threading.get_ident()!=owner,'Initial observation read on UI thread'
        return original(path)
    def cancel(dialog):QTest.keyClick(dialog,Qt.Key_Escape)
    timer,errors=modal_driver(qt_test_scope,RetiredImageTagDialog,cancel)
    try:
        with monkeypatch.context() as m:
            m.setattr(Path,'read_bytes',guarded)
            click_review(editor,qt_test_scope)
            wait(qt_test_scope,lambda:editor._refinement_observation is not None and not editor._refinement_observation.busy)
        assert not errors,errors
        assert not editor.has_unsaved_changes()
        assert editor.close()
    finally:timer.stop()


def test_failure_explicit_retry_then_original_scoped_save_reopen(coordinated,qt_test_scope,monkeypatch):
    import qt_app.refinement_observation as module
    from qt_app.components import window_status_footer
    from qt_app.tag_identity_review import RetiredImageTagDialog
    from core import ImageRecord
    open_editor,image,_profile,jobs=coordinated;editor=open_editor()
    before=editor.record.sidecar_path.read_bytes();pixels=image.read_bytes()
    original=module.observe_native_request
    def fail(*args,**kwargs):raise ValueError('Synthetic observation unavailable; retry explicitly')
    monkeypatch.setattr(module,'observe_native_request',fail)
    click_review(editor,qt_test_scope);wait(qt_test_scope,lambda:not editor._refinement_observation.busy)
    assert 'Synthetic observation unavailable' in window_status_footer(editor).details.toPlainText()
    assert editor.record.sidecar_path.read_bytes()==before
    monkeypatch.setattr(module,'observe_native_request',original)
    timer,errors=modal_driver(qt_test_scope,RetiredImageTagDialog,lambda d:choose_detail(d,qt_test_scope))
    try:
        click_review(editor,qt_test_scope);wait(qt_test_scope,lambda:editor.undo_tag_button.isEnabled())
        assert not errors,errors
        assert editor.record.sidecar_path.read_bytes()==before
        capture_ui(editor,'coordinated-pending')
        QTest.mouseClick(editor.save_button,Qt.LeftButton);qt_test_scope.settle()
        assert editor.persisted_changes and not editor.isVisible()
        reopened=open_editor();saved=ImageRecord(image)
        assert saved.annotation.objects[0].tags==['white footwear','white boots']
        assert saved.annotation.objects[1].tags==['white footwear']
        assert saved.annotation.source['wd']['unknown']['keep'] is True and image.read_bytes()==pixels
        capture_ui(reopened,'coordinated-reopened');assert reopened.close()
    finally:timer.stop()


def test_changed_live_binding_discards_initial_result(coordinated,qt_test_scope,monkeypatch):
    import qt_app.refinement_observation as module
    from qt_app.components import window_status_footer
    open_editor,image,profile,jobs=coordinated;editor=open_editor()
    before=editor.record.sidecar_path.read_bytes()
    entered=threading.Event();release=threading.Event();original=module.observe_native_request
    def delayed(request,**kwargs):
        entered.set();assert release.wait(5);return original(request,**kwargs)
    monkeypatch.setattr(module,'observe_native_request',delayed)
    try:
        click_review(editor,qt_test_scope);wait(qt_test_scope,entered.is_set)
        profile[1].categories['footwear'].description='Concurrent synthetic catalog change'
        release.set();wait(qt_test_scope,lambda:not editor._refinement_observation.busy)
        assert 'changed' in window_status_footer(editor).details.toPlainText()
        footer=window_status_footer(editor)
        assert 'Detail not added.' in footer.notice.text()
        assert 'preserve your unsaved edits before reopening' in footer.details.toPlainText()
        QTest.mouseClick(footer.details_button,Qt.LeftButton);qt_test_scope.settle()
        assert footer.details.isVisible()
        capture_ui(editor,'changed-binding-recovery-guidance')
        assert not editor._pending_scoped_tag_additions and editor.record.sidecar_path.read_bytes()==before
        assert editor.close()
    finally:release.set()


def test_preparation_refusal_has_guidance_without_starting_worker(coordinated,qt_test_scope,monkeypatch):
    import qt_app.refinement_observation as module
    from qt_app.components import window_status_footer
    open_editor,image,profile,jobs=coordinated;editor=open_editor()
    sidecar=editor.record.sidecar_path.read_bytes();pixels=image.read_bytes()
    calls=[]
    def unavailable(*args,**kwargs):
        raise ValueError('Synthetic source setup is unavailable')
    def forbidden(*args,**kwargs):
        calls.append(1);raise AssertionError('Preparation refusal dispatched a worker')
    monkeypatch.setattr(module,'prepare_editor_observation',unavailable)
    monkeypatch.setattr(module,'observe_native_request',forbidden)
    click_review(editor,qt_test_scope);qt_test_scope.settle()
    assert not calls and not editor._refinement_observation.busy
    assert not editor._pending_scoped_tag_additions and not editor.has_unsaved_changes()
    assert editor.record.sidecar_path.read_bytes()==sidecar and image.read_bytes()==pixels
    footer=window_status_footer(editor)
    assert 'Detail not added.' in footer.notice.text()
    assert 'Reason: Synthetic source setup is unavailable' in footer.details.toPlainText()
    capture_ui(editor,'preparation-refusal-summary')
    QTest.mouseClick(footer.details_button,Qt.LeftButton);qt_test_scope.settle()
    assert footer.details.isVisible()
    assert 'choose Review Details again' in footer.details.toPlainText()
    capture_ui(editor,'preparation-refusal-details')
    assert editor.close()
