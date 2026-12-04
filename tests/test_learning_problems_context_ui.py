"""Problems Help source joins; never construct ProblemsDialog or recovery actors."""
import ast
import json
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox,QLineEdit,QPushButton,QVBoxLayout
from shiboken6 import isValid

from qt_app.components import ContextHelpButton
from qt_app.help_content import SECTION_HELP
from qt_app.modal_feedback import FeedbackEnabledDialog
from test_learning_focused_help_ui import library,wait_for,capture

ROOT=Path(__file__).resolve().parents[1]


def producer():
    tree=ast.parse((ROOT/'qt_app/problems_dialog.py').read_text(encoding='utf-8-sig'))
    calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='ContextHelpButton']
    assert len(calls)==1;call=calls[0]
    assert ast.literal_eval(call.args[0])=='Problems'
    assert isinstance(call.args[1],ast.Call) and call.args[1].func.id=='section_help'
    context=ast.literal_eval(call.args[1].args[0]);assert context=='problems'
    assert next(ast.literal_eval(k.value) for k in call.keywords if k.arg=='learning_context')==context
    shortcuts=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='setShortcut' and ast.unparse(n.func.value)=='self.help_button']
    assert len(shortcuts)==1 and ast.literal_eval(shortcuts[0].args[0])=='F1'
    role=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='addButton' and n.args and ast.unparse(n.args[0])=='self.help_button']
    assert len(role)==1 and ast.unparse(role[0].args[1])=='QDialogButtonBox.HelpRole'
    return context,SECTION_HELP[context]


def test_problems_article_and_shared_guide_remain_one_qualified_body():
    context,body=producer();cohort=json.loads((ROOT/'resources/learning/bundled_topics.json').read_text(encoding='utf-8'))
    article=next(a for a in cohort['topics'] if a['topic_id']=='learning:problems-recovery')
    assert int(cohort['revision'])>=4 and article['body']==body and article['contexts']==[context]
    assert article['license']=='CC-BY-SA-4.0' and article['review_state']=='reviewed-source'
    for label in ['Edit Image Data','Repair in Generate','Review Location History','Organize into Library','Open Externally']:
        assert label in body
    assert 'exact recorded move identity' in body and 'not a universal undo' in body
    assert 'native execution are unqualified here' in body


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('entry',['f1','button'])
def test_problems_shared_entry_exact_topic_find_return_and_draft(qt_test_scope,library,theme,entry):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False)
    context,body=producer();owner=FeedbackEnabledDialog();layout=QVBoxLayout(owner)
    draft=QLineEdit('Synthetic held-item review stays unchanged');layout.addWidget(draft)
    buttons=QDialogButtonBox(QDialogButtonBox.Close);buttons.rejected.connect(owner.reject)
    button=ContextHelpButton('Problems',body,owner,learning_context=context);button.setShortcut('F1')
    buttons.addButton(button,QDialogButtonBox.HelpRole);layout.addWidget(buttons)
    qt_test_scope.show(owner,size=(720,420));wait_for(button.isVisible)
    owner.activateWindow();draft.setFocus();wait_for(draft.hasFocus)
    if entry=='f1':QTest.keyClick(draft,Qt.Key_F1)
    else:QTest.mouseClick(button,Qt.LeftButton)
    wait_for(lambda:button._help_dialog is not None and button._help_dialog.isVisible())
    guide=button._help_dialog;original=guide.guide.toPlainText();assert guide.windowTitle()=='Problems Help'
    group=theme+'-problems'
    if entry=='f1':capture(guide,group,'01_problems_source_guide')
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][0]._task is None and library[1][0]._reader is not None)
    dialog=library[1][0];reader=dialog._reader
    assert dialog._context=='problems' and dialog._current.topic.topic_id=='learning:problems-recovery'
    assert dialog.results.count()==1 and dialog.context_button.isChecked()
    assert library[0].history()[0][:2]==('learning:problems-recovery',dialog._current.topic.revision)
    if entry=='f1':
        capture(dialog,group,'02_exact_problems_library');capture(reader,group,'03_qualified_recovery_article')
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);wait_for(reader.find_text.hasFocus)
    QTest.keyClicks(reader.find_text,'history');assert 'Match ' in reader.find_status.text()
    if entry=='f1':capture(reader,group,'04_find_recovery_choice')
    return_button=next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library')
    QTest.mouseClick(return_button,Qt.LeftButton);wait_for(lambda:not isValid(reader) or not reader.isVisible())
    assert dialog.results.currentItem().data(Qt.UserRole)[0].topic.topic_id=='learning:problems-recovery'
    QTest.mouseClick(dialog.buttons.button(QDialogButtonBox.Close),Qt.LeftButton)
    wait_for(lambda:not isValid(dialog) or not dialog.isVisible());assert guide.guide.toPlainText()==original
    QTest.mouseClick(guide.findChild(QDialogButtonBox).button(QDialogButtonBox.Close),Qt.LeftButton)
    assert draft.text()=='Synthetic held-item review stays unchanged'
