"""Generated report and fake handoff only; no catalog/editor/native construction."""
from dataclasses import replace
from pathlib import Path
from threading import Event
import json
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QPushButton,QApplication,QMessageBox
from shiboken6 import isValid
from core.category_base_discovery import CategoryBaseDiscoveryReport,CategoryBaseDiscoveryService
from qt_app import category_base_discovery_dialog as ui,modal_feedback
from test_category_base_discovery_ui import _report
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_rule_intent_ui import reading


@pytest.fixture
def safe(monkeypatch):
    hosts=[];sent=[]
    def host(_):hosts.append(True);return lambda **kw:sent.append(kw)
    monkeypatch.setattr(modal_feedback,'_feedback_host',host)
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    def forbidden(*a,**k):pytest.fail('Actual catalog discovery is excluded')
    monkeypatch.setattr(CategoryBaseDiscoveryService,'__init__',forbidden)
    return hosts,sent


def report():
    r=_report();new=replace(r.candidates[0],category_id='new',category='New target',category_path='Generated → New target',target_id='new',target='new_target',effective_target_unchanged=False,after='Proposed canonical Category Base would change the effective target to new_target; requires explicit review.',downstream_effects=('Would establish a new inherited Category Base target for members without a Tag-specific Broader Tag.',)+r.candidates[0].downstream_effects[1:])
    return replace(r,candidates=r.candidates+(new,),bounded_candidates=4)


def show(scope,empty=False):
    r=CategoryBaseDiscoveryReport((),0,0,0) if empty else report()
    return scope.show(ui.CategoryBaseDiscoveryDialog(r),size=(1160,760))


def select(d,row):
    index=d.model.index(row,0);d.results.scrollTo(index)
    QTest.mouseClick(d.results.viewport(),Qt.LeftButton,pos=d.results.visualRect(index).center())
    assert d.results.currentIndex().row()==row


def finish_note(lib):
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);assert not lib._note_dirty()


def test_exact_discovery_guide_and_unchanged_report_authority():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    j=json.loads(Path('resources/learning/bundled_topics.json').read_bytes());t=next(t for t in j['topics'] if t['topic_id']=='learning:category-base-discovery')
    assert SECTION_HELP['category-base-discovery']==t['body'] and LEARNING_CONTEXT_TOPICS['category-base-discovery']==t['topic_id']
    for text in ['A Category Base is a reusable inherited Tag target', 'Save Note','Direct members only','descendant','10,000','1,000','Apply Proposed Base Tag','Reading guidance changes no Image Knowledge']:
        assert text in t['body']
    r=report();assert [c.independently_safe for c in r.candidates]==[True,False,False]


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('row',[0,1,2])
def test_visible_reading_and_exact_candidate_handoff(qt_test_scope,library,safe,theme,row):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d=show(qt_test_scope);r=d.report
    group=theme+'-'+str(row);capture(d,group,'01_report_scope')
    assert d.selected_candidate() is None and d._selected_category_id==''
    select(d,row);candidate=r.candidates[row];before=(d.model.stable_id(d.results.currentIndex()),d.detail.toPlainText(),d.summary.text())
    assert d.open_button.isEnabled() and ('Held' in d.open_button.text())==(row!=0)
    capture(d,group,'02_selected_candidate')
    d.detail.verticalScrollBar().setFocus();QTest.keyClick(d.detail.verticalScrollBar(),Qt.Key_End)
    assert d.detail.verticalScrollBar().value()==d.detail.verticalScrollBar().maximum()
    capture(d,group,'03_downstream_extent')
    d.activateWindow();d.results.setFocus();QTest.keyClick(d,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None);capture(d.help_button._help_dialog,group,'03_exact_discovery_help')
    guide,lib=reading(d,library);assert lib._context=='category-base-discovery';reader=lib._reader
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'Direct members');QTest.keyClick(reader.find_text,Qt.Key_Return)
    assert 'Match ' in reader.find_status.text();capture(reader,group,'04_find_scope')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton)
    wait_for(lambda:not isValid(reader) or not reader.isVisible());lib.close();guide.close()
    assert (d.model.stable_id(d.results.currentIndex()),d.detail.toPlainText(),d.summary.text())==before and d.report is r
    finished=[];consumed=[];d.finished.connect(finished.append);d.accepted.connect(lambda:consumed.append(d.selected_candidate().handoff_scope()))
    QTest.mouseClick(d.open_button,Qt.LeftButton)
    assert finished==[QDialog.Accepted] and consumed==[candidate.handoff_scope()] and d.selected_candidate() is candidate
    d.accept();d.reject();d._open_selected();assert finished==[QDialog.Accepted] and len(consumed)==1 and not any(safe)


@pytest.mark.parametrize('route',['open','double-click','feedback','accept','done','reject','close','escape'])
def test_reading_refusal_precedes_selection_feedback_and_completion(qt_test_scope,library,safe,route):
    d=show(qt_test_scope);select(d,1);guide,lib=reading(d,library);lib._reader.close();lib.note.setPlainText('Generated scope note')
    finished=[];d.finished.connect(finished.append)
    if route=='open':QTest.mouseClick(d.open_button,Qt.LeftButton)
    elif route=='double-click':QTest.mouseDClick(d.results.viewport(),Qt.LeftButton,pos=d.results.visualRect(d.results.currentIndex()).center())
    elif route=='feedback':QTest.mouseClick(d._feedback_button,Qt.LeftButton)
    elif route=='done':d.done(QDialog.Accepted)
    elif route=='escape':d.activateWindow();QTest.keyClick(d,Qt.Key_Escape)
    else:getattr(d,route)()
    assert d.isVisible() and not finished and d.selected_candidate() is None and d._selected_category_id=='' and not any(safe)
    finish_note(lib);assert not finished and d.selected_candidate() is None
    lib.close();guide.close();QTest.mouseClick(d.open_button,Qt.LeftButton)
    assert finished==[QDialog.Accepted] and d.selected_candidate().category_id=='animal'


@pytest.mark.parametrize('theme',['dark','light'])
def test_empty_and_explicit_close_deliver_no_candidate(qt_test_scope,safe,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d=show(qt_test_scope,True);finished=[];d.finished.connect(finished.append)
    assert not d.open_button.isEnabled() and d.model.total_count==0 and 'Close to return to discovery' in d.detail.toPlainText()
    capture(d,theme+'-empty','01_empty_report')
    d.accept();d.done(QDialog.Accepted);assert not finished and d.selected_candidate() is None
    QTest.mouseClick(d.close_button,Qt.LeftButton);assert finished==[QDialog.Rejected] and d.selected_candidate() is None and not any(safe)
    other=show(qt_test_scope);select(other,0);QTest.mouseClick(other.close_button,Qt.LeftButton);assert other.selected_candidate() is None


def test_double_click_delivers_exact_held_candidate_once(qt_test_scope,safe):
    d=show(qt_test_scope);select(d,1);finished=[];d.finished.connect(finished.append)
    QTest.mouseDClick(d.results.viewport(),Qt.LeftButton,pos=d.results.visualRect(d.results.currentIndex()).center())
    assert finished==[QDialog.Accepted] and d.selected_candidate().category_id=='animal';d._open_selected();assert len(finished)==1


def test_failed_note_save_requires_deliberate_retry(qt_test_scope,library,monkeypatch,safe):
    d=show(qt_test_scope);select(d,2);guide,lib=reading(d,library);lib._reader.close();lib.note.setPlainText('Generated new-target note')
    original=library[0].save_note
    monkeypatch.setattr(library[0],'save_note',lambda *a,**k:(_ for _ in ()).throw(ValueError('Generated note refusal')))
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    QTest.mouseClick(d.open_button,Qt.LeftButton);assert lib._note_dirty() and d.selected_candidate() is None
    monkeypatch.setattr(library[0],'save_note',original);finish_note(lib);lib.close();guide.close();assert d.selected_candidate() is None
    QTest.mouseClick(d.open_button,Qt.LeftButton);assert d.result()==QDialog.Accepted and d.selected_candidate().category_id=='new'


@pytest.mark.parametrize('theme',['dark','light'])
def test_physical_guide_search_refuses_then_returns_without_replay(qt_test_scope,library,monkeypatch,safe,theme):
    import qt_app.learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False)
    d=show(qt_test_scope);select(d,0);guide,lib=reading(d,library);lib._reader.close();lib.close()
    entered,release=Event(),Event();topics=help_guide_topics([('synthetic:category','Generated category','## Category\n\nReview.','synthetic:G27A')])
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Generated search return')
    monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics);monkeypatch.setattr(helper,'search_help_guides',held)
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'Category');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        QTest.qWait(1100)
        assert 'Elapsed 1' in search.activity_scope.text() and search.activity.active
        capture(search,theme+'-search','01_delayed_local_guide_search')
        QTest.mouseClick(d.open_button,Qt.LeftButton);assert d.selected_candidate() is None and d.isVisible()
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());assert d.selected_candidate() is None
        capture(d,theme+'-search','02_returned_without_handoff')
        QTest.mouseClick(d.open_button,Qt.LeftButton);assert d.result()==QDialog.Accepted and d.selected_candidate().category_id=='hair'
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)


def test_feedback_retains_report_and_exact_workflow(qt_test_scope,safe):
    d=show(qt_test_scope);select(d,2);before=d.detail.toPlainText()
    QTest.mouseClick(d._feedback_button,Qt.LeftButton)
    assert len(safe[0])==len(safe[1])==1 and safe[1][0]['origin'] is d and safe[1][0]['modal_workflow']=='Review Category Base discovery'
    assert d.detail.toPlainText()==before and d.selected_candidate() is None
    QTest.mouseClick(d.close_button,Qt.LeftButton)
