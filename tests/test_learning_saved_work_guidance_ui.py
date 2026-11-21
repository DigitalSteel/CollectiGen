"""Saved-work guidance and reading boundaries over explicit memory pages."""
from contextlib import contextmanager
from pathlib import Path
import json
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QDialogButtonBox,QPushButton,QTreeWidgetItem
from shiboken6 import isValid
from qt_app import generation_saved_work_dialog as owner
from test_learning_saved_work_admission_ui import actor
from test_learning_setup_export_review_ui import Reading
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_category_creation_ui import source_app


@contextmanager
def browser(scope,tmp_path,monkeypatch,kind='drafts',selection=True):
    original=owner.SavedGenerationWorkDialog
    with monkeypatch.context() as m:
        m.setattr(owner,'SavedGenerationWorkDialog',lambda jobs,root,_kind,**kw:original(jobs,root,kind,selection_only=selection))
        with actor(scope,tmp_path,m) as o:
            row={'path':'synthetic-item.json','name':'Synthetic saved item','available':True,'content_digest':'synthetic-digest','has_import_evidence':True,'modified_ns':1700000000000000000,'summary':'Memory page'}
            o.d.refresh();o.d._task.signals.complete.emit(dict(items=[row],next_offset=None,truncated=False,skipped=0))
            o.d.tree.topLevelItem(0).setSelected(True);o.d._update_actions()
            try:yield o
            finally:
                for child in o.d.findChildren(QDialog) if isValid(o.d) else []:
                    if hasattr(child,'refuse'):child.refuse=False;child.close()


def decision(o):return (o.d.selected_path,o.d.selected_digest,o.d.requested_action,o.d._closing,o.d._cancel_requested,tuple(o.results),len(o.state.tasks))


@pytest.mark.parametrize('method',['accept','reject','done','close'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_completion_preserves_refused_reading_before_result(qt_test_scope,tmp_path,monkeypatch,method,marker):
    with browser(qt_test_scope,tmp_path,monkeypatch) as o:
        r=Reading(o.d,marker);before=decision(o)
        if method=='done':o.d.done(QDialog.Accepted)
        else:getattr(o.d,method)()
        assert decision(o)==before and o.d.isVisible()
        r.refuse=False;r.close();getattr(o.d,'accept' if method=='done' else method)()
        assert len(o.results)==1


@pytest.mark.parametrize('action',['open_selected','create_setup','import_file','export_selected','restart'])
def test_action_refusal_precedes_intent_picker_or_dispatch(qt_test_scope,tmp_path,monkeypatch,action):
    with browser(qt_test_scope,tmp_path,monkeypatch) as o:
        r=Reading(o.d,'collectigenLearningLibraryOwner');before=decision(o)
        def forbidden(*a,**kw):pytest.fail('Picker or actual work must not precede reading')
        monkeypatch.setattr(owner.QFileDialog,'getOpenFileName',forbidden);monkeypatch.setattr(owner.QFileDialog,'getSaveFileName',forbidden)
        getattr(o.d,action)();assert decision(o)==before


def test_final_choice_reading_refusal_does_not_stage_selected_intent(qt_test_scope,tmp_path,monkeypatch):
    from qt_app import learning_help_search as helper
    with browser(qt_test_scope,tmp_path,monkeypatch) as o:
        calls=[]
        def settle(_):calls.append(True);return len(calls)==1
        monkeypatch.setattr(helper,'close_learning_libraries',settle);before=decision(o)
        o.d.open_selected();assert decision(o)==before and len(calls)==2


@pytest.mark.parametrize('boundary',['reading','query','selection'])
@pytest.mark.parametrize('route',['import','export'])
def test_post_picker_rechecks_reading_and_exact_context(qt_test_scope,tmp_path,monkeypatch,boundary,route):
    with browser(qt_test_scope,tmp_path,monkeypatch) as o:
        before=decision(o)
        def picker(*a,**kw):
            if boundary=='reading':Reading(o.d,'collectigenLearningLibraryOwner')
            elif boundary=='query':o.d.search.setText('Changed while picker open')
            else:o.d.tree.clearSelection()
            return 'synthetic-picked.json',''
        monkeypatch.setattr(owner.QFileDialog,'getOpenFileName' if route=='import' else 'getSaveFileName',picker)
        (o.d.import_file if route=='import' else o.d.export_selected)()
        assert decision(o)==before


def test_context_change_during_reading_blocks_task_dispatch(qt_test_scope,tmp_path,monkeypatch):
    from qt_app import learning_help_search as helper
    with browser(qt_test_scope,tmp_path,monkeypatch) as o:
        def settle(_):o.d.search.setText('Changed in note decision');return True
        monkeypatch.setattr(helper,'close_learning_libraries',settle);before=decision(o)
        o.run();assert decision(o)==before


def test_stop_refusal_preserves_cancel_and_close_intent(qt_test_scope,tmp_path,monkeypatch):
    with browser(qt_test_scope,tmp_path,monkeypatch) as o:
        task=o.run();Reading(o.d,'collectigenLearningLibraryOwner');before=decision(o)
        o.d.cancel_loading();o.d.request_background_shutdown();o.d.reject()
        assert decision(o)==before and o.d._task is task and o.state.cancels==[]


@pytest.mark.parametrize('effect',[None,'import_saved_item'])
def test_raw_return_precedes_refused_reading_and_no_callback_replay(qt_test_scope,tmp_path,monkeypatch,effect):
    with browser(qt_test_scope,tmp_path,monkeypatch) as o:
        value={'path':'synthetic result'};o.d._run('Synthetic work',lambda cancelled:value,o.state.completed.append,effect=effect)
        task=o.d._task;assert task.callable(None) is value
        r=Reading(o.d,'collectigenLearningLibraryOwner');task.signals.complete.emit(value)
        receipt=o.d._saved_work_effect_returns[-1] if effect else o.d._last_saved_work_return
        assert receipt['result'] is value and o.d._saved_work_presentation_held
        assert not o.state.completed and o.d._task is None
        r.refuse=False;r.close();assert not o.state.completed


@pytest.mark.parametrize('change',['query','selection'])
def test_late_context_change_keeps_raw_return_without_stale_projection(qt_test_scope,tmp_path,monkeypatch,change):
    with browser(qt_test_scope,tmp_path,monkeypatch) as o:
        value={'path':'synthetic result'};o.d._run('Synthetic work',lambda cancelled:value,o.state.completed.append)
        task=o.d._task;task.callable(None)
        if change=='query':o.d.search.setText('Changed after dispatch')
        else:o.d.tree.clearSelection()
        task.signals.complete.emit(value)
        assert o.d._last_saved_work_return['result'] is value and o.d._saved_work_presentation_held
        assert not o.state.completed and o.d._task is None


def test_browser_and_nested_export_guides_have_exact_contexts():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    from test_learning_bundled_topics import _assert_source_boundary

    topics = json.loads(Path("resources/learning/bundled_topics.json").read_bytes())["topics"]
    plan = json.loads(Path("docs/LEARNING_SAVED_GENERATION_WORK_PLAN.json").read_bytes())
    for context in ("saved-generation-work", "generation-setup-export"):
        topic_id = f"learning:{context}"
        topic, = (row for row in topics if row["topic_id"] == topic_id)
        assert topic["body"] == SECTION_HELP[context]
        assert topic["contexts"] == [context]
        assert LEARNING_CONTEXT_TOPICS[context] == topic_id
        if context == "saved-generation-work":
            assert topic["body"] == plan["children"]["LRN-01G72C"]["new_guide"]["body"]
            _assert_source_boundary(topic)


@pytest.mark.parametrize('action',['review_import_details','import_swarm_setup','export_selected'])
def test_recipe_actions_settle_reading_before_child_or_read(qt_test_scope,tmp_path,monkeypatch,action):
    with browser(qt_test_scope,tmp_path,monkeypatch,kind='recipes',selection=False) as o:
        Reading(o.d,'collectigenLearningSearchOwner');before=decision(o)
        getattr(o.d,action)();assert decision(o)==before


@pytest.mark.parametrize('action',['create_new','review_recovery'])
def test_preset_decisions_settle_reading_before_editor_or_recovery(qt_test_scope,tmp_path,monkeypatch,action):
    with browser(qt_test_scope,tmp_path,monkeypatch) as o:
        o.d.kind='prompt_presets';Reading(o.d,'collectigenLearningSearchOwner');before=decision(o)
        getattr(o.d,action)();assert decision(o)==before


def test_returned_saved_setup_is_retained_when_navigation_reading_refuses(qt_test_scope,tmp_path,monkeypatch):
    from qt_app import swarm_setup_file_dialog as module
    with browser(qt_test_scope,tmp_path,monkeypatch,kind='recipes',selection=False) as o:
        class SavedChild:
            saved_path='synthetic-saved-setup.json'
            def __init__(self,*a,**kw):pass
            def exec(self):Reading(o.d,'collectigenLearningLibraryOwner');return QDialog.Accepted
        monkeypatch.setattr(module,'SwarmSetupFileDialog',SavedChild);before=decision(o)
        o.d.import_swarm_setup()
        assert decision(o)==before and o.d._saved_setup_handoff['saved_path']=='synthetic-saved-setup.json'


def test_swarm_review_handoff_pins_saved_recipe(qt_test_scope, tmp_path, monkeypatch):
    from types import SimpleNamespace
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QMessageBox
    from core.generation_recipes import make_manual_recipe, recipe_storage_digest
    from qt_app import swarm_setup_file_dialog as module

    recipe = make_manual_recipe("Imported setup", [], settings={"steps": 24})
    saved_path = tmp_path / "synthetic-saved-setup.json"

    class SavedChild:
        def __init__(self, *args, **kwargs):
            self.saved_path = saved_path
            self.recipe = recipe
            self.name = SimpleNamespace(text=lambda: recipe["name"])

        def exec(self):
            def choose_review():
                box = QApplication.activeModalWidget()
                assert isinstance(box, QMessageBox)
                next(button for button in box.buttons()
                     if button.text() == "Review in This Draft").click()

            QTimer.singleShot(0, choose_review)
            return QDialog.Accepted

    with browser(qt_test_scope, tmp_path, monkeypatch, kind="recipes", selection=False) as o:
        monkeypatch.setattr(module, "SwarmSetupFileDialog", SavedChild)
        o.d.import_swarm_setup()
        assert o.d.selected_path == saved_path
        assert o.d.selected_digest == recipe_storage_digest(recipe)
        assert o.d.requested_action == "open"


@pytest.mark.parametrize('change',['reading','query'])
def test_post_export_review_rechecks_before_destination_picker(qt_test_scope,tmp_path,monkeypatch,change):
    with browser(qt_test_scope,tmp_path,monkeypatch,kind='recipes',selection=False) as o:
        class Review:
            def __init__(self,*a,**kw):pass
            def exec(self):
                if change=='reading':Reading(o.d,'collectigenLearningLibraryOwner')
                else:o.d.search.setText('Changed during export review')
                return QDialog.Accepted
        monkeypatch.setattr(owner,'SetupExportReviewDialog',Review)
        def forbidden(*a,**kw):pytest.fail('Destination picker preceded final review')
        monkeypatch.setattr(owner.QFileDialog,'getSaveFileName',forbidden);before=decision(o)
        o.d._review_setup_export(o.d._selected_item(),{'synthetic':'review'});assert decision(o)==before


@pytest.mark.parametrize('boundary',['result','closing'])
@pytest.mark.parametrize('route',['import_file','import_swarm_setup','review_import_details','export_selected','restart'])
def test_settled_or_closing_browser_cannot_start_new_route(qt_test_scope,tmp_path,monkeypatch,boundary,route):
    with browser(qt_test_scope,tmp_path,monkeypatch,kind='recipes',selection=False) as o:
        if boundary=='result':o.d.accept()
        else:o.d._closing=True
        before=decision(o)
        def forbidden(*a,**kw):pytest.fail('No picker after result or during close')
        monkeypatch.setattr(owner.QFileDialog,'getOpenFileName',forbidden);monkeypatch.setattr(owner.QFileDialog,'getSaveFileName',forbidden)
        getattr(o.d,route)();assert decision(o)==before


def test_isolated_private_note_save_then_deliberate_open(qt_test_scope,tmp_path,monkeypatch,library):
    from PySide6.QtWidgets import QMessageBox
    from test_learning_model_file_review_ui import open_library
    with browser(qt_test_scope,tmp_path,monkeypatch) as o:
        guide,lib=open_library(o.d,library);lib._reader.close();QTest.mouseClick(lib.notes_button,Qt.LeftButton)
        QTest.keyClicks(lib.note,'Synthetic saved work reading note')
        monkeypatch.setattr(QMessageBox,'warning',lambda *a:QMessageBox.Cancel);before=decision(o)
        o.d.open_selected();assert decision(o)==before
        QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
        assert not o.results
        QTest.mouseClick(lib.buttons.button(QDialogButtonBox.Close),Qt.LeftButton);wait_for(lambda:not lib.isVisible());guide.close()
        o.d.open_selected();assert o.results==[QDialog.Accepted] and o.d.requested_action=='open'


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_supplied_page_status(source_app,qt_test_scope,tmp_path,monkeypatch,theme):
    from qt_app.theme import apply_theme
    with browser(qt_test_scope,tmp_path,monkeypatch) as o:
        apply_theme(qt_test_scope.app,theme,False)
        assert '1 saved items' in o.d.status.text()
        capture(o.d,theme+'-saved-work','01_current_browser')


@pytest.mark.parametrize('kind',['recipes','groups','prompt_presets'])
@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_other_browser_modes(source_app,qt_test_scope,tmp_path,monkeypatch,theme,kind):
    from qt_app.theme import apply_theme
    with browser(qt_test_scope,tmp_path,monkeypatch,kind=kind,selection=False) as o:
        apply_theme(qt_test_scope.app,theme,False);qt_test_scope.settle(3)
        assert o.d.help_button.isVisible() and o.d.tree.topLevelItemCount()==1
        capture(o.d,theme+'-saved-work',kind+'_browser')


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_browser_f1_library_find_and_return(source_app,qt_test_scope,tmp_path,monkeypatch,library,theme):
    from qt_app.theme import apply_theme
    with browser(qt_test_scope,tmp_path,monkeypatch) as o:
        d=o.d;apply_theme(qt_test_scope.app,theme,False);group=theme+'-saved-work';capture(d,group,'01_browser')
        d.activateWindow();d.search.setFocus();wait_for(d.search.hasFocus);QTest.keyClick(d.search,Qt.Key_F1)
        wait_for(lambda:d.help_button._help_dialog is not None);guide=d.help_button._help_dialog;capture(guide,group,'02_help')
        QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
        wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
        lib=library[1][-1];assert lib._current.topic.topic_id=='learning:saved-generation-work';lib.resize(900,500);reader=lib._reader;reader.resize(900,500);qt_test_scope.settle(3)
        bar=reader.guide.verticalScrollBar();bar.setValue(0);n=0
        while True:
            capture(reader,group,f'04_article_{n:02d}');n+=1
            if bar.value()==bar.maximum():break
            bar.setValue(min(bar.maximum(),bar.value()+max(1,bar.pageStep()-24)));QTest.qWait(15)
        QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'recovery');QTest.keyClick(reader.find_text,Qt.Key_Return)
        assert reader.guide.textCursor().hasSelection();capture(reader,group,'05_find');reader.close();qt_test_scope.settle(3);capture(lib,group,'06_library_return')
        QTest.mouseClick(lib.buttons.button(QDialogButtonBox.Close),Qt.LeftButton);wait_for(lambda:not isValid(lib) or not lib.isVisible())
        QTest.mouseClick(guide.findChild(QDialogButtonBox).button(QDialogButtonBox.Close),Qt.LeftButton)
        d.activateWindow();wait_for(d.isActiveWindow);QTest.mouseClick(d.open_button,Qt.LeftButton)
        assert o.results==[QDialog.Accepted] and d.selected_path=='synthetic-item.json' and d.requested_action=='open'
