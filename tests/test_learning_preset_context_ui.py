"""Actual source preset editor with synthetic requests/reading; no backend/native Root."""
from copy import deepcopy
from pathlib import Path
from threading import Event
import json
import socket
import subprocess

import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QDialogButtonBox,QMessageBox,QPushButton
from shiboken6 import isValid

from qt_app.generation_prompt_templates_dialog import GenerationPromptTemplatesDialog
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_dialog_owner_ui import discard_only_during_failure_cleanup


def request():
    return {'positive_prompt':'old scene','negative_prompt':'grain','seed':11,
            'steps':18,'cfg_scale':4.5,'model':'synthetic pinned model'}


def tab(tabs,index):
    bar=tabs.tabBar();QTest.mouseClick(bar,Qt.LeftButton,pos=bar.tabRect(index).center())
    assert tabs.currentIndex()==index


def prepare(dialog):
    tab(dialog.workflow_tabs,1);dialog.preset_name.setText('Synthetic lighting')
    dialog.positive_prompt.setPlainText('<wildcard:lighting> portrait');dialog.negative_prompt.setPlainText('blur')
    dialog.positive_mode.setCurrentIndex(dialog.positive_mode.findData('replace'))
    dialog.negative_mode.setCurrentIndex(dialog.negative_mode.findData('replace'))
    tab(dialog.tabs,1);dialog.wildcard_name.setText('lighting');dialog.wildcard_choices.setPlainText('soft\nhard')
    QTest.mouseClick(dialog.save_wildcard_button,Qt.LeftButton);tab(dialog.tabs,0)
    QTest.mouseClick(dialog.preview_button,Qt.LeftButton);assert dialog.apply_button.isEnabled()


def open_reading(dialog,library):
    QTest.mouseClick(dialog.help_button,Qt.LeftButton);guide=dialog.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][0]._task is None and library[1][0]._reader is not None)
    return guide,library[1][0]


def dirty_note(dialog,library):
    guide,reading=open_reading(dialog,library);reading._reader.close()
    QTest.mouseClick(reading.notes_button,Qt.LeftButton);QTest.keyClicks(reading.note,'Exact preset reading note')
    return guide,reading


def test_preset_article_is_exact_reviewed_source_body():
    from qt_app.help_content import SECTION_HELP
    p=Path(__file__).resolve().parents[1]/'resources/learning/bundled_topics.json';x=json.loads(p.read_text(encoding='utf-8'))
    a=next(a for a in x['topics'] if a['topic_id']=='learning:prompt-presets')
    assert int(x['revision'])>=7 and a['body']==SECTION_HELP['prompt-presets']
    assert a['contexts']==['prompt-presets'] and a['review_state']=='reviewed-source' and a['license']=='CC-BY-SA-4.0'
    for label in ['Preview Exact Changes','Apply Preview to Draft','Save in This Draft','Wildcard seed','model binding','same authored prompts']:
        assert label in a['body']


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('entry',['button','f1'])
def test_real_preset_help_read_return_preview_apply_preserves_authority(qt_test_scope,library,theme,entry):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);original=request();dialog=GenerationPromptTemplatesDialog(original)
    qt_test_scope.show(dialog,size=(1260,820));group=theme+'-presets'
    if entry=='f1':capture(dialog,group,'01_draft_preset_browser')
    prepare(dialog)
    if entry=='f1':
        tab(dialog.tabs,1);capture(dialog,group,'02_wildcard_catalog');tab(dialog.tabs,0)
        capture(dialog,group,'03_exact_preview')
    before=deepcopy(dialog._preview_payload);visible=dialog.preview_text.toPlainText()
    dialog.activateWindow();dialog.seed.setFocus();wait_for(dialog.seed.hasFocus)
    if entry=='f1':QTest.keyClick(dialog.seed,Qt.Key_F1)
    else:QTest.mouseClick(dialog.help_button,Qt.LeftButton)
    wait_for(lambda:dialog.help_button._help_dialog is not None and dialog.help_button._help_dialog.isVisible())
    guide=dialog.help_button._help_dialog
    if entry=='f1':capture(guide,group,'04_exact_preset_guide')
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][0]._task is None and library[1][0]._reader is not None)
    reading=library[1][0];reader=reading._reader
    assert reading._context=='prompt-presets' and reading._current.topic.topic_id=='learning:prompt-presets'
    assert reading.results.count()==1 and reading.context_button.isChecked()
    assert library[0].history()[0][0]=='learning:prompt-presets'
    if entry=='f1':capture(reader,group,'05_qualified_preset_article')
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'seed')
    assert 'Match ' in reader.find_status.text()
    if entry=='f1':capture(reader,group,'06_find_seed_authority')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton)
    wait_for(lambda:not isValid(reader) or not reader.isVisible())
    if entry=='f1':capture(reading,group,'07_exact_library_after_return')
    reading.close();wait_for(lambda:not isValid(reading) or not reading.isVisible());guide.close()
    assert dialog._preview_payload==before and dialog.preview_text.toPlainText()==visible
    assert original==request() and dialog.current_request==original and dialog.result_payload() is None
    if entry=='f1':capture(dialog,group,'08_preview_retained_before_apply')
    QTest.mouseClick(dialog.apply_button,Qt.LeftButton);assert dialog.result()==QDialog.Accepted
    result=dialog.result_payload();assert result['request']['positive_prompt'] in {'soft portrait','hard portrait'}
    assert result['request']['model']==original['model'] and result['request']['steps']==18
    assert result['context']['authored_positive_prompt']=='<wildcard:lighting> portrait'
    assert result['context']['catalog']=={'lighting':['soft','hard']} and result['context']['resolved_tokens']
    assert original==request()


@pytest.mark.parametrize('route',['apply','escape','close','parent','background','late-finish'])
def test_preset_reading_refusal_preserves_preview_and_close_intent(qt_test_scope,library,monkeypatch,route):
    dialog=qt_test_scope.show(GenerationPromptTemplatesDialog(request()),size=(1260,820));prepare(dialog)
    before=deepcopy(dialog._preview_payload);guide,reading=dirty_note(dialog,library);callbacks=[]
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    def invoke():
        if route=='apply':QTest.mouseClick(dialog.apply_button,Qt.LeftButton)
        elif route=='escape':dialog.activateWindow();dialog.seed.setFocus();QTest.keyClick(dialog.seed,Qt.Key_Escape)
        elif route=='parent':assert not dialog.request_parent_close(lambda:callbacks.append('new'))
        elif route=='background':assert dialog.request_background_shutdown()
        elif route=='late-finish':
            dialog._closing=True;dialog._close_parent=lambda:callbacks.append('old');dialog._finish_close()
        else:dialog.close()
    invoke();assert dialog.isVisible() and dialog._preview_payload==before and not callbacks
    assert dialog.result_payload() is None and reading.note.toPlainText()=='Exact preset reading note'
    assert not dialog._closing and dialog._close_parent is None and dialog.tabs.isEnabled()
    save=library[0].save_note
    monkeypatch.setattr(library[0],'save_note',lambda *a,**k:(_ for _ in ()).throw(ValueError('synthetic note failure')))
    QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None)
    assert 'synthetic note failure' in reading.status.text() and reading.note.toPlainText()=='Exact preset reading note'
    monkeypatch.setattr(library[0],'save_note',save)
    QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None)
    assert library[0].note('learning:prompt-presets')=='Exact preset reading note'
    if route=='apply':QTest.mouseClick(dialog.apply_button,Qt.LeftButton);assert dialog.result_payload() is not None
    elif route=='parent':assert dialog.request_parent_close(lambda:callbacks.append('fresh'))
    elif route=='background':assert not dialog.request_background_shutdown()
    else:dialog.reject()
    assert not dialog.isVisible() and callbacks==[]


@pytest.mark.parametrize('route',['reject','close','background'])
def test_actual_generation_parent_refusal_precedes_shutdown_effects(qt_test_scope,library,tmp_path,monkeypatch,route):
    from core.background_jobs import BackgroundJobManager
    from qt_app.generation_dialog import GenerationDialog
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('No network'))
    monkeypatch.setattr(subprocess,'Popen',lambda *a,**k:pytest.fail('No subprocess/probe'))
    jobs=BackgroundJobManager();parent=GenerationDialog(jobs,storage_root=tmp_path/'generation',swarm_preset_service=object())
    parent._draft_timer.stop();qt_test_scope.show(parent,size=(1260,820))
    dialog=qt_test_scope.show(GenerationPromptTemplatesDialog(request(),parent=parent),size=(1260,820))
    guide,reading=dirty_note(dialog,library);closed=[];parent.workspace_closed.connect(lambda:closed.append('closed'))
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    parent._draft_timer.start(60000);before=(parent._closed,parent._shutdown_requested,parent._draft_close_workspace,parent._draft_timer.isActive())
    try:
        if route=='background':assert not parent.request_background_shutdown()
        else:getattr(parent,route)()
        assert parent.isVisible() and not closed
        assert (parent._closed,parent._shutdown_requested,parent._draft_close_workspace,parent._draft_timer.isActive())==before
        assert reading.note.toPlainText()=='Exact preset reading note'
    finally:
        monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Discard)
        parent._draft_timer.stop();parent.confirm_draft_loss=lambda **k:True
        dialog.reject();parent.reject();jobs.shutdown()


@pytest.mark.parametrize('theme',['dark','light'])
def test_pending_collection_close_note_refusal_cannot_revive_old_continuation(qt_test_scope,library,tmp_path,monkeypatch,theme):
    from core.background_jobs import BackgroundJobManager
    from core.generation_saved_work import PromptPresetCollection
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);group=theme+'-pending-collection'
    entered,release=Event(),Event();jobs=BackgroundJobManager();collection=PromptPresetCollection(tmp_path/'presets')
    preview=collection.preview_save
    def held(*a,**k):entered.set();assert release.wait(10);return preview(*a,**k)
    monkeypatch.setattr(collection,'preview_save',held)
    dialog=qt_test_scope.show(GenerationPromptTemplatesDialog(request(),jobs=jobs,collection=collection),size=(1260,820));callbacks=[]
    try:
        tab(dialog.workflow_tabs,1);QTest.mouseClick(dialog.save_collection_button,Qt.LeftButton)
        child=dialog._child;QTest.mouseClick(child.preview_button,Qt.LeftButton);wait_for(entered.is_set)
        assert not dialog.request_parent_close(lambda:callbacks.append('obsolete'))
        assert dialog._closing and dialog._close_parent is not None
        capture(dialog,group,'01_collection_close_pending')
        guide,reading=dirty_note(dialog,library)
        monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
        assert not dialog.request_parent_close(lambda:callbacks.append('new'))
        assert not dialog._closing and dialog._close_parent is None and dialog._task is not None
        capture(reading,group,'02_note_retained_during_job_drain')
        QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None)
        capture(reading,group,'03_note_saved_before_job_return')
        release.set();wait_for(lambda:dialog._task is None and dialog._child is None)
        assert callbacks==[] and dialog.isVisible() and dialog.tabs.isEnabled()
        reading.close();guide.close();capture(dialog,group,'04_editor_usable_after_job_return')
        assert dialog.request_parent_close(lambda:callbacks.append('fresh')) and callbacks==[]
        assert not collection.directory.exists()
    finally:
        release.set();wait_for(lambda:dialog._task is None)
        monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Discard)
        dialog.reject();jobs.shutdown()


@pytest.mark.parametrize('route',['parent','background'])
def test_preset_shutdown_waits_for_real_legacy_search_return(qt_test_scope,library,monkeypatch,route):
    import qt_app.learning_help_search as ui
    from core.learning_help_catalog import help_guide_topics
    from qt_app.theme import apply_theme
    theme='dark' if route=='parent' else 'light';apply_theme(qt_test_scope.app,theme,False)
    group=theme+'-legacy-'+route
    topics=help_guide_topics([('synthetic:preset','Synthetic preset','## Review\n\nReview before apply.','synthetic:G13')])
    entered,release=Event(),Event()
    def held(*a,**k):
        entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('synthetic preset drain')
    monkeypatch.setattr(ui,'bundled_help_topics',lambda:topics);monkeypatch.setattr(ui,'search_help_guides',held)
    dialog=qt_test_scope.show(GenerationPromptTemplatesDialog(request()),size=(1260,820));callbacks=[]
    QTest.mouseClick(dialog.help_button,Qt.LeftButton);guide=dialog.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton)
    search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'review');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        capture(search,group,'01_preset_legacy_search_pending')
        if route=='parent':assert not dialog.request_parent_close(lambda:callbacks.append('old'))
        else:assert dialog.request_background_shutdown()
        assert dialog.isVisible() and search._task is not None and not dialog._closing and callbacks==[]
        capture(search,group,'02_preset_waits_for_search_return')
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible())
        assert dialog.isVisible() and dialog.result_payload() is None and callbacks==[]
        assert dialog.request_parent_close(lambda:callbacks.append('fresh')) and callbacks==[]
    finally:
        if isValid(search):search.close()
        release.set()
        if isValid(search):wait_for(lambda:not isValid(search) or search._task is None)


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_generate_entry_help_preview_apply_returns_to_actual_parent(qt_test_scope,library,tmp_path,monkeypatch,theme):
    from core.background_jobs import BackgroundJobManager
    from qt_app.generation_dialog import GenerationDialog
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False)
    attempts=[]
    def refused(kind):
        def block(*a,**k):attempts.append(kind);raise AssertionError('No external '+kind)
        return block
    monkeypatch.setattr(socket,'socket',refused('network'));monkeypatch.setattr(subprocess,'Popen',refused('process/probe'))
    jobs=BackgroundJobManager();parent=GenerationDialog(jobs,storage_root=tmp_path/'generation',swarm_preset_service=object())
    parent._draft_timer.stop();qt_test_scope.show(parent,size=(1260,820));tab(parent.tabs,0)
    scroll=parent.tabs.widget(0);scroll.ensureWidgetVisible(parent.positive)
    QTest.keyClicks(parent.positive,'old scene');parent._draft_timer.stop()
    scroll.ensureWidgetVisible(parent.prompt_helpers_toggle);wait_for(parent.prompt_helpers_toggle.isVisible)
    if not parent.prompt_helpers_toggle.isChecked():
        parent.prompt_helpers_toggle.setFocus();QTest.keyClick(parent.prompt_helpers_toggle,Qt.Key_Space)
    assert parent.prompt_helpers_toggle.isChecked()
    scroll.ensureWidgetVisible(parent.prompt_templates_button);wait_for(parent.prompt_templates_button.isVisible)
    group=theme+'-connected-parent';capture(parent,group,'01_generate_presets_entry')
    before=parent.plan.to_dict();errors=[];seen=[]
    def interact():
        editor=None
        try:
            editor=next(w for w in QApplication.topLevelWidgets() if isinstance(w,GenerationPromptTemplatesDialog) and w.isVisible())
            assert editor.parentWidget() is parent;seen.append(editor)
            assert editor.seed.text()==str(before['request']['seed'] if before['request']['seed'] is not None else 0)
            prepare(editor);capture(editor,group,'02_modal_editor_exact_preview')
            guide,reading=open_reading(editor,library);reader=reading._reader
            QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton)
            wait_for(lambda:not isValid(reader) or not reader.isVisible());reading.close();guide.close()
            capture(editor,group,'03_modal_editor_after_reading')
            QTest.mouseClick(editor.apply_button,Qt.LeftButton)
        except BaseException as error:
            errors.append(error)
            if editor is not None:editor.reject()
    try:
        QTimer.singleShot(25,interact);QTest.mouseClick(parent.prompt_templates_button,Qt.LeftButton)
        assert not errors and len(seen)==1 and parent._prompt_templates_dialog is None
        after=parent.plan.to_dict();assert after['request']['positive_prompt'] in {'soft portrait','hard portrait'}
        assert after['request']['model']==before['request']['model']
        assert after['target_context']['prompt_templates']['authored_positive_prompt']=='<wildcard:lighting> portrait'
        assert after['target_context']['prompt_templates']['seed']==int(seen[0].seed.text())
        assert after['request']['seed']==before['request']['seed']
        assert parent.positive.toPlainText()==after['request']['positive_prompt']
        assert parent.isVisible() and not parent._submitted_job_id and attempts==[]
        scroll.ensureWidgetVisible(parent.positive);capture(parent,group,'04_generate_reviewed_draft')
    finally:
        parent._draft_timer.stop();wait_for(lambda:not parent._pending)
        parent.confirm_draft_loss=lambda **k:True;parent.reject();jobs.shutdown()
