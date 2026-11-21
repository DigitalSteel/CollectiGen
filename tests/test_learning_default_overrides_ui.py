"""Generated immutable shipped-value snapshots; actual reset methods forbidden."""
from dataclasses import replace
from types import SimpleNamespace as NS
from pathlib import Path
from threading import Event
import json
import pytest
from PySide6.QtCore import Qt,QPoint
from PySide6.QtGui import QShortcut
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QMessageBox,QPushButton
from shiboken6 import isValid
from core.default_overrides import DefaultOverrideItem,DefaultOverrideSnapshot,DefaultOverrideService
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_rule_intent_ui import reading


def forbid_resets(monkeypatch):
    def forbidden(*a,**k):raise AssertionError('Actual default scan/restore forbidden in G39A')
    monkeypatch.setattr(DefaultOverrideService,'scan',forbidden)
    monkeypatch.setattr(DefaultOverrideService,'restore',forbidden)


@pytest.fixture(autouse=True)
def no_actual_resets(monkeypatch):forbid_resets(monkeypatch)


def rows():
    a=DefaultOverrideItem('tag:a:description','tag','Tag','a','Generated Tag A','description','Description','My description','Shipped description',current_detail='Exact generated current',default_detail='Exact generated shipped')
    return (a,replace(a,key='tag:a:label',field='label',field_label='Label',current_value='My label',default_value='Shipped label'),
            replace(a,key='tag:a:legacy',field='legacy',field_label='Legacy setting',difference_kind='current_only',difference_label='Current-only preserved',default_value=''),
            replace(a,key='tag:b:disabled',stable_id='b',label='Generated Tag B',field='disabled',field_label='Disabled',disabled=True,current_value='Disabled',default_value='Enabled',difference_kind='disabled',difference_label='Disabled shipped record'))


def make(scope,items=None):
    from qt_app.default_overrides_dialog import DefaultOverridesDialog
    snap=DefaultOverrideSnapshot(tuple(items if items is not None else rows()),'generated-authority-only')
    d=DefaultOverridesDialog(snap);scope.show(d,size=(1180,760));return NS(d=d,snapshot=snap,scope=scope)


@pytest.fixture
def owner(qt_test_scope):
    o=make(qt_test_scope);yield o
    if isValid(o.d):
        for c in o.d.findChildren(Reading):c.refuse=False;c.close()
        o.d._settle_learning_reading();o.d.reject()


class Reading(QDialog):
    def __init__(self,parent,marker):super().__init__(parent);self.setProperty(marker,True);self.refuse=True;self.show()
    def closeEvent(self,e):
        if self.refuse:e.ignore()
        else:super().closeEvent(e)


def select(d,row,modifier=Qt.NoModifier):
    index=d.model.index(row,0);d.table.scrollTo(index);QTest.mouseClick(d.table.viewport(),Qt.LeftButton,modifier,d.table.visualRect(index).center())
    assert d.model.stable_id(index) in d.selected_keys()


def snapshot(d):return (d.selected_keys(),d.restore_complete_records,d.selection_summary.text(),d.selection_effect.text(),d.technical_details.toPlainText())
def request(d,entire):QTest.mouseClick(d.use_shipped_records_button if entire else d.use_shipped_fields_button,Qt.LeftButton)


def test_exact_default_overrides_topic_and_context():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    cohort=json.loads(Path('resources/learning/bundled_topics.json').read_bytes());topic=next(t for t in cohort['topics'] if t['topic_id']=='learning:default-overrides')
    assert topic['body']==SECTION_HELP['default-overrides'] and LEARNING_CONTEXT_TOPICS['default-overrides']==topic['topic_id']
    assert set(topic['links']) <= {t['topic_id'] for t in cohort['topics']}
    for term in ['current-only','entire-record','Neither button is a verified','before the reset mode changes','does not replay','later confirmation','Image Knowledge','not proof']:assert term in topic['body'],term


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_selection_exact_f1_library_find_return(owner,library,theme):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme,False);d=owner.d;select(d,0);before=snapshot(d)
    assert len(d.findChildren(QShortcut))==1 and d.close_button.property('primary')
    assert 'other preserved' in d.selection_effect.text() and 'current-only' in d.selection_effect.text()
    capture(d,theme+'-defaults-guide','01_selected_setting_scope')
    d.activateWindow();d.table.setFocus();wait_for(d.table.hasFocus);QTest.keyClick(d.table,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None)
    g=d.help_button._help_dialog;capture(g,theme+'-defaults-guide','02_exact_reset_guide')
    QTest.mouseClick(next(b for b in g.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None);l=library[1][-1];r=l._reader;assert l._context=='default-overrides'
    QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'before the reset mode changes');QTest.keyClick(r.find_text,Qt.Key_Return);assert 'Match ' in r.find_status.text()
    capture(r,theme+'-defaults-guide','03_find_intent_boundary')
    QTest.mouseClick(next(b for b in r.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton);l.close();g.close()
    assert snapshot(d)==before and owner.snapshot.items==rows();capture(d,theme+'-defaults-guide','04_same_selection_returned')


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('prior',[False,True])
@pytest.mark.parametrize('route',['fields','records','done','reject','close','escape'])
def test_reading_refuses_before_mode_mutation_and_result(owner,marker,prior,route):
    d=owner.d;select(d,0);d.restore_complete_records=prior;c=Reading(d,marker);before=snapshot(d);results=[];d.finished.connect(results.append)
    if route in ['fields','records']:request(d,route=='records')
    elif route=='done':d.done(QDialog.Accepted)
    elif route=='escape':QTest.keyClick(d,Qt.Key_Escape)
    else:getattr(d,route)()
    assert d.isVisible() and c.isVisible() and not results and snapshot(d)==before
    select(d,1);assert d.restore_complete_records==prior
    c.refuse=False;c.close();QTest.qWait(25);assert not results and d.restore_complete_records==prior
    request(d,not prior);assert results==[QDialog.Accepted] and d.restore_complete_records is (not prior)


@pytest.mark.parametrize('theme',['dark','light'])
def test_real_note_refusal_then_deliberate_entire_record_choice(owner,library,monkeypatch,theme):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme,False);d=owner.d;select(d,0);before=snapshot(d);g,l=reading(d,library);l._reader.close();l.note.setPlainText('Generated shipped-values reading note')
    results=[];d.accepted.connect(lambda:results.append((d.selected_keys(),d.restore_complete_records)));monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    capture(l,theme+'-defaults-note','01_unsaved_independent_note');request(d,True);assert not results and snapshot(d)==before
    QTest.mouseClick(l.save_note_button,Qt.LeftButton);wait_for(lambda:l._task is None and not l._note_dirty());l.close();g.close();QTest.qWait(25);assert not results and not d.restore_complete_records
    capture(d,theme+'-defaults-note','02_deliberate_reset_choice_ready');request(d,True);assert results==[(before[0],True)]


@pytest.mark.parametrize('theme',['dark','light'])
def test_delayed_search_refuses_reset_mode_without_replay(owner,monkeypatch,theme):
    from qt_app.theme import apply_theme
    import qt_app.learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    apply_theme(owner.scope.app,theme,False);d=owner.d;select(d,0);before=snapshot(d);results=[];d.finished.connect(results.append)
    topics=help_guide_topics([('generated:defaults','Generated defaults','## Defaults\n\nGenerated reset choice.','synthetic:G39A')]);monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics);entered,release=Event(),Event()
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Generated search cancellation')
    monkeypatch.setattr(helper,'search_help_guides',held);QTest.mouseClick(d.help_button,Qt.LeftButton);g=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in g.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=g._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'defaults');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100)
        assert search.activity.active and 'Elapsed 1' in search.activity_scope.text();capture(search,theme+'-defaults-search','01_delayed_local_help')
        request(d,True);assert not results and snapshot(d)==before;release.set();wait_for(lambda:not isValid(search) or not search.isVisible());QTest.qWait(25)
        assert not results and snapshot(d)==before;g.close();capture(d,theme+'-defaults-search','02_no_reset_choice_replay')
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)


@pytest.mark.parametrize('theme',['dark','light'])
def test_advanced_audit_mixed_selection_and_exact_values(owner,theme):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme,False);d=owner.d
    QTest.mouseClick(d.advanced_audit,Qt.LeftButton,pos=QPoint(8,d.advanced_audit.height()//2));assert d.model.rowCount()==4
    audit=next(i for i in range(4) if d.model.stable_id(d.model.index(i,0))=='tag:a:legacy');select(d,audit)
    assert not d.use_shipped_fields_button.isEnabled() and not d.use_shipped_records_button.isEnabled();assert 'no shipped value' in d.selection_effect.text()
    select(d,0,Qt.ControlModifier);assert not d.use_shipped_fields_button.isEnabled();capture(d,theme+'-defaults-audit','01_mixed_audit_refusal')
    select(d,0);QTest.mouseClick(d.technical_disclosure,Qt.LeftButton);assert d.technical_details.isVisible() and 'Exact generated current' in d.technical_details.toPlainText()
    capture(d,theme+'-defaults-audit','02_extra_record_scope_and_exact_values');assert owner.snapshot.items==rows()


def test_filters_multi_selection_and_paging(qt_test_scope):
    items=tuple(replace(rows()[0],key=f'tag:{i}:description',stable_id=str(i),label=f'Generated {i:03}') for i in range(205));o=make(qt_test_scope,items);d=o.d
    assert d.model.rowCount()==200 and d.load_more.isVisible();QTest.mouseClick(d.load_more,Qt.LeftButton);assert d.model.rowCount()==205
    select(d,0);select(d,1,Qt.ControlModifier);assert len(d.selected_keys())==2 and '2 settings selected' in d.selection_summary.text()
    QTest.keyClicks(d.search,'Generated 001');assert d.model.rowCount()==1 and d.selected_keys()==('tag:1:description',)
    d.search.setFocus();QTest.keyClick(d.search,Qt.Key_A,Qt.ControlModifier);QTest.keyClick(d.search,Qt.Key_Backspace);assert len(d.selected_keys())==1 and d.model.rowCount()>=200
    d.close()


@pytest.mark.parametrize('entire',[False,True])
def test_disabled_shipped_record_returns_only_explicit_mode(qt_test_scope,entire):
    o=make(qt_test_scope,[rows()[-1]]);d=o.d;select(d,0);assert d.use_shipped_fields_button.isEnabled();request(d,entire)
    assert d.result()==QDialog.Accepted and d.restore_complete_records is entire and o.snapshot.items==(rows()[-1],)


@pytest.mark.parametrize('result',[QDialog.Accepted,QDialog.Rejected])
def test_plain_guide_settles_before_result(owner,result):
    d=owner.d;QTest.mouseClick(d.help_button,Qt.LeftButton);g=d.help_button._help_dialog;d.done(result)
    assert d.result()==result and not d.isVisible() and (not isValid(g) or not g.isVisible())


def test_empty_and_audit_only_states_do_not_create_reset_intent(qt_test_scope):
    for items in [(),(rows()[2],)]:
        o=make(qt_test_scope,items);d=o.d;assert not d.use_shipped_fields_button.isEnabled() and not d.use_shipped_records_button.isEnabled()
        results=[];d.accepted.connect(lambda:results.append(True));QTest.mouseClick(d.close_button,Qt.LeftButton);assert not results and not d.restore_complete_records
