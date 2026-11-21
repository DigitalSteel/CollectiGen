"""Saved history intents and exact local guide; no original index/worker I/O."""
from pathlib import Path
from types import SimpleNamespace as NS
import hashlib,json

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox

from test_learning_training_history_returns_ui import history,Index,loaded,work,terminal,settle
from test_learning_training_history_completion_ui import owner,reader
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_setup_export_review_ui import read,scroll
from test_learning_guided_review_completion_ui import guided_source_font


def prepare(o,route):
    loaded(o)
    if route=='previous':o.d._offset=100
    if route=='next':o.d._next_offset=100
    if route=='recover':o.d._needs_recovery=True
    if route=='retry':
        o.d.set_retained_index_status('Synthetic retained pointers need saving',retry=True)
        o.retries=[];o.d.retryRetainedRequested.connect(lambda:o.retries.append(True))
    o.d._update_actions()


def choose(o,route):
    {'refresh':o.d.refresh_button,'previous':o.d.previous_button,'next':o.d.next_button,
        'open':o.d.open_button,'forget':o.d.forget_button,'recover':o.d.recover_button,
        'retry':o.d.retry_retained_button}[route].click()


@pytest.mark.parametrize('route',['refresh','previous','next','open','forget','recover','retry'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_reading_precedes_every_user_intent_and_never_replays(owner,route,marker):
    o=owner;prepare(o,route);r=reader(o,marker);tasks=len(o.tasks);calls=list(o.index.calls)
    choose(o,route)
    assert len(o.tasks)==tasks and o.index.calls==calls and not o.opened
    if route=='retry':assert not o.retries
    r.refuse=False;r.close();o.scope.settle(2)
    assert len(o.tasks)==tasks and o.index.calls==calls and not o.opened
    choose(o,route)
    if route=='open':assert len(o.opened)==1
    elif route=='retry':assert o.retries==[True]
    else:assert len(o.tasks)==tasks+1


@pytest.mark.parametrize('change',['index','jobs','revision','selection','retained'])
@pytest.mark.parametrize('outcome',['true','false','raise'])
def test_source_change_during_reading_abandons_intent_even_on_failure(owner,monkeypatch,change,outcome):
    from qt_app import learning_help_search
    o=owner;prepare(o,'forget');tasks=len(o.tasks);calls=list(o.index.calls)
    def changed(parent):
        if change=='index':o.d.index=Index(())
        elif change=='jobs':o.d.jobs=NS(cancel=lambda *a:pytest.fail('foreign cancel'))
        elif change=='revision':o.d._revision='f'*64
        elif change=='selection':o.d.runs.setCurrentItem(o.d.runs.topLevelItem(1))
        else:o.d.set_retained_index_status('Synthetic changed pointer publication',retry=True)
        if outcome=='raise':raise RuntimeError('Synthetic reading error')
        return outcome=='true'
    with monkeypatch.context() as patch:
        patch.setattr(learning_help_search,'close_learning_libraries',changed);choose(o,'forget')
    assert o.d._history_source_held and len(o.tasks)==tasks and o.index.calls==calls
    assert not o.d.forget_button.isEnabled() and not o.d.open_button.isEnabled()
    o.d._forget_selected();o.d._open_selected();assert len(o.tasks)==tasks and not o.opened


def test_reader_reentrancy_cannot_launch_or_finish_another_intent(owner,monkeypatch):
    from qt_app import learning_help_search
    o=owner;prepare(o,'open');tasks=len(o.tasks)
    def reentrant(parent):
        o.d.refresh();o.d._forget_selected();o.d._recover_index();o.d._open_selected();o.d.accept();o.d.reject()
        return True
    with monkeypatch.context() as patch:
        patch.setattr(learning_help_search,'close_learning_libraries',reentrant);choose(o,'open')
    assert len(o.tasks)==tasks and len(o.opened)==1 and not o.finished


@pytest.mark.parametrize('action',['forget','recover'])
def test_synchronous_original_completion_defers_one_followup_until_intent_finishes(owner,action):
    o=owner;prepare(o,action);before=len(o.tasks);observed=[]
    def on_start(t):
        if ('Forget' if action=='forget' else 'Recover') in t.label:
            v=work(t);terminal(t,value=v)
            observed.append((len(o.tasks),o.d._history_intent_busy))
    o.Task.on_start=on_start;choose(o,action)
    assert observed==[(before+1,True)] and len(o.tasks)==before+2
    assert len(o.d._history_known_changes)==1 and o.d._history_followup_pending is None
    settle(o)
    assert not o.d._history_intent_busy and not o.d._history_projection_held


def test_exact_history_guide_preserves_prior_topics_and_contexts():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    data=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    identity=json.loads(Path('docs/patches/LRN-01G98B-reviewed-identity.json').read_bytes())
    prior=json.loads(Path('docs/patches/LRN-01G97B-reviewed-identity.json').read_bytes())
    # Full cohort preservation is checked by the current central shipped snapshot.
    assert all(LEARNING_CONTEXT_TOPICS[k]==v for k,v in prior['context_topics'].items())
    topic=next(t for t in data['topics'] if t['topic_id']=='learning:training-saved-history');assert topic['topic_id']=='learning:training-saved-history'
    from test_learning_bundled_topics import _assert_source_boundary
    _assert_source_boundary(topic)
    assert topic['body']==SECTION_HELP['training-saved-history']
    assert LEARNING_CONTEXT_TOPICS['training-saved-history']==topic['topic_id']
    for words in ['does not start or resume training','does not delete retained reviews','separate facts',
        'Review Returned Result','Save Note','Closing a reader','Image Knowledge','2026-11-01']:
        assert words.casefold() in topic['body'].casefold()


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_history_selection_result_guidance_and_f1(owner,library,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=owner;d=o.d;apply_theme(o.scope.app,theme);d.resize(1100,740);group=theme+'-saved-history-guidance'
    prepare(o,'open');assert d.open_button.property('primary');capture(d,group,'01_selected_run')
    guide,lib=read(d,library)
    assert lib._context=='training-saved-history' and lib._current.topic.topic_id=='learning:training-saved-history'
    scroll(lib._reader.guide,lib._reader,group,'02_full_guide')
    lib._reader.close();lib.close();guide.close();o.scope.settle(2)
    d.activateWindow();d.help_button.setFocus();wait_for(d.help_button.hasFocus)
    QTest.keyClick(d.help_button,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None and d.help_button._help_dialog.isVisible())
    d.help_button._help_dialog.close();o.scope.settle(2)
    choose(o,'open');assert len(o.opened)==1
    choose(o,'forget');v=work(o.tasks[-1]);terminal(o.tasks[-1],value=v);settle(o)
    assert d.runs.topLevelItemCount()==1 and len(d._history_known_changes)==1
    assert not d.refresh_button.property('primary') and d.status.text()=='Select a saved review to open.'
    capture(d,group,'03_pointer_forgotten')


def test_dirty_note_failed_save_requires_explicit_history_retry(owner,library,monkeypatch):
    o=owner;prepare(o,'open');guide,lib=read(o.d,library);lib._reader.close();lib.notes_button.click()
    QTest.keyClicks(lib.note,'Synthetic independent history note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
    choose(o,'open');assert not o.opened and lib._note_dirty()
    save=library[0].save_note
    def fail(*a,**kw):raise OSError('Synthetic note save failure')
    monkeypatch.setattr(library[0],'save_note',fail);lib.save_note_button.click();wait_for(lambda:lib._task is None)
    choose(o,'open');assert not o.opened and lib._note_dirty()
    monkeypatch.setattr(library[0],'save_note',save);lib.save_note_button.click()
    wait_for(lambda:lib._task is None and not lib._note_dirty())
    lib.close();guide.close();o.scope.settle(2);assert not o.opened
    choose(o,'open');assert len(o.opened)==1
