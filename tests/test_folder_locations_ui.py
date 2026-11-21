from unittest.mock import Mock

from core.model_resource_registry import ModelResourceRegistry
from core.model_workspace import ModelWorkspace
from core.resolution_workflow import load_resolution_settings
from core.settings import AppSettings


def test_tiered_model_folders_save_atomically_reopen_and_retain_drafts(qt_test_scope, tmp_path):
    from qt_app.folder_locations import FolderLocationsWidget
    registry = ModelResourceRegistry(tmp_path / "registry.json")
    editor = FolderLocationsWidget(None, registry=registry, resolution_path=tmp_path / "resize.json")
    archive, fast = tmp_path / "archive", tmp_path / "fast"
    editor.fields["default_destination"].setText(str(archive))
    policy = editor.storage_policy
    policy.mode.setCurrentIndex(policy.mode.findData("tiered"))
    assert policy.limit.value() == 100
    assert policy.reserve.value() == 20
    policy.fast_root.setText(str(fast))
    policy.limit.setValue(80)
    policy.set_override("family_policies", "Images:Anima", "keep_fast")
    assert editor.default_model_label.text() == "Archive folder"
    assert editor.dirty_groups() == ["models"]
    assert not registry.path.exists()
    assert editor.save_group("models"), editor.status.text()
    saved, _ = registry.snapshot()
    assert saved["workspace"]["default_destination"] == str(archive)
    assert saved["workspace"]["storage_policy"]["cache_limit_bytes"] == 80 * 2**30
    assert not archive.exists() and not fast.exists()
    reopened = FolderLocationsWidget(None, registry=registry, resolution_path=tmp_path / "resize.json")
    assert reopened.storage_policy.mode.currentData() == "tiered"
    assert not reopened.dirty_groups()
    reopened.fields["output_root"].setText(str(tmp_path / "pending resize"))
    reopened.storage_policy.limit.setValue(40)
    reopened.reload_group("models")
    assert reopened.storage_policy.limit.value() == 80
    assert reopened.fields["output_root"].text().endswith("pending resize")
    editor.storage_policy.fast_root.setText(str(archive / "unsafe"))
    assert not editor.save_group("models")
    assert registry.snapshot()[0] == saved
    assert editor.storage_policy.fast_root.text().endswith("unsafe")


def test_model_folder_failed_save_explains_repeated_leave_prompt_and_success_clears_it(qt_test_scope, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from qt_app.folder_locations import FolderLocationsWidget
    registry = ModelResourceRegistry(tmp_path / "registry.json")
    editor = FolderLocationsWidget(None, registry=registry, resolution_path=tmp_path / "resize.json")
    editor.fields["default_destination"].setText(str(tmp_path / "archive"))
    policy = editor.storage_policy
    policy.mode.setCurrentIndex(policy.mode.findData("tiered"))
    policy.fast_root.setText(str(tmp_path / "fast"))
    policy.limit.setValue(0)
    warnings = []
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Save)
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: warnings.append((a[1], a[2])))
    assert not editor.confirm_leave()
    assert warnings and warnings[0][0] == "Folder Changes Not Saved"
    assert "positive cache limit" in warnings[0][1]
    assert editor.dirty_groups() == ["models"]
    assert not registry.path.exists()
    policy.limit.setValue(100)
    assert editor.confirm_leave()
    assert not editor.dirty_groups()
    assert len(warnings) == 1
    assert editor.confirm_leave()  # Navigating again does not prompt.
    assert registry.snapshot()[0]["workspace"]["storage_policy"]["minimum_free_bytes"] == 20 * 2**30


def test_contextual_folder_failed_save_reveals_fast_task(qt_test_scope, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from qt_app.folder_locations import FolderLocationsWidget

    registry = ModelResourceRegistry(tmp_path / "registry.json")
    editor = FolderLocationsWidget(AppSettings(), registry=registry,
                                   resolution_path=tmp_path / "resize.json",
                                   task_navigation=True)
    editor.fields["default_destination"].setText(str(tmp_path / "archive"))
    policy = editor.storage_policy
    policy.mode.setCurrentIndex(policy.mode.findData("tiered"))
    policy.fast_root.setText(str(tmp_path / "fast"))
    policy.limit.setValue(0)
    editor.task_nav.setCurrentRow(0)
    warnings = []
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Save)
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: warnings.append(a[2]))

    assert not editor.confirm_leave()
    assert editor.task_nav.currentItem().text() == "Fast storage"
    assert editor.model_sections.currentIndex() == 1
    assert "positive cache limit" in editor.group_status["models"].text()
    assert warnings and "draft is still here" in warnings[0]
    assert editor.dirty_groups() == ["models"]
    policy.limit.setValue(100)
    assert editor.confirm_leave()
    assert not editor.dirty_groups()


def test_model_destination_preview_names_role_paths_and_keeps_customization_collapsed(qt_test_scope, tmp_path):
    from qt_app.folder_locations import FolderLocationsWidget
    editor = FolderLocationsWidget(None, registry=ModelResourceRegistry(tmp_path / "registry.json"),
        resolution_path=tmp_path / "resize.json")
    root = tmp_path / "models" / "Images" / "SDXL"
    editor.fields["default_destination"].setText(str(tmp_path / "models"))
    editor.family_destinations.set_destinations({"Images:SDXL": str(root)})
    assert editor.folder_details.isHidden()
    text = editor.model_destination_preview.text()
    assert f"Main model: {root / 'Main Models'}" in text
    assert f"LoRA: {root / 'LoRAs'}" in text
    assert f"VAE: {root / 'VAEs'}" in text
    assert f"Text encoder: {root / 'Text Encoders'}" in text
    editor.folder_details_button.click()
    assert not editor.folder_details.isHidden()
    exact = str(tmp_path / "special-vae")
    editor.overrides.add_override("vae", "SDXL", exact)
    assert f"VAE: {exact} (explicit role and family override)" in editor.model_destination_preview.text()
    assert f"LoRA: {root / 'LoRAs'}" in editor.model_destination_preview.text()


def test_tier_editor_stale_save_and_future_policy_preserve_registry(qt_test_scope, tmp_path):
    from qt_app.folder_locations import FolderLocationsWidget
    registry = ModelResourceRegistry(tmp_path / "registry.json")
    editor = FolderLocationsWidget(None, registry=registry, resolution_path=tmp_path / "resize.json")
    editor.fields["default_destination"].setText(str(tmp_path / "draft"))
    ModelWorkspace(registry).save_destinations(str(tmp_path / "other"), {}, expected_registry=registry.snapshot()[1])
    saved = registry.snapshot()[0]
    assert not editor.save_group("models")
    assert registry.snapshot()[0] == saved
    assert editor.fields["default_destination"].text().endswith("draft")
    value, token = registry.snapshot()
    value["workspace"]["storage_policy"] = {"schema_version": 999, "future": True}
    with registry._writer():
        registry._save(value, token)
    editor.storage_policy.fast_root.setText("keep this draft")
    editor.reload_group("models")
    assert editor.fields["default_destination"].text().endswith("draft")
    assert editor.storage_policy.fast_root.text() == "keep this draft"
    editor.reload()
    assert editor._model_token is None
    assert not editor.save_group("models")
    assert registry.snapshot()[0] == value


def _history_widget(tmp_path):
    from qt_app.folder_locations import FolderLocationsWidget
    settings = AppSettings(ingest_directory=str(tmp_path / "incoming"), library_profiles=[{
        "schema_version": 1, "stable_id": "studio", "name": "Studio", "root": str(tmp_path / "source"), "role": "local_only"}])
    path = tmp_path / "settings.json"
    settings.save(path)
    widget = FolderLocationsWidget(settings, registry=ModelResourceRegistry(tmp_path / "models.json"), resolution_path=tmp_path / "policy.json", settings_path=path)
    return widget, settings, path


def _stage_history(widget, tmp_path):
    editor = widget.history_editor
    editor.zone.setText(str(tmp_path / "private"))
    editor.history.setText(str(tmp_path / "private" / "studio"))
    editor.private.setChecked(True)
    editor.enabled.setChecked(True)


def test_history_save_reopen_disable_and_retained_store_protection(qt_test_scope, tmp_path):
    from qt_app.folder_locations import FolderLocationsWidget
    widget, settings, path = _history_widget(tmp_path)
    assert "Not Configured" in widget.history_editor.state.text()
    _stage_history(widget, tmp_path)
    assert widget.dirty_groups() == ["history"]
    assert widget.save_group("history"), widget.status.text()
    assert not widget.dirty_groups()
    assert "Configured" in widget.history_editor.state.text()
    assert not (tmp_path / "private").exists()
    reopened = FolderLocationsWidget(AppSettings.load(path), registry=widget.registry, resolution_path=widget.resolution_path, settings_path=path)
    assert reopened.history_editor.enabled.isChecked()
    reopened.history_editor.enabled.setChecked(False)
    assert reopened.save_group("history"), reopened.status.text()
    assert "Disabled" in reopened.history_editor.state.text()
    assert "1 disabled or retired" in reopened.history_editor.retained.text()
    reopened.fields["output_root"].setText(str(tmp_path / "private" / "studio" / "resize"))
    assert not reopened.save_group("resize")
    assert "separate" in reopened.status.text()


def test_history_source_switch_and_discard_preserve_other_drafts(qt_test_scope, tmp_path):
    widget, settings, path = _history_widget(tmp_path)
    _stage_history(widget, tmp_path)
    editor = widget.history_editor
    editor.source.setCurrentIndex(editor.source.findData("ingest"))
    assert editor.zone.text() == ""
    editor.source.setCurrentIndex(editor.source.findData("library:studio"))
    assert editor.history.text() == str(tmp_path / "private" / "studio")
    widget.fields["ingest_directory"].setText(str(tmp_path / "incoming-draft"))
    widget.reload_group("history")
    assert widget.history_editor.history.text() == ""
    assert widget.dirty_groups() == ["app"]
    assert AppSettings.load(path).history_storage == {}


def test_history_error_and_close_cancel_leave_draft_and_disk_unchanged(qt_test_scope, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    widget, settings, path = _history_widget(tmp_path)
    before = path.read_bytes()
    _stage_history(widget, tmp_path)
    widget.history_editor.private.setChecked(False)
    assert not widget.save_group("history")
    assert "designate" in widget.status.text()
    assert path.read_bytes() == before
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Cancel)
    assert not widget.confirm_leave()
    assert widget.dirty_groups() == ["history"]
    widget.history_editor.private.setChecked(True)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Save)
    assert widget.confirm_leave()
    assert AppSettings.load(path).history_storage


def test_history_stale_disk_error_then_group_reload_keeps_other_drafts(qt_test_scope, tmp_path):
    from core.history_configuration import stage_binding, source_signature
    widget, settings, path = _history_widget(tmp_path)
    _stage_history(widget, tmp_path)
    other = AppSettings.load(path)
    value = stage_binding(other, {}, "library:studio", str(tmp_path / "elsewhere"), str(tmp_path / "elsewhere" / "history"), private_local=True)
    other.update_history_storage(value, expected={}, expected_sources=source_signature(other), path=path)
    widget.fields["ingest_directory"].setText(str(tmp_path / "incoming-draft"))
    assert not widget.save_group("history")
    assert "changed elsewhere" in widget.status.text()
    widget.reload_group("history")
    assert widget.history_editor.history.text() == str(tmp_path / "elsewhere" / "history")
    assert widget.dirty_groups() == ["app"]


def test_unknown_history_ui_holds_original_and_displays_explanation(qt_test_scope, tmp_path):
    from PySide6.QtWidgets import QPushButton
    widget, settings, path = _history_widget(tmp_path)
    settings.history_storage = {"schema_version": 999, "future": {"keep": True}}
    widget.history_editor.reload()
    assert not widget.history_editor.history.isEnabled()
    assert not next(button for button in widget.groups["history"].findChildren(QPushButton) if button.text() == "Save History Locations").isEnabled()
    assert "unsupported" in widget.history_editor.state.text()
    assert not widget.save_group("history")
    assert settings.history_storage == {"schema_version": 999, "future": {"keep": True}}


def test_history_unavailable_storage_preserves_draft_and_settings(qt_test_scope, tmp_path, monkeypatch):
    import core.history_configuration as history
    widget, settings, path = _history_widget(tmp_path)
    _stage_history(widget, tmp_path)
    before = path.read_bytes()
    monkeypatch.setattr(history, "check_storage", Mock(side_effect=OSError("Selected history storage is unavailable")))
    assert not widget.save_group("history")
    assert "unavailable" in widget.status.text()
    assert widget.dirty_groups() == ["history"]
    assert settings.history_storage == {}
    assert path.read_bytes() == before


def test_shared_editor_saves_existing_owners_and_does_not_move_files(qt_test_scope, tmp_path):
    from qt_app.folder_locations import FolderLocationsWidget
    settings = AppSettings(ai_models_directory=str(tmp_path / "analysis"))
    settings.save = Mock()
    registry = ModelResourceRegistry(tmp_path / "models.json")
    policy = tmp_path / "policy.json"
    widget = FolderLocationsWidget(settings, registry=registry, resolution_path=policy)
    widget.fields["external_write_backup_directory"].setText(str(tmp_path / "backups"))
    assert widget.save_group("app"), widget.status.text()
    assert settings.external_write_backup_directory == str(tmp_path / "backups")
    widget.fields["default_destination"].setText(str(tmp_path / "models"))
    widget.overrides.add_override("lora", "SDXL", str(tmp_path / "lora"))
    assert widget.save_group("models"), widget.status.text()
    snapshot, _ = registry.snapshot()
    assert ModelWorkspace(registry).destination(snapshot, role="lora", family="SDXL") == str(tmp_path / "lora")
    widget.fields["output_root"].setText(str(tmp_path / "versions"))
    assert widget.save_group("resize"), widget.status.text()
    assert load_resolution_settings(policy)["output_root"] == str(tmp_path / "versions")
    assert not (tmp_path / "versions").exists()
    assert not (tmp_path / "models").exists()


def test_analysis_group_and_family_template_keep_existing_settings_and_local_feedback(qt_test_scope, tmp_path):
    from qt_app.folder_locations import FolderLocationsWidget
    settings = AppSettings(ai_models_directory=str(tmp_path / "old-analysis"))
    settings.save = Mock()
    registry = ModelResourceRegistry(tmp_path / "models.json")
    widget = FolderLocationsWidget(settings, registry=registry, resolution_path=tmp_path / "policy.json")
    assert "analysis" in widget.groups
    widget.fields["ai_models_directory"].setText(str(tmp_path / "analysis"))
    assert widget.dirty_groups() == ["analysis"]
    assert widget.save_group("analysis"), widget.group_status["analysis"].text()
    assert settings.ai_models_directory == str(tmp_path / "analysis")
    assert "saved" in widget.group_status["analysis"].text().lower()
    widget.fields["default_destination"].setText(str(tmp_path / "models"))
    widget.family_root.setText(str(tmp_path / "models"))
    widget.stage_family_template()
    assert widget.family_destinations.mapping()["Images:SDXL"] == str(tmp_path / "models" / "Images" / "SDXL")
    assert not (tmp_path / "models").exists()
    assert widget.save_group("models"), widget.group_status["models"].text()
    assert not (tmp_path / "models").exists()
    snapshot, _ = registry.snapshot()
    assert ModelWorkspace(registry).destination(snapshot, role="lora", family="SDXL") == str(
        tmp_path / "models" / "Images" / "SDXL" / "LoRAs")


def test_group_local_reload_keeps_other_folder_drafts(qt_test_scope, tmp_path):
    from qt_app.folder_locations import FolderLocationsWidget
    settings = AppSettings(ai_models_directory=str(tmp_path / "analysis"))
    settings.save = Mock()
    registry = ModelResourceRegistry(tmp_path / "models.json")
    widget = FolderLocationsWidget(settings, registry=registry, resolution_path=tmp_path / "policy.json")
    widget.fields["ingest_directory"].setText(str(tmp_path / "pending-incoming"))
    widget.fields["ai_models_directory"].setText(str(tmp_path / "pending-analysis"))
    widget.fields["default_destination"].setText(str(tmp_path / "pending-models"))
    widget.reload_group("analysis")
    assert widget.fields["ai_models_directory"].text() == str(tmp_path / "analysis")
    assert widget.fields["ingest_directory"].text() == str(tmp_path / "pending-incoming")
    assert widget.fields["default_destination"].text() == str(tmp_path / "pending-models")
    widget.reload_group("models")
    assert widget.fields["default_destination"].text() == ""
    assert widget.fields["ingest_directory"].text() == str(tmp_path / "pending-incoming")
    assert widget.dirty_groups() == ["app"]


def test_storage_and_resize_discard_controls_keep_ai_drafts(qt_test_scope, tmp_path):
    from PySide6.QtWidgets import QPushButton
    from qt_app.folder_locations import FolderLocationsWidget

    settings = AppSettings(ai_models_directory=str(tmp_path / "analysis"))
    settings.save = Mock()
    widget = FolderLocationsWidget(
        settings, registry=ModelResourceRegistry(tmp_path / "models.json"),
        resolution_path=tmp_path / "policy.json",
    )
    widget.fields["ingest_directory"].setText(str(tmp_path / "pending-incoming"))
    widget.fields["ai_models_directory"].setText(str(tmp_path / "pending-analysis"))
    widget.fields["default_destination"].setText(str(tmp_path / "pending-models"))
    widget.fields["output_root"].setText(str(tmp_path / "pending-versions"))

    for key, title in (("app", "Images and backups"),
                       ("analysis", "AI analysis model storage"),
                       ("models", "Model locations"),
                       ("resize", "Protected resize versions")):
        controls = [button for button in widget.groups[key].findChildren(QPushButton)
                    if button.text() == "Discard Changes"]
        assert len(controls) == 1
        assert controls[0].accessibleName() == "Discard " + title + " changes"
    assert not any(button.text() == "Reload Saved Folders"
                   for button in widget.findChildren(QPushButton))

    app_discard = next(button for button in widget.groups["app"].findChildren(QPushButton)
                       if button.text() == "Discard Changes")
    app_discard.click()
    assert widget.fields["ingest_directory"].text() == str(settings.ingest_directory or "")
    assert widget.fields["ai_models_directory"].text() == str(tmp_path / "pending-analysis")
    assert widget.fields["default_destination"].text() == str(tmp_path / "pending-models")
    assert widget.fields["output_root"].text() == str(tmp_path / "pending-versions")
    assert widget.dirty_groups() == ["analysis", "models", "resize"]

    resize_discard = next(button for button in widget.groups["resize"].findChildren(QPushButton)
                          if button.text() == "Discard Changes")
    resize_discard.click()
    assert widget.fields["output_root"].text() == load_resolution_settings(tmp_path / "policy.json")["output_root"]
    assert widget.dirty_groups() == ["analysis", "models"]


def test_resize_handoff_reloads_folders_keeps_policy_draft_and_revokes_changed_permission(qt_test_scope, tmp_path, monkeypatch):
    from core.background_jobs import BackgroundJobManager
    from core.resolution_workflow import save_resolution_settings
    from core.folder_locations import save_version_folders
    from qt_app.resolution_dialog import ResolutionDialog
    import qt_app.folder_locations as module
    path = tmp_path / "policy.json"
    value = load_resolution_settings(path)
    value.update(automatic_upscale=True, upscale_output_root=str(tmp_path / "old"))
    save_resolution_settings(value, path)
    jobs = BackgroundJobManager()
    dialog = ResolutionDialog(jobs, settings_file=path)
    try:
        dialog.lower_mp.setValue(2.5)
        assert dialog.output_root.isReadOnly() and dialog.upscale_output_root.isReadOnly()
        def edit(*args, **kwargs):
            save_version_folders(dict(value, upscale_output_root=str(tmp_path / "new")), path=path, expected=value)
        monkeypatch.setattr(module, "open_folder_locations", edit)
        dialog._choose_output()
        assert dialog.upscale_output_root.text() == str(tmp_path / "new")
        assert not dialog.automatic_upscale.isChecked()
        assert dialog.lower_mp.value() == 2.5
        dialog.save_policy()
        assert load_resolution_settings(path)["policy"]["lower_mp"] == 2.5
    finally:
        dialog.close()
        jobs.shutdown()


def test_app_save_cannot_engulf_acquired_models(qt_test_scope, tmp_path):
    from qt_app.folder_locations import FolderLocationsWidget
    settings = AppSettings(ai_models_directory=str(tmp_path / "analysis"))
    settings.save = Mock()
    registry = ModelResourceRegistry(tmp_path / "models.json")
    _, token = registry.snapshot()
    ModelWorkspace(registry).save_destinations(str(tmp_path / "models"), {}, expected_registry=token)
    editor = FolderLocationsWidget(settings, registry=registry, resolution_path=tmp_path / "policy.json")
    editor.fields["external_write_backup_directory"].setText(str(tmp_path / "models" / "backup"))
    assert not editor.save_group("app")
    assert "separate" in editor.status.text()
    settings.save.assert_not_called()


def test_two_editors_sync_saved_values_and_keep_conflicting_drafts(qt_test_scope, tmp_path):
    from qt_app.folder_locations import FolderLocationsWidget
    settings = AppSettings(ai_models_directory=str(tmp_path / "analysis"))
    settings.save = Mock()
    registry = ModelResourceRegistry(tmp_path / "models.json")
    path = tmp_path / "policy.json"
    first = FolderLocationsWidget(settings, registry=registry, resolution_path=path)
    second = FolderLocationsWidget(settings, registry=registry, resolution_path=path)
    first.fields["external_write_backup_directory"].setText(str(tmp_path / "backup"))
    assert first.save_group("app")
    assert second.fields["external_write_backup_directory"].text() == str(tmp_path / "backup")
    second.fields["external_write_backup_directory"].setText(str(tmp_path / "draft"))
    first.fields["external_write_backup_directory"].setText(str(tmp_path / "new"))
    assert first.save_group("app")
    assert second.fields["external_write_backup_directory"].text() == str(tmp_path / "draft")
    assert not second.save_group("app")
    assert settings.external_write_backup_directory == str(tmp_path / "new")


def test_folder_dialog_cancel_keeps_unsaved_draft(qt_test_scope, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from qt_app.folder_locations import FolderLocationsDialog, FolderLocationsWidget
    dialog = FolderLocationsDialog()
    settings = AppSettings(ai_models_directory=str(tmp_path / "analysis"))
    settings.save = Mock()
    editor = FolderLocationsWidget(settings, dialog,
        registry=ModelResourceRegistry(tmp_path / "models.json"), resolution_path=tmp_path / "policy.json")
    dialog.editor = editor
    editor.fields["external_write_backup_directory"].setText(str(tmp_path / "pending"))
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Cancel)
    assert not editor.confirm_leave()
    assert editor.dirty_groups() == ["app"]
    settings.save.assert_not_called()
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Discard)
    assert editor.confirm_leave()
    assert not editor.dirty_groups()


def test_model_folder_table_preserves_saved_roles_families_and_fallbacks(qt_test_scope, tmp_path):
    from qt_app.folder_locations import FolderLocationsWidget
    registry = ModelResourceRegistry(tmp_path / "models.json")
    service = ModelWorkspace(registry)
    default = str(tmp_path / "models")
    overrides = {"upscaler": str(tmp_path / "upscalers"), "lora": str(tmp_path / "loras"),
                 "lora:SDXL": str(tmp_path / "SDXL loras"), "checkpoint:Custom:Family": str(tmp_path / "custom")}
    service.save_destinations(default, overrides, expected_registry=registry.snapshot()[1])
    editor = FolderLocationsWidget(None, registry=registry, resolution_path=tmp_path / "policy.json")
    assert editor.overrides.mapping() == overrides
    assert not editor.dirty_groups()
    assert editor.save_group("models"), editor.status.text()
    snapshot, _ = registry.snapshot()
    assert snapshot["workspace"]["destination_overrides"] == overrides
    assert service.destination(snapshot, role="lora", family="SDXL") == overrides["lora:SDXL"]
    assert service.destination(snapshot, role="lora", family="Other") == overrides["lora"]
    assert service.destination(snapshot, role="checkpoint", family="Other") == default


def test_model_folder_table_browse_remove_are_staged_and_duplicates_block_save(qt_test_scope, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QLineEdit, QPushButton
    from qt_app.folder_locations import FolderLocationsWidget
    import qt_app.folder_locations as module
    registry = ModelResourceRegistry(tmp_path / "models.json")
    editor = FolderLocationsWidget(None, registry=registry, resolution_path=tmp_path / "policy.json")
    editor.fields["default_destination"].setText(str(tmp_path / "models"))
    table = editor.overrides.table
    editor.overrides.add_button.click()
    purpose = table.cellWidget(0, 0)
    purpose.setCurrentIndex(purpose.findData("upscaler"))
    chosen = str(tmp_path / "Upscale models Ω")
    monkeypatch.setattr(module.QFileDialog, "getExistingDirectory", lambda *a, **k: chosen)
    table.cellWidget(0, 2).findChild(QPushButton).click()
    assert table.cellWidget(0, 2).findChild(QLineEdit).text() == chosen
    assert not registry.path.exists()
    editor.overrides.add_override("upscaler", "", chosen)
    assert not editor.save_group("models")
    assert "repeat" in editor.status.text()
    assert not registry.path.exists()
    table.setCurrentCell(1, 0)
    editor.overrides.remove_button.click()
    assert editor.save_group("models"), editor.status.text()
    assert registry.snapshot()[0]["workspace"]["destination_overrides"] == {"upscaler": chosen}
    assert not (tmp_path / "Upscale models Ω").exists()
    table.setCurrentCell(0, 0)
    editor.overrides.remove_button.click()
    assert editor.dirty_groups() == ["models"]
    assert registry.snapshot()[0]["workspace"]["destination_overrides"] == {"upscaler": chosen}
    assert editor.save_group("models")
    assert registry.snapshot()[0]["workspace"]["destination_overrides"] == {}


def test_model_folder_table_retains_unknown_roles_and_blocks_incomplete_rows(qt_test_scope, tmp_path):
    import pytest
    from qt_app.folder_locations import ModelFolderOverrides
    editor = ModelFolderOverrides()
    editor.set_overrides({"future_role:FutureFamily": str(tmp_path / "future")})
    assert editor.rows() == (("future_role", "FutureFamily", str(tmp_path / "future")),)
    with pytest.raises(ValueError, match="supported model purpose"):
        editor.mapping()
    editor.set_overrides({})
    editor.add_override("upscaler")
    with pytest.raises(ValueError, match="Choose a folder"):
        editor.mapping()
    editor.set_overrides({f"lora:Family{index}": str(tmp_path / str(index)) for index in range(100)})
    assert not editor.add_button.isEnabled()
    assert len(editor.mapping()) == 100
