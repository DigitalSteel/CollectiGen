"""Root notice components; no TagManagerWindow, real notices or normal profile."""
import ast
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QDialogButtonBox,QLabel,QLineEdit,QMainWindow,QMessageBox,QPushButton,QVBoxLayout,QWidget
from shiboken6 import isValid

from qt_app.components import GlobalStatusStrip,WindowStatusBar,window_status_footer
from qt_app.learning_help_search import close_learning_libraries,show_learning_library
from qt_app.status_notifications import FooterMessageBox
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_dialog_owner_ui import discard_only_during_failure_cleanup

TOKEN='SYNTHETIC_NOTICE_SENTINEL_9f4e2'


class SyntheticGuardedWindow(QMainWindow):
    def closeEvent(self,event):
        if not close_learning_libraries(self):event.ignore();return
        super().closeEvent(event)


def host(scope,enabled=True):
    window=SyntheticGuardedWindow();window.setWindowTitle('Synthetic notice workflow')
    page=QWidget();window.setCentralWidget(page);layout=QVBoxLayout(page)
    layout.addWidget(QLabel('Synthetic workflow — no image library or recovery action'))
    draft=QLineEdit('Exact synthetic working draft');layout.addWidget(draft);layout.addStretch()
    window.setStatusBar(WindowStatusBar(window));footer=window.statusBar().footer
    strip=GlobalStatusStrip();strip.library_scope_button.setText('Image Library');footer.set_global_activity(strip)
    scope.show(window,size=(1280,720))
    if enabled:footer.enable_notice_learning()
    return window,footer,draft,strip


def test_notice_help_is_explicit_main_window_optin_and_severity_bound(qt_test_scope,library):
    window,footer,draft,strip=host(qt_test_scope,False)
    assert footer.notice_help_button is None
    assert FooterMessageBox.warning(window,'Synthetic held work',TOKEN)==QMessageBox.Ok
    button=footer.enable_notice_learning();wait_for(button.isVisible)
    assert footer.enable_notice_learning() is button
    FooterMessageBox.information(window,'Synthetic complete','Review the saved outcome.')
    assert not button.isVisible();button.click();assert library[1]==[]
    footer.show_message('',severity='error');assert not button.isVisible()
    FooterMessageBox.critical(window,'Synthetic failure','Exact diagnostic remains selectable.')
    assert button.isVisible()
    dialog=qt_test_scope.show(QDialog(window),size=(640,320));QVBoxLayout(dialog)
    FooterMessageBox.warning(dialog,'Synthetic dialog warning','No new dialog Help ownership.')
    other=window_status_footer(dialog);assert other.notice_help_button is None
    with pytest.raises(ValueError,match='main-window'):other.enable_notice_learning()


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('entry',['click','space'])
def test_notice_topic_history_privacy_cache_and_footer_layout(qt_test_scope,library,tmp_path,theme,entry):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False)
    window,footer,draft,strip=host(qt_test_scope)
    detail=TOKEN+'\nStage: synthetic validation\nScope: synthetic review only. Keep the exact reason before retrying.'
    result=FooterMessageBox.warning(window,'Synthetic warning',detail,summary='Synthetic validation needs review')
    assert result==QMessageBox.Ok
    original='Synthetic warning\n'+detail
    assert footer.details.toPlainText()==original and window.statusBar().currentMessage()==original
    wait_for(footer.notice_help_button.isVisible);assert 'general' in footer.notice_help_button.toolTip()
    QTest.mouseClick(footer.details_button,Qt.LeftButton);assert footer.details.isVisible()
    group=theme+'-notice'
    if entry=='space':capture(window,group,'01_notice_and_full_detail')
    strip.activity_label.setText('Synthetic work is still running');strip.activity_label.show()
    strip.progress.setRange(0,0);strip.progress.show();strip.cancel_button.show()
    wait_for(strip.cancel_button.isVisible)
    if entry=='space':capture(window,group,'02_notice_with_busy_controls')
    if entry=='space':
        footer.notice_help_button.setFocus();QTest.keyClick(footer.notice_help_button,Qt.Key_Space)
    else:QTest.mouseClick(footer.notice_help_button,Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][0]._task is None and library[1][0]._reader is not None)
    dialog=library[1][0];reader=dialog._reader
    assert dialog._current.topic.topic_id=='learning:common-errors' and dialog._context is None
    assert library[0].history()[0][0]=='learning:common-errors'
    assert footer.details.toPlainText()==original and draft.text()=='Exact synthetic working draft'
    if entry=='space':capture(dialog,group,'03_exact_existing_topic');capture(reader,group,'04_general_troubleshooting')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton)
    wait_for(lambda:not isValid(reader) or not reader.isVisible())
    QTest.keyClicks(dialog.query,TOKEN);QTest.keyClick(dialog.query,Qt.Key_Return)
    wait_for(lambda:dialog._task is None);assert dialog.results.count()==0
    # Only explicit synthetic state is inspected; notice payload is never indexed.
    files=[p for p in (tmp_path/'explicit-focused-reading').rglob('*') if p.is_file()]
    assert files and not any(TOKEN.encode() in p.read_bytes() for p in files)
    FooterMessageBox.information(window,'Synthetic complete','A different notice does not discard reading.')
    assert not footer.notice_help_button.isVisible() and dialog.query.text()==TOKEN
    FooterMessageBox.critical(window,'Synthetic later error','Review before another action.')
    QTest.mouseClick(footer.notice_help_button,Qt.LeftButton)
    assert len(library[1])==1 and dialog.query.text()==TOKEN and dialog.results.count()==0
    assert draft.text()=='Exact synthetic working draft'
    QTest.mouseClick(dialog.buttons.button(QDialogButtonBox.Close),Qt.LeftButton)
    wait_for(lambda:not isValid(dialog) or not dialog.isVisible())


def test_repeated_notice_help_preserves_note_and_guarded_root_close(qt_test_scope,library,monkeypatch):
    window,footer,draft,strip=host(qt_test_scope)
    FooterMessageBox.warning(window,'Synthetic warning','Read the reason first.')
    QTest.mouseClick(footer.notice_help_button,Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][0]._task is None and library[1][0]._reader is not None)
    dialog=library[1][0];reader=dialog._reader
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton)
    wait_for(lambda:not isValid(reader) or not reader.isVisible())
    QTest.mouseClick(dialog.notes_button,Qt.LeftButton);QTest.keyClicks(dialog.note,'Exact notice-reading note')
    FooterMessageBox.critical(window,'Synthetic changed error','Keep the reading draft.')
    QTest.mouseClick(footer.notice_help_button,Qt.LeftButton)
    assert len(library[1])==1 and dialog.note.toPlainText()=='Exact notice-reading note'
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    window.close();assert window.isVisible() and isValid(dialog)
    QTest.mouseClick(dialog.save_note_button,Qt.LeftButton);wait_for(lambda:dialog._task is None)
    assert library[0].note('learning:common-errors')=='Exact notice-reading note'
    window.close();assert not window.isVisible()


@pytest.mark.parametrize('values',[{'topic_id':''},{'topic_id':' '},{'topic_id':42},{'context':42},{'context':'dataset','topic_id':'learning:common-errors'}])
def test_direct_topic_rejects_invalid_or_ambiguous_requests(qt_test_scope,library,values):
    window,footer,draft,strip=host(qt_test_scope)
    with pytest.raises(ValueError):show_learning_library(footer,**values)
    assert library[1]==[]


def test_unknown_direct_topic_keeps_honest_browse_correction(qt_test_scope,library):
    window,footer,draft,strip=host(qt_test_scope)
    dialog=show_learning_library(footer,topic_id='learning:unknown-synthetic-topic')
    wait_for(lambda:dialog._task is None and 'not installed' in dialog.status.text())
    assert dialog._reader is None and dialog.results.count()>0
    dialog.close()


def test_native_root_source_opts_in_once_and_keeps_library_close_guard():
    root=Path(__file__).resolve().parents[1];tree=ast.parse((root/'qt_app/main_window.py').read_text(encoding='utf-8-sig'))
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='TagManagerWindow')
    opt=[n for n in ast.walk(cls) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='enable_notice_learning']
    assert len(opt)==1 and ast.unparse(opt[0].func.value)=='status.footer'
    close=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='closeEvent')
    first=next(n for n in close.body if isinstance(n,ast.If));assert ast.unparse(first.test)=='not close_learning_libraries(self)'
    assert any(isinstance(n,ast.Return) for n in first.body)
