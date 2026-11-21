"""Synthetic connected requirements, registration and preparation workflows."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.background_jobs import BackgroundJobManager
from core.model_companion_readiness import CompanionReadinessRequest
from core.model_resource_registry import inspect_model_resource, ModelResourceError
from core.model_storage_policy import save_policy
from tests.test_model_companion_readiness import rig, model
from tests.test_model_companion_readiness_ui import wait, row_item


@pytest.fixture
def ui(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QDialog
    app = QApplication.instance() or QApplication([])
    registry, request, service = rig(tmp_path, monkeypatch)
    jobs = BackgroundJobManager(); owner = QDialog(); owner.show(); dialogs = []
    def open_review(**kwargs):
        from qt_app.model_companion_workflow import open_companion_review
        dialog = open_companion_review(owner, registry, jobs, request.main_resource_id, **kwargs)
        dialogs.append(dialog); app.processEvents(); wait(app, lambda: dialog._task is None)
        return dialog
    yield SimpleNamespace(app=app, registry=registry, request=request, service=service,
        jobs=jobs, owner=owner, open=open_review, dialogs=dialogs, root=tmp_path)
    for dialog in reversed(dialogs):
        dialog._allow_note_close = True; dialog.reject()
    jobs.shutdown(); app.processEvents(); owner.close()


def acquisition(ui, *, slot="vae"):
    review = ui.open(initial_request=replace(ui.request, choices=()))
    review.rows.setCurrentItem(row_item(review, slot))
    review.acquire.click(); ui.app.processEvents()
    child = review._external_child
    assert child is not None
    wait(ui.app, lambda: child._task is None and hasattr(child, "_settings_snapshot"))
    return review, child


def test_acquisition_prefills_exact_query_but_keeps_network_off_and_cancel_retains_slot(ui):
    before = ui.registry.path.read_bytes()
    review, child = acquisition(ui)
    assert child.query_kind.currentData() == "sha256"
    assert child.query.text() == ui.request.choices[2].resource_id.removeprefix("sha256:")
    assert not child.network_consent.isChecked()
    assert child.tabs.currentIndex() == 2
    assert "vae" in child.provider_model_scope.text()
    assert not child.return_companion_button.isEnabled()
    child.reject(); wait(ui.app, lambda: review._task is None and review._external_child is None)
    assert review._selected_slot == "vae" and not review.request.choices
    assert ui.registry.path.read_bytes() == before


def test_registered_exact_acquisition_returns_only_deliberately_and_clears_verification(ui):
    review, child = acquisition(ui)
    choice = ui.request.choices[2]
    child._acquired(inspect_model_resource(Path(choice.path)))
    child._update_actions(); child.use_button.click()
    wait(ui.app, lambda: child._task is None)
    assert child.selected_companion_choice.resource_id == choice.resource_id, child.status.text()
    assert child.return_companion_button.isEnabled() and review._external_child is child
    assert not review.request.choices
    child.return_companion_button.click()
    wait(ui.app, lambda: review._task is None and review._external_child is None)
    assert review.request.choices == (choice,)
    assert not review.report.review_id and not review.report.can_prepare
    assert review._selected_slot == "vae"


@pytest.mark.parametrize("mismatch", ["identity", "role", "family", "fast_path"])
def test_acquisition_guard_rejects_mismatch_before_registration(ui, mismatch):
    review, child = acquisition(ui); choice = ui.request.choices[2]
    if mismatch == "fast_path":
        save_policy(ui.registry, {"mode": "tiered", "fast_root": str(ui.root / "fast"),
            "cache_limit_bytes": 1024**3, "minimum_free_bytes": 0}, expected_registry=ui.registry.snapshot()[1])
    before = ui.registry.path.read_bytes()
    with pytest.raises(ModelResourceError):
        child._companion_guard("sha256:" + "f" * 64 if mismatch == "identity" else choice.resource_id,
            role="lora" if mismatch == "role" else choice.role,
            family="SDXL" if mismatch == "family" else choice.family,
            path=ui.root / "fast" / "new.safetensors" if mismatch == "fast_path" else choice.path)
    assert ui.registry.path.read_bytes() == before


def test_preparation_handoff_previews_exact_set_without_copy_then_applies_and_returns(ui):
    value, token = ui.registry.snapshot(); value["workspace"] = {"default_destination": str(ui.root / "archive")}
    ui.registry._save(value, token)
    save_policy(ui.registry, {"mode": "tiered", "fast_root": str(ui.root / "fast"),
        "cache_limit_bytes": 1024**3, "minimum_free_bytes": 0}, expected_registry=ui.registry.snapshot()[1])
    review = ui.open(initial_request=ui.request)
    review.recheck.click(); wait(ui.app, lambda: review._task is None)
    assert review.report.can_prepare, review.status.text()
    before = ui.registry.path.read_bytes()
    review.prepare.click(); ui.app.processEvents()
    wait(ui.app, lambda: review._task is None and review._external_child is not None)
    child = review._external_child
    wait(ui.app, lambda: child._task is None and child._token is not None)
    assert child._preview is not None, child.status.text()
    assert child._preview.qualification == "adapter_qualified"
    assert len(child._preview.rows) == 3 and not (ui.root / "fast").exists()
    assert ui.registry.path.read_bytes() == before
    child.apply_button.click(); wait(ui.app, lambda: child._task is None)
    assert child.outcomes[-1].status == "complete", child.status.text()
    assert all(Path(choice.path).is_file() for choice in ui.request.choices)
    child.reject(); wait(ui.app, lambda: review._task is None and review._external_child is None)
    assert review.request.choices == ui.request.choices
    assert not review.report.can_prepare and not review.report.ready_to_run


def test_models_command_preserves_selection_search_and_pending_notes(ui):
    from PySide6.QtCore import Qt
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    dialog = ModelWorkspaceDialog(ui.registry, ui.jobs); ui.dialogs.append(dialog); dialog.show()
    ui.app.processEvents(); wait(ui.app, lambda: dialog._task is None)
    identity = ui.request.main_resource_id
    dialog.search.setText(identity); dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    dialog.notes.setPlainText("Pending synthetic note")
    dialog._open_required_resources(); review = dialog._companion_dialog
    ui.app.processEvents(); wait(ui.app, lambda: review._task is None)
    assert review.main_resource_id == identity and not review.report.ready_to_run
    review.reject(); wait(ui.app, lambda: dialog._task is None)
    assert dialog.search.text() == identity
    assert dialog.models.currentItem().data(0, Qt.UserRole) == identity
    assert dialog.notes.toPlainText() == "Pending synthetic note"


def test_parent_close_waits_for_nested_acquisition_worker(ui, monkeypatch):
    from threading import Event
    review, child = acquisition(ui)
    started, release = Event(), Event()
    child._run("Synthetic bounded work", lambda job: (started.set(), release.wait(5)), lambda _: None)
    wait(ui.app, started.is_set)
    closed = []
    assert review.request_parent_close(lambda: closed.append(True)) is False
    assert review.isVisible() and child._closing
    release.set(); wait(ui.app, lambda: bool(closed))
    assert closed == [True] and not review.isVisible() and not child.isVisible()


def test_new_acquisition_invalidates_old_returned_choice(ui):
    review, child = acquisition(ui)
    child._companion_handoff = replace(child._companion_handoff, expected_resource_ids=(), authority="unknown")
    first = inspect_model_resource(Path(ui.request.choices[2].path))
    child._acquired(first); child.use_button.click(); wait(ui.app, lambda: child._task is None)
    assert child.return_companion_button.isEnabled()
    second = model(ui.root / "new-vae.safetensors", payload=11)
    child._acquired(second)
    assert child.selected_companion_choice is None and not child.return_companion_button.isEnabled()
    child.use_button.click(); wait(ui.app, lambda: child._task is None)
    assert child.selected_companion_choice.resource_id == second.resource_id


def test_recovery_expands_guards_before_any_staged_byte_read(ui, monkeypatch):
    review, child = acquisition(ui)
    from core import model_workspace
    from qt_app import model_companion_workflow
    from PySide6.QtWidgets import QFileDialog
    protected, managed, fast = (ui.root / name for name in ("private-images", "managed-models", "fast"))
    save_policy(ui.registry, {"mode": "tiered", "fast_root": str(fast),
        "cache_limit_bytes": 1024**3, "minimum_free_bytes": 0}, expected_registry=ui.registry.snapshot()[1])
    monkeypatch.setattr(model_companion_workflow, "resource_boundaries", lambda *args: ((str(protected),), (str(managed),)))
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *args: str(protected / "attempt"))
    observed = []
    def preview(attempt, *, protected_roots, **kwargs):
        observed.extend(protected_roots)
        model_workspace._path(attempt, protected_roots)
        pytest.fail("Protected staged data must not be inspected")
    monkeypatch.setattr(model_workspace, "preview_acquisition_recovery", preview)
    child._recover_download(); wait(ui.app, lambda: child._task is None)
    assert {str(protected), str(managed), str(fast)} <= set(observed)
    assert "protected" in child.status.text()


def test_selector_entry_keeps_pending_model_choice(ui):
    from qt_app.model_selector_dialog import ModelSelectorDialog
    dialog = ModelSelectorDialog(ui.registry, ui.jobs, "Anima", role="unet")
    ui.dialogs.append(dialog); dialog.show(); wait(ui.app, lambda: dialog._task is None)
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    dialog._open_required_resources(); review = dialog._companion_dialog
    ui.app.processEvents(); wait(ui.app, lambda: review._task is None)
    assert review.main_resource_id == ui.request.main_resource_id
    assert not dialog.selected_resource_id
    review.reject(); wait(ui.app, lambda: dialog._task is None)
    assert not dialog.selected_resource_id


def test_guidance_entry_retains_workflow_and_target_without_applying_choices(ui):
    from core.model_workflow_guidance import ModelWorkflowGuidanceService
    from tests.test_model_workflow_guidance_ui import machine
    from qt_app.model_workflow_guidance_dialog import ModelWorkflowGuidanceDialog
    dialog = ModelWorkflowGuidanceDialog(ModelWorkflowGuidanceService(), machine(),
        registry=ui.registry, jobs=ui.jobs)
    ui.dialogs.append(dialog); dialog.show()
    assert dialog.companion_tree.topLevelItem(0).text(4) == "Unknown"
    dialog.base_model_id.setText(ui.request.main_resource_id)
    dialog._open_required_resources(); review = dialog._companion_dialog
    ui.app.processEvents(); wait(ui.app, lambda: review._task is None)
    assert review.request.workflow_kind == dialog.workflow.currentData()
    assert review.request.target_id == dialog.target.currentData()
    assert not review.request.choices and not dialog.resource_bindings
    review.reject(); assert not dialog.resource_bindings


def test_guidance_review_explicit_return_keeps_choices_pending_and_rejects_stale_registry(ui, monkeypatch):
    from core.model_workflow_guidance import ModelWorkflowGuidanceService
    from tests.test_model_workflow_guidance_ui import machine
    from qt_app.model_workflow_guidance_dialog import ModelWorkflowGuidanceDialog

    dialog = ModelWorkflowGuidanceDialog(ModelWorkflowGuidanceService(), machine(),
        registry=ui.registry, jobs=ui.jobs, registry_snapshot=ui.registry.snapshot()[0],
        workflow_kind="training", allow_workflow_switch=False)
    ui.dialogs.append(dialog); dialog.show()
    dialog.target.setCurrentIndex(dialog.target.findData("circlestone-labs/anima-base-v1.0"))
    dialog.goal.setText("Train a synthetic character")
    dialog.base_model_id.setText(ui.request.main_resource_id)
    dialog._open_required_resources(); review = dialog._companion_dialog
    ui.app.processEvents(); wait(ui.app, lambda: review._task is None)
    assert review.close_button.text() == "Back Without Changes"
    assert not review.return_to_guidance_button.isEnabled()
    choice = ui.request.choices[1]
    review.rows.setCurrentItem(row_item(review, choice.slot))
    assert review.refresh_after_child(choice)
    wait(ui.app, lambda: review._task is None)
    assert review.return_to_guidance_button.isEnabled()
    current_report = review.report
    review.report = replace(current_report, rows=tuple(replace(row, verification="failed")
        if row.slot == choice.slot else row for row in current_report.rows))
    review._update_actions()
    assert not review.return_to_guidance_button.isEnabled()
    review.report = current_report; review._update_actions()
    original = ui.registry.snapshot
    monkeypatch.setattr(ui.registry, "snapshot", lambda: (original()[0], "changed-revision"))
    review.return_to_guidance_button.click(); ui.app.processEvents()
    assert not dialog.resource_bindings and review.isVisible()
    assert "registry changed" in review.status.text()
    monkeypatch.setattr(ui.registry, "snapshot", original)
    review.return_to_guidance_button.click(); ui.app.processEvents()
    assert dialog.resource_bindings == {choice.slot: choice.resource_id}
    assert choice.resource_id not in dialog.verified_resource_ids
    assert dialog.plan is None
    assert "fresh preview" in dialog.explanation.text()
    assert not review.isVisible()
