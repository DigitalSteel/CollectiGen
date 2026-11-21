"""Synthetic setup-export preview; no saved-file acquisition or publication."""
from pathlib import Path
import copy,os
from types import SimpleNamespace
from threading import Event
import json,pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QVBoxLayout,QLineEdit,QPushButton,QMessageBox
from shiboken6 import isValid
from test_learning_focused_help_ui import library,wait_for,capture


def make(scope,tmp_path,monkeypatch,*,unsupported=False):
    from core.paths import USER_DATA_DIR
    from core.generation_recipes import make_manual_recipe
    from qt_app import generation_saved_work_dialog as module
    repo=Path(__file__).resolve().parents[1]
    assert tmp_path.resolve().is_relative_to(repo)
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    assert USER_DATA_DIR.resolve().is_relative_to(repo)
    calls=[]
    def forbidden(*args,**kwargs):calls.append('forbidden');raise AssertionError('Actual saved-work/file/picker/publication forbidden')
    for name in ['review_setup_export','export_reviewed_setup','export_selected_saved_work','import_selected_saved_work','list_recent_saved_work','read_recipe_import_evidence']:
        monkeypatch.setattr(module,name,forbidden)
    monkeypatch.setattr(module.QFileDialog,'getSaveFileName',forbidden)
    monkeypatch.setattr(module.QFileDialog,'getOpenFileName',forbidden)
    settings={'steps':24,'width':1024,'height':1024}
    if unsupported:settings['vae']=''
    recipe=make_manual_recipe('Synthetic export review',[{'kind':'style','text':'Synthetic authored words'}],negative_prompt='',settings=settings)
    review={'recipe':recipe};before=copy.deepcopy(review)
    parent=QDialog();layout=QVBoxLayout(parent);draft=QLineEdit('Independent parent draft',parent);layout.addWidget(draft)
    d=module.SetupExportReviewDialog(review,parent);d.setModal(True)
    scope.show(parent,size=(400,180));scope.show(d,size=(780,560));results=[];d.finished.connect(results.append)
    return SimpleNamespace(d=d,parent=parent,draft=draft,review=review,before=before,calls=calls,results=results,scope=scope)


@pytest.fixture
def owner(qt_test_scope,tmp_path,monkeypatch):
    o=make(qt_test_scope,tmp_path,monkeypatch);yield o
    assert not o.calls and o.review==o.before and o.draft.text()=='Independent parent draft'
    if isValid(o.d):o.d.reject()
    o.parent.close()


def state(o):
    d=o.d
    return (d.format.currentData(),d.include_prompts.isChecked(),d.disclosure.isChecked(),d.details.toPlainText(),
        tuple((d.fields.topLevelItem(i).text(0),d.fields.topLevelItem(i).text(1)) for i in range(d.fields.topLevelItemCount())),
        d.scope.text(),d.status.text(),d.export_button.isEnabled(),d.isVisible(),d.result(),tuple(o.results),tuple(o.calls),
        copy.deepcopy(o.review),o.draft.text())


class Reading(QDialog):
    def __init__(self,parent,marker):
        super().__init__(parent);self.setProperty(marker,True);self.refuse=True;self.show()
    def closeEvent(self,event):
        if self.refuse:event.ignore()
        else:super().closeEvent(event)


def opt_in(d):
    d.activateWindow();d.include_prompts.setFocus();wait_for(d.include_prompts.hasFocus)
    assert not d.include_prompts.isChecked();QTest.keyClick(d.include_prompts,Qt.Key_Space)
    assert d.include_prompts.isChecked() and 'Synthetic authored words' in d.details.toPlainText()


def choose_format(d,index):
    d.activateWindow();d.format.setFocus();wait_for(d.format.hasFocus)
    QTest.keyClick(d.format,Qt.Key_End if index else Qt.Key_Home)
    assert d.format.currentIndex()==index


def read(d,library):
    QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
    return guide,library[1][-1]


def scroll(browser,host,group,prefix):
    QTest.keyClick(browser,Qt.Key_Home,Qt.ControlModifier);bar=browser.verticalScrollBar();n=0
    while True:
        capture(host,group,f'{prefix}_{n:02d}');n+=1
        if bar.value()==bar.maximum():break
        bar.setValue(min(bar.maximum(),bar.value()+max(1,bar.pageStep()-24)));QTest.qWait(15)


def test_exact_setup_export_guide_and_current_cohort():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    c=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    a=next(x for x in c['topics'] if x['topic_id']=='learning:generation-setup-export')
    assert a['body']==SECTION_HELP['generation-setup-export']==json.loads(Path('docs/LEARNING_SETUP_EXPORT_PLAN.json').read_bytes())['new_guide']['body']
    assert LEARNING_CONTEXT_TOPICS['generation-setup-export']==a['topic_id']


@pytest.mark.parametrize('method',['accept','reject','done','close'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_export_review_completion_preserves_owned_reading(owner,method,marker):
    child=Reading(owner.d,marker);before=state(owner)
    if method=='done':owner.d.done(QDialog.Accepted)
    else:getattr(owner.d,method)()
    assert state(owner)==before
    child.refuse=False;child.close();QTest.qWait(30);assert state(owner)==before


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_export_f1_full_guide_and_projection_retained(owner,library,theme):
    from qt_app.theme import apply_theme
    d=owner.d;apply_theme(owner.scope.app,theme,False);group=theme+'-setup-export-guide'
    assert not d.include_prompts.isChecked() and 'Synthetic authored words' not in d.details.toPlainText()
    capture(d,group,'01_default_no_prompt_sharing');opt_in(d);choose_format(d,1)
    payload=json.loads(d.details.toPlainText())['Synthetic export review']['param_map']
    assert payload['prompt']=='Synthetic authored words' and payload['negativeprompt']=='' and payload['steps']=='24'
    QTest.mouseClick(d.disclosure,Qt.LeftButton);assert d.details.isVisible();before=state(owner)
    capture(d,group,'02_exact_swarm_prompt_opt_in')
    d.activateWindow();d.include_prompts.setFocus();wait_for(d.include_prompts.hasFocus);QTest.keyClick(d.include_prompts,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None);guide=d.help_button._help_dialog;assert guide.windowTitle()=='Review Setup Export Help'
    scroll(guide.guide,guide,group,'03_help');guide.close();guide,lib=read(d,library);assert lib._context=='generation-setup-export'
    r=lib._reader;scroll(r.guide,r,group,'04_reader');QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier)
    QTest.keyClicks(r.find_text,'not anonymization');QTest.keyClick(r.find_text,Qt.Key_Return);assert r.guide.textCursor().hasSelection()
    r.close();lib.close();guide.close();assert state(owner)==before
    QTest.mouseClick(d.export_button,Qt.LeftButton);assert owner.results==[QDialog.Accepted] and not owner.calls


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('action',['accept','cancel'])
def test_failed_note_holds_export_review_result_until_explicit_retry(owner,library,monkeypatch,theme,action):
    from qt_app.theme import apply_theme
    d=owner.d;apply_theme(owner.scope.app,theme,False);opt_in(d);choose_format(d,1)
    guide,lib=read(d,library);lib._reader.close();QTest.mouseClick(lib.notes_button,Qt.LeftButton);lib.note.setFocus();QTest.keyClicks(lib.note,'Independent export-review note')
    save=library[0].save_note
    def fail(*a,**k):raise OSError('Synthetic export-review note unavailable')
    monkeypatch.setattr(library[0],'save_note',fail);monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);before=state(owner)
    button=d.export_button if action=='accept' else d.cancel_button
    QTest.mouseClick(button,Qt.LeftButton);assert state(owner)==before
    group=theme+'-setup-export-'+action;capture(lib,group,'01_failed_note_holds_result')
    monkeypatch.setattr(library[0],'save_note',save);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
    assert library[0].note('learning:generation-setup-export')=='Independent export-review note';QTest.qWait(40);assert state(owner)==before
    lib.close();guide.close();capture(d,group,'02_deliberate_retry_ready');QTest.mouseClick(button,Qt.LeftButton)
    assert owner.results==[QDialog.Accepted if action=='accept' else QDialog.Rejected] and not owner.calls


@pytest.mark.parametrize('theme',['dark','light'])
def test_unsupported_swarm_review_recovers_to_native_without_recipe_change(qt_test_scope,tmp_path,monkeypatch,theme):
    from qt_app.theme import apply_theme
    o=make(qt_test_scope,tmp_path,monkeypatch,unsupported=True);d=o.d
    try:
        apply_theme(o.scope.app,theme,False);group=theme+'-setup-export-format';choose_format(d,1)
        assert not d.export_button.isEnabled() and 'CollectiGen JSON' in d.status.text() and not d.details.toPlainText()
        capture(d,group,'01_unsupported_swarm_held');choose_format(d,0)
        assert d.export_button.isEnabled() and json.loads(d.details.toPlainText())['settings']['vae']==''
        capture(d,group,'02_native_recovery');QTest.mouseClick(d.export_button,Qt.LeftButton)
        assert o.results==[QDialog.Accepted] and o.review==o.before and not o.calls
    finally:d.reject();o.parent.close()


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('action',['accept','cancel'])
def test_delayed_export_help_holds_result_without_replay(owner,monkeypatch,theme,action):
    from qt_app.theme import apply_theme
    from qt_app import learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    d=owner.d;apply_theme(owner.scope.app,theme,False)
    topics=help_guide_topics([('generated:export','Synthetic export','## Export\n\nRead first.','synthetic:G57A')]);monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics)
    entered,release=Event(),Event()
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Synthetic search cancelled')
    monkeypatch.setattr(helper,'search_help_guides',held);QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'export');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100)
        assert search.activity.active and 'Elapsed 1' in search.activity_scope.text();group=theme+'-setup-export-search-'+action;capture(search,group,'01_waiting_search')
        before=state(owner);button=d.export_button if action=='accept' else d.cancel_button
        QTest.mouseClick(button,Qt.LeftButton);assert state(owner)==before
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());guide.close();QTest.qWait(40);assert state(owner)==before
        capture(d,group,'02_deliberate_retry_ready');QTest.mouseClick(button,Qt.LeftButton)
        assert owner.results==[QDialog.Accepted if action=='accept' else QDialog.Rejected] and not owner.calls
    finally:release.set()


def test_setup_export_constructor_projects_only_synthetic_recipe(qt_test_scope,tmp_path,monkeypatch):
    from core.paths import USER_DATA_DIR
    from core.generation_recipes import make_manual_recipe
    from qt_app import generation_saved_work_dialog as module
    repo=Path(__file__).resolve().parents[1]
    assert tmp_path.resolve().is_relative_to(repo)
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    assert USER_DATA_DIR.resolve().is_relative_to(repo)
    calls=[]
    def forbidden(*args,**kwargs):
        calls.append('forbidden')
        raise AssertionError('No browser,saved-file,picker or publication execution during preview admission')
    for name in ['review_setup_export','export_reviewed_setup','export_selected_saved_work',
                 'import_selected_saved_work','list_recent_saved_work','read_recipe_import_evidence']:
        monkeypatch.setattr(module,name,forbidden)
    monkeypatch.setattr(module.QFileDialog,'getSaveFileName',forbidden)
    monkeypatch.setattr(module.QFileDialog,'getOpenFileName',forbidden)
    recipe=make_manual_recipe('Synthetic export review',
        [{'kind':'style','text':'Synthetic authored words'}],negative_prompt='',settings={'steps':24})
    review={'recipe':recipe};before=copy.deepcopy(review)
    dialog=module.SetupExportReviewDialog(review)
    try:
        assert not dialog.isVisible() and not calls and not dialog.include_prompts.isChecked()
        assert dialog.format.currentData()=='collectigen' and dialog.export_button.isEnabled()
        assert 'Synthetic authored words' not in dialog.details.toPlainText()
        assert '24' in dialog.details.toPlainText() and 'new file' in dialog.status.text()
        assert review==before
    finally:
        dialog.reject();qt_test_scope.app.processEvents()
    assert not calls and review==before
