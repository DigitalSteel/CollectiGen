"""Reading/intent, original-result exit and exact offline guide; synthetic services only."""
from dataclasses import replace
import hashlib,json
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QDialogButtonBox,QMessageBox

from test_learning_training_restore_ui import owner,opened,begin,returned,terminal,reading
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_setup_export_review_ui import read,scroll
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.mark.parametrize('route',['open','recover','projection','original'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_reading_precedes_each_intent_and_never_replays_after_close(owner,monkeypatch,route,marker):
    o=owner;d=o.d
    if route=='recover':opened(o)
    if route in {'projection','original'}:
        if route=='projection':
            monkeypatch.setattr(d,'_opened',lambda value:(_ for _ in ()).throw(RuntimeError('Synthetic view unavailable')))
        d._open();v=returned(o.tasks[-1])
        if route=='original':d.revision='d'*64
        terminal(o.tasks[-1],value=v)
    before=len(o.tasks);calls=list(o.calls);r=reading(o,marker)
    button={'open':d.open_button,'recover':d.recover_button,'projection':d.review_return_button,'original':d.original_return_button}[route]
    button.click()
    assert len(o.tasks)==before and o.calls==calls and d._restore_historical_reviewed is None
    r.refuse=False;r.close();o.scope.settle(2);assert len(o.tasks)==before and o.calls==calls
    button.click()
    if route in {'open','recover'}:assert len(o.tasks)==before+1
    elif route=='original':assert d._restore_historical_reviewed is d._restore_returns[-1]
    else:assert o.calls==calls


@pytest.mark.parametrize('failure',['false','raise'])
@pytest.mark.parametrize('change',['index','jobs','run','revision','review','package'])
def test_reader_source_mutation_on_failure_cannot_become_retry_context(owner,monkeypatch,change,failure):
    from qt_app import learning_help_search
    o=owner;d=o.d;d._open();v=returned(o.tasks[-1])
    def mutate(parent):
        if change in {'index','jobs'}:setattr(d,change,NS(changed=True))
        elif change=='run':d.run_id='2'*32
        elif change=='revision':d.revision='d'*64
        elif change=='review':d._readiness=replace(o.review)
        else:d._package_error='Synthetic changed package state'
        if failure=='raise':raise RuntimeError('Synthetic reader failure')
        return False
    with monkeypatch.context() as patch:
        patch.setattr(learning_help_search,'close_learning_libraries',mutate)
        terminal(o.tasks[-1],value=v)
    r=d._restore_returns[-1];assert d._restore_source_held and r['resume_context'] is None
    assert not d.review_return_button.isEnabled() and d.original_return_button.isEnabled()
    before=d._restore_context();calls=list(o.calls)
    d.original_return_button.click()
    assert d._restore_context()==before and r['fact_acknowledged'] and o.calls==calls and not o.published
    d.accept();assert not o.finished
    d._open();d._recover();assert o.calls==calls and len(o.tasks)==1
    d.reject();assert o.finished==[0]


@pytest.mark.parametrize('change',['index','jobs','run','revision','review','package'])
def test_callback_mutation_then_failure_never_creates_a_fresh_retry_source(owner,monkeypatch,change):
    o=owner;d=o.d
    def failed(value):
        if change in {'index','jobs'}:setattr(d,change,NS(changed=True))
        elif change=='run':d.run_id='2'*32
        elif change=='revision':d.revision='d'*64
        elif change=='review':d._readiness=replace(o.review)
        else:d._package_error='Synthetic changed package state'
        raise RuntimeError('Synthetic callback failed')
    monkeypatch.setattr(d,'_opened',failed);d._open();v=returned(o.tasks[-1]);terminal(o.tasks[-1],value=v)
    assert d._restore_source_held and d._restore_returns[-1]['resume_context'] is None
    calls=list(o.calls);d.original_return_button.click();d.reject()
    assert o.finished==[0] and o.calls==calls and not o.published


@pytest.mark.parametrize('wrong',['missing','untyped','wrong-run'])
def test_invalid_return_is_diagnostic_only_and_can_be_explicitly_closed(owner,wrong):
    o=owner;d=o.d
    if wrong=='untyped':o.context=NS(review=o.review)
    if wrong=='wrong-run':o.context=replace(o.context,review=replace(o.review,record=replace(o.review.record,run_id='2'*32)))
    d._open();v=None if wrong=='missing' else returned(o.tasks[-1]);terminal(o.tasks[-1],value=v)
    r=d._restore_returns[-1];assert not r['validated']
    d.original_return_button.click()
    assert r['diagnostic_reviewed'] and r['historical_review_kind']=='diagnostic' and not r.get('fact_acknowledged')
    assert 'not proof' in d.message.text() and not o.published
    d.accept();assert not o.finished
    d.reject();assert o.finished==[0]


def test_partially_presented_recovery_is_reviewed_as_original_fact_not_replayed(owner,monkeypatch):
    o=owner;d=o.d;opened(o);o.saved=False;original=d._launch
    def launch(label,work,complete):
        def partial(value):complete(value);raise RuntimeError('Synthetic error after readiness update')
        original(label,work,partial)
    monkeypatch.setattr(d,'_launch',launch);d.recover_button.click();v=returned(o.tasks[-1]);terminal(o.tasks[-1],value=v)
    assert d._restore_source_held and not d.review_return_button.isEnabled()
    current=d._readiness;calls=list(o.calls);d.original_return_button.click()
    assert d._readiness is current and 'Saved run-list update: needs recovery' in d.message.text()
    assert 'Stopped tree: confirmed' in d.message.text() and o.calls==calls
    d.reject();assert o.finished==[0]


def test_successful_callback_cannot_replace_readiness_with_an_unbound_review(owner,monkeypatch):
    o=owner;d=o.d;original=d._opened
    def changed(value):original(value);d._readiness=replace(o.review,plan=replace(o.plan,name='other-run'))
    monkeypatch.setattr(d,'_opened',changed);d._open();v=returned(o.tasks[-1]);terminal(o.tasks[-1],value=v)
    assert d._restore_source_held and not d._restore_returns[-1]['acknowledged']
    current=d._readiness;d.original_return_button.click();assert d._readiness is current


def test_synchronous_checked_execution_completion_drains_after_intent_once(owner):
    o=owner;d=o.d;o.context=replace(o.context,review=replace(o.review,record=replace(o.review.record,kind='execution')))
    def complete(t):v=returned(t);terminal(t,value=v)
    o.Task.on_start=complete;d._open()
    assert o.published==[o.context] and o.finished==[1] and not d._restore_intent_busy
    d.accept();assert o.finished==[1]


def test_new_reader_during_intent_and_source_change_do_not_start_open(owner,monkeypatch):
    from qt_app import learning_help_search
    o=owner;d=o.d
    with monkeypatch.context() as patch:
        patch.setattr(learning_help_search,'close_learning_libraries',lambda parent:(reading(o) and True))
        d.open_button.click();assert not o.tasks
    for r in o.readers:r.refuse=False;r.close()
    with monkeypatch.context() as patch:
        def changed(parent):d.revision='d'*64;return True
        patch.setattr(learning_help_search,'close_learning_libraries',changed)
        d.open_button.click();assert not o.tasks and d._restore_source_held
    d.reject();assert o.finished==[0]


def test_exact_retained_training_guide_and_previous_topics_are_preserved():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    data=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    old=json.loads(Path('docs/patches/LRN-01G96B-reviewed-identity.json').read_bytes())
    current=json.loads(Path('docs/patches/LRN-01G97B-reviewed-identity.json').read_bytes())
    # Full cohort preservation is checked by the current central shipped snapshot.
    assert {k:LEARNING_CONTEXT_TOPICS[k] for k in old['context_topics']}==old['context_topics']
    topic=next(t for t in data['topics'] if t['topic_id']=='learning:training-retained-review');assert topic['topic_id']=='learning:training-retained-review' and topic['body']==SECTION_HELP['training-retained-review']
    assert LEARNING_CONTEXT_TOPICS['training-retained-review']==topic['topic_id']
    for text in ('not start, resume or register','process-only recovery','saved run-list update are separate facts',
        'Review Original Result','Review Held Result','Save, Discard or Cancel','Closing a reader never replays',
        'separately from Image Knowledge'):
        assert text.casefold() in topic['body'].casefold()


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_selected_review_recovery_history_exit_help_and_f1(owner,library,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=owner;d=o.d;apply_theme(o.scope.app,theme);d.resize(1000,560);group=theme+'-retained-training-guidance'
    capture(d,group,'01_selected_review');d.open_button.click();v=returned(o.tasks[-1]);terminal(o.tasks[-1],value=v)
    assert d.recover_button.isEnabled();capture(d,group,'02_readiness_review')
    d.recover_button.click();v=returned(o.tasks[-1]);d.revision='d'*64;terminal(o.tasks[-1],value=v)
    assert d._restore_source_held and d.original_return_button.isEnabled()
    capture(d,group,'03_source_held');calls=list(o.calls);current=d._readiness
    d.original_return_button.click();assert d._readiness is current and o.calls==calls
    assert 'Stopped tree: confirmed' in d.message.text();capture(d,group,'04_original_fact')
    guide,lib=read(d,library)
    assert lib._context=='training-retained-review' and lib._current.topic.topic_id=='learning:training-retained-review'
    scroll(lib._reader.guide,lib._reader,group,'05_full_guide')
    lib._reader.close();lib.close();guide.close();o.scope.settle(2)
    d.activateWindow();d.help_button.setFocus();wait_for(d.help_button.hasFocus)
    QTest.keyClick(d.help_button,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None and d.help_button._help_dialog.isVisible())
    d.help_button._help_dialog.close();d.reject();assert o.finished==[0] and len(o.tasks)==2 and o.calls==calls


def test_dirty_note_failed_save_and_explicit_retry_preserve_selected_review(owner,library,monkeypatch):
    o=owner;d=o.d;guide,lib=read(d,library);lib._reader.close();lib.notes_button.click()
    QTest.keyClicks(lib.note,'Synthetic independent Training restore note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
    d.open_button.click();assert not o.tasks and lib._note_dirty()
    save=library[0].save_note
    def fail(*a,**kw):raise OSError('Synthetic note failure')
    monkeypatch.setattr(library[0],'save_note',fail);lib.save_note_button.click();wait_for(lambda:lib._task is None)
    d.open_button.click();assert not o.tasks and lib._note_dirty()
    monkeypatch.setattr(library[0],'save_note',save);lib.save_note_button.click();wait_for(lambda:lib._task is None and not lib._note_dirty())
    lib.close();guide.close();o.scope.settle(2);assert not o.tasks
    d.open_button.click();v=returned(o.tasks[-1]);terminal(o.tasks[-1],value=v);assert o.d._readiness is o.review


@pytest.mark.parametrize('theme',['light','dark'])
def test_initial_review_and_delayed_phase_state_clear(owner,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=owner;d=o.d;apply_theme(o.scope.app,theme);d.resize(1000,560)
    assert 'has not been checked' in d.message.text() and d.open_button.property('primary')
    capture(d,theme+'-retained-training-initial','01_selected_review')
    d.open_button.click();assert d._task is o.tasks[-1] and not d.open_button.isEnabled()
    assert d.message.text()=='Open retained training review…' and 'Wait' in d.workflow.text()
    o.scope.settle(2);capture(d,theme+'-retained-training-initial','02_owned_open')
    terminal(o.tasks[-1],'cancelled');d.reject();assert o.finished==[0]


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_startup_diagnostic_exit_and_current_guide(owner,library,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=owner;d=o.d;apply_theme(o.scope.app,theme);d.resize(1000,560);group=theme+'-retained-training-diagnostic'
    def uncertain(t):raise RuntimeError('Synthetic startup uncertainty')
    o.Task.on_start=uncertain;d.open_button.click()
    assert 'may have started' in d.message.text() and d._task is o.tasks[-1]
    capture(d,group,'01_startup_unconfirmed');terminal(o.tasks[-1],'failed')
    o.Task.on_start=None;d.open_button.click();terminal(o.tasks[-1],value=o.context)
    assert d._restore_acknowledgement_held and not o.calls
    capture(d,group,'02_missing_return_held');d.original_return_button.click()
    assert d._restore_returns[-1]['diagnostic_reviewed'] and 'not proof' in d.message.text()
    capture(d,group,'03_diagnostic_reviewed')
    guide,lib=read(d,library);scroll(lib._reader.guide,lib._reader,group,'04_full_guide')
    lib._reader.close();lib.close();guide.close();o.scope.settle(2);d.reject();assert o.finished==[0] and not o.calls


@pytest.mark.parametrize('theme',['light','dark'])
def test_historical_fact_is_independent_of_current_parent_selection(owner,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=owner;d=o.d;apply_theme(o.scope.app,theme);d.resize(1000,560)
    original_context=((d.index,d.jobs,d.parent(),o.review),(o.plan.run_id,d.revision,''))
    # Visual component preparation only; original work/terminal custody is
    # exercised by the separate controlled-operation tests, not this packet.
    row={'label':'Check retained trainer process','context':original_context,
        'returned':True,'result':(o.result,False),'validated':True,'acknowledged':False,'resume_context':None}
    d.run_id='2'*32;d.revision='d'*64;current=d._restore_context()
    task=NS(job_id='synthetic-historical-packet');d._task=task;d._finish(task,row)
    assert row['validated'] and d.original_return_button.text()=='Review Original Result'
    capture(d,theme+'-retained-training-original-fact','00_source_held_original')
    d.original_return_button.click()
    assert d._restore_context()==current and not o.tasks and not o.calls and not o.published
    assert row['fact_acknowledged'] and 'Stopped tree: confirmed' in d.message.text()
    assert 'Saved run-list update: needs recovery' in d.message.text()
    assert d.destination.text()=='Original workspace: '+str(o.plan.destination)
    capture(d,theme+'-retained-training-original-fact','01_historical_fact')
    d.accept();assert not o.finished
    d.reject();assert o.finished==[0]
