"""Shared Help result routes; no native Root/Reader or normal profile."""
from threading import Event

import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QDialogButtonBox,QMessageBox,QPushButton
from shiboken6 import isValid

from qt_app.components import ContextHelpDialog
from qt_app.help_content import workspace_help
from test_learning_focused_help_ui import library,wait_for
from test_learning_dialog_owner_ui import discard_only_during_failure_cleanup,owner_theme,capture


def trigger(origin,kind):
    if kind=='escape':
        origin.activateWindow();origin.find_text.setFocus();wait_for(origin.find_text.hasFocus)
        QTest.keyClick(origin.find_text,Qt.Key_Escape)
    elif kind=='qt-reject':QDialog.reject(origin)
    elif kind=='qt-accept':QDialog.accept(origin)
    else:{'accept':origin.accept,'reject':origin.reject,'done':lambda:origin.done(7),'close':origin.close}[kind]()


def guide_with_note(scope,library):
    origin=scope.show(ContextHelpDialog('Synthetic page',workspace_help('dataset')),size=(640,520))
    QTest.mouseClick(next(b for b in origin.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][0]._task is None and library[1][0]._reader is not None)
    dialog=library[1][0];reader=dialog._reader
    QTest.mouseClick(reader.findChild(QDialogButtonBox).button(QDialogButtonBox.Close),Qt.LeftButton)
    QTest.mouseClick(dialog.notes_button,Qt.LeftButton);QTest.keyClicks(dialog.note,'Exact guide-owned draft')
    return origin,dialog


@pytest.mark.parametrize('kind,result',[('escape',0),('accept',1),('reject',0),('done',7),('close',0),('qt-reject',0),('qt-accept',1)])
def test_guide_result_respects_real_library_note_refusal_and_saved_retry(qt_test_scope,library,monkeypatch,kind,result):
    origin,dialog=guide_with_note(qt_test_scope,library);finished=[];origin.finished.connect(finished.append)
    original=origin.guide.toPlainText();monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    trigger(origin,kind)
    assert finished==[],'Guide finished despite its child Library note refusal.'
    assert isValid(dialog) and origin.isVisible() and dialog.note.toPlainText()=='Exact guide-owned draft'
    QTest.mouseClick(dialog.save_note_button,Qt.LeftButton);wait_for(lambda:dialog._task is None)
    assert library[0].note('learning:datasets')=='Exact guide-owned draft'
    assert origin.guide.toPlainText()==original
    trigger(origin,kind);assert finished==[result]


@pytest.mark.parametrize('kind',['escape','done','qt-reject'])
@pytest.mark.parametrize('owner_theme',['dark','light'],indirect=True)
def test_guide_result_waits_for_legacy_search_physical_return(qt_test_scope,monkeypatch,kind,owner_theme):
    import qt_app.learning_help_search as ui
    from core.learning_help_catalog import help_guide_topics
    topics=help_guide_topics([('synthetic:guide','Synthetic recovery','## Recovery\n\nReview before retry.','synthetic:G6')])
    monkeypatch.setattr(ui,'bundled_help_topics',lambda:topics)
    entered,release=Event(),Event()
    def held(*args,**kwargs):
        entered.set();assert release.wait(10);assert not kwargs['should_continue']()
        raise InterruptedError('synthetic guide search drain')
    monkeypatch.setattr(ui,'search_help_guides',held)
    origin=qt_test_scope.show(ContextHelpDialog('Synthetic source guide',topics[0].body),size=(640,520))
    QTest.mouseClick(next(b for b in origin.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton)
    search=origin._learning_search_dialog;finished=[];origin.finished.connect(finished.append)
    try:
        QTest.keyClicks(search.query,'review');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        wait_for(lambda:'Elapsed ' in search.activity_scope.text() and 'Elapsed 0s' not in search.activity_scope.text())
        group=owner_theme+'-legacy-'+kind;capture(search,group,'01_legacy_search_pending')
        trigger(origin,kind)
        assert finished==[] and origin.isVisible() and isValid(search) and search._task is not None
        assert not search._lifetime.is_set() and search._closing and 'Closing' in search.status.text()
        capture(search,group,'02_guide_waits_for_legacy_return')
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible())
        assert finished==[] and origin.isVisible()
        trigger(origin,kind);assert finished==[7 if kind=='done' else 0]
    finally:
        release.set()
        if isValid(search):wait_for(lambda:not isValid(search) or search._task is None)


@pytest.mark.parametrize('owner_theme',['dark','light'],indirect=True)
def test_visible_guide_escape_cancel_preserves_note_then_save(qt_test_scope,library,owner_theme):
    origin,dialog=guide_with_note(qt_test_scope,library);finished=[];origin.finished.connect(finished.append)
    group=owner_theme+'-guide-note';capture(dialog,group,'01_guide_note_draft');errors=[]
    def cancel():
        from PySide6.QtWidgets import QApplication
        boxes=[w for w in QApplication.topLevelWidgets() if isinstance(w,QMessageBox) and w.isVisible()]
        assert len(boxes)==1;box=boxes[0]
        try:capture(box,group,'02_guide_escape_refused')
        except BaseException as error:errors.append(error)
        finally:QTest.mouseClick(box.button(QMessageBox.Cancel),Qt.LeftButton)
    QTimer.singleShot(25,cancel);trigger(origin,'escape')
    assert not errors and finished==[] and origin.isVisible() and dialog.note.toPlainText()=='Exact guide-owned draft'
    capture(dialog,group,'03_guide_note_retained')
    QTest.mouseClick(dialog.save_note_button,Qt.LeftButton);wait_for(lambda:dialog._task is None)
    assert library[0].note('learning:datasets')=='Exact guide-owned draft'
    capture(dialog,group,'04_guide_note_saved_before_retry');trigger(origin,'escape');assert finished==[0]
