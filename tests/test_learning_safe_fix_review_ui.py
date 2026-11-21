"""Original review with synthetic proposals;never scan or apply knowledge fixes."""
from types import SimpleNamespace as NS
from pathlib import Path
import os,pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QMessageBox
from shiboken6 import isValid,delete
from core.knowledge_curator import KnowledgeCurationReport,KnowledgeCurationChange
from test_learning_setup_export_review_ui import Reading
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.fixture
def review(qt_test_scope,monkeypatch):
    from core.paths import USER_DATA_DIR
    from core.knowledge_curator import KnowledgeCurator
    from qt_app.knowledge_maintenance import KnowledgeSafeFixReviewDialog
    from qt_app.system_knowledge_maintenance_widget import SystemKnowledgeMaintenanceWidget
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    forbidden=[];actors=[]
    def never(*a,**kw):forbidden.append(True);pytest.fail('Actual maintenance scan/apply/parent forbidden')
    for name in ('__init__','_open_safe_fix_review','_apply_safe_fixes'):
        monkeypatch.setattr(SystemKnowledgeMaintenanceWidget,name,never)
    monkeypatch.setattr(KnowledgeCurator,'apply',never)
    def make(empty=False):
        report=KnowledgeCurationReport(changes=[] if empty else [KnowledgeCurationChange('Category','Assign reviewed Category','synthetic-a','Synthetic Alpha',target_id='synthetic-category'),KnowledgeCurationChange('Meaning','Add conservative meaning','synthetic-a','Synthetic Alpha'),KnowledgeCurationChange('Meaning','Add conservative meaning','synthetic-b','Synthetic Beta')],discovery_names=[] if empty else ['synthetic-known'])
        labels={'synthetic-category':'Synthetic reviewed Category'}
        categories=NS(path_label=lambda key:labels[key]);parent=QDialog();parent._report=report;parent._task=None
        d=KnowledgeSafeFixReviewDialog(report,categories,parent);qt_test_scope.show(d,size=(980,620))
        finished=[];d.finished.connect(finished.append)
        o=NS(d=d,report=report,categories=categories,labels=labels,parent=parent,finished=finished,scope=qt_test_scope);actors.append(o);return o
    o=make();o.make=make;yield o
    assert not forbidden
    for a in reversed(actors):
        if isValid(a.d):
            for r in a.d.findChildren(Reading):r.refuse=False;r.close()
            delete(a.d)
        if isValid(a.parent):delete(a.parent)


def checks(d):return tuple(d.tree.topLevelItem(i).checkState(0) for i in range(d.tree.topLevelItemCount()))
def set_check(d,index,state):d.tree.topLevelItem(index).setCheckState(0,state)
def route(d,name):
    if name=='accept':d.accept()
    elif name=='done-accept':d.done(QDialog.Accepted)
    elif name=='reject':d.reject()
    elif name=='done-reject':d.done(QDialog.Rejected)
    elif name=='escape':QTest.keyClick(d,Qt.Key_Escape)
    else:d.close()


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_refusing_reading_restores_checked_subset_before_intent(review,marker):
    o=review;before=checks(o.d);r=Reading(o.d,marker);set_check(o.d,0,Qt.Unchecked)
    assert checks(o.d)==before and o.d.selected_tag_ids()=={'synthetic-a','synthetic-b'} and not o.finished
    r.refuse=False;r.close();o.scope.settle(2);assert checks(o.d)==before
    set_check(o.d,0,Qt.Unchecked);assert o.d.selected_tag_ids()=={'synthetic-b'}


@pytest.mark.parametrize('name',['accept','done-accept','reject','done-reject','escape','close'])
def test_reading_blocks_all_result_routes_without_replay(review,name):
    o=review;r=Reading(o.d,'collectigenLearningLibraryOwner');before=checks(o.d);route(o.d,name)
    assert not o.finished and o.d.isVisible() and checks(o.d)==before
    r.refuse=False;r.close();o.scope.settle(2);assert not o.finished
    route(o.d,name);assert o.finished==[QDialog.Accepted if name in ('accept','done-accept') else QDialog.Rejected]
    o.d.accept();o.d.reject();assert len(o.finished)==1


def test_grouped_rows_empty_selection_and_no_writer(review):
    o=review;assert o.d.tree.topLevelItemCount()==3
    assert 'Category, Meaning'==o.d.tree.topLevelItem(0).text(1)
    for i in range(3):set_check(o.d,i,Qt.Unchecked)
    assert not o.d.apply_button.isEnabled();o.d.accept();assert not o.finished
    set_check(o.d,2,Qt.Checked);assert o.d.selected_tag_ids()==set() and o.d.selected_discovery_names()=={'synthetic-known'}
    QTest.mouseClick(o.d.apply_button,Qt.LeftButton);assert o.finished==[QDialog.Accepted]


def test_empty_report_cannot_accept_but_can_cancel(review):
    o=review.make(empty=True);o.d.accept();assert not o.finished and not o.d.apply_button.isEnabled()
    o.d.reject();assert o.finished==[QDialog.Rejected]


def test_changed_row_count_cannot_apply_but_still_allows_cancellation(review):
    o=review;item=o.d.tree.takeTopLevelItem(0)
    o.d.accept();assert not o.finished
    o.d.reject();assert o.finished==[QDialog.Rejected]
    del item


def test_accepted_subset_remains_exact_after_post_result_widget_mutation(review):
    o=review;set_check(o.d,0,Qt.Unchecked);o.d.accept();assert o.finished==[QDialog.Accepted]
    o.d.tree.topLevelItem(1).setData(0,Qt.UserRole,('tag','wrong-id'))
    assert o.d.selected_tag_ids()=={'synthetic-b'} and o.d.selected_discovery_names()=={'synthetic-known'}
    o.d.accept();o.d.reject();assert o.finished==[QDialog.Accepted]


def test_real_checkbox_keyboard_and_shift_range_use_stock_behavior(review):
    o=review;d=o.d;tree=d.tree
    def click(index,mod=Qt.NoModifier):
        item=tree.topLevelItem(index);rect=tree.visualItemRect(item)
        from PySide6.QtCore import QPoint
        QTest.mouseClick(tree.viewport(),Qt.LeftButton,mod,QPoint(rect.left()+10,rect.center().y()));o.scope.settle(2)
    click(0);assert checks(d)==(Qt.Unchecked,Qt.Checked,Qt.Checked)
    click(2,Qt.ShiftModifier);assert checks(d)==(Qt.Unchecked,Qt.Unchecked,Qt.Unchecked)
    tree.setCurrentItem(tree.topLevelItem(1));tree.setFocus();QTest.keyClick(tree,Qt.Key_Space)
    assert checks(d)==(Qt.Unchecked,Qt.Checked,Qt.Unchecked)
    r=Reading(d,'collectigenLearningLibraryOwner');click(0)
    assert checks(d)==(Qt.Unchecked,Qt.Checked,Qt.Unchecked)
    r.refuse=False;r.close();assert checks(d)==(Qt.Unchecked,Qt.Checked,Qt.Unchecked)


def test_real_active_help_search_retains_subset_without_replay(review,monkeypatch):
    from threading import Event
    from core.learning_help_catalog import help_guide_topics
    from qt_app import learning_help_search as helper
    o=review;entered,release=Event(),Event()
    topics=help_guide_topics([('synthetic:safe-fix','Synthetic safe fixes','## Review\n\nSynthetic only.','synthetic:G87A')])
    def held(*a,**kw):
        entered.set();assert release.wait(10);assert not kw['should_continue']()
        raise InterruptedError('Synthetic search stopped')
    monkeypatch.setattr(helper,'search_help_guides',held)
    search=helper.LearningHelpSearchDialog(o.d,topics=topics);o.scope.show(search,size=(800,550))
    try:
        QTest.keyClicks(search.query,'review');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        before=checks(o.d);set_check(o.d,0,Qt.Unchecked);assert checks(o.d)==before and not o.finished
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());assert checks(o.d)==before
        set_check(o.d,0,Qt.Unchecked);assert o.d.selected_tag_ids()=={'synthetic-b'}
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)


@pytest.mark.parametrize('mutation',['report','report-field','fingerprint','category','row-data','row-text','parent','parent-report','parent-task'])
@pytest.mark.parametrize('when',['before','reading'])
def test_stale_review_cannot_publish_subset_and_cancel_still_works(review,monkeypatch,mutation,when):
    from qt_app import learning_help_search as helper
    o=review;d=o.d;old=helper.close_learning_libraries;seen=[];other=QDialog()
    def change():
        if mutation=='report':d.report=KnowledgeCurationReport()
        elif mutation=='report-field':o.report.changes[0].target_id='synthetic-other'
        elif mutation=='fingerprint':o.report.source_fingerprints['synthetic-source']='changed'
        elif mutation=='category':o.labels['synthetic-category']='Changed reviewed Category'
        elif mutation=='row-data':d.tree.topLevelItem(0).setData(0,Qt.UserRole,('tag','wrong-id'))
        elif mutation=='row-text':d.tree.topLevelItem(0).setText(3,'Changed exact proposal')
        elif mutation=='parent-report':o.parent._report=KnowledgeCurationReport()
        elif mutation=='parent-task':o.parent._task=object()
        else:d.setParent(other)
    if when=='before':change()
    else:
        def settle(owner):
            if owner is d and not seen:seen.append(True);change()
            return old(owner)
        monkeypatch.setattr(helper,'close_learning_libraries',settle)
    d.accept();assert not o.finished and not d.apply_button.isEnabled()
    d.reject();assert o.finished==[QDialog.Rejected]
    d.setParent(o.parent);delete(other)


def test_nested_reading_cannot_inject_result_or_replace_checked_draft(review,monkeypatch):
    from qt_app import learning_help_search as helper
    o=review;d=o.d;before=checks(d);old=helper.close_learning_libraries;seen=[]
    def settle(owner):
        if owner is d and not seen:
            seen.append(True);set_check(d,1,Qt.Unchecked);d.accept();d.reject();assert not o.finished and checks(d)==before
        return old(owner)
    monkeypatch.setattr(helper,'close_learning_libraries',settle);set_check(d,0,Qt.Unchecked)
    assert checks(d)==(Qt.Unchecked,Qt.Checked,Qt.Checked) and not o.finished


@pytest.mark.parametrize('failed_save',[False,True])
def test_real_notes_preserve_checked_subset_until_explicit_retry(review,library,monkeypatch,failed_save):
    from qt_app import learning_help_search as helper
    o=review;d=o.d;lib=helper.show_learning_library(d,context='tag-category-change')
    wait_for(lambda:lib._task is None and lib._reader is not None);lib._reader.close()
    QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic independent safe-fix reading note')
    saved=library[0].save_note;monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
    if failed_save:
        def fail(*a,**kw):raise OSError('Synthetic independent note save unavailable')
        monkeypatch.setattr(library[0],'save_note',fail);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    before=checks(d);set_check(d,0,Qt.Unchecked);d.accept()
    assert checks(d)==before and lib._note_dirty() and not o.finished
    monkeypatch.setattr(library[0],'save_note',saved);QTest.mouseClick(lib.save_note_button,Qt.LeftButton)
    wait_for(lambda:lib._task is None and not lib._note_dirty());lib.close();o.scope.settle(2)
    assert checks(d)==before and not o.finished
    set_check(d,0,Qt.Unchecked);assert d.selected_tag_ids()=={'synthetic-b'}


@pytest.mark.parametrize('theme',['light','dark'])
def test_safe_fix_visible_source_states(review,theme,guided_source_font):
    from qt_app.theme import apply_theme
    from PySide6.QtWidgets import QApplication
    apply_theme(QApplication.instance(),theme);o=review;d=o.d;group=theme+'-safe-fix'
    capture(d,group,'01_exact_review')
    r=Reading(d,'collectigenLearningLibraryOwner');set_check(d,0,Qt.Unchecked)
    assert d.selected_tag_ids()=={'synthetic-a','synthetic-b'};capture(d,group,'02_refused_subset')
    r.refuse=False;r.close()
    for i in range(3):set_check(d,i,Qt.Unchecked)
    assert not d.apply_button.isEnabled();capture(d,group,'03_empty_subset')
    o.report.changes[0].detail='Synthetic changed proposal';d.accept();assert not o.finished
    # Selection is already empty;attempt a fresh choice to detect stale source.
    set_check(d,0,Qt.Checked);assert not d.apply_button.isEnabled();capture(d,group,'04_stale_report')
