"""Synthetic reviewed choices and real Qt completion; no model/registry jobs."""
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def returning(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.model_resource_dialog import ModelResourceDialog
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    class Base(ModelResourceDialog):
        def _load(self): pass
        def _update_actions(self): pass
    class Workspace(ModelWorkspaceDialog):
        def __init__(self, registry, jobs, family): ModelResourceDialog.__init__(self, registry, jobs, family)
        def _load(self): pass
        def _update_actions(self): pass
        def _selection_changed(self, *_): pass
    app = QApplication.instance() or QApplication([])
    data = SimpleNamespace(resources={}, revision="revision", catalog="catalog", current=True)
    registry = SimpleNamespace(snapshot=lambda: ({"resources": data.resources}, data.revision))
    jobs = SimpleNamespace(cancel=lambda key: None)
    dialogs = []
    def make(kind="workspace"):
        d = (Workspace if kind == "workspace" else Base)(registry, jobs, "SDXL")
        d._settle_reading = lambda: data.current
        if kind == "workspace":
            d.role = SimpleNamespace(currentText=lambda: "checkpoint")
            d._records = {}
            d.workspace = SimpleNamespace(protected_roots=())
            d._return_to_selector = True
            d.collect_for_import = False
            d.select_plan = False
            d._companion_handoff = None
            d._known_folder_context = None
            d._index_preview = None
            d._folder_checked = set()
            d._folder_assignments = {}
            d.guidance_goal = ""
            d.guidance_goal_kind = "character"
            d.guidance_target_id = "target"
            d.guidance_configuration = None
            d.image_count = 0
            d.selected_for_selector_id = ""
            d.selected_import_choice = None
            d.selected_companion_choice = None
            d.selected_guidance = None
            d.selected_guidance_configuration = None
            d.selected_generation_configuration = None
            d._generation_handoff_ready = False
            d.registration_applied = False
            d._note_drafts = {}
            d._confirm_note_close = lambda: True
            d._stash_notes = lambda: None
            for name in ("artwork", "import_plan", "usage", "swarm_onboarding", "swarm_import", "companion", "cache", "relocation", "copy"):
                setattr(d, f"_request_{name}_close", lambda continuation: True)
            d.browser = SimpleNamespace(close_artwork=lambda: None)
            d._close_known_folder_review = lambda: True
            d._companion_guard = lambda *a, **k: ()
            d._update_planning_summary = lambda: None
            d.continue_generation_button = SimpleNamespace(hide=lambda: None, show=lambda: None)
        d._snapshot_token = data.revision
        # Unexpected submission fails before any real operation can execute.
        d._run = lambda *a, **k: pytest.fail("unexpected model/registry worker submission")
        d.show(); app.processEvents(); dialogs.append(d)
        return d
    def inspection(identity="id"):
        def check():
            if not data.source_current: raise ValueError("synthetic source changed")
        return SimpleNamespace(path=Path("synthetic/model.safetensors"), resource_id=identity, check_current=check)
    data.source_current = True
    yield SimpleNamespace(make=make, data=data, registry=registry, inspection=inspection, app=app)
    for d in dialogs:
        from shiboken6 import isValid
        if not isValid(d): continue
        for name in ("artwork", "import_plan", "usage", "swarm_onboarding", "swarm_import", "companion", "cache", "relocation", "copy"):
            setattr(d, f"_request_{name}_close", lambda continuation: True)
        d._task = None; d._settle_reading = lambda: True; d.reject(); d.deleteLater()
    app.processEvents()


def select(d, identity="id"):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QTreeWidgetItem
    item = QTreeWidgetItem(["Synthetic model"])
    item.setData(0, Qt.UserRole, identity)
    d.models.addTopLevelItem(item); d.models.setCurrentItem(item)
    d._records[identity] = {"label": "reviewed"}


def test_base_verified_return_waits_for_explicit_retry_without_registering_again(returning):
    d = returning.make("base")
    returning.data.resources["id"] = {}
    returning.data.current = False
    d._used("id", returning.inspection())
    assert d.selected_resource_id == "" and d.isVisible()
    assert "Nothing was accepted" in d.status.text()
    observed = []
    d.accepted.connect(lambda: observed.append(d.selected_resource_id))
    returning.data.current = True
    d._use()  # Uses retained verification; _run is forbidden by the fixture.
    assert observed == ["id"] and d.selected_resource_id == "id"


@pytest.mark.parametrize("change", ["family", "revision", "source"])
def test_base_stale_verified_return_is_held(returning, change):
    d = returning.make("base")
    returning.data.resources["id"] = {}
    returning.data.current = False
    d._used("id", returning.inspection())
    returning.data.current = True
    if change == "family": d.family.setText("Anima")
    elif change == "revision": returning.data.revision = "changed"
    else: returning.data.source_current = False
    d._use()
    assert d.isVisible() and d.selected_resource_id == ""
    assert "Return held" in d.status.text()


@pytest.mark.parametrize("final_refusal", [False, True])
def test_selector_fields_are_visible_to_consumer_only_after_final_guard(returning, final_refusal):
    d = returning.make(); select(d)
    observed = []
    d.accepted.connect(lambda: observed.append(d.selected_for_selector_id))
    if final_refusal:
        calls = iter([True, True, False])
        d._settle_reading = lambda: next(calls)
    d._return_selected_to_selector()
    assert observed == ([] if final_refusal else ["id"])
    assert d.selected_for_selector_id == ("" if final_refusal else "id")


def test_child_continuation_never_accepts_and_discard_permission_is_not_reused(returning):
    d = returning.make(); select(d)
    callbacks, notes, results = [], [], []
    def note_close():
        notes.append(True); d._allow_note_close = True; return True
    d._confirm_note_close = note_close
    d._request_usage_close = lambda cb: callbacks.append(cb) or False
    d.finished.connect(results.append)
    d._return_selected_to_selector()
    assert not d._allow_note_close and results == [] and d.selected_for_selector_id == ""
    callbacks[0](); callbacks[0]()
    assert results == [] and d.isVisible()
    d._request_usage_close = lambda cb: True
    d._return_selected_to_selector()
    assert len(notes) == 2 and d.selected_for_selector_id == "id" and len(results) == 1
    callbacks[0]()  # A late old callback cannot retire a delivered choice.
    assert len(results) == 1


def test_synchronous_child_callback_cannot_turn_guarded_return_into_empty_accept(returning):
    d = returning.make(); select(d)
    d._request_usage_close = lambda cb: cb() or True
    d._return_selected_to_selector()
    assert d.isVisible() and d.selected_for_selector_id == ""


def test_child_still_visible_prevents_accept_even_when_close_helper_returns_true(returning):
    from PySide6.QtWidgets import QDialog
    d = returning.make(); select(d)
    child = QDialog(d); child.show(); d._usage_dialog = child
    d._return_selected_to_selector()
    assert d.isVisible() and d.selected_for_selector_id == ""
    child.hide()


def test_direct_done_accepted_runs_workspace_note_guard(returning):
    from PySide6.QtWidgets import QDialog
    d = returning.make(); select(d)
    d._pending_model_return = ({"selected_for_selector_id": "id"}, lambda: None)
    d._confirm_note_close = lambda: False
    d.done(QDialog.Accepted)
    assert d.isVisible() and d.selected_for_selector_id == ""


def test_import_retained_choice_retries_without_recapturing_or_registering(returning):
    d = returning.make(); d.collect_for_import = True
    inspection = returning.inspection(); d._inspection = inspection
    review = SimpleNamespace(registry_token="revision", selected_paths=(inspection.path,))
    choice = {"kind": "registration", "review": review}
    returning.data.current = False
    d._collected_import_choice(choice, context=d._model_return_context())
    assert d.selected_import_choice is None
    returning.data.current = True
    d._use()
    assert d.selected_import_choice["review"].selected_paths == (inspection.path,)
    assert not d.isVisible()


@pytest.mark.parametrize("change", ["draft", "revision", "source"])
def test_import_stale_candidate_cannot_publish_on_direct_accept(returning, change):
    d = returning.make(); d.collect_for_import = True
    inspection = returning.inspection(); d._inspection = inspection
    choice = {"kind": "registration", "review": SimpleNamespace(registry_token="revision", selected_paths=(inspection.path,))}
    calls = iter([True, True, False])
    d._settle_reading = lambda: next(calls)
    d._collected_import_choice(choice, context=d._model_return_context())
    d._settle_reading = lambda: True
    if change == "draft": d.family.setText("Anima")
    elif change == "revision": returning.data.revision = "new"
    else: returning.data.source_current = False
    d.accept()
    assert d.isVisible() and d.selected_import_choice is None


def guidance_dialog(returning, monkeypatch, d, *, after_exec=None):
    import qt_app.model_workflow_guidance_dialog as module
    from PySide6.QtWidgets import QDialog
    opened = []
    plan = SimpleNamespace(request=SimpleNamespace(goal_kind="character", target_id="target", workflow_kind="training"))
    service = SimpleNamespace(_loaded_token="catalog", catalog_write_token=lambda: returning.data.catalog)
    class Review:
        def __init__(self, service, machine, **kw):
            opened.append(self); self.registry_snapshot = kw["registry_snapshot"]; self.plan = plan
            self.goal_kind = SimpleNamespace(count=lambda: 0, findData=lambda value: -1)
            self.target = SimpleNamespace(findData=lambda value: -1)
            self.goal = SimpleNamespace(setText=lambda value: None, text=lambda: "Reviewed goal")
        def exec(self):
            if after_exec: after_exec()
            return QDialog.Accepted
        def selected_configuration(self): return "training configuration"
        def selected_generation_configuration(self): return None
    monkeypatch.setattr(module, "ModelWorkflowGuidanceDialog", Review)
    result = (service, object(), returning.registry.snapshot()[0], (), ())
    return result, opened, plan


def test_training_result_refusal_retries_private_review_without_opening_another_child(returning, monkeypatch):
    d = returning.make(); d.select_plan = True
    result, opened, plan = guidance_dialog(returning, monkeypatch, d, after_exec=lambda: setattr(returning.data, "current", False))
    d._guidance_ready(result, "", context=d._model_return_context())
    assert d.selected_guidance is None and len(opened) == 1
    observed = []
    d.accepted.connect(lambda: observed.append((d.selected_guidance, d.selected_guidance_configuration)))
    returning.data.current = True
    d._open_guidance()
    assert len(opened) == 1 and observed == [(plan, "training configuration")]


def test_ordinary_training_planning_keeps_public_return_fields_empty(returning, monkeypatch):
    d = returning.make()
    result, opened, plan = guidance_dialog(returning, monkeypatch, d)
    d._guidance_ready(result, "", context=d._model_return_context())
    assert len(opened) == 1 and d.isVisible()
    assert d.guidance_configuration == "training configuration"
    assert d.selected_guidance is None and d.selected_guidance_configuration is None


@pytest.mark.parametrize("change", ["context", "registry", "catalog", "source"])
def test_stale_guidance_is_held_before_opening_a_child(returning, monkeypatch, change):
    d = returning.make(); d.select_plan = True
    result, opened, _ = guidance_dialog(returning, monkeypatch, d)
    context = d._model_return_context()
    if change == "context": d.image_count += 1
    elif change == "registry": returning.data.resources["new"] = {}
    elif change == "catalog": returning.data.catalog = "new"
    else:
        returning.data.source_current = False
        result = (*result[:4], (returning.inspection(),))
    # Pin the prepared snapshot rather than sharing the live memory dictionary.
    if change == "registry": result = (result[0], result[1], {"resources": {}}, result[3], result[4])
    d._guidance_ready(result, "", context=context)
    assert opened == [] and d.selected_guidance is None


@pytest.mark.parametrize("stale", ["none", "source", "declaration", "location", "handoff"])
def test_companion_registration_fact_survives_read_refusal_but_choice_waits(returning, stale):
    d = returning.make()
    inspection = returning.inspection()
    d._companion_handoff = SimpleNamespace(slot="base")
    returning.data.resources["id"] = {"declarations": [{"role": "checkpoint", "family": "SDXL"}],
        "locations": [{"path": str(inspection.path)}]}
    d._acknowledge_registration("id", ("id",))
    returning.data.current = False
    d._companion_registered("id", inspection, "checkpoint", "SDXL")
    assert d.registration_applied and d.selected_companion_choice is None
    returning.data.current = True
    if stale == "source": returning.data.source_current = False
    elif stale == "declaration": returning.data.resources["id"]["declarations"] = []
    elif stale == "location": returning.data.resources["id"]["locations"] = []
    elif stale == "handoff": d._companion_handoff = SimpleNamespace(slot="different")
    d.accept()
    assert d.registration_applied
    assert (d.selected_companion_choice is None) is (stale != "none")
    assert d.isVisible() is (stale != "none")


@pytest.mark.parametrize("late_change", [False, True])
def test_generation_ready_flag_waits_for_final_context_recheck(returning, monkeypatch, late_change):
    import qt_app.generation_workflow as module
    d = returning.make()
    service = SimpleNamespace(catalog_write_token=lambda: returning.data.catalog)
    d.generation_handoff = (object(), object(), "revision", service, "catalog")
    monkeypatch.setattr(module, "_host", lambda owner: SimpleNamespace())
    monkeypatch.setattr(module, "_setup_window", lambda host: SimpleNamespace())
    if late_change:
        d._request_copy_close = lambda cb: setattr(returning.data, "catalog", "new") or True
    observed = []
    d.accepted.connect(lambda: observed.append(d._generation_handoff_ready))
    d._continue_reviewed_generation()
    assert observed == ([] if late_change else [True])
    assert d._generation_handoff_ready is (not late_change)


def test_reject_invalidates_pending_return_without_erasing_registration_ack(returning):
    d = returning.make(); select(d)
    d._acknowledge_registration("id", ("id",))
    callbacks = []
    d._request_usage_close = lambda cb: callbacks.append(cb) or False
    d._return_selected_to_selector()
    d._request_usage_close = lambda cb: True
    d.reject()
    callbacks[0]()
    assert d.registration_applied and d.selected_for_selector_id == ""
    assert d._pending_model_return is None and not d.isVisible()


def test_retained_generation_dialog_reopens_for_a_second_explicit_return(returning, monkeypatch):
    import qt_app.generation_workflow as module
    d = returning.make()
    service = SimpleNamespace(catalog_write_token=lambda: returning.data.catalog)
    handoff = (object(), object(), "revision", service, "catalog")
    d.generation_handoff = handoff
    monkeypatch.setattr(module, "_host", lambda owner: SimpleNamespace())
    monkeypatch.setattr(module, "_setup_window", lambda host: SimpleNamespace())
    results = []
    d.accepted.connect(lambda: results.append(d._generation_handoff_ready))
    d._continue_reviewed_generation()
    d.accept()
    assert results == [True]
    d.show(); returning.app.processEvents()
    assert not d._generation_handoff_ready and d.generation_handoff is handoff
    d._continue_reviewed_generation()
    assert results == [True, True]


def test_read_refused_prepared_guidance_retries_without_new_preparation(returning, monkeypatch):
    d = returning.make(); d.select_plan = True
    result, opened, plan = guidance_dialog(returning, monkeypatch, d)
    returning.data.current = False
    d._guidance_ready(result, "", context=d._model_return_context())
    assert opened == [] and d.selected_guidance is None
    returning.data.current = True
    d._open_guidance()
    assert len(opened) == 1 and d.selected_guidance is plan


def test_selector_context_changed_inside_note_guard_cannot_publish(returning):
    d = returning.make(); select(d)
    d._confirm_note_close = lambda: d.family.setText("Anima") or True
    d._return_selected_to_selector()
    assert d.isVisible() and d.selected_for_selector_id == "" and "Return held" in d.status.text()


def test_training_catalog_changed_inside_parent_guard_cannot_publish(returning, monkeypatch):
    d = returning.make(); d.select_plan = True
    result, opened, _ = guidance_dialog(returning, monkeypatch, d)
    d._request_copy_close = lambda cb: setattr(returning.data, "catalog", "changed") or True
    d._guidance_ready(result, "", context=d._model_return_context())
    assert len(opened) == 1 and d.isVisible() and d.selected_guidance is None


def test_explicit_plan_retry_reprepares_stale_private_guidance_instead_of_looping(returning, monkeypatch):
    d = returning.make(); d.select_plan = True
    result, opened, _ = guidance_dialog(returning, monkeypatch, d, after_exec=lambda: setattr(returning.data, "current", False))
    d._guidance_ready(result, "", context=d._model_return_context())
    returning.data.current = True
    returning.data.catalog = "new catalog"
    calls = []
    d._run = lambda *args, **kwargs: calls.append(args[0])
    d._open_guidance()
    assert calls == ["Preparing model-aware guidance"] and len(opened) == 1
    assert d.selected_guidance is None


def test_base_return_retains_raw_verified_identity_when_eligibility_read_fails(returning):
    d = returning.make("base")
    returning.registry.snapshot = lambda: (_ for _ in ()).throw(ValueError("synthetic registry hold"))
    d._used("id", returning.inspection())
    assert d._reviewed_base_return[0] == "id" and d.selected_resource_id == ""
    assert "Verified result retained" in d.status.text()


def test_guidance_retains_reviewed_plan_when_post_review_registry_read_fails(returning, monkeypatch):
    d = returning.make(); d.select_plan = True
    def failed_read():
        returning.registry.snapshot = lambda: (_ for _ in ()).throw(ValueError("synthetic registry hold"))
    result, opened, plan = guidance_dialog(returning, monkeypatch, d, after_exec=failed_read)
    d._guidance_ready(result, "", context=d._model_return_context())
    assert len(opened) == 1 and d._reviewed_guidance_return[0]["selected_guidance"] is plan
    assert d.selected_guidance is None and "Reviewed guidance retained" in d.status.text()
