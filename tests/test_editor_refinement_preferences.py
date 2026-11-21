"""Source editor preference publication with physical custody, synthetic settings."""
import threading

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest

from core.settings import AppSettings
from core.tag_preference_publication import TagPreferenceFailure
from tests.test_editor_refinement_observation import coordinated, wait, click_review, choose_detail
from tests.test_relation_native_editor_ui import native_editor, capture_ui
from qt_app.tag_identity_review import RetiredImageTagDialog
from suite_core.tests.test_encyclopedia_editing_ui import modal_driver


def configure(coordinated, tmp_path, monkeypatch):
    import qt_app.refinement_preferences as module
    open_editor, image, profile, jobs = coordinated
    path = tmp_path/'explicit-settings.json'; settings = AppSettings(); settings.save(path)
    editor = open_editor(); editor.settings = settings
    monkeypatch.setattr(module, 'DEFAULT_SETTINGS_PATH', path)
    return editor, image, path, jobs


def stage(editor, scope):
    timer, errors = modal_driver(scope, RetiredImageTagDialog, lambda d:choose_detail(d,scope))
    try:
        click_review(editor,scope)
        wait(scope,lambda:bool(editor._pending_scoped_tag_additions))
        assert not errors, errors
    finally:timer.stop()


@pytest.mark.parametrize('action', ['finish','close','window_close','global_cancel','local_changed'])
def test_delayed_native_preferences_heartbeat_result_and_close_custody(
        coordinated, qt_test_scope, monkeypatch, tmp_path, action):
    import qt_app.refinement_preferences as module
    from qt_app.components import window_status_footer
    editor, image, path, jobs = configure(coordinated,tmp_path,monkeypatch)
    before = editor.record.sidecar_path.read_bytes(); pixels = image.read_bytes()
    original_close_hint=editor.cancel_button.toolTip()
    entered = threading.Event(); release = threading.Event(); original = module.publish_tag_preferences
    owner = threading.get_ident(); threads = []
    def delayed(*args, **kwargs):
        threads.append(threading.get_ident()); entered.set(); assert release.wait(5)
        return original(*args, **kwargs)
    monkeypatch.setattr(module, 'publish_tag_preferences', delayed)
    beats=[]; ticker=QTimer(editor); ticker.setInterval(10); ticker.timeout.connect(lambda:beats.append(1)); ticker.start()
    try:
        stage(editor,qt_test_scope); wait(qt_test_scope,entered.is_set)
        publication=editor._refinement_observation._preferences
        assert publication.busy and not publication._scope.physically_drained()
        assert not editor.save_button.isEnabled() and not editor.undo_tag_button.isEnabled()
        QTest.qWait(1100)
        assert len(beats)>5 and 'Elapsed 1s' in publication._progress.bar.format()
        assert 'Saving recent Tags' in publication._progress.phase.text()
        assert 'the write is not interrupted' in editor.cancel_button.toolTip()
        capture_ui(editor,'preferences-wait-'+action)
        if action in {'close','window_close'}:
            # Synthetic discard confirmation isolates drain custody; not user acceptance.
            monkeypatch.setattr(editor,'_confirm_discard',lambda:True)
            if action=='close': QTest.mouseClick(editor.cancel_button,Qt.LeftButton)
            else: assert not editor.close()
            assert publication.busy and editor.isVisible()
        if action=='global_cancel': jobs.cancel(publication._task.job_id)
        if action=='local_changed': editor.settings.recent_sdxl_tags=['new local choice']
        release.set(); wait(qt_test_scope,lambda:not publication.busy)
        assert threads and all(t!=owner for t in threads)
        assert publication._scope.physically_drained()
        if action=='global_cancel':
            # A late cancelled signal from the prior task cannot poison the next intent.
            old_terminal=publication._terminal; entered.clear(); release.clear()
            assert publication.start();wait(qt_test_scope,entered.is_set)
            publication._stopped(old_terminal)
            assert not publication._terminal
            release.set();wait(qt_test_scope,lambda:not publication.busy)
        assert editor.cancel_button.toolTip()==original_close_hint
        assert AppSettings.load(path).recent_sdxl_tags==editor._recent_tags
        if action=='local_changed':
            assert editor.settings.recent_sdxl_tags==['new local choice']
            assert 'Local preferences changed' in window_status_footer(editor).details.toPlainText()
        else:assert 'white boots' in editor.settings.recent_sdxl_tags
        assert editor.record.sidecar_path.read_bytes()==before and image.read_bytes()==pixels
        if action in {'close','window_close'}:assert not editor.isVisible()
        else:
            title = 'Recent Tags Need Review' if action=='local_changed' else 'Recent Tags Saved'
            assert title in window_status_footer(editor).details.toPlainText()
            assert editor.undo_tag_button.isEnabled();capture_ui(editor,'preferences-saved-'+action)
            QTest.mouseClick(editor.undo_tag_button,Qt.LeftButton);qt_test_scope.settle()
            assert not editor._pending_scoped_tag_additions and editor.close()
    finally:release.set();ticker.stop()


@pytest.mark.parametrize('undo_before_retry',[False,True])
def test_failure_keeps_image_draft_and_only_explicit_visible_retry_writes(
        coordinated, qt_test_scope, monkeypatch, tmp_path, undo_before_retry):
    import qt_app.refinement_preferences as module
    from qt_app.components import window_status_footer
    editor, image, path, jobs = configure(coordinated,tmp_path,monkeypatch)
    before = editor.record.sidecar_path.read_bytes(); settings_before = path.read_bytes()
    original=module.publish_tag_preferences; calls=[]
    def fail_once(*args,**kwargs):
        calls.append(1)
        if len(calls)==1:raise TagPreferenceFailure('Synthetic unchanged-file failure.',retryable=True)
        return original(*args,**kwargs)
    monkeypatch.setattr(module,'publish_tag_preferences',fail_once)
    stage(editor,qt_test_scope); publication=editor._refinement_observation._preferences
    wait(qt_test_scope,lambda:not publication.busy)
    assert calls==[1] and path.read_bytes()==settings_before
    assert editor._pending_scoped_tag_additions and publication.retry.isVisible()
    assert 'Recent Tags Not Saved' in window_status_footer(editor).details.toPlainText()
    capture_ui(editor,'preferences-failed')
    QTest.qWait(80); assert calls==[1]
    if undo_before_retry:
        QTest.mouseClick(editor.undo_tag_button,Qt.LeftButton);qt_test_scope.settle()
    QTest.mouseClick(publication.retry,Qt.LeftButton)
    wait(qt_test_scope,lambda:not publication.busy)
    assert len(calls)==2 and AppSettings.load(path).recent_sdxl_tags==editor._recent_tags
    assert not publication.retry.isVisible() and editor.record.sidecar_path.read_bytes()==before
    if undo_before_retry:
        assert 'No image changes are pending' in window_status_footer(editor).details.toPlainText()
    capture_ui(editor,'preferences-retried')
    if not undo_before_retry:
        QTest.mouseClick(editor.undo_tag_button,Qt.LeftButton);qt_test_scope.settle()
    assert editor.close()


def test_unresolved_settings_recovery_does_not_start_publication(coordinated, qt_test_scope, monkeypatch, tmp_path):
    import qt_app.refinement_preferences as module
    from qt_app.components import window_status_footer
    editor, image, path, jobs = configure(coordinated,tmp_path,monkeypatch)
    # Use the native loader's invalid-settings recovery state; no invalid live profile.
    broken=tmp_path/'broken.json';broken.write_text('{',encoding='utf-8')
    editor.settings=AppSettings.load(broken)
    assert editor.settings.load_report.requires_decision
    before=path.read_bytes()
    def forbidden(*a,**k):raise AssertionError('Recovery hold dispatched preference write')
    monkeypatch.setattr(module,'publish_tag_preferences',forbidden)
    stage(editor,qt_test_scope)
    publication=editor._refinement_observation._preferences
    assert not publication.busy and path.read_bytes()==before
    assert 'Resolve application settings recovery' in window_status_footer(editor).details.toPlainText()
    QTest.mouseClick(editor.undo_tag_button,Qt.LeftButton);qt_test_scope.settle()
    assert editor.close()


def test_unknown_publication_outcome_requires_review_not_retry(coordinated, qt_test_scope, monkeypatch, tmp_path):
    import qt_app.refinement_preferences as module
    from qt_app.components import window_status_footer
    editor, image, path, jobs = configure(coordinated,tmp_path,monkeypatch)
    before=editor.record.sidecar_path.read_bytes(); calls=[]
    def unknown(*a,**k):
        calls.append(1);raise TagPreferenceFailure('Synthetic unverified target.',retryable=False)
    monkeypatch.setattr(module,'publish_tag_preferences',unknown)
    stage(editor,qt_test_scope); publication=editor._refinement_observation._preferences
    wait(qt_test_scope,lambda:not publication.busy)
    text=window_status_footer(editor).details.toPlainText()
    assert 'Recent Tags Need Review' in text and 'not confirmed saved' in text
    assert not publication.retry.isVisible() and calls==[1]
    assert editor._pending_scoped_tag_additions and editor.record.sidecar_path.read_bytes()==before
    capture_ui(editor,'preferences-unknown-hold')
    QTest.mouseClick(editor.undo_tag_button,Qt.LeftButton);qt_test_scope.settle()
    assert editor.close()
