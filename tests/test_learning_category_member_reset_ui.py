"""Member override preview over explicit DTOs;no actual reset or persistence."""
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from types import MethodType,SimpleNamespace
import json,os
import pytest
from PySide6.QtCore import Qt,QSignalBlocker,QPoint
from PySide6.QtGui import QFont,QFontDatabase,QGuiApplication
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QDialogButtonBox,QMessageBox,QWidget
from shiboken6 import isValid
from core.tag_order_workspace import MemberBroaderTagResetPlan,MemberBroaderTagResetRow
from qt_app.category_workspace import CategoryBroaderTagResetDialog,CategoryWorkspace
from test_learning_category_creation_ui import source_app
from test_learning_focused_help_ui import library,capture,wait_for
from test_learning_model_file_review_ui import open_library
from test_learning_model_selector_guards_ui import Reading


def toggle_scope(dialog):
    # The checkbox fills the row;its clickable indicator/text does not.
    QTest.mouseClick(dialog.include_descendants,Qt.LeftButton,pos=QPoint(8,dialog.include_descendants.height()//2))


def plan(*,descendants=False,empty=False,large=False):
    statuses=[] if empty else ['override','ambiguous','cycle','unavailable','no_override']
    if large:statuses=['override']*205
    rows=tuple(MemberBroaderTagResetRow('tag-'+str(i),'category','descendant' if descendants and i%2 else 'direct',status,'canonical_user',('old',),('rel-'+str(i),),'base','category','inherited') for i,status in enumerate(statuses))
    return MemberBroaderTagResetPlan('category',descendants,('category','child') if descendants else ('category',),rows)


@contextmanager
def actor(scope,*,theme='dark',empty=False,large=False):
    from qt_app.theme import apply_theme
    apply_theme(scope.app,theme,False);reads=[];results=[];state=SimpleNamespace(error=False)
    def forbidden(*_a,**_k):pytest.fail('Actual reset/persistence forbidden')
    def preview(category,*,include_descendants=False):
        reads.append((category,include_descendants))
        if state.error:raise ValueError('Synthetic preview unavailable;no reset requested')
        return plan(descendants=include_descendants,empty=empty,large=large)
    tags={**{'tag-'+str(i):SimpleNamespace(display='Synthetic Tag '+str(i)) for i in range(205)},'old':SimpleNamespace(display='Explicit parent'),'base':SimpleNamespace(display='Category Base')}
    session=SimpleNamespace(get=lambda _:SimpleNamespace(name='Synthetic Category'),preview_member_broader_tag_reset=preview,_state=SimpleNamespace(tags=tags),reset_member_broader_tag_overrides=forbidden,save=forbidden)
    d=CategoryBroaderTagResetDialog(session,'category');d.finished.connect(results.append);scope.show(d,size=(1000,700));scope.settle(2)
    try:yield SimpleNamespace(d=d,session=session,reads=reads,results=results,state=state)
    finally:
        if isValid(d):
            for r in d.findChildren(Reading):r.refuse=False;r.close()
            for lib in d.findChildren(QDialog):
                if lib.property('collectigenLearningLibraryOwner') and hasattr(lib,'_note_baseline'):lib._note_baseline=lib.note.toPlainText()
            d.close();scope.settle(2)


@pytest.mark.parametrize('route',['scope','refresh','reset','accept','done_accept','reject','done_reject','close','escape'])
def test_reading_veto_keeps_plan_scope_and_explicit_retry(qt_test_scope,route):
    with actor(qt_test_scope) as o:
        d=o.d;old=d.plan();text=d.details.toPlainText();r=Reading(d);r.show()
        def invoke():
            if route=='scope':d.include_descendants.setChecked(not d.include_descendants.isChecked())
            elif route=='refresh':d._refresh_preview()
            elif route=='reset':QTest.mouseClick(d.reset_button,Qt.LeftButton)
            elif route=='accept':d.accept()
            elif route=='done_accept':d.done(QDialog.Accepted)
            elif route=='reject':d.reject()
            elif route=='done_reject':d.done(QDialog.Rejected)
            elif route=='close':d.close()
            else:QTest.keyClick(d,Qt.Key_Escape)
        invoke();assert d.isVisible() and d.plan() is old and not d.include_descendants.isChecked()
        assert len(o.reads)==1 and d.details.toPlainText()==text and not o.results
        r.refuse=False;r.close();assert len(o.reads)==1 and not o.results;invoke()
        if route in {'scope','refresh'}:assert len(o.reads)==2 and d.plan() is not old
        else:assert o.results==[QDialog.Accepted if route in {'reset','accept','done_accept'} else QDialog.Rejected]


@pytest.mark.parametrize('change',['plan','category','session','scope','destroyed','reentrant'])
def test_accepted_plan_is_rechecked_after_reading(qt_test_scope,monkeypatch,change):
    from qt_app import learning_help_search
    with actor(qt_test_scope) as o:
        d=o.d
        def settle(_):
            if change=='plan':d._plan=replace(d.plan(),rows=())
            elif change=='category':d.category_id='changed'
            elif change=='session':d.session=object()
            elif change=='scope':
                with QSignalBlocker(d.include_descendants):d.include_descendants.setChecked(True)
            elif change=='destroyed':
                from shiboken6 import delete
                delete(d)
            else:d.accept()
            return True
        with monkeypatch.context() as m:m.setattr(learning_help_search,'close_learning_libraries',settle);d.accept()
        assert o.results==([QDialog.Accepted] if change=='reentrant' else [])


@pytest.mark.parametrize('empty,large',[(False,False),(True,False),(False,True)])
def test_preview_counts_eligibility_and_bounded_display(qt_test_scope,empty,large):
    with actor(qt_test_scope,empty=empty,large=large) as o:
        d=o.d
        if empty:
            assert not d.reset_button.isEnabled() and 'No SDXL Tags' in d.details.toPlainText();d.accept();assert not o.results
        elif large:assert 'Showing 200 of 205' in d.details.toPlainText() and len(d.plan().reset_tag_ids)==205
        else:
            assert len(d.plan().reset_tag_ids)==3 and 'HOLD' in d.details.toPlainText() and 'NO CHANGE' in d.details.toPlainText()
            toggle_scope(d);assert d.plan().include_descendants and 'descendant' in d.summary.text()


def test_preview_error_and_duplicate_completion_do_not_apply(qt_test_scope):
    with actor(qt_test_scope) as o:
        d=o.d;o.state.error=True;toggle_scope(d)
        assert d.plan() is None and not d.reset_button.isEnabled() and 'unavailable' in d.summary.text();d.accept();assert not o.results
        o.state.error=False;d._refresh_preview();d.accept();d.accept();d.reject();assert o.results==[QDialog.Accepted]


@pytest.mark.parametrize('stage',['entry','handoff'])
@pytest.mark.parametrize('change',['veto','selection','session','busy','staged'])
def test_parent_preflight_never_reaches_mutation_after_refusal_or_drift(qt_test_scope,monkeypatch,stage,change):
    from qt_app import category_workspace as module,learning_help_search
    parent=QWidget();qt_test_scope.show(parent,size=(500,240));parent.selected_key=('category','category');parent._automatic_save_task=None
    parent.session=SimpleNamespace(has_changes=False);events=[];calls=[];child=QDialog(parent);item=plan()
    child.plan=lambda:item
    child.exec=lambda:QDialog.Accepted
    monkeypatch.setattr(module,'CategoryBroaderTagResetDialog',lambda *args:events.append('constructed') or child)
    parent._set_status=lambda *args,**kwargs:events.append('status')
    parent._persist_automatic_change=lambda *args,**kwargs:pytest.fail('No persistence')
    parent.session.reset_member_broader_tag_overrides=lambda *_:pytest.fail('No reset')
    def settle(_):
        calls.append(True)
        if len(calls)!=(1 if stage=='entry' else 2):return True
        if change=='veto':return False
        if change=='selection':parent.selected_key=('category','other')
        elif change=='session':parent.session=SimpleNamespace(has_changes=False)
        elif change=='busy':parent._automatic_save_task=object()
        else:parent.session.has_changes=True
        return True
    monkeypatch.setattr(learning_help_search,'close_learning_libraries',settle)
    result=CategoryWorkspace._reset_member_broader_tag_overrides(parent)
    assert result is False and events.count('constructed')==(stage=='handoff') and not parent._member_reset_preflighting


def test_parent_accepts_only_exact_memory_plan_once(qt_test_scope,monkeypatch):
    from qt_app import category_workspace as module
    parent=QWidget();qt_test_scope.show(parent,size=(500,240));parent.selected_key=('category','category');parent._automatic_save_task=None;events=[];item=plan()
    def memory_apply(got):assert got is item;events.append('memory-plan');return got
    parent.session=SimpleNamespace(has_changes=False,reset_member_broader_tag_overrides=memory_apply,get=lambda _:SimpleNamespace(name='Synthetic Category'))
    parent._persist_automatic_change=lambda *args,**kwargs:events.append(('memory-notification',kwargs['tag_ids'])) or True
    child=QDialog(parent);child.exec=lambda:QDialog.Accepted;child.plan=lambda:item
    monkeypatch.setattr(module,'CategoryBroaderTagResetDialog',lambda *args:child)
    assert CategoryWorkspace._reset_member_broader_tag_overrides(parent) is True
    assert events==['memory-plan',('memory-notification',item.reset_tag_ids)]


def test_isolated_learning_note_save_then_deliberate_scope_retry(qt_test_scope,library,monkeypatch):
    with actor(qt_test_scope) as o:
        d=o.d;guide,lib=open_library(d,library);lib._reader.close();QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic override preview note')
        monkeypatch.setattr(QMessageBox,'warning',lambda *args:QMessageBox.Cancel)
        d.include_descendants.setChecked(True);assert len(o.reads)==1 and not d.include_descendants.isChecked()
        QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty());assert len(o.reads)==1
        QTest.mouseClick(lib.buttons.button(QDialogButtonBox.Close),Qt.LeftButton);wait_for(lambda:not lib.isVisible());guide.close()
        toggle_scope(d);assert len(o.reads)==2 and d.plan().include_descendants


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_member_preview_guide_and_return(source_app,qt_test_scope,library,theme):
    if os.environ.get('LRN_FOCUS_CAPTURE_DIR'):assert QGuiApplication.platformName()=='windows'
    font=QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf');assert font>=0;qt_test_scope.app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0],10))
    try:
        with actor(qt_test_scope,theme=theme) as o:
            d=o.d;group=theme+'-members';capture(d,group,'01_preview');QTest.keyClick(d.details,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None and d.help_button._help_dialog.isVisible());guide=d.help_button._help_dialog;capture(guide,group,'02_help');guide.close()
            guide,lib=open_library(d,library);reader=lib._reader;assert lib._context=='category-member-reset';capture(reader,group,'03_article');bar=reader.guide.verticalScrollBar();page=0
            while bar.value()<bar.maximum():
                assert page<12;bar.setValue(min(bar.maximum(),bar.value()+max(1,bar.pageStep()-24)));QTest.qWait(15);capture(reader,group,f'03_scroll_{page:02d}');page+=1
            QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'HOLD');QTest.keyClick(reader.find_text,Qt.Key_Return);assert reader.guide.textCursor().hasSelection();capture(reader,group,'04_find');reader.close();capture(lib,group,'05_library');QTest.mouseClick(lib.buttons.button(QDialogButtonBox.Close),Qt.LeftButton);wait_for(lambda:not lib.isVisible());guide.close()
            toggle_scope(d);assert d.include_descendants.isChecked() and d.plan().include_descendants;capture(d,group,'06_descendants');o.state.error=True;d._refresh_preview();capture(d,group,'07_error');o.state.error=False;d._refresh_preview();r=Reading(d);r.show();d.accept();capture(d,group,'08_reading_hold');assert not o.results;r.refuse=False;r.close();QTest.mouseClick(d.reset_button,Qt.LeftButton);assert o.results==[QDialog.Accepted]
    finally:assert QFontDatabase.removeApplicationFont(font)
