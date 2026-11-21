"""Detached preview/result authority with real temporary Learning; no writers."""
from types import SimpleNamespace as NS
from pathlib import Path
from threading import Event
import json
import pytest
from PySide6.QtCore import Qt,QPoint
from PySide6.QtGui import QShortcut
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QDialogButtonBox,QMessageBox,QPushButton,QTreeWidget
from shiboken6 import isValid
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_rule_intent_ui import reading


def preview(name='generated.png',*,metadata=True,current=False,error='',missing=False):
    differences={'txt':NS(will_write=not current,available=True,error='',summary='txt: 2 differences'),
                 'metadata':NS(will_write=metadata and not current,available=metadata,error=error,summary='metadata: 1 difference')}
    return NS(image=Path(name),difference=lambda target:None if missing else differences[target])


@pytest.fixture
def owner(qt_test_scope):
    from qt_app.dataset_page import _ProjectionBatchDialog
    records=[preview()];d=_ProjectionBatchDialog(records,[],[])
    qt_test_scope.show(d,size=(960,700));yield NS(d=d,records=records,scope=qt_test_scope)
    if isValid(d):
        for child in d.findChildren(Reading):child.refuse=False;child.close()
        d._settle_learning_reading();d.reject()


class Reading(QDialog):
    def __init__(self,parent,marker):
        super().__init__(parent);self.setProperty(marker,True);self.refuse=True;self.show()
    def closeEvent(self,e):
        if self.refuse:e.ignore()
        else:super().closeEvent(e)


def buttons(d):return d.findChild(QDialogButtonBox)
def snapshot(d):
    t=d.findChild(QTreeWidget)
    return (d.targets(),d.txt.isChecked(),d.metadata.isChecked(),d.metadata.isEnabled(),tuple(tuple(t.topLevelItem(i).text(c) for c in range(3)) for i in range(t.topLevelItemCount())))


def test_exact_projection_batch_topic_and_context():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    cohort=json.loads(Path('resources/learning/bundled_topics.json').read_bytes());topic=next(t for t in cohort['topics'] if t['topic_id']=='learning:projection-batch')
    assert topic['body']==SECTION_HELP['projection-batch'] and LEARNING_CONTEXT_TOPICS['projection-batch']==topic['topic_id']
    for term in ['not a saved completion','Not inspected','Unavailable','Current','no checked target','whole-batch rollback','recovery itself fails','does not replay','confirmed Image Knowledge']:assert term in topic['body'],term


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_target_choice_exact_f1_library_find_and_return(owner,library,theme):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme,False);d=owner.d
    assert len(d.findChildren(QShortcut))==1 and d.targets()==('txt','metadata') and buttons(d).button(QDialogButtonBox.Apply).property('primary')
    QTest.mouseClick(d.metadata,Qt.LeftButton,pos=QPoint(8,d.metadata.height()//2));assert d.targets()==('txt',);before=snapshot(d)
    capture(d,theme+'-projection-guide','01_target_review')
    d.activateWindow();d.txt.setFocus();wait_for(d.txt.hasFocus);QTest.keyClick(d.txt,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None)
    g=d.help_button._help_dialog;assert g.windowTitle()=='Confirmed Data Synchronization Help'
    capture(g,theme+'-projection-guide','02_exact_sync_guide')
    QTest.mouseClick(next(b for b in g.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
    l=library[1][-1];r=l._reader;assert l._context=='projection-batch'
    QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'not a saved completion');QTest.keyClick(r.find_text,Qt.Key_Return)
    assert 'Match ' in r.find_status.text();capture(r,theme+'-projection-guide','03_find_result_boundary')
    QTest.mouseClick(next(b for b in r.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton)
    l.close();g.close();assert snapshot(d)==before
    capture(d,theme+'-projection-guide','04_same_targets_returned')


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('route',['apply','done','reject','close','escape'])
def test_reading_refuses_owner_result_without_replay(owner,marker,route):
    d=owner.d;child=Reading(d,marker);before=snapshot(d);results=[];d.finished.connect(results.append)
    if route=='apply':QTest.mouseClick(buttons(d).button(QDialogButtonBox.Apply),Qt.LeftButton)
    elif route=='done':d.done(QDialog.Accepted)
    elif route=='escape':QTest.keyClick(d,Qt.Key_Escape)
    else:getattr(d,route)()
    assert d.isVisible() and child.isVisible() and not results and snapshot(d)==before
    QTest.mouseClick(d.txt,Qt.LeftButton,pos=QPoint(8,d.txt.height()//2));assert d.targets()==('metadata',)
    child.refuse=False;child.close();QTest.qWait(25);assert not results
    d.reject();assert results==[QDialog.Rejected]


@pytest.mark.parametrize('theme',['dark','light'])
def test_real_note_refusal_then_deliberate_sync_choice(owner,library,monkeypatch,theme):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme,False);d=owner.d;QTest.mouseClick(d.metadata,Qt.LeftButton,pos=QPoint(8,d.metadata.height()//2));before=snapshot(d);g,l=reading(d,library);l._reader.close()
    l.note.setPlainText('Generated synchronization reading note');results=[];d.accepted.connect(lambda:results.append(d.targets()))
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    capture(l,theme+'-projection-note','01_unsaved_reading_note')
    QTest.mouseClick(buttons(d).button(QDialogButtonBox.Apply),Qt.LeftButton);assert not results and d.isVisible() and snapshot(d)==before
    QTest.mouseClick(l.save_note_button,Qt.LeftButton);wait_for(lambda:l._task is None and not l._note_dirty());l.close();g.close();QTest.qWait(25)
    assert not results;capture(d,theme+'-projection-note','02_deliberate_sync_choice_ready')
    QTest.mouseClick(buttons(d).button(QDialogButtonBox.Apply),Qt.LeftButton);assert results==[('txt',)]


@pytest.mark.parametrize('theme',['dark','light'])
def test_delayed_search_refuses_result_without_replay(owner,monkeypatch,theme):
    from qt_app.theme import apply_theme
    import qt_app.learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    apply_theme(owner.scope.app,theme,False);d=owner.d;before=snapshot(d);results=[];d.finished.connect(results.append)
    topics=help_guide_topics([('generated:projection','Generated projection','## Projection\n\nTarget choice.','synthetic:G38A')]);monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics)
    entered,release=Event(),Event()
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Generated delayed search')
    monkeypatch.setattr(helper,'search_help_guides',held)
    QTest.mouseClick(d.help_button,Qt.LeftButton);g=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in g.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=g._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'projection');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100)
        assert search.activity.active and 'Elapsed 1' in search.activity_scope.text();capture(search,theme+'-projection-search','01_delayed_search')
        QTest.mouseClick(buttons(d).button(QDialogButtonBox.Apply),Qt.LeftButton);assert not results and snapshot(d)==before
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());QTest.qWait(25);assert not results
        g.close();capture(d,theme+'-projection-search','02_no_sync_replay')
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)


@pytest.mark.parametrize('result',[QDialog.Accepted,QDialog.Rejected])
def test_plain_guide_settles_before_result(owner,result):
    d=owner.d;QTest.mouseClick(d.help_button,Qt.LeftButton);g=d.help_button._help_dialog;d.done(result)
    assert d.result()==result and not d.isVisible() and (not isValid(g) or not g.isVisible())


@pytest.mark.parametrize('scope',[('txt',),('metadata',),('txt','metadata')])
def test_preferred_scope_and_current_targets_retain_explicit_acceptance(qt_test_scope,scope):
    from qt_app.dataset_page import _ProjectionBatchDialog
    d=_ProjectionBatchDialog([preview(current=True)],[],[],preferred_targets=scope);qt_test_scope.show(d)
    assert d.targets()==scope and d.txt.isVisible()==('txt' in scope) and d.metadata.isVisible()==('metadata' in scope)
    assert snapshot(d)[-1]==(('generated.png','Current','Current'),)
    QTest.mouseClick(buttons(d).button(QDialogButtonBox.Apply),Qt.LeftButton);assert d.result()==QDialog.Accepted


@pytest.mark.parametrize('theme',['dark','light'])
def test_unavailable_missing_and_error_states_are_honest(qt_test_scope,theme):
    from qt_app.theme import apply_theme
    from qt_app.dataset_page import _ProjectionBatchDialog
    apply_theme(qt_test_scope.app,theme,False)
    d=_ProjectionBatchDialog([preview(metadata=False,error='Generated missing Metadata capability'),preview('not-inspected.png',missing=True)],['skipped'],['Generated preview error'])
    qt_test_scope.show(d,size=(960,700));assert not d.metadata.isEnabled() and not d.metadata.isChecked() and d.targets()==('txt',)
    assert snapshot(d)[-1]==(('generated.png','2 differences','Unavailable'),('not-inspected.png','Not inspected','Not inspected'))
    capture(d,theme+'-projection-states','01_unavailable_and_not_inspected')
    QTest.mouseClick(d.txt,Qt.LeftButton,pos=QPoint(8,d.txt.height()//2));assert d.targets()==();results=[];d.accepted.connect(lambda:results.append(d.targets()))
    QTest.mouseClick(buttons(d).button(QDialogButtonBox.Apply),Qt.LeftButton);assert results==[()]


def test_empty_preview_and_cancel_return_no_sync_result(qt_test_scope):
    from qt_app.dataset_page import _ProjectionBatchDialog
    d=_ProjectionBatchDialog([],[],[]);qt_test_scope.show(d);results=[];d.accepted.connect(lambda:results.append(d.targets()))
    QTest.mouseClick(buttons(d).button(QDialogButtonBox.Cancel),Qt.LeftButton)
    assert not results and d.result()==QDialog.Rejected
