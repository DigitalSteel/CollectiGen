"""Owned factory AST plus real Qt controls; no native KnowledgePage import/writer.

These are synthetic source-component checks, not Root, storage, recovery or
packaged/novice acceptance. The primary runs them in the final validation phase.
"""
import ast
from pathlib import Path
from types import SimpleNamespace as NS
import weakref

import pytest
from PySide6 import QtCore,QtWidgets
from PySide6.QtCore import QTimer,QSize,Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QLabel,QLineEdit,QPushButton,QSplitter,QWidget
from shiboken6 import delete,isValid
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_guided_review_completion_ui import guided_source_font


def source_types():
    path=Path(__file__).resolve().parents[1]/"qt_app/knowledge_page.py"
    tree=ast.parse(path.read_text(encoding="utf-8"))
    owner=next(node for node in tree.body if isinstance(node,ast.ClassDef) and node.name=="_TagDetailsDialog")
    page=next(node for node in tree.body if isinstance(node,ast.ClassDef) and node.name=="KnowledgePage")
    selected={"_tag_learning_context","_settle_tag_editor_action","_show_tag_editor_dialog",
        "_save_tag","_discard_unsaved_tag_changes","_setup_tag_identity","_link_tag_identity",
        "_create_tag_identity","_save_reuse_policy","_apply_modifier_compatibility_request",
        "_undo_last_modifier_compatibility_batch","_open_tag_conflict_rules",
        "_complete_character_creation_decision","_review_alias_collision",
        "_complete_alias_matching_handoff"}
    body=[node for node in page.body if isinstance(node,ast.FunctionDef) and node.name in selected]
    synthetic=ast.ClassDef(name="KnowledgePage",bases=[ast.Name(id="QWidget",ctx=ast.Load())],
        keywords=[],body=body,decorator_list=[])
    module=ast.fix_missing_locations(ast.Module(body=[owner,synthetic],type_ignores=[]))
    namespace={"__package__":"qt_app","__name__":"qt_app._synthetic_tag_factory",
        "weakref":weakref,"isValid":isValid,"_bounded_tag_editor_size":lambda geometry:QSize(980,650)}
    for qt in (QtCore,QtWidgets):namespace.update({name:getattr(qt,name) for name in dir(qt) if name.startswith("Q")})
    exec(compile(module,str(path),"exec"),namespace)
    return namespace


class Reading(QDialog):
    def __init__(self,parent):
        super().__init__(parent);self.refuse=True
        self.setProperty("collectigenLearningLibraryOwner",True);self.show()
    def closeEvent(self,event):
        if self.refuse:event.ignore()
        else:super().closeEvent(event)


@pytest.fixture
def harness(qt_test_scope):
    namespace=source_types();page=namespace["KnowledgePage"]();events=[]
    page.tags=NS(tags={},find=lambda name:None);page.categories=NS();page.characters=NS()
    page.tag_splitter=QSplitter(page);page.tag_editor_panel=QWidget(page.tag_splitter)
    page.tag_name=QLineEdit("Synthetic reusable Tag",page.tag_editor_panel)
    page.tag_save_status=QLabel("Unsaved",page.tag_editor_panel)
    page.tag_editor_tabs=QtWidgets.QTabWidget(page.tag_editor_panel);page.tag_identity_tab_index=0
    page.tag_identity_status=QLabel(page.tag_editor_panel)
    panel_layout=QtWidgets.QVBoxLayout(page.tag_editor_panel)
    panel_layout.addWidget(QLabel("Synthetic field harness; full original Tag panel and native saves are not exercised."))
    for control in (page.tag_name,page.tag_save_status,page.tag_editor_tabs,page.tag_identity_status):panel_layout.addWidget(control)
    page._tag_save_task=None;page._modifier_policy_save_task=None;page._tag_identity_setup_task=None
    page._tag_save_pending=False;page.current_tag_id="";page._tag_save_timer=QTimer(page)
    page._pending_tag_conflict_handoff=None;page._category_refresh_pending=False
    page._tag_dialog_parent=None;page._active_tag_editor_dialog=None
    session=NS(reload_source_snapshot=lambda:None)
    page.category_workspace=NS(session=session,_membership_records=lambda:(),has_unsaved_changes=lambda:False)
    page._set_tag_save_status=lambda text,**kwargs:page.tag_save_status.setText(text)
    page._set_tag_editor_creation_mode=lambda *args,**kwargs:None
    page._reset_tag_editor_scroll=lambda:None
    page._update_tag_create_dialog_action=lambda:None
    page._load_tag_examples=lambda record:None
    page._queue_category_workspace_refresh=lambda **kwargs:events.append("refresh")
    page._character_creation_decision=lambda:({"action":"tag_only"},"")
    page._flush_inline_character_editor=lambda:True
    page._flush_tag_save=lambda **kwargs:events.append("flush")
    page._category_staging_active=lambda:False
    page._load_tag_record_into_editor=lambda record,**kwargs:setattr(page,"current_tag_id",record.id)
    page.open_automation=NS(emit=lambda *args:events.append(("handoff",args)))
    page.open_dataset=NS(emit=lambda *args:events.append(("dataset-handoff",args)))
    record=NS(id="synthetic-saved",display="Synthetic reusable Tag")
    def save(*args,on_saved=None):
        events.append("save");page.tags.tags[record.id]=record;page.current_tag_id=record.id
        if on_saved is not None:on_saved(record)
    page.save_tag=save
    qt_test_scope.show(page,size=(1020,720))
    actor=NS(page=page,events=events,record=record,namespace=namespace,scope=qt_test_scope)
    def run(scenario):
        errors=[]
        def drive():
            dialog=page._active_tag_editor_dialog
            try:scenario(dialog)
            except BaseException as error:errors.append(error)
            finally:
                for reader in dialog.findChildren(Reading):reader.refuse=False;reader.close()
                # Harness teardown only; never evidence of successful owner closure.
                if dialog.isVisible():QDialog.done(dialog,QDialog.Rejected)
        QTimer.singleShot(0,drive)
        page._show_tag_editor_dialog("Synthetic Tag Details")
        if errors:raise errors[0]
    actor.run=run
    yield actor
    if isValid(page):delete(page)


def button(dialog,text):
    return next(control for control in dialog.findChildren(QPushButton) if control.text()==text)


@pytest.mark.parametrize("method,args,kwargs",[
    ("_save_tag",(),{"auto":False}),
    ("_discard_unsaved_tag_changes",(),{}),
    ("_setup_tag_identity",("synthetic",),{}),
    ("_link_tag_identity",(),{}),
    ("_create_tag_identity",("Characters",),{}),
    ("_save_reuse_policy",(None,None,"synthetic"),{"operation":"synthetic"}),
    ("_apply_modifier_compatibility_request",("tag","group",(),()),{}),
    ("_undo_last_modifier_compatibility_batch",(),{}),
    ("_open_tag_conflict_rules",(),{}),
])
def test_actual_owning_entry_refuses_before_service_or_native_import(harness,method,args,kwargs):
    o=harness
    def scenario(dialog):
        reader=Reading(dialog)
        getattr(o.page,method)(*args,**kwargs)
        assert not o.events and dialog.isVisible()
        reader.refuse=False;reader.close()
        assert not o.events  # Closing reading never queues or repeats an intent.
    o.run(scenario)


def test_factory_create_and_close_refuse_then_create_once_with_explicit_retry(harness):
    o=harness
    def scenario(dialog):
        assert dialog.help_button.learning_context=="tag-details"
        assert hasattr(dialog,"_context_help_shortcut")
        reader=Reading(dialog);button(dialog,"Create SDXL Tag").click();dialog.reject()
        assert not o.events and dialog.isVisible()
        reader.refuse=False;reader.close();assert not o.events
        button(dialog,"Create SDXL Tag").click()
        assert o.events==["save"] and o.page.current_tag_id==o.record.id
        assert not button(dialog,"Create SDXL Tag").isEnabled()
    o.run(scenario)


def test_late_reading_latches_saved_tag_before_any_link_or_return(harness):
    o=harness;readers=[];link_calls=[];original=o.page.save_tag
    o.page._character_creation_decision=lambda:({"action":"link_existing"},"")
    def save(*args,on_saved=None):
        def completed(record):
            readers.append(Reading(o.page._active_tag_editor_dialog));on_saved(record)
        original(*args,on_saved=completed)
    o.page.save_tag=save
    def link(*args):o.page._character_creation_link_failed=False;link_calls.append("link");return "saved link"
    o.page._complete_character_creation_decision=link
    def scenario(dialog):
        button(dialog,"Create SDXL Tag").click()
        assert o.events==["save"] and not link_calls
        readers[0].refuse=False;readers[0].close();assert not link_calls
        button(dialog,"Continue Saved Tag").click()
        assert o.events==["save"] and link_calls==["link"]
    o.run(scenario)


def test_image_return_completed_before_late_reading_is_not_staged_twice(harness):
    o=harness;origin=QDialog();calls=[];readers=[]
    def complete(record_id):
        calls.append(record_id);readers.append(Reading(o.page._active_tag_editor_dialog));return True
    origin.complete_system_tag_creation=complete;origin.refresh_system_knowledge=lambda:None
    o.page._tag_dialog_parent=origin
    def scenario(dialog):
        button(dialog,"Create SDXL Tag").click()
        assert calls==[o.record.id] and dialog.isVisible()
        readers[0].refuse=False;readers[0].close()
        button(dialog,"Retry Return to Image").click()
        assert calls==[o.record.id] and dialog.result()==QDialog.Accepted
    try:o.run(scenario)
    finally:delete(origin)


def test_invalid_original_return_parent_still_latches_saved_tag_and_allows_close(harness):
    o=harness;origin=QDialog();returns=[];invalid=[False];original=o.page.save_tag
    origin.complete_system_tag_creation=lambda record_id:returns.append(record_id)
    origin.refresh_system_knowledge=lambda:None;o.page._tag_dialog_parent=origin
    o.namespace["isValid"]=lambda obj:not (obj is origin and invalid[0]) and isValid(obj)
    def save(*args,on_saved=None):
        def completed(record):invalid[0]=True;on_saved(record)
        original(*args,on_saved=completed)
    o.page.save_tag=save
    def scenario(dialog):
        create=button(dialog,"Create SDXL Tag");create.click()
        assert o.events==["save"] and not returns
        assert not create.isEnabled() and create.isHidden()
        assert "Tag remains saved" in o.page.tag_save_status.text()
        assert "original return editor is unavailable" in o.page.tag_save_status.text()
        create.click();assert o.events==["save"] and not returns
        button(dialog,"Close").click()
        assert dialog._tag_delivered and not returns
    try:o.run(scenario)
    finally:delete(origin)


@pytest.mark.parametrize("mutation",["record","category-session","source-editor"])
def test_nested_reading_detects_selected_record_and_same_store_context_drift(harness,monkeypatch,mutation):
    from qt_app import learning_help_search
    o=harness;p=o.page;p.tags.tags[o.record.id]=o.record;p.current_tag_id=o.record.id
    def scenario(dialog):
        reader=Reading(dialog)
        def settle(owner):
            if mutation=="record":o.record.display="Changed selected record in the same store"
            elif mutation=="category-session":p.category_workspace.session=NS(reload_source_snapshot=lambda:None)
            else:p._active_tag_source_editor=NS()
            reader.refuse=False;reader.close();return True
        monkeypatch.setattr(learning_help_search,"close_learning_libraries",settle)
        assert not p._settle_tag_editor_action()
        assert not o.events and dialog.isVisible()
    o.run(scenario)


@pytest.mark.parametrize("mutation",["record","category-session","source-editor","new-reader"])
def test_discard_confirmation_rechecks_before_reloading_or_clearing_draft(harness,monkeypatch,mutation):
    from qt_app import dialog_lifetime
    o=harness;p=o.page;p.tags.tags[o.record.id]=o.record;p.current_tag_id=o.record.id;p._tag_save_pending=True
    p._load_tag_record_into_editor=lambda *args,**kwargs:o.events.append("discard")
    def scenario(dialog):
        def confirm(*args,**kwargs):
            if mutation=="record":o.record.display="Changed during confirmation"
            elif mutation=="category-session":p.category_workspace.session=NS(reload_source_snapshot=lambda:None)
            elif mutation=="source-editor":p._active_tag_source_editor=NS()
            else:Reading(dialog)
            return QtWidgets.QMessageBox.Yes
        monkeypatch.setattr(dialog_lifetime,"question_with_learning",confirm)
        dialog.reject()
        assert o.events==["flush"] and p._tag_save_pending and dialog.isVisible()
    o.run(scenario)


def test_actual_discard_confirmation_cannot_reenter_tag_save(harness):
    o=harness;p=o.page;p.tags.tags[o.record.id]=o.record;p.current_tag_id=o.record.id;p._tag_save_pending=True
    observations=[];errors=[]
    def scenario(dialog):
        def answer():
            prompt=QApplication.activeModalWidget()
            try:
                assert isinstance(prompt,QtWidgets.QMessageBox)
                observations.append(p._save_tag(auto=False))
            except BaseException as error:errors.append(error)
            finally:
                if isinstance(prompt,QtWidgets.QMessageBox):prompt.button(QtWidgets.QMessageBox.No).click()
        QTimer.singleShot(0,answer);dialog.reject()
        if errors:raise errors[0]
        assert observations==[False] and o.events==["flush"] and p._tag_save_pending
    o.run(scenario)


@pytest.mark.parametrize("continuation",["close","explicit-matching-review"])
@pytest.mark.parametrize("theme",["light","dark"])
def test_alias_matching_dispatch_requires_actual_completion_after_explicit_retry(harness,continuation,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=harness;p=o.page;p.tags.tags[o.record.id]=o.record;p.current_tag_id=o.record.id
    apply_theme(o.scope.app,theme)
    p._tag_relationship_dirty_fields={"aliases"};p._tag_save_pending=True
    p._tag_alias_service=None;p._tag_aliases=lambda record:("Saved alias",)
    late=[]
    def reset(values):o.events.append("reset-alias");late.append(Reading(p._active_tag_editor_dialog))
    p.tag_aliases=NS(set_values=reset)
    scope={"stable_ids":(o.record.id,),"source_names":("Synthetic alias",),"label":"Synthetic matching review"}
    def scenario(dialog):
        reader=Reading(dialog);p._complete_alias_matching_handoff(scope)
        assert not o.events and p._tag_save_pending and "aliases" in p._tag_relationship_dirty_fields
        reader.refuse=False;reader.close();assert not o.events
        p._complete_alias_matching_handoff(scope)
        assert o.events==["reset-alias"] and dialog.isVisible() and not dialog._tag_delivered
        assert dialog._tag_matching_handoff["scope"]==scope
        late[0].refuse=False;late[0].close();o.scope.settle(2)
        assert o.events==["reset-alias"] and dialog.isVisible()
        pending=dialog._tag_matching_handoff
        assert not pending["requested"] and not pending["delivered"]
        capture(dialog,theme+"-tag-matching-"+continuation,"01_explicit_continuation_after_reading")
        if continuation=="close":
            button(dialog,"Close").click()
            assert dialog._tag_delivered and not pending["delivered"]
            assert o.events==["reset-alias","flush"]
            assert not any(isinstance(event,tuple) and event[0]=="dataset-handoff" for event in o.events)
            return
        assert p._tag_learning_context()==pending["context"]
        button(dialog,"Continue Matching Image Review").click()
        assert dialog._tag_delivered
        assert dialog.result()==QDialog.Accepted
        assert pending["delivered"],{
            "result":dialog.result(),"requested":pending["requested"],
            "status":p.tag_save_status.text(),"expected":pending["context"],
            "current":p._tag_learning_context(),
        }
        # Production deliberately queues destination opening after modal
        # completion. Do not pump the dispatcher inside the finishing driver.
        assert o.events==["reset-alias"]
        dialog.accept()
        assert o.events==["reset-alias"]
    o.run(scenario)
    o.scope.settle(2)
    expected=["reset-alias","flush","refresh"] if continuation=="close" else [
        "reset-alias","refresh",("dataset-handoff",("dataset.image_facts.update_matching",scope))]
    assert o.events==expected


def test_changed_choice_during_reading_does_not_save_or_retarget(harness,monkeypatch):
    from qt_app import learning_help_search
    o=harness
    def scenario(dialog):
        reader=Reading(dialog)
        def settle(owner):
            o.page.tag_name.setText("Changed during reading")
            reader.refuse=False;reader.close();return True
        monkeypatch.setattr(learning_help_search,"close_learning_libraries",settle)
        button(dialog,"Create SDXL Tag").click()
        assert not o.events and dialog.isVisible()
    o.run(scenario)


def test_reading_prompt_cannot_inject_result_or_second_create(harness,monkeypatch):
    from qt_app import learning_help_search
    o=harness;attempted=[]
    def scenario(dialog):
        reader=Reading(dialog)
        def settle(owner):
            attempted.append(True);dialog.accept();dialog.reject()
            button(dialog,"Create SDXL Tag").click()
            assert dialog.isVisible() and not o.events
            return False
        monkeypatch.setattr(learning_help_search,"close_learning_libraries",settle)
        button(dialog,"Create SDXL Tag").click()
        assert attempted==[True] and not o.events
        reader.refuse=False;reader.close()
    o.run(scenario)


def test_close_reading_prompt_cannot_start_create(harness,monkeypatch):
    from qt_app import learning_help_search
    o=harness
    def scenario(dialog):
        reader=Reading(dialog)
        def settle(owner):
            button(dialog,"Create SDXL Tag").click()
            assert not o.events
            return False
        monkeypatch.setattr(learning_help_search,"close_learning_libraries",settle)
        dialog.reject()
        assert not o.events and dialog.isVisible()
        reader.refuse=False;reader.close()
    o.run(scenario)


def test_missing_alias_dependency_is_explicit_in_source():
    tree=ast.parse((Path(__file__).resolve().parents[1]/"qt_app/knowledge_page.py").read_text(encoding="utf-8"))
    aliases=next(node for node in tree.body if isinstance(node,ast.ImportFrom) and node.module=="core.tag_alias_relationships")
    assert "TagAliasMove" in {item.name for item in aliases.names}
    page=next(node for node in tree.body if isinstance(node,ast.ClassDef) and node.name=="KnowledgePage")
    review=next(node for node in page.body if isinstance(node,ast.FunctionDef) and node.name=="_review_alias_collision")
    assert "movable" in {arg.arg for arg in review.args.kwonlyargs}


@pytest.mark.parametrize("late_reading",[False,True])
def test_character_link_and_optional_alias_have_separate_effects(harness,late_reading):
    o=harness;effects=[];p=o.page;ns=o.namespace
    ns["CharacterTagBridge"]=lambda *args:NS(apply_reviewed_link=lambda *args:effects.append("link"))
    ns["TagCollection"]=lambda values:NS(to_list=lambda:list(values))
    ns["normalize_tag"]=lambda value:str(value).casefold()
    ns["TagAliasMove"]=lambda alias,owner:NS(alias=alias,from_tag_id=owner)
    ns["TagAliasChange"]=lambda *args,**kwargs:NS(args=args,kwargs=kwargs)
    ns["classify_system_knowledge_change"]=lambda *args,**kwargs:NS(completion_summary=lambda:"Synthetic alias saved")
    ns["KnowledgePage"]._record_downstream_classification=lambda *args:None
    p._inline_character_record_saved=lambda *args:effects.append("refresh-link")
    p._reload_modifier_roles=lambda:None;p._queue_identity_dependency_refresh=lambda *args:None
    p._tag_aliases=lambda record:()
    p._tag_alias_service=NS(effective_for_tag=lambda tag_id:NS(aliases=()),
        resolve=lambda alias:NS(owner_ids=("previous-owner",)),apply=lambda changes:effects.append(changes))
    p.tags.tags["previous-owner"]=NS(id="previous-owner",display="Previous preferred name")
    p.characters.characters={"character":NS(name="Synthetic character")}
    p.tag_aliases=NS(set_values=lambda values:None)
    p._review_alias_collision=lambda alias,record,owners,*,movable: "move" if movable else "cancel"
    readers=[]
    def confirm(*args):
        if late_reading:readers.append(Reading(p._active_tag_editor_dialog))
        return True
    p._confirm_alias_additions=confirm
    def scenario(dialog):
        message=p._complete_character_creation_decision(
            {"action":"link_existing","record_id":"character","alias":"Synthetic alias"},o.record,dialog)
        assert effects[:2]==["link","refresh-link"]
        assert not p._character_creation_link_failed
        if late_reading:
            assert len(effects)==2 and "optional Other Name was not applied" in message
        else:
            assert len(effects)==3
            move=effects[2][0].kwargs["moves"][0]
            assert (move.alias,move.from_tag_id)==("Synthetic alias","previous-owner")
    o.run(scenario)


@pytest.mark.parametrize("theme",["light","dark"])
def test_factory_exact_help_f1_offline_find_and_return(harness,library,guided_source_font,theme):
    """Visible source factory/header only; synthetic panel is not full-page acceptance."""
    from qt_app.theme import apply_theme
    o=harness;apply_theme(o.scope.app,theme);group=theme+"-tag-details-factory"
    def scenario(dialog):
        dialog.resize(1020,720);o.scope.settle(2)
        before=o.page.tag_name.text()
        capture(dialog,group,"01_original_factory_synthetic_panel")
        dialog.activateWindow();dialog.help_button.setFocus();wait_for(dialog.help_button.hasFocus)
        QTest.keyClick(dialog.help_button,Qt.Key_F1)
        wait_for(lambda:dialog.help_button._help_dialog is not None)
        guide=dialog.help_button._help_dialog
        capture(guide,group,"02_exact_f1_guide")
        QTest.mouseClick(next(control for control in guide.findChildren(QPushButton)
            if control.accessibleName()=="Open offline Learning Library"),Qt.LeftButton)
        wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
        lib=library[1][-1];reader=lib._reader
        assert lib._context=="tag-details" and lib._current.topic.topic_id=="learning:tag-details"
        capture(reader,group,"03_exact_offline_article")
        QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier)
        QTest.keyClicks(reader.find_text,"Save Tag");QTest.keyClick(reader.find_text,Qt.Key_Return)
        assert reader.guide.textCursor().hasSelection()
        capture(reader,group,"04_article_find")
        reader.find_text.clear()
        QTest.keyClicks(reader.find_text,"Embedded Character fields")
        QTest.keyClick(reader.find_text,Qt.Key_Return)
        assert reader.guide.textCursor().hasSelection()
        capture(reader,group,"04b_embedded_save_admission")
        for term,name in [("appearance profile","04c_appearance_scope"),("may have completed","04d_uncertain_outcome")]:
            reader.find_text.clear();QTest.keyClicks(reader.find_text,term)
            QTest.keyClick(reader.find_text,Qt.Key_Return)
            assert reader.guide.textCursor().hasSelection()
            capture(reader,group,name)
        QTest.mouseClick(next(control for control in reader.findChildren(QPushButton) if "Return" in control.text()),Qt.LeftButton)
        lib.close();guide.close();o.scope.settle(2)
        assert dialog.isVisible() and o.page.tag_name.text()==before and not o.events
        # Exercise the visible Help button independently from its F1 affordance.
        QTest.mouseClick(dialog.help_button,Qt.LeftButton)
        wait_for(lambda:dialog.help_button._help_dialog is not None and dialog.help_button._help_dialog.isVisible())
        dialog.help_button._help_dialog.close()
        capture(dialog,group,"05_explicit_return_preserves_draft")
    o.run(scenario)
