from __future__ import annotations

import json
import os
from copy import deepcopy
from pathlib import Path
import time
from types import SimpleNamespace

import pytest

from core.background_jobs import BackgroundJobManager
from core.model_resource_registry import ModelResourceRegistry, inspect_model_resource


def _model(path, payload=b"1234"):
    header = json.dumps({"w": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}).encode()
    path.write_bytes(len(header).to_bytes(8, "little") + header + payload)
    return path


def _wait(app, predicate):
    deadline = time.monotonic() + 8
    while not predicate() and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(.005)
    app.processEvents()
    assert predicate()


@pytest.fixture
def ui(monkeypatch, tmp_path, qt_test_scope):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = qt_test_scope.app
    jobs = BackgroundJobManager()
    registry = ModelResourceRegistry(tmp_path / "private" / "models.json")
    dialogs = []
    yield SimpleNamespace(app=app, jobs=jobs, registry=registry, dialogs=dialogs, scope=qt_test_scope)
    for dialog in dialogs:
        # Test teardown is not a user discard decision; close synthetic drafts without a modal.
        drafts = getattr(dialog, "_preference_drafts", None)
        if drafts is not None:
            drafts.clear()
        dialog.reject()
    jobs.shutdown()
    app.processEvents()


def _dialog(ui, **kwargs):
    from qt_app.model_selector_dialog import ModelSelectorDialog
    dialog = ModelSelectorDialog(ui.registry, ui.jobs, **kwargs)
    ui.dialogs.append(dialog)
    ui.scope.show(dialog, size=(dialog.width(), dialog.height()))
    _wait(ui.app, lambda: dialog._task is None)
    return dialog


def test_artwork_preview_is_read_only_reused_and_accept_closes_loader(ui, tmp_path):
    path = _model(tmp_path / "artwork-model.safetensors")
    ui.registry.register(inspect_model_resource(path), role="lora", family="SDXL", expected_registry=ui.registry.snapshot()[1])
    dialog = _dialog(ui, role="lora", collect_for_import=True)
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    before = ui.registry.path.read_bytes()
    dialog._open_artwork(); child = dialog._artwork_dialog
    ui.app.processEvents(); _wait(ui.app, lambda: child._task is None)
    dialog._open_artwork()
    assert dialog._artwork_dialog is child and child.read_only
    assert not child.choose.isVisible() and not child.open_recovery.isVisible()
    assert dialog.use_button.isVisible() and dialog.use_button.isEnabled()
    dialog.use_button.click()
    _wait(ui.app, lambda: not dialog.isVisible())
    assert not child.isVisible() and dialog.browser.artwork_loader._closed
    assert not dialog.browser._artwork_timer.isActive()
    assert ui.registry.path.read_bytes() == before


def test_import_collector_returns_metadata_choice_without_verification_or_writes(ui, tmp_path, monkeypatch):
    path = _model(tmp_path / "planned.safetensors")
    identity = ui.registry.register(inspect_model_resource(path), role="lora", family="SDXL",
        expected_registry=ui.registry.snapshot()[1])
    before = ui.registry.path.read_bytes()
    monkeypatch.setattr(ui.registry, "resolve", lambda *args, **kwargs: pytest.fail("Collector must defer file verification"))
    monkeypatch.setattr(ui.registry, "_save", lambda *args, **kwargs: pytest.fail("Collector must not write registry"))
    settings = SimpleNamespace(resource_browser_views={}, update_resource_browser_view=lambda *args, **kwargs: pytest.fail("Collector view is transient"))
    dialog = _dialog(ui, role="lora", collect_for_import=True, settings=settings)
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    assert "nothing is applied here" in dialog.current_choice.text()
    assert "after approval" in dialog.resource_details.toPlainText()
    assert "Use Model" not in dialog.resource_details.toPlainText()
    assert not dialog.allow_manage and dialog.component_source is None
    assert dialog.import_location.currentData() == str(path)
    assert dialog.display_name.isReadOnly() and not dialog.favorite.isEnabled()
    assert not dialog.save_preferences_button.isVisible()
    assert not dialog.manage_button.isVisible() and not dialog.locate_copy_button.isVisible()
    dialog.browser.reverse.setChecked(True)
    dialog._save_preferences(); dialog._manage_models(); dialog._preview_managed_pack()
    dialog._pack_preview = object(); dialog._register_managed_pack()
    assert dialog._task is None
    dialog.use_button.click(); _wait(ui.app, lambda: dialog._task is None)
    assert (dialog.selected_resource_id, dialog.selected_path, dialog.selected_role, dialog.selected_family) == (identity, str(path), "lora", "SDXL")
    assert ui.registry.path.read_bytes() == before


def test_import_collector_requires_explicit_choice_for_multiple_permanent_copies(ui, tmp_path):
    paths = [_model(tmp_path / name) for name in ("one.safetensors", "two.safetensors")]
    for path in paths:
        ui.registry.register(inspect_model_resource(path), role="lora", family="SDXL", expected_registry=ui.registry.snapshot()[1])
    dialog = _dialog(ui, role="lora", collect_for_import=True)
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    assert dialog.import_location.count() == 3 and dialog.import_location.currentData() is None
    assert not dialog.use_button.isEnabled()
    dialog._use(); assert dialog._task is None and not dialog.selected_resource_id
    dialog.import_location.setCurrentIndex(dialog.import_location.findData(str(paths[1])))
    dialog.use_button.click(); _wait(ui.app, lambda: dialog._task is None)
    assert dialog.selected_path == str(paths[1])


def test_import_collector_excludes_cache_paths_and_holds_stale_selection(ui, tmp_path):
    path = _model(tmp_path / "original.safetensors")
    identity = ui.registry.register(inspect_model_resource(path), role="lora", family="SDXL", expected_registry=ui.registry.snapshot()[1])
    dialog = _dialog(ui, role="lora", collect_for_import=True)
    snapshot, _ = ui.registry.snapshot()
    cache_only = deepcopy(snapshot)
    cache_only["resources"][identity]["locations"][0]["cache_entry_id"] = "synthetic-cache-entry"
    assert not dialog._permanent_locations(cache_only, identity)
    protected = deepcopy(snapshot)
    protected["resources"][identity]["locations"][0]["path"] = str(tmp_path / "protected" / "file.safetensors")
    dialog.service.protected_roots = (str(tmp_path / "protected"),)
    assert not dialog._permanent_locations(protected, identity)
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    other = _model(tmp_path / "other.safetensors", b"5678")
    ui.registry.register(inspect_model_resource(other), role="lora", family="SDXL", expected_registry=ui.registry.snapshot()[1])
    before = ui.registry.path.read_bytes()
    dialog.use_button.click(); _wait(ui.app, lambda: dialog._task is None)
    assert not dialog.selected_resource_id and "changed" in dialog.status.text()
    assert ui.registry.path.read_bytes() == before


def test_browser_preferences_save_reopen_and_stale_hold(ui, tmp_path):
    from copy import deepcopy
    from core.resource_browser_view import update_view_preferences
    class Settings:
        resource_browser_views = {}
        def update_resource_browser_view(self, scope, changes, *, expected):
            if expected != self.resource_browser_views: raise RuntimeError("Settings changed; reopen to retry")
            self.resource_browser_views = update_view_preferences(expected, scope, changes)
            return deepcopy(self.resource_browser_views)
    settings = Settings()
    first = _dialog(ui, settings=settings)
    first.browser.view_mode.setCurrentIndex(first.browser.view_mode.findData("details"))
    first.browser.density.setCurrentIndex(4)
    reopened = _dialog(ui, settings=settings)
    assert reopened.browser.view_mode.currentData() == "details" and reopened.browser.density.currentData() == 4
    reopened.browser.reverse.setChecked(True)
    saved = deepcopy(settings.resource_browser_views)
    first.browser.density.setCurrentIndex(0)
    assert settings.resource_browser_views == saved
    assert first.browser.density.currentData() == 0 and first.view_preferences_notice.isVisible()
    assert "preserved" in first.view_preferences_notice.text()


def test_task_focused_picker_discloses_expert_tools_without_losing_choice(ui, tmp_path):
    from PySide6.QtCore import Qt
    first_folder = tmp_path / "models"
    first_folder.mkdir()
    first = _model(first_folder / "first.safetensors")
    second_folder = tmp_path / "other"
    second_folder.mkdir()
    second = _model(second_folder / "second.safetensors", b"5678")
    first_id = ui.registry.register(inspect_model_resource(first), role="vae", family="Flux",
        expected_registry=ui.registry.snapshot()[1])
    ui.registry.register(inspect_model_resource(second), role="vae", family="Flux",
        expected_registry=ui.registry.snapshot()[1])
    settings = SimpleNamespace(resource_browser_views={},
        update_resource_browser_view=lambda *args, **kwargs: pytest.fail("Disclosure must not save preferences"))
    dialog = _dialog(ui, role="vae", settings=settings, task_focused=True,
        current_choice_label="VAE: None selected", required_roles=("unet", "text_encoder", "vae"))
    assert dialog.more_options_button.isVisible()
    assert not dialog.details_panel.isVisible()
    assert not dialog.browser.presentation_controls.isVisible()
    assert not dialog.browser.folder_navigation.isVisible()
    assert dialog.search.isVisible() and dialog.use_button.isVisible()
    assert dialog.count.text() == "2 model choices"
    assert dialog.current_choice.text() == "Current choice: VAE: None selected"
    row = next(dialog.models.topLevelItem(index) for index in range(dialog.models.topLevelItemCount())
        if dialog.models.topLevelItem(index).data(0, Qt.UserRole).resource_id == first_id)
    dialog.models.setCurrentItem(row)
    dialog.display_name.setText("Pending name")
    pending_summary = dialog.selection_summary.text()
    dialog.more_options_button.click()
    assert dialog.details_panel.isVisible()
    assert dialog.browser.presentation_controls.isVisible()
    assert dialog.browser.folder_navigation.isVisible()
    assert dialog.display_name.text() == "Pending name"
    dialog.browser.folders.setCurrentItem(dialog.browser._folder_items[next(
        folder for folder in dialog.browser._folder_items if folder.endswith(r"\models"))])
    assert dialog.browser.active_folder_scope()[0]
    dialog.more_options_button.click()
    assert dialog.folder_scope.isVisible()
    assert "Folder filter:" in dialog.folder_scope_label.text()
    assert not dialog.browser.folders.isVisible()
    assert dialog.display_name.text() == "Pending name"
    assert dialog.selection_summary.text() == pending_summary
    dialog.clear_folder_scope_button.click()
    assert not dialog.folder_scope.isVisible()
    assert settings.resource_browser_views == {}


@pytest.mark.parametrize("theme", ("dark", "light"))
def test_recipe_scoped_picker_excludes_wrong_family_and_wrong_identity(ui, tmp_path, theme):
    from PySide6.QtCore import Qt
    capture_root = os.environ.get("COLLECTIGEN_VIDEO_RECIPE_EMPTY_CAPTURE_DIR")
    if capture_root:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            ui.app.setFont(QFont("Segoe UI", 10))
        apply_theme(ui.app, theme, False)
        visual.OUTPUT = claim_output_directory(Path(capture_root) / theme)
    exact = _model(tmp_path / "qualified-vae.safetensors", b"ABCD")
    other = _model(tmp_path / "other-wan-vae.safetensors", b"EFGH")
    image = _model(tmp_path / "sdxl-vae.safetensors", b"IJKL")
    exact_id = ui.registry.register(inspect_model_resource(exact), role="vae", family="Wan2.2",
        expected_registry=ui.registry.snapshot()[1])
    ui.registry.register(inspect_model_resource(other), role="vae", family="Wan2.2",
        expected_registry=ui.registry.snapshot()[1])
    image_id = ui.registry.register(inspect_model_resource(image), role="vae", family="SDXL",
        expected_registry=ui.registry.snapshot()[1])
    allowed = ((exact_id, "vae", "Wan2.2"),)
    dialog = _dialog(ui, role="vae", task_focused=True,
        allowed_declarations=allowed,
        choice_scope_label="This Video recipe needs one exact Wan VAE.")
    assert dialog.count.text() == "1 model choice"
    assert not dialog.family_filter.isVisible()
    assert dialog.browser_splitter.isVisible()
    assert dialog.models.topLevelItem(0).data(0, Qt.UserRole).resource_id == exact_id
    assert "exact Wan VAE" in dialog.choice_scope_label
    dialog.more_options_button.click()
    assert dialog.details_panel.isVisible()  # Expert inspection remains one disclosure away.
    dialog.reject()
    wrong_family = _dialog(ui, role="vae", task_focused=True,
        allowed_declarations=((image_id, "vae", "Wan2.2"),),
        choice_scope_label="This Video recipe needs one exact Wan VAE.")
    assert wrong_family.empty_state.isVisible()
    assert not wrong_family.use_button.isEnabled()
    wrong_family.reject()
    missing = _dialog(ui, role="vae", task_focused=True,
        allowed_declarations=(("sha256:" + "0" * 64, "vae", "Wan2.2"),),
        choice_scope_label="This Video recipe needs one exact Wan VAE.")
    assert missing.empty_state.isVisible()
    assert not missing.browser_splitter.isVisible()
    assert "No matching registered file" in missing.empty_message.text()
    assert missing.find_models_button.isVisible() and missing.find_models_button.isEnabled()
    assert not missing.clear_filters_button.isVisible()
    assert not missing.previous.isVisible() and not missing.next.isVisible()
    assert "register the exact required file" in missing.pending_choice.text()
    assert not missing.use_button.isEnabled()
    if capture_root:
        report = visual.capture(ui.app, missing, "no_matching_wan_vae", 980, 820)
        assert not report["issues"]
        from tools.test_evidence import build_test_evidence
        from version import VERSION
        (visual.OUTPUT / "report.json").write_text(json.dumps({
            "route": "Video pinned recipe > no matching registered VAE",
            "theme": theme, "captures": [report],
            "provenance": build_test_evidence(Path(__file__).resolve().parents[1], VERSION, Path(__file__)),
        }, indent=2), encoding="utf-8")
        if theme == "light":
            apply_theme(ui.app, "dark", False)


def test_import_collector_ignores_task_focused_presentation(ui):
    dialog = _dialog(ui, role="vae", collect_for_import=True, task_focused=True)
    assert not dialog.task_focused
    assert not dialog.more_options_button.isVisible()
    assert dialog.browser.presentation_controls.isVisible()
    assert dialog.details_panel.isVisible()


def test_future_browser_preferences_are_not_overwritten(ui):
    settings = SimpleNamespace(resource_browser_views={"schema_version": 99},
        update_resource_browser_view=lambda *a, **k: pytest.fail("Future preferences must not be written"))
    dialog = _dialog(ui, settings=settings)
    dialog.browser.view_mode.setCurrentIndex(dialog.browser.view_mode.findData("thumbnails"))
    assert settings.resource_browser_views == {"schema_version": 99}
    assert dialog.view_preferences_notice.isVisible()


def test_browser_sort_keeps_selected_page_query_and_pending_preferences(ui):
    resources = {}
    for i in range(105):
        identity = "sha256:" + f"{i:064x}"
        resources[identity] = {"identity": {"resource_id": identity}, "locations": [], "lineage": [],
            "declarations": [{"role": "lora", "family": "SDXL"}],
            "user": {"display_name": f"Synthetic {i:03}"}}
    ui.registry._save({"schema_version": 1, "resources": resources}, ui.registry.snapshot()[1])
    dialog = _dialog(ui, role="lora")
    dialog.search.setText("Synthetic"); _wait(ui.app, lambda: dialog._task is None)
    dialog._change_page(1); dialog.models.setCurrentItem(dialog.models.topLevelItem(2))
    selected = dialog._current_row().resource_id
    dialog.display_name.setText("Unsaved name"); dialog.favorite.setChecked(True)
    dialog.browser.reverse.setChecked(True)
    assert dialog._current_row().resource_id == selected and dialog._page == 0
    assert dialog.search.text() == "Synthetic"
    assert dialog.display_name.text() == "Unsaved name" and dialog.favorite.isChecked()
    dialog._change_page(1)
    assert len(dialog._preference_drafts) == 1
    dialog.use_button.click(); _wait(ui.app, lambda: dialog._task is None)
    assert dialog._current_row().resource_id == selected
    assert dialog.display_name.text() == "Unsaved name" and dialog.favorite.isChecked()


def test_picker_keeps_per_model_drafts_through_selection_search_reload_and_explicit_save(ui, tmp_path):
    for index, name in enumerate(("Alpha", "Beta"), start=1):
        ui.registry.register(inspect_model_resource(_model(tmp_path / f"{name}.safetensors", bytes([index]) * 4)),
            role="lora", family="SDXL", expected_registry=ui.registry.snapshot()[1])
    dialog = _dialog(ui, role="lora")
    first, second = (dialog.models.topLevelItem(index) for index in range(2))
    dialog.models.setCurrentItem(first)
    identity = dialog._current_row().resource_id
    dialog.display_name.setText("My custom name")
    dialog.favorite.setChecked(True)
    before_use = ui.registry.path.read_bytes()
    dialog.models.setCurrentItem(second)
    assert len(dialog._preference_drafts) == 1
    dialog.search.setText("not-a-model"); _wait(ui.app, lambda: dialog._task is None)
    assert dialog._current_row() is None and "1 unsaved model edit" in dialog.preference_notice.text()
    dialog.reload_button.click(); _wait(ui.app, lambda: dialog._task is None)
    assert len(dialog._preference_drafts) == 1
    dialog.use_button.click(); _wait(ui.app, lambda: dialog._task is None)
    assert dialog._current_row().resource_id == identity
    assert dialog.display_name.text() == "My custom name" and dialog.favorite.isChecked()
    dialog.use_button.click()
    assert dialog._task is None and not dialog.selected_resource_id
    assert "Save each pending" in dialog.status.text()
    assert ui.registry.path.read_bytes() == before_use
    dialog.save_preferences_button.click(); _wait(ui.app, lambda: dialog._task is None)
    assert not dialog._preference_drafts
    assert dialog._current_row().resource_id == identity
    saved = ui.registry.snapshot()[0]["resources"][identity]["user"]
    assert (saved["display_name"], saved["favorite"]) == ("My custom name", True)


def test_picker_keeps_other_model_draft_after_one_save_and_holds_stale_values(ui, tmp_path):
    for index, name in enumerate(("Alpha", "Beta"), start=1):
        ui.registry.register(inspect_model_resource(_model(tmp_path / f"{name}.safetensors", bytes([index]) * 4)),
            role="lora", family="SDXL", expected_registry=ui.registry.snapshot()[1])
    dialog = _dialog(ui, role="lora")
    first, second = (dialog.models.topLevelItem(index) for index in range(2))
    dialog.models.setCurrentItem(first)
    first_id = dialog._current_row().resource_id
    dialog.display_name.setText("First draft")
    dialog.models.setCurrentItem(second)
    second_id = dialog._current_row().resource_id
    dialog.display_name.setText("Second draft")
    assert len(dialog._preference_drafts) == 2
    dialog.save_preferences_button.click(); _wait(ui.app, lambda: dialog._task is None)
    assert set(dialog._preference_drafts) == {first_id}
    assert ui.registry.snapshot()[0]["resources"][second_id]["user"]["display_name"] == "Second draft"
    dialog.use_button.click(); _wait(ui.app, lambda: dialog._task is None)
    assert dialog._current_row().resource_id == first_id and dialog.display_name.text() == "First draft"
    dialog.service.save_preferences(first_id, display_name="Changed elsewhere", favorite=False,
        expected_registry=ui.registry.snapshot()[1])
    dialog.reload_button.click(); _wait(ui.app, lambda: dialog._task is None)
    dialog.use_button.click()
    _wait(ui.app, lambda: dialog._task is None)
    assert dialog.display_name.text() == "First draft"
    assert not dialog.save_preferences_button.isEnabled()
    assert "Saved name or Favorite changed" in dialog.preference_notice.text()
    before = ui.registry.path.read_bytes()
    dialog._save_preferences()
    assert ui.registry.path.read_bytes() == before


def test_picker_close_and_discard_require_explicit_decision(ui, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    ui.registry.register(inspect_model_resource(_model(tmp_path / "model.safetensors")),
        role="lora", family="SDXL", expected_registry=ui.registry.snapshot()[1])
    dialog = _dialog(ui, role="lora")
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    dialog.display_name.setText("Draft")
    before = ui.registry.path.read_bytes()
    monkeypatch.setattr(QMessageBox, "question", lambda *_args: QMessageBox.No)
    dialog.reject()
    assert dialog.isVisible() and len(dialog._preference_drafts) == 1
    dialog.discard_preferences_button.click()
    assert len(dialog._preference_drafts) == 1
    monkeypatch.setattr(QMessageBox, "question", lambda *_args: QMessageBox.Yes)
    dialog.discard_preferences_button.click()
    assert not dialog._preference_drafts and dialog.display_name.text() == ""
    assert ui.registry.path.read_bytes() == before
    dialog.display_name.setText("Another draft")
    dialog.reject()
    assert not dialog.isVisible() and ui.registry.path.read_bytes() == before


def test_picker_missing_draft_model_explains_recovery_and_allows_discard(ui, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    ui.registry.register(inspect_model_resource(_model(tmp_path / "model.safetensors")),
        role="lora", family="SDXL", expected_registry=ui.registry.snapshot()[1])
    dialog = _dialog(ui, role="lora")
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    dialog.display_name.setText("Pending name")
    ui.registry._save({"schema_version": 1, "resources": {}}, ui.registry.snapshot()[1])
    dialog.reload_button.click(); _wait(ui.app, lambda: dialog._task is None)
    assert not dialog._current_row() and dialog._preference_drafts
    dialog.use_button.click(); _wait(ui.app, lambda: dialog._task is None)
    assert "no longer available" in dialog.status.text()
    before = ui.registry.path.read_bytes()
    monkeypatch.setattr(QMessageBox, "question", lambda *_args: QMessageBox.Yes)
    dialog.discard_preferences_button.click()
    assert not dialog._preference_drafts and ui.registry.path.read_bytes() == before


def test_locate_exact_copy_preserves_picker_decision_and_normal_use_rechecks(ui, tmp_path):
    original = _model(tmp_path / "original.safetensors")
    identity = ui.registry.register(inspect_model_resource(original), role="lora", family="SDXL",
        expected_registry=ui.registry.snapshot()[1])
    copy = tmp_path / "copy.safetensors"; copy.write_bytes(original.read_bytes()); original.unlink()
    dialog = _dialog(ui, role="lora", family="SDXL")
    dialog.search.setText(identity); _wait(ui.app, lambda: dialog._task is None)
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    dialog.use_button.click(); _wait(ui.app, lambda: dialog._task is None)
    assert not dialog.selected_resource_id and dialog.isVisible()
    assert "Nothing was applied" in dialog.status.text()
    assert dialog.recovery_guidance.isVisible() and "current model choice is unchanged" in dialog.recovery_guidance.text()
    assert dialog.repair_choice_button.isVisible() and dialog.repair_choice_button.isEnabled()
    assert not dialog.locate_copy_button.isVisible()
    dialog.display_name.setText("Pending display name"); dialog.favorite.setChecked(True)
    dialog.repair_choice_button.click(); review = dialog._exact_copy_dialog
    review.reject(); _wait(ui.app, lambda: dialog._task is None)
    assert dialog.repair_choice_button.isVisible()
    assert "No exact copy was added" in dialog.status.text()
    assert "No copy was added" in dialog.recovery_guidance.text()
    assert dialog.display_name.text() == "Pending display name" and dialog.favorite.isChecked()
    dialog.repair_choice_button.click(); review = dialog._exact_copy_dialog
    before = ui.registry.path.read_bytes()
    review.preview_path(copy); _wait(ui.app, lambda: review._task is None)
    assert ui.registry.path.read_bytes() == before and not dialog.selected_path
    review.apply.click(); _wait(ui.app, lambda: review._task is None and dialog._task is None)
    assert dialog.isVisible() and not dialog.selected_path
    row = dialog._current_row()
    assert (row.resource_id, row.role, row.family) == (identity, "lora", "SDXL")
    assert dialog.search.text() == identity and dialog.family_filter.text() == "SDXL"
    assert dialog.display_name.text() == "Pending display name" and dialog.favorite.isChecked()
    assert not dialog._copy_preference_stale
    dialog._use()
    assert dialog._task is None and "Save each pending" in dialog.status.text()
    dialog._save_preferences(); _wait(ui.app, lambda: dialog._task is None)
    dialog._use(); _wait(ui.app, lambda: dialog._task is None)
    assert dialog.selected_path == str(copy) and dialog.selected_resource_id == identity
    assert not dialog.isVisible()


def test_locate_exact_copy_stale_preferences_are_retained_without_overwriting(ui, tmp_path):
    identity = ui.registry.register(inspect_model_resource(_model(tmp_path / "model.safetensors")),
        role="lora", family="SDXL", expected_registry=ui.registry.snapshot()[1])
    dialog = _dialog(ui, role="lora")
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    dialog.display_name.setText("Pending name")
    dialog.locate_copy_button.click(); review = dialog._exact_copy_dialog
    dialog.service.save_preferences(identity, display_name="External name", favorite=True,
        expected_registry=ui.registry.snapshot()[1])
    review.reject(); _wait(ui.app, lambda: dialog._task is None)
    assert dialog.display_name.text() == "Pending name" and dialog._copy_preference_stale
    before = ui.registry.path.read_bytes()
    dialog._save_preferences()
    assert ui.registry.path.read_bytes() == before and "reapply" in dialog.status.text()


def test_stale_registry_error_does_not_keep_file_recovery_prompt(ui, tmp_path):
    from core.model_selection import ModelSelectionService
    original = _model(tmp_path / "original.safetensors")
    identity = ui.registry.register(inspect_model_resource(original), role="checkpoint", family="SDXL",
                                    expected_registry=ui.registry.snapshot()[1])
    original.unlink()
    dialog = _dialog(ui, role="checkpoint")
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    dialog.use_button.click(); _wait(ui.app, lambda: dialog._task is None)
    assert dialog.repair_choice_button.isVisible()
    ModelSelectionService(ui.registry).save_preferences(identity, display_name="Updated elsewhere",
        favorite=False, expected_registry=ui.registry.snapshot()[1])
    dialog.use_button.click(); _wait(ui.app, lambda: dialog._task is None)
    assert "registry changed" in dialog.status.text()
    assert not dialog.repair_choice_button.isVisible() and not dialog.recovery_guidance.isVisible()
    assert dialog.locate_copy_button.isVisible()  # Expert access remains available.


def test_empty_selector_has_visible_index_action_and_manage_can_be_suppressed(ui):
    dialog = _dialog(ui, family="SDXL")
    assert dialog.models.topLevelItemCount() == 0
    assert dialog.manage_button.isVisible()
    assert dialog.empty_state.isVisible()
    assert dialog.find_models_button.isVisible()
    assert "Models already on disk" in dialog.empty_message.text()
    assert "Manage or Index Models" in dialog.detail.text()
    nested = _dialog(ui, family="SDXL", allow_manage=False)
    assert not nested.manage_button.isVisible()
    assert not nested.find_models_button.isVisible()
    assert not nested.locate_copy_button.isVisible()


def test_contextual_companion_filter_has_unknown_and_all_recovery(ui, tmp_path):
    main = ui.registry.register(inspect_model_resource(_model(tmp_path / "main.safetensors", b"main")),
        role="checkpoint", family="SDXL", expected_registry=ui.registry.snapshot()[1])
    lora = ui.registry.register(inspect_model_resource(_model(tmp_path / "lora.safetensors", b"lora")),
        role="lora", family="SDXL", expected_registry=ui.registry.snapshot()[1])
    dialog = _dialog(ui, role="lora", main_model_resource_id=main)
    assert dialog.compatibility_filter.currentData() == "compatible"
    assert dialog.empty_state.isVisible() and dialog.show_unknown_button.isVisible()
    dialog.show_unknown_button.click()
    _wait(ui.app, lambda: dialog._task is None)
    assert dialog.compatibility_filter.currentData() == "unknown"
    assert dialog.models.topLevelItemCount() == 1
    row = dialog.models.topLevelItem(0).data(0, 256)
    assert row.resource_id == lora and row.context_compatibility == "unknown"
    dialog.show_all_button.click()
    _wait(ui.app, lambda: dialog._task is None)
    assert dialog.compatibility_filter.currentData() == "all"


def test_contextual_clear_filters_reveals_unknown_registered_companion(ui, tmp_path):
    main = ui.registry.register(inspect_model_resource(_model(tmp_path / "main.safetensors", b"main")),
        role="checkpoint", family="SDXL", expected_registry=ui.registry.snapshot()[1])
    lora = ui.registry.register(inspect_model_resource(_model(tmp_path / "lora.safetensors", b"lora")),
        role="lora", family="SDXL", expected_registry=ui.registry.snapshot()[1])
    dialog = _dialog(ui, role="lora", main_model_resource_id=main, family="not-this-family")
    assert dialog.models.topLevelItemCount() == 0
    dialog.clear_filters_button.click()
    _wait(ui.app, lambda: dialog._task is None)
    assert dialog.compatibility_filter.currentData() == "all"
    assert dialog.models.topLevelItemCount() == 1
    assert dialog.models.topLevelItem(0).data(0, 256).resource_id == lora
    assert "Compatibility unknown" in dialog.browser.cards.item(0).toolTip()


def test_contextual_find_existing_return_reveals_new_unknown(ui, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    main = ui.registry.register(inspect_model_resource(_model(tmp_path / "main.safetensors", b"main")),
        role="checkpoint", family="SDXL", expected_registry=ui.registry.snapshot()[1])
    dialog = _dialog(ui, role="lora", main_model_resource_id=main)
    assert dialog.compatibility_filter.currentData() == "compatible"
    assert dialog.models.topLevelItemCount() == 0
    new_id = []
    def register_in_workspace(workspace):
        new_id.append(ui.registry.register(
            inspect_model_resource(_model(tmp_path / "new-lora.safetensors", b"lora")),
            role="lora", family="SDXL", expected_registry=ui.registry.snapshot()[1]))
        workspace.registration_applied = True
        return 0
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: "")
    monkeypatch.setattr(ModelWorkspaceDialog, "exec", register_in_workspace)
    dialog._manage_models(find_existing=True)
    _wait(ui.app, lambda: dialog._task is None)
    assert dialog.compatibility_filter.currentData() == "all"
    assert dialog.models.topLevelItemCount() == 1
    row = dialog.models.topLevelItem(0).data(0, 256)
    assert row.resource_id == new_id[0]
    assert row.context_compatibility == "unknown"


def test_noncontext_training_picker_keeps_all_registered_choices(ui, tmp_path):
    ui.registry.register(inspect_model_resource(_model(tmp_path / "lora.safetensors")),
        role="lora", family="SDXL", expected_registry=ui.registry.snapshot()[1])
    dialog = _dialog(ui, role="lora")
    assert not dialog.compatibility_filter.isVisible()
    assert dialog.models.topLevelItemCount() == 1


def test_configured_folder_preview_register_return_and_use(ui, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    root = tmp_path / "configured-models"
    root.mkdir()
    path = _model(root / "existing.safetensors")
    settings = SimpleNamespace(ai_models_directory=str(root))
    selector = _dialog(ui, settings=settings, role="lora", family="missing")
    selector.search.setText("old filter")
    _wait(ui.app, lambda: selector._task is None)
    before = ui.registry.snapshot()
    chooser_roots = []
    def choose(parent, caption, initial):
        chooser_roots.append(initial)
        return str(root)
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", choose)
    def manage(dialog):
        ui.dialogs.append(dialog)
        dialog.show()
        _wait(ui.app, lambda: dialog._task is None and dialog._index_preview is not None)
        assert dialog.settings is settings
        assert dialog.role.currentIndex() == 0
        assert not dialog.family.text()
        assert not dialog.apply_index_button.isEnabled()
        assert ui.registry.snapshot() == before
        dialog.role.setCurrentText("lora")
        dialog.family.setText("SDXL")
        dialog.assign_folder_button.click()
        dialog.select_page_button.click()
        assert dialog.apply_index_button.isEnabled()
        from tests.test_model_workspace_ui import confirm_checked_files
        confirm_checked_files(dialog)
        _wait(ui.app, lambda: dialog._task is None and dialog.registration_applied)
        _wait(ui.app, lambda: dialog.models.currentItem() is not None and dialog._task is None)
        assert dialog.models.currentItem().data(0, 256)
        dialog.return_to_selector_button.click()
        return dialog.result()
    monkeypatch.setattr(ModelWorkspaceDialog, "exec", manage)
    selector.find_models_button.click()
    _wait(ui.app, lambda: selector._task is None)
    assert chooser_roots == [str(root)]
    assert selector.search.text() == selector.family_filter.text() == ""
    assert selector.role_filter.currentData() == "lora"
    assert selector.models.topLevelItemCount() == 1
    assert not selector.selected_resource_id
    assert selector.models.currentItem() is not None
    assert selector.models.currentItem().data(0, 256).resource_id == next(iter(ui.registry.snapshot()[0]["resources"]))
    selector.use_button.click()
    _wait(ui.app, lambda: selector._task is None)
    assert selector.selected_path == str(path)
    assert selector.selected_family == "SDXL"


def test_cancel_find_preserves_registry_and_filters(ui, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    selector = _dialog(ui, settings=SimpleNamespace(ai_models_directory=str(tmp_path)), family="SDXL")
    before = ui.registry.snapshot()
    opened = []
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *args: opened.append(args[2]) or "")
    def manage(dialog):
        ui.dialogs.append(dialog)
        dialog.show()
        _wait(ui.app, lambda: bool(opened))
        assert dialog._index_preview is None
        dialog.reject()
        return 0
    monkeypatch.setattr(ModelWorkspaceDialog, "exec", manage)
    selector.find_models_button.click()
    _wait(ui.app, lambda: selector._task is None)
    assert ui.registry.snapshot() == before
    assert selector.family_filter.text() == "SDXL"


@pytest.mark.parametrize("declarations, role, expected", [
    (("SDXL", "Flux"), "lora", "more than one declaration"),
    (("SDXL",), "checkpoint", "not available for this picker role"),
])
def test_models_return_requires_deliberate_compatible_declaration(ui, tmp_path, monkeypatch,
                                                                   declarations, role, expected):
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    path = _model(tmp_path / "choice.safetensors")
    identity = ""
    for family in declarations:
        identity = ui.registry.register(inspect_model_resource(path), role="lora", family=family,
            expected_registry=ui.registry.snapshot()[1])
    selector = _dialog(ui, role=role)
    def return_identity(workspace):
        workspace.selected_for_selector_id = identity
        return 1
    monkeypatch.setattr(ModelWorkspaceDialog, "exec", return_identity)
    selector.manage_button.click()
    _wait(ui.app, lambda: selector._task is None)
    assert selector.models.currentItem() is None
    assert expected in selector.status.text()
    assert not selector.selected_resource_id


def test_clear_filters_preserves_requested_role(ui):
    dialog = _dialog(ui, role="checkpoint", family="SDXL")
    dialog.favorite_only.setChecked(True)
    _wait(ui.app, lambda: dialog._task is None)
    dialog.clear_filters_button.click()
    _wait(ui.app, lambda: dialog._task is None)
    assert not dialog.family_filter.text()
    assert not dialog.favorite_only.isChecked()
    assert dialog.role_filter.currentData() == "checkpoint"


def test_pending_selection_and_cancel_preserve_current_choice_without_usage_write(ui, tmp_path):
    path = _model(tmp_path / "pending.safetensors")
    identity = ui.registry.register(inspect_model_resource(path), role="checkpoint", family="SDXL",
        expected_registry=ui.registry.snapshot()[1])
    before = ui.registry.snapshot()
    dialog = _dialog(ui, current_choice_label="Existing base")
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    assert "Existing base" in dialog.current_choice.text()
    assert "pending" in dialog.pending_choice.text()
    assert dialog.selected_resource_id == ""
    dialog.show_identity.setChecked(True)
    assert identity in dialog.detail.text()
    dialog.reject()
    assert dialog.selected_resource_id == ""
    assert ui.registry.snapshot() == before


def test_role_family_search_preferences_and_explicit_verified_result(ui, tmp_path):
    from PySide6.QtWidgets import QDialog
    path = _model(tmp_path / "base.safetensors")
    identity = ui.registry.register(
        inspect_model_resource(path), role="checkpoint", family="SDXL",
        expected_registry=ui.registry.snapshot()[1], source="public source")
    dialog = _dialog(ui, family="SDXL", role="checkpoint", required_roles=("checkpoint", "vae"))
    assert dialog.models.topLevelItemCount() == 1
    item = dialog.models.topLevelItem(0)
    dialog.models.setCurrentItem(item)
    assert identity in dialog.detail.text() and str(path) in dialog.detail.text()
    assert "Missing selected companion roles: vae" in dialog.selection_summary.text()
    dialog.display_name.setText("Favorite Base")
    dialog.favorite.setChecked(True)
    dialog.save_preferences_button.click()
    _wait(ui.app, lambda: dialog._task is None and dialog.models.topLevelItemCount() == 1)
    assert dialog.models.topLevelItem(0).text(0) == "Favorite"
    dialog.search.setText("public source")
    _wait(ui.app, lambda: dialog._task is None)
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    dialog.use_button.click()
    _wait(ui.app, lambda: dialog._task is None)
    assert dialog.result() == QDialog.Accepted
    assert (dialog.selected_resource_id, dialog.selected_role, dialog.selected_family, dialog.selected_path) == (
        identity, "checkpoint", "SDXL", str(path.absolute()))
    assert ui.registry.snapshot()[0]["resources"][identity]["user"]["use_count"] == 1


def test_all_role_mode_keeps_declarations_separate_and_recent_filter_is_explicit(ui, tmp_path):
    path = _model(tmp_path / "shared.safetensors")
    identity = ui.registry.register(
        inspect_model_resource(path), role="checkpoint", family="SDXL",
        expected_registry=ui.registry.snapshot()[1])
    ui.registry.register(
        inspect_model_resource(path), role="lora", family="Anima",
        expected_registry=ui.registry.snapshot()[1])
    dialog = _dialog(ui, family="", role="")
    assert dialog.models.topLevelItemCount() == 2
    assert {(dialog.models.topLevelItem(i).text(2), dialog.models.topLevelItem(i).text(3)) for i in range(2)} == {
        ("Checkpoint", "SDXL"), ("Lora", "Anima")}
    dialog.recent_only.setChecked(True)
    _wait(ui.app, lambda: dialog._task is None)
    assert dialog.models.topLevelItemCount() == 0
    assert identity not in dialog.detail.text()


def test_category_tabs_select_exact_role_and_details_are_plain_text(ui, tmp_path):
    path = _model(tmp_path / "roles.safetensors")
    for role in ("checkpoint", "lora", "vae"):
        ui.registry.register(inspect_model_resource(path), role=role, family="SDXL",
            source="<script>attributed text</script>", expected_registry=ui.registry.snapshot()[1])
    dialog = _dialog(ui, role="")
    assert dialog.models.topLevelItemCount() == 3
    for index, role in ((1, "checkpoint"), (2, "lora"), (3, "vae")):
        dialog.role_tabs.setCurrentIndex(index)
        _wait(ui.app, lambda: dialog._task is None)
        assert dialog.models.topLevelItemCount() == 1
        assert dialog.models.topLevelItem(0).data(0, 256).role == role
        dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
        assert "<script>attributed text</script>" in dialog.resource_details.toPlainText()
        assert not dialog.selected_resource_id
    dialog.reject()
    reopened = _dialog(ui, role="")
    assert reopened.models.topLevelItemCount() == 3


def test_constrained_selector_cannot_switch_to_another_role(ui):
    dialog = _dialog(ui, role="vae")
    assert dialog.role_tabs.count() == 1
    assert dialog.role_tabs.tabText(0) == "VAEs"
    assert dialog.role_tabs.tabData(0) == "vae"


def test_details_explain_missing_registered_location(ui, tmp_path):
    identity = ui.registry.register(inspect_model_resource(_model(tmp_path / "unavailable.safetensors")),
        role="checkpoint", family="SDXL", expected_registry=ui.registry.snapshot()[1])
    snapshot, revision = ui.registry.snapshot()
    snapshot["resources"][identity]["locations"] = []
    ui.registry._save(snapshot, revision)
    dialog = _dialog(ui)
    dialog.browser.cards.setCurrentRow(0)
    assert "No local location" in dialog.resource_details.toPlainText()
    assert "Stored model" not in dialog.resource_details.toPlainText()


def test_card_choice_survives_sort_reload_and_view_changes(ui, tmp_path):
    for index, name in enumerate(("Zebra", "Apple", "Middle")):
        path = _model(tmp_path / f"{name}.safetensors", payload=index.to_bytes(4, "little"))
        ui.registry.register(inspect_model_resource(path), role="checkpoint", family="SDXL",
            expected_registry=ui.registry.snapshot()[1])
    dialog = _dialog(ui)
    dialog.browser.cards.setCurrentRow(2)
    selected = dialog._current_row().resource_id
    dialog.browser.sort_order.setCurrentIndex(dialog.browser.sort_order.findData("name"))
    assert dialog._current_row().resource_id == selected
    dialog.reload_button.click()
    _wait(ui.app, lambda: dialog._task is None)
    assert dialog._current_row().resource_id == selected
    dialog.browser.view_mode.setCurrentIndex(dialog.browser.view_mode.findData("list"))
    assert dialog._current_row().resource_id == selected
    dialog.reject()
    assert not dialog.selected_resource_id


def test_protected_selection_holds_before_registry_resolution(ui, tmp_path, monkeypatch):
    protected = tmp_path / "library"
    protected.mkdir()
    path = _model(protected / "model.safetensors")
    ui.registry.register(
        inspect_model_resource(path), role="upscaler", family="ESRGAN",
        expected_registry=ui.registry.snapshot()[1])
    dialog = _dialog(ui, role="upscaler", family="ESRGAN", protected_roots=(protected,))
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    calls = []
    monkeypatch.setattr(ui.registry, "resolve", lambda *args, **kwargs: calls.append(args))
    dialog.use_button.click()
    _wait(ui.app, lambda: dialog._task is None)
    assert not calls and not dialog.selected_resource_id
    assert "separate from image libraries" in dialog.status.text()


def test_managed_pack_preview_registration_and_explicit_use(ui, tmp_path):
    from core.ai_interrogation import WD_EVA02_MODEL
    from core.managed_model_identity import InstalledComponentModelSource
    from tests.test_managed_model_identity import pack
    settings = SimpleNamespace(ai_models_directory=str(tmp_path / "managed"))
    source = InstalledComponentModelSource(settings)
    pack(source.target(WD_EVA02_MODEL))
    dialog = _dialog(ui, role="tagger", settings=settings)
    assert dialog.preview_pack_button.isVisible()
    dialog.managed_models.setCurrentIndex(dialog.managed_models.findData(WD_EVA02_MODEL))
    dialog.preview_pack_button.click()
    _wait(ui.app, lambda: dialog._task is None)
    assert dialog._pack_preview is not None
    assert not ui.registry.path.exists()  # Preview did not publish.
    assert dialog.register_pack_button.isEnabled()
    dialog.register_pack_button.click()
    _wait(ui.app, lambda: dialog._task is None and dialog.models.topLevelItemCount() == 1)
    assert not dialog.selected_resource_id
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    dialog.use_button.click()
    _wait(ui.app, lambda: dialog._task is None)
    assert dialog.selected_resource_id.startswith("pack-sha256:")
    assert dialog.selected_component_model_id == WD_EVA02_MODEL
    assert vars(settings) == {"ai_models_directory": str(tmp_path / "managed")}


@pytest.mark.parametrize("role", ["tagger", "captioner"])
def test_setup_choice_stages_only_existing_preparation_controls(ui, monkeypatch, role):
    from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog
    from core.ai_interrogation import WD_EVA02_MODEL, JOYCAPTION_MODEL
    from qt_app.pages import SetupPage
    import qt_app.model_selector_dialog as module
    combo = QComboBox(); combo.addItem("Before", "before"); combo.addItem("Joy", JOYCAPTION_MODEL)
    check = QCheckBox()
    settings = SimpleNamespace(ai_models_directory="unchanged", plain_language_model="before", enabled_wd_taggers=[])
    owner = SimpleNamespace(settings=settings, state=SimpleNamespace(jobs=ui.jobs),
        plain_language_model=combo, wd_taggers={WD_EVA02_MODEL: check})
    class Choice:
        def __init__(self, *args, **kwargs):
            assert kwargs["role"] == role
            self.selected_component_model_id = WD_EVA02_MODEL if role == "tagger" else JOYCAPTION_MODEL
        def exec(self):
            return QDialog.Accepted
    monkeypatch.setattr(module, "ModelSelectorDialog", Choice)
    SetupPage.choose_preparation_resource(owner, role)
    assert check.isChecked() if role == "tagger" else combo.currentData() == JOYCAPTION_MODEL
    assert settings.plain_language_model == "before" and settings.enabled_wd_taggers == []
