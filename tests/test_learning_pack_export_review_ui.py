"""Fabricated complete Pack plans;never plan/export/import or choose a destination."""
from pathlib import Path
from types import SimpleNamespace as NS
import os,copy
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QMessageBox,QFileDialog
from shiboken6 import isValid,delete

from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_setup_export_review_ui import Reading
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.fixture
def export_review(qt_test_scope,monkeypatch):
    from core.paths import USER_DATA_DIR
    from core.knowledge_pack import KnowledgePackExportPlan,KnowledgePackContentFinding,KnowledgePackRuleEffect
    from qt_app import knowledge_pack_dialog as module
    from qt_app import knowledge_pack_actions as actions
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    forbidden=[];actors=[]
    def never(*a,**kw):forbidden.append(True);pytest.fail('Actual pack planner/export/import/destination forbidden')
    for name in ('plan_knowledge_pack_export','plan_knowledge_pack_import','export_knowledge_pack','import_knowledge_pack'):
        monkeypatch.setattr(actions,name,never)
    monkeypatch.setattr(QFileDialog,'getSaveFileName',never);monkeypatch.setattr(QFileDialog,'getOpenFileName',never)
    def make(empty=False,blocked=False,large=False):
        findings=tuple(KnowledgePackContentFinding('fixture-'+str(i),'Synthetic content '+str(i),'explicit','Synthetic conservative Explicit boundary') for i in range(205 if large else 2))
        effects=(KnowledgePackRuleEffect('fixture-rule','Synthetic reviewed rule','Include rule','Synthetic complete-pack rule consequence'),)
        if empty:findings=();effects=()
        plan=KnowledgePackExportPlan('synthetic-authority','explicit',(('tags',0 if empty else 205 if large else 2),),findings,effects,('Synthetic unresolved export issue',) if blocked else ())
        parent=QDialog();d=module.KnowledgePackExportDialog(plan,parent);qt_test_scope.show(d,size=(1080,680));finished=[];d.finished.connect(finished.append)
        o=NS(d=d,plan=plan,parent=parent,scope=qt_test_scope,finished=finished);actors.append(o);return o
    o=make();o.make=make;yield o
    assert not forbidden
    for a in reversed(actors):
        if isValid(a.d):
            for r in a.d.findChildren(Reading):r.refuse=False;r.close()
            delete(a.d)
        if isValid(a.parent):delete(a.parent)


def route(o,kind):
    d=o.d
    if kind=='export':QTest.mouseClick(d.export_button,Qt.LeftButton)
    elif kind=='accept':d.accept()
    elif kind=='done-accept':d.done(QDialog.Accepted)
    elif kind=='reject':d.reject()
    elif kind=='done-reject':d.done(QDialog.Rejected)
    elif kind=='escape':QTest.keyClick(d,Qt.Key_Escape)
    else:d.close()


@pytest.mark.parametrize('kind',['export','accept','done-accept','reject','done-reject','escape','close'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_all_results_settle_reading_before_once_only_completion(export_review,kind,marker):
    o=export_review;before=copy.deepcopy(o.plan);r=Reading(o.d,marker);route(o,kind)
    assert not o.finished and o.d.isVisible() and o.d.plan==before
    r.refuse=False;r.close();o.scope.settle(2);assert not o.finished
    route(o,kind);assert o.finished==[QDialog.Accepted if kind in ('export','accept','done-accept') else QDialog.Rejected]
    o.d.accept();o.d.reject();assert len(o.finished)==1


@pytest.mark.parametrize('kind',['empty','blocked'])
def test_disabled_plan_cannot_accept_through_direct_result(export_review,kind):
    o=export_review.make(empty=kind=='empty',blocked=kind=='blocked')
    assert not o.d.export_button.isEnabled();o.d.accept();o.d.done(QDialog.Accepted)
    assert not o.finished;o.d.reject();assert o.finished==[QDialog.Rejected]


@pytest.mark.parametrize('mutation',['plan','fingerprint','boundary','summary','issues','findings','effect','model','binding','headers','rows','parent'])
@pytest.mark.parametrize('when',['before','reading'])
def test_review_source_drift_refuses_accept_but_cancel_can_close(export_review,monkeypatch,mutation,when):
    from qt_app import learning_help_search as helper
    from qt_app.components import IncrementalResultModel
    o=export_review;d=o.d;old=helper.close_learning_libraries;seen=[];other=QDialog()
    def change():
        if mutation=='plan':d.plan=copy.deepcopy(o.plan)
        elif mutation=='fingerprint':object.__setattr__(o.plan,'authority_fingerprint','changed')
        elif mutation=='boundary':object.__setattr__(o.plan,'content_rating_boundary','general')
        elif mutation=='summary':object.__setattr__(o.plan,'summary',(('tags',4),))
        elif mutation=='issues':object.__setattr__(o.plan,'issues',('changed issue',))
        elif mutation=='findings':object.__setattr__(o.plan.content_findings[0],'basis','Changed displayed basis')
        elif mutation=='effect':object.__setattr__(o.plan.rule_effects[0],'consequence','Changed reviewed consequence')
        elif mutation=='model':d.model=IncrementalResultModel(('Different',),parent=d)
        elif mutation=='binding':d.table.setModel(IncrementalResultModel(('Different',),parent=d))
        elif mutation=='headers':d.model.headers=('Changed',)
        elif mutation=='rows':d.model.set_rows([])
        else:d.setParent(other)
    if when=='before':change()
    else:
        def settle(owner):
            if owner is d and not seen:seen.append(True);change()
            return old(owner)
        monkeypatch.setattr(helper,'close_learning_libraries',settle)
    d.accept();assert not o.finished and not d.export_button.isEnabled()
    d.reject();assert o.finished==[QDialog.Rejected];d.setParent(o.parent);delete(other)


def test_reading_reentry_cannot_inject_a_result(export_review,monkeypatch):
    from qt_app import learning_help_search as helper
    o=export_review;old=helper.close_learning_libraries;seen=[]
    def settle(owner):
        if owner is o.d and not seen:
            seen.append(True);o.d.accept();o.d.reject();assert not o.finished
        return old(owner)
    monkeypatch.setattr(helper,'close_learning_libraries',settle);o.d.accept();assert o.finished==[QDialog.Accepted]


def test_reading_error_holds_effect_and_allows_deliberate_retry(export_review,monkeypatch):
    from qt_app import learning_help_search as helper
    o=export_review;old=helper.close_learning_libraries
    def fail(*a,**kw):raise RuntimeError('Synthetic reading error')
    monkeypatch.setattr(helper,'close_learning_libraries',fail);o.d.accept()
    assert not o.finished and not o.d._export_review_busy
    monkeypatch.setattr(helper,'close_learning_libraries',old);assert not o.finished
    o.d.accept();assert o.finished==[QDialog.Accepted]


def test_real_paging_and_details_do_not_change_complete_pack_scope(export_review):
    o=export_review.make(large=True);d=o.d;assert d.model.loaded_count==200 and d.model.total_count==206
    index=d.model.index(1,0);QTest.mouseClick(d.table.viewport(),Qt.LeftButton,pos=d.table.visualRect(index).center())
    assert 'Synthetic content 1' in d.selected_details.toPlainText()
    QTest.mouseClick(d.load_more,Qt.LeftButton);assert d.model.loaded_count==206 and not d.load_more.isVisible()
    assert d.plan is o.plan and d.plan.summary_dict()=={'tags':205}
    QTest.mouseClick(d.export_button,Qt.LeftButton);assert o.finished==[QDialog.Accepted]


def test_stale_notice_survives_readonly_paging(export_review):
    o=export_review.make(large=True);d=o.d;d.plan=copy.deepcopy(d.plan);d.accept()
    assert not o.finished and 'Review changed' in d.result_status.text()
    QTest.mouseClick(d.load_more,Qt.LeftButton)
    assert 'Review changed' in d.result_status.text() and not d.export_button.isEnabled()


@pytest.mark.parametrize('failed_save',[False,True])
def test_real_independent_note_refusal_blocks_approval_until_explicit_retry(export_review,library,monkeypatch,failed_save):
    from qt_app import learning_help_search as helper
    o=export_review;lib=helper.show_learning_library(o.d,context='future-defaults-review')
    wait_for(lambda:lib._task is None and lib._reader is not None);lib._reader.close()
    QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic pack review note')
    saved=library[0].save_note;monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
    if failed_save:
        def fail(*a,**kw):raise OSError('Synthetic note save unavailable')
        monkeypatch.setattr(library[0],'save_note',fail);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    QTest.mouseClick(o.d.export_button,Qt.LeftButton);assert lib._note_dirty() and not o.finished
    monkeypatch.setattr(library[0],'save_note',saved);QTest.mouseClick(lib.save_note_button,Qt.LeftButton)
    wait_for(lambda:lib._task is None and not lib._note_dirty());lib.close();o.scope.settle(2);assert not o.finished
    QTest.mouseClick(o.d.export_button,Qt.LeftButton);assert o.finished==[QDialog.Accepted]


def test_real_active_search_drains_without_replaying_export(export_review,monkeypatch):
    from threading import Event
    from core.learning_help_catalog import help_guide_topics
    from qt_app import learning_help_search as helper
    o=export_review;entered,release=Event(),Event()
    topics=help_guide_topics([('synthetic:pack','Synthetic Pack','## Review\n\nSynthetic only.','synthetic:G89A')])
    def held(*a,**kw):
        entered.set();assert release.wait(10);assert not kw['should_continue']();raise InterruptedError('Synthetic stopped')
    monkeypatch.setattr(helper,'search_help_guides',held);search=helper.LearningHelpSearchDialog(o.d,topics=topics);o.scope.show(search,size=(800,550))
    try:
        QTest.keyClicks(search.query,'review');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        o.d.accept();assert not o.finished;release.set();wait_for(lambda:not isValid(search) or not search.isVisible())
        assert not o.finished;o.d.accept();assert o.finished==[QDialog.Accepted]
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)


@pytest.mark.parametrize('theme',['light','dark'])
def test_export_guard_source_states(export_review,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=export_review;apply_theme(o.scope.app,theme);group=theme+'-pack-export'
    capture(o.d,group,'01_complete_review');r=Reading(o.d,'collectigenLearningLibraryOwner');o.d.accept()
    capture(o.d,group,'02_refused_export');r.refuse=False;r.close()
    empty=o.make(empty=True);empty.d.accept();capture(empty.d,group,'03_empty')
    stale=o.make();stale.d.plan=copy.deepcopy(stale.d.plan);stale.d.accept();capture(stale.d,group,'04_stale')
    paged=o.make(large=True);paged.d.plan=copy.deepcopy(paged.d.plan);paged.d.accept()
    QTest.mouseClick(paged.d.load_more,Qt.LeftButton);assert 'Review changed' in paged.d.result_status.text()
    capture(paged.d,group,'05_stale_after_paging')
