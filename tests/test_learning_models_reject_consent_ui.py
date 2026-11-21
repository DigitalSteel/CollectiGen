"""Close-attempt consent over genuine synthetic model-note drafts/callbacks."""
from copy import deepcopy
from types import MethodType, SimpleNamespace

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QTimer, Qt
from PySide6.QtGui import QFont, QFontDatabase, QGuiApplication
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QLineEdit, QMessageBox, QPlainTextEdit
from shiboken6 import isValid

from qt_app.model_workspace_dialog import ModelWorkspaceDialog
from test_learning_models_return_ui import returning, select
from test_learning_focused_help_ui import capture

GATES = ['artwork', 'import_plan', 'usage', 'swarm_onboarding', 'swarm_import',
         'companion', 'cache', 'relocation', 'copy']


@pytest.fixture
def source_app(monkeypatch):
    # Opt in only this explicit visual run after conftest's headless default,
    # before either scope or legacy memory fixture creates QApplication.
    import os
    from PySide6.QtWidgets import QApplication
    if os.environ.get('LRN_FOCUS_CAPTURE_DIR'):
        monkeypatch.setenv('QT_QPA_PLATFORM', 'windows')
    return QApplication.instance() or QApplication([])


@pytest.fixture
def consent(source_app, qt_test_scope, returning, monkeypatch):
    p = returning.make(); select(p)
    p._confirm_note_close = MethodType(ModelWorkspaceDialog._confirm_note_close, p)
    p._note_drafts = {'id': ('tag A', 'Synthetic pending note', 'revision')}
    state = SimpleNamespace(p=p, prompts=[], answers=[], on_prompt=None, finished=[], browser=[])
    p.browser = SimpleNamespace(close_artwork=lambda: state.browser.append(True))
    p.finished.connect(state.finished.append)
    def question(*args):
        state.prompts.append(deepcopy(p._note_drafts))
        action, state.on_prompt = state.on_prompt, None
        if action: action()
        return state.answers.pop(0) if state.answers else QMessageBox.Yes
    monkeypatch.setattr(QMessageBox, 'question', question)
    yield state
    if isValid(p):
        p._note_identity = ''; p._note_drafts.clear()
        p._confirm_note_close = lambda: True
        p._close_known_folder_review = lambda: True
        for name in GATES: setattr(p, '_request_' + name + '_close', lambda cb: True)
        p._task = None
        p.reject()


def deferred(p, gate='usage'):
    state = SimpleNamespace(pending=True, callbacks=[])
    def request(cb):
        if state.pending:
            state.callbacks.append(cb); return False
        return True
    setattr(p, '_request_' + gate + '_close', request)
    return state


def assert_ambient_clear(p):
    assert not p._allow_note_close and p._note_close_scope is None


@pytest.mark.parametrize('gate', GATES)
def test_refused_gate_never_leaves_ambient_discard_permission(consent, gate):
    p = consent.p
    setattr(p, '_request_' + gate + '_close', lambda cb: False)
    p.reject()
    assert p.isVisible() and len(consent.prompts) == 1 and not consent.finished
    assert_ambient_clear(p)
    p.reject()  # Fresh intent requires its own approval even for unchanged notes.
    assert p.isVisible() and len(consent.prompts) == 2
    assert_ambient_clear(p)


@pytest.mark.parametrize('gate', GATES)
def test_unchanged_original_deferred_close_resumes_once_without_reprompt(consent, gate):
    p = consent.p; child = deferred(p, gate); p.reject()
    assert_ambient_clear(p)
    child.pending = False; child.callbacks[0]()
    assert not p.isVisible() and consent.finished == [QDialog.Rejected]
    assert len(consent.prompts) == 1 and len(consent.browser) == 1
    child.callbacks[0]()
    assert consent.finished == [QDialog.Rejected] and len(consent.prompts) == 1
    assert p._rejected_close_attempt is None
    assert_ambient_clear(p)


@pytest.mark.parametrize('change', ['text', 'tags', 'token', 'add', 'remove', 'editor'])
def test_changed_deferred_note_scope_requires_new_consent_and_no_retains_values(consent, change):
    p = consent.p
    p._note_drafts['other'] = ('other tags', 'Other pending note', 'revision')
    child = deferred(p); p.reject()
    if change == 'text': p._note_drafts['id'] = ('tag A', 'Later note', 'revision')
    elif change == 'tags': p._note_drafts['id'] = ('new tag', 'Synthetic pending note', 'revision')
    elif change == 'token': p._note_drafts['id'] = ('tag A', 'Synthetic pending note', 'new token')
    elif change == 'add': p._note_drafts['new'] = ('new', 'New pending note', 'revision')
    elif change == 'remove': p._note_drafts.pop('other')
    else:
        p.tags = QLineEdit('editor tag', p); p.notes = QPlainTextEdit('Editor pending note', p)
        p._note_identity = 'id'; p._note_baseline = ('', ''); p._note_token = 'revision'
        p._stash_notes = MethodType(ModelWorkspaceDialog._stash_notes, p)
    consent.answers = [QMessageBox.No]
    child.pending = False; child.callbacks[0]()
    expected = deepcopy(p._note_drafts)
    assert p.isVisible() and len(consent.prompts) == 2 and not consent.finished
    assert p._rejected_close_attempt is None and p._note_drafts == expected
    if change == 'editor': assert expected['id'] == ('editor tag', 'Editor pending note', 'revision')
    child.callbacks[0]()
    assert len(consent.prompts) == 2 and p._note_drafts == expected
    assert_ambient_clear(p)


def test_changed_deferred_notes_can_close_after_explicit_new_yes(consent):
    p = consent.p; child = deferred(p); p.reject()
    p._note_drafts['id'] = ('tag A', 'Later note', 'revision')
    child.pending = False; child.callbacks[0]()
    assert len(consent.prompts) == 2 and consent.finished == [QDialog.Rejected]
    assert not p.isVisible(); assert_ambient_clear(p)


@pytest.mark.parametrize('intent', ['fresh_close', 'accept_busy', 'accept_unready', 'accept_reading', 'accepted_return'])
def test_new_intent_invalidates_old_close_callback_even_on_early_hold(consent, intent):
    p = consent.p; child = deferred(p); p.reject(); old = child.callbacks[0]
    if intent == 'fresh_close': p.reject()
    elif intent == 'accept_busy': p._task = SimpleNamespace(job_id='memory'); p.accept(); p._task = None
    elif intent == 'accept_unready': p._companion_handoff = object(); p._ready_companion_choice = None; p.accept()
    elif intent == 'accept_reading': p._settle_reading = lambda: False; p.accept(); p._settle_reading = lambda: True
    else:
        child.pending = False; p._return_selected_to_selector()
    before = (len(consent.prompts), list(consent.finished), p._rejected_close_attempt)
    old()
    assert (len(consent.prompts), consent.finished, p._rejected_close_attempt) == before
    if intent == 'accepted_return': assert p.selected_for_selector_id == 'id' and consent.finished == [QDialog.Accepted]
    else: assert p.isVisible() and not consent.finished
    assert_ambient_clear(p)


def test_previous_gate_ticket_cannot_advance_later_pending_gate(consent):
    p = consent.p; first = deferred(p, 'artwork'); second = deferred(p, 'usage'); p.reject()
    first.pending = False; first.callbacks[0]()
    assert len(second.callbacks) == 1 and p.isVisible()
    current = p._rejected_close_attempt
    first.callbacks[0](); first.callbacks[0]()
    assert p._rejected_close_attempt is current and len(second.callbacks) == 1
    second.pending = False; second.callbacks[0]()
    assert consent.finished == [QDialog.Rejected] and len(consent.prompts) == 1


@pytest.mark.parametrize('result', [False, True])
def test_synchronous_continuation_cannot_double_finish_outer_pass(consent, result):
    p = consent.p; state = [True]
    def request(cb):
        if state[0]:
            state[0] = False; cb(); return result
        return True
    p._request_companion_close = request
    p.reject()
    assert consent.finished == [QDialog.Rejected] and len(consent.prompts) == 1
    assert len(consent.browser) == 1; assert_ambient_clear(p)


def test_synchronous_resume_does_not_erase_newer_pending_ticket(consent):
    p = consent.p; first = [True]; second = deferred(p, 'usage')
    def request(cb):
        if first[0]: first[0] = False; cb(); return False
        return True
    p._request_artwork_close = request; p.reject()
    assert p.isVisible() and len(second.callbacks) == 1
    second.pending = False; second.callbacks[0]()
    assert consent.finished == [QDialog.Rejected] and len(consent.prompts) == 1


@pytest.mark.parametrize('phase', ['prompt', 'gate', 'browser'])
def test_notes_changed_inside_synchronous_processing_are_not_discarded(consent, phase):
    p = consent.p
    def edit(): p._note_drafts['id'] = ('tag A', 'Nested edit', 'revision')
    if phase == 'prompt': consent.on_prompt = edit
    elif phase == 'gate': p._request_cache_close = lambda cb: edit() or True
    else: p.browser.close_artwork = edit
    p.reject()
    assert p.isVisible() and not consent.finished and 'Nested edit' in p._note_drafts['id']
    assert 'notes changed' in p.status.text()
    assert p._rejected_close_attempt is None; assert_ambient_clear(p)


def test_new_reject_inside_prompt_supersedes_old_answer(consent):
    p = consent.p; child = deferred(p)
    consent.on_prompt = p.reject
    p.reject()
    assert p.isVisible() and len(consent.prompts) == 2 and len(child.callbacks) == 1
    child.pending = False; child.callbacks[0]()
    assert consent.finished == [QDialog.Rejected] and len(consent.prompts) == 2


def test_exception_does_not_leave_permission_or_invalidate_replacement_attempt(consent):
    p = consent.p; first = [True]; callbacks = []
    def request(cb):
        if first[0]:
            first[0] = False; p.reject(); raise RuntimeError('Synthetic child close failed')
        callbacks.append(cb); return False
    p._request_artwork_close = request
    with pytest.raises(RuntimeError, match='Synthetic child'): p.reject()
    current = p._rejected_close_attempt
    assert current is not None and p.isVisible(); assert_ambient_clear(p)
    p._request_artwork_close = lambda cb: True; callbacks[0]()
    assert consent.finished == [QDialog.Rejected] and len(consent.prompts) == 2


def test_known_folder_refusal_and_close_reopen_retire_old_attempt(consent):
    p = consent.p; child = deferred(p); p.reject()
    child.pending = False; p._close_known_folder_review = lambda: False; child.callbacks[0]()
    assert p.isVisible() and p._rejected_close_attempt is None; assert_ambient_clear(p)
    p._close_known_folder_review = lambda: True; p.reject()
    assert not p.isVisible() and len(consent.prompts) == 2
    p.show(); QCoreApplication.processEvents(); before = list(consent.finished)
    child.callbacks[0]()
    assert p.isVisible() and consent.finished == before and len(consent.prompts) == 2


def test_deleted_parent_rejects_retained_callback(consent):
    p = consent.p; child = deferred(p); p.reject()
    p.deleteLater(); QCoreApplication.sendPostedEvents(p, QEvent.DeferredDelete)
    assert not isValid(p)
    child.callbacks[0]()  # No C++ access, prompt or second completion.
    assert len(consent.prompts) == 1


def test_committed_base_worker_shutdown_is_not_restarted_by_child_callback(consent):
    p = consent.p; child = deferred(p); p.reject(); child.pending = False
    cancelled = []; p.jobs = SimpleNamespace(cancel=cancelled.append)
    task = SimpleNamespace(job_id='own-memory-worker'); p._task = task
    child.callbacks[0]()
    assert p._closing and p.isVisible() and cancelled == ['own-memory-worker']
    assert p._rejected_close_attempt is None; assert_ambient_clear(p)
    child.callbacks[0](); p.close()
    assert cancelled == ['own-memory-worker'] and len(consent.prompts) == 1
    p._finish(task, lambda result: pytest.fail('UI followup during shutdown'), object())
    assert not p.isVisible() and consent.finished == [QDialog.Rejected]


@pytest.mark.parametrize('theme', ['dark', 'light'])
def test_visible_confirmation_and_stale_note_status(source_app, qt_test_scope, consent, monkeypatch, theme):
    from qt_app.theme import apply_theme
    assert QGuiApplication.platformName() == 'windows'
    font = QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf'); assert font >= 0
    qt_test_scope.app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10)); apply_theme(qt_test_scope.app, theme, False)
    p = consent.p; group = theme + '-consent'
    capture_errors = []
    def question(parent, title, text, buttons, default):
        box = QMessageBox(QMessageBox.Question, title, text, buttons, parent); box.setDefaultButton(default)
        def decide():
            try:
                capture(box, group, '01_discard_decision')
                p._note_drafts['id'] = ('tag A', 'Visible nested synthetic edit', 'revision')
                QTest.mouseClick(box.button(QMessageBox.Yes), Qt.LeftButton)
            except Exception as exc:
                capture_errors.append(exc)
                box.done(QMessageBox.No)
        QTimer.singleShot(50, decide)
        return box.exec()
    monkeypatch.setattr(QMessageBox, 'question', question)
    try:
        p.reject()
        assert not capture_errors, capture_errors
        assert p.isVisible() and not consent.finished and 'notes changed' in p.status.text()
        capture(p, group, '02_stale_answer_held')
        from qt_app.components import window_status_footer
        footer = window_status_footer(p)
        assert footer.context_summary.isVisible() and 'notes changed' in footer.context_summary.completeText()
        QTest.mouseClick(footer.details_button, Qt.LeftButton)
        qt_test_scope.settle()
        assert p.status.isVisible(), 'More Status must expose the complete refusal and next action'
        capture(p, group, '03_full_refusal')
        assert p._note_drafts['id'][1] == 'Visible nested synthetic edit'
        assert_ambient_clear(p)
    finally:
        assert QFontDatabase.removeApplicationFont(font)
