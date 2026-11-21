"""Fresh native observation follows consequential dialogs, before scoped staging."""
from copy import deepcopy
import threading

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox

from tests.test_editor_refinement_observation import coordinated, wait, click_review, choose_detail
from tests.test_relation_native_editor_ui import native_editor, capture_ui
from qt_app.tag_identity_review import RetiredImageTagDialog
from suite_core.tests.test_encyclopedia_editing_ui import modal_driver


@pytest.mark.parametrize('outcome',['success','cancel','stale'])
def test_final_observation_after_visible_conflict_choice(coordinated,qt_test_scope,monkeypatch,outcome):
    import qt_app.refinement_observation as module
    from qt_app.components import window_status_footer
    open_editor,image,profile,jobs=coordinated;editor=open_editor()
    sidecar=editor.record.sidecar_path.read_bytes();pixels=image.read_bytes()
    identities=deepcopy(editor._working_tag_identities);approved=deepcopy(editor._approved_conflict_states)
    entered=threading.Event();release=threading.Event();decision=threading.Event();calls=[]
    original=module.observe_native_request
    def observe(request,**kwargs):
        calls.append(1)
        if len(calls)==2:
            assert decision.is_set(),'Final observation preceded consequential choice'
            entered.set();assert release.wait(5)
        return original(request,**kwargs)
    monkeypatch.setattr(module,'observe_native_request',observe)
    monkeypatch.setattr(editor.automation_engine,'conflict_warnings',lambda *a,**k:['Synthetic advisory conflict'])
    def conflict(dialog):
        assert dialog.windowTitle()=='Review SDXL Tag conflict'
        assert len(calls)==1
        decision.set()
        if outcome=='stale':
            path=profile[0].path.parent/'consumer_policies.json';path.write_bytes(path.read_bytes()+b' ')
        button=next(b for b in dialog.buttons() if b.text()=='Add Both (Keep Conflict)')
        QTest.mouseClick(button,Qt.LeftButton)
    choice_timer,choice_errors=modal_driver(qt_test_scope,RetiredImageTagDialog,lambda d:choose_detail(d,qt_test_scope))
    conflict_timer,conflict_errors=modal_driver(qt_test_scope,QMessageBox,conflict)
    heartbeat=[];timer=QTimer(editor);timer.setInterval(10);timer.timeout.connect(lambda:heartbeat.append(1));timer.start()
    persisted=[]
    def preferences(_publication):
        assert editor._pending_scoped_tag_additions
        assert editor._tag_history[-1][0]=='add_related_batch'
        persisted.append(True)
    from qt_app.refinement_preferences import EditorTagPreferencePublication
    monkeypatch.setattr(EditorTagPreferencePublication,'start',preferences)
    try:
        click_review(editor,qt_test_scope);wait(qt_test_scope,entered.is_set)
        assert not choice_errors and not conflict_errors,(choice_errors,conflict_errors)
        flow=editor._refinement_observation
        assert flow.busy and not editor._pending_scoped_tag_additions
        assert editor._approved_conflict_states==approved and editor._working_tag_identities==identities
        QTest.qWait(1100)
        assert len(heartbeat)>5 and 'Elapsed 1s' in flow._progress.bar.format()
        assert 'Rechecking reviewed detail' in flow._progress.phase.text()
        capture_ui(editor,'post-decision-wait-'+outcome)
        if outcome=='cancel':QTest.mouseClick(flow._progress.stop,Qt.LeftButton)
        release.set();wait(qt_test_scope,lambda:not flow.busy)
        assert editor.record.sidecar_path.read_bytes()==sidecar and image.read_bytes()==pixels
        if outcome=='success':
            assert editor._pending_scoped_tag_additions and editor.undo_tag_button.isEnabled()
            assert editor._approved_conflict_states!=approved and persisted==[True]
            capture_ui(editor,'post-decision-pending')
            QTest.mouseClick(editor.undo_tag_button,Qt.LeftButton);qt_test_scope.settle()
        else:
            assert not editor._pending_scoped_tag_additions and not persisted
            assert editor._approved_conflict_states==approved and editor._working_tag_identities==identities
            assert window_status_footer(editor).notice.isVisible()
            capture_ui(editor,'post-decision-refusal-'+outcome)
        assert editor.close()
    finally:
        release.set();timer.stop();choice_timer.stop();conflict_timer.stop()


def test_deferred_preparation_cannot_create_global_identity(coordinated,qt_test_scope,monkeypatch):
    open_editor,image,profile,jobs=coordinated;editor=open_editor();ready=[]
    before=profile[0].path.read_bytes();sidecar=editor.record.sidecar_path.read_bytes()
    def forbidden(*a,**k):raise AssertionError('Deferred native detail attempted identity creation')
    monkeypatch.setattr(editor._identity_service,'commit',forbidden)
    assert editor._prepare_tag_additions(('unseen synthetic reusable identity',),scoped=True,
                                          defer_existing=ready.append)==()
    assert not ready and profile[0].path.read_bytes()==before and editor.record.sidecar_path.read_bytes()==sidecar
    assert not editor.has_unsaved_changes();assert editor.close()


def test_failed_final_observation_requires_explicit_retry(coordinated,qt_test_scope,monkeypatch):
    import qt_app.refinement_observation as module
    from qt_app.components import window_status_footer
    open_editor,image,profile,jobs=coordinated;editor=open_editor();before=editor.record.sidecar_path.read_bytes()
    original=module.observe_native_request;calls=[]
    def fail_once(request,**kwargs):
        calls.append(1)
        if len(calls)==2:raise ValueError('Synthetic final observation failed')
        return original(request,**kwargs)
    monkeypatch.setattr(module,'observe_native_request',fail_once)
    timer,errors=modal_driver(qt_test_scope,RetiredImageTagDialog,lambda d:choose_detail(d,qt_test_scope))
    try:
        click_review(editor,qt_test_scope)
        wait(qt_test_scope,lambda:len(calls)==2 and not editor._refinement_observation.busy)
        assert not errors and not editor._pending_scoped_tag_additions
        assert editor.record.sidecar_path.read_bytes()==before
        assert 'Synthetic final observation failed' in window_status_footer(editor).details.toPlainText()
        footer=window_status_footer(editor)
        assert 'Detail not added.' in footer.notice.text()
        assert 'Your existing draft is unchanged.' in footer.details.toPlainText()
        assert 'preserve your unsaved edits before reopening' in footer.details.toPlainText()
        assert 'choose Review Details again' in footer.details.toPlainText()
        capture_ui(editor,'failed-read-recovery-guidance')
        assert footer.details_button.isVisible()
        QTest.mouseClick(footer.details_button,Qt.LeftButton);qt_test_scope.settle()
        assert footer.details.isVisible()
        capture_ui(editor,'failed-read-recovery-details')
        QTest.qWait(50);assert len(calls)==2
        click_review(editor,qt_test_scope);wait(qt_test_scope,lambda:editor.undo_tag_button.isEnabled())
        assert len(calls)==4 and editor.record.sidecar_path.read_bytes()==before
        QTest.mouseClick(editor.undo_tag_button,Qt.LeftButton);qt_test_scope.settle();assert editor.close()
    finally:timer.stop()


def test_cancelled_review_preserves_existing_pending_draft_and_undo(coordinated,qt_test_scope,monkeypatch):
    import qt_app.refinement_observation as module
    open_editor,image,profile,jobs=coordinated;editor=open_editor()
    before=editor.record.sidecar_path.read_bytes()
    timer,errors=modal_driver(qt_test_scope,RetiredImageTagDialog,lambda d:choose_detail(d,qt_test_scope))
    try:
        click_review(editor,qt_test_scope);wait(qt_test_scope,lambda:editor.undo_tag_button.isEnabled())
        assert not errors
    finally:timer.stop()
    pending=deepcopy(editor._pending_scoped_tag_additions)
    entered=threading.Event();release=threading.Event();original=module.observe_native_request
    def delayed(request,**kwargs):
        entered.set();assert release.wait(5);return original(request,**kwargs)
    monkeypatch.setattr(module,'observe_native_request',delayed)
    try:
        click_review(editor,qt_test_scope);wait(qt_test_scope,entered.is_set)
        assert not editor.undo_tag_button.isEnabled()
        QTest.mouseClick(editor._refinement_observation._progress.stop,Qt.LeftButton)
        release.set();wait(qt_test_scope,lambda:not editor._refinement_observation.busy)
        assert editor._pending_scoped_tag_additions==pending and editor.undo_tag_button.isEnabled()
        assert editor.record.sidecar_path.read_bytes()==before
        QTest.mouseClick(editor.undo_tag_button,Qt.LeftButton);qt_test_scope.settle();assert editor.close()
    finally:release.set()


def test_failed_later_read_preserves_existing_scoped_draft_and_undo(coordinated,qt_test_scope,monkeypatch):
    import qt_app.refinement_observation as module
    from qt_app.components import window_status_footer
    open_editor,image,profile,jobs=coordinated;editor=open_editor()
    sidecar=editor.record.sidecar_path.read_bytes();pixels=image.read_bytes()
    original_annotation=deepcopy(editor._related_annotation_state())
    timer,errors=modal_driver(qt_test_scope,RetiredImageTagDialog,lambda d:choose_detail(d,qt_test_scope))
    try:
        click_review(editor,qt_test_scope)
        wait(qt_test_scope,lambda:editor.undo_tag_button.isEnabled() and not editor._refinement_observation.busy)
        wait(qt_test_scope,lambda:not editor._refinement_observation._preferences.busy)
        assert not errors,errors
    finally:timer.stop()
    pending=deepcopy(editor._pending_scoped_tag_additions)
    annotation=deepcopy(editor._related_annotation_state())
    identities=deepcopy(editor._working_tag_identities)
    history=deepcopy(editor._tag_history)
    calls=[]
    def failed_read(*args,**kwargs):
        calls.append(1)
        raise ValueError('Synthetic later read failed with a pending correction')
    monkeypatch.setattr(module,'observe_native_request',failed_read)
    click_review(editor,qt_test_scope)
    wait(qt_test_scope,lambda:bool(calls) and not editor._refinement_observation.busy)
    QTest.qWait(75);assert calls==[1]
    assert editor._pending_scoped_tag_additions==pending
    assert editor._related_annotation_state()==annotation
    assert editor._working_tag_identities==identities and editor._tag_history==history
    assert editor.undo_tag_button.isEnabled() and editor.has_unsaved_changes()
    assert editor.record.sidecar_path.read_bytes()==sidecar and image.read_bytes()==pixels
    footer=window_status_footer(editor)
    assert 'Your existing draft is unchanged.' in footer.details.toPlainText()
    QTest.mouseClick(footer.details_button,Qt.LeftButton);qt_test_scope.settle()
    capture_ui(editor,'failed-read-existing-draft')
    QTest.mouseClick(editor.undo_tag_button,Qt.LeftButton);qt_test_scope.settle()
    assert not editor._pending_scoped_tag_additions and not editor.has_unsaved_changes()
    restored=editor._related_annotation_state()
    facts_only=deepcopy(restored);facts_only.tag_identities=deepcopy(original_annotation.tag_identities)
    assert facts_only==original_annotation
    assert editor.record.sidecar_path.read_bytes()==sidecar and image.read_bytes()==pixels
    capture_ui(editor,'failed-read-existing-draft-undone')
    assert editor.close()
    if restored!=original_annotation:
        # QK baseline/Save discriminator: Undo may retain the resolved-ID cache;
        # original ImageRecord save prunes bindings for facts no longer confirmed.
        assert restored.tag_identities=={**original_annotation.tag_identities,'white boots':'compound'}


@pytest.mark.parametrize('later_failure',[False,True])
def test_undo_identity_binding_baseline_and_later_save(coordinated,qt_test_scope,monkeypatch,later_failure):
    from core import ImageRecord
    import qt_app.refinement_observation as module
    open_editor,image,profile,jobs=coordinated;editor=open_editor()
    original=deepcopy(editor._related_annotation_state())
    sidecar=editor.record.sidecar_path.read_bytes();pixels=image.read_bytes()
    timer,errors=modal_driver(qt_test_scope,RetiredImageTagDialog,lambda d:choose_detail(d,qt_test_scope))
    try:
        click_review(editor,qt_test_scope)
        wait(qt_test_scope,lambda:editor.undo_tag_button.isEnabled() and not editor._refinement_observation.busy)
        wait(qt_test_scope,lambda:not editor._refinement_observation._preferences.busy)
        assert not errors,errors
    finally:timer.stop()
    if later_failure:
        calls=[]
        def fail(*args,**kwargs):
            calls.append(1);raise ValueError('Synthetic comparison read failure')
        monkeypatch.setattr(module,'observe_native_request',fail)
        click_review(editor,qt_test_scope)
        wait(qt_test_scope,lambda:bool(calls) and not editor._refinement_observation.busy)
        QTest.qWait(75);assert calls==[1]
    QTest.mouseClick(editor.undo_tag_button,Qt.LeftButton);qt_test_scope.settle()
    working=editor._related_annotation_state()
    assert working.tag_identities=={**original.tag_identities,'white boots':'compound'}
    working.tag_identities=deepcopy(original.tag_identities)
    assert working==original and not editor.has_unsaved_changes()
    assert editor.record.sidecar_path.read_bytes()==sidecar and image.read_bytes()==pixels
    route='failed' if later_failure else 'baseline'
    capture_ui(editor,'identity-undo-clean-'+route)
    index=editor.tabs.indexOf(editor.description_tab)
    QTest.mouseClick(editor.tabs.tabBar(),Qt.LeftButton,pos=editor.tabs.tabBar().tabRect(index).center())
    QTest.mouseClick(editor.prose.viewport(),Qt.LeftButton)
    QTest.keyClicks(editor.prose,'Synthetic follow-up description')
    assert editor.has_unsaved_changes() and editor.save_button.isEnabled()
    QTest.mouseClick(editor.save_button,Qt.LeftButton);qt_test_scope.settle()
    assert editor.persisted_changes and not editor.isVisible()
    saved=ImageRecord(image)
    assert saved.annotation.tag_identities==original.tag_identities
    assert saved.annotation.objects==original.objects and saved.annotation.source==original.source
    assert saved.annotation.plain_language==['Synthetic follow-up description']
    assert image.read_bytes()==pixels
    reopened=open_editor()
    assert not reopened.has_unsaved_changes()
    assert reopened.record.annotation.tag_identities==original.tag_identities
    index=reopened.tabs.indexOf(reopened.description_tab)
    QTest.mouseClick(reopened.tabs.tabBar(),Qt.LeftButton,pos=reopened.tabs.tabBar().tabRect(index).center())
    assert reopened.prose.toPlainText()=='Synthetic follow-up description'
    capture_ui(reopened,'identity-saved-reopened-'+route)
    assert reopened.close()
