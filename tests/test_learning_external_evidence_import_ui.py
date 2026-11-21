"""Exact source guidance with detached plans; no actual source scanning/intake."""
from pathlib import Path
from types import SimpleNamespace as NS
from threading import Event
import json
import pytest
from PySide6.QtCore import Qt,QPoint
from PySide6.QtGui import QShortcut
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QMessageBox,QPushButton
from shiboken6 import isValid
from core.external_evidence_import import ExternalEvidenceImportPlan,ExternalEvidenceImportItem
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_rule_intent_ui import reading
from test_learning_guided_review_completion_ui import guided_source_font


def plan():
    return ExternalEvidenceImportPlan('Synthetic exact selection',('txt','metadata'),'changed',(
        ExternalEvidenceImportItem(Path('synthetic-absent/a.png'),True,'read','reuse'),
        ExternalEvidenceImportItem(Path('synthetic-absent/b.png'),False,'held','held','Synthetic held scope'),
    ),'synthetic-fingerprint')


@pytest.fixture
def owner(qt_test_scope,monkeypatch):
    import qt_app.external_evidence_import_dialog as module
    def forbidden(*a,**k):raise AssertionError('Actual planning/source inspection forbidden in G48A UI')
    monkeypatch.setattr(module.ExternalEvidenceImportPlanningService,'build',forbidden)
    d=module.ExternalEvidenceImportDialog(NS(),context_label='Synthetic Dataset',all_paths=plan().paths,
        selected=plan().paths,filtered=plan().paths,roots=(Path('synthetic-absent'),))
    qt_test_scope.show(d,size=(980,720));d._preview_complete(plan())
    calls=[]
    monkeypatch.setattr(module.QFileDialog,'getExistingDirectory',lambda *a,**k:calls.append('picker') or '')
    d._scope_paths=lambda:calls.append('scope') or ((),'synthetic empty')
    yield NS(d=d,scope=qt_test_scope,calls=calls)
    if isValid(d):
        d._task=None
        for child in d.findChildren(Reading):child.refuse=False;child.close()
        d.reject()


class Reading(QDialog):
    def __init__(self,parent,marker):
        super().__init__(parent);self.setProperty(marker,True);self.refuse=True;self.show()
    def closeEvent(self,event):
        if self.refuse:event.ignore()
        else:super().closeEvent(event)


def snapshot(d):
    return (d.scope.currentData(),d.txt_source.isChecked(),d.metadata_source.isChecked(),d.mode.currentData(),
        d.plan,d._closing,d._folder,d.results.topLevelItemCount(),d.import_button.isEnabled())


def dispatch(d,route):
    if route=='picker':d._choose_folder()
    elif route=='preview':QTest.mouseClick(d.preview_button,Qt.LeftButton)
    elif route=='accept':QTest.mouseClick(d.import_button,Qt.LeftButton)
    elif route=='done':d.done(QDialog.Accepted)
    elif route=='close':d.close()
    elif route=='escape':QTest.keyClick(d,Qt.Key_Escape)
    else:d.reject()


def test_exact_evidence_topic_and_context():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    cohort=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    topic=next(t for t in cohort['topics'] if t['topic_id']=='learning:external-evidence-import')
    assert topic['body']==SECTION_HELP['external-evidence-import']
    assert LEARNING_CONTEXT_TOPICS['external-evidence-import']==topic['topic_id']
    for phrase in ['first 200','not a zero-data-access','not a saved import completion','does not replay',
        'confirmed fact','verified retained checkpoints','Cancelling is not whole-job rollback']:
        assert phrase in topic['body']


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('route',['picker','preview','accept','reject','done','close','escape'])
def test_reading_refuses_intent_before_state_or_source_access(owner,marker,route):
    d=owner.d;child=Reading(d,marker);before=snapshot(d);finished=[];d.finished.connect(finished.append)
    dispatch(d,route)
    assert not finished and not owner.calls and snapshot(d)==before and d.isVisible()
    child.refuse=False;child.close();QTest.qWait(20)
    assert not finished and not owner.calls and snapshot(d)==before # no replay
    dispatch(d,route)
    if route in ['picker','preview']:assert owner.calls==[('picker' if route=='picker' else 'scope')]
    else:assert finished==[QDialog.Accepted if route in ['accept','done'] else QDialog.Rejected]


def test_reject_guard_precedes_preview_closing_flag_and_cancel(owner):
    d=owner.d;cancel=[];task=NS(cancel=lambda:cancel.append('cancel'));d._task=task
    child=Reading(d,'collectigenLearningLibraryOwner');d.reject()
    assert d._task is task and not d._closing and not cancel and d.isVisible()
    child.refuse=False;child.close();assert not cancel
    d.reject();assert cancel==['cancel'] and d._closing and d._task is None


def scroll_capture(browser,widget,group,prefix):
    QTest.keyClick(browser,Qt.Key_Home,Qt.ControlModifier);QTest.qWait(15)
    assert browser.textCursor().position()==0
    bar=browser.verticalScrollBar();pages=0
    while True:
        capture(widget,group,f'{prefix}_{pages:02d}');pages+=1
        if bar.value()==bar.maximum():break
        value=bar.value();bar.setValue(min(bar.maximum(),value+max(1,int(bar.pageStep()*.8))));QTest.qWait(15)
        assert bar.value()>value and pages<30
    return pages


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_exact_f1_library_full_guide_and_return(owner,library,theme):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme,False);d=owner.d;before=snapshot(d)
    assert len(d.findChildren(QShortcut))==1
    capture(d,theme+'-evidence-guide','01_exact_preview')
    d.activateWindow();d.scope.setFocus();wait_for(d.scope.hasFocus);QTest.keyClick(d.scope,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None);guide=d.help_button._help_dialog
    assert guide.windowTitle()=='External Evidence Import Help'
    scroll_capture(guide.guide,guide,theme+'-evidence-guide','02_help')
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
    lib=library[1][-1];reader=lib._reader;assert lib._context=='external-evidence-import'
    scroll_capture(reader.guide,reader,theme+'-evidence-guide','03_library')
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'verified retained checkpoints');QTest.keyClick(reader.find_text,Qt.Key_Return)
    assert reader.guide.textCursor().hasSelection()
    capture(reader,theme+'-evidence-guide','04_found_checkpoint_scope')
    reader.close();lib.close();guide.close()
    assert snapshot(d)==before and not owner.calls and d.isVisible()


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('route',['picker','preview','accept','reject'])
def test_failed_note_refuses_action_then_requires_deliberate_retry(owner,library,monkeypatch,theme,route):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme,False);d=owner.d;before=snapshot(d);guide,lib=reading(d,library);lib._reader.close()
    QTest.mouseClick(lib.notes_button,Qt.LeftButton);assert lib.note.isVisible()
    lib.note.setFocus();QTest.keyClicks(lib.note,'Synthetic evidence-intake reading note')
    finished=[];d.finished.connect(finished.append)
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    original=library[0].save_note
    def fail(*a,**k):raise OSError('Synthetic note storage unavailable')
    monkeypatch.setattr(library[0],'save_note',fail)
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    assert lib._note_dirty() and library[0].note('learning:external-evidence-import')==''
    dispatch(d,route);assert not owner.calls and not finished and snapshot(d)==before
    capture(lib,theme+'-evidence-note-'+route,'01_failed_note_refuses_intent')
    monkeypatch.setattr(library[0],'save_note',original)
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
    assert library[0].note('learning:external-evidence-import')=='Synthetic evidence-intake reading note'
    lib.close();guide.close();QTest.qWait(20);assert not owner.calls and not finished
    capture(d,theme+'-evidence-note-'+route,'02_deliberate_action_ready')
    dispatch(d,route)
    if route in ['picker','preview']:assert len(owner.calls)==1
    else:assert finished==[QDialog.Accepted if route=='accept' else QDialog.Rejected]


@pytest.mark.parametrize('theme',['dark','light'])
def test_delayed_search_refuses_accept_without_replay(owner,monkeypatch,theme):
    from qt_app.theme import apply_theme
    from core.learning_help_catalog import help_guide_topics
    import qt_app.learning_help_search as helper
    apply_theme(owner.scope.app,theme,False);d=owner.d;before=snapshot(d);finished=[];d.finished.connect(finished.append)
    topics=help_guide_topics([('generated:evidence','Synthetic evidence','## Preview\n\nExact scope.','synthetic:G48A')])
    monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics);entered,release=Event(),Event()
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Synthetic search stopped')
    monkeypatch.setattr(helper,'search_help_guides',held)
    QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'evidence');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100)
        assert search.activity.active and 'Elapsed 1' in search.activity_scope.text()
        capture(search,theme+'-evidence-search','01_pending_search')
        dispatch(d,'accept');assert not finished and snapshot(d)==before
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());QTest.qWait(20)
        assert not finished;guide.close();dispatch(d,'accept');assert finished==[QDialog.Accepted]
    finally:release.set()


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('phase',['initial','ready','all-current','held-only','resume','resumed-all',
    'busy','failed','cancelled','failed-repreview'])
def test_phase_primary_preserves_plan_enabled_states_and_guards(owner,theme,phase):
    from dataclasses import replace
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme,False);d=owner.d;original=plan();finished=[]
    d.finished.connect(finished.append)
    if phase=='initial':d._invalidate_preview()
    elif phase=='all-current':
        d._preview_complete(replace(original,items=tuple(replace(i,ready=True,txt_action='reuse',metadata_action='reuse') for i in original.items)))
    elif phase=='held-only':
        d._preview_complete(replace(original,items=tuple(replace(i,ready=False,txt_action='held',metadata_action='held') for i in original.items)))
    elif phase in ['resume','resumed-all']:
        d._preview_complete(replace(original,resume_operation_id='synthetic-operation',
            resume_completed_paths=(original.ready_paths if phase=='resumed-all' else ())))
    elif phase=='busy':
        d._task=NS();d.preview_button.setEnabled(False);d._set_preview_controls_enabled(False)
    elif phase in ['failed','cancelled']:
        d._invalidate_preview();d._task=NS()
        if phase=='failed':d._preview_failed('Synthetic unavailable preview')
        else:d._preview_cancelled()
    elif phase=='failed-repreview':
        d._task=NS();d._preview_failed('Synthetic rereview unavailable;prior plan retained')
    expected=(phase in ['initial','failed','cancelled'],phase in ['ready','resume','failed-repreview'])
    assert (d.preview_button.property('primary'),d.import_button.property('primary'))==expected
    before=(snapshot(d),d.preview_button.isEnabled(),d.import_button.text(),d.summary.text())
    d._refresh_primary_actions()
    assert (snapshot(d),d.preview_button.isEnabled(),d.import_button.text(),d.summary.text())==before
    assert not owner.calls and not finished
    capture(d,theme+'-evidence-phase',phase)
    if phase=='ready':
        # Visible source option edits still invalidate the preview and restore Build emphasis.
        QTest.mouseClick(d.txt_source,Qt.LeftButton,pos=QPoint(8,d.txt_source.height()//2))
        assert d.plan is None and not d.import_button.isEnabled()
        assert d.preview_button.property('primary') and not d.import_button.property('primary')


@pytest.mark.parametrize('retained',[False,True])
@pytest.mark.parametrize('phase',['invalidated','pending','cancelled','failed'])
def test_summary_never_presents_previous_counts_as_current(owner,monkeypatch,retained,phase):
    import qt_app.external_evidence_import_dialog as module
    d=owner.d;original=d.plan;previous_counts=d.summary.text()
    if not retained:d._invalidate_preview()
    expected_plan=d.plan;enabled=d.import_button.isEnabled();rows=d.results.topLevelItemCount()
    if phase=='invalidated':d._invalidate_preview()
    elif phase=='pending':
        # Exercise original dispatch without invoking its source-reading closure.
        callbacks=[];task=NS(signals=NS(**{name:NS(connect=lambda fn:callbacks.append(fn))
            for name in ['progress','complete','cancelled','failed']}))
        monkeypatch.setattr(module,'CancelableProgressCallTask',lambda work:task)
        queued=[];monkeypatch.setattr(module,'QThreadPool',NS(globalInstance=lambda:NS(start=queued.append)))
        monkeypatch.setattr(d,'_scope_paths',lambda:(plan().paths,'Synthetic exact selection'))
        d._build_preview();assert queued==[task] and len(callbacks)==4
    elif phase=='cancelled':d._preview_cancelled()
    else:d._preview_failed('Synthetic preview failure')
    assert d.summary.text()!=previous_counts
    if phase=='invalidated':
        assert d.plan is None and d.results.topLevelItemCount()==0
        assert 'No current preview counts' in d.summary.text()
    else:
        assert d.plan is expected_plan and d.import_button.isEnabled()==enabled
        assert d.results.topLevelItemCount()==rows
        assert ('previous completed preview' in d.summary.text())==retained
        assert ('No completed preview is available' in d.summary.text())==(not retained)
        if phase=='pending' and not retained:assert 'Wait for this preview to finish' in d.summary.text()
        assert '1 ready image(s)' not in d.summary.text()
    assert not owner.calls


@pytest.mark.parametrize('theme',['light','dark'])
@pytest.mark.parametrize('phase',['invalidated','pending','cancelled','failed'])
def test_summary_state_frames(owner,guided_source_font,theme,phase):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme,False);d=owner.d
    if phase=='invalidated':d._invalidate_preview()
    elif phase=='pending':
        d._task=NS();d.preview_button.setEnabled(False);d._set_preview_controls_enabled(False)
        d.progress.setRange(0,0);d.progress.setFormat('Checking exact source state…')
        d._preview_summary_pending('Checking the exact source scope.')
    elif phase=='cancelled':d._preview_cancelled()
    else:d._preview_failed('Synthetic preview failure')
    capture(d,theme+'-evidence-summary',phase)
