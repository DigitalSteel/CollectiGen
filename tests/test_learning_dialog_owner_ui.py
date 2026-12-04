"""Synthetic shared dialog lifetime; no native Root/editor/move/Reader actors."""
import builtins
import ast
import json
import os
from pathlib import Path
from threading import Event
from time import monotonic

import pytest
import qt_visual_test as visual
from PySide6.QtCore import QTimer,Qt
from PySide6.QtGui import QFont,QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QDialogButtonBox,QMessageBox,QPushButton,QVBoxLayout
from shiboken6 import isValid

from core.learning_library import LearningLibrary,bundled_cohort


def wait_for(predicate):
    deadline=monotonic()+10
    while not predicate() and monotonic()<deadline:QTest.qWait(10)
    assert predicate()


@pytest.fixture(autouse=True)
def discard_only_during_failure_cleanup(monkeypatch,qt_test_scope):
    yield
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Discard)


def make_owner(scope,tmp_path,*,deletes=True,kind='accept',nested=False,owner_type=None):
    from qt_app.modal_feedback import FeedbackEnabledDialog
    from qt_app.learning_library_dialog import LearningLibraryDialog
    library=LearningLibrary(tmp_path/'explicit-owner-reading',bundled_cohort())
    owner=(owner_type or FeedbackEnabledDialog)();owner.setWindowTitle('Synthetic inline owner')
    owner.setAttribute(Qt.WA_DeleteOnClose,deletes)
    layout=QVBoxLayout(owner);finish=QPushButton('Finish Owner');layout.addWidget(finish)
    actions={'accept':owner.accept,'reject':owner.reject,'done':lambda:owner.done(7),
             'close':owner.close,'escape':lambda:QTest.keyClick(owner,Qt.Key_Escape)}
    finish.clicked.connect(actions[kind])
    finished=[];owner.finished.connect(finished.append)
    scope.show(owner,size=(680,320))
    parent=owner
    if nested:
        from qt_app.components import ContextHelpDialog
        parent=ContextHelpDialog('Synthetic inline Help','## Keep reading\n\nSynthetic guidance only.',owner)
        owner._synthetic_help=parent
        parent.show()
    dialog=LearningLibraryDialog(parent,library=library,topic_id='learning:metadata')
    dialog.show()
    wait_for(lambda:dialog._task is None and dialog._reader is not None)
    QTest.mouseClick(dialog._reader.findChild(QDialogButtonBox).button(QDialogButtonBox.Close),Qt.LeftButton)
    QTest.mouseClick(dialog.notes_button,Qt.LeftButton)
    return library,owner,dialog,finish,finished


@pytest.mark.parametrize('kind,result',[('accept',1),('reject',0),('done',7),('close',0),('escape',0)])
@pytest.mark.parametrize('deletes',[False,True])
@pytest.mark.parametrize('nested',[False,True])
def test_owner_completion_waits_for_note_cancel_then_saved_retry(qt_test_scope,tmp_path,monkeypatch,kind,result,deletes,nested):
    library,owner,dialog,finish,finished=make_owner(qt_test_scope,tmp_path,deletes=deletes,kind=kind,nested=nested)
    QTest.keyClicks(dialog.note,'Keep this synthetic note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    QTest.mouseClick(finish,Qt.LeftButton)
    assert finished==[], 'Owner finished without honoring the Learning Library note refusal.'
    assert isValid(owner) and owner.isVisible()
    assert isValid(dialog) and dialog.note.toPlainText()=='Keep this synthetic note'
    QTest.mouseClick(dialog.save_note_button,Qt.LeftButton)
    wait_for(lambda:dialog._task is None)
    QTest.mouseClick(finish,Qt.LeftButton)
    assert finished==[result] and library.note('learning:metadata')=='Keep this synthetic note'


@pytest.mark.parametrize('kind,result',[('accept',1),('reject',0),('done',7),('close',0),('escape',0)])
def test_no_learning_owner_retains_result_without_importing_learning(qt_test_scope,monkeypatch,kind,result):
    from qt_app.modal_feedback import FeedbackEnabledDialog
    owner=FeedbackEnabledDialog();QVBoxLayout(owner)
    qt_test_scope.show(owner,size=(640,320))
    other=QDialog(owner);other.show()
    original=builtins.__import__
    def guarded_import(name,*args,**kwargs):
        assert name!='learning_help_search','No marked Library should add a Learning runtime dependency.'
        return original(name,*args,**kwargs)
    monkeypatch.setattr(builtins,'__import__',guarded_import)
    finished=[];owner.finished.connect(finished.append)
    if kind=='escape':QTest.keyClick(owner,Qt.Key_Escape)
    else:{'accept':owner.accept,'reject':owner.reject,'done':lambda:owner.done(7),'close':owner.close}[kind]()
    assert finished==[result] and not owner.isVisible()


def capture(widget,group,name):
    root=os.environ.get('LRN_OWNER_CAPTURE_DIR')
    if not root:return
    output=Path(root)/group;output.mkdir(parents=True,exist_ok=True)
    assert not (output/(name+'.png')).exists(),'Keep earlier evidence; use a fresh run.'
    previous=visual.OUTPUT
    try:
        visual.OUTPUT=output
        report=visual.capture(QApplication.instance(),widget,name,widget.width(),widget.height())
    finally:visual.OUTPUT=previous
    with (output/'geometry.jsonl').open('a',encoding='utf-8') as stream:stream.write(json.dumps(report)+'\n')
    assert report['issues']==[]


@pytest.fixture
def owner_theme(qt_test_scope,request):
    from qt_app.theme import apply_theme
    font=QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf');assert font>=0
    qt_test_scope.app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0],10))
    apply_theme(qt_test_scope.app,request.param,False)
    yield request.param
    assert QFontDatabase.removeApplicationFont(font)


@pytest.mark.parametrize('owner_theme',['dark','light'],indirect=True)
def test_visible_cancel_keeps_owner_and_draft_then_save_allows_retry(qt_test_scope,tmp_path,owner_theme):
    library,owner,dialog,finish,finished=make_owner(qt_test_scope,tmp_path)
    QTest.keyClicks(dialog.note,'Keep this visible synthetic draft')
    group=owner_theme+'-note-refusal'
    capture(dialog,group,'01_draft_before_finish')
    errors=[]
    def cancel_prompt():
        from PySide6.QtWidgets import QApplication
        boxes=[w for w in QApplication.topLevelWidgets() if isinstance(w,QMessageBox) and w.isVisible()]
        assert len(boxes)==1
        box=boxes[0]
        try:
            assert 'Unsaved notes' in box.text()
            capture(box,group,'02_owner_finish_refused')
        except BaseException as error:errors.append(error)
        finally:QTest.mouseClick(box.button(QMessageBox.Cancel),Qt.LeftButton)
    QTimer.singleShot(25,cancel_prompt)
    QTest.mouseClick(finish,Qt.LeftButton)
    assert not errors,errors
    assert finished==[] and owner.isVisible() and dialog.isVisible()
    assert dialog.note.toPlainText()=='Keep this visible synthetic draft'
    capture(dialog,group,'03_draft_after_cancel')
    QTest.mouseClick(dialog.save_note_button,Qt.LeftButton)
    wait_for(lambda:dialog._task is None)
    assert library.note('learning:metadata')=='Keep this visible synthetic draft'
    capture(dialog,group,'04_note_saved_before_retry')
    QTest.mouseClick(finish,Qt.LeftButton)
    assert finished==[1]


@pytest.mark.parametrize('owner_theme',['dark','light'],indirect=True)
@pytest.mark.parametrize('outcome',['saved','failed'])
def test_pending_note_work_and_failed_save_keep_owner_until_retry(qt_test_scope,tmp_path,monkeypatch,owner_theme,outcome):
    library,owner,dialog,finish,finished=make_owner(qt_test_scope,tmp_path)
    QTest.keyClicks(dialog.note,'Exact pending synthetic write')
    entered,release=Event(),Event();original=library.save_note
    def delayed(*args,**kwargs):
        entered.set();assert release.wait(10)
        if outcome=='failed':raise OSError('synthetic note-write refusal')
        return original(*args,**kwargs)
    monkeypatch.setattr(library,'save_note',delayed)
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Discard)
    group=f'{owner_theme}-pending-{outcome}'
    try:
        QTest.mouseClick(dialog.save_note_button,Qt.LeftButton);wait_for(entered.is_set)
        wait_for(lambda:'Elapsed ' in dialog.activity_scope.text() and 'Elapsed 0s' not in dialog.activity_scope.text())
        capture(dialog,group,'01_write_pending')
        QTest.mouseClick(finish,Qt.LeftButton)
        assert finished==[] and isValid(owner) and owner.isVisible()
        assert isValid(dialog) and dialog._task is not None and dialog._closing
        assert dialog.activity.isVisible() and 'Closing' in dialog.status.text()
        capture(dialog,group,'02_finish_waits_for_physical_write')
        release.set()
        wait_for(lambda:not isValid(dialog) or dialog._task is None)
        assert finished==[] and owner.isVisible()
        if outcome=='failed':
            assert isValid(dialog) and not dialog._closing
            assert dialog.note.toPlainText()=='Exact pending synthetic write'
            assert 'synthetic note-write refusal' in dialog.status.text()
            capture(dialog,group,'03_failed_save_preserves_draft')
            monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
            QTest.mouseClick(finish,Qt.LeftButton);assert finished==[]
            monkeypatch.setattr(library,'save_note',original)
            QTest.mouseClick(dialog.save_note_button,Qt.LeftButton);wait_for(lambda:dialog._task is None)
            capture(dialog,group,'04_explicit_save_retry_succeeds')
        assert library.note('learning:metadata')=='Exact pending synthetic write'
        QTest.mouseClick(finish,Qt.LeftButton)
        assert finished==[1]
    finally:
        release.set()
        if isValid(dialog):wait_for(lambda:not isValid(dialog) or dialog._task is None)


def test_modal_exec_loop_waits_for_refused_note_owner_finish(qt_test_scope,tmp_path,monkeypatch):
    library,owner,dialog,finish,finished=make_owner(qt_test_scope,tmp_path,deletes=False)
    QTest.keyClicks(dialog.note,'Modal synthetic note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    errors=[]
    def exercise():
        try:
            QTest.mouseClick(finish,Qt.LeftButton)
            assert finished==[] and owner.isVisible()
            QTest.mouseClick(dialog.save_note_button,Qt.LeftButton);wait_for(lambda:dialog._task is None)
            QTest.mouseClick(finish,Qt.LeftButton)
        except BaseException as error:
            errors.append(error)
            monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Discard)
            owner.reject()
    QTimer.singleShot(0,exercise)
    result=owner.exec()
    assert not errors,errors
    assert result==1 and finished==[1] and library.note('learning:metadata')=='Modal synthetic note'


@pytest.mark.parametrize('owner_theme',['dark','light'],indirect=True)
def test_parent_finish_waits_for_cancelled_read_physical_return(qt_test_scope,tmp_path,monkeypatch,owner_theme):
    from qt_app import learning_library_dialog as ui
    library,owner,dialog,finish,finished=make_owner(qt_test_scope,tmp_path)
    entered,release=Event(),Event();original=ui.LearningTopicIndex
    class DelayedIndex(original):
        def __init__(self,*args,should_continue=None,**kwargs):
            entered.set();assert release.wait(10)
            assert should_continue is not None and not should_continue()
            raise InterruptedError('synthetic cancelled read')
    monkeypatch.setattr(ui,'LearningTopicIndex',DelayedIndex)
    try:
        QTest.keyClicks(dialog.query,'Metadata')
        QTest.mouseClick(dialog.search_button,Qt.LeftButton);wait_for(entered.is_set)
        wait_for(lambda:'Elapsed ' in dialog.activity_scope.text() and 'Elapsed 0s' not in dialog.activity_scope.text())
        capture(dialog,owner_theme+'-read-drain','01_read_pending')
        QTest.mouseClick(finish,Qt.LeftButton)
        assert finished==[] and owner.isVisible() and dialog._task is not None
        assert dialog._closing and dialog.activity.isVisible()
        capture(dialog,owner_theme+'-read-drain','02_finish_waits_for_read')
        release.set();wait_for(lambda:not isValid(dialog) or not dialog.isVisible())
        assert finished==[] and owner.isVisible()
        assert library.note('learning:metadata')==''
        QTest.mouseClick(finish,Qt.LeftButton);assert finished==[1]
    finally:
        release.set()
        if isValid(dialog):wait_for(lambda:not isValid(dialog) or dialog._task is None)


def test_inline_native_owner_sources_inherit_the_shared_done_gate():
    # Structural seam only: do not import/construct the held owning actors.
    root=Path(__file__).resolve().parents[1]
    for path,name in [('qt_app/image_data_editor.py','ImageDataEditor'),
                      ('qt_app/library_move_dialog.py','LibraryMovePreviewDialog')]:
        cls=next(n for n in ast.parse((root/path).read_text(encoding='utf-8-sig')).body
                 if isinstance(n,ast.ClassDef) and n.name==name)
        assert any(isinstance(base,ast.Name) and base.id=='FeedbackEnabledDialog' for base in cls.bases)
        assert not any(isinstance(n,ast.FunctionDef) and n.name=='done' for n in cls.body)
