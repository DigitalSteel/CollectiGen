"""Plain owner completion source evidence; no native section/media actors."""
import ast
import builtins
import os
from pathlib import Path
from threading import Event

import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QMessageBox,QPushButton,QVBoxLayout
from shiboken6 import isValid

from test_learning_dialog_owner_ui import make_owner,wait_for,discard_only_during_failure_cleanup,owner_theme,capture


def owner_class():
    # Baseline uses the exact unguarded Qt ancestor; fixed source supplies the
    # shared minimal class. No native actors are imported to select a baseline.
    if os.environ.get('LRN_PLAIN_BASELINE')=='1':return QDialog
    from qt_app.dialog_lifetime import LearningOwnerDialog
    return LearningOwnerDialog


def trigger(owner,kind):
    if kind=='qt-reject':QDialog.reject(owner)
    elif kind=='qt-accept':QDialog.accept(owner)
    elif kind=='escape':QTest.keyClick(owner,Qt.Key_Escape)
    else:{'accept':owner.accept,'reject':owner.reject,'done':lambda:owner.done(7),'close':owner.close}[kind]()


@pytest.mark.parametrize('kind,result',[('accept',1),('reject',0),('done',7),('close',0),('escape',0),('qt-reject',0),('qt-accept',1)])
@pytest.mark.parametrize('nested',[False,True])
def test_plain_owner_retains_refused_note_before_original_result(qt_test_scope,tmp_path,monkeypatch,kind,result,nested):
    library,owner,dialog,finish,finished=make_owner(qt_test_scope,tmp_path,owner_type=owner_class(),nested=nested)
    QTest.keyClicks(dialog.note,'Exact plain owner draft')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    trigger(owner,kind)
    assert finished==[],'Plain owner finished despite its child Learning note refusal.'
    assert isValid(dialog) and owner.isVisible() and dialog.note.toPlainText()=='Exact plain owner draft'
    QTest.mouseClick(dialog.save_note_button,Qt.LeftButton);wait_for(lambda:dialog._task is None)
    assert library.note('learning:metadata')=='Exact plain owner draft'
    trigger(owner,kind);assert finished==[result]


@pytest.mark.parametrize('kind,result',[('accept',1),('reject',0),('done',7),('close',0),('escape',0),('qt-reject',0),('qt-accept',1)])
def test_plain_no_library_has_no_new_feedback_ui_or_learning_import(qt_test_scope,monkeypatch,kind,result):
    owner=owner_class()();QVBoxLayout(owner);qt_test_scope.show(owner,size=(640,320))
    QTest.qWait(20);assert not owner.findChildren(QPushButton)
    original=builtins.__import__
    def guard(name,*args,**kwargs):
        assert name!='learning_help_search'
        return original(name,*args,**kwargs)
    monkeypatch.setattr(builtins,'__import__',guard)
    finished=[];owner.finished.connect(finished.append);trigger(owner,kind)
    assert finished==[result]


@pytest.mark.parametrize('outcome',['saved','failed'])
def test_plain_qt_reject_waits_for_note_write_and_preserves_failed_draft(qt_test_scope,tmp_path,monkeypatch,outcome):
    library,owner,dialog,finish,finished=make_owner(qt_test_scope,tmp_path,owner_type=owner_class())
    QTest.keyClicks(dialog.note,'Exact plain pending write');entered,release=Event(),Event();original=library.save_note
    def held(*args,**kwargs):
        entered.set();assert release.wait(10)
        if outcome=='failed':raise OSError('plain synthetic save refusal')
        return original(*args,**kwargs)
    monkeypatch.setattr(library,'save_note',held)
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    try:
        QTest.mouseClick(dialog.save_note_button,Qt.LeftButton);wait_for(entered.is_set)
        QDialog.reject(owner);assert finished==[] and owner.isVisible() and dialog._task is not None
        release.set();wait_for(lambda:not isValid(dialog) or dialog._task is None)
        assert finished==[] and owner.isVisible()
        if outcome=='failed':
            assert isValid(dialog) and dialog.note.toPlainText()=='Exact plain pending write'
            assert 'plain synthetic save refusal' in dialog.status.text()
            QDialog.reject(owner);assert finished==[]
            monkeypatch.setattr(library,'save_note',original)
            QTest.mouseClick(dialog.save_note_button,Qt.LeftButton);wait_for(lambda:dialog._task is None)
        assert library.note('learning:metadata')=='Exact plain pending write'
        QDialog.reject(owner);assert finished==[0]
    finally:
        release.set()
        if isValid(dialog):wait_for(lambda:not isValid(dialog) or dialog._task is None)


def test_plain_qt_reject_waits_for_cancelled_read_return(qt_test_scope,tmp_path,monkeypatch):
    from qt_app import learning_library_dialog as ui
    library,owner,dialog,finish,finished=make_owner(qt_test_scope,tmp_path,owner_type=owner_class())
    entered,release=Event(),Event();original=ui.LearningTopicIndex
    class Held(original):
        def __init__(self,*args,should_continue=None,**kwargs):
            entered.set();assert release.wait(10);assert not should_continue()
            raise InterruptedError('plain synthetic cancelled read')
    monkeypatch.setattr(ui,'LearningTopicIndex',Held)
    try:
        QTest.keyClicks(dialog.query,'Metadata');QTest.mouseClick(dialog.search_button,Qt.LeftButton);wait_for(entered.is_set)
        QDialog.reject(owner);assert finished==[] and owner.isVisible() and dialog._task is not None
        release.set();wait_for(lambda:not isValid(dialog) or not dialog.isVisible())
        assert finished==[] and owner.isVisible() and library.note('learning:metadata')==''
        QDialog.reject(owner);assert finished==[0]
    finally:
        release.set()
        if isValid(dialog):wait_for(lambda:not isValid(dialog) or dialog._task is None)


@pytest.mark.parametrize('owner_theme',['dark','light'],indirect=True)
def test_plain_visible_cancel_preserves_note_then_save_allows_qt_reject(qt_test_scope,tmp_path,owner_theme):
    library,owner,dialog,finish,finished=make_owner(qt_test_scope,tmp_path,owner_type=owner_class())
    QTest.keyClicks(dialog.note,'Exact visible plain owner draft');group=owner_theme+'-plain-note';errors=[]
    capture(dialog,group,'01_unsaved_plain_note')
    def cancel():
        from PySide6.QtWidgets import QApplication
        boxes=[w for w in QApplication.topLevelWidgets() if isinstance(w,QMessageBox) and w.isVisible()]
        assert len(boxes)==1;box=boxes[0]
        try:capture(box,group,'02_refused_plain_owner_result')
        except BaseException as error:errors.append(error)
        finally:QTest.mouseClick(box.button(QMessageBox.Cancel),Qt.LeftButton)
    QTimer.singleShot(25,cancel);QDialog.reject(owner)
    assert not errors and finished==[] and owner.isVisible() and dialog.note.toPlainText()=='Exact visible plain owner draft'
    capture(dialog,group,'03_plain_draft_retained')
    QTest.mouseClick(dialog.save_note_button,Qt.LeftButton);wait_for(lambda:dialog._task is None)
    assert library.note('learning:metadata')=='Exact visible plain owner draft'
    capture(dialog,group,'04_plain_note_saved_before_retry');QDialog.reject(owner);assert finished==[0]


def test_section_sources_keep_existing_f1_and_inherit_completion_gate():
    root=Path(__file__).resolve().parents[1]
    for path,name in [('qt_app/generation_regions_dialog.py','GenerationRegionsDialog'),('qt_app/video_ingest_dialog.py','VideoIngestDialog'),('qt_app/modal_feedback.py','FeedbackEnabledDialog')]:
        cls=next(n for n in ast.parse((root/path).read_text(encoding='utf-8-sig')).body if isinstance(n,ast.ClassDef) and n.name==name)
        assert any(isinstance(base,ast.Name) and base.id=='LearningOwnerDialog' for base in cls.bases)
        assert not any(isinstance(n,ast.FunctionDef) and n.name=='done' for n in cls.body)
    for path in ['qt_app/model_workspace_dialog.py','qt_app/media_library_dialog.py','qt_app/generation_regions_dialog.py']:
        tree=ast.parse((root/path).read_text(encoding='utf-8-sig'))
        shortcuts=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='setShortcut' and isinstance(n.func.value,ast.Attribute) and n.func.value.attr=='help_button' and ast.literal_eval(n.args[0])=='F1']
        assert len(shortcuts)==1
