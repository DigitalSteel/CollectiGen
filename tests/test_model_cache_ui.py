"""Synthetic native cache UI journeys; no user models, profiles or engines."""
from __future__ import annotations

from dataclasses import replace
from copy import deepcopy
import os
from pathlib import Path
from threading import Event
import time
from types import SimpleNamespace

import pytest

from core.background_jobs import BackgroundJobManager
from core.model_cache import ModelCacheService
from core.model_resource_registry import ModelResourceError
from core.model_storage_policy import save_policy
from core.model_use_leases import cache_state
from tests.test_model_cache import make_cache

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Qualified Windows cache boundary")


def wait(app, predicate):
    deadline = time.monotonic() + 10
    while not predicate() and time.monotonic() < deadline:
        app.processEvents(); time.sleep(.005)
    app.processEvents(); assert predicate()


@pytest.fixture
def ui(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.model_cache_dialog import ModelCacheDialog
    app = QApplication.instance() or QApplication([])
    service, requirements = make_cache(tmp_path, count=2)
    jobs = BackgroundJobManager(); dialogs = []
    def open_dialog(**kwargs):
        dialog = ModelCacheDialog(service.registry, jobs,
            kwargs.pop("resource_ids", tuple(row.resource_id for row in requirements.resources)),
            service=kwargs.pop("service", service), **kwargs)
        dialogs.append(dialog); dialog.show(); app.processEvents()
        wait(app, lambda: dialog._task is None)
        return dialog
    yield SimpleNamespace(app=app, jobs=jobs, service=service, registry=service.registry,
        requirements=requirements, open=open_dialog)
    for dialog in dialogs: dialog.reject()
    jobs.shutdown(); app.processEvents()


def choose(ui, dialog):
    from PySide6.QtCore import Qt
    for resource in ui.requirements.resources:
        item, source, declaration, media = dialog._sources[resource.resource_id]
        item.setCheckState(0, Qt.Checked)
        source.setCurrentIndex(source.findData(str(resource.archive_path)))
        declaration.setCurrentIndex(1); media.setCurrentIndex(media.findData(resource.media_type))


def preview(ui, dialog):
    dialog.preview_button.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog._preview is not None, dialog.status.text()


def prepare(ui, dialog):
    choose(ui, dialog); preview(ui, dialog)
    dialog.apply_button.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog.outcomes, dialog.status.text()
    return dialog.outcomes[-1]


def review_pin(ui, dialog, pin):
    dialog.pins.setCurrentIndex(dialog.pins.findData(pin)); dialog.inspect_pin.click()
    wait(ui.app, lambda: dialog._task is None)
    assert dialog._pin_preview is not None, dialog.status.text()


def test_exact_choices_and_readonly_preview_are_required(ui):
    from PySide6.QtCore import Qt
    dialog = ui.open(); before = ui.registry.path.read_bytes()
    for item, source, declaration, media in dialog._sources.values():
        assert item.checkState(0) == Qt.Unchecked
        assert source.currentData() is declaration.currentData() is media.currentData() is None
        assert item.text(0).startswith("model-") and ".safetensors" in item.text(0)
        assert item.data(0, Qt.UserRole) in item.toolTip(0)
    assert not dialog.apply_button.isEnabled()
    dialog.check_files.click(); dialog.preview_button.click()
    assert "every checked model" in dialog.status.text()
    choose(ui, dialog); preview(ui, dialog)
    assert dialog._preview.qualification == "unknown"
    assert "Required new space" in dialog.review_summary.text()
    assert "complete adapter companions" in dialog.review_summary.text()
    assert ui.registry.path.read_bytes() == before
    assert all(resource.archive_path.exists() for resource in ui.requirements.resources)


def test_prepare_pin_release_cleanup_retains_archives_and_requires_each_review(ui):
    from PySide6.QtCore import Qt
    dialog = ui.open(); emitted = []; dialog.prepared.connect(emitted.append)
    outcome = prepare(ui, dialog)
    assert outcome.status == "complete" and outcome.qualification == "unknown"
    assert emitted == [outcome.operation_id] and dialog.prepared_operation_ids == (outcome.operation_id,)
    state = cache_state(ui.registry.snapshot()[0])
    assert dialog.review_summary.text().startswith("Fast copies prepared · 2 recorded copies")
    assert not dialog.apply_button.isVisible() and not dialog.result_recovery.isVisible()
    assert "Archive originals remain in place" in dialog.review_summary.text()
    assert outcome.operation_id not in dialog.review_summary.text()
    assert outcome.manual_pin_id not in dialog.review_summary.text()
    assert not dialog.preparation_details.isVisible()
    assert dialog.preparation_exact_toggle.isVisible()
    assert [dialog.rows.topLevelItem(index).text(0) for index in range(2)] == [
        resource.archive_path.name for resource in ui.requirements.resources]
    assert [dialog.rows.topLevelItem(index).data(0, Qt.UserRole) for index in range(2)] == [
        binding.resource_id for binding in outcome.bindings]
    dialog.preparation_exact_toggle.click()
    assert dialog.preparation_details.isVisible()
    exact = dialog.preparation_details.toPlainText()
    assert outcome.operation_id in exact and outcome.manual_pin_id in exact
    for binding in outcome.bindings:
        assert binding.resource_id in exact and str(binding.path) in exact
    dialog.preparation_exact_toggle.click()
    assert not dialog.preparation_details.isVisible()
    for combo, identity, marker in ((dialog.pins, outcome.manual_pin_id, "Active manual pin"),
                                  (dialog.operations, outcome.operation_id, "Completed")):
        index = combo.findData(identity)
        label = combo.itemText(index)
        assert "model-0.safetensors" in label and marker in label
        assert identity not in label and identity in combo.itemData(index, Qt.ToolTipRole)
        assert state["operations"][outcome.operation_id]["created_at"][:10] in label
    assert all(binding.path.exists() for binding in outcome.bindings)
    for index in range(dialog.entries.topLevelItemCount()): dialog.entries.topLevelItem(index).setCheckState(0, Qt.Checked)
    dialog.inspect_cleanup.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog._cleanup is None and not dialog.apply_cleanup.isEnabled()
    assert "pin" in dialog.status.text().casefold() or "use" in dialog.status.text().casefold()
    dialog.reload.click(); wait(ui.app, lambda: dialog._task is None)
    review_pin(ui, dialog, outcome.manual_pin_id)
    assert not dialog.release_pin.isEnabled()
    before = ui.registry.path.read_bytes(); dialog._release_pin()
    assert ui.registry.path.read_bytes() == before
    dialog.external_finished.setChecked(True); dialog.release_pin.click()
    wait(ui.app, lambda: dialog._task is None)
    assert all(binding.path.exists() for binding in outcome.bindings)
    assert not dialog.apply_cleanup.isEnabled()
    for index in range(dialog.entries.topLevelItemCount()): dialog.entries.topLevelItem(index).setCheckState(0, Qt.Checked)
    dialog.inspect_cleanup.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog._cleanup is not None and "Archive:" in dialog.cleanup_details.toPlainText()
    dialog.apply_cleanup.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog.outcomes[-1].status == "complete" and emitted == [outcome.operation_id]
    assert all(not binding.path.exists() for binding in outcome.bindings)
    assert all(resource.archive_path.exists() for resource in ui.requirements.resources)


def test_preparation_result_duplicate_names_and_missing_record_keep_exact_identity(ui):
    from PySide6.QtCore import Qt
    dialog = ui.open()
    outcome = prepare(ui, dialog)
    before = ui.registry.path.read_bytes()
    snapshot, token = ui.registry.snapshot()
    for binding in outcome.bindings:
        snapshot["resources"][binding.resource_id].setdefault("user", {})["display_name"] = "My model"
    dialog._applied((outcome, (snapshot, token), "prepare"))
    wait(ui.app, lambda: dialog._task is None)
    assert dialog.rows.topLevelItemCount() == 2
    assert all(dialog.rows.topLevelItem(index).text(0).splitlines()[0] == "My model" for index in range(2))
    assert len({dialog.rows.topLevelItem(index).text(0) for index in range(2)}) == 2
    for index, resource in enumerate(ui.requirements.resources):
        assert resource.archive_path.name in dialog.rows.topLevelItem(index).text(0)
    assert len({dialog.rows.topLevelItem(index).data(0, Qt.UserRole) for index in range(2)}) == 2
    assert all(binding.resource_id in dialog.preparation_details.toPlainText() for binding in outcome.bindings)
    snapshot["resources"].pop(outcome.bindings[0].resource_id)
    dialog._applied((outcome, (snapshot, token), "prepare"))
    wait(ui.app, lambda: dialog._task is None)
    assert dialog.rows.topLevelItem(0).text(0) == ui.requirements.resources[0].archive_path.name
    assert ui.registry.path.read_bytes() == before
    dialog.reload.click()
    wait(ui.app, lambda: dialog._task is None)
    assert not dialog.preparation_exact_toggle.isVisible()
    assert not dialog.preparation_details.isVisible() and not dialog.preparation_details.toPlainText()


def test_empty_selection_can_manage_pins_and_preserves_choices_on_reload(ui):
    first = ui.open(); outcome = prepare(ui, first)
    first.reload.click(); wait(ui.app, lambda: first._task is None)
    for resource in ui.requirements.resources:
        _, source, declaration, media = first._sources[resource.resource_id]
        assert source.currentData() == str(resource.archive_path)
        assert tuple(declaration.currentData()) == (resource.role, resource.family)
        assert media.currentData() == "Images"
        assert source.count() == 2  # Fast copies cannot be chosen as archive sources.
    manager = ui.open(resource_ids=())
    assert not manager._sources and manager.entries.topLevelItemCount() == 2
    review_pin(ui, manager, outcome.manual_pin_id)
    assert manager._pin_preview.pin_id == outcome.manual_pin_id


def test_source_edit_and_setup_invalidate_previews(ui):
    calls = []
    dialog = ui.open(setup_folders=lambda: calls.append(True))
    choose(ui, dialog); preview(ui, dialog)
    _, _, _, media = next(iter(dialog._sources.values())); media.setCurrentIndex(0)
    assert dialog._preview is None and not dialog.apply_button.isEnabled()
    choose(ui, dialog); preview(ui, dialog)
    dialog.setup.click(); wait(ui.app, lambda: dialog._task is None)
    assert calls == [True] and dialog._preview is None and dialog._token is not None


def test_changed_protected_guard_holds_preparation(ui):
    roots = []
    dialog = ui.open(service_factory=lambda snapshot: ModelCacheService(ui.registry, protected_roots=tuple(roots)))
    choose(ui, dialog); preview(ui, dialog)
    before = ui.registry.path.read_bytes(); roots.append(str(ui.requirements.resources[0].archive_path.parent))
    dialog.apply_button.click()
    assert dialog._preview is None and "boundaries changed" in dialog.status.text()
    assert ui.registry.path.read_bytes() == before


def test_changed_registry_holds_reviewed_copy(ui):
    dialog = ui.open(); choose(ui, dialog); preview(ui, dialog)
    value, token = ui.registry.snapshot(); value["future"] = "changed"; ui.registry._save(value, token)
    before = ui.registry.path.read_bytes()
    dialog.apply_button.click(); wait(ui.app, lambda: dialog._task is None)
    assert not dialog.outcomes and dialog._preview is None
    assert ui.registry.path.read_bytes() == before and not dialog.apply_button.isEnabled()


def test_unowned_destination_is_held_without_overwrite(ui):
    dialog = ui.open(); choose(ui, dialog); preview(ui, dialog)
    target = dialog._preview.rows[0].destination
    target.parent.mkdir(parents=True); target.write_bytes(b"Unowned collision")
    dialog.preview_button.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog._preview.rows[0].status == "held" and not dialog.apply_button.isEnabled()
    assert target.read_bytes() == b"Unowned collision"


def test_forged_companion_qualification_is_rejected(ui):
    dialog = ui.open()
    dialog.preview_requirements(replace(ui.requirements, qualification="adapter_qualified",
        adapter_id="untrusted", adapter_version="1", request_fingerprint="request"))
    wait(ui.app, lambda: dialog._task is None)
    assert dialog._preview is None and "qualified adapter" in dialog.status.text()


def test_trusted_adapter_requirements_keep_core_qualification(ui):
    service = ModelCacheService(ui.registry, requirement_resolver=lambda *args: ui.requirements.resources)
    dialog = ui.open(service=service)
    dialog.preview_requirements(replace(ui.requirements, qualification="adapter_qualified",
        adapter_id="synthetic", adapter_version="1", request_fingerprint="request"))
    wait(ui.app, lambda: dialog._task is None)
    assert dialog._preview.qualification == "adapter_qualified" and dialog.apply_button.isEnabled()


def test_partial_copy_keeps_manual_pin_and_exposes_exact_recovery(ui, monkeypatch):
    original = ui.service._save; failed = []
    def fail_once(value, token):
        state = cache_state(value)
        if not failed and any(member.get("phase") == "available" for operation in state["operations"].values() for member in operation.get("members", [])):
            failed.append(True); raise OSError("Synthetic interruption after publication")
        return original(value, token)
    monkeypatch.setattr(ui.service, "_save", fail_once)
    dialog = ui.open(); outcome = prepare(ui, dialog)
    assert outcome.status == "recovery_required" and not dialog.prepared_operation_ids
    assert dialog.review_summary.text().startswith("Preparation needs attention")
    assert dialog.result_recovery.isVisible() and dialog.result_recovery.isEnabled()
    assert not dialog.apply_button.isVisible()
    assert dialog.preparation_exact_toggle.isVisible()
    state = cache_state(ui.registry.snapshot()[0])
    assert state["leases"][outcome.manual_pin_id]["state"] == "active"
    reopened = ui.open(resource_ids=(), initial_recovery=True)
    assert reopened.tabs.currentIndex() == 4
    assert reopened.operations.currentData() == outcome.operation_id
    assert "recorded operation" in reopened.recovery_summary.text()
    assert not reopened.recovery_details.isVisible()
    reopened.inspect_recovery.click(); wait(ui.app, lambda: reopened._task is None)
    assert reopened._recovery is not None
    assert "recorded complete" in reopened.recovery_summary.text()
    reopened.recovery_exact_toggle.click()
    assert reopened.recovery_details.isVisible()
    for resource in ui.requirements.resources: assert str(resource.archive_path) in reopened.recovery_details.toPlainText()
    reopened.recover_button.click(); wait(ui.app, lambda: reopened._task is None)
    assert reopened.outcomes[-1].status == "complete"
    assert reopened.prepared_operation_ids == (outcome.operation_id,)


def test_management_entry_starts_on_cleanup_without_interrupted_work(ui):
    dialog = ui.open(resource_ids=(), initial_recovery=True)
    assert dialog.close_button.text() == "Back to Models"
    assert dialog.tabs.currentIndex() == 3
    assert "No interrupted Fast-copy operation" in dialog.recovery_summary.text()
    assert not dialog.operations.currentData()
    assert not dialog.recover_button.isEnabled()


def _interrupted_with_other_record(ui):
    def interrupt(_operation_id):
        raise OSError("Synthetic interruption after exact operation binding")
    outcome = ui.service.apply_prepare(ui.service.preview_prepare(ui.requirements,
        expected_registry=ui.registry.snapshot()[1]),
        confirmed=True, operation_started=interrupt)
    assert outcome.status == "recovery_required"
    value, token = ui.registry.snapshot()
    operations = cache_state(value)["operations"]
    other = "0" * 32 if outcome.operation_id != "0" * 32 else "1" * 32
    # A second retained record tests admission/selection, not its recoverability.
    operations[other] = deepcopy(operations[outcome.operation_id])
    ui.registry._save(value, token)
    return outcome.operation_id, other


def test_exact_recovery_entry_selects_only_requested_operation_without_preview(ui, monkeypatch):
    target, other = _interrupted_with_other_record(ui)
    original = ui.service.preview_recovery; reviewed = []
    def preview_exact(operation, **kwargs):
        reviewed.append(operation)
        return original(operation, **kwargs)
    monkeypatch.setattr(ui.service, "preview_recovery", preview_exact)
    before = ui.registry.path.read_bytes()
    dialog = ui.open(resource_ids=(), initial_operation_id=target,
                     initial_requirements=ui.requirements)
    assert dialog.close_button.text() == "Back to Saved Import"
    assert dialog.tabs.currentIndex() == 4
    assert [dialog.tabs.isTabVisible(index) for index in range(dialog.tabs.count())] == [False, False, False, False, True]
    assert not dialog.setup.isVisible() and not dialog.stop.isVisible()
    assert dialog.operations.currentData() == target
    assert dialog.operations.findData(other) > 0 and not dialog.operations.isEnabled()
    assert dialog._preview is dialog._recovery is None and reviewed == []
    assert dialog.inspect_recovery.isEnabled() and not dialog.recover_button.isEnabled()
    dialog.reload.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog.operations.currentData() == target and reviewed == []
    assert ui.registry.path.read_bytes() == before
    dialog.inspect_recovery.click(); wait(ui.app, lambda: dialog._task is None)
    assert reviewed == [target] and dialog._recovery.operation_id == target
    assert ui.registry.path.read_bytes() == before and dialog.recover_button.isEnabled()
    dialog.recover_button.click(); wait(ui.app, lambda: dialog._task is None)
    state = cache_state(ui.registry.snapshot()[0])
    assert state["operations"][target]["phase"] == "complete"
    assert state["operations"][other]["phase"] == "prepared"
    assert dialog.outcomes[-1].operation_id == target
    assert not dialog.inspect_recovery.isEnabled() and not dialog.recover_button.isEnabled()
    assert all(row.archive_path.exists() for row in ui.requirements.resources)


@pytest.mark.parametrize("requested", ["f" * 32, "", "../operation", 42, ["invalid"]])
def test_exact_recovery_missing_or_malformed_id_holds_without_fallback(ui, monkeypatch, requested):
    target, other = _interrupted_with_other_record(ui)
    monkeypatch.setattr(ui.service, "preview_recovery",
        lambda *args, **kwargs: pytest.fail("Exact entry must not automatically preview"))
    before = ui.registry.path.read_bytes()
    dialog = ui.open(resource_ids=(), initial_recovery=True, initial_operation_id=requested)
    assert dialog.tabs.currentIndex() == 4 and not dialog.operations.currentData()
    assert "Recovery held" in dialog.recovery_summary.text()
    assert not dialog.operations.isEnabled()
    assert not dialog.inspect_recovery.isEnabled() and not dialog.recover_button.isEnabled()
    dialog.reload.click(); wait(ui.app, lambda: dialog._task is None)
    assert not dialog.operations.currentData() and dialog._recovery is None
    assert ui.registry.path.read_bytes() == before


@pytest.mark.parametrize("phase,kind", [("complete", "prepare"), ("future", "prepare"), ("prepared", "future"), ("prepared", "cleanup")])
def test_exact_recovery_completed_or_unsupported_record_holds(ui, phase, kind):
    target, other = _interrupted_with_other_record(ui)
    value, token = ui.registry.snapshot()
    cache_state(value)["operations"][target].update(phase=phase, kind=kind)
    ui.registry._save(value, token); before = ui.registry.path.read_bytes()
    dialog = ui.open(resource_ids=(), initial_operation_id=target)
    assert dialog.tabs.currentIndex() == 4 and not dialog.operations.currentData()
    assert "Recovery held" in dialog.recovery_summary.text()
    assert not dialog.inspect_recovery.isEnabled() and not dialog.recover_button.isEnabled()
    assert ui.registry.path.read_bytes() == before


def test_exact_recovery_rejects_mismatched_preview_and_selection(ui, monkeypatch):
    target, other = _interrupted_with_other_record(ui)
    original = ui.service.preview_recovery
    monkeypatch.setattr(ui.service, "preview_recovery",
        lambda operation, **kwargs: replace(original(operation, **kwargs), operation_id=other))
    before = ui.registry.path.read_bytes()
    dialog = ui.open(resource_ids=(), initial_operation_id=target)
    dialog.inspect_recovery.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog._recovery is None and "different operation" in dialog.recovery_summary.text()
    assert not dialog.recover_button.isEnabled()
    dialog.reload.click(); wait(ui.app, lambda: dialog._task is None)
    dialog.operations.setCurrentIndex(dialog.operations.findData(other))
    assert not dialog.inspect_recovery.isEnabled()
    dialog._preview_recovery(); dialog._recover()
    assert dialog._recovery is None and ui.registry.path.read_bytes() == before


def test_ordinary_recovery_entry_keeps_choice_when_multiple_operations_pending(ui):
    _interrupted_with_other_record(ui)
    dialog = ui.open(resource_ids=(), initial_recovery=True)
    assert dialog.tabs.currentIndex() == 4 and dialog.operations.isEnabled()
    assert not dialog.operations.currentData() and dialog._recovery is None


def test_recovery_operation_pages_read_only_bounded_receipts_off_thread(ui,monkeypatch):
    from threading import get_ident
    first=ui.service.apply_prepare(ui.service.preview_prepare(ui.requirements,
        expected_registry=ui.registry.snapshot()[1]),confirmed=True)
    value,token=ui.registry.snapshot()
    operations=cache_state(value)["operations"]
    # Synthetic history rows test navigation only; their missing receipts must
    # remain individually unavailable, never borrowing the real row's names.
    for index in range(26):operations[f"{index:032x}"]=deepcopy(operations[first.operation_id])
    ui.registry._save(value,token)
    calls=[];reader=ui.service.recovery_summaries
    def tracked(ids,**kwargs):
        calls.append((tuple(ids),get_ident()))
        return reader(ids,**kwargs)
    monkeypatch.setattr(ui.service,"recovery_summaries",tracked)
    dialog=ui.open(resource_ids=(),initial_recovery=True)
    assert dialog.operations.count()==26 and "of 27" in dialog.operation_page.text()
    assert len(calls)==1 and len(calls[0][0])==25 and calls[0][1]!=get_ident()
    before=ui.registry.path.read_bytes()
    dialog.next_operations.click();wait(ui.app,lambda:dialog._task is None)
    assert dialog.operations.count()==3 and len(calls[-1][0])==2
    assert not dialog.next_operations.isEnabled() and dialog.previous_operations.isEnabled()
    dialog.previous_operations.click();wait(ui.app,lambda:dialog._task is None)
    assert dialog.operations.count()==26 and all(len(ids)<=25 for ids,_thread in calls)
    assert ui.registry.path.read_bytes()==before and dialog._recovery is None
    # Component evidence for a result-owned operation outside the current
    # page: exact review must navigate to its page, not request endless reloads.
    if dialog.operations.findData(first.operation_id)>=0:
        dialog.next_operations.click();wait(ui.app,lambda:dialog._task is None)
    assert dialog.operations.findData(first.operation_id)<0
    target_offset=(dialog._operation_keys.index(first.operation_id)//25)*25
    dialog.outcomes=[first]
    dialog._result_recovery();wait(ui.app,lambda:dialog._task is None)
    assert dialog.operations.currentData()==first.operation_id
    assert dialog._operation_offset==target_offset and dialog._recovery.operation_id==first.operation_id
    assert "Reading recorded" not in dialog.operations.currentText()
    assert ui.registry.path.read_bytes()==before


def test_recovery_keeps_original_destination_after_storage_change(ui, tmp_path, monkeypatch):
    original = ui.service._save; failed = []
    def interrupt(value, token):
        if not failed and any(op.get("phase") == "prepared" for op in cache_state(value)["operations"].values()):
            failed.append(True)
            original(value, token)
            raise OSError("Synthetic saved journal interruption")
        return original(value, token)
    monkeypatch.setattr(ui.service, "_save", interrupt)
    dialog = ui.open(); outcome = prepare(ui, dialog)
    assert outcome.status == "recovery_required"
    save_policy(ui.registry, {"mode": "tiered", "fast_root": str(tmp_path / "new-fast"),
        "cache_limit_bytes": 1024**3, "minimum_free_bytes": 0}, expected_registry=ui.registry.snapshot()[1])
    reopened = ui.open(resource_ids=())
    reopened.operations.setCurrentIndex(reopened.operations.findData(outcome.operation_id))
    reopened.inspect_recovery.click(); wait(ui.app, lambda: reopened._task is None)
    assert "Storage preferences changed" in reopened.recovery_details.toPlainText()
    assert all("new-fast" not in fast for _, _, fast in reopened._recovery.paths)
    reopened.recover_button.click(); wait(ui.app, lambda: reopened._task is None)
    assert reopened.outcomes[-1].status == "complete"


def test_stale_pin_review_and_changing_pin_clear_confirmation(ui):
    dialog = ui.open(); outcome = prepare(ui, dialog)
    review_pin(ui, dialog, outcome.manual_pin_id)
    dialog.external_finished.setChecked(True)
    dialog.pins.setCurrentIndex(0)
    assert not dialog.external_finished.isChecked() and not dialog.release_pin.isEnabled()
    review_pin(ui, dialog, outcome.manual_pin_id); dialog.external_finished.setChecked(True)
    value, token = ui.registry.snapshot(); value["future"] = "new"; ui.registry._save(value, token)
    dialog.release_pin.click(); wait(ui.app, lambda: dialog._task is None)
    assert cache_state(ui.registry.snapshot()[0])["leases"][outcome.manual_pin_id]["state"] == "active"
    assert not dialog.release_pin.isEnabled()


def test_safe_close_waits_for_worker_and_parent_continuation(ui, monkeypatch):
    started, release = Event(), Event()
    original = ui.service.preview_prepare
    def blocked(*args, **kwargs):
        started.set(); release.wait(5); return original(*args, **kwargs)
    monkeypatch.setattr(ui.service, "preview_prepare", blocked)
    dialog = ui.open(); choose(ui, dialog); dialog.preview_button.click()
    wait(ui.app, started.is_set)
    callbacks = []
    assert not dialog.request_parent_close(lambda: callbacks.append(True))
    assert dialog.isVisible() and dialog._task is not None
    release.set(); wait(ui.app, lambda: dialog._task is None)
    assert callbacks == [True] and not dialog.isVisible()


def test_start_refusal_keeps_retryable_readonly_state(ui, monkeypatch):
    from qt_app.workers import CoordinatedCallTask
    dialog = ui.open(); choose(ui, dialog)
    monkeypatch.setattr(CoordinatedCallTask, "start", lambda self: (_ for _ in ()).throw(RuntimeError("Synthetic refusal")))
    before = ui.registry.path.read_bytes(); dialog.preview_button.click()
    assert dialog._task is None and "Could not start" in dialog.status.text()
    assert ui.registry.path.read_bytes() == before and dialog.reload.isEnabled()


def test_constructor_bounds_without_enumerating_extra_resources(ui):
    from qt_app.model_cache_dialog import ModelCacheDialog, _created_label, _entry_label, _record_label
    with pytest.raises(ModelResourceError): ModelCacheDialog(ui.registry, ui.jobs, (str(i) for i in range(65)))
    with pytest.raises(ModelResourceError): ModelCacheDialog(ui.registry, ui.jobs, ("same", "same"))
    assert _record_label({"locations": []}) == "Model filename unknown"
    assert len(_record_label({"user": {"display_name": "Long" * 2000}})) <= 120
    assert _created_label("not a timestamp") == "Creation time unknown"
    assert "not yet recorded" in _entry_label({"entries": {}}, ())


def test_cleanup_choice_changes_and_new_pin_hold_old_review(ui):
    from PySide6.QtCore import Qt
    dialog = ui.open(); outcome = prepare(ui, dialog)
    review_pin(ui, dialog, outcome.manual_pin_id); dialog.external_finished.setChecked(True)
    dialog.release_pin.click(); wait(ui.app, lambda: dialog._task is None)
    item = dialog.entries.topLevelItem(0); item.setCheckState(0, Qt.Checked)
    dialog.inspect_cleanup.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog._cleanup is not None
    item.setCheckState(0, Qt.Unchecked)
    assert dialog._cleanup is None and not dialog.apply_cleanup.isEnabled()
    item.setCheckState(0, Qt.Checked); dialog.inspect_cleanup.click(); wait(ui.app, lambda: dialog._task is None)
    external = ui.service.preview_prepare(ui.requirements, expected_registry=ui.registry.snapshot()[1])
    ui.service.apply_prepare(external, confirmed=True)
    before = ui.registry.path.read_bytes(); dialog.apply_cleanup.click()
    wait(ui.app, lambda: dialog._task is None)
    assert ui.registry.path.read_bytes() == before
    assert all(binding.path.exists() for binding in outcome.bindings)


def test_future_cache_metadata_holds_without_rendering_mutation_choices(ui):
    value, token = ui.registry.snapshot(); value["model_cache"] = {"schema_version": 99}
    ui.registry._save(value, token); before = ui.registry.path.read_bytes()
    dialog = ui.open(resource_ids=())
    assert dialog._token is None and "newer version" in dialog.status.text()
    assert not dialog.apply_button.isEnabled() and not dialog.apply_cleanup.isEnabled()
    assert ui.registry.path.read_bytes() == before
