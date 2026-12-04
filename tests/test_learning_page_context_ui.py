"""Real composed guide bodies with synthetic headers; no native page actors."""
import ast
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction,QKeySequence,QTextDocument
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox,QLineEdit,QMainWindow,QPushButton,QVBoxLayout,QWidget
from shiboken6 import isValid

from qt_app.components import PageHeader
from qt_app.help_content import workspace_help
from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
from test_learning_focused_help_ui import library,wait_for,capture

ROOT=Path(__file__).resolve().parents[1]
PAGES=[('qt_app/dataset_page.py','dataset'),('qt_app/ingest_page.py','ingest'),
 ('qt_app/knowledge_page.py','knowledge'),('qt_app/pages.py','dashboard'),
 ('qt_app/pages.py','setup'),('qt_app/automation_page.py','automation'),
 ('qt_app/review_page.py','review'),('qt_app/generation_page.py','generate'),
 ('qt_app/training_page.py','training')]


def source_header(path,context):
    tree=ast.parse((ROOT/path).read_text(encoding='utf-8-sig'))
    calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name)
           and n.func.id=='PageHeader' and any(isinstance(c,ast.Call) and isinstance(c.func,ast.Name)
               and c.func.id=='workspace_help' and ast.literal_eval(c.args[0])==context for c in ast.walk(n))]
    assert len(calls)==1
    call=calls[0];kw={k.arg:k.value for k in call.keywords};body=kw.get('help_text',call.args[2] if len(call.args)>2 else None)
    badge=next(ast.literal_eval(n.value) for n in ast.parse((ROOT/'qt_app/gallery.py').read_text(encoding='utf-8-sig')).body
               if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='IMAGE_BADGE_HELP' for t in n.targets))
    composed=isinstance(body,ast.BinOp)
    if composed:
        assert isinstance(body.op,ast.Add) and isinstance(body.right,ast.Name) and body.right.id=='IMAGE_BADGE_HELP'
        body=body.left
    assert isinstance(body,ast.Call) and body.func.id=='workspace_help' and ast.literal_eval(body.args[0])==context
    text=workspace_help(context)+(badge if composed else '')
    options={'learning_context':ast.literal_eval(kw['learning_context'])} if 'learning_context' in kw else {}
    return ast.literal_eval(call.args[0]),text,options,composed


@pytest.mark.parametrize('path,context',PAGES)
@pytest.mark.parametrize('theme',['dark','light'])
def test_workspace_f1_composed_guide_retains_exact_library_context(qt_test_scope,library,path,context,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False)
    title,text,options,composed=source_header(path,context)
    owner=QMainWindow();page=QWidget();owner.setCentralWidget(page);layout=QVBoxLayout(page)
    header=PageHeader(title,help_text=text,**options);layout.addWidget(header)
    draft=QLineEdit('Exact synthetic page draft');layout.addWidget(draft)
    action=QAction('Help for Current Page',owner);action.setShortcut(QKeySequence('F1'))
    owner.addAction(action);action.triggered.connect(header.show_help)
    qt_test_scope.show(owner,size=(720,420));owner.activateWindow();draft.setFocus();wait_for(draft.hasFocus)
    QTest.keyClick(draft,Qt.Key_F1);wait_for(lambda:header._help_dialog is not None)
    guide=header._help_dialog;original=guide.guide.toPlainText()
    expected=QTextDocument();expected.setMarkdown(text)
    assert original==expected.toPlainText()
    if composed:capture(guide,theme+'-'+context,'01_original_composed_guide')
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][0]._task is None)
    dialog=library[1][0]
    assert dialog._context==context,'Composed page guide lost its exact Learning context.'
    assert options=={'learning_context':context}
    wait_for(lambda:dialog._reader is not None)
    assert dialog._current.topic.topic_id==LEARNING_CONTEXT_TOPICS[context]
    assert library[0].history()[0][0]==LEARNING_CONTEXT_TOPICS[context]
    if composed:
        capture(dialog,theme+'-'+context,'02_exact_page_library')
    QTest.mouseClick(dialog.buttons.button(QDialogButtonBox.Close),Qt.LeftButton)
    wait_for(lambda:not isValid(dialog) or not dialog.isVisible())
    assert guide.guide.toPlainText()==original
    QTest.mouseClick(guide.findChild(QDialogButtonBox).button(QDialogButtonBox.Close),Qt.LeftButton)
    assert draft.text()=='Exact synthetic page draft'


@pytest.mark.parametrize('identity',[None,'unknown-explicit-page'])
def test_header_legacy_and_unknown_identity_do_not_guess_new_context(qt_test_scope,library,identity):
    owner=qt_test_scope.show(QWidget(),size=(720,420));layout=QVBoxLayout(owner)
    header=PageHeader('Synthetic page',help_text=workspace_help('dataset'),parent=owner,learning_context=identity)
    layout.addWidget(header);help_button=QPushButton('Help');layout.addWidget(help_button);help_button.clicked.connect(header.show_help)
    QTest.mouseClick(help_button,Qt.LeftButton);guide=header._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][0]._task is None)
    dialog=library[1][0]
    if identity is None:assert dialog._context=='dataset'
    else:assert dialog._context is None and 'No exact guidance mapping' in dialog.status.text()
    QTest.mouseClick(dialog.buttons.button(QDialogButtonBox.Close),Qt.LeftButton)
    wait_for(lambda:not isValid(dialog) or not dialog.isVisible())
    guide.close()
