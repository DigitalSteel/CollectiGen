"""Repair reading and detached proposal; fresh source fixtures, no native Root/Reader."""
import json
from pathlib import Path
from threading import Event

import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QPushButton,QMessageBox
from shiboken6 import isValid

from qt_app import automation_page as ui
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_rule_intent_ui import reading
from test_projection_rule_repair import _repair_service


def make(scope,tmp_path):
    root=tmp_path/'repair';root.mkdir()
    svc,repo,knowledge,user,kpath=_repair_service(root,include_system=True)
    d=scope.show(ui.ProjectionRuleRepairDialog(svc.review().candidates),size=(1000,760))
    assert d.rules.topLevelItemCount()==2
    return d,svc,repo,knowledge,user,kpath


def state(d):
    return (d.selected_ids(),d.rules.currentItem().data(0,Qt.UserRole),d.detail.toPlainText(),
            d._completing,d._proposal_completed,d._accepted_ids)


def test_exact_repair_context_preserves_previous_cohort():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    data=json.loads(Path('resources/learning/bundled_topics.json').read_text(encoding='utf-8'))
    article=next(a for a in data['topics'] if a['topic_id']=='learning:automation-projection-repair')
    assert article['body']==SECTION_HELP['automation-projection-repair']
    assert LEARNING_CONTEXT_TOPICS['automation-projection-repair']==article['topic_id']
    for text in ['Repair Checked Rules','Save Note','normalized serialization','already closed','immutable','Native/enrolled','before state','at least two']:assert text in article['body']


@pytest.mark.parametrize('theme',['dark','light'])
def test_help_find_return_preserves_checks_proof_and_stores(qt_test_scope,library,tmp_path,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,svc,repo,knowledge,user,kpath=make(qt_test_scope,tmp_path)
    original=(user.read_bytes(),kpath.read_bytes());capture(d,theme,'01_repair_review')
    first=d.rules.topLevelItem(0);d.rules.setCurrentItem(first);d.rules.setFocus();QTest.keyClick(d.rules,Qt.Key_Space)
    last=d.rules.topLevelItem(1);QTest.keyClick(d.rules,Qt.Key_Down);assert d.rules.currentItem() is last
    assert first.checkState(0)==Qt.Unchecked and len(d.selected_ids())==1
    before=state(d);capture(d,theme,'02_checked_scope_and_selected_proof')
    d.activateWindow();d.rules.setFocus();QTest.keyClick(d,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None)
    capture(d.help_button._help_dialog,theme,'03_focused_repair_guide')
    guide,lib=reading(d,library);assert lib._context=='automation-projection-repair';reader=lib._reader
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'Interrupted');QTest.keyClick(reader.find_text,Qt.Key_Return)
    assert 'Match ' in reader.find_status.text();capture(reader,theme,'04_find_interrupted_recovery')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton)
    wait_for(lambda:not isValid(reader) or not reader.isVisible());lib.close();guide.close()
    assert state(d)==before and (user.read_bytes(),kpath.read_bytes())==original
    QTest.mouseClick(d.apply_button,Qt.LeftButton);assert d.result()==QDialog.Accepted and d.selected_ids()==before[0]
    assert (user.read_bytes(),kpath.read_bytes())==original


@pytest.mark.parametrize('route',['apply','accept','done','reject','close','escape'])
def test_note_veto_precedes_validation_or_result(qt_test_scope,library,tmp_path,monkeypatch,route):
    d,*_=make(qt_test_scope,tmp_path);finished=[];information=[];d.finished.connect(finished.append)
    for i in range(d.rules.topLevelItemCount()):d.rules.topLevelItem(i).setCheckState(0,Qt.Unchecked)
    guide,lib=reading(d,library);lib._reader.close();lib.note.setPlainText('Synthetic repair note');before=state(d)
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    monkeypatch.setattr(ui.QMessageBox,'information',lambda *a,**k:information.append(a[1]))
    if route=='apply':QTest.mouseClick(d.apply_button,Qt.LeftButton)
    elif route=='done':d.done(QDialog.Accepted)
    elif route=='escape':d.activateWindow();QTest.keyClick(d,Qt.Key_Escape)
    else:getattr(d,route)()
    assert d.isVisible() and state(d)==before and not finished and not information
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);assert not lib._note_dirty() and not finished
    d.done(QDialog.Accepted);assert not finished and information==['Choose rules to repair']
    d.rules.topLevelItem(0).setCheckState(0,Qt.Checked);QTest.mouseClick(d.apply_button,Qt.LeftButton)
    assert finished==[QDialog.Accepted] and len(d.selected_ids())==1


@pytest.mark.parametrize('route',['apply','accept','done'])
def test_accepted_ids_are_detached_and_delivered_once(qt_test_scope,tmp_path,route):
    d,svc,repo,knowledge,user,kpath=make(qt_test_scope,tmp_path);finished=[];before=d.selected_ids();original=(user.read_bytes(),kpath.read_bytes());d.finished.connect(finished.append)
    if route=='apply':QTest.mouseClick(d.apply_button,Qt.LeftButton)
    elif route=='done':d.done(QDialog.Accepted)
    else:d.accept()
    d.rules.topLevelItem(0).setCheckState(0,Qt.Unchecked);d.accept();d.reject();d.done(QDialog.Accepted)
    assert d.selected_ids()==before and finished==[QDialog.Accepted] and d._proposal_completed
    assert (user.read_bytes(),kpath.read_bytes())==original


@pytest.mark.parametrize('theme',['dark','light'])
def test_failed_note_and_delayed_search_need_deliberate_retry(qt_test_scope,library,tmp_path,monkeypatch,theme):
    import qt_app.learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,*_=make(qt_test_scope,tmp_path);finished=[];d.finished.connect(finished.append)
    guide,lib=reading(d,library);lib._reader.close();lib.note.setPlainText('Synthetic repair note');original=library[0].save_note
    monkeypatch.setattr(library[0],'save_note',lambda *a,**k:(_ for _ in ()).throw(ValueError('Synthetic note failure')))
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    before=state(d);d.accept();assert state(d)==before and not finished;capture(lib,theme+'-reading','01_failed_note_retained')
    monkeypatch.setattr(library[0],'save_note',original);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);lib.close()
    entered,release=Event(),Event();topics=help_guide_topics([('synthetic:repair','Synthetic repair','## Repair\n\nReview.','synthetic:G24D1')])
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Synthetic physical search return')
    monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics);monkeypatch.setattr(helper,'search_help_guides',held)
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'Repair');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        QTest.qWait(1100);before=state(d);d.accept();assert state(d)==before and not finished
        capture(search,theme+'-reading','02_waiting_for_physical_search_return')
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());assert not finished
        QTest.mouseClick(d.apply_button,Qt.LeftButton);assert finished==[QDialog.Accepted]
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)


@pytest.mark.parametrize('theme',['dark','light'])
def test_page_reading_handoff_and_verified_saved_result(qt_test_scope,library,tmp_path,monkeypatch,theme):
    from test_automation_ownership import _page
    from qt_app.theme import apply_theme
    defaults=tmp_path/'defaults';defaults.mkdir()
    for name in ['automation_rules','categories','relationships','conflicts','modifiers','concepts']:(defaults/(name+'.json')).write_text('{}',encoding='utf-8')
    monkeypatch.setattr(ui,'DEFAULTS_DIR',defaults);apply_theme(qt_test_scope.app,theme,False)
    app,page,state_obj=_page(monkeypatch,tmp_path);qt_test_scope.show(page,size=(1100,900))
    generated=tmp_path/'generated';generated.mkdir()
    svc,repo,knowledge,user,kpath=_repair_service(generated,include_system=True)
    page.repository=repo;page.state.knowledge=knowledge;page.projection_repairs=svc;page.refresh()
    original=(user.read_bytes(),kpath.read_bytes());choices=[];errors=[]
    def drive():
        d=QApplication.activeModalWidget()
        try:
            assert isinstance(d,ui.ProjectionRuleRepairDialog)
            d.rules.topLevelItem(0).setCheckState(0,Qt.Unchecked);choices.append(d.selected_ids());assert len(choices[0])==1
            guide,lib=reading(d,library);lib._reader.close();lib.close();guide.close()
            capture(d,theme+'-page','01_review_before_parent_handoff');QTest.mouseClick(d.apply_button,Qt.LeftButton)
        except BaseException as exc:
            errors.append(exc)
            if d:d.reject()
    QTimer.singleShot(20,drive);QTest.mouseClick(page.projection_repair_review,Qt.LeftButton);assert not errors,errors
    from core.projection_rule_repair import REPAIR_KIND
    op=svc.journal.latest(kind=REPAIR_KIND);assert op.status=='complete' and op.metadata['rules_repaired']==1
    assert user.read_bytes()==original[0] and kpath.read_bytes()!=original[1]
    assert 'Repaired 1' in page.header.status.text();capture(page,theme+'-page','02_parent_verified_saved_result')
