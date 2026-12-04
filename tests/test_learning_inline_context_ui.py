"""Exact inline Help joins in isolated components; owning pages/Root never run."""
import ast
import json
import os
from pathlib import Path
from time import monotonic

import pytest
import qt_visual_test as visual
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont,QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox,QPushButton,QVBoxLayout,QWidget
from shiboken6 import isValid

from core.learning_library import LearningLibrary,bundled_cohort
from qt_app.help_content import WORKSPACE_HELP

ROOT=Path(__file__).resolve().parents[1]
PRODUCERS=[
 ('qt_app/automation_page.py','Related Tag Suggestions','related-tags'),
 ('qt_app/image_data_editor.py','Image Data Editor','image-data'),
 ('qt_app/library_move_dialog.py','Move to Library','library-move'),
 ('qt_app/pages.py','AI Descriptions','ai-descriptions'),
 ('qt_app/pages.py','AI Tag Models','ai-tag-models'),
]

def wait_for(predicate):
    deadline=monotonic()+10
    while not predicate() and monotonic()<deadline:QTest.qWait(10)
    assert predicate()

def producer(path,title):
    tree=ast.parse((ROOT/path).read_text(encoding='utf-8-sig'))
    calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name)
        and n.func.id=='ContextHelpButton' and ast.literal_eval(n.args[0])==title]
    assert len(calls)==1
    call=calls[0]
    context=next(ast.literal_eval(k.value) for k in call.keywords if k.arg=='learning_context')
    # Move's original guide incorporates the current plan; never execute that
    # page or discover a live plan to build a Help component fixture.
    body=('Synthetic move preview only; no images inspected.' if title=='Move to Library'
          else ast.literal_eval(call.args[1]))
    return context,body

@pytest.fixture
def source_library(qt_test_scope,tmp_path,monkeypatch):
    from qt_app import learning_help_search as helper
    from qt_app.learning_library_dialog import LearningLibraryDialog
    library=LearningLibrary(tmp_path/'explicit-inline-reading',bundled_cohort())
    created=[]
    def create(parent,context):
        dialog=LearningLibraryDialog(parent,library=library,context=context,
            topic_id=helper.LEARNING_CONTEXT_TOPICS.get(context))
        created.append(dialog);return dialog
    monkeypatch.setattr(helper,'_new_learning_library_dialog',create)
    font=QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf');assert font>=0
    qt_test_scope.app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0],10))
    yield library,created
    assert QFontDatabase.removeApplicationFont(font)

@pytest.mark.parametrize('path,title,context',PRODUCERS)
@pytest.mark.parametrize('theme',['dark','light'])
def test_producer_identity_to_visible_shared_button_exact_topic(qt_test_scope,source_library,path,title,context,theme):
    from qt_app.components import ContextHelpButton
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    from qt_app.theme import apply_theme
    library,created=source_library
    declared,body=producer(path,title);assert declared==context
    apply_theme(qt_test_scope.app,theme,False)
    host=QWidget();layout=QVBoxLayout(host)
    button=ContextHelpButton(title,body,host,learning_context=declared);layout.addWidget(button)
    qt_test_scope.show(host,size=(420,140))
    QTest.mouseClick(button,Qt.LeftButton)
    origin=button._help_dialog;original=origin.guide.toPlainText()
    open_library=next(b for b in origin.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library')
    QTest.mouseClick(open_library,Qt.LeftButton)
    dialog=created[0]
    wait_for(lambda: dialog._task is None and dialog._reader is not None and dialog._reader.isVisible())
    expected=LEARNING_CONTEXT_TOPICS[context]
    assert dialog._context==context and dialog.context_button.isChecked()
    assert dialog._current.topic.topic_id==expected and context in dialog._current.contexts
    assert library.history()[0][:2]==(expected,'1')
    assert dialog.results.count()==1
    assert dialog._current.topic.title in dialog._reader.windowTitle()
    first_reader=dialog._reader
    return_button=next(b for b in first_reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library')
    QTest.mouseClick(return_button,Qt.LeftButton)
    wait_for(lambda:not isValid(first_reader) or not first_reader.isVisible())
    assert dialog.results.currentItem().data(Qt.UserRole)[0].topic.topic_id==expected
    assert dialog.open_button.isEnabled()
    wait_for(dialog.results.hasFocus)
    QTest.keyClick(dialog.results,Qt.Key_Return)
    wait_for(lambda:dialog._task is None and dialog._reader is not first_reader and dialog._reader.isVisible())
    assert dialog._current.topic.topic_id==expected
    QTest.mouseClick(open_library,Qt.LeftButton);assert len(created)==1
    capture_root=os.environ.get('LRN_INLINE_CAPTURE_DIR')
    if capture_root:
        out=Path(capture_root)/f'{theme}-{context}';out.mkdir(parents=True,exist_ok=False)
        QTest.qWait(50)
        for name,widget in [('01_original_help',origin),('02_exact_context_library',dialog)]:
            assert widget.grab().save(str(out/(name+'.png')))
        previous=visual.OUTPUT
        try:
            visual.OUTPUT=out
            report=visual.capture(qt_test_scope.app,dialog._reader,'03_exact_article',640,520)
        finally:visual.OUTPUT=previous
        (out/'geometry.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        assert report['issues']==[]
    QTest.mouseClick(dialog.buttons.button(QDialogButtonBox.Close),Qt.LeftButton)
    wait_for(lambda:not isValid(dialog) or not dialog.isVisible())
    assert origin.guide.toPlainText()==original
    QTest.mouseClick(origin.findChild(QDialogButtonBox).button(QDialogButtonBox.Close),Qt.LeftButton)

@pytest.mark.parametrize('theme',['dark','light'])
def test_unknown_explicit_context_does_not_fall_back_to_matching_body(qt_test_scope,source_library,theme):
    from qt_app.components import ContextHelpButton
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False)
    host=qt_test_scope.show(QWidget(),size=(420,140));layout=QVBoxLayout(host)
    button=ContextHelpButton('Unknown context',WORKSPACE_HELP['dataset'],host,learning_context='unknown-synthetic-context')
    layout.addWidget(button);QTest.mouseClick(button,Qt.LeftButton)
    origin=button._help_dialog
    QTest.mouseClick(next(b for b in origin.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    dialog=source_library[1][0]
    wait_for(lambda:dialog._task is None and 'topics shown' in dialog.status.text())
    assert dialog._context is None and not dialog.context_button.isEnabled()
    assert dialog._reader is None and 'No exact guidance mapping' in dialog.status.text()
    capture_root=os.environ.get('LRN_INLINE_UNKNOWN_CAPTURE_DIR')
    if capture_root:
        out=Path(capture_root)/f'{theme}-unknown-context';out.mkdir(parents=True,exist_ok=False)
        previous=visual.OUTPUT
        try:
            visual.OUTPUT=out
            report=visual.capture(qt_test_scope.app,dialog,'01_unmapped_browse',960,680)
        finally:visual.OUTPUT=previous
        (out/'geometry.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        assert report['issues']==[]
    dialog.close();origin.close()
