"""Synthetic Setup integration for explicit saved global-data history."""
import json
from unittest.mock import Mock

from core.settings import AppSettings
from core.model_resource_registry import ModelResourceRegistry
from core.structured_history_configuration import stage_binding, authority_signature


def rig(tmp_path):
    from qt_app.folder_locations import FolderLocationsWidget
    path = tmp_path / "profile" / "settings.json"
    settings = AppSettings(ingest_directory=str(tmp_path / "incoming"))
    settings.save(path)
    widget = FolderLocationsWidget(settings, registry=ModelResourceRegistry(tmp_path / "models.json"),
        resolution_path=tmp_path / "resize.json", settings_path=path)
    return widget, settings, path


def stage(widget, tmp_path):
    editor = widget.structured_history_editor
    editor.zone.setText(str(tmp_path / "private"))
    editor.history.setText(str(tmp_path / "private" / "global"))
    editor.private.setChecked(True)
    editor.enabled.setChecked(True)
    editor.domains["collections"].setChecked(True)


def test_explicit_scope_save_reopen_disable_retains_store(qt_test_scope, tmp_path):
    from qt_app.folder_locations import FolderLocationsWidget
    widget, settings, path = rig(tmp_path)
    editor = widget.structured_history_editor
    assert not any(field.isChecked() for field in editor.domains.values())
    assert not editor.enabled.isChecked()
    stage(widget, tmp_path)
    assert widget.dirty_groups() == ["structured_history"]
    assert widget.save_group("structured_history"), widget.status.text()
    assert not widget.dirty_groups()
    assert "Configured" in editor.state.text()
    assert not (tmp_path / "private").exists()
    reopened = FolderLocationsWidget(AppSettings.load(path), registry=widget.registry,
        resolution_path=widget.resolution_path, settings_path=path)
    assert reopened.structured_history_editor.domains["collections"].isChecked()
    assert not reopened.structured_history_editor.domains["allowed_details"].isChecked()
    reopened.structured_history_editor.enabled.setChecked(False)
    assert reopened.save_group("structured_history"), reopened.status.text()
    assert "Disabled" in reopened.structured_history_editor.state.text()
    assert "1 disabled or retired" in reopened.structured_history_editor.retained.text()
    reopened.fields["output_root"].setText(str(tmp_path / "private" / "global" / "resize"))
    assert not reopened.save_group("resize")
    assert "separate" in reopened.status.text()


def test_missing_scope_or_designation_preserves_draft(qt_test_scope, tmp_path):
    widget, settings, path = rig(tmp_path)
    stage(widget, tmp_path)
    before = path.read_bytes()
    editor = widget.structured_history_editor
    editor.domains["collections"].setChecked(False)
    assert not widget.save_group("structured_history")
    assert "domains" in widget.status.text()
    editor.domains["collections"].setChecked(True)
    editor.private.setChecked(False)
    assert not widget.save_group("structured_history")
    assert "designate" in widget.status.text()
    assert path.read_bytes() == before
    assert widget.dirty_groups() == ["structured_history"]


def test_group_discard_reloads_saved_scope_and_preserves_other_drafts(qt_test_scope, tmp_path):
    widget, settings, path = rig(tmp_path)
    stage(widget, tmp_path)
    other = AppSettings.load(path)
    value = stage_binding(other, {}, path, tmp_path / "other", tmp_path / "other" / "history",
        domains=("allowed_details",), private_local=True)
    other.update_structured_history_storage(value, expected={}, expected_authority=authority_signature(other, path), path=path)
    widget.fields["ingest_directory"].setText(str(tmp_path / "draft"))
    assert not widget.save_group("structured_history")
    assert "changed" in widget.status.text()
    widget.reload_group("structured_history")
    assert widget.structured_history_editor.domains["allowed_details"].isChecked()
    assert not widget.structured_history_editor.domains["collections"].isChecked()
    assert widget.dirty_groups() == ["app"]


def test_future_configuration_read_only_preserved(qt_test_scope, tmp_path):
    from PySide6.QtWidgets import QPushButton
    widget, settings, path = rig(tmp_path)
    settings.structured_history_storage = {"schema_version": 999, "future": "retain"}
    editor = widget.structured_history_editor
    editor.reload()
    assert not editor.history.isEnabled()
    save = next(button for button in widget.groups["structured_history"].findChildren(QPushButton)
        if button.text() == "Save Global History Locations")
    assert not save.isEnabled()
    assert not widget.save_group("structured_history")
    assert "unsupported" in editor.state.text()
    assert settings.structured_history_storage["future"] == "retain"


def test_unavailable_location_keeps_configuration_and_draft(qt_test_scope, tmp_path, monkeypatch):
    import core.structured_history_configuration as history
    widget, settings, path = rig(tmp_path)
    stage(widget, tmp_path)
    before = path.read_bytes()
    monkeypatch.setattr(history, "check_storage", Mock(side_effect=OSError("Selected storage unavailable")))
    assert not widget.save_group("structured_history")
    assert "unavailable" in widget.status.text()
    assert path.read_bytes() == before
    assert not settings.structured_history_storage
    assert widget.dirty_groups() == ["structured_history"]


def test_unrelated_concurrent_saved_preference_is_not_replaced(qt_test_scope, tmp_path):
    widget, settings, path = rig(tmp_path)
    stage(widget, tmp_path)
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["future_preference"] = "newer"
    path.write_text(json.dumps(payload), encoding="utf-8")
    assert widget.save_group("structured_history"), widget.status.text()
    assert json.loads(path.read_text(encoding="utf-8"))["future_preference"] == "newer"


def test_leave_cancel_then_save_only_exact_dirty_group(qt_test_scope, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    widget, settings, path = rig(tmp_path)
    stage(widget, tmp_path)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Cancel)
    assert not widget.confirm_leave()
    assert not AppSettings.load(path).structured_history_storage
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Save)
    assert widget.confirm_leave()
    assert AppSettings.load(path).structured_history_storage


def test_setup_search_reveals_global_scope_without_saving(qt_test_scope):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from qt_app.pages import SetupPage
    settings = AppSettings()
    settings.save = Mock()
    page = SetupPage(settings)
    page.resize(1760, 900)
    page.show()
    page.navigator.search.setText("global history")
    QApplication.processEvents()
    page.navigator.search.setFocus()
    QTest.keyClick(page.navigator.search, Qt.Key_Return)
    QApplication.processEvents()
    assert page.folder_locations.groups["structured_history"].isVisible()
    assert page.navigator.current_section == "libraries_storage"
    settings.save.assert_not_called()
    page.close()
