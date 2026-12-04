"""Real shared legacy Help search; synthetic owners/topics, no native Root/Reader."""
import ast
from pathlib import Path
from threading import Event

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QDialogButtonBox,QLineEdit,QMainWindow,QPushButton,QVBoxLayout
from shiboken6 import isValid

from qt_app.components import ContextHelpButton
from qt_app.dialog_lifetime import LearningOwnerDialog
from qt_app.learning_help_search import close_learning_libraries
from test_learning_focused_help_ui import wait_for
from test_learning_dialog_owner_ui import owner_theme,capture


class SyntheticWindow(QMainWindow):
    def closeEvent(self,event):
        if not close_learning_libraries(self):event.ignore();return
        super().closeEvent(event)


def make(scope,monkeypatch,window=False):
    import qt_app.learning_help_search as ui
    from core.learning_help_catalog import help_guide_topics
    topics=help_guide_topics([('synthetic:owner','Synthetic reading','## Recovery\n\nReview before retry.','synthetic:G12')])
    monkeypatch.setattr(ui,'bundled_help_topics',lambda:topics)
    owner=SyntheticWindow() if window else LearningOwnerDialog()
    if window:
        from PySide6.QtWidgets import QWidget
        body=QWidget();owner.setCentralWidget(body)
    else:body=owner
    layout=QVBoxLayout(body);draft=QLineEdit('Exact originating draft');layout.addWidget(draft)
    button=ContextHelpButton('Synthetic owner',topics[0].body,body);layout.addWidget(button)
    scope.show(owner,size=(720,420));QTest.mouseClick(button,Qt.LeftButton)
    guide=button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton)
    return owner,draft,guide,guide._learning_search_dialog


def trigger(owner,draft,kind):
    if kind=='escape':
        owner.activateWindow();draft.setFocus();wait_for(draft.hasFocus);QTest.keyClick(draft,Qt.Key_Escape)
    elif kind=='qt-accept':QDialog.accept(owner)
    elif kind=='qt-reject':QDialog.reject(owner)
    elif kind=='done':owner.done(7)
    else:getattr(owner,kind)()


@pytest.mark.parametrize('kind',['accept','reject','done','close','escape','qt-accept','qt-reject','window-close'])
@pytest.mark.parametrize('owner_theme',['dark','light'],indirect=True)
def test_owner_waits_for_real_legacy_search_return_without_library(qt_test_scope,monkeypatch,kind,owner_theme):
    import qt_app.learning_help_search as ui
    entered,release=Event(),Event()
    def held(*a,**kw):
        entered.set();assert release.wait(10);assert not kw['should_continue']()
        raise InterruptedError('synthetic owner drain')
    monkeypatch.setattr(ui,'search_help_guides',held)
    window=kind=='window-close';owner,draft,guide,search=make(qt_test_scope,monkeypatch,window)
    finished=[]
    if not window:owner.finished.connect(finished.append)
    route='close' if window else kind
    group=owner_theme+'-owner-'+kind
    try:
        QTest.keyClicks(search.query,'review');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        if kind in {'accept','window-close'}:capture(search,group,'01_legacy_search_pending')
        trigger(owner,draft,route)
        assert owner.isVisible() and finished==[], 'Owner finished while legacy Help search was physically active.'
        assert isValid(search) and search._task is not None and search._closing
        assert not search._lifetime.is_set() and 'Closing' in search.status.text()
        assert draft.text()=='Exact originating draft'
        trigger(owner,draft,route)
        assert owner.isVisible() and finished==[] and search._task is not None
        if kind in {'accept','window-close'}:capture(search,group,'02_owner_waits_for_physical_return')
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible())
        assert owner.isVisible() and finished==[] and draft.text()=='Exact originating draft'
        if kind in {'accept','window-close'}:
            # Finish the separate guide window before auditing the owner's geometry.
            QTest.mouseClick(guide.findChild(QDialogButtonBox).button(QDialogButtonBox.Close),Qt.LeftButton)
            capture(owner,group,'03_owner_retained_after_drain')
        trigger(owner,draft,route);assert not owner.isVisible()
        if not window:assert finished==[7 if kind=='done' else 1 if kind in {'accept','qt-accept'} else 0]
    finally:
        if isValid(search):search.close()
        release.set()
        if isValid(search):wait_for(lambda:not isValid(search) or search._task is None)


def test_hidden_search_is_still_an_owned_physical_task(qt_test_scope,monkeypatch):
    import qt_app.learning_help_search as ui
    entered,release=Event(),Event()
    def held(*a,**kw):entered.set();assert release.wait(10);raise InterruptedError('synthetic hidden drain')
    monkeypatch.setattr(ui,'search_help_guides',held);owner,draft,guide,search=make(qt_test_scope,monkeypatch)
    try:
        QTest.keyClicks(search.query,'review');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        search.hide();owner.accept();assert owner.isVisible() and search._task is not None
        release.set();wait_for(lambda:not isValid(search) or search._task is None)
        owner.accept();assert not owner.isVisible()
    finally:
        if isValid(search):search.close()
        release.set()
        if isValid(search):wait_for(lambda:not isValid(search) or search._task is None)


def test_idle_search_and_no_child_preserve_original_results(qt_test_scope,monkeypatch):
    owner,draft,guide,search=make(qt_test_scope,monkeypatch);finished=[];owner.finished.connect(finished.append)
    owner.done(7);assert not owner.isVisible() and finished==[7]
    plain=qt_test_scope.show(LearningOwnerDialog(),size=(640,320));results=[];plain.finished.connect(results.append)
    plain.done(9);assert results==[9]


def test_native_root_retains_existing_guard_join_source_only():
    p=Path(__file__).resolve().parents[1]/'qt_app/main_window.py';t=ast.parse(p.read_text(encoding='utf-8-sig'))
    c=next(n for n in t.body if isinstance(n,ast.ClassDef) and n.name=='TagManagerWindow')
    close=next(n for n in c.body if isinstance(n,ast.FunctionDef) and n.name=='closeEvent')
    first=next(n for n in close.body if isinstance(n,ast.If));assert ast.unparse(first.test)=='not close_learning_libraries(self)'
