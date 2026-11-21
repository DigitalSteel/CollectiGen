"""Focused F1 source components; never construct native Root/editor/move actors."""
import ast
import json
import os
from pathlib import Path
from time import monotonic

import pytest
import qt_visual_test as visual
from PySide6.QtCore import QCoreApplication,QEvent,Qt
from PySide6.QtGui import QAction,QFont,QFontDatabase,QKeySequence
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialogButtonBox,QLineEdit,QMainWindow,QPushButton,QVBoxLayout,QWidget
from shiboken6 import isValid

from core.learning_library import LearningLibrary,bundled_cohort
from qt_app.components import ContextHelpButton,PageHeader,show_focused_context_help
from qt_app.modal_feedback import FeedbackEnabledDialog

ROOT=Path(__file__).resolve().parents[1]
PRODUCERS=[('qt_app/automation_page.py','Related Tag Suggestions','related-tags','layout.parentWidget()'),
 ('qt_app/pages.py','AI Descriptions','ai-descriptions','description_defaults'),
 ('qt_app/pages.py','AI Tag Models','ai-tag-models','tagger_panel'),
 ('qt_app/image_data_editor.py','Image Data Editor','image-data','self'),
 ('qt_app/library_move_dialog.py','Move to Library','library-move','self')]


def wait_for(predicate):
    deadline=monotonic()+10
    while not predicate() and monotonic()<deadline:QTest.qWait(10)
    assert predicate()


def capture(widget,group,name):
    root=os.environ.get('LRN_FOCUS_CAPTURE_DIR')
    if not root:return
    out=Path(root)/group;out.mkdir(parents=True,exist_ok=True)
    assert not (out/(name+'.png')).exists()
    previous=visual.OUTPUT
    try:
        visual.OUTPUT=out
        result=visual.capture(QApplication.instance(),widget,name,widget.width(),widget.height())
    finally:visual.OUTPUT=previous
    with (out/'geometry.jsonl').open('a',encoding='utf-8') as stream:stream.write(json.dumps(result)+'\n')
    assert result['issues']==[]


def producer(path,title):
    calls=[n for n in ast.walk(ast.parse((ROOT/path).read_text(encoding='utf-8-sig')))
           if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='ContextHelpButton'
           and ast.literal_eval(n.args[0])==title]
    assert len(calls)==1
    call=calls[0];kw={k.arg:k.value for k in call.keywords}
    text='Synthetic move plan only; no image data inspected.' if title=='Move to Library' else ast.literal_eval(call.args[1])
    return text,ast.literal_eval(kw['learning_context']),ast.unparse(kw['focus_scope'])


def page_host(scope):
    owner=QMainWindow();page=QWidget();owner.setCentralWidget(page);layout=QVBoxLayout(page)
    header=PageHeader('Synthetic Workspace',help_text='## Page guide\n\nOriginal fallback guidance.')
    layout.addWidget(header)
    action=QAction('Help for This Page',owner);action.setShortcut(QKeySequence('F1'));owner.addAction(action)
    action.triggered.connect(lambda:show_focused_context_help(page,QApplication.focusWidget()) or header.show_help())
    scope.show(owner,size=(720,420))
    return owner,page,layout,header


@pytest.fixture
def library(qt_test_scope,tmp_path,monkeypatch):
    from qt_app import learning_help_search as helper
    from qt_app.learning_library_dialog import LearningLibraryDialog
    library=LearningLibrary(tmp_path/'explicit-focused-reading',bundled_cohort());created=[]
    def create(parent,context,*,topic_id=None):
        dialog=LearningLibraryDialog(parent,library=library,context=context,
            topic_id=topic_id if topic_id is not None else helper.LEARNING_CONTEXT_TOPICS.get(context))
        created.append(dialog);return dialog
    monkeypatch.setattr(helper,'_new_learning_library_dialog',create)
    font=QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf');assert font>=0
    qt_test_scope.app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0],10))
    yield library,created
    assert QFontDatabase.removeApplicationFont(font)


@pytest.mark.parametrize('path,title,context,expression',PRODUCERS)
@pytest.mark.parametrize('theme',['dark','light'])
def test_f1_focused_scope_reaches_exact_existing_guide_and_library(qt_test_scope,library,path,title,context,expression,theme):
    from qt_app.theme import apply_theme
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    apply_theme(qt_test_scope.app,theme,False)
    body,identity,binding=producer(path,title);assert identity==context and binding==expression
    if expression=='self':
        owner=FeedbackEnabledDialog();layout=QVBoxLayout(owner);scope=owner
        qt_test_scope.show(owner,size=(720,420))
    else:
        owner,page,outer,header=page_host(qt_test_scope)
        scope=QWidget(page);outer.addWidget(scope);layout=QVBoxLayout(scope)
    field=QLineEdit('Exact synthetic working draft',scope);layout.addWidget(field)
    button=ContextHelpButton(title,body,scope,learning_context=context,focus_scope=scope);layout.addWidget(button)
    wait_for(button.isVisible)
    owner.activateWindow();field.setFocus();wait_for(field.hasFocus)
    group=theme+'-'+context;capture(owner,group,'01_focused_working_draft')
    QTest.keyClick(field,Qt.Key_F1)
    wait_for(lambda:button._help_dialog is not None and button._help_dialog.isVisible())
    guide=button._help_dialog;assert guide.windowTitle()==title+' Help'
    capture(guide,group,'02_exact_original_guide')
    # Raising the same guide cannot replace the entry point or its draft.
    owner.activateWindow();field.setFocus();wait_for(field.hasFocus);QTest.keyClick(field,Qt.Key_F1)
    assert button._help_dialog is guide
    open_library=next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library')
    QTest.mouseClick(open_library,Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][0]._task is None and library[1][0]._reader is not None)
    dialog=library[1][0];topic=LEARNING_CONTEXT_TOPICS[context]
    assert dialog._context==context and dialog._current.topic.topic_id==topic
    assert library[0].history()[0][:2]==(topic,'1')
    reader=dialog._reader
    capture(reader,group,'04_exact_article')
    reader.close()
    capture(dialog,group,'03_exact_context_library')
    QTest.mouseClick(dialog.buttons.button(QDialogButtonBox.Close),Qt.LeftButton)
    wait_for(lambda:not isValid(dialog) or not dialog.isVisible())
    QTest.mouseClick(guide.findChild(QDialogButtonBox).button(QDialogButtonBox.Close),Qt.LeftButton)
    assert field.text()=='Exact synthetic working draft'


def test_nearest_scope_and_page_fallback_preserve_keyboard_draft(qt_test_scope):
    owner,page,layout,header=page_host(qt_test_scope)
    outer=QWidget(page);layout.addWidget(outer);ol=QVBoxLayout(outer)
    parent=ContextHelpButton('Parent','Parent guide',outer,focus_scope=outer);ol.addWidget(parent)
    inner=QWidget(outer);ol.addWidget(inner);il=QVBoxLayout(inner)
    child=ContextHelpButton('Nearest','Nearest guide',inner,focus_scope=inner);il.addWidget(child)
    field=QLineEdit('unchanged draft',inner);il.addWidget(field)
    wait_for(lambda:child.isVisible() and parent.isVisible())
    owner.activateWindow();field.setFocus();wait_for(field.hasFocus);QTest.keyClick(field,Qt.Key_F1)
    wait_for(lambda:child._help_dialog is not None);assert parent._help_dialog is None and header._help_dialog is None
    child._help_dialog.close();child.setEnabled(False)
    owner.activateWindow();field.setFocus();wait_for(field.hasFocus);QTest.keyClick(field,Qt.Key_F1)
    wait_for(lambda:parent._help_dialog is not None);parent._help_dialog.close();parent.hide()
    owner.activateWindow();field.setFocus();wait_for(field.hasFocus);QTest.keyClick(field,Qt.Key_F1)
    wait_for(lambda:header._help_dialog is not None);assert field.text()=='unchanged draft'


def test_foreign_focus_and_deleted_binding_do_not_hijack_help(qt_test_scope):
    owner,page,layout,header=page_host(qt_test_scope)
    section=QWidget(page);layout.addWidget(section);sl=QVBoxLayout(section)
    field=QLineEdit(section);sl.addWidget(field)
    button=ContextHelpButton('Deleted','Deleted guide',section,focus_scope=section);sl.addWidget(button)
    button.deleteLater();QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
    assert not isValid(button) and not show_focused_context_help(page,field)
    other=qt_test_scope.show(QWidget(),size=(300,180));foreign=QLineEdit(other);foreign.show()
    assert not show_focused_context_help(page,foreign)
    dialog=FeedbackEnabledDialog(owner);QVBoxLayout(dialog);inside=QLineEdit(dialog);dialog.layout().addWidget(inside)
    dialog.show();assert not show_focused_context_help(page,inside)
    assert not show_focused_context_help(page,None)


def test_multiple_dialog_scopes_share_one_f1_dispatch(qt_test_scope):
    owner=FeedbackEnabledDialog();layout=QVBoxLayout(owner);fields=[];buttons=[]
    for name in ['First','Second']:
        section=QWidget(owner);layout.addWidget(section);sl=QVBoxLayout(section)
        field=QLineEdit(name,section);sl.addWidget(field);fields.append(field)
        button=ContextHelpButton(name,name+' guidance',section,focus_scope=section);sl.addWidget(button);buttons.append(button)
    qt_test_scope.show(owner,size=(700,400))
    from PySide6.QtGui import QShortcut
    assert len([s for s in owner.findChildren(QShortcut) if s.key()==QKeySequence('F1')])==1
    for field,button in zip(fields,buttons):
        owner.activateWindow();field.setFocus();wait_for(field.hasFocus);QTest.keyClick(field,Qt.Key_F1)
        wait_for(lambda:button._help_dialog is not None);button._help_dialog.close()


def test_root_source_calls_focused_resolver_before_page_fallback():
    tree=ast.parse((ROOT/'qt_app/main_window.py').read_text(encoding='utf-8-sig'))
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='TagManagerWindow')
    method=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='show_current_help')
    calls=[n for n in ast.walk(method) if isinstance(n,ast.Call)]
    focused=next(n for n in calls if isinstance(n.func,ast.Name) and n.func.id=='show_focused_context_help')
    header=next(n for n in calls if isinstance(n.func,ast.Attribute) and n.func.attr=='findChild')
    assert focused.lineno<header.lineno and ast.unparse(focused.args[0])=='page'
