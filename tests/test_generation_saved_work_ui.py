"""Synthetic named saved-work browser interactions and cancellation."""
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QDialog, QPushButton

from core.generation_experiments import build_experiment, save_experiment
from core.generation_planning import GenerationPlan, load_plan, save_plan
from core.generation_recipes import make_recipe, save_recipe
from qt_app import generation_saved_work_dialog as module


def test_setup_export_review_defaults_to_no_prompt_sharing_and_has_native_recovery(qt_test_scope):
    from core.generation_recipes import make_manual_recipe
    recipe = make_manual_recipe("Private portrait", [{"kind": "other", "text": "silver hair"}], settings={"steps": 24})
    dialog = qt_test_scope.show(module.SetupExportReviewDialog({"recipe": recipe}))
    assert not dialog.include_prompts.isChecked()
    assert "silver hair" not in dialog.details.toPlainText()
    dialog.format.setCurrentIndex(1)
    assert dialog.export_button.isEnabled()
    assert "does not select models" in dialog.scope.text()
    dialog.include_prompts.click()
    assert "silver hair" in dialog.details.toPlainText()
    recipe["settings"]["vae"] = ""
    dialog.refresh_preview()
    assert not dialog.export_button.isEnabled()
    assert "CollectiGen JSON" in dialog.status.text()
    dialog.format.setCurrentIndex(0)
    assert dialog.export_button.isEnabled()


class Signals(QObject):
    complete = Signal(object)
    failed = Signal(str)
    cancelled = Signal()


class ImmediateTask:
    def __init__(self, _jobs, _name, work, **_kwargs):
        self.work = work
        self.signals = Signals()
        self.job_id = "task-1"

    def start(self):
        try: self.signals.complete.emit(self.work(None))
        except Exception as exc: self.signals.failed.emit(str(exc))


class HangingTask(ImmediateTask):
    def start(self): pass


def test_collection_shared_views_require_explicit_open_and_keep_future_export(qt_test_scope, tmp_path, monkeypatch):
    from core.generation_prompt_templates import PromptPreset
    from core.generation_saved_work import PromptPresetCollection
    monkeypatch.setattr(module, "CoordinatedCallTask", ImmediateTask)
    store = PromptPresetCollection(tmp_path)
    for identity, version in (("ready", 1), ("future", 99)):
        value = PromptPreset.from_dict({"schema_version": version, "preset_id": identity,
            "name": "Portrait/" + identity, "positive_prompt": "soft light", "negative_prompt": "", "settings": {}})
        store.apply(store.preview_save(value), confirmed=True)
    settings = SimpleNamespace(resource_browser_views={})
    dialog = module.SavedGenerationWorkDialog(SimpleNamespace(cancel=lambda _id: None), tmp_path, "prompt_presets", settings=settings)
    assert dialog.settings is settings and dialog.preset_browser.settings is settings
    dialog.preset_browser.select_resource(str(store._path("ready")))
    for mode in ("cards", "thumbnails", "list", "details"):
        browser = dialog.preset_browser.browser
        browser.view_mode.setCurrentIndex(browser.view_mode.findData(mode))
        assert dialog.open_button.isEnabled() and dialog.export_button.isEnabled()
        assert dialog.result() != QDialog.Accepted
    dialog.preset_browser.select_resource(str(store._path("future")))
    assert not dialog.open_button.isEnabled() and dialog.export_button.isEnabled()
    assert "this page" in dialog.preset_browser.browser.summary.text()
    dialog.preset_browser.select_resource(str(store._path("ready")))
    dialog.open_button.click()
    assert dialog.selected_path == str(store._path("ready")) and dialog.result() == QDialog.Accepted


def _items(root):
    group = build_experiment(GenerationPlan.create(None).revise({"seed": 7}),
        axis="seed", values=(8, 9), name="Composition study")
    groups = root / "experiments"; groups.mkdir(parents=True)
    group_path = groups / (group["id"] + ".json")
    save_experiment(group_path, group)
    (groups / "broken.json").write_text("broken", encoding="utf-8")
    recipe = make_recipe("Portrait setup", GenerationPlan.create(None).revise({
        "model": "synthetic.safetensors", "model_hash": "a" * 64}))
    recipes = root / "recipes"; recipes.mkdir()
    recipe_path = recipes / "portrait.json"; save_recipe(recipe_path, recipe)
    return group_path, recipe_path


def test_named_browser_opens_only_valid_selected_work(qt_test_scope, tmp_path, monkeypatch):
    monkeypatch.setattr(module, "CoordinatedCallTask", ImmediateTask)
    group_path, recipe_path = _items(tmp_path)
    jobs = SimpleNamespace(cancel=lambda _id: None)
    groups = module.SavedGenerationWorkDialog(jobs, tmp_path, "groups")
    assert groups.tree.topLevelItemCount() == 2
    invalid = next(groups.tree.topLevelItem(i) for i in range(2)
                   if "Unavailable" in groups.tree.topLevelItem(i).text(0))
    invalid.setSelected(True)
    assert not groups.open_button.isEnabled()
    groups.open_selected()
    assert groups.result() != QDialog.Accepted
    good = next(groups.tree.topLevelItem(i) for i in range(2)
                if groups.tree.topLevelItem(i).text(0) == "Composition study")
    groups.tree.clearSelection()
    good.setSelected(True)
    assert groups.open_button.isEnabled()
    groups.open_selected()
    assert groups.result() == QDialog.Accepted
    assert groups.selected_path == str(group_path)
    recipes = module.SavedGenerationWorkDialog(jobs, tmp_path, "recipes")
    assert recipes.tree.topLevelItem(0).text(0) == "Portrait setup"
    recipes.tree.topLevelItem(0).setSelected(True)
    recipes.open_selected()
    assert recipes.selected_path == str(recipe_path)


def test_saved_setup_landing_choice_keeps_management_out_of_the_first_decision(
    qt_test_scope, tmp_path, monkeypatch,
):
    monkeypatch.setattr(module, "CoordinatedCallTask", ImmediateTask)
    jobs = SimpleNamespace(cancel=lambda _id: None)
    empty = module.SavedGenerationWorkDialog(
        jobs, tmp_path / "empty", "recipes", selection_only=True,
    )
    assert "No saved Generation Setups" in empty.status.text()
    assert not empty.open_button.isEnabled()
    assert empty.create_setup_button.isEnabled()
    assert empty.import_button.isHidden() and empty.export_button.isHidden()
    assert empty.swarm_setup_button.isHidden()
    empty.create_setup()
    assert empty.result() == QDialog.Accepted
    assert empty.requested_action == "create" and empty.selected_path is None

    _, recipe_path = _items(tmp_path)
    browser = module.SavedGenerationWorkDialog(
        jobs, tmp_path, "recipes", selection_only=True,
    )
    assert browser.open_button.text() == "Review in New Image…"
    browser.tree.topLevelItem(0).setSelected(True)
    browser.open_selected()
    assert browser.result() == QDialog.Accepted
    assert browser.selected_path == str(recipe_path)


def test_saved_draft_browser_agrees_with_exact_saved_checkpoint(qt_test_scope, tmp_path, monkeypatch):
    from core.annotation import GenerationResource
    import os
    from pathlib import Path
    monkeypatch.setattr(module, "CoordinatedCallTask", ImmediateTask)
    digest = "c" * 64
    identity = "sha256:" + digest
    resource = GenerationResource(id=identity, role="checkpoint", name="Registered Checkpoint",
        hashes={"sha256": digest}, compatibility=["SDXL"])
    label = "My SDXL checkpoint"
    plan = GenerationPlan.create(None).revise({"model_hash": digest,
        "resources": [resource.to_dict()], "target_context": {"resource_display_labels": [
            {"resource_id": identity, "role": "checkpoint", "family": "SDXL", "label": label}]}})
    draft = tmp_path / "drafts" / "chosen-model.json"
    save_plan(draft, plan)
    browser = module.SavedGenerationWorkDialog(SimpleNamespace(cancel=lambda _id: None), tmp_path, "drafts")
    assert browser.tree.topLevelItemCount() == 1
    assert browser.tree.topLevelItem(0).text(1) == "Resume request · " + label
    capture_root = os.environ.get("COLLECTIGEN_SAVED_DRAFT_BROWSER_CAPTURE_DIR")
    if capture_root:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            qt_test_scope.app.setFont(QFont("Segoe UI", 10))
        apply_theme(qt_test_scope.app, "dark", False)
        output = Path(capture_root)
        output.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr(visual, "OUTPUT", output)
        qt_test_scope.show(browser)
        report = visual.capture(qt_test_scope.app, browser, "exact_checkpoint_draft", 1220, 850)
        assert not report["issues"]
    browser.tree.topLevelItem(0).setSelected(True)
    browser.open_button.click()
    assert browser.selected_path == str(draft) and browser.result() == QDialog.Accepted
    assert load_plan(browser.selected_path).request.model_hash == digest


def test_browser_import_export_and_shutdown_drain(qt_test_scope, tmp_path, monkeypatch):
    monkeypatch.setattr(module, "CoordinatedCallTask", ImmediateTask)
    source_root = tmp_path / "source"; target_root = tmp_path / "target"
    group_path, _recipe_path = _items(source_root)
    jobs = SimpleNamespace(cancel=lambda _id: None)
    browser = module.SavedGenerationWorkDialog(jobs, target_root, "groups")
    monkeypatch.setattr(module.QFileDialog, "getOpenFileName", lambda *_args: (str(group_path), ""))
    browser.import_file()
    assert browser.tree.topLevelItem(0).text(0) == "Composition study"
    browser.tree.topLevelItem(0).setSelected(True)
    exported = tmp_path / "exported.json"
    monkeypatch.setattr(module.QFileDialog, "getSaveFileName", lambda *_args, **_kwargs: (str(exported), ""))
    browser.export_selected()
    assert exported.is_file()
    monkeypatch.setattr(module, "CoordinatedCallTask", HangingTask)
    hanging = module.SavedGenerationWorkDialog(jobs, tmp_path / "empty", "groups")
    assert hanging.has_active_background_work()
    signals = []
    hanging.background_work_finished.connect(lambda: signals.append("finished"))
    assert hanging.request_background_shutdown()
    hanging._task.signals.cancelled.emit()
    assert not hanging.has_active_background_work()
    assert signals == ["finished"]


def test_folder_paging_and_explicit_search_reach_late_items(qt_test_scope, tmp_path, monkeypatch):
    monkeypatch.setattr(module, "CoordinatedCallTask", ImmediateTask)
    groups = tmp_path / "experiments"; groups.mkdir()
    for number in range(270):
        (groups / f"saved-{number:03}.json").write_text("invalid", encoding="utf-8")
    target = groups / "needle-older.json"
    target.write_text("invalid", encoding="utf-8")
    browser = module.SavedGenerationWorkDialog(SimpleNamespace(cancel=lambda _id: None), tmp_path, "groups")
    seen = set()
    while True:
        assert browser.tree.topLevelItemCount() <= 40
        seen.update(browser.tree.topLevelItem(i).data(0, 256)
                    for i in range(browser.tree.topLevelItemCount()))
        if not browser.next_button.isEnabled():
            break
        browser.next_page()
    assert len(seen) == 271 and str(target) in seen
    browser.search.setText("needle")
    assert not browser.next_button.isEnabled()
    browser.search_button.click()
    found = []
    while True:
        found.extend(browser.tree.topLevelItem(i).data(0, 256)
                     for i in range(browser.tree.topLevelItemCount()))
        if not browser.next_button.isEnabled():
            break
        browser.next_page()
    assert found == [str(target)]


def test_failed_or_cancelled_page_retains_prior_rows_and_import_restarts(qt_test_scope, tmp_path, monkeypatch):
    monkeypatch.setattr(module, "CoordinatedCallTask", ImmediateTask)
    groups = tmp_path / "experiments"; groups.mkdir()
    for number in range(45):
        (groups / f"saved-{number:03}.json").write_text("invalid", encoding="utf-8")
    source_root = tmp_path / "source"
    source, _recipe = _items(source_root)
    jobs = SimpleNamespace(cancel=lambda _id: None)
    browser = module.SavedGenerationWorkDialog(jobs, tmp_path, "groups")
    first_rows = [browser.tree.topLevelItem(i).data(0, 256) for i in range(browser.tree.topLevelItemCount())]
    monkeypatch.setattr(module, "CoordinatedCallTask", HangingTask)
    browser.next_page()
    assert browser.has_active_background_work()
    assert browser._offset == 0 and browser._previous_offsets == []
    browser._task.signals.failed.emit("Synthetic page read failed")
    assert not browser.has_active_background_work()
    assert [browser.tree.topLevelItem(i).data(0, 256) for i in range(browser.tree.topLevelItemCount())] == first_rows
    browser.next_page()
    browser.cancel_loading()
    browser._task.signals.cancelled.emit()
    assert browser._offset == 0 and browser._previous_offsets == []
    monkeypatch.setattr(module, "CoordinatedCallTask", ImmediateTask)
    browser.next_page()
    assert browser._offset > 0 and browser._previous_offsets == [0]
    browser.search.setText("no match")
    monkeypatch.setattr(module.QFileDialog, "getOpenFileName", lambda *_args: (str(source), ""))
    browser.import_file()
    assert browser._offset == 0 and browser._previous_offsets == []
    assert browser.search.text() == ""


def test_draft_browser_opens_canonical_plan_without_execution(qt_test_scope, tmp_path, monkeypatch):
    monkeypatch.setattr(module, "CoordinatedCallTask", ImmediateTask)
    draft = tmp_path / "drafts" / "one.json"
    save_plan(draft, GenerationPlan.create(None).revise({"positive_prompt": "synthetic draft"}))
    browser = module.SavedGenerationWorkDialog(SimpleNamespace(cancel=lambda _id: None), tmp_path, "drafts")
    assert browser.tree.topLevelItemCount() == 1
    browser.tree.topLevelItem(0).setSelected(True)
    browser.open_selected()
    assert browser.selected_path == str(draft)
    assert load_plan(browser.selected_path).request.positive_prompt == "synthetic draft"


def test_draft_browser_exports_one_file_and_imports_it_in_another_workspace(
    qt_test_scope, tmp_path, monkeypatch,
):
    monkeypatch.setattr(module, "CoordinatedCallTask", ImmediateTask)
    jobs = SimpleNamespace(cancel=lambda _id: None)
    source = tmp_path / "source"
    draft = source / "drafts" / "original.json"
    plan = GenerationPlan.create(None).revise({"positive_prompt": "synthetic draft", "seed": 42123})
    save_plan(draft, plan)
    original = draft.read_bytes()
    transfer = tmp_path / "transfer"
    transfer.mkdir()
    exported = transfer / "portable.json"
    browser = qt_test_scope.show(module.SavedGenerationWorkDialog(jobs, source, "drafts"))
    browser.tree.topLevelItem(0).setSelected(True)
    def choose_export(*_args, options):
        assert options == module.QFileDialog.DontConfirmOverwrite
        return str(exported), ""

    monkeypatch.setattr(module.QFileDialog, "getSaveFileName", choose_export)
    browser.export_button.click()
    assert browser.status.text() == "Selected item exported and verified."
    assert list(transfer.iterdir()) == [exported]
    exported_bytes = exported.read_bytes()
    browser.export_button.click()
    assert "existing file is preserved" in browser.status.text()
    assert exported.read_bytes() == exported_bytes

    recipient_root = tmp_path / "recipient"
    existing = recipient_root / "drafts" / "existing.json"
    save_plan(existing, plan)
    existing_bytes = existing.read_bytes()
    recipient = qt_test_scope.show(module.SavedGenerationWorkDialog(jobs, recipient_root, "drafts"))
    recipient.tree.setCurrentItem(recipient.tree.topLevelItem(0))
    monkeypatch.setattr(module.QFileDialog, "getOpenFileName", lambda *_args: ("", ""))
    recipient.import_button.click()
    assert recipient.tree.topLevelItemCount() == 1
    assert recipient.tree.currentItem() is recipient.tree.topLevelItem(0)

    monkeypatch.setattr(module.QFileDialog, "getOpenFileName", lambda *_args: (str(exported), ""))
    recipient.import_button.click()
    assert recipient.tree.topLevelItemCount() == 2
    assert recipient.selected_path is None
    assert recipient.status.text() == "Draft imported and selected. Choose Open Selected to open it."
    assert recipient.open_button.isEnabled()
    recipient.open_button.click()
    assert recipient.selected_path != str(existing)
    assert load_plan(recipient.selected_path).digest == plan.digest
    assert existing.read_bytes() == existing_bytes
    assert draft.read_bytes() == original


def test_draft_export_picker_refuses_changed_source_until_refresh(qt_test_scope, tmp_path, monkeypatch):
    monkeypatch.setattr(module, "CoordinatedCallTask", ImmediateTask)
    jobs = SimpleNamespace(cancel=lambda _id: None)
    storage = tmp_path / "workspace"
    source = storage / "drafts" / "selected.json"
    original = GenerationPlan.create(None).revise({"positive_prompt": "original synthetic draft"})
    digest = save_plan(source, original)
    replacement = original.revise({"positive_prompt": "replacement synthetic draft"})
    destination = tmp_path / "export.json"

    browser = qt_test_scope.show(module.SavedGenerationWorkDialog(jobs, storage, "drafts"))
    browser.tree.setCurrentItem(browser.tree.topLevelItem(0))

    def choose_after_replacement(*_args, **_kwargs):
        save_plan(source, replacement, expected_digest=digest)
        return str(destination), ""

    monkeypatch.setattr(module.QFileDialog, "getSaveFileName", choose_after_replacement)
    browser.export_button.click()
    assert "Refresh the list and choose it again" in browser.status.text()
    assert not destination.exists()
    source_bytes = source.read_bytes()

    browser.refresh_button.click()
    browser.tree.setCurrentItem(browser.tree.topLevelItem(0))
    monkeypatch.setattr(module.QFileDialog, "getSaveFileName",
                        lambda *_args, **_kwargs: (str(destination), ""))
    browser.export_button.click()
    assert browser.status.text() == "Selected item exported and verified."
    assert load_plan(destination).digest == replacement.digest
    assert source.read_bytes() == source_bytes
    assert browser.close()


def test_resume_draft_browser_has_empty_create_and_exact_selection(qt_test_scope, tmp_path, monkeypatch):
    monkeypatch.setattr(module, "CoordinatedCallTask", ImmediateTask)
    jobs = SimpleNamespace(cancel=lambda _id: None)
    empty = module.SavedGenerationWorkDialog(jobs, tmp_path, "drafts", selection_only=True)
    assert empty.tree.topLevelItemCount() == 0
    assert "Start New Image" in empty.status.text()
    assert not empty.open_button.isEnabled()
    assert not empty.import_button.isVisible() and not empty.export_button.isVisible()
    empty.create_setup_button.click()
    assert empty.requested_action == "create" and empty.selected_path is None
    draft = tmp_path / "drafts" / "one.json"
    save_plan(draft, GenerationPlan.create(None).revise({"positive_prompt": "synthetic draft"}))
    browser = module.SavedGenerationWorkDialog(jobs, tmp_path, "drafts", selection_only=True)
    browser.tree.topLevelItem(0).setSelected(True)
    browser.open_button.click()
    assert browser.selected_path == str(draft)
    assert browser.selected_digest


def test_changed_import_details_hold_without_blocking_saved_setup(qt_test_scope, tmp_path, monkeypatch):
    import json
    from core.generation_recipes import make_manual_recipe
    from core.generation_saved_work import save_named_recipe
    from core.swarm_setup_file_import import read_swarm_setup_file, selected_swarm_setup_evidence

    monkeypatch.setattr(module, "CoordinatedCallTask", ImmediateTask)
    source = tmp_path / "source.json"
    source.write_text(json.dumps({"Portrait": {"title": "Portrait",
        "param_map": {"prompt": "synthetic style", "model": "unbound.safetensors"}}}),
        encoding="utf-8")
    evidence = selected_swarm_setup_evidence(read_swarm_setup_file(source), "Portrait")
    recipe = make_manual_recipe("Portrait", [{"kind": "style", "text": "authored style"}])
    saved = save_named_recipe(tmp_path, recipe, operation_id="c" * 32,
                              import_evidence=evidence)
    record = tmp_path / "recipe_import_evidence" / saved.name
    record.write_text("{corrupted", encoding="utf-8")
    browser = qt_test_scope.show(module.SavedGenerationWorkDialog(
        SimpleNamespace(cancel=lambda _id: None), tmp_path, "recipes", selection_only=True))
    browser.tree.topLevelItem(0).setSelected(True)
    assert browser.import_details_button.isVisible()
    browser.import_details_button.click()
    assert "details are unavailable" in browser.status.text()
    assert "setup remains usable" in browser.status.text()
    assert browser.open_button.isEnabled()


def test_prompt_collection_empty_create_and_exact_reopen(qt_test_scope, tmp_path, monkeypatch):
    from core.generation_prompt_templates import PromptPreset
    from core.generation_saved_work import PromptPresetCollection
    monkeypatch.setattr(module, "CoordinatedCallTask", ImmediateTask)
    jobs = SimpleNamespace(cancel=lambda _id: None)
    empty = module.SavedGenerationWorkDialog(jobs, tmp_path, "prompt_presets")
    assert empty.create_button.isEnabled() and "Create New Preset" in empty.status.text()
    empty.create_button.click()
    assert empty.requested_action == "create" and empty.selected_path is None
    collection = PromptPresetCollection(tmp_path)
    preset = PromptPreset("portrait", "Portrait", "soft light", "")
    collection.apply(collection.preview_save(preset), confirmed=True)
    browser = module.SavedGenerationWorkDialog(jobs, tmp_path, "prompt_presets")
    assert browser.tree.topLevelItem(0).text(0) == "Portrait"
    browser.tree.topLevelItem(0).setSelected(True); browser.open_button.click()
    assert browser.requested_action == "open" and browser.selected_path.endswith("portrait.json")


@pytest.mark.parametrize("close_during_recovery", [False, True])
def test_prompt_collection_recovery_entry_uses_bounded_core_projection(
        qt_test_scope, tmp_path, monkeypatch, close_during_recovery):
    from core.generation_saved_work import PromptPresetCollection

    class RecoveryTask(ImmediateTask):
        def __init__(self, jobs, name, work, **kwargs):
            super().__init__(jobs, name, work, **kwargs)
            self.delayed = close_during_recovery and name == "Reconcile selected preset save"

        def start(self):
            if not self.delayed:
                super().start()

    monkeypatch.setattr(module, "CoordinatedCallTask", RecoveryTask)
    calls = []
    cancellation = []
    monkeypatch.setattr(PromptPresetCollection, "pending_operations", lambda self, item_id=None: [
        {"operation_id": "synthetic-operation", "item_id": "preset", "state": "recovery_required", "summary": "Interrupted save"}])
    def recover(self, operation_id, *, confirmed=False, cancelled=None):
        if cancelled():
            raise InterruptedError("Cancelled before writing")
        calls.append((operation_id, confirmed))
        return {"state": "not_written"}
    monkeypatch.setattr(PromptPresetCollection, "recover", recover)
    browser = qt_test_scope.show(module.SavedGenerationWorkDialog(
        SimpleNamespace(cancel=cancellation.append), tmp_path, "prompt_presets"))
    browser.recovery_button.click()
    assert browser._recovery_dialog is not None and not calls
    child = browser._recovery_dialog
    child.reconcile_button.click()
    if close_during_recovery:
        task = browser._task
        next(button for button in child.findChildren(QPushButton) if button.text() == "Close").click()
        assert cancellation == [task.job_id]
        ImmediateTask.start(task)
        assert not calls and browser._recovery_dialog is None and browser._task is None
        return
    assert calls == [("synthetic-operation", True)] and browser._recovery_dialog is None


def test_future_collection_item_exports_without_becoming_applicable(qt_test_scope, tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(module, "CoordinatedCallTask", ImmediateTask)
    directory = tmp_path / "prompt_presets"; directory.mkdir()
    future = {"schema_version": 99, "preset_id": "future", "name": "Future retained preset",
        "positive_prompt": "retained", "negative_prompt": "", "settings": {}, "future_rule": {"inert": True}}
    (directory / "future.json").write_text(json.dumps(future), encoding="utf-8")
    browser = module.SavedGenerationWorkDialog(SimpleNamespace(cancel=lambda _id: None), tmp_path, "prompt_presets")
    browser.tree.topLevelItem(0).setSelected(True)
    assert not browser.open_button.isEnabled() and browser.export_button.isEnabled()
    destination = tmp_path / "exported-future.json"
    monkeypatch.setattr(module.QFileDialog, "getSaveFileName", lambda *_args, **_kwargs: (str(destination), ""))
    browser.export_button.click()
    assert json.loads(destination.read_bytes()) == future and browser.selected_path is None
