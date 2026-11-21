"""Original Category chooser and isolated reading;no membership transaction."""
from types import SimpleNamespace as NS
from pathlib import Path
import os,pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QPushButton,QMessageBox
from shiboken6 import delete,isValid
from test_learning_setup_export_review_ui import Reading,read,scroll
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.fixture
def owner(qt_test_scope,monkeypatch):
    from core.paths import USER_DATA_DIR
    from qt_app import knowledge_page as ui
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    actors=[];forbidden_calls=[]
    def forbidden(*a,**kw):forbidden_calls.append(True);pytest.fail('Actual page/category transaction forbidden')
    for name in ('__init__','_change_chip_tag_categories','_choose_tag_category_change','change_selected_tag_categories'):
        monkeypatch.setattr(ui.KnowledgePage,name,forbidden)
    def make(count=2,empty_choices=False,same=False,fallback=False):
        choices=[] if empty_choices else [('first','Synthetic First'),('second','Synthetic Second'),('third','Synthetic Third')]
        records=tuple(NS(id=f'synthetic-{i}',display=f'Synthetic Tag {i}',category='first' if same or i%2==0 else 'second') for i in range(count))
        categories=NS(choices=lambda:choices[:],path_label=lambda key:dict(choices).get(key,'Unavailable Category '+key))
        if fallback:
            del categories.choices;categories.all_categories=lambda:[NS(id=key) for key,label in choices]
        d=ui.TagCategoryChangeDialog(records,categories);qt_test_scope.show(d,size=(920,460));finished=[];d.finished.connect(finished.append)
        o=NS(d=d,records=records,choices=choices,categories=categories,finished=finished,scope=qt_test_scope);actors.append(o);return o
    o=make();o.make=make;yield o
    assert not forbidden_calls
    for actor in reversed(actors):
        if isValid(actor.d):
            for r in actor.d.findChildren(Reading):r.refuse=False;r.close()
            delete(actor.d)


def click(button):assert button.isEnabled();QTest.qWait(1);QTest.mouseClick(button,Qt.LeftButton)


def test_existing_destination_and_fixed_batch_have_one_result(owner):
    o=owner;d=o.d;d.category.setCurrentIndex(2)
    assert d.target_category_id()=='third' and '2 of 2 selected' in d.preview.text()
    click(d.stage_button);d.accept();assert o.finished==[QDialog.Accepted]
    assert tuple(r.category for r in o.records)==('first','second')


@pytest.mark.parametrize('action',['text','index','accept','done','reject','escape','close'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_reading_refusal_restores_text_index_and_remembered_fallback_without_replay(owner,action,marker):
    o=owner;d=o.d;before=d._move_draft();preview=d.preview.text();r=Reading(d,marker)
    if action=='text':d.category.lineEdit().setText('Synthetic Th')
    elif action=='index':d.category.setCurrentIndex(2)
    elif action=='accept':d.accept()
    elif action=='done':d.done(QDialog.Accepted)
    elif action=='reject':d.reject()
    elif action=='escape':QTest.keyClick(d,Qt.Key_Escape)
    else:d.close()
    assert d._move_draft()==before and d.preview.text()==preview and not o.finished
    r.refuse=False;r.close();o.scope.settle(2)
    assert d._move_draft()==before and not o.finished


def test_typed_filter_is_not_a_destination_and_committed_choice_can_apply(owner):
    d=owner.d;d.category.lineEdit().setText('does not exist')
    assert d.target_category_id()=='first' and not d.stage_button.isEnabled()
    d.accept();assert not owner.finished
    d.category.setCurrentIndex(2);assert d.stage_button.isEnabled() and d.target_category_id()=='third'
    click(d.stage_button);assert owner.finished==[QDialog.Accepted]


def test_refused_index_cannot_retarget_later_editing_finished_or_escape(owner):
    d=owner.d;r=Reading(d,'collectigenLearningLibraryOwner');before=d._move_draft();d.category.setCurrentIndex(2)
    assert d.category._last_valid_index==before[2]
    r.refuse=False;r.close();d.category._restore_valid_choice();QTest.keyClick(d.category,Qt.Key_Escape)
    assert d._move_draft()==before and not owner.finished


@pytest.mark.parametrize('kind',['same','empty','no-records'])
def test_noop_or_empty_target_cannot_return_apply(owner,kind):
    o=owner.make(count=0 if kind=='no-records' else 2,same=kind=='same',empty_choices=kind=='empty');d=o.d
    assert not d.stage_button.isEnabled();d.accept();assert not o.finished
    d.reject();assert o.finished==[QDialog.Rejected]


@pytest.mark.parametrize('mutation',['record','records','choices','categories','label','parent'])
def test_source_drift_refuses_apply_and_keeps_cancel_available(owner,mutation):
    o=owner;d=o.d;parent=None
    if mutation=='record':o.records[0].category='third'
    elif mutation=='records':d.records=tuple(reversed(d.records))
    elif mutation=='choices':o.choices.pop()
    elif mutation=='categories':d.categories=NS(choices=lambda:o.choices,path_label=lambda key:'Changed')
    elif mutation=='label':o.choices[0]=('first','Changed Category path')
    else:parent=QDialog();d.setParent(parent)
    d.accept();assert not o.finished and d._move_hold and not d.stage_button.isEnabled()
    d.reject();assert o.finished==[QDialog.Rejected]
    if parent is not None:d.setParent(None);delete(parent)


@pytest.mark.parametrize('mutation',['source','reentry'])
def test_nested_reading_cannot_apply_stale_choice_or_deliver_nested_result(owner,monkeypatch,mutation):
    from qt_app import learning_help_search as helper
    o=owner;d=o.d;old=helper.close_learning_libraries;seen=[]
    def settle(parent):
        if parent is d and not seen:
            seen.append(True)
            if mutation=='source':o.records[0].display='Changed selected Tag'
            else:d.reject();d.category.setCurrentIndex(1)
        return old(parent)
    monkeypatch.setattr(helper,'close_learning_libraries',settle);d.category.setCurrentIndex(2)
    assert not o.finished
    if mutation=='source':assert d._move_hold and d.target_category_id()=='first'
    else:assert d.target_category_id()=='third' and d.stage_button.isEnabled()


@pytest.mark.parametrize('failed_save',[False,True])
def test_real_notes_hold_destination_until_deliberate_retry(owner,library,monkeypatch,failed_save):
    from qt_app import learning_help_search as helper
    o=owner;d=o.d;lib=helper.show_learning_library(d,context='tag-category-change');wait_for(lambda:lib._task is None and lib._reader is not None)
    lib._reader.close();click(lib.notes_button);QTest.keyClicks(lib.note,'Synthetic independent Category-change note')
    saved=library[0].save_note;monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
    if failed_save:
        def fail(*a,**kw):raise OSError('Synthetic note save unavailable')
        monkeypatch.setattr(library[0],'save_note',fail);click(lib.save_note_button);wait_for(lambda:lib._task is None)
    before=d._move_draft();d.category.setCurrentIndex(2);assert d._move_draft()==before and lib._note_dirty()
    monkeypatch.setattr(library[0],'save_note',saved);click(lib.save_note_button);wait_for(lambda:lib._task is None and not lib._note_dirty());lib.close()
    assert d._move_draft()==before;d.category.setCurrentIndex(2);assert d.target_category_id()=='third'


@pytest.mark.parametrize('route',['mouse','keyboard'])
def test_visible_contains_search_commits_existing_path(owner,route):
    d=owner.d;edit=d.category.lineEdit();edit.setFocus();QTest.keyClick(edit,Qt.Key_A,Qt.ControlModifier);QTest.keyClicks(edit,'Third')
    popup=d.category.completer().popup();wait_for(popup.isVisible)
    assert edit.text()=='Third'
    assert popup.model().rowCount()==1 and popup.model().index(0,0).data()=='Synthetic Third'
    if route=='mouse':QTest.mouseClick(popup.viewport(),Qt.LeftButton,pos=popup.visualRect(popup.model().index(0,0)).center())
    else:
        QTest.keyClick(popup,Qt.Key_Down)
        assert popup.currentIndex().data()=='Synthetic Third'
        QTest.keyClick(popup,Qt.Key_Return)
    assert d.target_category_id()=='third' and d.category.currentText()=='Synthetic Third' and d.stage_button.isEnabled()


def test_real_popup_choice_refused_by_reading_preserves_prior_typed_draft(owner):
    d=owner.d;edit=d.category.lineEdit();edit.setFocus();QTest.keyClick(edit,Qt.Key_A,Qt.ControlModifier);QTest.keyClicks(edit,'Third')
    popup=d.category.completer().popup();wait_for(popup.isVisible);before=d._move_draft();r=Reading(d,'collectigenLearningLibraryOwner')
    QTest.mouseClick(popup.viewport(),Qt.LeftButton,pos=popup.visualRect(popup.model().index(0,0)).center())
    assert d._move_draft()==before and not owner.finished
    r.refuse=False;r.close();owner.scope.settle(2);d.category.lineEdit().editingFinished.emit();assert d._move_draft()==before
    d.category.setCurrentIndex(2);assert d.target_category_id()=='third' and not d._move_refused


def test_local_preview_failure_holds_apply_and_keeps_safe_cancel(owner,monkeypatch):
    d=owner.d
    def fail(*a):raise RuntimeError('Synthetic preview unavailable')
    monkeypatch.setattr(d,'_update_preview_after_reading',fail);d.category.setCurrentIndex(2)
    assert d._move_hold and not d.stage_button.isEnabled() and not owner.finished
    assert 'no move was requested' in d.reading_status.text()
    d.reject();assert owner.finished==[QDialog.Rejected]


def test_ordinary_unfinished_search_normalizes_with_original_stock_rule(owner):
    d=owner.d;edit=d.category.lineEdit();edit.setFocus();QTest.keyClick(edit,Qt.Key_A,Qt.ControlModifier);QTest.keyClicks(edit,'not a path')
    edit.editingFinished.emit()
    assert d.target_category_id()=='first' and d.category.currentText()=='Synthetic First' and not d._move_refused


def test_category_registry_fallback_preserves_original_choice_order(owner):
    d=owner.make(fallback=True).d
    assert tuple(d.category.itemData(i) for i in range(d.category.count()))==('first','second','third')
    d.category.setCurrentIndex(2);assert d.target_category_id()=='third' and d.stage_button.isEnabled()


def test_unavailable_category_source_holds_apply_with_safe_cancel(owner):
    d=owner.d
    def fail():raise RuntimeError('Synthetic Categories unavailable')
    d.categories.choices=fail;d.category.setCurrentIndex(2)
    assert d._move_hold and d.target_category_id()=='first' and not owner.finished
    d.reject();assert owner.finished==[QDialog.Rejected]


@pytest.mark.parametrize('key',[Qt.Key_Return,Qt.Key_Escape])
def test_unmatched_query_keyboard_does_not_apply_fallback(owner,key):
    d=owner.d;edit=d.category.lineEdit();edit.setFocus();QTest.keyClick(edit,Qt.Key_A,Qt.ControlModifier);QTest.keyClicks(edit,'not a Category path')
    assert not d.category.completer().popup().isVisible()
    QTest.keyClick(edit,key);owner.scope.settle(2)
    assert not owner.finished


def test_active_help_search_holds_choice_until_explicit_retry(owner,monkeypatch):
    from threading import Event
    from core.learning_help_catalog import help_guide_topics
    from qt_app import learning_help_search as helper
    o=owner;d=o.d;entered,release=Event(),Event();topics=help_guide_topics([('synthetic:category','Synthetic Category','## Move\n\nSynthetic only.','synthetic:G85A')])
    def held(*a,**kw):
        entered.set();assert release.wait(10);assert not kw['should_continue']();raise InterruptedError('Synthetic search stopped')
    monkeypatch.setattr(helper,'search_help_guides',held);search=helper.LearningHelpSearchDialog(d,topics=topics);o.scope.show(search,size=(800,550))
    try:
        QTest.keyClicks(search.query,'move');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        before=d._move_draft();d.category.setCurrentIndex(2);assert d._move_draft()==before
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());assert d._move_draft()==before
        d.category.setCurrentIndex(2);assert d.target_category_id()=='third'
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)


@pytest.mark.parametrize('theme',['light','dark'])
def test_category_help_offline_find_return_keeps_batch_and_destination(owner,library,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=owner;d=o.d;apply_theme(o.scope.app,theme);d.category.setCurrentIndex(2);d.category.setFocus();o.scope.settle(2)
    before=d._move_draft();batch=d.records;group=theme+'-tag-category-guide';capture(d,group,'01_choice')
    QTest.keyClick(d.category,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None)
    guide=d.help_button._help_dialog;scroll(guide.guide,guide,group,'02_help');guide.close();guide,lib=read(d,library)
    assert lib._context=='tag-category-change' and lib._current.topic.topic_id=='learning:tag-category-change'
    r=lib._reader;scroll(r.guide,r,group,'03_offline');QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'atomic transaction');QTest.keyClick(r.find_text,Qt.Key_Return)
    assert r.guide.textCursor().hasSelection();capture(r,group,'04_find')
    click(next(b for b in r.findChildren(QPushButton) if 'Return' in b.text()));lib.close();guide.close()
    assert d._move_draft()==before and d.records is batch and not o.finished;capture(d,group,'05_return')


@pytest.mark.parametrize('theme',['light','dark'])
@pytest.mark.parametrize('mode',['mixed','no-op','empty','refused','stale'])
def test_category_visible_states(owner,theme,mode,guided_source_font):
    from qt_app.theme import apply_theme
    o=owner.make(count=10) if mode=='mixed' else owner.make(same=True) if mode=='no-op' else owner.make(count=0,empty_choices=True) if mode=='empty' else owner
    d=o.d;apply_theme(o.scope.app,theme)
    if mode=='refused':Reading(d,'collectigenLearningLibraryOwner');d.category.setCurrentIndex(2)
    elif mode=='stale':o.records[0].category='third';d.accept();assert d._move_hold
    elif mode=='mixed':d.category.setCurrentIndex(2);assert '10 of 10' in d.preview.text()
    capture(d,theme+'-tag-category-state',mode)
