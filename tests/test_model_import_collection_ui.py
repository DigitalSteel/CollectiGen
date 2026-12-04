"""Import choice collection reuses Models without performing its mutations."""
import hashlib
from types import SimpleNamespace

import pytest

from core.background_jobs import BackgroundJobManager
from core.model_resource_registry import ModelResourceRegistry
from tests.test_model_workspace import model_bytes
from tests.test_model_workspace_ui import wait


@pytest.fixture
def collection(monkeypatch, tmp_path, request, qt_test_scope):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    app = qt_test_scope.app
    jobs = BackgroundJobManager()
    registry = ModelResourceRegistry(tmp_path / "registry.json")
    dialog = ModelWorkspaceDialog(registry, jobs, collect_for_import=getattr(request, "param", True))
    qt_test_scope.show(dialog, size=(dialog.width(), dialog.height()))
    wait(app, lambda: dialog._task is None and hasattr(dialog, "_settings_snapshot"))
    yield SimpleNamespace(app=app, jobs=jobs, registry=registry, dialog=dialog)
    dialog._allow_note_close = True; dialog.reject(); jobs.shutdown(); app.processEvents()


def test_collection_exposes_choice_actions_and_no_unrelated_mutation_controls(collection):
    dialog = collection.dialog
    assert dialog.windowTitle() == "Choose Models for Import Plan"
    assert "does not register, download or move" in dialog.model_context.text()
    assert {command.group for command in dialog._ribbon_commands()} <= {"Local Models", "Provider Evidence"}
    for name in ("save_notes_button", "attach_evidence_button", "recover_download_button", "save_storage_button",
                 "organize_button", "prepare_fast_button", "swarm_onboarding_button"):
        control = getattr(dialog, name)
        assert not control.isEnabled() and control.isHidden(), name
    assert dialog.selected_import_choice is None


def test_single_inspection_returns_exact_choice_without_registration(collection, tmp_path):
    dialog = collection.dialog
    path = tmp_path / "one.safetensors"; path.write_bytes(model_bytes())
    token = collection.registry.snapshot()[1]
    dialog.inspect_path(path); wait(collection.app, lambda: dialog._task is None)
    dialog.role.setCurrentText("lora"); dialog.family.setText("SDXL")
    dialog.use_button.click(); wait(collection.app, lambda: dialog._task is None)
    choice = dialog.selected_import_choice
    assert choice["kind"] == "registration"
    assert choice["review"].selected_paths == (path,)
    assert choice["review"].declarations[0].role == "lora"
    assert collection.registry.snapshot()[1] == token and path.read_bytes() == model_bytes()


def test_folder_selection_returns_mixed_declarations_without_registration(collection, tmp_path):
    from PySide6.QtCore import QTimer
    from core.model_workspace import IndexDeclaration
    dialog = collection.dialog
    folder = tmp_path / "models"; folder.mkdir()
    first = folder / "first.safetensors"; first.write_bytes(model_bytes())
    second = folder / "second.safetensors"; second.write_bytes(model_bytes()[:-1] + b"5")
    token = collection.registry.snapshot()[1]
    dialog.preview_folder(folder); wait(collection.app, lambda: dialog._task is None)
    dialog._folder_assignments = {first: IndexDeclaration(first, "lora", "SDXL"), second: IndexDeclaration(second, "vae", "Anima")}
    dialog._folder_checked = {first, second}; dialog._update_actions()
    def confirm_plan_scope():
        review = dialog._selection_review_dialog
        assert review.confirm_button.text() == "Add 2 Files to Import Plan"
        assert "does not register or move files" in review.summary.text()
        review.confirm_button.click()
    QTimer.singleShot(0, confirm_plan_scope)
    dialog.apply_index_button.click(); wait(collection.app, lambda: dialog._task is None)
    choice = dialog.selected_import_choice
    assert set(choice["review"].selected_paths) == {first, second}
    assert {(row.role, row.family) for row in choice["review"].declarations} == {("lora", "SDXL"), ("vae", "Anima")}
    assert collection.registry.snapshot()[1] == token


def test_download_choice_never_starts_network_or_publication(collection, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    import qt_app.model_workspace_dialog as module
    dialog = collection.dialog
    destination = tmp_path / "new.safetensors"
    token = collection.registry.snapshot()[1]
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(destination), ""))
    monkeypatch.setattr(module, "acquire_model", lambda *_args, **_kwargs: pytest.fail("Choice collection downloaded a model"))
    row = {"provider": "civitai", "version_id": "42", "download_url": "https://civitai.com/api/download/models/42",
        "sha256": hashlib.sha256(model_bytes()).hexdigest(), "size_bytes": len(model_bytes()), "license": "synthetic terms"}
    dialog.download_files.addItem("Synthetic version", row); dialog.download_files.setCurrentIndex(dialog.download_files.count() - 1)
    dialog.role.setCurrentText("vae"); dialog.family.setText("SDXL")
    dialog._preview_download()
    choice = dialog.selected_import_choice
    assert choice["kind"] == "acquisition" and choice["plan"].destination == destination
    assert choice["role"] == "vae" and not destination.exists()
    assert collection.registry.snapshot()[1] == token


def test_cancel_collection_leaves_no_selection_or_registry_change(collection):
    token = collection.registry.snapshot()[1]
    collection.dialog.reject(); collection.app.processEvents()
    assert collection.dialog.selected_import_choice is None
    assert collection.registry.snapshot()[1] == token


def test_saved_unchecked_review_cannot_be_added_before_explicit_recheck(collection, tmp_path):
    dialog = collection.dialog
    folder = tmp_path / "models"; folder.mkdir()
    path = folder / "one.safetensors"; path.write_bytes(model_bytes())
    dialog.preview_folder(folder); wait(collection.app, lambda: dialog._task is None)
    dialog._review_requires_check = True
    dialog._update_actions()
    dialog._apply_index()
    assert dialog.selected_import_choice is None


@pytest.mark.parametrize("collection", [False], indirect=True)
def test_models_launcher_has_one_command_and_reuses_passive_child(collection, monkeypatch):
    import core.swarm_runtime as runtime
    monkeypatch.setattr(runtime, "SwarmRuntimeManager", lambda *_args, **_kwargs: pytest.fail("Passive import launch connected to Swarm"))
    dialog = collection.dialog
    commands = [row for row in dialog.dialog_commands.commands if row.key == "models.import_plan"]
    assert len(commands) == 1 and commands[0].group == "Local Models"
    before = collection.registry.snapshot()[1]
    dialog.import_plan_button.click(); collection.app.processEvents()
    child = dialog._import_plan_dialog
    assert child.isVisible() and child.environment is None and child._task is None
    dialog._open_import_plan()
    assert dialog._import_plan_dialog is child and collection.registry.snapshot()[1] == before
    child.reject(); wait(collection.app, lambda: dialog._task is None)
    assert not child.isVisible() and dialog.isVisible()


@pytest.mark.parametrize("collection", [False], indirect=True)
def test_models_parent_close_closes_import_child_without_reloading(collection, monkeypatch):
    dialog = collection.dialog
    dialog._open_import_plan(); collection.app.processEvents()
    child = dialog._import_plan_dialog
    monkeypatch.setattr(dialog, "_load", lambda *_: pytest.fail("Closing the parent started a reload"))
    dialog.reject(); collection.app.processEvents()
    assert not child.isVisible() and not dialog.isVisible()
