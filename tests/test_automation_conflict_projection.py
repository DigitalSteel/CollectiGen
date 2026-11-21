from dataclasses import FrozenInstanceError
import json
import time
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


# Projection harnesses contain QObject roots and Python callback cycles. End
# their native lifetimes and restore application globals before the next test.
pytestmark = pytest.mark.usefixtures("qt_test_scope")


def _state(monkeypatch,tmp_path):
    import qt_app.automation_page as module
    from core import AppSettings,DatasetManager,EventBus,TagDatabase

    defaults=tmp_path/"defaults"; defaults.mkdir()
    user=tmp_path/"user"; user.mkdir()
    for name in ("relationships.json","conflicts.json","automation_rules.json"):
        (defaults/name).write_text("{}",encoding="utf-8")
    monkeypatch.setattr(module,"DEFAULTS_DIR",defaults)
    monkeypatch.setattr(module,"USER_DATA_DIR",user)
    monkeypatch.setattr(module,"CATEGORIES_PATH",user/"categories.json")
    monkeypatch.setattr(module,"RELATIONSHIPS_PATH",user/"relationships.json")
    knowledge=TagDatabase(user/"tags.json")
    knowledge.add_known_tag("red",category="image")
    knowledge.add_known_tag("blue",category="image")
    knowledge.save()
    state=SimpleNamespace(
        knowledge=knowledge,dataset=DatasetManager(knowledge=knowledge),
        events=EventBus(),settings=AppSettings(),jobs=object(),
        begin_long_operation=Mock(return_value=(True,"")),
        update_long_operation=Mock(),finish_long_operation=Mock(),
        request_long_operation_cancel=Mock(return_value=True),
    )
    return module,state,defaults,user


def _entry(name,red_id,blue_id,*,disabled=False,scope="same_character"):
    from core.knowledge_relationships import (
        KnowledgeRelationship,RelationshipEndpoint,SCOPED_CONSTRAINT,
    )
    relationship=KnowledgeRelationship(
        name,SCOPED_CONSTRAINT,
        (
            RelationshipEndpoint("tag",red_id,"red"),
            RelationshipEndpoint("tag",blue_id,"blue"),
        ),
        directed=False,label=name,scope=scope,disabled=disabled,
        source="synthetic",
    )
    return SimpleNamespace(relationship=relationship,authority="personal")


def test_factory_returns_frozen_exact_rows_and_tracks_source_freshness(
    monkeypatch,tmp_path,
):
    module,state,defaults,_user=_state(monkeypatch,tmp_path)
    red=state.knowledge.find("red"); blue=state.knowledge.find("blue")
    entries=(
        _entry("Zulu disabled",red.id,blue.id,disabled=True,scope="image"),
        _entry("Alpha active",red.id,blue.id),
    )
    monkeypatch.setattr(
        module,"conflict_workspace_entries",
        lambda *_args,**_kwargs:(object(),entries),
    )

    projection=module.prepare_automation_conflict_projection(state)

    assert tuple(row.relationship_id for row in projection.rows)==(
        "Alpha active","Zulu disabled",
    )
    active,disabled=projection.rows
    assert active.tag_ids==(red.id,blue.id)
    assert active.columns==(
        "Alpha active","red, blue","Same subject / character",
        "No automatic exceptions",
    )
    assert disabled.disabled
    assert disabled.columns[0]=="Disabled · Zulu disabled"
    assert disabled.columns[2]=="Image-wide"
    assert "personal · synthetic" in disabled.tooltip
    with pytest.raises(FrozenInstanceError):
        active.disabled=True
    assert projection.is_current(state)
    (defaults/"conflicts.json").write_text('{"changed":true}',encoding="utf-8")
    assert not projection.is_current(state)


def test_factory_honors_cancellation_before_and_after_projection(
    monkeypatch,tmp_path,
):
    module,state,_defaults,_user=_state(monkeypatch,tmp_path)
    build=Mock(return_value=(None,()))
    monkeypatch.setattr(module,"conflict_workspace_entries",build)
    cancelled=SimpleNamespace(checkpoint=Mock(return_value=False))
    with pytest.raises(InterruptedError):
        module.prepare_automation_conflict_projection(state,cancelled)
    build.assert_not_called()

    job=SimpleNamespace(checkpoint=Mock(side_effect=(True,False)))
    with pytest.raises(InterruptedError):
        module.prepare_automation_conflict_projection(state,job)
    build.assert_called_once()


def test_deferred_page_does_not_run_projection_factory_inline(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication

    module,state,_defaults,_user=_state(monkeypatch,tmp_path)
    app=QApplication.instance() or QApplication([])
    prepare=Mock(side_effect=AssertionError("projection ran inline"))
    scheduled=[]
    monkeypatch.setattr(module,"prepare_automation_conflict_projection",prepare)
    monkeypatch.setattr(
        module.AutomationPage,"_start_behavior_capability_check",lambda _self:None,
    )
    monkeypatch.setattr(
        module.QTimer,"singleShot",lambda _delay,callback:scheduled.append(callback),
    )

    page=module.AutomationPage(
        state,defer_expensive_initialization=True,
    )
    try:
        prepare.assert_not_called()
        assert scheduled
        assert page.diagnostic_conflict_tree.topLevelItemCount()==0
        assert page.conflict_loading_status.text()==(
            "Loading diagnostic conflict rules…"
        )
        assert page.rule_tree.isEnabled()
    finally:
        page._shutdown_requested=True
        page.close(); app.processEvents()


def _projection_harness(module):
    from PySide6.QtWidgets import QComboBox,QLabel,QLineEdit,QPushButton,QTreeWidget

    search=QLineEdit()
    lifecycle=QComboBox()
    lifecycle.addItem("Active rules","active")
    lifecycle.addItem("Disabled rules","disabled")
    lifecycle.addItem("All rules","all")
    harness=SimpleNamespace(
        state=object(),_shutdown_requested=False,
        _defer_expensive_initialization=True,
        _conflict_projection_task=None,_conflict_projection=None,
        _conflict_projection_generation=0,_conflict_projection_retries=0,
        _pending_conflict_editor_open=False,
        _conflict_focus_tag_id="",_conflict_focus_relationship_id="",
        diagnostic_conflict_tree=QTreeWidget(),conflict_search=search,
        conflict_lifecycle=lifecycle,edit_conflict_rule=QPushButton(),
        conflict_retry=QPushButton(),conflict_loading_status=QLabel(),
        open_conflict_rule_workspace=Mock(),
        _start_conflict_projection=Mock(),
    )
    harness.diagnostic_conflict_tree.setHeaderLabels(("Conflict","Tags","Scope","Allow"))
    for name in (
        "_populate_conflict_projection","_filter_conflict_rules",
        "_conflict_selection_changed","_focus_conflict_tree",
        "_open_pending_conflict_editor","_reload_conflict_projection",
        "_queue_conflict_projection","_conflict_projection_failed",
        "_conflict_projection_complete",
    ):
        setattr(
            harness,name,
            getattr(module.AutomationPage,name).__get__(harness),
        )
    return harness


def test_out_of_order_and_stale_results_retry_once_then_show_recovery(
    monkeypatch,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    import qt_app.automation_page as module

    app=QApplication.instance() or QApplication([])
    harness=_projection_harness(module)
    old=SimpleNamespace(cancel=Mock()); current=SimpleNamespace(cancel=Mock())
    harness._conflict_projection_task=current
    stale=SimpleNamespace(is_current=Mock(return_value=False))

    module.AutomationPage._conflict_projection_complete(harness,old,stale)
    stale.is_current.assert_not_called()
    assert harness._conflict_projection_task is current

    starts=[]
    monkeypatch.setattr(
        module.QTimer,"singleShot",lambda _delay,callback:starts.append(callback),
    )
    module.AutomationPage._conflict_projection_complete(harness,current,stale)
    assert harness._conflict_projection_retries==1
    current.cancel.assert_called_once_with()
    assert len(starts)==1

    replacement=SimpleNamespace(cancel=Mock())
    harness._conflict_projection_task=replacement
    module.AutomationPage._conflict_projection_complete(
        harness,replacement,stale,
    )
    assert harness._conflict_projection_task is None
    assert harness.conflict_retry.isVisible()
    assert "could not be loaded" in harness.conflict_loading_status.text()
    app.processEvents()


def test_failure_retry_resets_budget_and_queues_new_projection(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    import qt_app.automation_page as module

    app=QApplication.instance() or QApplication([])
    harness=_projection_harness(module)
    task=object(); harness._conflict_projection_task=task
    harness._pending_conflict_editor_open=True
    module.AutomationPage._conflict_projection_failed(harness,task,"synthetic")
    assert harness._conflict_projection_task is None
    assert not harness._pending_conflict_editor_open
    assert harness.conflict_retry.isVisible()

    queued=Mock(); harness._queue_conflict_projection=queued
    harness._conflict_projection_retries=1
    module.AutomationPage._reload_conflict_projection(harness)
    assert harness._conflict_projection_retries==0
    queued.assert_called_once_with()
    app.processEvents()


def test_current_delivery_preserves_filter_focus_and_opens_pending_editor_once(
    monkeypatch,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    import qt_app.automation_page as module

    app=QApplication.instance() or QApplication([])
    harness=_projection_harness(module)
    harness.conflict_search.setText("active")
    harness._conflict_focus_relationship_id="active-id"
    harness._pending_conflict_editor_open=True
    task=object(); harness._conflict_projection_task=task
    projection=SimpleNamespace(
        rows=(
            module.AutomationConflictRow(
                "active-id",("red",),False,
                ("Active colors","red","Image-wide","Always applies"),"active",
            ),
            module.AutomationConflictRow(
                "disabled-id",("blue",),True,
                ("Disabled · Old colors","blue","Image-wide","Always applies"),"old",
            ),
        ),
        is_current=Mock(return_value=True),
    )
    monkeypatch.setattr(module.QTimer,"singleShot",lambda _delay,callback:callback())

    module.AutomationPage._conflict_projection_complete(
        harness,task,projection,
    )

    tree=harness.diagnostic_conflict_tree
    assert tree.topLevelItemCount()==2
    assert tree.currentItem().data(0,Qt.UserRole)=="active-id"
    assert not tree.topLevelItem(0).isHidden()
    assert tree.topLevelItem(1).isHidden()
    harness.open_conflict_rule_workspace.assert_called_once_with()
    assert not harness._pending_conflict_editor_open
    module.AutomationPage._open_pending_conflict_editor(harness)
    harness.open_conflict_rule_workspace.assert_called_once_with()
    app.processEvents()


def test_shutdown_cancels_task_and_ignores_late_completion(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    import qt_app.automation_page as module

    app=QApplication.instance() or QApplication([])
    harness=_projection_harness(module)
    task=SimpleNamespace(cancel=Mock())
    harness._conflict_projection_task=task
    harness._capability_task=None; harness._task=None
    harness._pending_conflict_editor_open=True
    harness._notify_background_work_finished=Mock()
    harness.background_work_finished=SimpleNamespace(emit=Mock())
    monkeypatch.setattr(module.QTimer,"singleShot",lambda _delay,callback:callback())

    assert module.AutomationPage.request_background_shutdown(harness)
    task.cancel.assert_called_once_with()
    assert harness._conflict_projection_task is None
    assert not harness._pending_conflict_editor_open
    result=SimpleNamespace(is_current=Mock(return_value=True))
    module.AutomationPage._conflict_projection_complete(harness,task,result)
    result.is_current.assert_not_called()
    assert harness._conflict_projection is None
    app.processEvents()


def test_pending_editor_rejects_projection_that_stales_after_adoption(
    monkeypatch,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QTreeWidgetItem
    import qt_app.automation_page as module

    app=QApplication.instance() or QApplication([])
    harness=_projection_harness(module)
    projection=SimpleNamespace(is_current=Mock(return_value=False))
    harness._conflict_projection=projection
    harness._pending_conflict_editor_open=True
    harness.diagnostic_conflict_tree.addTopLevelItem(
        QTreeWidgetItem(("Previously current",)),
    )
    harness.edit_conflict_rule.setEnabled(True)
    reload_projection=Mock()
    harness._reload_conflict_projection=reload_projection

    module.AutomationPage._open_pending_conflict_editor(harness)

    assert not harness._pending_conflict_editor_open
    assert harness._conflict_projection is None
    assert harness.diagnostic_conflict_tree.topLevelItemCount()==0
    assert not harness.edit_conflict_rule.isEnabled()
    assert harness.conflict_retry.isVisible()
    assert harness.conflict_loading_status.isVisible()
    assert harness.conflict_loading_status.text()==(
        "Rules changed. Reload the list, then choose the rule to edit."
    )
    reload_projection.assert_not_called()
    harness.open_conflict_rule_workspace.assert_not_called()
    app.processEvents()


def test_factory_builds_real_synthetic_relationship_projection(
    monkeypatch,tmp_path,
):
    module,state,defaults,user=_state(monkeypatch,tmp_path)
    import core.paths as core_paths
    import core.relationship_evaluator as evaluator_module
    from core.knowledge_relationships import (
        KnowledgeRelationship,RelationshipEndpoint,SCOPED_CONSTRAINT,
    )

    red=state.knowledge.find("red"); blue=state.knowledge.find("blue")
    relationship=KnowledgeRelationship(
        "synthetic.current",SCOPED_CONSTRAINT,
        (
            RelationshipEndpoint("tag",red.id,"red"),
            RelationshipEndpoint("tag",blue.id,"blue"),
        ),
        directed=False,scope="same_object",label="Synthetic current",
        source="personal",layer="user",disabled=True,
    )
    payload={"schema_version":1,"relationships":[relationship.to_dict()]}
    (user/"relationships.json").write_text(
        json.dumps(payload),encoding="utf-8",
    )
    monkeypatch.setattr(core_paths,"DEFAULTS_DIR",defaults)
    monkeypatch.setattr(
        core_paths,"RELATIONSHIPS_PATH",user/"relationships.json",
    )
    monkeypatch.setattr(evaluator_module,"_ACTIVE_EVALUATOR_CACHE",None)

    projection=module.prepare_automation_conflict_projection(state)

    row=next(
        row for row in projection.rows
        if row.relationship_id=="synthetic.current"
    )
    assert row.disabled
    assert row.tag_ids==(red.id,blue.id)
    assert row.columns[:3]==(
        "Disabled · Synthetic current","red, blue",
        "Same owned object / assignment",
    )
    assert projection.is_current(state)


def test_factory_marks_mid_build_source_mutation_stale(monkeypatch,tmp_path):
    module,state,defaults,_user=_state(monkeypatch,tmp_path)
    def mutate_source(*_args,**_kwargs):
        (defaults/"conflicts.json").write_text(
            '{"rules":[]}',encoding="utf-8",
        )
        return None,()
    monkeypatch.setattr(module,"conflict_workspace_entries",mutate_source)

    projection=module.prepare_automation_conflict_projection(state)

    assert not projection.is_current(state)


def test_in_memory_knowledge_revision_invalidates_projection(
    monkeypatch,tmp_path,
):
    module,state,_defaults,_user=_state(monkeypatch,tmp_path)
    monkeypatch.setattr(
        module,"conflict_workspace_entries",
        lambda *_args,**_kwargs:(None,()),
    )
    projection=module.prepare_automation_conflict_projection(state)
    state.knowledge._relationship_signature_revision+=1
    assert not projection.is_current(state)


def test_real_coordinator_delivers_one_async_projection(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core.background_jobs import BackgroundJobManager
    import qt_app.automation_page as module

    app=QApplication.instance() or QApplication([])
    manager=BackgroundJobManager(limits={"cpu":1})
    harness=_projection_harness(module)
    harness.state=SimpleNamespace(jobs=manager)
    row=module.AutomationConflictRow(
        "async-id",("red",),False,
        ("Async rule","red","Image-wide","No automatic exceptions"),
        "async tooltip",
    )
    projection=SimpleNamespace(
        rows=(row,),is_current=Mock(return_value=True),
    )
    monkeypatch.setattr(
        module,"prepare_automation_conflict_projection",
        Mock(return_value=projection),
    )
    try:
        module.AutomationPage._start_conflict_projection(harness)
        deadline=time.monotonic()+3
        while harness._conflict_projection is None and time.monotonic()<deadline:
            app.processEvents()
            time.sleep(.01)
        assert harness._conflict_projection is projection
        assert harness._conflict_projection_task is None
        assert harness.diagnostic_conflict_tree.topLevelItemCount()==1
        assert harness.diagnostic_conflict_tree.topLevelItem(0).text(0)==(
            "Async rule"
        )
    finally:
        harness._shutdown_requested=True
        manager.shutdown(wait=True,timeout=3)
        app.processEvents()


def test_conflict_workspace_checkpoint_cancels_before_workspace_projection(
    monkeypatch,tmp_path,
):
    import qt_app.conflict_rule_workspace as module

    workspace_entries=Mock(return_value=())
    service=SimpleNamespace(workspace_entries=workspace_entries)
    service_factory=Mock(return_value=service)
    legacy=object()
    from_legacy=Mock(return_value=legacy)
    load_conflicts=Mock(return_value=object())
    monkeypatch.setattr(module,"RelationshipWorkspaceService",service_factory)
    monkeypatch.setattr(
        module.KnowledgeRelationshipRegistry,"from_legacy",from_legacy,
    )
    monkeypatch.setattr(module.ConflictRuleEngine,"load",load_conflicts)
    checkpoint=Mock(side_effect=InterruptedError("cancelled at phase boundary"))
    knowledge=object(); defaults=tmp_path/"defaults"

    with pytest.raises(InterruptedError,match="phase boundary"):
        module.conflict_workspace_entries(
            knowledge,defaults,tmp_path/"relationships.json",
            checkpoint=checkpoint,
        )

    service_factory.assert_called_once_with(
        defaults/"relationships.json",tmp_path/"relationships.json",
        tags=knowledge,
    )
    load_conflicts.assert_called_once_with(
        defaults/"conflicts.json",tags=knowledge,
    )
    from_legacy.assert_called_once()
    checkpoint.assert_called_once_with()
    workspace_entries.assert_not_called()


def test_real_page_starts_conflict_worker_only_after_first_visible_paint(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    module,state,_defaults,_user=_state(monkeypatch,tmp_path)
    app=QApplication.instance() or QApplication([])

    class Signal:
        def connect(self,receiver):
            self.receiver=receiver

    class Task:
        instances=[]
        def __init__(self,*args,**kwargs):
            self.args=args; self.kwargs=kwargs; self.started=False; self.cancelled=False
            self.signals=SimpleNamespace(
                complete=Signal(),failed=Signal(),cancelled=Signal(),
            )
            self.instances.append(self)
        def start(self):
            self.started=True
        def cancel(self):
            self.cancelled=True

    monkeypatch.setattr(module,"CoordinatedCallTask",Task)
    monkeypatch.setattr(
        module.AutomationPage,"_start_behavior_capability_check",lambda _self:None,
    )

    page=module.AutomationPage(
        state,defer_expensive_initialization=True,
    )
    app.processEvents(); QTest.qWait(10); app.processEvents()
    assert not page._conflict_initial_paint_done
    assert Task.instances==[]

    page.show(); app.processEvents(); QTest.qWait(10); app.processEvents()
    assert page._conflict_initial_paint_done
    assert len(Task.instances)==1
    assert Task.instances[0].started
    assert Task.instances[0].kwargs["resource"]=="cpu"

    first_count=len(Task.instances)
    closed_before_paint=module.AutomationPage(
        state,defer_expensive_initialization=True,
    )
    app.processEvents(); QTest.qWait(10); app.processEvents()
    assert not closed_before_paint._conflict_initial_paint_done
    closed_before_paint.close(); app.processEvents(); QTest.qWait(10); app.processEvents()
    assert len(Task.instances)==first_count

    page.request_background_shutdown(); page.close()
    app.processEvents()
