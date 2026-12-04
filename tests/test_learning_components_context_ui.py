"""Real embedded Components UI with a no-IO fake factory; no native service/actions."""
import ast
import inspect
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox,QMessageBox,QPushButton,QScrollArea,QVBoxLayout
from shiboken6 import isValid

from qt_app.dialog_lifetime import LearningOwnerDialog
from qt_app.help_content import SECTION_HELP
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_dialog_owner_ui import discard_only_during_failure_cleanup

ROOT=Path(__file__).resolve().parents[1]


def host(scope,monkeypatch):
    import qt_app.dependency_dialog as module
    factory_calls=[]
    def factory(settings):
        factory_calls.append(settings);return SimpleNamespace(capability_profile='organizer-image')
    class NoIOService(module.DependencyService):
        def __new__(cls,settings):return factory(settings)
    monkeypatch.setattr(module,'DependencyService',NoIOService)
    owner=LearningOwnerDialog();owner.setWindowTitle('Synthetic Components reading workflow')
    layout=QVBoxLayout(owner);scroll=QScrollArea();scroll.setWidgetResizable(True)
    options={'embedded':True}
    if 'dependency_service_factory' in inspect.signature(module.DependencyDialog.__init__).parameters:
        options['dependency_service_factory']=factory
    panel=module.DependencyDialog(SimpleNamespace(),owner,**options)
    scroll.setWidget(panel);layout.addWidget(scroll)
    scope.show(owner,size=(1200,920));return owner,panel,scroll,factory_calls


def choose(panel,task):
    bar=panel.task_tabs.tabBar();QTest.mouseClick(bar,Qt.LeftButton,pos=bar.tabRect(panel.task_indexes[task]).center())
    assert panel.task_tabs.currentIndex()==panel.task_indexes[task]


def read(panel):
    guide=panel.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    return guide


def test_components_guide_is_exact_reviewed_article_and_source_scope():
    x=json.loads((ROOT/'resources/learning/bundled_topics.json').read_text(encoding='utf-8'))
    a=next(a for a in x['topics'] if a['topic_id']=='learning:components')
    assert int(x['revision'])>=6 and a['body']==SECTION_HELP['components']
    assert a['review_state']=='reviewed-source' and a['contexts']==['components']
    assert a['license']=='CC-BY-SA-4.0'
    for term in ['Install or Repair','Offline Transfer','Technical Inventory','Learning Packs','publisher authenticity','Confirmed setup queue','compatibility remain unqualified']:
        assert term in a['body']
    tree=ast.parse((ROOT/'qt_app/dependency_dialog.py').read_text(encoding='utf-8-sig'))
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='DependencyDialog')
    init=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='__init__')
    call=next(n for n in ast.walk(init) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='ContextHelpButton')
    assert next(ast.literal_eval(k.value) for k in call.keywords if k.arg=='learning_context')=='components'
    assert next(ast.unparse(k.value) for k in call.keywords if k.arg=='focus_scope')=='self'


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('task',['install','offline','inventory'])
@pytest.mark.parametrize('entry',['button','f1'])
def test_components_visible_tabs_help_exact_reading_and_return(qt_test_scope,library,monkeypatch,theme,task,entry):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False)
    owner,panel,scroll,calls=host(qt_test_scope,monkeypatch);choose(panel,task)
    before=(panel.task_tabs.currentIndex(),panel.intro_label.text(),panel.status.text())
    scroll.ensureWidgetVisible(panel.help_button);wait_for(panel.help_button.isVisible)
    group=theme+'-components'
    if entry=='f1':capture(owner,group,'01_'+task+'_task')
    owner.activateWindow();panel.help_button.setFocus();wait_for(panel.help_button.hasFocus)
    if entry=='f1':QTest.keyClick(panel.help_button,Qt.Key_F1)
    else:QTest.mouseClick(panel.help_button,Qt.LeftButton)
    wait_for(lambda:panel.help_button._help_dialog is not None and panel.help_button._help_dialog.isVisible())
    guide=panel.help_button._help_dialog;original=guide.guide.toPlainText()
    if entry=='f1' and task=='offline':capture(guide,group,'02_components_guide')
    read(panel)
    wait_for(lambda:library[1] and library[1][0]._task is None and library[1][0]._reader is not None)
    dialog=library[1][0];reader=dialog._reader
    assert dialog._context=='components' and dialog._current.topic.topic_id=='learning:components'
    assert dialog.results.count()==1 and dialog.context_button.isChecked()
    assert library[0].history()[0][0]=='learning:components'
    if entry=='f1' and task=='offline':capture(reader,group,'04_components_article')
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'pack')
    assert 'Match ' in reader.find_status.text()
    if entry=='f1' and task=='offline':capture(reader,group,'05_find_pack_authority')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton)
    wait_for(lambda:not isValid(reader) or not reader.isVisible())
    if entry=='f1' and task=='offline':capture(dialog,group,'03_exact_components_library')
    QTest.mouseClick(dialog.buttons.button(QDialogButtonBox.Close),Qt.LeftButton);wait_for(lambda:not isValid(dialog) or not dialog.isVisible())
    assert guide.guide.toPlainText()==original;guide.close()
    assert (panel.task_tabs.currentIndex(),panel.intro_label.text(),panel.status.text())==before
    assert len(calls)==1 and panel._task is None and getattr(panel,'_video_review_task',None) is None


@pytest.mark.parametrize('route',['close','reject'])
def test_components_reading_refusal_precedes_custom_close_effects(qt_test_scope,library,monkeypatch,route):
    owner,panel,scroll,calls=host(qt_test_scope,monkeypatch)
    # Promote the already no-IO component, without the modal constructor's inventory refresh.
    panel.setParent(None,Qt.Dialog);qt_test_scope.show(panel,size=(1200,920))
    QTest.mouseClick(panel.help_button,Qt.LeftButton);read(panel)
    wait_for(lambda:library[1] and library[1][0]._task is None and library[1][0]._reader is not None)
    dialog=library[1][0];dialog._reader.close();QTest.mouseClick(dialog.notes_button,Qt.LeftButton);QTest.keyClicks(dialog.note,'Synthetic component reading note')
    cancelled=[];unsubscribed=[];callback=lambda:None
    video_branch=hasattr(panel,'cancel_video_review')
    if video_branch:panel._video_review_task=object()
    panel._queue_event_callback=callback
    panel.state=SimpleNamespace(events=SimpleNamespace(unsubscribe=lambda *a:unsubscribed.append(a)))
    if video_branch:monkeypatch.setattr(panel,'cancel_video_review',lambda:cancelled.append('cancel'))
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    getattr(panel,route)();assert panel.isVisible() and not cancelled and not unsubscribed
    assert panel._queue_event_callback is callback and not getattr(panel,'_video_review_closing',False)
    QTest.mouseClick(dialog.save_note_button,Qt.LeftButton);wait_for(lambda:dialog._task is None)
    assert library[0].note('learning:components')=='Synthetic component reading note'
    if video_branch:
        getattr(panel,route)();assert cancelled==['cancel'] and panel.isVisible() and not unsubscribed
        panel._video_review_task=None
    elif route=='reject':
        panel.reject();assert not panel.isVisible();panel.show()
    panel.close();assert not panel.isVisible() and len(unsubscribed)==1


def test_components_existing_close_effects_without_learning(qt_test_scope,monkeypatch):
    owner,panel,scroll,calls=host(qt_test_scope,monkeypatch);cancelled=[]
    if hasattr(panel,'cancel_video_review'):
        panel._video_review_task=object();monkeypatch.setattr(panel,'cancel_video_review',lambda:cancelled.append('cancel'))
        panel.reject();assert panel.isVisible() and cancelled==['cancel']
        panel._video_review_task=None
    panel.close();assert not panel.isVisible() and len(calls)==1


def test_embedded_pane_close_does_not_own_surrounding_reading(qt_test_scope,library,monkeypatch):
    owner,panel,scroll,calls=host(qt_test_scope,monkeypatch)
    QTest.mouseClick(panel.help_button,Qt.LeftButton);read(panel)
    wait_for(lambda:library[1] and library[1][0]._task is None and library[1][0]._reader is not None)
    dialog=library[1][0];dialog._reader.close();QTest.mouseClick(dialog.notes_button,Qt.LeftButton);QTest.keyClicks(dialog.note,'Outer reading note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    panel.close();assert not panel.isVisible() and dialog.isVisible()
    owner.close();assert owner.isVisible() and dialog.note.toPlainText()=='Outer reading note'
    QTest.mouseClick(dialog.save_note_button,Qt.LeftButton);wait_for(lambda:dialog._task is None)
    owner.close();assert not owner.isVisible()
