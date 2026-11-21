"""Synthetic supported-1080p captures for C6/C7, with shared layout checks."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def confirm_checked_files(dialog):
    from PySide6.QtCore import QTimer
    QTimer.singleShot(0, lambda: dialog._selection_review_dialog.confirm_button.click())
    dialog.apply_index_button.click()


def capture_start_views(app, visual, output, jobs, registry):
    from core.model_resource_registry import inspect_model_resource
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    from qt_app.theme import apply_theme
    from tests.test_model_workspace import model_bytes
    paths = []
    for index in range(2):
        path = output / "synthetic-start" / f"model-{index}.safetensors"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(model_bytes()[:-4] + index.to_bytes(4, "little"))
        paths.append(path)
        registry.register(inspect_model_resource(path), role="lora", family="SDXL",
            expected_registry=registry.snapshot()[1])
    dialog = ModelWorkspaceDialog(registry, jobs)
    dialog.show()
    deadline = time.monotonic() + 15
    while (dialog._task is not None or not dialog._registry_loaded) and time.monotonic() < deadline:
        app.processEvents(); time.sleep(.005)
    if not dialog._registry_loaded: raise RuntimeError("Populated Models did not load")
    views = []
    try:
        assert dialog.dialog_commands.bar._group == "Start"
        views.append(visual.capture(app, dialog, "models_start_default_window", 1050, 850))
        views.append(visual.capture(app, dialog, "models_start_populated", 1760, 960))
        apply_theme(app, "dark")
        views.append(visual.capture(app, dialog, "models_start_populated_dark", 1760, 960))
        apply_theme(app, "light")
        dialog.start_add_button.click()
        views.append(visual.capture(app, dialog, "models_start_add_choices", 1760, 960))
        dialog.start_browse_button.click()
        views.append(visual.capture(app, dialog, "models_start_expert_browse", 1760, 960))
    finally:
        dialog._allow_note_close = True; dialog.reject()
    return views


def capture_lineage_views(app, visual, output, jobs, registry):
    """Read-only UI journeys over isolated synthetic registry claims."""
    from PySide6.QtCore import Qt
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    from qt_app.theme import apply_theme
    identities = ["sha256:" + f"{index:064x}" for index in range(64)]
    parent, child, missing = identities[0], identities[1], "sha256:" + "f" * 64
    records = {identity: {"identity": {"resource_id": identity},
        "locations": [{"path": str(output / "synthetic-models" / f"example-{index:02d}.safetensors")}],
        "declarations": [{"role": "checkpoint" if index == 0 else "lora", "family": "SDXL"}],
        "lineage": [] if index == 0 else [{"operation": "fine_tune", "tool": "Synthetic trainer",
            "tool_version": "1.2", "authority": "user_attributed", "parent_ids": [parent]}],
        "user": {"display_name": "Example base" if index == 0 else f"Example derivative {index:02d}"}}
        for index, identity in enumerate(identities)}
    records[child]["lineage"].extend([
        {"schema_version": 1, "operation": "training", "parent_ids": [missing],
         "authority": "collectigen_verified", "execution_receipt": identities[3],
         "trainer_id": "Recorded example", "trainer_version": "2", "quality": "unmeasured"},
        {"schema_version": 9, "operation": "future_operation", "parent_ids": [child]}])
    records[child]["references"] = [{"kind": "dataset", "identity": identities[4]},
        {"kind": "benchmark", "identity": identities[5]}, {"kind": "future_type", "identity": "unknown"}]
    records[child]["future"] = {"unknown_field": "Retained exactly; inspection does not rewrite this record."}
    registry._save({"schema_version": 1, "resources": records}, registry.snapshot()[1])
    def wait(predicate):
        deadline = time.monotonic() + 10
        while not predicate() and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.005)
        if not predicate(): raise RuntimeError("Synthetic lineage view did not settle")
    dialog = ModelWorkspaceDialog(registry, jobs)
    dialog.show(); wait(lambda: dialog._task is None and dialog._lineage_index is not None)
    dialog.search.setText("example-01")
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    dialog.notes.setPlainText("Pending derivative note retained while inspecting parent models.")
    dialog.tabs.setCurrentIndex(1)
    views = []
    def capture(name):
        views.append(visual.capture(app, dialog, name, 1050, 900))
    for theme in ("dark", "light"):
        apply_theme(app, theme)
        for kind in ("parents", "operations", "references", "locations"):
            dialog.lineage_kind.setCurrentIndex(dialog.lineage_kind.findData(kind))
            capture(f"model_lineage_{kind}_{theme}")
    apply_theme(app, "dark")
    dialog.lineage_kind.setCurrentIndex(dialog.lineage_kind.findData("parents"))
    dialog._open_relationship()
    assert dialog.models.currentItem().data(0, Qt.UserRole) == parent
    dialog.lineage_kind.setCurrentIndex(dialog.lineage_kind.findData("children"))
    dialog.lineage_next.click()
    capture("model_lineage_children_page2")
    dialog._lineage_return()
    assert dialog.notes.toPlainText().startswith("Pending derivative")
    dialog.tabs.setCurrentIndex(0); capture("model_lineage_return_pending_notes")
    dialog._show_raw_details(); wait(lambda: dialog._task is None and hasattr(dialog, "_raw_dialog"))
    views.append(visual.capture(app, dialog._raw_dialog, "model_lineage_raw_details", 960, 720))
    dialog._raw_dialog.accept()
    snapshot, token = registry.snapshot(); snapshot["resources"][child]["user"]["notes"] = "External saved note"
    registry._save(snapshot, token)
    dialog.tabs.setCurrentIndex(1); dialog._open_relationship()
    assert "registry changed" in dialog.status.text()
    capture("model_lineage_stale_navigation")
    dialog._load(); wait(lambda: dialog._task is None)
    dialog.tabs.setCurrentIndex(0); capture("model_lineage_stale_notes")
    dialog._review_pending_notes(); wait(lambda: dialog._task is None)
    views.append(visual.capture(app, dialog._raw_dialog, "model_lineage_pending_notes_review", 960, 720))
    dialog._raw_dialog.accept(); dialog._allow_note_close = True; dialog.reject()
    return views


def capture_folder_discovery_views(app, visual, output, jobs, registry):
    """Known-folder entry, registration and recovery with synthetic authorities."""
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    from core.swarm_model_paths import ModelPathInventory, ROLE_FIELDS
    from qt_app.theme import apply_theme
    views = []
    def wait(predicate):
        deadline = time.monotonic() + 10
        while not predicate() and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.005)
        if not predicate(): raise RuntimeError("Synthetic folder review did not settle")
    dialog = ModelWorkspaceDialog(registry, jobs)
    dialog.show(); wait(lambda: dialog._task is None and hasattr(dialog, "_settings_snapshot"))
    apply_theme(app, "dark")
    dialog._open_known_folders(); review = dialog._known_folders_dialog
    views.append(visual.capture(app, review, "known_folders_empty", 1000, 700)); review.reject()
    root = output / "synthetic-models"; root.mkdir()
    header = json.dumps({"w": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}).encode()
    content = len(header).to_bytes(8, "little") + header + b"1234"
    (root / "example.safetensors").write_bytes(content)
    (root / "example-copy.safetensors").write_bytes(content)
    snapshot, token = registry.snapshot()
    snapshot["workspace"] = {"default_destination": str(root),
        "destination_overrides": {"lora:SDXL": str(root)},
        "family_destinations": {"Images:Flux.1": str(root)},
        "indexed_folders": [str(root), "relative-unresolved", "D:/one;D:/two",
            *[str(output / "recorded-only" / f"folder-{index:03d}") for index in range(55)]]}
    registry._save(snapshot, token)
    dialog._load(); wait(lambda: dialog._task is None)
    dialog._open_known_folders(); review = dialog._known_folders_dialog
    review.folders.setCurrentItem(review.folders.topLevelItem(0))
    views.append(visual.capture(app, review, "known_folders_provenance_dark", 1000, 700))
    apply_theme(app, "light")
    views.append(visual.capture(app, review, "known_folders_provenance_light", 1000, 700))
    apply_theme(app, "dark")
    review.following.click()
    views.append(visual.capture(app, review, "known_folders_page2", 1000, 700)); review.previous.click()
    review.folders.setCurrentItem(review.folders.topLevelItem(1))
    views.append(visual.capture(app, review, "known_folders_unresolved", 1000, 700))
    dialog._swarm_folder_reader = lambda: ModelPathInventory(str(root),
        {field: str(root) if field == "sdlorafolder" else "relative-" + field for field in ROLE_FIELDS},
        {"server_id": "synthetic-only"}, "synthetic-fingerprint")
    review.read_swarm.click(); wait(lambda: review._task is None)
    review.folders.setCurrentItem(review.folders.topLevelItem(0))
    views.append(visual.capture(app, review, "known_folders_connected_read", 1000, 700))
    review.preview.click()
    wait(lambda: review._task is None and dialog._task is None and dialog._index_preview is not None)
    views.append(visual.capture(app, dialog, "known_folders_file_preview", 1050, 900))
    dialog.role.setCurrentText("lora"); dialog.family.setText("SDXL")
    dialog.assign_folder_button.click(); dialog.select_page_button.click()
    confirm_checked_files(dialog); wait(lambda: dialog._task is None)
    dialog._return_from_known_folder()
    assert len(registry.snapshot()[0]["resources"]) == 1
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0)); dialog.notes.setPlainText("Pending model note")
    dialog._open_known_folders(); review = dialog._known_folders_dialog
    fresh, revision = registry.snapshot(); fresh["workspace"]["default_destination"] = str(output / "changed")
    registry._save(fresh, revision)
    review.folders.setCurrentItem(review.folders.topLevelItem(0)); review.preview.click()
    wait(lambda: review._task is None)
    views.append(visual.capture(app, review, "known_folders_stale_source", 1000, 700)); review.reject()
    dialog.tabs.setCurrentIndex(0)
    views.append(visual.capture(app, dialog, "known_folders_return_notes", 1050, 900))
    dialog._allow_note_close = True; dialog.reject()
    return views


def capture_copy_recovery_views(app, visual, output, jobs, registry):
    """Explicit exact-copy recovery over disposable single-file fixtures only."""
    from core.model_resource_registry import inspect_model_resource
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    from qt_app.model_selector_dialog import ModelSelectorDialog
    from qt_app.theme import apply_theme
    views = []
    def wait(predicate):
        deadline = time.monotonic() + 10
        while not predicate() and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.005)
        if not predicate(): raise RuntimeError("Synthetic copy recovery did not settle")
    root = output / "synthetic-models"; root.mkdir()
    header = json.dumps({"w": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}).encode()
    content = len(header).to_bytes(8, "little") + header + b"1234"
    original = root / "example-original.safetensors"; original.write_bytes(content)
    identity = registry.register(inspect_model_resource(original), role="lora", family="SDXL",
        expected_registry=registry.snapshot()[1])
    copy = root / "example-recovered.safetensors"; copy.write_bytes(content)
    wrong = root / "different-model.safetensors"; wrong.write_bytes(content[:-4] + b"5678")
    original.unlink()  # Only the synthetic file created immediately above.
    dialog = ModelWorkspaceDialog(registry, jobs)
    dialog.show(); wait(lambda: dialog._task is None and hasattr(dialog, "_settings_snapshot"))
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    dialog.notes.setPlainText("Pending note retained across recovery of the model location.")
    dialog.tabs.setCurrentIndex(1)
    assert dialog.locate_copy_button.isVisible()
    apply_theme(app, "dark")
    views.append(visual.capture(app, dialog, "copy_recovery_models_entry", 1050, 900))
    dialog.locate_copy_button.click(); review = dialog._exact_copy_dialog
    views.append(visual.capture(app, review, "copy_recovery_choose", 880, 560))
    review.preview_path(wrong); wait(lambda: review._task is None)
    assert not review.apply.isEnabled()
    views.append(visual.capture(app, review, "copy_recovery_wrong_file", 880, 560))
    review.preview_path(copy); wait(lambda: review._task is None)
    for theme in ("dark", "light"):
        apply_theme(app, theme)
        views.append(visual.capture(app, review, f"copy_recovery_verified_{theme}", 880, 560))
    apply_theme(app, "dark")
    finish = registry._finish_recovery
    def interrupted(*_args): raise OSError("Synthetic interruption after registry publication")
    registry._finish_recovery = interrupted
    try:
        review.apply.click(); wait(lambda: review._task is None)
    finally:
        registry._finish_recovery = finish
    assert review.recover.isVisible()
    views.append(visual.capture(app, review, "copy_recovery_interrupted_publication", 880, 560))
    review.recover.click(); wait(lambda: review._task is None)
    views.append(visual.capture(app, review, "copy_recovery_reconciled", 880, 560))
    review.reject(); wait(lambda: dialog._task is None)
    assert dialog.notes.toPlainText().startswith("Pending note retained")
    dialog.tabs.setCurrentIndex(0)
    views.append(visual.capture(app, dialog, "copy_recovery_return_notes", 1050, 900))
    dialog._allow_note_close = True; dialog.reject()
    selector = ModelSelectorDialog(registry, jobs, role="lora", family="SDXL")
    selector.show(); wait(lambda: selector._task is None)
    selector.models.setCurrentItem(selector.models.topLevelItem(0))
    views.append(visual.capture(app, selector, "copy_recovery_selector_entry", 1180, 800))
    selector._use(); wait(lambda: selector._task is None)
    assert selector.selected_path == str(copy) and selector.selected_resource_id == identity
    return views


def capture_knowledge_recovery_views(app, visual, output):
    """BUG-291 interrupted local catalog update, using only synthetic overlays."""
    from copy import deepcopy
    import core.model_workflow_guidance as knowledge
    from qt_app.model_workflow_guidance_dialog import ModelWorkflowGuidanceDialog
    from qt_app.theme import apply_theme
    views = []
    source = output / "synthetic-update.json"
    overlay = output / "profile" / "knowledge.json"
    payload = json.loads(knowledge.BASELINE_PATH.read_text(encoding="utf-8"))
    payload["catalog_version"] += 1
    added = deepcopy(payload["records"][0]); added["id"] = "synthetic/recovery-target"
    added["variant"] = "Synthetic recovery example"; payload["records"].append(added)
    source.write_text(json.dumps(payload), encoding="utf-8")
    service = knowledge.ModelWorkflowGuidanceService(update_path=overlay)
    machine = knowledge.MachineCapabilityProfile(cpu_threads=16, ram_gib=64, gpu_name="Synthetic GPU",
        gpu_backend="cuda", gpu_vram_gib=24, free_storage_gib=100)
    dialog = ModelWorkflowGuidanceDialog(service, machine, image_count=12)
    dialog.show(); dialog.goal.setText("Keep my reviewed training choices while updating model knowledge")
    dialog.build_preview(); dialog.batch_size.setValue(3)
    dialog.override_reason.setPlainText("Retain this reviewed expert choice.")
    sources_tab = next(i for i in range(dialog.tabs.count()) if "Sources" in dialog.tabs.tabText(i))
    dialog.tabs.setCurrentIndex(sources_tab)
    atomic = knowledge.atomic_verified_bytes
    def interrupted(path, data, *, label):
        if label == "Model-workflow recovery receipt finalize":
            raise OSError("Synthetic receipt finalization interruption")
        return atomic(path, data, label=label)
    def apply_interrupted():
        dialog.preview_update_path(str(source))
        knowledge.atomic_verified_bytes = interrupted
        try: dialog.apply_update_button.click(); app.processEvents()
        finally: knowledge.atomic_verified_bytes = atomic
    def capture(name, theme):
        apply_theme(app, theme)
        views.append(visual.capture(app, dialog, name, 920, 850))
    apply_interrupted()
    assert dialog._knowledge_recovery_pending and not dialog.use_button.isEnabled()
    capture("knowledge_recovery_pending_dark", "dark")
    capture("knowledge_recovery_pending_light", "light")
    dialog.recover_update_button.click(); app.processEvents()
    assert dialog.plan is None and dialog.target.findData(added["id"]) >= 0
    capture("knowledge_recovery_reloaded", "dark")
    dialog.build_preview(); app.processEvents()
    assert dialog.configuration().batch_size == 3
    capture("knowledge_recovery_fresh_plan", "dark")
    payload["catalog_version"] += 1
    source.write_text(json.dumps(payload), encoding="utf-8")
    apply_interrupted()
    newer = json.loads(overlay.read_text(encoding="utf-8")); newer["future_note"] = "Retain newer synthetic evidence"
    overlay.write_text(json.dumps(newer), encoding="utf-8")
    before = overlay.read_bytes()
    dialog.recover_update_button.click(); app.processEvents()
    assert dialog._knowledge_recovery_pending and overlay.read_bytes() == before
    capture("knowledge_recovery_uncertain_dark", "dark")
    capture("knowledge_recovery_uncertain_light", "light")
    dialog.reject()
    return views


def capture_saved_review_views(app, visual, output, jobs, registry):
    from PySide6.QtCore import Qt
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    from qt_app.theme import apply_theme
    from tests.test_model_workspace import model_bytes
    views = []
    def wait():
        app.processEvents()
        deadline = time.monotonic() + 15
        while (dialog._task is not None or not hasattr(dialog, "_settings_snapshot")) and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.005)
        app.processEvents()
        if dialog._task is not None: raise RuntimeError("Saved review did not settle")
    def capture(name):
        for theme in ("dark", "light"):
            apply_theme(app, theme)
            views.append(visual.capture(app, dialog, name + "_" + theme, 1760, 960))
    root = output / "Synthetic model review" / "SDXL LoRAs"; root.mkdir(parents=True)
    for index in range(3):
        (root / f"Long example model description and distinct version {index}.safetensors").write_bytes(
            model_bytes()[:-4] + bytes([index]) * 4)
    dialog = ModelWorkspaceDialog(registry, jobs)
    try:
        dialog.show(); wait()
        dialog.preview_folder(root); wait()
        dialog.role.setCurrentText("lora"); dialog.family.setText("SDXL")
        dialog.assign_folder_button.click(); dialog.select_page_button.click()
        saved = output / "My unfinished model-file review.json"
        dialog._save_scan_review(saved); wait()
        assert saved.is_file(), dialog.status.text()
        capture("scan_review_saved")
        dialog._open_scan_review(saved); wait()
        assert dialog._review_requires_check and not dialog.apply_index_button.isEnabled()
        capture("scan_review_reopened")
        dialog.recheck_review_button.click(); wait()
        assert dialog.apply_index_button.isEnabled(), dialog.status.text()
        capture("scan_review_rechecked")
        changed = root / "Long example model description and distinct version 2.safetensors"
        changed.write_bytes(model_bytes()[:-4] + b"9876")
        dialog.recheck_review_button.click(); wait()
        assert not dialog.apply_index_button.isEnabled()
        capture("scan_review_changed_file_held")
        for index in range(dialog.folder_files.topLevelItemCount()):
            item = dialog.folder_files.topLevelItem(index)
            if item.data(0, Qt.UserRole) == changed: item.setCheckState(0, Qt.Unchecked)
        confirm_checked_files(dialog); wait()
        assert len(registry.snapshot()[0]["resources"]) == 2
        dialog.resume_review_button.click()
        capture("scan_review_remaining_work")
    finally:
        dialog._allow_note_close = True; dialog.reject(); wait()
    return views


def capture_registration_views(app, visual, output, jobs, registry):
    from threading import Event
    from PySide6.QtCore import Qt, QTimer
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    from qt_app.theme import apply_theme
    import core.model_workspace as module
    from tests.test_model_workspace import model_bytes
    apply_theme(app, "dark")
    views = []
    def wait(predicate):
        deadline = time.monotonic() + 15
        while not predicate() and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.005)
        app.processEvents()
        if not predicate(): raise RuntimeError("Synthetic model registration did not settle")
    def capture(dialog, name):
        views.append(visual.capture(app, dialog, name, 1760, 960))
    dialog = ModelWorkspaceDialog(registry, jobs)
    dialog.show(); wait(lambda: dialog._task is None and hasattr(dialog, "_settings_snapshot"))
    root = output / "Synthetic model files"
    for index in range(50):
        group = "SDXL LoRAs" if index >= 25 else "Anima/VAEs" if index >= 20 else "Anima"
        path = root / group / f"Study {index + 1:02}.safetensors"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(model_bytes()[:-4] + index.to_bytes(4, "little"))
    held = root / "Unsupported" / "Legacy example.ckpt"
    held.parent.mkdir(); held.write_bytes(b"Never deserialized")
    entered, release = Event(), Event()
    original = module.inspect_model_resource
    def controlled_inspection(*args, **kwargs):
        if not entered.is_set():
            entered.set()
            while not release.wait(.01):
                if kwargs["should_cancel"](): raise InterruptedError()
        return original(*args, **kwargs)
    try:
        capture(dialog, "model_registration_empty")
        apply_theme(app, "light")
        capture(dialog, "model_registration_empty_light")
        apply_theme(app, "dark")
        module.inspect_model_resource = controlled_inspection
        dialog.preview_folder(root)
        wait(entered.is_set)
        dialog._window_job_progress.refresh()
        capture(dialog, "model_folder_progress_files")
        release.set(); wait(lambda: dialog._task is None)
        module.inspect_model_resource = original
        capture(dialog, "model_folder_unassigned")
        dialog.folder_advanced_button.click()
        dialog.role.setCurrentText("checkpoint"); dialog.family.setText("Anima")
        dialog.assign_folder_button.click()
        for folder, role, family in (("SDXL LoRAs", "lora", "SDXL"), (str(Path("Anima") / "VAEs"), "vae", "Anima")):
            dialog.folder_scope.setCurrentIndex(dialog.folder_scope.findText(folder))
            dialog.role.setCurrentText(role); dialog.family.setText(family)
            dialog.assign_folder_button.click()
        dialog.folder_scope.setCurrentIndex(0)
        dialog.select_page_button.click()
        assert len(dialog._folder_checked) == 50 and dialog.apply_index_button.isEnabled()
        capture(dialog, "model_folder_mixed_assignments_dark")
        apply_theme(app, "light")
        capture(dialog, "model_folder_mixed_assignments_light")
        apply_theme(app, "dark")
        dialog.folder_scope.setCurrentIndex(dialog.folder_scope.findText("Unsupported"))
        capture(dialog, "model_folder_held_container")
        changed = root / "Anima" / "Study 01.safetensors"
        original_bytes = changed.read_bytes()
        changed.write_bytes(model_bytes()[:-4] + b"stale")
        QTimer.singleShot(0, lambda: dialog._selection_review_dialog.confirm_button.click())
        dialog.apply_index_button.click(); wait(lambda: dialog._task is None)
        assert not registry.snapshot()[0]["resources"]
        assert dialog.recheck_review_button.isVisible() and not dialog.apply_index_button.isEnabled()
        apply_theme(app, "dark")
        capture(dialog, "model_folder_stale_retry_dark")
        apply_theme(app, "light")
        capture(dialog, "model_folder_stale_retry_light")
        changed.write_bytes(original_bytes)
        dialog.recheck_review_button.click(); wait(lambda: dialog._task is None)
        assert dialog.apply_index_button.isEnabled(), dialog.status.text()
        apply_theme(app, "dark")
        def confirm_review():
            capture(dialog._selection_review_dialog, "model_folder_exact_scope_review")
            dialog._selection_review_dialog.confirm_button.click()
        QTimer.singleShot(0, confirm_review)
        dialog.apply_index_button.click(); wait(lambda: dialog._task is None)
        assert len(registry.snapshot()[0]["resources"]) == 50
        capture(dialog, "model_folder_registered_results")
    finally:
        release.set(); module.inspect_model_resource = original
        dialog._allow_note_close = True
        dialog.reject(); wait(lambda: dialog._task is None)
    return views


def capture_combined_import_views(app, visual, output, jobs, registry):
    """Synthetic source/choice and optional folder-readiness presentation only."""
    from core.model_import_actions import ImportActionEnvironment
    from core.model_scan_review import ModelScanReviewService
    from core.model_workspace import IndexDeclaration
    from core.swarm_model_paths import ModelPathInventory, ROLE_FIELDS
    from qt_app.model_import_plan_dialog import ModelImportPlanDialog
    from tests.test_model_workspace import model_bytes
    from qt_app.theme import apply_theme
    apply_theme(app, "dark")
    root = output / "Synthetic model files"
    root.mkdir(parents=True, exist_ok=True)
    model = root / "example.safetensors"
    model.write_bytes(model_bytes())
    binding = {"server_id": "synthetic", "source_revision": "visual-only"}
    inventory = ModelPathInventory(str(root), {key: "" for key in ROLE_FIELDS}, binding, "a" * 64)
    class Paths:
        def read(self): return inventory
    environment = ImportActionEnvironment(registry, Paths(), source_binding_reader=lambda: dict(binding))
    dialog = ModelImportPlanDialog(registry, jobs, environment=environment)
    dialog.show(); app.processEvents()
    views = [visual.capture(app, dialog, "combined_import_start", 1760, 960)]
    dialog.read_source.click()
    deadline = time.monotonic() + 15
    while dialog._task is not None and time.monotonic() < deadline:
        app.processEvents(); time.sleep(.005)
    if dialog._task is not None: raise RuntimeError("Synthetic source read did not settle")
    preview = environment.workspace.preview_folder(root)
    draft = ModelScanReviewService(environment.workspace).capture(preview,
        declarations=(IndexDeclaration(model, "lora", "SDXL"),), selected_paths=(model,))
    dialog.add_import_choice({"kind": "registration", "review": draft})
    views.append(visual.capture(app, dialog, "combined_import_selected", 1760, 960))
    dialog.optional_toggle.setChecked(True)
    dialog.organize.setChecked(True)
    views.append(visual.capture(app, dialog, "combined_import_media_needed", 1760, 960))
    dialog.media_type.setCurrentIndex(dialog.media_type.findData("Images"))
    views.append(visual.capture(app, dialog, "combined_import_folder_setup_needed", 1760, 960))
    environment.workspace.save_destinations(str(output / "Organized"), {}, expected_registry=registry.snapshot()[1])
    dialog._update_actions()
    views.append(visual.capture(app, dialog, "combined_import_folder_ready", 1760, 960))
    dialog.reject(); app.processEvents()
    return views


def capture_detection_views(app, visual, output, jobs, registry):
    """Suggestions, exact copies and version uncertainty over synthetic evidence."""
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    from qt_app.theme import apply_theme
    from tests.test_model_detection import model, claim
    from PySide6.QtCore import Qt
    root = output / "Synthetic review files"; root.mkdir()
    first, _ = model(root / "Portrait study.safetensors",
        {"modelspec.architecture": "stable-diffusion-xl-v1-base/lora"}, lora=True)
    (root / "Another exact copy.safetensors").write_bytes(first.path.read_bytes())
    model(root / "Unknown architecture.safetensors")
    model(root / "Conflicting declarations.safetensors",
        {"modelspec.architecture": "stable-diffusion-xl-v1-base/lora", "modelspec.base_model": "Anima"})
    old, _ = model(output / "Recorded older version.safetensors", byte=2)
    for inspection in (first, old):
        registry.register(inspection, role="lora", family="SDXL", expected_registry=registry.snapshot()[1])
    snapshot, token = registry.snapshot()
    snapshot["resources"][first.resource_id]["provider_evidence"] = [claim(first.resource_id, 2, created="2026-02-01T00:00:00Z")]
    snapshot["resources"][old.resource_id]["provider_evidence"] = [claim(old.resource_id, 1)]
    registry._save(snapshot, token)
    def wait(predicate):
        deadline = time.monotonic() + 15
        while not predicate() and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.005)
        app.processEvents()
        if not predicate(): raise RuntimeError("Synthetic detection view did not settle")
    dialog = ModelWorkspaceDialog(registry, jobs)
    views = []
    try:
        apply_theme(app, "dark")
        dialog.show(); wait(lambda: dialog._task is None and hasattr(dialog, "_settings_snapshot"))
        dialog.preview_folder(root); wait(lambda: dialog._task is None)
        dialog.detect_files_button.click(); wait(lambda: dialog._task is None)
        assert not dialog._folder_checked and not dialog._folder_assignments
        for theme in ("dark", "light"):
            apply_theme(app, theme)
            dialog.evidence_filter.setCurrentIndex(dialog.evidence_filter.findData("duplicates"))
            dialog.folder_files.setCurrentItem(dialog.folder_files.topLevelItem(0))
            views.append(visual.capture(app, dialog, f"model_detection_duplicates_{theme}", 1760, 960))
        apply_theme(app, "dark")
        dialog.evidence_filter.setCurrentIndex(dialog.evidence_filter.findData("unknown"))
        dialog.folder_files.setCurrentItem(dialog.folder_files.topLevelItem(0))
        views.append(visual.capture(app, dialog, "model_detection_unknown_conflict", 1760, 960))
        dialog.evidence_filter.setCurrentIndex(dialog.evidence_filter.findData("versions"))
        dialog.folder_files.setCurrentItem(dialog.folder_files.topLevelItem(0))
        dialog.folder_files.currentItem().setCheckState(0, Qt.Checked)
        dialog.use_detected_button.click()
        dialog.folder_files.setCurrentItem(dialog.folder_files.topLevelItem(0))
        assert len(dialog._folder_assignments) == 1
        dialog.file_evidence.verticalScrollBar().setValue(dialog.file_evidence.verticalScrollBar().maximum())
        views.append(visual.capture(app, dialog, "model_detection_reviewed_assignment", 1760, 960))
    finally:
        dialog._allow_note_close = True; dialog.reject()
        wait(lambda: dialog._task is None)
    return views


def capture_relocation_views(app, visual, output, jobs, registry):
    """Connected native moves, collision and changed-layout recovery, synthetic only."""
    from threading import Event
    from PySide6.QtCore import Qt
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    from qt_app.model_relocation_dialog import ModelRelocationDialog
    from qt_app.theme import apply_theme
    from core.model_workspace import ModelWorkspace
    from core.model_relocation import ModelRelocationService
    from tests.test_model_detection import model
    root = output / "Synthetic source copies"; root.mkdir()
    identities = []
    for index, name in enumerate(("Portrait style", "Destination conflict", "Interrupted model")):
        inspection, _ = model(root / f"{name}.safetensors", byte=index + 1)
        identities.append(registry.register(inspection, role="lora", family="SDXL", expected_registry=registry.snapshot()[1]))
    destination = output / "Reviewed destination"; destination.mkdir()
    (destination / "Destination conflict.safetensors").write_bytes(b"Unowned existing output")
    workspace = ModelWorkspace(registry)
    workspace.save_destinations(str(destination), {}, expected_registry=registry.snapshot()[1])
    views = []
    def wait(predicate):
        deadline = time.monotonic() + 15
        while not predicate() and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.005)
        app.processEvents()
        if not predicate(): raise RuntimeError("Synthetic relocation view did not settle")
    def capture(dialog, name):
        views.append(visual.capture(app, dialog, name, 1480, 920))
    def choose(dialog, identity):
        item, source, declaration, media = dialog._sources[identity]
        item.setCheckState(0, Qt.Checked)
        for widget in (source, declaration, media): widget.setCurrentIndex(1)
    owner = ModelWorkspaceDialog(registry, jobs)
    child = recovery = None
    release = Event()
    try:
        apply_theme(app, "dark")
        owner.show(); wait(lambda: owner._task is None and hasattr(owner, "_settings_snapshot"))
        owner._registered_group = tuple(identities[:2]); owner._update_actions()
        owner.dialog_commands.select_group("Storage")
        capture(owner, "model_organization_entry")
        owner.organize_batch_button.click(); child = owner._relocation_dialog
        wait(lambda: child._task is None and child._token is not None)
        for identity in identities[:2]: choose(child, identity)
        for theme in ("dark", "light"):
            apply_theme(app, theme); capture(child, f"model_move_choices_{theme}")
        apply_theme(app, "dark")
        child.preview_button.click(); wait(lambda: child._task is None)
        child.check_ready.click()
        capture(child, "model_move_preview_collision")
        entered = Event()
        original_apply = child.service.apply
        def controlled_apply(*args, **kwargs):
            entered.set()
            while not release.wait(.01):
                if kwargs["should_cancel"](): raise InterruptedError()
            return original_apply(*args, **kwargs)
        child.service.apply = controlled_apply
        child.apply_button.click(); wait(entered.is_set)
        child._window_job_progress.refresh()
        capture(child, "model_move_active")
        release.set(); wait(lambda: child._task is None)
        assert child.outcomes[0].status == "complete"
        capture(child, "model_move_results")
        child.reject(); wait(lambda: owner._task is None)
        service = ModelRelocationService(registry)
        original_phase = service._save_phase
        def interrupted(value, token, operation, phase, **fields):
            result = original_phase(value, token, operation, phase, **fields)
            if phase == "verified_staged": raise OSError("Synthetic power interruption after verified staging")
            return result
        service._save_phase = interrupted
        recovery = ModelRelocationDialog(registry, jobs, (identities[2],), service=service)
        recovery.show(); wait(lambda: recovery._task is None and recovery._token is not None)
        choose(recovery, identities[2]); recovery.preview_button.click(); wait(lambda: recovery._task is None)
        recovery.check_ready.click(); recovery.apply_button.click(); wait(lambda: recovery._task is None)
        operation = recovery.outcomes[0].operation_id
        assert recovery.outcomes[0].status == "recovery_required"
        capture(recovery, "model_move_interrupted_result")
        recovery.reject()
        workspace.save_destinations(str(output / "New layout for future moves"), {}, expected_registry=registry.snapshot()[1])
        recovery = ModelRelocationDialog(registry, jobs, (), service=ModelRelocationService(registry))
        recovery.show(); wait(lambda: recovery._task is None and recovery._token is not None)
        recovery.tabs.setCurrentIndex(2)
        recovery.operations.setCurrentIndex(recovery.operations.findData(operation))
        recovery.inspect_recovery.click(); wait(lambda: recovery._task is None)
        assert recovery._recovery.layout_changed
        capture(recovery, "model_move_recovery_original_destination")
        recovery.recover_button.click(); wait(lambda: recovery._task is None)
        assert recovery.outcomes[0].status == "complete"
        capture(recovery, "model_move_recovered_result")
    finally:
        release.set()
        for dialog in (recovery, child, owner):
            if dialog is not None:
                dialog._allow_note_close = True; dialog.reject()
                wait(lambda: dialog._task is None)
    return views


def capture_resource_browser_views(app, visual, output, jobs, registry):
    """Four shared browser modes over synthetic registry metadata; no model reads."""
    from copy import deepcopy
    from core.resource_browser_view import update_view_preferences
    from qt_app.model_selector_dialog import ModelSelectorDialog
    from qt_app.theme import apply_theme
    class Settings:
        resource_browser_views = {}
        def update_resource_browser_view(self, scope, changes, *, expected):
            if expected != self.resource_browser_views: raise RuntimeError("Settings changed; reopen to retry")
            self.resource_browser_views = update_view_preferences(expected, scope, changes)
            return deepcopy(self.resource_browser_views)
    records = {}
    for index in range(125):
        identity = "sha256:" + f"{index:064x}"
        role = ("checkpoint", "lora", "vae", "text_encoder")[index % 4]
        records[identity] = {"identity": {"resource_id": identity},
            "locations": [{"path": str(output / "Synthetic library" / role / ("Portraits" if index % 3 else "Scenes") / f"model-{index}.safetensors")}],
            "lineage": [],
            "declarations": [{"role": role, "family": ("SDXL", "Flux", "Anima")[index % 3]}],
            "user": {"display_name": f"Synthetic {index:03} — detailed experimental resource with a deliberately long title", "favorite": index % 7 == 0}}
    registry._save({"schema_version": 1, "resources": records}, registry.snapshot()[1])
    settings = Settings()
    dialog = ModelSelectorDialog(registry, jobs, settings=settings, role="")
    dialog.show()
    deadline = time.monotonic() + 10
    while dialog._task is not None and time.monotonic() < deadline:
        app.processEvents(); time.sleep(.005)
    assert dialog._task is None
    dialog.models.setCurrentItem(dialog.models.topLevelItem(3))
    identity = dialog._current_row().resource_id
    views = []
    for theme in ("dark", "light"):
        apply_theme(app, theme)
        for mode in ("cards", "thumbnails", "list", "details"):
            dialog.browser.view_mode.setCurrentIndex(dialog.browser.view_mode.findData(mode))
            views.append(visual.capture(app, dialog, f"resource_browser_{mode}_{theme}", 1480, 920))
            assert dialog._current_row().resource_id == identity
    apply_theme(app, "dark")
    dialog.browser.view_mode.setCurrentIndex(dialog.browser.view_mode.findData("cards"))
    for size in (0, 5):
        dialog.browser.density.setCurrentIndex(size)
        views.append(visual.capture(app, dialog, f"resource_browser_density_{size}", 1480, 920))
    dialog.browser.density.setCurrentIndex(2)
    key = next(key for key in dialog.browser._folder_items if key.endswith("\\lora"))
    dialog.browser.folders.setCurrentItem(dialog.browser._folder_items[key])
    dialog.browser.depth.setCurrentIndex(dialog.browser.depth.findData(1))
    dialog.browser.reverse.setChecked(True)
    views.append(visual.capture(app, dialog, "resource_browser_folder_depth", 1480, 920))
    # A concurrent window's newer view must survive this window's next change.
    settings.resource_browser_views = update_view_preferences(settings.resource_browser_views, "models", {"density": 4})
    dialog.browser.density.setCurrentIndex(0)
    views.append(visual.capture(app, dialog, "resource_browser_stale_preferences", 1480, 920))
    dialog.reject()
    return views


def capture_cache_views(app, visual, output, jobs, registry):
    """Actual preparation and reviewed cleanup over isolated synthetic files."""
    from PySide6.QtCore import Qt
    from core.model_workspace import ModelWorkspace
    from core.model_cache import ModelCacheService
    from core.model_use_leases import cache_state
    from qt_app.model_cache_dialog import ModelCacheDialog
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    from qt_app.theme import apply_theme
    from tests.test_model_detection import model
    archive = output / "Synthetic archives"; archive.mkdir()
    identities = []
    for index, name in enumerate(("Portrait checkpoint", "Portrait style", "Interrupted copy")):
        inspection, _ = model(archive / (name + ".safetensors"), byte=index + 1)
        identities.append(registry.register(inspection, role="checkpoint" if index == 0 else "lora",
            family="Anima", expected_registry=registry.snapshot()[1]))
    ModelWorkspace(registry).save_destinations(str(archive), {}, expected_registry=registry.snapshot()[1],
        storage_policy={"schema_version": 1, "mode": "tiered", "fast_root": str(output / "Fast models"),
            "cache_limit_bytes": 120 * 2**30, "minimum_free_bytes": 0})
    views = []
    def wait(predicate):
        app.processEvents()
        deadline = time.monotonic() + 15
        while not predicate() and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.005)
        app.processEvents()
        if not predicate(): raise RuntimeError("Synthetic cache view did not settle")
    def capture(dialog, name):
        views.append(visual.capture(app, dialog, name, 1480, 920))
    def choose(dialog):
        for item, source, declaration, media in dialog._sources.values():
            item.setCheckState(0, Qt.Checked)
            for widget in (source, declaration, media): widget.setCurrentIndex(1)
    owner = ModelWorkspaceDialog(registry, jobs)
    child = recovery = None
    try:
        apply_theme(app, "dark"); owner.show()
        wait(lambda: owner._task is None and hasattr(owner, "_settings_snapshot"))
        owner._registered_group = tuple(identities[:2]); owner._update_actions()
        owner.dialog_commands.select_group("Storage")
        capture(owner, "model_cache_entry_dark")
        owner.prepare_batch_button.click(); child = owner._cache_dialog
        wait(lambda: child._task is None and child._token is not None)
        choose(child)
        for theme in ("dark", "light"):
            apply_theme(app, theme); capture(child, "model_cache_choices_" + theme)
        child.preview_button.click(); wait(lambda: child._task is None)
        assert child.apply_button.isEnabled(), child.status.text()
        for theme in ("dark", "light"):
            apply_theme(app, theme); capture(child, "model_cache_preview_" + theme)
        apply_theme(app, "dark")
        child.apply_button.click(); wait(lambda: child._task is None)
        assert child.outcomes[-1].status == "complete"
        outcome = child.outcomes[-1]
        capture(child, "model_cache_prepared")
        child.tabs.setCurrentIndex(3)
        for index in range(child.entries.topLevelItemCount()):
            child.entries.topLevelItem(index).setCheckState(0, Qt.Checked)
        child.inspect_cleanup.click(); wait(lambda: child._task is None)
        assert not child.apply_cleanup.isEnabled()
        capture(child, "model_cache_cleanup_pinned")
        child.tabs.setCurrentIndex(2)
        child.pins.setCurrentIndex(child.pins.findData(outcome.manual_pin_id))
        child.inspect_pin.click(); wait(lambda: child._task is None)
        capture(child, "model_cache_pin_release_review")
        child.external_finished.setChecked(True); child.release_pin.click()
        wait(lambda: child._task is None)
        child.tabs.setCurrentIndex(3)
        for index in range(child.entries.topLevelItemCount()):
            child.entries.topLevelItem(index).setCheckState(0, Qt.Checked)
        child.inspect_cleanup.click(); wait(lambda: child._task is None)
        assert child.apply_cleanup.isEnabled(), child.status.text()
        capture(child, "model_cache_cleanup_review")
        child.apply_cleanup.click(); wait(lambda: child._task is None)
        assert child.outcomes[-1].status == "complete"
        child.reject(); wait(lambda: owner._task is None)
        service = ModelCacheService(registry)
        save = service._save; failed = []
        def interrupt(value, token):
            if not failed and any(member.get("phase") == "available"
                    for operation in cache_state(value)["operations"].values()
                    if operation.get("phase") != "complete" for member in operation.get("members", [])):
                failed.append(True); raise OSError("Synthetic interruption after publication")
            return save(value, token)
        service._save = interrupt
        recovery = ModelCacheDialog(registry, jobs, (identities[2],), service=service)
        recovery.show(); wait(lambda: recovery._task is None and recovery._token is not None)
        choose(recovery); recovery.preview_button.click(); wait(lambda: recovery._task is None)
        recovery.apply_button.click(); wait(lambda: recovery._task is None)
        assert recovery.outcomes[-1].status == "recovery_required"
        capture(recovery, "model_cache_interrupted")
        recovery.result_recovery.click(); wait(lambda: recovery._task is None)
        assert recovery._recovery is not None
        for theme in ("dark", "light"):
            apply_theme(app, theme); capture(recovery, "model_cache_recovery_" + theme)
        recovery.recover_button.click(); wait(lambda: recovery._task is None)
        assert recovery.outcomes[-1].status == "complete"
        assert len(list(archive.iterdir())) == 3
    finally:
        for dialog in (recovery, child, owner):
            if dialog is not None:
                dialog._allow_note_close = True; dialog.reject()
                wait(lambda: dialog._task is None)
    return views


def capture_companion_views(app, visual, output, jobs, registry):
    """Connected requirements and preparation using only small synthetic files."""
    from dataclasses import replace
    import pytest
    from core.model_workspace import ModelWorkspace
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    from qt_app.theme import apply_theme
    from tests.test_model_companion_readiness import rig
    from tests.test_model_companion_readiness_ui import row_item
    views = []
    def wait(predicate):
        app.processEvents()
        deadline = time.monotonic() + 15
        while not predicate() and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.005)
        app.processEvents()
        if not predicate(): raise RuntimeError("Synthetic required resources did not settle")
    def capture(dialog, name):
        for theme in ("dark", "light"):
            apply_theme(app, theme)
            views.append(visual.capture(app, dialog, name + "_" + theme, 1480, 920))
    with pytest.MonkeyPatch.context() as patch:
        registry, request, service = rig(output / "synthetic-requirements", patch)
        ModelWorkspace(registry).save_destinations(str(output / "synthetic-requirements" / "archive"), {},
            expected_registry=registry.snapshot()[1], storage_policy={"schema_version": 1,
                "mode": "tiered", "fast_root": str(output / "Synthetic Fast"),
                "cache_limit_bytes": 4 * 2**30, "minimum_free_bytes": 0})
        owner = ModelWorkspaceDialog(registry, jobs)
        owner.show(); wait(lambda: owner._task is None)
        owner.search.setText(request.main_resource_id)
        owner.models.setCurrentItem(owner.models.topLevelItem(0))
        owner.dialog_commands.select_group("Planning")
        capture(owner, "required_resources_entry")
        owner._open_required_resources(); review = owner._companion_dialog
        wait(lambda: review._task is None); capture(review, "required_resources_unknown")
        review.goal.setCurrentIndex(review.goal.findData("training"))
        review.request = replace(request, choices=()); review._fill_profiles(); review._project()
        review.rows.setCurrentItem(row_item(review, "vae"))
        capture(review, "required_resources_missing")
        review.acquire.click(); wait(lambda: review._external_child is not None)
        acquisition = review._external_child
        wait(lambda: acquisition._task is None and hasattr(acquisition, "_settings_snapshot"))
        capture(acquisition, "required_resources_acquisition")
        acquisition.reject(); wait(lambda: review._task is None and review._external_child is None)
        review.request = request; review._fill_profiles(); review._project()
        review.recheck.click(); wait(lambda: review._task is None)
        assert review.report.can_prepare and review.report.qualification == "adapter_qualified"
        capture(review, "required_resources_verified")
        review.prepare.click(); wait(lambda: review._task is None and review._external_child is not None)
        cache = review._external_child
        wait(lambda: cache._task is None and cache._preview is not None)
        capture(cache, "required_resources_preparation")
        cache.reject(); wait(lambda: review._task is None and review._external_child is None)
        review.reject(); wait(lambda: owner._task is None); owner.reject()
        from qt_app.model_selector_dialog import ModelSelectorDialog
        selector = ModelSelectorDialog(registry, jobs, "Anima", role="unet")
        selector.show(); wait(lambda: selector._task is None)
        selector.models.setCurrentItem(selector.models.topLevelItem(0))
        capture(selector, "required_resources_selector_entry"); selector.reject()
        from core.model_workflow_guidance import ModelWorkflowGuidanceService
        from qt_app.model_workflow_guidance_dialog import ModelWorkflowGuidanceDialog
        from tests.test_model_workflow_guidance_ui import machine
        guidance = ModelWorkflowGuidanceDialog(ModelWorkflowGuidanceService(), machine(),
            registry=registry, jobs=jobs)
        guidance.base_model_id.setText(request.main_resource_id); guidance.show()
        capture(guidance, "required_resources_guidance_entry"); guidance.reject()
    return views


def capture_swarm_import_views(app, visual, output, jobs, registry):
    """Explicit import and repeat review using synthetic transport and tiny files."""
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    from qt_app.model_selector_dialog import ModelSelectorDialog
    from qt_app.theme import apply_theme
    from tests.test_swarm_model_import import setup
    importer, registry, paths, transport, identity, selected = setup.__wrapped__(output / "synthetic-import")
    views = []
    def wait(predicate):
        app.processEvents()
        deadline = time.monotonic() + 15
        while not predicate() and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.005)
        app.processEvents()
        if not predicate(): raise RuntimeError("Synthetic Swarm metadata view did not settle")
    def capture(dialog, name):
        for theme in ("dark", "light"):
            apply_theme(app, theme)
            views.append(visual.capture(app, dialog, name + "_" + theme, 1480, 920))
    owner = ModelWorkspaceDialog(registry, jobs)
    owner._swarm_metadata_service = lambda snapshot: importer
    owner.show(); wait(lambda: owner._task is None)
    owner.models.setCurrentItem(owner.models.topLevelItem(0))
    owner.dialog_commands.select_group("Provider Evidence")
    capture(owner, "swarm_import_entry")
    owner._open_swarm_metadata_import(); child = owner._swarm_import_dialog
    wait(lambda: child._task is None)
    assert not transport.calls
    child.path.setCurrentIndex(child.path.findData(str(selected)))
    child.find_sources.click(); wait(lambda: child._task is None)
    child.source.setCurrentIndex(1); capture(child, "swarm_import_correspondence")
    child.read_metadata.click(); wait(lambda: child._task is None)
    assert child._preview is not None and child._preview.action == "append"
    capture(child, "swarm_import_review")
    child.apply_import.click(); wait(lambda: child._task is None)
    assert child.has_changed
    child.read_metadata.click(); wait(lambda: child._task is None)
    assert child._preview is not None and child._preview.action == "unchanged"
    capture(child, "swarm_import_unchanged")
    transport.model["local"] = False
    child.read_metadata.click(); wait(lambda: child._task is None)
    assert child._preview is None
    capture(child, "swarm_import_held")
    child.category.setCurrentIndex(1); capture(child, "swarm_import_unsupported_category")
    child.reject(); wait(lambda: owner._task is None)
    owner.dialog_commands.select_group("Local Models")
    owner.tabs.setCurrentIndex(owner._imported_metadata_tab)
    capture(owner, "swarm_import_retained_metadata"); owner.reject()
    selector = ModelSelectorDialog(registry, jobs, "SDXL", role="lora")
    selector.show(); wait(lambda: selector._task is None)
    selector.models.setCurrentItem(selector.models.topLevelItem(0))
    capture(selector, "swarm_import_selector_details"); selector.reject()
    return views


def capture_swarm_onboarding_views(app, visual, output, jobs, registry):
    """Real category and nested metadata journey over synthetic authorities."""
    from PySide6.QtWidgets import QDialog
    from core.model_selection import ModelSelectionService
    from qt_app.swarm_onboarding_workflow import open_swarm_onboarding
    from qt_app.theme import apply_theme
    from tests.test_swarm_onboarding import onboarding_rig
    from types import SimpleNamespace
    from core.swarm_runtime import SwarmSnapshot
    from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    service, registry, paths, transport, identity, selected = onboarding_rig(output / "synthetic-onboarding")
    owner = QDialog(); views = []
    def wait(predicate):
        app.processEvents(); deadline = time.monotonic() + 15
        while not predicate() and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.005)
        app.processEvents()
        if not predicate(): raise RuntimeError("Synthetic onboarding did not settle")
    def capture(dialog, name):
        for theme in ("dark", "light"):
            apply_theme(app, theme)
            views.append(visual.capture(app, dialog, name + "_" + theme, 1480, 920))
    def open_review():
        return open_swarm_onboarding(owner, registry, jobs, settings=service.settings,
            manager=paths.manager, settings_path=service.settings_path,
            service_factory=lambda snapshot: service, resource_ids=(identity,))
    def read(dialog):
        dialog.favorites.setChecked(True); dialog.appearance.setChecked(True)
        dialog.consent.setChecked(True); dialog.settings_consent.setChecked(True)
        dialog.read_source.click(); wait(lambda: dialog._task is None)
        assert dialog._source is not None, dialog.status.text()
        return dialog._source.favorites[0]
    models = ModelWorkspaceDialog(registry, jobs, settings=service.settings)
    models.show(); wait(lambda: models._task is None)
    models.dialog_commands.select_group("Provider Evidence")
    capture(models, "onboarding_models_entry"); models.reject()
    setup = SwarmRuntimeWidget(service.settings, manager=SimpleNamespace(
        snapshot=lambda: SwarmSnapshot("ready", "Ready", "Synthetic enrolled setup", True)))
    setup.show(); capture(setup, "onboarding_setup_entry"); setup.close()
    dialog = open_review(); wait(lambda: dialog._task is None)
    assert not transport.calls
    capture(dialog, "onboarding_categories")
    source = read(dialog); capture(dialog, "onboarding_source_unmatched")
    dialog.rows.setCurrentItem(dialog.rows.topLevelItem(0)); dialog.locate.click()
    picker = dialog._external_child; wait(lambda: picker._task is None)
    capture(picker, "onboarding_choose_registered_model")
    picker.selected_resource_id = identity; picker.selected_path = str(selected)
    picker.accept(); wait(lambda: dialog._external_child is None)
    assert dialog._targets[source].resource_id == identity
    dialog.overwrite_appearance.setChecked(True)
    dialog.preview_button.click(); wait(lambda: dialog._task is None)
    assert dialog._preview is not None and dialog.apply_button.isEnabled(), dialog.status.text()
    capture(dialog, "onboarding_review_changes")
    dialog.apply_button.click(); wait(lambda: dialog._task is None)
    assert dialog.has_changed and service.settings.ui_theme == "dark"
    capture(dialog, "onboarding_completed")
    dialog.metadata.click(); child = dialog._external_child; wait(lambda: child._task is None)
    child.path.setCurrentIndex(child.path.findData(str(selected)))
    child.find_sources.click(); wait(lambda: child._task is None)
    child.source.setCurrentIndex(1); child.read_metadata.click(); wait(lambda: child._task is None)
    assert child._preview and child.apply_import.isEnabled(), child.status.text()
    capture(child, "onboarding_metadata_child")
    child.apply_import.click(); wait(lambda: child._task is None)
    assert child.has_changed
    child.reject(); wait(lambda: dialog._external_child is None)
    dialog.reject(); dialog = open_review(); dialog.receipts.click(); wait(lambda: dialog._task is None)
    assert "Completed" in dialog.review.toPlainText()
    capture(dialog, "onboarding_reopened_receipts")
    source = read(dialog); dialog.accept_favorite_target(source, identity, selected)
    dialog.preview_button.click(); wait(lambda: dialog._task is None)
    assert not dialog.apply_button.isEnabled(), dialog.status.text()
    capture(dialog, "onboarding_repeat_unchanged")
    ModelSelectionService(registry).save_preferences(identity, display_name="My corrected model", favorite=False,
        expected_registry=registry.snapshot()[1])
    source = read(dialog); dialog.accept_favorite_target(source, identity, selected)
    dialog.preview_button.click(); wait(lambda: dialog._task is None)
    assert dialog._preview.operations[0].action == "keep_local"
    capture(dialog, "onboarding_local_correction")
    dialog.reject(); owner.reject()
    return views


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--registration-only", action="store_true", help="Capture only synthetic mixed-folder registration and progress")
    parser.add_argument("--start-only", action="store_true", help="Capture populated Models Start, add choices and expert browse")
    parser.add_argument("--combined-import-only", action="store_true", help="Capture synthetic combined import source and saved-folder prerequisites")
    parser.add_argument("--saved-review-only", action="store_true", help="Capture saved file review, explicit recheck and remaining held work")
    parser.add_argument("--detection-only", action="store_true", help="Capture only synthetic model suggestions, duplicates and version evidence")
    parser.add_argument("--relocation-only", action="store_true", help="Capture only synthetic reviewed model moves and recovery")
    parser.add_argument("--resource-browser-only", action="store_true", help="Capture only the synthetic shared resource browser")
    parser.add_argument("--cache-only", action="store_true", help="Capture synthetic preparation, pins, cleanup and recovery")
    parser.add_argument("--companions-only", action="store_true", help="Capture synthetic required resources, acquisition and preparation")
    parser.add_argument("--swarm-import-only", action="store_true", help="Capture synthetic reviewed Swarm metadata import")
    parser.add_argument("--swarm-onboarding-only", action="store_true", help="Capture connected synthetic Swarm favorites, appearance and metadata")
    parser.add_argument("--lineage-only", action="store_true", help="Capture the bounded lineage inspection journey only")
    parser.add_argument("--folder-discovery-only", action="store_true", help="Capture only the synthetic known-folder workflow")
    parser.add_argument("--copy-recovery-only", action="store_true", help="Capture only synthetic exact-copy recovery")
    parser.add_argument("--knowledge-recovery-only", action="store_true", help="Capture only synthetic knowledge-update recovery")
    args = parser.parse_args()
    from tools.test_evidence import claim_output_directory, build_test_evidence, file_sha256
    output = claim_output_directory(args.output)
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["TAG_MANAGER_UI_TEST"] = "1"
    os.environ["TAG_MANAGER_UI_TEST_USER_DATA_DIR"] = str(output / "profile")
    os.environ["TAG_MANAGER_UI_TEST_CACHE_DIR"] = str(output / "cache")
    import qt_visual_test as visual
    visual.OUTPUT = output
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtWidgets import QApplication
    from core.background_jobs import BackgroundJobManager
    from core.model_resource_registry import ModelResourceRegistry
    from core.model_workspace import ModelWorkspace
    from core.model_workflow_guidance import ModelWorkflowGuidanceService, MachineCapabilityProfile
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    from qt_app.model_selector_dialog import ModelSelectorDialog
    from qt_app.model_workflow_guidance_dialog import ModelWorkflowGuidanceDialog
    from qt_app.theme import APP_STYLESHEET, apply_theme
    from version import VERSION
    app = QApplication([]); app.setStyle("Fusion"); app.setStyleSheet(APP_STYLESHEET)
    for name in ("segoeui.ttf", "segoeuib.ttf"):
        font = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / name
        if QFontDatabase.addApplicationFont(str(font)) < 0: raise RuntimeError("Missing supported rendering font")
    app.setFont(QFont("Segoe UI", 10))
    jobs = BackgroundJobManager()
    registry = ModelResourceRegistry(output / "profile" / "models.json")
    if args.saved_review_only:
        try:
            views = capture_saved_review_views(app, visual, output, jobs, registry)
        finally:
            jobs.shutdown()
        report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), scope="model-saved-file-review",
            views=views, status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": report["status"], "views": len(views), "issues": {view["name"]: view["issues"] for view in views if view["issues"]}}))
        return 0 if report["status"] == "passed" else 1
    if args.start_only or args.registration_only or args.combined_import_only or args.detection_only or args.relocation_only or args.resource_browser_only or args.cache_only or args.companions_only or args.swarm_import_only or args.swarm_onboarding_only:
        try:
            capture = capture_start_views if args.start_only else capture_swarm_onboarding_views if args.swarm_onboarding_only else capture_swarm_import_views if args.swarm_import_only else capture_combined_import_views if args.combined_import_only else capture_companion_views if args.companions_only else capture_cache_views if args.cache_only else capture_resource_browser_views if args.resource_browser_only else capture_relocation_views if args.relocation_only else capture_detection_views if args.detection_only else capture_registration_views
            views = capture(app, visual, output, jobs, registry)
        finally:
            jobs.shutdown()
        report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), scope="models-goal-start" if args.start_only else "swarm-onboarding" if args.swarm_onboarding_only else "swarm-model-metadata-import" if args.swarm_import_only else "model-combined-import" if args.combined_import_only else "model-companions" if args.companions_only else "model-cache" if args.cache_only else "shared-resource-browser" if args.resource_browser_only else "model-file-relocation" if args.relocation_only else "model-file-detection" if args.detection_only else "model-folder-registration",
            views=views, status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": report["status"], "views": len(views), "issues": {view["name"]: view["issues"] for view in views if view["issues"]}}))
        return 0 if report["status"] == "passed" else 1
    if args.knowledge_recovery_only:
        views = capture_knowledge_recovery_views(app, visual, output)
        jobs.shutdown()
        report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), scope="model-knowledge-update-recovery",
            views=views, status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": report["status"], "views": len(views),
            "issues": {view["name"]: view["issues"] for view in views if view["issues"]}}, indent=2))
        return 0 if report["status"] == "passed" else 1
    if args.copy_recovery_only:
        views = capture_copy_recovery_views(app, visual, output, jobs, registry)
        jobs.shutdown()
        report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), scope="exact-model-copy-recovery",
            views=views, status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": report["status"], "views": len(views),
            "issues": {view["name"]: view["issues"] for view in views if view["issues"]}}, indent=2))
        return 0 if report["status"] == "passed" else 1
    if args.folder_discovery_only:
        views = capture_folder_discovery_views(app, visual, output, jobs, registry)
        jobs.shutdown()
        report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), scope="known-model-folder-review",
            views=views, status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": report["status"], "views": len(views),
            "issues": {view["name"]: view["issues"] for view in views if view["issues"]}}, indent=2))
        return 0 if report["status"] == "passed" else 1
    if args.lineage_only:
        views = capture_lineage_views(app, visual, output, jobs, registry)
        jobs.shutdown()
        report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), scope="model-lineage-inspection",
            views=views, status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": report["status"], "views": len(views),
            "issues": {view["name"]: view["issues"] for view in views if view["issues"]}}, indent=2))
        return 0 if report["status"] == "passed" else 1
    views = []
    def wait(predicate):
        deadline = time.monotonic() + 10
        while not predicate() and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.005)
        if not predicate(): raise RuntimeError("Synthetic view did not settle")
    dialog = ModelWorkspaceDialog(registry, jobs)
    dialog.show(); wait(lambda: dialog._task is None and hasattr(dialog, "_settings_snapshot"))
    views.append(visual.capture(app, dialog, "models_empty", 1050, 850))
    root = output / "synthetic-models"; root.mkdir()
    header = json.dumps({"w": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}).encode()
    content = len(header).to_bytes(8, "little") + header + b"1234"
    for name in ("example-base", "second-tool-copy"): (root / (name + ".safetensors")).write_bytes(content)
    dialog.preview_folder(root); wait(lambda: dialog._task is None)
    views.append(visual.capture(app, dialog, "models_index_preview", 1050, 850))
    dialog.family.setText("SDXL"); dialog.role.setCurrentText("checkpoint")
    dialog.assign_folder_button.click(); dialog.select_page_button.click(); confirm_checked_files(dialog)
    wait(lambda: dialog._task is None and dialog.models.topLevelItemCount() == 1)
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    views.append(visual.capture(app, dialog, "models_duplicate_lineage", 1050, 850))
    dialog._provider_loaded({"provider": "civitai", "state": "available", "currentness": "stale",
        "source": {"retrieved_at": "2026-09-14T12:00:00Z"}, "items": [{
        "model_name": "Synthetic Example", "version_name": "Reviewed version 2", "version_id": 2,
        "creator": "Fixture author", "role": "LORA", "base_model": "SDXL 1.0",
        "content_rating": {"nsfw": False}, "terms": {"allowDerivatives": True}, "license": "Synthetic test terms",
        "trigger_words": ["example_style"], "description": "An attributed synthetic model listing. Compatibility and output quality are unverified.",
        "files": [{"name": "example.safetensors", "size_bytes": len(content), "sha256": "a" * 64,
        "hash_scope": "full_file", "download_url": "https://civitai.com/api/download/models/2"}]}]})
    dialog.tabs.setCurrentIndex(2)
    views.append(visual.capture(app, dialog, "models_provider_stale", 1050, 850))
    dialog.tabs.setCurrentIndex(3)
    views.append(visual.capture(app, dialog, "models_setup_locations", 1050, 850))
    dialog.reject()
    selector = ModelSelectorDialog(registry, jobs, role="", allow_manage=False,
        required_roles=("checkpoint", "text_encoder"))
    selector.show(); wait(lambda: selector._task is None and bool(selector._rows))
    selector.models.setCurrentItem(selector.models.topLevelItem(0))
    views.append(visual.capture(app, selector, "model_selector_companions", 960, 760))
    selector.search.setText("No matching synthetic resource")
    wait(lambda: selector._task is None)
    views.append(visual.capture(app, selector, "model_selector_empty_filter", 960, 760))
    selector.reject()
    from types import SimpleNamespace
    from core.model_resource_registry import inspect_model_resource
    browser_registry = ModelResourceRegistry(output / "profile" / "browser-models.json")
    browser_settings = SimpleNamespace(ai_models_directory=str(root))
    apply_theme(app, "dark")
    selector = ModelSelectorDialog(browser_registry, jobs, role="", settings=browser_settings)
    selector.show(); wait(lambda: selector._task is None)
    views.append(visual.capture(app, selector, "model_browser_empty_dark", 1180, 800))
    selector.reject()
    for index, (role, family, name) in enumerate((
        ("checkpoint", "SDXL", "Watercolor Base"), ("checkpoint", "Anima", "Illustration Base"),
        ("lora", "SDXL", "Soft Lighting"), ("lora", "Anima", "Detailed Ink"),
        ("vae", "SDXL", "SDXL Color Decoder"), ("checkpoint", "Flux", "A deliberately long model name to exercise card elision and readable details"),
    )):
        folder = root / role / family; folder.mkdir(parents=True, exist_ok=True)
        metadata = {"modelspec.title": name, "modelspec.author": "Synthetic example author",
            "modelspec.description": "A synthetic model description for browser review. No model was loaded or executed.",
            "modelspec.resolution": "1024x1024"}
        rich_header = json.dumps({"__metadata__": metadata,
            "w": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}).encode()
        path = folder / f"example-{index}.safetensors"
        path.write_bytes(len(rich_header).to_bytes(8, "little") + rich_header + b"1234")
        identity = browser_registry.register(inspect_model_resource(path), role=role, family=family,
            expected_registry=browser_registry.snapshot()[1])
        from core.model_selection import ModelSelectionService
        ModelSelectionService(browser_registry).save_preferences(identity, display_name=name, favorite=index == 0,
            expected_registry=browser_registry.snapshot()[1])
    selector = ModelSelectorDialog(browser_registry, jobs, role="", settings=browser_settings)
    selector.show(); wait(lambda: selector._task is None)
    selector.models.setCurrentItem(selector.models.topLevelItem(0))
    views.append(visual.capture(app, selector, "model_browser_cards_dark", 1180, 800))
    apply_theme(app, "light")
    views.append(visual.capture(app, selector, "model_browser_cards_light", 1180, 800))
    apply_theme(app, "dark")
    selector.browser.view_mode.setCurrentIndex(selector.browser.view_mode.findData("list"))
    views.append(visual.capture(app, selector, "model_browser_list_dark", 1180, 800))
    selector.browser.view_mode.setCurrentIndex(0)
    # Choose a folder using only the browser's projected tree, not filesystem IO.
    folder_items = [selector.browser.folders.topLevelItem(i) for i in range(selector.browser.folders.topLevelItemCount())]
    while folder_items:
        folder_item = folder_items.pop()
        if folder_item.text(0).startswith("checkpoint "):
            selector.browser.folders.setCurrentItem(folder_item)
            break
        folder_items.extend(folder_item.child(i) for i in range(folder_item.childCount()))
    views.append(visual.capture(app, selector, "model_browser_folder_dark", 1180, 800))
    selector.browser.reset_filters()
    selector.role_tabs.setCurrentIndex(2)
    wait(lambda: selector._task is None)
    views.append(visual.capture(app, selector, "model_browser_loras", 1180, 800))
    selector.models.setCurrentItem(selector.models.topLevelItem(0))
    selector.show_identity.setChecked(True)
    views.append(visual.capture(app, selector, "model_browser_exact_details", 1180, 800))
    selector.show_identity.setChecked(False)
    unavailable_id = selector._current_row().resource_id
    unavailable_snapshot, unavailable_revision = browser_registry.snapshot()
    unavailable_snapshot["resources"][unavailable_id]["locations"] = []
    browser_registry._save(unavailable_snapshot, unavailable_revision)
    selector._load(); wait(lambda: selector._task is None)
    views.append(visual.capture(app, selector, "model_browser_unavailable", 1180, 800))
    selector.reject()
    from types import SimpleNamespace
    from core.ai_interrogation import WD_EVA02_MODEL, MODEL_ACQUISITIONS, MODEL_INSTALLATION_MANIFEST
    from core.managed_model_identity import InstalledComponentModelSource
    managed_settings = SimpleNamespace(ai_models_directory=str(output / "managed-models"))
    managed_source = InstalledComponentModelSource(managed_settings)
    managed_root = managed_source.target(WD_EVA02_MODEL); managed_root.mkdir(parents=True)
    (managed_root / "model.onnx").write_bytes(b"synthetic visual fixture")
    (managed_root / "selected_tags.csv").write_text("name,category\nfixture,0\n", encoding="utf-8")
    (managed_root / MODEL_INSTALLATION_MANIFEST).write_text(json.dumps({"model_id": WD_EVA02_MODEL,
        "revision": MODEL_ACQUISITIONS[WD_EVA02_MODEL].revision}), encoding="utf-8")
    selector = ModelSelectorDialog(registry, jobs, role="tagger", settings=managed_settings)
    selector.show(); wait(lambda: selector._task is None)
    selector.managed_models.setCurrentIndex(selector.managed_models.findData(WD_EVA02_MODEL))
    selector.preview_pack_button.click(); wait(lambda: selector._task is None)
    views.append(visual.capture(app, selector, "managed_pack_preview", 980, 760))
    selector.register_pack_button.click(); wait(lambda: selector._task is None and bool(selector._rows))
    selector.models.setCurrentItem(selector.models.topLevelItem(0))
    views.append(visual.capture(app, selector, "managed_pack_selected", 980, 760))
    selector.reject()
    machine = MachineCapabilityProfile(cpu_threads=16, ram_gib=64, gpu_name="Synthetic GPU", gpu_backend="cuda", gpu_vram_gib=24, free_storage_gib=100)
    guidance = ModelWorkflowGuidanceDialog(ModelWorkflowGuidanceService(), machine, image_count=20)
    guidance.goal.setText("Teach a character across varied settings")
    guidance.show(); guidance.build_preview()
    views.append(visual.capture(app, guidance, "guidance_manual_plan", 920, 780))
    guidance.target.setCurrentIndex(guidance.target.findData("circlestone-labs/anima-base-v1.0")); guidance.build_preview()
    guidance.tabs.setCurrentIndex(1)
    views.append(visual.capture(app, guidance, "guidance_anima_profile", 920, 780))
    guidance.tabs.setCurrentIndex(next(i for i in range(guidance.tabs.count()) if guidance.tabs.tabText(i) == "Expert Settings")); guidance.batch_size.setValue(2)
    views.append(visual.capture(app, guidance, "guidance_expert_override", 920, 780))
    guidance.tabs.setCurrentIndex(next(i for i in range(guidance.tabs.count()) if guidance.tabs.tabText(i).replace("&&", "&") == "Sources & Updates"))
    views.append(visual.capture(app, guidance, "guidance_sources_updates", 920, 780))
    guidance.reject()
    generation_guidance = ModelWorkflowGuidanceDialog(ModelWorkflowGuidanceService(), machine,
        workflow_kind="generation", allow_workflow_switch=False, registry=registry, jobs=jobs)
    generation_guidance.goal.setText("Create a new image with an existing SDXL model")
    generation_guidance.show(); generation_guidance.build_preview()
    views.append(visual.capture(app, generation_guidance, "generation_guidance_unavailable", 960, 850))
    generation_guidance.tabs.setCurrentIndex(next(i for i in range(generation_guidance.tabs.count()) if generation_guidance.tabs.tabText(i) == "Generation Preview"))
    views.append(visual.capture(app, generation_guidance, "generation_guidance_configuration", 960, 850))
    generation_guidance.reject(); jobs.shutdown()
    report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), scope="models-and-guidance",
                  baseline_sha256=file_sha256(ROOT / "data/model_workflow_baseline.json"), views=views,
                  status="passed" if not any(v["issues"] for v in views) else "needs_layout_review")
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "views": len(views), "issues": {v["name"]: v["issues"] for v in views if v["issues"]}}, indent=2))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
