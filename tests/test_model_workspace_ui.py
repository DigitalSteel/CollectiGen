from __future__ import annotations

import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.background_jobs import BackgroundJobManager
from core.model_resource_registry import ModelResourceRegistry
from tests.test_model_workspace import model_bytes
from tests.test_swarm_model_import import setup as swarm_import_setup


def discard_synthetic_notes_and_close(dialog):
    """Discard only this test's drafts after assertions;never grant runtime consent."""
    dialog._note_identity = ""
    dialog._note_drafts.clear()
    dialog.reject()


def wait(app, predicate):
    deadline = time.monotonic() + 8
    while not predicate() and time.monotonic() < deadline:
        app.processEvents(); time.sleep(.005)
    app.processEvents()
    assert predicate()


def test_artwork_entry_apply_return_preserves_query_selection_and_notes(ui, tmp_path):
    from PIL import Image
    from PySide6.QtCore import Qt
    from core.model_resource_registry import inspect_model_resource
    model = tmp_path / "artwork-model.safetensors"; model.write_bytes(model_bytes())
    identity = ui.registry.register(inspect_model_resource(model), role="lora", family="SDXL", expected_registry=ui.registry.snapshot()[1])
    ui.dialog._load(); wait(ui.app, lambda: ui.dialog._task is None)
    ui.dialog.search.setText(identity); ui.dialog.models.setCurrentItem(ui.dialog.models.topLevelItem(0))
    ui.dialog.notes.setPlainText("Pending artwork-independent notes")
    command = next(value for value in ui.dialog._ribbon_commands() if value.key == "models.artwork")
    assert command.group == "Local Models"
    ui.dialog._open_artwork(); child = ui.dialog._artwork_dialog
    ui.app.processEvents(); wait(ui.app, lambda: child._task is None and bool(child._revision))
    source = tmp_path / "artwork.png"; Image.new("RGB", (40, 40), "blue").save(source)
    child.preview_path(source); wait(ui.app, lambda: child._task is None)
    child.apply.click(); wait(ui.app, lambda: child._task is None)
    assert child.has_changed, child.status.text()
    child.reject(); wait(ui.app, lambda: ui.dialog._task is None)
    assert ui.dialog.search.text() == identity
    assert ui.dialog.models.currentItem().data(0, Qt.UserRole) == identity
    assert ui.dialog.notes.toPlainText() == "Pending artwork-independent notes"
    ui.dialog.collect_for_import = True
    ui.dialog._artwork_dialog = None; ui.dialog._open_artwork()
    assert ui.dialog._artwork_dialog is None
    assert "models.artwork" not in {value.key for value in ui.dialog._ribbon_commands()}


def test_swarm_artwork_models_entry_is_explicit_and_returns_with_drafts(ui, swarm_import_setup, tmp_path, monkeypatch):
    import base64
    from copy import deepcopy
    from PIL import Image
    from PySide6.QtCore import Qt
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    from core.swarm_model_artwork import MAX_ARTWORK_RESPONSE_BYTES
    importer, registry, _, transport, identity, selected = swarm_import_setup
    image = tmp_path / "swarm-inline.png"; Image.new("RGB", (64, 48), "teal").save(image)
    transport.model["preview_image"] = "data:image/png;base64," + base64.b64encode(image.read_bytes()).decode("ascii")
    def post(route, payload, *, max_bytes):
        assert route == "DescribeModel" and max_bytes == MAX_ARTWORK_RESPONSE_BYTES
        transport.calls.append((route, deepcopy(payload))); return {"model": deepcopy(transport.model)}
    monkeypatch.setattr(transport, "post", post)
    dialog = ModelWorkspaceDialog(registry, ui.jobs)
    factories = []
    dialog._swarm_metadata_service = lambda snapshot: factories.append(True) or importer
    ui.scope.show(dialog); wait(ui.app, lambda: dialog._task is None and hasattr(dialog, "_settings_snapshot"))
    try:
        dialog.search.setText(identity); dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
        dialog.notes.setPlainText("Pending notes across Swarm artwork")
        dialog._open_artwork(); child = dialog._artwork_dialog
        ui.scope.show(child, size=(1040, 940)); wait(ui.app, lambda: child._task is None and bool(child._revision))
        assert not factories and not transport.calls
        child.source_kind.setCurrentIndex(1)
        child.swarm_path.setCurrentIndex(child.swarm_path.findData(str(selected)))
        child.find_swarm.click(); wait(ui.app, lambda: child._task is None)
        assert factories == [True] and not transport.calls
        child.swarm_source.setCurrentIndex(1); child.read_swarm.click(); wait(ui.app, lambda: child._task is None)
        child.apply.click(); wait(ui.app, lambda: child._task is None)
        assert child.has_changed, child.status.text()
        child.reject(); wait(ui.app, lambda: dialog._task is None)
        assert dialog.search.text() == identity and dialog.models.currentItem().data(0, Qt.UserRole) == identity
        assert dialog.notes.toPlainText() == "Pending notes across Swarm artwork"
        calls = len(transport.calls); dialog._open_artwork(); reopened = dialog._artwork_dialog
        ui.scope.show(reopened); wait(ui.app, lambda: reopened._task is None and bool(reopened._revision))
        assert "SwarmUI" in reopened.source.toPlainText() and len(transport.calls) == calls
        assert factories == [True]
        reopened.reject()
    finally:
        discard_synthetic_notes_and_close(dialog)


def test_management_views_aggregate_declarations_preserve_drafts_and_scan_review(ui, tmp_path, monkeypatch):
    import sys
    from PySide6.QtCore import Qt
    from core.model_resource_registry import inspect_model_resource
    from core.model_workspace import IndexPreview
    slot_errors = []
    monkeypatch.setattr(sys, "excepthook", lambda kind, value, trace: slot_errors.append((kind, str(value))))
    model = tmp_path / "multiple.safetensors"; model.write_bytes(model_bytes())
    identity = ui.registry.register(inspect_model_resource(model), role="lora", family="SDXL", expected_registry=ui.registry.snapshot()[1])
    ui.registry.register(inspect_model_resource(model), role="checkpoint", family="Flux", expected_registry=ui.registry.snapshot()[1])
    ui.dialog._load(); wait(ui.app, lambda: ui.dialog._task is None)
    browser = ui.dialog.browser
    assert browser.cards.count() == 1
    row = browser.cards.item(0).data(Qt.UserRole)
    assert row.browser_key == ("models", identity)
    assert "lora / SDXL" in row.declaration_summary and "checkpoint / Flux" in row.declaration_summary
    browser.cards.setCurrentRow(0)
    assert ui.dialog.models.currentItem().data(0, Qt.UserRole) == identity
    ui.dialog.notes.setPlainText("Pending declaration-independent correction")
    scan = IndexPreview(tmp_path, (), (), ui.registry.snapshot()[1])
    ui.dialog._index_preview = scan
    for mode in ("cards", "thumbnails", "list", "details"):
        browser.view_mode.setCurrentIndex(browser.view_mode.findData(mode))
        browser.density.setCurrentIndex((browser.density.currentIndex() + 1) % 6)
        assert ui.dialog.models.currentItem().data(0, Qt.UserRole) == identity
        assert ui.dialog.notes.toPlainText() == "Pending declaration-independent correction"
        assert ui.dialog._index_preview is scan
    browser.reverse.setChecked(True)
    assert ui.dialog._index_preview is scan and identity in ui.dialog._note_drafts
    ui.dialog.search.setText("No such model")
    assert browser.cards.count() == 0 and identity in ui.dialog._note_drafts
    ui.dialog.search.clear(); browser.cards.setCurrentRow(0)
    assert ui.dialog.notes.toPlainText() == "Pending declaration-independent correction"
    ui.dialog._index_preview = None
    assert slot_errors == []


def test_management_preferences_reopen_separate_from_selector_and_collector(ui):
    from copy import deepcopy
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    from core.resource_browser_view import update_view_preferences, load_view_preferences
    class Settings:
        gallery_blur_unknown = True
        resource_browser_views = update_view_preferences({}, "models", {"mode": "list"})
        def update_resource_browser_view(self, scope, changes, *, expected):
            if expected != self.resource_browser_views: raise ValueError("Settings changed elsewhere")
            self.resource_browser_views = update_view_preferences(expected, scope, changes)
            return deepcopy(self.resource_browser_views)
    settings = Settings()
    def open_dialog(**kwargs):
        dialog = ModelWorkspaceDialog(ui.registry, ui.jobs, settings=settings, **kwargs)
        dialog.show(); wait(ui.app, lambda: dialog._task is None and hasattr(dialog, "_settings_snapshot"))
        return dialog
    first = open_dialog()
    try:
        first.browser.view_mode.setCurrentIndex(first.browser.view_mode.findData("details"))
        first.browser.density.setCurrentIndex(4)
        assert load_view_preferences(settings.resource_browser_views).mode == "list"
    finally: first.reject()
    reopened = open_dialog()
    try:
        assert reopened.browser.view_mode.currentData() == "details" and reopened.browser.density.currentData() == 4
        settings.resource_browser_views = update_view_preferences(settings.resource_browser_views, "presets", {"mode": "list"})
        saved = deepcopy(settings.resource_browser_views)
        reopened.browser.reverse.setChecked(True)
        assert settings.resource_browser_views == saved and reopened.management_view_notice.isVisible()
    finally: reopened.reject()
    collector = open_dialog(collect_for_import=True)
    try:
        saved = deepcopy(settings.resource_browser_views); token = ui.registry.snapshot()[1]
        collector.browser.view_mode.setCurrentIndex(collector.browser.view_mode.findData("cards"))
        collector.browser.density.setCurrentIndex(0)
        assert settings.resource_browser_views == saved and ui.registry.snapshot()[1] == token
    finally: collector.reject()


def test_management_folder_search_and_empty_state_preserve_pending_model(ui, tmp_path):
    from PySide6.QtCore import Qt
    from core.model_resource_registry import inspect_model_resource
    ids = []
    for index, name in enumerate(("folder-one", "folder-two")):
        path = tmp_path / name / "model.safetensors"; path.parent.mkdir()
        path.write_bytes(model_bytes()[:-4] + bytes([index]) * 4)
        ids.append(ui.registry.register(inspect_model_resource(path), role="lora", family="SDXL", expected_registry=ui.registry.snapshot()[1]))
    dialog = ui.dialog; dialog._load(); wait(ui.app, lambda: dialog._task is None)
    assert dialog.management_view_button.isVisible()
    assert not dialog.browser.presentation_controls.isVisible()
    assert not dialog.browser.folder_navigation.isVisible()
    dialog.management_view_button.click()
    assert dialog.browser.presentation_controls.isVisible()
    assert dialog.browser.folder_navigation.isVisible()
    dialog.models.setCurrentItem(next(dialog.models.topLevelItem(i) for i in range(dialog.models.topLevelItemCount())
                                    if dialog.models.topLevelItem(i).data(0, Qt.UserRole) == ids[0]))
    dialog.notes.setPlainText("Keep this draft across folders")
    from core.resource_browser_view import folder_key
    folder = folder_key(str(tmp_path / "folder-two"))
    dialog.browser.folders.setCurrentItem(dialog.browser._folder_items[folder])
    assert dialog.models.topLevelItemCount() == 1
    assert dialog.models.topLevelItem(0).data(0, Qt.UserRole) == ids[1]
    assert ids[0] in dialog._note_drafts
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    dialog.management_view_button.click()
    assert not dialog.browser.folder_navigation.isVisible()
    assert dialog.management_folder_scope.isVisible()
    assert "Models outside this folder are hidden" in dialog.management_folder_label.text()
    dialog.management_clear_folder_button.click()
    assert not dialog.management_folder_scope.isVisible()
    assert dialog.models.topLevelItemCount() == 2
    assert dialog.models.currentItem().data(0, Qt.UserRole) == ids[1]
    dialog.search.setText("unmatched model")
    assert dialog.models.topLevelItemCount() == 0 and "0 matching models · 2 registered" in dialog.count.text()
    dialog.search.clear(); dialog.browser.reset_filters()
    assert dialog.models.topLevelItemCount() == 2


def test_management_view_options_do_not_nest_inside_planning(ui):
    dialog = ui.dialog
    assert not dialog.management_view_button.isVisible()
    dialog.dialog_commands.select_group("Planning")
    dialog.planning_browser_button.click()
    assert dialog.browser.presentation_controls.isVisible()
    assert not dialog.management_view_button.isVisible()
    dialog.dialog_commands.select_group("Local Models")
    assert not dialog.browser.presentation_controls.isVisible()


def test_empty_models_has_one_visible_file_entry_and_restores_browser(ui, tmp_path, monkeypatch):
    from core.model_resource_registry import inspect_model_resource
    import qt_app.model_workspace_dialog as module

    dialog = ui.dialog
    assert dialog.empty_models_panel.isVisible()
    assert dialog.empty_inspect_button.isVisible()
    assert not dialog.browser.isVisible()
    assert not dialog.management_details_panel.isVisible()
    assert "stays where it is" in dialog.empty_models_panel.text()

    for group in ("Planning", "Provider Evidence", "Storage"):
        dialog.dialog_commands.select_group(group)
        assert not dialog.empty_models_panel.isVisible()
    dialog.dialog_commands.select_group("Local Models")
    assert dialog.empty_models_panel.isVisible()

    dialog._registry_loaded = False
    dialog._update_empty_models_panel()
    assert not dialog.empty_models_panel.isVisible()
    dialog._registry_loaded = True
    dialog._update_empty_models_panel()
    assert dialog.empty_models_panel.isVisible()

    chosen = []
    monkeypatch.setattr(module.QFileDialog, "getOpenFileName", lambda *_args: (chosen.append(True) or "", ""))
    dialog.empty_inspect_button.click()
    assert chosen == [True]
    assert not ui.registry.path.exists()

    with monkeypatch.context() as patch:
        patch.setattr(ui.registry, "snapshot", lambda: (_ for _ in ()).throw(OSError("Synthetic registry failure")))
        dialog._load()
        assert not dialog.empty_models_panel.isVisible()
        wait(ui.app, lambda: dialog._task is None)
        assert "Synthetic registry failure" in dialog.status.text()
        assert not dialog.empty_models_panel.isVisible()
    dialog._load(); wait(ui.app, lambda: dialog._task is None and dialog._registry_loaded)
    assert dialog.empty_models_panel.isVisible()

    model = tmp_path / "synthetic.safetensors"
    model.write_bytes(model_bytes())
    monkeypatch.setattr(module.QFileDialog, "getOpenFileName", lambda *_args: (str(model), ""))
    dialog.empty_inspect_button.click()
    assert not dialog.empty_inspect_button.isEnabled()
    wait(ui.app, lambda: dialog._task is None and dialog._inspection is not None)
    assert not dialog.empty_models_panel.isVisible()
    assert dialog.single_file_panel.isVisible()
    assert not dialog.management_details_panel.isVisible()
    assert not ui.registry.path.exists()
    dialog.role.setCurrentText("lora")
    dialog.family.setText("SDXL")
    assert dialog.use_button.isEnabled()
    dialog.use_button.click()
    wait(ui.app, lambda: dialog._task is None and dialog.models.topLevelItemCount() == 1)
    identity = inspect_model_resource(model).resource_id
    assert identity in ui.registry.snapshot()[0]["resources"]
    assert not dialog.empty_models_panel.isVisible()
    assert dialog.browser.isVisible()
    assert dialog.management_details_panel.isVisible()
    dialog.search.setText("no matching model")
    assert not dialog.empty_models_panel.isVisible()


def test_management_browser_1080p_states(ui, tmp_path, monkeypatch):
    import os, json, hashlib
    import qt_visual_test as visual
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtCore import Qt
    from qt_app.theme import apply_theme
    from core.model_artwork import ModelArtworkService
    from PIL import Image
    original_font = ui.app.font()
    if os.name == "nt":
        for name in ("segoeui.ttf", "segoeuib.ttf"):
            QFontDatabase.addApplicationFont(str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / name))
        ui.app.setFont(QFont("Segoe UI", 10))
    output = Path(os.environ.get("COLLECTIGEN_MANAGEMENT_CAPTURE_DIR", tmp_path / "captures"))
    output.mkdir(parents=True, exist_ok=True); monkeypatch.setattr(visual, "OUTPUT", output)
    reports = []
    selected_states = set(filter(None, os.environ.get("COLLECTIGEN_MANAGEMENT_CAPTURE_STATES", "").split(",")))
    def capture(name):
        if selected_states and name not in selected_states: return
        reports.append(visual.capture(ui.app, ui.dialog, "1080p_management_" + name, 1560, 940))
    try:
        identities = load_lineage(ui, 15)
        source = tmp_path / "synthetic-artwork.png"; Image.new("RGB", (240, 160), "teal").save(source)
        service = ModelArtworkService(ui.registry)
        service.apply(service.preview_local(identities[1], source, expected_registry=ui.registry.snapshot()[1]), confirmed=True)
        dialog = ui.dialog; dialog._load(); wait(ui.app, lambda: dialog._task is None and dialog.browser.artwork_loader._task is None)
        dialog.models.setCurrentItem(next(dialog.models.topLevelItem(i) for i in range(dialog.models.topLevelItemCount())
                                         if dialog.models.topLevelItem(i).data(0, Qt.UserRole) == identities[1]))
        dialog.notes.setPlainText("Pending notes remain while comparing models and changing views.")
        for theme in ("dark", "light"):
            apply_theme(ui.app, theme, False)
            for mode in ("cards", "thumbnails", "list", "details"):
                dialog.browser.view_mode.setCurrentIndex(dialog.browser.view_mode.findData(mode))
                capture(mode + "_" + theme)
        dialog.browser.artwork_loader.policy.settings = SimpleNamespace(gallery_blur_unknown=False)
        dialog.browser._check_artwork_protection()
        dialog.browser.view_mode.setCurrentIndex(dialog.browser.view_mode.findData("cards")); capture("artwork_visible")
        dialog.search.setText("No matching model"); capture("no_results")
        dialog.search.clear()
        dialog.models.setCurrentItem(next(dialog.models.topLevelItem(i) for i in range(dialog.models.topLevelItemCount())
                                         if dialog.models.topLevelItem(i).data(0, Qt.UserRole) == identities[1]))
        dialog.tabs.setCurrentIndex(1); capture("model_files_and_origins")
        dialog.tabs.setCurrentIndex(dialog._imported_metadata_tab); capture("imported_metadata")
        dialog.dialog_commands.select_group("Provider Evidence"); capture("provider_workspace")
        dialog.dialog_commands.select_group("Storage"); capture("storage_workspace")
        dialog.dialog_commands.select_group("Local Models")
        _saved_file_review(ui, tmp_path); capture("independent_scan_review")
        paths = ("qt_app/model_workspace_dialog.py", "qt_app/model_resource_browser.py", "core/resource_browser_view.py")
        (output / "report.json").write_text(json.dumps({"captures": reports, "source_sha256": {
            path: hashlib.sha256(Path(path).read_bytes()).hexdigest() for path in paths}}, indent=2), encoding="utf-8")
        assert all(not row["issues"] for row in reports)
        assert all(row["actual_size"][0] <= 1920 and row["actual_size"][1] <= 1000 for row in reports)
    finally:
        ui.app.setFont(original_font); apply_theme(ui.app, "dark", False)


def test_swarm_metadata_import_entry_apply_return_and_reopen_preserves_drafts(ui, swarm_import_setup):
    from PySide6.QtCore import Qt
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    importer, registry, _, transport, identity, selected = swarm_import_setup
    dialog = ModelWorkspaceDialog(registry, ui.jobs)
    dialog._swarm_metadata_service = lambda snapshot: importer
    dialog.show(); ui.app.processEvents(); wait(ui.app, lambda: dialog._task is None)
    try:
        dialog.search.setText(identity); dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
        dialog.notes.setPlainText("Pending personal correction")
        command = next(command for command in dialog._ribbon_commands() if command.key == "models.import_swarm_metadata")
        assert command.group == "Provider Evidence"
        dialog._open_swarm_metadata_import(); child = dialog._swarm_import_dialog
        ui.app.processEvents(); wait(ui.app, lambda: child._task is None)
        assert not transport.calls
        child.path.setCurrentIndex(child.path.findData(str(selected)))
        child.find_sources.click(); wait(ui.app, lambda: child._task is None)
        child.source.setCurrentIndex(1)
        child.read_metadata.click(); wait(ui.app, lambda: child._task is None)
        assert child._preview is not None, child.status.text()
        child.apply_import.click(); wait(ui.app, lambda: child._task is None)
        assert child.has_changed, child.status.text()
        child.reject(); wait(ui.app, lambda: dialog._task is None)
        assert dialog.search.text() == identity
        assert dialog.models.currentItem().data(0, Qt.UserRole) == identity
        assert dialog.notes.toPlainText() == "Pending personal correction"
        dialog.tabs.setCurrentIndex(dialog._imported_metadata_tab)
        assert "Swarm title" in dialog.imported_metadata.toPlainText()
        assert "Source author" in dialog.imported_metadata.toPlainText()
        assert "compatibility" in dialog.imported_metadata.toPlainText()
        calls = len(transport.calls)
        dialog._load(); wait(ui.app, lambda: dialog._task is None)
        assert "Swarm title" in dialog.imported_metadata.toPlainText() and len(transport.calls) == calls
    finally:
        discard_synthetic_notes_and_close(dialog); ui.app.processEvents()


def test_swarm_metadata_launcher_requires_selection(ui):
    dialog = ui.dialog
    assert not dialog.import_swarm_metadata_button.isEnabled()
    dialog._open_swarm_metadata_import()
    assert getattr(dialog, "_swarm_import_dialog", None) is None


def test_usage_placement_has_one_command_and_hands_off_exact_resource(ui, tmp_path, monkeypatch):
    from PySide6.QtCore import Qt
    from tests.test_model_storage_recommendations import synthetic_placement_snapshot
    dialog = ui.dialog
    ui.registry._save(synthetic_placement_snapshot(tmp_path), ui.registry.snapshot()[1])
    dialog._load(); wait(ui.app, lambda: dialog._task is None)
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    identity = dialog.models.currentItem().data(0, Qt.UserRole)
    dialog.notes.setPlainText("Pending model note")
    commands = [row for row in dialog._ribbon_commands() if row.key == "models.usage_placement"]
    assert len(commands) == 1 and commands[0].group == "Storage"
    opened = []; monkeypatch.setattr(dialog, "_open_cache", lambda ids: opened.append(ids))
    dialog._open_usage_placement(); child = dialog._usage_dialog
    wait(ui.app, lambda: child._task is None)
    item = child.rows.topLevelItem(0); child.rows.setCurrentItem(item)
    selected = item.data(0, Qt.UserRole)["resource_id"]
    child.prepare.click(); ui.app.processEvents()
    assert opened == [(selected,)]
    assert dialog.models.currentItem().data(0, Qt.UserRole) == identity
    assert dialog.notes.toPlainText() == "Pending model note"


def test_models_storage_usage_tasks_keep_separate_reviews_and_saved_choices(ui, tmp_path):
    from PySide6.QtCore import QPoint, Qt, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QCheckBox
    from core.model_storage_policy import load_policy
    from core.model_usage import ModelUsageService
    from tests.test_model_storage_recommendations import synthetic_placement_snapshot

    ui.registry._save(synthetic_placement_snapshot(tmp_path), ui.registry.snapshot()[1])
    dialog = ui.dialog
    dialog._load(); wait(ui.app, lambda: dialog._task is None)

    def click(button):
        assert button.isVisible() and button.isEnabled(), button.text()
        if isinstance(button, QCheckBox):
            QTest.mouseClick(button, Qt.LeftButton, pos=QPoint(12, button.height() // 2))
        else:
            QTest.mouseClick(button, Qt.LeftButton)

    def task(child, name):
        index = next(i for i in range(child.tasks.count()) if child.tasks.tabText(i) == name)
        bar = child.tasks.tabBar()
        QTest.mouseClick(bar, Qt.LeftButton, pos=bar.tabRect(index).center())
        assert child.tasks.currentIndex() == index

    ribbon_tabs = dialog.dialog_commands.bar.tabs
    storage = next(i for i in range(ribbon_tabs.count()) if ribbon_tabs.tabData(i) == "Storage")
    QTest.mouseClick(ribbon_tabs, Qt.LeftButton, pos=ribbon_tabs.tabRect(storage).center())
    assert dialog.dialog_commands.bar._group == "Storage"
    command = next(button for command, button in dialog.dialog_commands.bar._buttons
                   if command.key == "models.usage_placement")
    def open_usage():
        if command.isVisible():
            click(command)
        else:
            ribbon = dialog.dialog_commands.bar
            assert ribbon.overflow.isVisible()
            action = next(action for action in ribbon.overflow_menu.actions()
                          if action.text() == command.text())
            QTimer.singleShot(0, lambda: QTest.mouseClick(ribbon.overflow_menu, Qt.LeftButton,
                pos=ribbon.overflow_menu.actionGeometry(action).center()))
            click(ribbon.overflow)

    open_usage()
    child = dialog._usage_dialog
    wait(ui.app, lambda: child.isVisible() and child._task is None)
    item = child.rows.topLevelItem(0)
    QTest.mouseClick(child.rows.viewport(), Qt.LeftButton,
                     pos=child.rows.visualItemRect(item).center())
    assert child.rows.currentItem() is item
    assert child.details.isHidden()
    click(child.details_toggle)
    assert child.details.isVisible() and "Complete companion set known" in child.details.toPlainText()
    click(child.details_toggle)
    assert child.details.isHidden() and child.rows.currentItem() is item
    child.retention.setFocus()
    QTest.keyClick(child.retention, Qt.Key_Down)
    assert child.retention.currentData() == "keep_fast"
    click(child.review_retention)
    assert "Synthetic text_encoder" in child.preference_review.toPlainText()
    task(child, "Successful-use History")
    assert child.review_notice.isVisible() and not child.confirm.isVisible()
    assert not child.review_setting.isEnabled()
    click(child.remember)
    assert child.remember.isChecked()
    assert not ModelUsageService(ui.registry).summary()["enabled"]
    task(child, "Placement and Retention")
    assert child.confirm.isVisible() and child.confirm.isEnabled()
    click(child.confirm); wait(ui.app, lambda: child._task is None)
    assert "Retention preference saved" in child.status.text()
    assert child.remember.isChecked() and not ModelUsageService(ui.registry).summary()["enabled"]
    assert len(load_policy(ui.registry.snapshot()[0]["workspace"]).resource_policies) == 3
    task(child, "Successful-use History")
    assert "Tracking off" in child.status.text()
    assert "Unsaved tracking choice: On" in child.status.text()
    click(child.review_setting)
    assert "Off → On" in child.preference_review.toPlainText()
    click(child.confirm); wait(ui.app, lambda: child._task is None)
    assert "Successful-use tracking saved" in child.status.text()
    assert ModelUsageService(ui.registry).summary()["enabled"]
    click(child.close_button)
    wait(ui.app, lambda: dialog._task is None)
    open_usage()
    reopened = dialog._usage_dialog
    wait(ui.app, lambda: reopened.isVisible() and reopened._task is None)
    assert reopened.rows.topLevelItemCount() == 3
    task(reopened, "Successful-use History")
    assert reopened.remember.isChecked()
    assert "Tracking on" in reopened.status.text()
    assert len(load_policy(ui.registry.snapshot()[0]["workspace"]).resource_policies) == 3
    click(reopened.close_button)


def test_usage_parent_close_does_not_reload_or_reopen_child(ui, monkeypatch):
    dialog = ui.dialog; dialog._open_usage_placement(); child = dialog._usage_dialog
    wait(ui.app, lambda: child._task is None)
    child.changed = True
    monkeypatch.setattr(dialog, "_load", lambda: pytest.fail("Closing parent must not start another read"))
    dialog.reject(); ui.app.processEvents()
    assert not child.isVisible() and not dialog.isVisible()


def prepare_registration(dialog, *, role="lora", family="SDXL"):
    dialog.role.setCurrentText(role); dialog.family.setText(family)
    dialog.assign_folder_button.click()
    dialog.select_page_button.click()


def confirm_checked_files(dialog):
    from PySide6.QtCore import QTimer
    QTimer.singleShot(0, lambda: dialog._selection_review_dialog.confirm_button.click())
    dialog.apply_index_button.click()


def test_checked_file_confirmation_cancel_and_stale_draft_preserve_registry(ui, tmp_path):
    from PySide6.QtCore import QTimer
    root = tmp_path / "review-scope"; root.mkdir()
    for name in ("first.safetensors", "second.safetensors"):
        (root / name).write_bytes(model_bytes())
    dialog = ui.dialog
    dialog.preview_folder(root); wait(ui.app, lambda: dialog._task is None)
    assert not dialog.review_held_button.isVisible()
    prepare_registration(dialog)
    checked = set(dialog._folder_checked)
    assignments = dict(dialog._folder_assignments)
    def cancel():
        review = dialog._selection_review_dialog
        assert review.files.topLevelItemCount() == 2
        assert "2 checked files" in review.summary.text()
        review.cancel_button.click()
    QTimer.singleShot(0, cancel)
    dialog.apply_index_button.click()
    assert dialog._folder_checked == checked and dialog._folder_assignments == assignments
    assert not ui.registry.snapshot()[0]["resources"]
    def change_draft():
        review = dialog._selection_review_dialog
        dialog._folder_assignments[next(iter(checked))] = next(iter(assignments.values())).__class__(
            next(iter(checked)), "vae", "Anima")
        review.confirm_button.click()
    QTimer.singleShot(0, change_draft)
    dialog.apply_index_button.click()
    assert "changed" in dialog.status.text()
    assert not ui.registry.snapshot()[0]["resources"]


def test_unsaved_folder_registration_rechecks_changed_file_without_losing_choices(ui, tmp_path):
    from PySide6.QtCore import Qt
    root = tmp_path / "unsaved-review"; root.mkdir()
    first = root / "first.safetensors"
    changed = root / "changed.safetensors"
    for path in (first, changed): path.write_bytes(model_bytes())
    first_bytes = first.read_bytes()
    dialog = ui.dialog
    dialog.preview_folder(root); wait(ui.app, lambda: dialog._task is None)
    prepare_registration(dialog)
    assert dialog._scan_review_draft is None and not dialog.recheck_review_button.isVisible()
    changed.write_bytes(model_bytes()[:-4] + b"9876")

    confirm_checked_files(dialog); wait(ui.app, lambda: dialog._task is None)
    assert not ui.registry.snapshot()[0]["resources"]
    assert dialog.recheck_review_button.isVisible()
    assert dialog.recheck_review_button.text() == "Recheck Reviewed Files"
    assert "checked files and assignments are retained" in dialog.status.text()
    assert dialog._folder_checked == {first, changed}
    assert not dialog.apply_index_button.isEnabled()

    dialog.recheck_review_button.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog.review_held_button.isVisible()
    held = next(dialog.folder_files.topLevelItem(index)
                for index in range(dialog.folder_files.topLevelItemCount())
                if dialog.folder_files.topLevelItem(index).data(0, Qt.UserRole) == changed)
    assert held.text(1) == "Held" and held.checkState(0) == Qt.Checked
    reason = held.data(0, Qt.UserRole + 1)
    assert reason and reason in held.text(4)
    dialog._folder_ids[changed] = "synthetic-held-identity"
    dialog._detections["synthetic-held-identity"] = SimpleNamespace(status="suggested", role="lora", family="SDXL",
        duplicate=False, related_versions=(), resource_id="synthetic-held-identity", evidence=(),
        scanned_copies=(), recorded_copies=(), version_scope_complete=True)
    dialog._render_file_review()
    dialog.evidence_filter.setCurrentIndex(1)
    assert dialog.folder_files.topLevelItemCount() == 0
    dialog.review_held_button.click()
    held = dialog.folder_files.currentItem()
    assert held.data(0, Qt.UserRole) == changed and reason in held.text(4)
    assert "Suggested: lora / SDXL" in held.text(4)
    assert reason in dialog.file_evidence.toPlainText()
    held.setCheckState(0, Qt.Unchecked)
    assert dialog.apply_index_button.isEnabled()
    confirm_checked_files(dialog); wait(ui.app, lambda: dialog._task is None)
    saved, _ = ui.registry.snapshot()
    assert len(saved["resources"]) == 1
    assert saved["resources"][next(iter(saved["resources"]))]["locations"][0]["path"] == str(first)
    assert first.read_bytes() == first_bytes and changed.read_bytes() == model_bytes()[:-4] + b"9876"


def test_checked_file_confirmation_pages_large_scope_without_materializing_all_rows(ui, tmp_path):
    from core.model_workspace import IndexDeclaration
    from qt_app.model_workspace_dialog import SelectedModelFilesDialog
    selected = tuple(SimpleNamespace(path=tmp_path / f"model-{index:05}.safetensors",
                                      resource_id=f"sha256:{index:064x}") for index in range(20_000))
    declarations = tuple(IndexDeclaration(item.path, "lora", "SDXL") for item in selected)
    review = SelectedModelFilesDialog(tmp_path, selected, declarations, checked_matching=20_000)
    ui.scope.show(review)
    assert review.files.topLevelItemCount() == 100
    assert "20,000 checked files" in review.summary.text()
    review.next.click()
    assert review.files.topLevelItemCount() == 100
    assert "101–200" in review.count.text()
    review.files.setCurrentItem(review.files.topLevelItem(0))
    assert str(selected[100].path) in review.details.text()
    review.reject()


def test_folder_advanced_disclosure_preserves_custom_scope_and_checked_files(ui, tmp_path):
    from PySide6.QtCore import Qt
    root = tmp_path / "folder-controls"; nested = root / "VAEs"
    nested.mkdir(parents=True)
    (root / "base.safetensors").write_bytes(model_bytes())
    (nested / "adapter.safetensors").write_bytes(model_bytes()[:-1] + b"z")
    dialog = ui.dialog
    dialog.preview_folder(root); wait(ui.app, lambda: dialog._task is None)
    assert dialog.folder_advanced_button.isVisible()
    assert not dialog.folder_advanced_panel.isVisible()
    assert dialog.assign_files_button.isVisible() and dialog.apply_index_button.isVisible()
    dialog.folder_advanced_button.click()
    assert dialog.folder_scope.isVisible() and dialog.detect_files_button.isVisible()
    dialog.folder_scope.setCurrentIndex(dialog.folder_scope.findText("VAEs"))
    dialog.folder_files.topLevelItem(0).setCheckState(0, Qt.Checked)
    selected = set(dialog._folder_checked)
    dialog.folder_advanced_button.click()
    assert not dialog.folder_scope.isVisible()
    assert "Scope: VAEs" in dialog.folder_summary.text()
    assert selected == dialog._folder_checked
    dialog.folder_advanced_button.click()
    assert dialog.folder_scope.currentText() == "VAEs"


@pytest.fixture
def ui(monkeypatch, tmp_path, qt_test_scope):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    app = QApplication.instance() or QApplication([])
    jobs = BackgroundJobManager()
    registry = ModelResourceRegistry(tmp_path / "private" / "models.json")
    dialog = ModelWorkspaceDialog(registry, jobs)
    qt_test_scope.show(dialog); wait(app, lambda: dialog._task is None and hasattr(dialog, "_settings_snapshot"))
    yield SimpleNamespace(app=app, jobs=jobs, registry=registry, dialog=dialog, scope=qt_test_scope)
    discard_synthetic_notes_and_close(dialog)
    drained = jobs.shutdown()
    app.processEvents()
    assert drained, jobs.diagnostic_snapshot()


def load_lineage(ui, count=3):
    from tests.test_model_workspace import lineage_snapshot
    snapshot, identities = lineage_snapshot(count)
    snapshot["resources"][identities[1]]["lineage"] = [{"operation": "fine_tune",
        "authority": "user_attributed", "parent_ids": [identities[0]],
        "references": [{"kind": "dataset", "identity": identities[2]}]}]
    ui.registry._save(snapshot, ui.registry.snapshot()[1])
    ui.dialog._selector_resource_id = identities[1]
    ui.dialog._load(); wait(ui.app, lambda: ui.dialog._task is None)
    return identities


def known_folder_review(ui, paths):
    snapshot, token = ui.registry.snapshot()
    snapshot["workspace"] = {"indexed_folders": list(map(str, paths))}
    ui.registry._save(snapshot, token)
    ui.dialog._load(); wait(ui.app, lambda: ui.dialog._task is None)
    ui.dialog._open_known_folders()
    return ui.dialog._known_folders_dialog


def exact_copy_review(ui, tmp_path):
    from core.model_resource_registry import inspect_model_resource
    original = tmp_path / "original.safetensors"
    original.write_bytes(model_bytes())
    identity = ui.registry.register(inspect_model_resource(original), role="lora", family="SDXL",
        expected_registry=ui.registry.snapshot()[1])
    copy = tmp_path / "recovered.safetensors"; copy.write_bytes(original.read_bytes())
    original.unlink()  # Only this test's synthetic fixture.
    ui.dialog._selector_resource_id = identity
    ui.dialog._load(); wait(ui.app, lambda: ui.dialog._task is None)
    ui.dialog.tabs.setCurrentIndex(1)
    assert ui.dialog.locate_copy_button.isVisible() and ui.dialog.locate_copy_button.isEnabled()
    ui.dialog.locate_copy_button.click()
    return identity, copy, ui.dialog._exact_copy_dialog


def test_exact_copy_preview_apply_returns_selection_filter_and_pending_notes(ui, tmp_path):
    from PySide6.QtCore import Qt
    identity, copy, review = exact_copy_review(ui, tmp_path)
    review.reject(); wait(ui.app, lambda: ui.dialog._task is None)
    ui.dialog.search.setText(identity)
    ui.dialog.models.setCurrentItem(ui.dialog.models.topLevelItem(0))
    ui.dialog.notes.setPlainText("Unsaved note survives location recovery")
    ui.dialog._locate_exact_copy(); review = ui.dialog._exact_copy_dialog
    before = ui.registry.path.read_bytes()
    review.preview_path(copy); wait(ui.app, lambda: review._task is None)
    assert review.apply.isEnabled() and ui.registry.path.read_bytes() == before
    review.apply.click(); wait(ui.app, lambda: review._task is None and ui.dialog._task is None)
    assert not review.isVisible() and review.attached
    record = ui.registry.snapshot()[0]["resources"][identity]
    assert len(record["locations"]) == 2 and len(record["declarations"]) == 1
    assert ui.dialog.models.currentItem().data(0, Qt.UserRole) == identity
    assert ui.dialog.search.text() == identity
    assert ui.dialog.notes.toPlainText() == "Unsaved note survives location recovery"
    assert not ui.dialog.save_notes_button.isEnabled()
    ui.dialog.role.setCurrentText("lora"); ui.dialog.family.setText("SDXL")
    ui.dialog._use(); wait(ui.app, lambda: ui.dialog._task is None)
    assert f"Verified {identity}" in ui.dialog.status.text()


def test_exact_copy_wrong_file_then_changed_preview_is_held_without_write(ui, tmp_path):
    _, copy, review = exact_copy_review(ui, tmp_path)
    before = ui.registry.path.read_bytes()
    wrong = tmp_path / "wrong.safetensors"; wrong.write_bytes(copy.read_bytes()[:-4] + b"5678")
    review.preview_path(wrong); wait(ui.app, lambda: review._task is None)
    assert "not an exact" in review.status.text() and not review.apply.isEnabled()
    review.preview_path(copy); wait(ui.app, lambda: review._task is None)
    copy.write_bytes(wrong.read_bytes())
    review.apply.click(); wait(ui.app, lambda: review._task is None)
    assert "changed" in review.status.text() and not review.apply.isEnabled()
    assert ui.registry.path.read_bytes() == before
    review.reject(); wait(ui.app, lambda: ui.dialog._task is None)


def test_exact_copy_stale_registry_names_reopen_path_and_preserves_external_edit(ui, tmp_path):
    from core.model_resource_registry import inspect_model_resource
    identity, copy, review = exact_copy_review(ui, tmp_path)
    review.preview_path(copy); wait(ui.app, lambda: review._task is None)
    assert review.apply.isEnabled()
    unrelated = tmp_path / "unrelated.safetensors"
    unrelated.write_bytes(model_bytes()[:-4] + b"else")
    other_id = ui.registry.register(inspect_model_resource(unrelated), role="checkpoint", family="SDXL",
                                    expected_registry=ui.registry.snapshot()[1])
    after_other_edit = ui.registry.path.read_bytes()
    review.apply.click(); wait(ui.app, lambda: review._task is None)
    assert not review.attached and not review.apply.isEnabled()
    assert "Back to Model Selection" in review.status.text()
    assert "reopen Locate Exact Copy" in review.status.text()
    assert ui.registry.path.read_bytes() == after_other_edit
    review.reject(); wait(ui.app, lambda: ui.dialog._task is None)
    ui.dialog._locate_exact_copy(); review = ui.dialog._exact_copy_dialog
    review.preview_path(copy); wait(ui.app, lambda: review._task is None)
    assert review.apply.isEnabled()
    review.apply.click(); wait(ui.app, lambda: review._task is None and ui.dialog._task is None)
    records = ui.registry.snapshot()[0]["resources"]
    assert other_id in records
    assert any(row["path"] == str(copy) for row in records[identity]["locations"])


def test_exact_copy_interrupted_publication_exposes_existing_recovery(ui, tmp_path, monkeypatch):
    identity, copy, review = exact_copy_review(ui, tmp_path)
    review.preview_path(copy); wait(ui.app, lambda: review._task is None)
    finish = ui.registry._finish_recovery
    def interrupted(*_args): raise OSError("Synthetic interruption after publication")
    monkeypatch.setattr(ui.registry, "_finish_recovery", interrupted)
    review.apply.click(); wait(ui.app, lambda: review._task is None)
    assert review.recover.isVisible() and "interruption" in review.status.text()
    monkeypatch.setattr(ui.registry, "_finish_recovery", finish)
    review.recover.click(); wait(ui.app, lambda: review._task is None)
    assert "committed" in review.status.text() and not review.apply.isEnabled()
    assert len(ui.registry.snapshot()[0]["resources"][identity]["locations"]) == 2
    review.reject(); wait(ui.app, lambda: ui.dialog._task is None)
    assert identity in ui.dialog._records


def test_exact_copy_start_refusal_and_cancel_leave_retryable_readonly_preview(ui, tmp_path, monkeypatch):
    from threading import Event
    from qt_app.workers import CoordinatedCallTask
    _, copy, review = exact_copy_review(ui, tmp_path)
    before = ui.registry.path.read_bytes()
    start = CoordinatedCallTask.start
    def refused(_): raise RuntimeError("Synthetic queue refusal")
    monkeypatch.setattr(CoordinatedCallTask, "start", refused)
    review.preview_path(copy)
    assert review._task is None and review.choose.isEnabled() and "Retry" in review.status.text()
    monkeypatch.setattr(CoordinatedCallTask, "start", start)
    started, release = Event(), Event()
    preview = review.workspace.preview_exact_location
    def blocked(*args, **kwargs):
        started.set(); release.wait(5); return preview(*args, **kwargs)
    monkeypatch.setattr(review.workspace, "preview_exact_location", blocked)
    review.preview_path(copy); wait(ui.app, started.is_set)
    review.stop.click(); release.set(); wait(ui.app, lambda: review._task is None)
    assert not review.apply.isEnabled() and "Stopped" in review.status.text()
    assert ui.registry.path.read_bytes() == before
    review.reject(); wait(ui.app, lambda: ui.dialog._task is None)


def test_exact_copy_parent_close_waits_for_publication_boundary(ui, tmp_path, monkeypatch):
    from threading import Event
    identity, copy, review = exact_copy_review(ui, tmp_path)
    review.preview_path(copy); wait(ui.app, lambda: review._task is None)
    published, release = Event(), Event()
    finish = ui.registry._finish_recovery
    def blocked(*args):
        published.set(); release.wait(5); return finish(*args)
    monkeypatch.setattr(ui.registry, "_finish_recovery", blocked)
    review.apply.click(); wait(ui.app, published.is_set)
    ui.dialog.reject()
    assert review.isVisible() and ui.dialog.isVisible() and review._task is not None
    release.set(); wait(ui.app, lambda: review._task is None and not ui.dialog.isVisible())
    assert not review.isVisible()
    assert len(ui.registry.snapshot()[0]["resources"][identity]["locations"]) == 2


def test_exact_copy_deleted_child_ignores_queued_completion_and_progress(ui, tmp_path, monkeypatch):
    from threading import Event
    from PySide6.QtCore import QCoreApplication, QEvent
    from shiboken6 import isValid
    _, copy, review = exact_copy_review(ui, tmp_path)
    started, release, finished = Event(), Event(), Event()
    def blocked(*args, **kwargs):
        started.set(); release.wait(5); finished.set(); raise InterruptedError()
    monkeypatch.setattr(review.workspace, "preview_exact_location", blocked)
    review.preview_path(copy); wait(ui.app, started.is_set)
    task = review._task
    review.deleteLater(); QCoreApplication.sendPostedEvents(review, QEvent.DeferredDelete)
    assert not isValid(review) and task._cancelled
    release.set(); wait(ui.app, finished.is_set)
    review._finish(task, lambda _: pytest.fail("Deleted view received result"), (True, None, False))
    review._progress(task, 1, 2, "Queued progress")


def test_exact_copy_cancelled_file_choice_preserves_page_and_selection(ui, tmp_path, monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QFileDialog
    load_lineage(ui, 103)
    ui.dialog._page = 1; ui.dialog._render()
    ui.dialog.models.setCurrentItem(ui.dialog.models.topLevelItem(0))
    identity = ui.dialog.models.currentItem().data(0, Qt.UserRole)
    ui.dialog.tabs.setCurrentIndex(1); ui.dialog.locate_copy_button.click()
    review = ui.dialog._exact_copy_dialog
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: ("", ""))
    monkeypatch.setattr(review.workspace, "preview_exact_location", lambda *a, **kw: pytest.fail("Cancelled file inspected"))
    token = ui.registry.snapshot()[1]
    review.choose.click(); assert review._task is None
    review.reject(); wait(ui.app, lambda: ui.dialog._task is None)
    assert ui.dialog._page == 1 and ui.dialog.models.currentItem().data(0, Qt.UserRole) == identity
    assert ui.registry.snapshot()[1] == token


def test_known_folders_open_cancel_and_browse_cancel_do_not_inspect_or_connect(ui, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    monkeypatch.setattr(ui.dialog, "_read_known_swarm_folders", lambda: pytest.fail("Implicit connection"))
    monkeypatch.setattr(ui.dialog.workspace, "preview_folder", lambda *args, **kwargs: pytest.fail("Implicit scan"))
    review = known_folder_review(ui, ["D:/UnavailableRecordedFolder"])
    assert review.folders.topLevelItemCount() == 1
    assert not review.preview.isEnabled()
    review._preview_selected()
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *args: "")
    review.browse.click()
    assert review.isVisible()
    review.reject()
    assert not review.isVisible()


def test_known_folders_preview_register_reopen_and_return_preserve_notes_and_selection(ui, tmp_path):
    from PySide6.QtCore import Qt
    load_lineage(ui, 103)
    root = tmp_path / "recorded-models"; root.mkdir()
    content = model_bytes()
    (root / "one.safetensors").write_bytes(content)
    (root / "copy.safetensors").write_bytes(content)
    review = known_folder_review(ui, [root])
    review.reject()
    dialog = ui.dialog
    dialog.search.setText("Synthetic model")
    dialog._page = 1; dialog._render()
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    selected = dialog.models.currentItem().data(0, Qt.UserRole)
    dialog.notes.setPlainText("Draft retained across folder registration")
    dialog.tabs.setCurrentIndex(0)
    original_role = dialog.role.currentText()
    dialog._open_known_folders(); review = dialog._known_folders_dialog
    review.folders.setCurrentItem(review.folders.topLevelItem(0)); review.preview.click()
    wait(ui.app, lambda: review._task is None and dialog._task is None and dialog._index_preview is not None)
    assert not review.isVisible() and dialog.return_from_folder_button.isVisible()
    assert dialog.notes.toPlainText() == "Draft retained across folder registration"
    prepare_registration(dialog)
    confirm_checked_files(dialog); wait(ui.app, lambda: dialog._task is None)
    snapshot, _ = ui.registry.snapshot()
    import hashlib
    identity = "sha256:" + hashlib.sha256(content).hexdigest()
    assert len(snapshot["resources"][identity]["locations"]) == 2
    assert snapshot["resources"][identity]["declarations"][0]["role"] == "lora"
    assert str(root) in snapshot["workspace"]["indexed_folders"]
    dialog._return_from_known_folder()
    assert dialog.search.text() == "Synthetic model" and dialog.tabs.currentIndex() == 0 and dialog._page == 1
    assert dialog.models.currentItem().data(0, Qt.UserRole) == selected
    assert dialog.notes.toPlainText() == "Draft retained across folder registration"
    assert dialog.role.currentText() == original_role and not dialog.return_from_folder_button.isVisible()
    assert not dialog.save_notes_button.isEnabled()  # old draft cannot overwrite a refreshed snapshot
    dialog._open_known_folders(); reopened = dialog._known_folders_dialog
    assert len(reopened.review.candidates) == 1 and reopened.review.candidates[0].path == str(root)
    reopened.reject()
    assert (root / "one.safetensors").read_bytes() == content


def test_known_folder_selected_protected_path_is_held_before_scan(ui, tmp_path, monkeypatch):
    protected = tmp_path / "protected-library"
    ui.dialog.workspace.protected_roots = (protected,)
    monkeypatch.setattr(ui.dialog.workspace, "preview_folder", lambda *args, **kwargs: pytest.fail("Protected scan"))
    review = known_folder_review(ui, [protected / "nested"])
    review.folders.setCurrentItem(review.folders.topLevelItem(0))
    assert "Protected folder overlap" in review.details.toPlainText()
    assert not review.preview.isEnabled()
    review._preview_selected(); assert review._task is None
    review.reject()


def test_known_folder_stale_saved_source_holds_preview_without_losing_selection(ui, monkeypatch):
    from PySide6.QtCore import Qt
    _, selected, _ = load_lineage(ui)
    review = known_folder_review(ui, ["D:/RecordedModelFolder"])
    monkeypatch.setattr(ui.dialog.workspace, "preview_folder", lambda *args, **kwargs: pytest.fail("Stale scan"))
    review.folders.setCurrentItem(review.folders.topLevelItem(0))
    snapshot, token = ui.registry.snapshot(); snapshot["workspace"]["indexed_folders"] = ["D:/Changed"]
    ui.registry._save(snapshot, token)
    review.preview.click(); wait(ui.app, lambda: review._task is None)
    assert "changed" in review.status.text()
    assert ui.dialog.models.currentItem().data(0, Qt.UserRole) == selected
    review.reject()


def test_known_swarm_read_is_explicit_retryable_and_rechecks_changed_enrollment(ui, monkeypatch):
    from dataclasses import replace
    from tests.test_model_folder_discovery import inventory
    calls = []
    state = {"error": True, "inventory": inventory()}
    def read():
        calls.append(True)
        if state["error"]: raise RuntimeError("Synthetic unavailable server; retry the read.")
        return state["inventory"]
    ui.dialog._swarm_folder_reader = read
    review = known_folder_review(ui, [])
    assert not calls
    review.read_swarm.click(); wait(ui.app, lambda: review._task is None)
    assert "unavailable" in review.status.text() and review.read_swarm.isEnabled()
    state["error"] = False
    review.read_swarm.click(); wait(ui.app, lambda: review._task is None)
    assert len(calls) == 2 and review.folders.topLevelItemCount() == 8
    review.folders.setCurrentItem(review.folders.topLevelItem(0))
    state["inventory"] = replace(state["inventory"], binding={"record_sha256": "changed"})
    monkeypatch.setattr(ui.dialog.workspace, "preview_folder", lambda *args, **kwargs: pytest.fail("Stale Swarm scan"))
    review.preview.click(); wait(ui.app, lambda: review._task is None)
    assert len(calls) == 3 and "enrollment changed" in review.status.text()
    review.reject()


def test_known_swarm_cancelled_read_does_not_publish_late_candidates(ui):
    from threading import Event
    from tests.test_model_folder_discovery import inventory
    started, release = Event(), Event()
    def read():
        started.set(); release.wait(5); return inventory()
    ui.dialog._swarm_folder_reader = read
    review = known_folder_review(ui, [])
    review.read_swarm.click(); wait(ui.app, started.is_set)
    review.stop.click(); release.set(); wait(ui.app, lambda: review._task is None)
    assert review.folders.topLevelItemCount() == 0 and "stopped" in review.status.text().lower()
    review.reject()


@pytest.mark.parametrize("reason", ["Background work is shutting down.", "Background work queue is at capacity; retry after active work finishes."])
def test_known_folder_job_start_refusal_restores_retry_without_changing_owner(ui, monkeypatch, reason):
    from qt_app.workers import CoordinatedCallTask
    from PySide6.QtCore import Qt
    _, selected, _ = load_lineage(ui)
    review = known_folder_review(ui, [])
    def refuse(_): raise RuntimeError(reason)
    monkeypatch.setattr(CoordinatedCallTask, "start", refuse)
    review.read_swarm.click()
    assert review._task is None and review.read_swarm.isEnabled()
    assert "Retry" in review.status.text()
    assert ui.dialog.models.currentItem().data(0, Qt.UserRole) == selected
    review.reject()


@pytest.mark.parametrize("close_parent", [False, True])
def test_known_folder_close_detaches_late_results(ui, close_parent):
    from threading import Event
    from tests.test_model_folder_discovery import inventory
    started, release, finished = Event(), Event(), Event()
    def read():
        started.set(); release.wait(5); finished.set(); return inventory()
    ui.dialog._swarm_folder_reader = read
    review = known_folder_review(ui, [])
    review.read_swarm.click(); wait(ui.app, started.is_set)
    task = review._task
    (ui.dialog if close_parent else review).reject()
    assert review._task is None and not review.isVisible() and task._cancelled
    release.set(); wait(ui.app, finished.is_set)
    # Simulate an already queued signal after detachment; it cannot apply data.
    review._finish(task, lambda result: pytest.fail("Late completion applied"), inventory())
    assert not review.review.candidates and ui.dialog._index_preview is None


def test_known_folder_deleted_child_detaches_observer_and_ignores_queued_callback(ui):
    from threading import Event
    from PySide6.QtCore import QCoreApplication, QEvent
    from shiboken6 import isValid
    from tests.test_model_folder_discovery import inventory
    started, release, finished = Event(), Event(), Event()
    def read():
        started.set(); release.wait(5); finished.set(); return inventory()
    ui.dialog._swarm_folder_reader = read
    review = known_folder_review(ui, [])
    review.read_swarm.click(); wait(ui.app, started.is_set)
    task = review._task
    review.deleteLater(); QCoreApplication.sendPostedEvents(review, QEvent.DeferredDelete)
    assert not isValid(review) and task._cancelled
    release.set(); wait(ui.app, finished.is_set)
    review._finish(task, lambda result: pytest.fail("Deleted view received result"), inventory())


def test_known_folder_missing_directory_preserves_return_and_no_registry_write(ui, tmp_path):
    from PySide6.QtCore import Qt
    _, selected, _ = load_lineage(ui)
    review = known_folder_review(ui, [tmp_path / "missing"])
    token = ui.registry.snapshot()[1]
    review.folders.setCurrentItem(review.folders.topLevelItem(0)); review.preview.click()
    wait(ui.app, lambda: review._task is None and ui.dialog._task is None)
    assert ui.registry.snapshot()[1] == token and ui.dialog._index_preview is None
    ui.dialog._return_from_known_folder()
    assert ui.dialog.models.currentItem().data(0, Qt.UserRole) == selected


def test_training_reference_real_action_roundtrip_preserves_notes_filter_and_selection(ui, tmp_path, monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QFileDialog, QDialogButtonBox
    from tests.test_model_training_reference import reference_fixture
    registry, reference, package, _ = reference_fixture(tmp_path, registry=ui.registry)
    dialog = ui.dialog
    dialog._selector_resource_id = reference.model_id
    dialog._load(); wait(ui.app, lambda: dialog._task is None)
    dialog.search.setText("Synthetic model 00001")
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    dialog.notes.setPlainText("Keep this unsaved note")
    dialog.tabs.setCurrentIndex(1)
    dialog.lineage_kind.setCurrentIndex(dialog.lineage_kind.findData("references"))
    before = registry.path.read_bytes()
    selected = dialog.relationships.currentItem()
    assert selected.data(0, Qt.UserRole).training_reference == reference
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: str(package.destination))
    dialog.open_relationship_button.click()
    wait(ui.app, lambda: dialog._task is None and hasattr(dialog, "_reference_dialog"))
    review = dialog._reference_dialog
    assert review.reference_rows.topLevelItemCount() == 2
    assert "hero" in review.reference_details.toPlainText()
    assert not hasattr(review, "trainer_preview_button") and not hasattr(review, "recover_button")
    review.findChild(QDialogButtonBox).button(QDialogButtonBox.Close).click()
    ui.app.processEvents()
    assert dialog.models.currentItem().data(0, Qt.UserRole) == reference.model_id
    assert dialog.relationships.currentItem() is selected
    assert dialog.search.text() == "Synthetic model 00001"
    assert dialog.notes.toPlainText() == "Keep this unsaved note"
    assert registry.path.read_bytes() == before
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: "")
    dialog.open_relationship_button.click()
    assert "cancelled" in dialog.status.text()
    assert dialog.notes.toPlainText() == "Keep this unsaved note"


def test_training_reference_holds_changed_manifest_at_presentation(ui, tmp_path):
    from tests.test_model_training_reference import reference_fixture
    from core.model_training_reference import resolve_training_package_reference
    registry, reference, package, _ = reference_fixture(tmp_path, registry=ui.registry)
    ui.dialog._selector_resource_id = reference.model_id
    ui.dialog._load(); wait(ui.app, lambda: ui.dialog._task is None)
    resolved = resolve_training_package_reference(registry, reference, package.destination)
    package.manifest_path.write_bytes(package.manifest_path.read_bytes() + b" ")
    ui.dialog._training_reference_ready(resolved)
    assert not hasattr(ui.dialog, "_reference_dialog")
    assert "changed" in ui.dialog.status.text()


def test_training_reference_background_cancel_retains_state_and_can_retry(ui, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    from tests.test_model_training_reference import reference_fixture
    import core.model_training_reference as references
    _, reference, package, _ = reference_fixture(tmp_path, registry=ui.registry)
    dialog = ui.dialog; dialog._selector_resource_id = reference.model_id
    dialog._load(); wait(ui.app, lambda: dialog._task is None)
    dialog.lineage_kind.setCurrentIndex(dialog.lineage_kind.findData("references"))
    dialog.notes.setPlainText("Retain cancelled notes")
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: str(package.destination))
    original = references.resolve_training_package_reference
    def cancellable(*args, should_cancel, **kwargs):
        deadline = time.monotonic() + 8
        while not should_cancel() and time.monotonic() < deadline: time.sleep(.005)
        raise InterruptedError("Reference inspection was cancelled.")
    monkeypatch.setattr(references, "resolve_training_package_reference", cancellable)
    dialog.open_relationship_button.click(); dialog.cancel_work_button.click()
    wait(ui.app, lambda: dialog._task is None)
    assert "inspection cancelled" in dialog.status.text()
    assert dialog.notes.toPlainText() == "Retain cancelled notes"
    assert not hasattr(dialog, "_reference_dialog")
    monkeypatch.setattr(references, "resolve_training_package_reference", original)
    dialog.open_relationship_button.click()
    wait(ui.app, lambda: dialog._task is None and hasattr(dialog, "_reference_dialog"))
    dialog._reference_dialog.reject()


def test_training_reference_stale_status_reaches_visible_footer(ui, tmp_path):
    from tests.test_model_training_reference import reference_fixture
    registry, reference, _, _ = reference_fixture(tmp_path, registry=ui.registry)
    dialog = ui.dialog; dialog._selector_resource_id = reference.model_id
    dialog._load(); wait(ui.app, lambda: dialog._task is None)
    dialog._reference_status("Earlier unavailable package")
    ui.app.processEvents()
    snapshot, revision = registry.snapshot()
    snapshot["resources"][reference.model_id]["user"]["notes"] = "External change"
    registry._save(snapshot, revision)
    assert not dialog._lineage_current()
    ui.app.processEvents()
    footer = dialog._window_status_footer
    assert "registry changed" in (footer.context_summary.text() + footer.notice.text())


def test_lineage_roundtrip_preserves_filtered_page_notes_and_correct_save_target(ui):
    from PySide6.QtCore import Qt
    parent, child, *_ = load_lineage(ui, 103)
    dialog = ui.dialog
    dialog.search.setText("Synthetic model 00001")
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    dialog.notes.setPlainText("Unsaved child note")
    index = dialog._lineage_index
    dialog._open_relationship()
    assert dialog.models.currentItem().data(0, Qt.UserRole) == parent
    assert dialog.search.text() == "Synthetic model 00001"
    dialog.notes.setPlainText("Unsaved parent note")
    dialog.lineage_kind.setCurrentIndex(dialog.lineage_kind.findData("children"))
    assert dialog.relationships.topLevelItemCount() == 1
    dialog._open_relationship()
    assert dialog.models.currentItem().data(0, Qt.UserRole) == child
    assert dialog.notes.toPlainText() == "Unsaved child note"
    dialog._lineage_return(); dialog._lineage_return()
    assert dialog.models.currentItem().data(0, Qt.UserRole) == child
    assert dialog.search.text() == "Synthetic model 00001"
    assert dialog._lineage_index is index and not dialog._related_identity
    assert dialog.notes.toPlainText() == "Unsaved child note"
    dialog.save_notes_button.click(); wait(ui.app, lambda: dialog._task is None)
    records = ui.registry.snapshot()[0]["resources"]
    assert records[child]["user"]["notes"] == "Unsaved child note"
    assert "notes" not in records[parent]["user"]
    assert dialog._note_drafts[parent][1] == "Unsaved parent note"
    # Actual page restoration is separate from the filtered one-row journey.
    dialog.search.clear(); dialog._page = 1; dialog._render()
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    original = dialog.models.currentItem().data(0, Qt.UserRole)
    # Follow a synthetic recorded relationship from a second-page resource.
    from core.model_workspace import ModelLineageRow
    row = dialog.relationships
    from PySide6.QtWidgets import QTreeWidgetItem
    item = QTreeWidgetItem(["Registered parent", parent]); item.setData(0, Qt.UserRole, ModelLineageRow("parent", parent, "", parent))
    row.addTopLevelItem(item); row.setCurrentItem(item)
    dialog._open_relationship(); dialog._lineage_return()
    assert dialog._page == 1 and dialog.models.currentItem().data(0, Qt.UserRole) == original


def test_lineage_stale_snapshot_blocks_navigation_and_retains_draft_after_reload(ui, monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QMessageBox
    parent, child, _ = load_lineage(ui)
    dialog = ui.dialog; dialog.notes.setPlainText("Draft before external edit")
    snapshot, token = ui.registry.snapshot()
    snapshot["resources"][child]["user"]["notes"] = "Saved by another window"
    ui.registry._save(snapshot, token)
    dialog._open_relationship()
    assert dialog.models.currentItem().data(0, Qt.UserRole) == child
    assert "registry changed" in dialog.status.text()
    dialog._load(); wait(ui.app, lambda: dialog._task is None)
    assert dialog.notes.toPlainText() == "Draft before external edit"
    assert not dialog.save_notes_button.isEnabled()
    assert "older registry snapshot" in dialog.note_status.text()
    dialog._save_notes()
    assert ui.registry.snapshot()[0]["resources"][child]["user"]["notes"] == "Saved by another window"
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.Yes)
    dialog._discard_notes()
    assert dialog.notes.toPlainText() == "Saved by another window"
    assert not dialog._note_drafts and dialog.save_notes_button.isEnabled()


def test_lineage_references_do_not_open_paths_and_raw_details_keep_full_unknown_values(ui, monkeypatch):
    from PySide6.QtGui import QDesktopServices
    from PySide6.QtWidgets import QPlainTextEdit, QPushButton
    _, child, _ = load_lineage(ui)
    dialog = ui.dialog
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda *args: pytest.fail("No resolver may be invented"))
    dialog.lineage_kind.setCurrentIndex(dialog.lineage_kind.findData("references"))
    assert "No reference resolver" in dialog.relationship_detail.toPlainText()
    assert not dialog.open_relationship_button.isEnabled()

    dialog._open_relationship()
    snapshot, token = ui.registry.snapshot()
    snapshot["resources"][child]["future"] = "x" * 70000 + "FULL_UNKNOWN_TAIL"
    ui.registry._save(snapshot, token)
    dialog._load(); wait(ui.app, lambda: dialog._task is None)
    expected = dialog._lineage_index.raw_details(child)
    dialog._show_raw_details(); wait(ui.app, lambda: dialog._task is None and hasattr(dialog, "_raw_dialog"))
    raw = dialog._raw_dialog
    text = raw.findChild(QPlainTextEdit)
    following = next(button for button in raw.findChildren(QPushButton) if button.text() == "Next Text")
    chunks = [text.toPlainText()]
    while following.isEnabled():
        following.click(); chunks.append(text.toPlainText())
    assert "".join(chunks) == expected and "FULL_UNKNOWN_TAIL" in chunks[-1]
    raw.accept()


@pytest.mark.parametrize("close_method", ["reject", "accept"])
def test_lineage_pending_notes_close_cancel_and_explicit_discard(ui, monkeypatch, close_method):
    from PySide6.QtWidgets import QMessageBox
    load_lineage(ui)
    ui.dialog.notes.setPlainText("Keep until explicitly discarded")
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.No)
    getattr(ui.dialog, close_method)()
    assert ui.dialog.isVisible() and ui.dialog._note_drafts
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.Yes)
    getattr(ui.dialog, close_method)()
    assert not ui.dialog.isVisible()


def test_lineage_removed_related_resource_restores_original_filter(ui):
    from PySide6.QtCore import Qt
    parent, child, _ = load_lineage(ui)
    dialog = ui.dialog
    dialog.search.setText("Synthetic model 00001")
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    dialog._open_relationship()
    dialog.notes.setPlainText("Retain removed model's pending notes")
    snapshot, token = ui.registry.snapshot()
    del snapshot["resources"][parent]
    ui.registry._save(snapshot, token)
    dialog._load(); wait(ui.app, lambda: dialog._task is None)
    assert dialog.models.currentItem().data(0, Qt.UserRole) == child
    assert dialog.search.text() == "Synthetic model 00001"
    assert not dialog._related_identity and not dialog._lineage_history
    assert dialog._note_drafts[parent][1] == "Retain removed model's pending notes"
    assert "no longer registered" in dialog.status.text()
    assert not dialog.open_relationship_button.isEnabled()
    dialog._review_pending_notes()
    wait(ui.app, lambda: dialog._task is None and hasattr(dialog, "_raw_dialog"))
    from PySide6.QtWidgets import QPlainTextEdit
    raw = dialog._raw_dialog
    assert "Retain removed model's pending notes" in raw.findChild(QPlainTextEdit).toPlainText()
    assert '"registered_in_loaded_snapshot": false' in raw.findChild(QPlainTextEdit).toPlainText()
    raw.accept()


def test_empty_folder_preview_apply_notes_and_duplicate_locations(ui, tmp_path):
    dialog = ui.dialog
    assert dialog.models.topLevelItemCount() == 0
    assert dialog.index_button.isEnabled()
    assert not dialog.apply_index_button.isEnabled()
    root = tmp_path / "models"; root.mkdir()
    (root / "a.safetensors").write_bytes(model_bytes())
    (root / "b.safetensors").write_bytes(model_bytes())
    dialog.preview_folder(root)
    wait(ui.app, lambda: dialog._task is None)
    assert not ui.registry.path.exists()
    from PySide6.QtCore import QPoint
    position = lambda widget: widget.mapTo(dialog, QPoint(0, 0))
    assert position(dialog.apply_index_button).y() > position(dialog.folder_files).y() + dialog.folder_files.height()
    assert position(dialog.apply_index_button).x() > dialog.width() / 2
    prepare_registration(dialog)
    confirm_checked_files(dialog)
    wait(ui.app, lambda: dialog._task is None and dialog.models.topLevelItemCount() == 1)
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    assert dialog.models.topLevelItem(0).text(2) == "2"
    assert "a.safetensors" in dialog.lineage.toPlainText()
    dialog.tabs.setCurrentIndex(0); ui.app.processEvents()
    assert position(dialog.save_notes_button).y() > position(dialog.notes).y() + dialog.notes.height()
    assert position(dialog.save_notes_button).x() > dialog.width() / 2
    dialog.tags.setText("favorite, style"); dialog.notes.setPlainText("My deliberate notes")
    dialog.save_notes_button.click()
    wait(ui.app, lambda: dialog._task is None)
    dialog.search.setText("favorite")
    assert dialog.models.topLevelItemCount() == 1
    assert next(iter(ui.registry.snapshot()[0]["resources"].values()))["user"]["notes"] == "My deliberate notes"


def test_selected_model_metadata_stages_exact_hash_without_network(ui, tmp_path, monkeypatch):
    from core.model_resource_registry import inspect_model_resource
    from core.model_provider_evidence import ProviderEvidenceService
    path=tmp_path/"metadata.safetensors"; path.write_bytes(model_bytes())
    identity=ui.registry.register(inspect_model_resource(path),role="checkpoint",family="SDXL",
        expected_registry=ui.registry.snapshot()[1])
    calls=[]
    monkeypatch.setattr(ProviderEvidenceService,"lookup",lambda *args,**kwargs:calls.append(kwargs))
    dialog=ui.dialog
    dialog._selector_resource_id=identity; dialog._load()
    wait(ui.app,lambda:dialog._task is None)
    dialog.network_consent.setChecked(True)
    dialog._prefill_model_metadata()
    assert dialog.query.text()==identity.removeprefix("sha256:")
    assert dialog.provider.currentData()=="civitai"
    assert dialog.query_kind.currentData()=="sha256"
    assert not dialog.network_consent.isChecked()
    assert dialog.tabs.currentIndex()==2
    assert identity in dialog.provider_model_scope.toolTip()
    assert not calls


def test_models_generation_entry_opens_focused_recommendation(ui, monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    calls = []
    monkeypatch.setattr(ui.dialog, "_open_guidance", lambda *, workflow_kind="training": calls.append(workflow_kind))
    ui.dialog.dialog_commands.select_group("Planning")
    QTest.mouseClick(ui.dialog.generation_button, Qt.LeftButton)
    assert calls == ["generation"]


def test_reviewed_generation_handoff_holds_other_model_notes_and_stale_registry(ui):
    dialog = ui.dialog
    dialog.dialog_commands.select_group("Planning")
    revision = ui.registry.snapshot()[1]
    service = SimpleNamespace(catalog_write_token=lambda: "catalog-token")
    dialog.generation_handoff = (object(), object(), revision, service, "catalog-token")
    dialog._note_drafts["sha256:" + "c" * 64] = ("tag", "Unsaveable other-model note", revision)

    dialog._continue_reviewed_generation()
    assert dialog.isVisible() and not dialog._generation_handoff_ready
    assert "Save or discard pending model notes" in dialog.status.text()
    assert dialog._note_drafts

    dialog._note_drafts.clear()
    dialog.generation_handoff = (object(), object(), "stale-revision", service, "catalog-token")
    dialog.dialog_commands.select_group("Planning")
    dialog._continue_reviewed_generation()
    assert dialog.isVisible() and not dialog._generation_handoff_ready
    assert "review a fresh recommendation" in dialog.status.text()

    dialog.generation_handoff = (object(), object(), revision, service, "stale-catalog")
    dialog._continue_reviewed_generation()
    assert dialog.isVisible() and not dialog._generation_handoff_ready
    assert "review a fresh recommendation" in dialog.status.text()


def test_configured_destination_is_preferred_and_cancel_does_not_scan(ui, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    dialog = ui.dialog
    dialog.settings = SimpleNamespace(ai_models_directory=str(tmp_path / "fallback"))
    destination = tmp_path / "checkpoints"
    dialog._settings_snapshot["workspace"] = {"default_destination": str(destination)}
    roots = []
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *args: roots.append(args[2]) or "")
    monkeypatch.setattr(dialog, "preview_folder", lambda *args: pytest.fail("Cancel must not scan"))
    dialog._choose_folder()
    assert roots == [str(destination)]
    assert not ui.registry.path.exists()


def test_protected_configured_hint_is_discarded_before_chooser(ui, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    root = tmp_path / "protected"
    ui.dialog.settings = SimpleNamespace(ai_models_directory=str(root))
    ui.dialog.workspace.protected_roots = (root,)
    roots = []
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *args: roots.append(args[2]) or "")
    ui.dialog._choose_folder()
    assert roots == [""]
    assert "separate from image libraries" in ui.dialog.status.text()
    assert not ui.registry.path.exists()


def test_selecting_model_invalidates_folder_registration_preview(ui, tmp_path):
    root = tmp_path / "preview-models"; root.mkdir()
    (root / "first.safetensors").write_bytes(model_bytes())
    dialog = ui.dialog
    dialog.preview_folder(root)
    wait(ui.app, lambda: dialog._task is None)
    prepare_registration(dialog)
    confirm_checked_files(dialog)
    wait(ui.app, lambda: dialog._task is None and dialog.models.topLevelItemCount() == 1)
    dialog.preview_folder(root)
    wait(ui.app, lambda: dialog._task is None)
    prepare_registration(dialog)
    assert dialog.apply_index_button.isEnabled()
    dialog.models.setCurrentItem(None)
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    assert dialog._index_preview is None
    assert not dialog.apply_index_button.isEnabled()


def test_folder_review_explicit_subfolder_and_individual_assignments_register_together(ui, tmp_path):
    from PySide6.QtCore import Qt
    root = tmp_path / "models"
    paths = [root / "Main" / "first.safetensors", root / "Main" / "Nested" / "second.safetensors", root / "Third" / "third.safetensors"]
    for index, path in enumerate(paths):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(model_bytes()[:-4] + bytes([index]) * 4)
    dialog = ui.dialog
    dialog.preview_folder(root); wait(ui.app, lambda: dialog._task is None)
    assert dialog.tabs.currentIndex() == 4
    assert not dialog.models.isVisible() and not dialog.derivation_button.isVisible()
    assert not dialog._folder_checked and not dialog._folder_assignments
    assert not dialog.apply_index_button.isEnabled()
    dialog.folder_scope.setCurrentIndex(dialog.folder_scope.findText("Main"))
    dialog.role.setCurrentText("checkpoint"); dialog.family.setText("Anima")
    dialog.assign_folder_button.click()
    assert set(dialog._folder_assignments) == set(paths[:2])
    dialog.folder_scope.setCurrentIndex(dialog.folder_scope.findText(str(Path("Main") / "Nested")))
    dialog.role.setCurrentText("lora"); dialog.family.setText("SDXL")
    dialog.assign_folder_button.click()
    assert dialog._folder_assignments[paths[0]].family == "Anima"
    assert dialog._folder_assignments[paths[1]].family == "SDXL"
    dialog.folder_scope.setCurrentIndex(0)
    for index in range(dialog.folder_files.topLevelItemCount()):
        item = dialog.folder_files.topLevelItem(index)
        if item.data(0, Qt.UserRole) == paths[2]: item.setCheckState(0, Qt.Checked)
    dialog.role.setCurrentText("vae"); dialog.family.setText("Anima")
    dialog.assign_files_button.click()
    dialog.select_page_button.click()
    assert dialog.apply_index_button.isEnabled()
    confirm_checked_files(dialog); wait(ui.app, lambda: dialog._task is None)
    snapshot, _ = ui.registry.snapshot()
    assert len(snapshot["resources"]) == 3
    assert {(record["declarations"][0]["role"], record["declarations"][0]["family"]) for record in snapshot["resources"].values()} == {("checkpoint", "Anima"), ("lora", "SDXL"), ("vae", "Anima")}
    assert dialog.models.currentItem() is not None and dialog.browser.isVisible()
    assert dialog.browser.stack.currentWidget().isVisible()
    assert "Registered 3 selected files" in dialog.status.text()


def test_partial_folder_registration_returns_remaining_assignments_without_rescan(ui, tmp_path):
    from PySide6.QtCore import Qt
    root = tmp_path / "models"; root.mkdir()
    for index in range(2): (root / f"file-{index}.safetensors").write_bytes(model_bytes()[:-4] + bytes([index]) * 4)
    dialog = ui.dialog
    dialog.preview_folder(root); wait(ui.app, lambda: dialog._task is None)
    dialog.role.setCurrentText("lora"); dialog.family.setText("SDXL")
    dialog.assign_folder_button.click()
    dialog.folder_files.topLevelItem(0).setCheckState(0, Qt.Checked)
    confirm_checked_files(dialog); wait(ui.app, lambda: dialog._task is None)
    assert len(ui.registry.snapshot()[0]["resources"]) == 1
    assert dialog.resume_review_button.isVisible()
    dialog.resume_review_button.click()
    assert dialog.folder_files.topLevelItemCount() == 1
    assert dialog.folder_files.topLevelItem(0).text(3) == "SDXL"
    assert not dialog._folder_checked
    dialog.select_page_button.click(); confirm_checked_files(dialog)
    wait(ui.app, lambda: dialog._task is None)
    assert len(ui.registry.snapshot()[0]["resources"]) == 2


def _saved_file_review(ui, tmp_path):
    root = tmp_path / "review-models"; root.mkdir()
    for index in range(2):
        (root / f"file-{index}.safetensors").write_bytes(model_bytes()[:-4] + bytes([index]) * 4)
    dialog = ui.dialog
    dialog.preview_folder(root); wait(ui.app, lambda: dialog._task is None)
    dialog.role.setCurrentText("lora"); dialog.family.setText("SDXL")
    dialog.assign_folder_button.click(); dialog.select_page_button.click()
    path = tmp_path / "file-review.json"
    dialog._save_scan_review(path); wait(ui.app, lambda: dialog._task is None)
    assert path.is_file(), dialog.status.text()
    return root, path


def test_management_presentation_preserves_entire_pending_scan(ui, tmp_path):
    from copy import deepcopy
    from dataclasses import asdict
    load_lineage(ui, 105)
    _, path = _saved_file_review(ui, tmp_path)
    dialog = ui.dialog
    before = (path.read_bytes(), asdict(dialog._current_scan_review()), deepcopy(dialog._folder_assignments),
              set(dialog._folder_checked), dialog.role.currentText(), dialog.family.text(), dialog.tabs.currentIndex())
    for mode in ("cards", "thumbnails", "list", "details"):
        dialog.browser.view_mode.setCurrentIndex(dialog.browser.view_mode.findData(mode))
        dialog.browser.reverse.setChecked(not dialog.browser.reverse.isChecked())
    dialog.search.setText("No registered result"); dialog.search.clear()
    dialog._change_page(1); dialog._change_page(-1)
    after = (path.read_bytes(), asdict(dialog._current_scan_review()), deepcopy(dialog._folder_assignments),
             set(dialog._folder_checked), dialog.role.currentText(), dialog.family.text(), dialog.tabs.currentIndex())
    assert after == before


def test_saved_file_review_reopens_choices_but_requires_explicit_recheck(ui, tmp_path, monkeypatch):
    root, path = _saved_file_review(ui, tmp_path)
    dialog = ui.dialog
    monkeypatch.setattr(dialog.workspace, "preview_folder", lambda *a, **k: pytest.fail("Reopening must not rescan"))
    dialog._open_scan_review(path); wait(ui.app, lambda: dialog._task is None)
    assert dialog._review_requires_check and len(dialog._folder_checked) == 2
    assert all(item.family == "SDXL" for item in dialog._folder_assignments.values())
    assert not dialog.apply_index_button.isEnabled() and not dialog.detect_files_button.isEnabled()
    assert dialog.folder_files.topLevelItem(0).text(1) == "Needs recheck"
    dialog._apply_index()
    assert not ui.registry.snapshot()[0]["resources"]
    dialog.recheck_review_button.click(); wait(ui.app, lambda: dialog._task is None)
    assert not dialog._review_requires_check and dialog.apply_index_button.isEnabled(), dialog.status.text()
    assert not ui.registry.snapshot()[0]["resources"]
    confirm_checked_files(dialog); wait(ui.app, lambda: dialog._task is None)
    assert len(ui.registry.snapshot()[0]["resources"]) == 2


def test_saved_file_review_reconciles_partial_registration_without_rescan(ui, tmp_path, monkeypatch):
    from PySide6.QtCore import Qt
    from core.model_scan_review import ModelScanReviewService
    _, path = _saved_file_review(ui, tmp_path)
    dialog = ui.dialog
    dialog.folder_files.topLevelItem(1).setCheckState(0, Qt.Unchecked)
    confirm_checked_files(dialog); wait(ui.app, lambda: dialog._task is None)
    assert len(ui.registry.snapshot()[0]["resources"]) == 1
    monkeypatch.setattr(dialog.workspace, "preview_folder", lambda *a, **k: pytest.fail("Saved review must not rescan"))
    dialog._open_scan_review(path); wait(ui.app, lambda: dialog._task is None)
    dialog.recheck_review_button.click(); wait(ui.app, lambda: dialog._task is None)
    assert len(dialog._index_preview.inspections) == 1
    assert "1 already registered" in dialog.status.text()
    assert dialog.apply_index_button.isEnabled()
    dialog._save_scan_review(); wait(ui.app, lambda: dialog._task is None)
    retained, _ = ModelScanReviewService(dialog.workspace).read(path)
    assert len(retained.candidates) == 1 and len(retained.selected_paths) == 1
    confirm_checked_files(dialog); wait(ui.app, lambda: dialog._task is None)
    assert len(ui.registry.snapshot()[0]["resources"]) == 2


def test_saved_review_changed_file_stays_held_and_survives_partial_save(ui, tmp_path):
    from PySide6.QtCore import Qt
    from core.model_scan_review import ModelScanReviewService
    root, path = _saved_file_review(ui, tmp_path)
    changed = root / "file-1.safetensors"
    changed.write_bytes(model_bytes()[:-4] + b"9876")
    dialog = ui.dialog
    dialog._open_scan_review(path); wait(ui.app, lambda: dialog._task is None)
    dialog.recheck_review_button.click(); wait(ui.app, lambda: dialog._task is None)
    assert not dialog.apply_index_button.isEnabled()
    rows = [dialog.folder_files.topLevelItem(index) for index in range(dialog.folder_files.topLevelItemCount())]
    held = next(item for item in rows if item.data(0, Qt.UserRole) == changed)
    assert held.text(1) == "Held" and held.checkState(0) == Qt.Checked
    assert "differ" in held.text(4)
    held.setCheckState(0, Qt.Unchecked)
    assert dialog.apply_index_button.isEnabled()
    confirm_checked_files(dialog); wait(ui.app, lambda: dialog._task is None)
    dialog.resume_review_button.click()
    assert "Remaining file review: 0 ready, 1 held" in dialog.status.text()
    dialog._save_scan_review(); wait(ui.app, lambda: dialog._task is None)
    retained, _ = ModelScanReviewService(dialog.workspace).read(path)
    assert tuple(item.path for item in retained.candidates) == (changed,)
    assert retained.declarations[0].family == "SDXL"
    assert len(ui.registry.snapshot()[0]["resources"]) == 1


def test_invalid_saved_review_and_cancelled_picker_preserve_current_choices(ui, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    _, path = _saved_file_review(ui, tmp_path)
    dialog = ui.dialog
    previous = dialog._index_preview
    checked = set(dialog._folder_checked)
    invalid = tmp_path / "invalid-review.json"; invalid.write_text("{broken", encoding="utf-8")
    dialog._open_scan_review(invalid); wait(ui.app, lambda: dialog._task is None)
    assert dialog._index_preview is previous and dialog._folder_checked == checked
    assert dialog._scan_review_path == path
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: ("", ""))
    dialog._choose_scan_review()
    assert dialog._index_preview is previous and dialog._folder_checked == checked


def test_folder_job_shows_aggregate_files_in_own_window_and_cancels(ui, tmp_path, monkeypatch):
    from threading import Event
    entered = Event()
    root = tmp_path / "models"; root.mkdir()
    model = root / "selected.safetensors"
    original = model_bytes(); model.write_bytes(original)
    normal_scan = ui.dialog.workspace.preview_folder
    def scan(root, *, should_cancel, workflow_progress, collect_detection):
        assert collect_detection
        workflow_progress(0, None, "Discovering model files")
        workflow_progress(2, 5, "Inspecting model file 3 of 5: selected.safetensors")
        entered.set()
        while not should_cancel(): time.sleep(.005)
        raise InterruptedError("Cancelled before the next file")
    monkeypatch.setattr(ui.dialog.workspace, "preview_folder", scan)
    ui.dialog.preview_folder(root)
    wait(ui.app, entered.is_set)
    progress = ui.dialog._window_job_progress
    progress.refresh()
    assert progress._unit == "files" and progress.bar.isVisible()
    assert "3 of 5" in progress.phase.toolTip()
    assert not ui.dialog.file_previous.isEnabled() and not ui.dialog.file_next.isEnabled()
    ui.dialog.cancel_work_button.click()
    wait(ui.app, lambda: ui.dialog._task is None)
    assert progress.task is None
    assert "Folder review stopped" in ui.dialog.folder_summary.text()
    assert "Scanning" not in ui.dialog.folder_summary.text()
    assert ui.dialog.retry_folder_button.isVisible() and ui.dialog.retry_folder_button.isEnabled()
    assert ui.dialog.choose_another_folder_button.isVisible()
    assert not ui.registry.path.exists()
    monkeypatch.setattr(ui.dialog.workspace, "preview_folder", normal_scan)
    ui.dialog.retry_folder_button.click()
    wait(ui.app, lambda: ui.dialog._task is None)
    assert ui.dialog._index_preview is not None
    assert not ui.dialog.retry_folder_button.isVisible()
    assert not ui.registry.path.exists() and model.read_bytes() == original


def test_failed_folder_review_can_choose_another_without_registering(ui, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    first = tmp_path / "unavailable"; first.mkdir()
    second = tmp_path / "available"; second.mkdir()
    model = second / "model.safetensors"
    original = model_bytes(); model.write_bytes(original)
    normal_scan = ui.dialog.workspace.preview_folder
    def scan(root, **kwargs):
        if Path(root) == first:
            raise OSError("Synthetic folder is unavailable")
        return normal_scan(root, **kwargs)
    monkeypatch.setattr(ui.dialog.workspace, "preview_folder", scan)
    ui.dialog.preview_folder(first)
    wait(ui.app, lambda: ui.dialog._task is None)
    assert "Synthetic folder is unavailable" in ui.dialog.folder_summary.text()
    assert ui.dialog.choose_another_folder_button.isVisible()
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_a, **_k: str(second))
    ui.dialog.choose_another_folder_button.click()
    wait(ui.app, lambda: ui.dialog._task is None)
    assert ui.dialog._index_preview is not None and ui.dialog._index_preview.root == second
    assert not ui.dialog.choose_another_folder_button.isVisible()
    assert not ui.registry.path.exists() and model.read_bytes() == original


def test_detected_assignments_are_explicit_and_duplicate_review_never_deletes(ui, tmp_path):
    from tests.test_model_detection import model
    from PySide6.QtCore import Qt
    root = tmp_path / "detected"; root.mkdir()
    model(root / "one.safetensors", {"ss_base_model_version": "SDXL"}, lora=True)
    model(root / "copy.safetensors", {"ss_base_model_version": "SDXL"}, lora=True)
    model(root / "unknown.safetensors", byte=7)
    dialog = ui.dialog
    dialog.preview_folder(root); wait(ui.app, lambda: dialog._task is None)
    dialog.detect_files_button.click(); wait(ui.app, lambda: dialog._task is None)
    assert not dialog._folder_assignments and not dialog._folder_checked
    dialog.evidence_filter.setCurrentIndex(dialog.evidence_filter.findData("duplicates"))
    assert dialog.folder_files.topLevelItemCount() == 2
    assert "2 match current filters" in dialog.folder_summary.text()
    assert "Matching" in dialog.assign_folder_button.text()
    item = dialog.folder_files.topLevelItem(0)
    dialog.folder_files.setCurrentItem(item)
    assert "2 scanned copies" in dialog.file_evidence.toPlainText()
    assert "matrix pairs" in dialog.file_evidence.toPlainText()
    item.setCheckState(0, Qt.Checked)
    dialog.use_detected_button.click()
    assert len(dialog._folder_assignments) == 1
    assert dialog.apply_index_button.isEnabled()
    dialog.evidence_filter.setCurrentIndex(dialog.evidence_filter.findData("unknown"))
    assert "1 checked outside current filters" in dialog.folder_summary.text()
    assert dialog.apply_index_button.text() == "Register All 1 Checked Files"
    confirm_checked_files(dialog); wait(ui.app, lambda: dialog._task is None)
    snapshot, _ = ui.registry.snapshot()
    record = next(iter(snapshot["resources"].values()))
    assert record["declarations"][0]["family"] == "SDXL"
    assert len(record["locations"]) == 1
    assert len(list(root.iterdir())) == 3


def test_registered_batch_opens_explicit_move_review_without_moving_files(ui, tmp_path):
    root = tmp_path / "register-and-organize"; root.mkdir()
    for index in range(2):
        (root / f"model-{index}.safetensors").write_bytes(model_bytes()[:-4] + index.to_bytes(4, "little"))
    dialog = ui.dialog
    dialog.preview_folder(root); wait(ui.app, lambda: dialog._task is None)
    prepare_registration(dialog); confirm_checked_files(dialog)
    wait(ui.app, lambda: dialog._task is None and bool(dialog._registered_group))
    assert dialog.organize_batch_button.isEnabled() and len(dialog._registered_group) == 2
    dialog.organize_batch_button.click(); child = dialog._relocation_dialog
    wait(ui.app, lambda: child._task is None and child._token is not None)
    assert len(child._sources) == 2 and child._preview is None
    assert all(location.currentData() is None for _item, location, *_rest in child._sources.values())
    assert len(list(root.iterdir())) == 2
    child.reject(); wait(ui.app, lambda: dialog._task is None)


def test_registration_followup_requires_destination_for_the_registered_family(ui, tmp_path):
    from core.model_resource_registry import inspect_model_resource

    source = tmp_path / "anima-vae.safetensors"
    source.write_bytes(model_bytes())
    identity = ui.registry.register(inspect_model_resource(source), role="vae", family="Anima",
                                    expected_registry=ui.registry.snapshot()[1])
    dialog = ui.dialog
    dialog._registered_group = (identity,)
    dialog._load(); wait(ui.app, lambda: dialog._task is None)
    dialog._settings_snapshot.setdefault("workspace", {})["family_destinations"] = {
        "Images:Flux.1": str(tmp_path / "unrelated-flux")}
    dialog._update_registration_followup()
    assert dialog.registration_setup_button.isVisible()
    assert not dialog.registration_organize_button.isVisible()

    dialog._settings_snapshot["workspace"]["family_destinations"]["Images:Anima"] = str(tmp_path / "anima")
    dialog._update_registration_followup()
    assert not dialog.registration_setup_button.isVisible()
    assert dialog.registration_organize_button.isVisible()


def test_move_return_preserves_model_search_selection_and_pending_notes(ui, tmp_path):
    from PySide6.QtCore import Qt
    from core.model_resource_registry import inspect_model_resource
    root = tmp_path / "standalone"; root.mkdir()
    source = root / "return-context.safetensors"; source.write_bytes(model_bytes())
    identity = ui.registry.register(inspect_model_resource(source), role="lora", family="SDXL", expected_registry=ui.registry.snapshot()[1])
    dialog = ui.dialog
    dialog.workspace.save_destinations(str(tmp_path / "organized"), {}, expected_registry=ui.registry.snapshot()[1])
    dialog._load(); wait(ui.app, lambda: dialog._task is None)
    dialog.search.setText("return-context"); dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    dialog.notes.setPlainText("Keep my unsaved model note.")
    dialog.organize_button.click(); child = dialog._relocation_dialog
    wait(ui.app, lambda: child._task is None and child._token is not None)
    item, location, declaration, media = child._sources[identity]
    item.setCheckState(0, Qt.Checked)
    for widget in (location, declaration, media): widget.setCurrentIndex(1)
    child.preview_button.click(); wait(ui.app, lambda: child._task is None)
    child.check_ready.click(); child.apply_button.click(); wait(ui.app, lambda: child._task is None)
    assert child.outcomes[0].status == "complete"
    child.reject(); wait(ui.app, lambda: dialog._task is None)
    assert dialog.search.text() == "return-context"
    assert dialog.models.currentItem().data(0, Qt.UserRole) == identity
    assert dialog.notes.toPlainText() == "Keep my unsaved model note."
    assert "Organized 1 selected model file" in dialog.status.text()
    assert not source.exists() and (tmp_path / "organized" / source.name).exists()


def test_partial_registered_batch_move_return_keeps_organization_followup(ui, tmp_path):
    from core.model_resource_registry import inspect_model_resource

    identities = []
    for index in range(2):
        source = tmp_path / f"partial-{index}.safetensors"
        source.write_bytes(model_bytes()[:-4] + index.to_bytes(4, "little"))
        identities.append(ui.registry.register(
            inspect_model_resource(source), role="lora", family="SDXL",
            expected_registry=ui.registry.snapshot()[1]))
    dialog = ui.dialog
    dialog._registered_group = tuple(identities)
    dialog._registration_followup_dismissed = False
    dialog._relocation_finished(SimpleNamespace(
        _parent_closing=False,
        resource_ids=tuple(identities),
        outcomes=(SimpleNamespace(status="complete"), SimpleNamespace(status="held"))))
    wait(ui.app, lambda: dialog._task is None)
    assert not dialog._registration_followup_dismissed
    assert dialog.registration_followup.isVisible()
    assert "Organized 1 of 2 selected model files" in dialog.status.text()


def test_parent_close_waits_for_model_move_preview_cancellation(ui, tmp_path, monkeypatch):
    from PySide6.QtCore import Qt
    from core.model_resource_registry import inspect_model_resource
    from threading import Event
    source = tmp_path / "busy-move.safetensors"; source.write_bytes(model_bytes())
    identity = ui.registry.register(inspect_model_resource(source), role="lora", family="SDXL", expected_registry=ui.registry.snapshot()[1])
    dialog = ui.dialog; dialog._load(); wait(ui.app, lambda: dialog._task is None)
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0)); dialog.organize_button.click()
    child = dialog._relocation_dialog; wait(ui.app, lambda: child._task is None and child._token is not None)
    item, location, declaration, media = child._sources[identity]
    item.setCheckState(0, Qt.Checked)
    for widget in (location, declaration, media): widget.setCurrentIndex(1)
    entered = Event()
    def blocked(*_args, should_cancel, **_kwargs):
        entered.set()
        while not should_cancel(): time.sleep(.005)
        raise InterruptedError()
    monkeypatch.setattr(child.service, "preview", blocked)
    child.preview_button.click(); wait(ui.app, entered.is_set)
    discard_synthetic_notes_and_close(dialog)
    assert dialog.isVisible()
    wait(ui.app, lambda: not dialog.isVisible() and child._task is None)
    assert source.exists()


def _cache_workspace(ui, tmp_path):
    from core.model_resource_registry import inspect_model_resource
    source = tmp_path / "archive" / "prepared-model.safetensors"
    source.parent.mkdir(); source.write_bytes(model_bytes())
    identity = ui.registry.register(inspect_model_resource(source), role="lora", family="SDXL",
        expected_registry=ui.registry.snapshot()[1])
    ui.dialog.workspace.save_destinations(str(source.parent), {}, expected_registry=ui.registry.snapshot()[1],
        storage_policy={"schema_version": 1, "mode": "tiered", "fast_root": str(tmp_path / "fast"),
            "cache_limit_bytes": 2**30, "minimum_free_bytes": 0})
    ui.dialog._load(); wait(ui.app, lambda: ui.dialog._task is None)
    ui.dialog.models.setCurrentItem(ui.dialog.models.topLevelItem(0))
    ui.dialog.prepare_fast_button.click()
    child = ui.dialog._cache_dialog
    ui.app.processEvents(); wait(ui.app, lambda: child._task is None and child._token is not None)
    return identity, source, child


def test_cache_prepare_return_preserves_model_context_and_archive(ui, tmp_path):
    from PySide6.QtCore import Qt
    identity, source, child = _cache_workspace(ui, tmp_path)
    child.reject(); wait(ui.app, lambda: ui.dialog._task is None)
    ui.dialog.search.setText("prepared-model")
    ui.dialog.models.setCurrentItem(ui.dialog.models.topLevelItem(0))
    ui.dialog.notes.setPlainText("Unsaved note retained across preparation")
    ui.dialog.prepare_fast_button.click(); child = ui.dialog._cache_dialog
    ui.app.processEvents(); wait(ui.app, lambda: child._task is None and child._token is not None)
    item, location, declaration, media = child._sources[identity]
    item.setCheckState(0, Qt.Checked)
    for widget in (location, declaration, media): widget.setCurrentIndex(1)
    child.preview_button.click(); wait(ui.app, lambda: child._task is None)
    assert child.apply_button.isEnabled(), child.status.text()
    child.apply_button.click(); wait(ui.app, lambda: child._task is None)
    assert child.changed and len(child.prepared_operation_ids) == 1
    child.reject(); wait(ui.app, lambda: ui.dialog._task is None)
    assert source.exists()
    assert ui.dialog.search.text() == "prepared-model"
    assert ui.dialog.models.currentItem().data(0, Qt.UserRole) == identity
    assert ui.dialog.notes.toPlainText() == "Unsaved note retained across preparation"
    ui.dialog.manage_fast_button.click(); reopened = ui.dialog._cache_dialog
    ui.app.processEvents(); wait(ui.app, lambda: reopened._task is None and reopened._token is not None)
    assert reopened.resource_ids == () and reopened.entries.topLevelItemCount() == 1
    assert reopened.pins.count() > 0
    reopened.reject(); wait(ui.app, lambda: ui.dialog._task is None)


def test_cache_parent_close_waits_for_safe_preview_cancel(ui, tmp_path, monkeypatch):
    from PySide6.QtCore import Qt
    from threading import Event
    identity, source, child = _cache_workspace(ui, tmp_path)
    item, location, declaration, media = child._sources[identity]
    item.setCheckState(0, Qt.Checked)
    for widget in (location, declaration, media): widget.setCurrentIndex(1)
    entered = Event()
    def blocked(*_args, should_cancel, **_kwargs):
        entered.set()
        while not should_cancel(): time.sleep(.005)
        raise InterruptedError()
    monkeypatch.setattr(child.service, "preview_prepare", blocked)
    child.service_factory = None
    child.preview_button.click(); wait(ui.app, entered.is_set)
    ui.dialog.reject()
    assert ui.dialog.isVisible()
    wait(ui.app, lambda: not ui.dialog.isVisible() and child._task is None)
    assert source.exists()


def test_cache_commands_manage_empty_and_bound_registration_batch(ui):
    dialog = ui.dialog
    assert dialog.manage_fast_button.isEnabled() and not dialog.prepare_fast_button.isEnabled()
    dialog._registered_group = tuple(f"sha256:{index:064x}" for index in range(65))
    dialog._update_actions()
    assert not dialog.prepare_batch_button.isEnabled()
    commands = {command.key: command for command in dialog.dialog_commands.search_commands()}
    commands["dialog:find:models.manage_fast"].invoke()
    assert dialog.tabs.currentIndex() == 3 and not hasattr(dialog, "_cache_dialog")
    command = next(command for command in dialog.dialog_commands.commands if command.key == "models.manage_fast")
    assert command.invoke()
    child = dialog._cache_dialog
    ui.app.processEvents(); wait(ui.app, lambda: child._task is None)
    assert child.resource_ids == ()
    child.reject(); wait(ui.app, lambda: dialog._task is None)


@pytest.mark.parametrize("retained", [False, True])
def test_model_organization_holds_current_and_retained_fast_copies(ui, tmp_path, monkeypatch, retained):
    from core.model_relocation import RelocationSelection
    from core.model_resource_registry import inspect_model_resource
    from core.model_storage_policy import root_generation
    root = tmp_path / "managed-fast"; root.mkdir()
    source = root / "managed.safetensors"; source.write_bytes(model_bytes())
    identity = ui.registry.register(inspect_model_resource(source), role="lora", family="SDXL", expected_registry=ui.registry.snapshot()[1])
    snapshot, token = ui.registry.snapshot()
    permanent = str(tmp_path / "archive")
    snapshot["workspace"] = {"default_destination": permanent, "storage_policy": {"schema_version": 1, "mode": "single", "fast_root": "" if retained else str(root)}}
    if retained:
        snapshot["model_cache"] = {"schema_version": 1, "root_generations": {root_generation(str(root)): {"schema_version": 1, "root": str(root)}}, "entries": {}, "operations": {}, "leases": {}}
    ui.registry._save(snapshot, token)
    service = ui.dialog._relocation_service(snapshot)
    assert root in service.managed_roots and Path(permanent) not in service.managed_roots
    monkeypatch.setattr("core.model_relocation.inspect_model_resource", lambda *_args, **_kwargs: pytest.fail("Managed cache copy read by organization"))
    preview = service.preview((RelocationSelection(identity, source, "lora", "SDXL"),), expected_registry=ui.registry.snapshot()[1])
    assert preview.rows[0].status == "held" and "managed" in preview.rows[0].reason


def test_model_organization_holds_future_cache_boundary_metadata(ui):
    from core.model_resource_registry import ModelResourceError
    snapshot, _ = ui.registry.snapshot()
    snapshot["model_cache"] = {"schema_version": 999}
    with pytest.raises(ModelResourceError, match="Unsupported cache"):
        ui.dialog._relocation_service(snapshot)


def test_provider_offline_display_is_plain_and_cannot_autodownload(ui):
    ui.dialog._provider_loaded({"status": "stale", "description": "<script>not markup</script>", "files": []})
    assert "<script>" in ui.dialog.provider_details.toPlainText()
    assert ui.dialog.download_files.count() == 0
    assert not ui.dialog.network_consent.isChecked()
    assert not ui.registry.path.exists()


def test_provider_actions_stay_together_in_a_labeled_local_group(ui):
    from PySide6.QtWidgets import QGroupBox

    group = ui.dialog.findChild(QGroupBox, "providerEvidenceActions")
    assert group is not None
    assert group.title() == "Provider evidence actions"
    assert [button.text() for button in group.findChildren(type(ui.dialog.provider_cached))] == [
        "Read Cached Evidence",
        "Look Up Entered Query",
        "Search Provider",
        "Open Provider Page",
        "Preview Selected Download…",
    ]


def test_dialog_ribbon_reveals_model_sections_without_running_provider_work(ui):
    dialog = ui.dialog
    ribbon = dialog.dialog_commands
    assert [ribbon.bar.tabs.tabText(index) for index in range(ribbon.bar.tabs.count())] == [
        "Start", "Local Models", "Provider Evidence", "Planning", "Storage",
    ]
    assert dialog.tabs.currentIndex() == 0
    assert dialog.model_context.text().startswith("Browse and verify registered models.")
    assert not dialog.family.isVisible()
    assert not dialog.role.isVisible()
    assert [dialog.tabs.isTabVisible(index) for index in range(dialog.tabs.count())] == [
        True, True, False, False, False, True,
    ]
    assert ribbon.select_group("Provider Evidence")
    assert dialog.tabs.currentIndex() == 2
    assert not dialog.tabs.tabBar().isVisible()
    assert not any(dialog.tabs.isTabVisible(index) for index in range(dialog.tabs.count()))
    assert dialog.query.isVisible()
    assert dialog.provider_model_scope.isVisible()
    assert "No local model selected" in dialog.provider_model_scope.text()
    assert not dialog.network_consent.isChecked()
    assert not ui.registry.path.exists()
    assert dialog.model_context.text().startswith("Review cached evidence first.")
    assert ribbon.select_group("Storage")
    assert dialog.tabs.currentIndex() == 3
    assert dialog.model_context.text().startswith("Choose a storage goal above:")
    assert ribbon.select_group("Local Models")
    assert not dialog.provider_model_scope.isVisible()
    assert dialog.tabs.currentIndex() == 0
    assert [dialog.tabs.isTabVisible(index) for index in range(dialog.tabs.count())] == [
        True, True, False, False, False, True,
    ]
    assert not dialog.family.isVisible()
    assert not dialog.role.isVisible()


def test_populated_models_start_guides_add_and_preserves_expert_selection(qt_test_scope, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    from core.model_resource_registry import inspect_model_resource
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    app = qt_test_scope.app
    jobs = BackgroundJobManager()
    registry = ModelResourceRegistry(tmp_path / "profile" / "models.json")
    model = tmp_path / "existing.safetensors"; model.write_bytes(model_bytes())
    identity = registry.register(inspect_model_resource(model), role="lora", family="SDXL",
                                 expected_registry=registry.snapshot()[1])
    dialog = ModelWorkspaceDialog(registry, jobs)
    qt_test_scope.show(dialog)
    wait(app, lambda: dialog._task is None and dialog._registry_loaded)
    try:
        assert dialog.dialog_commands.bar._group == "Start"
        assert dialog.start_panel.isVisible() and not dialog.management_splitter.isVisible()
        assert not dialog.use_button.isVisible()
        assert "1 registered model" in dialog.start_summary.text()
        QTest.mouseClick(dialog.start_add_button, Qt.LeftButton)
        assert dialog.start_file_button.isVisible() and dialog.start_folder_button.isVisible()
        chosen = []
        monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: chosen.append(True) or ("", ""))
        QTest.mouseClick(dialog.start_file_button, Qt.LeftButton)
        assert chosen == [True] and dialog.dialog_commands.bar._group == "Start"
        assert dialog.start_add_panel.isVisible() and len(registry.snapshot()[0]["resources"]) == 1
        QTest.mouseClick(dialog.start_swarm_button, Qt.LeftButton)
        child = dialog._import_plan_dialog
        wait(app, lambda: child._task is None)
        assert child.isVisible() and dialog.dialog_commands.bar._group == "Local Models"
        QTest.mouseClick(child.close_button, Qt.LeftButton)
        wait(app, lambda: dialog._task is None and dialog.dialog_commands.bar._group == "Start")
        assert dialog.start_add_panel.isVisible()
        QTest.mouseClick(dialog.start_browse_button, Qt.LeftButton)
        assert dialog.management_splitter.isVisible() and not dialog.start_panel.isVisible()
        dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
        assert dialog.use_button.isVisible()
        dialog.notes.setPlainText("Pending expert note")
        assert dialog.models.currentItem().data(0, Qt.UserRole) == identity
        assert dialog.dialog_commands.select_group("Start")
        assert not dialog.use_button.isVisible()
        assert dialog.dialog_commands.select_group("Local Models")
        assert dialog.models.currentItem().data(0, Qt.UserRole) == identity
        assert dialog.notes.toPlainText() == "Pending expert note"
        assert dialog.dialog_commands.select_group("Start")
        QTest.mouseClick(dialog.start_choose_button, Qt.LeftButton)
        assert dialog.dialog_commands.bar._group == "Planning"
        assert dialog.planning_panel.isVisible() and not dialog.management_splitter.isVisible()
        assert dialog.planning_heading.text() == "Choose a model plan"
        assert "existing.safetensors" in dialog.planning_summary.text()
        assert not dialog.use_button.isVisible()
        QTest.mouseClick(dialog.planning_browser_button, Qt.LeftButton)
        assert dialog.management_splitter.isVisible() and dialog.search.isVisible()
        assert not dialog.use_button.isVisible()
        assert dialog.models.currentItem().data(0, Qt.UserRole) == identity
        assert dialog.notes.toPlainText() == "Pending expert note"
        QTest.mouseClick(dialog.planning_browser_button, Qt.LeftButton)
        assert not dialog.management_splitter.isVisible()
        assert dialog.notes.toPlainText() == "Pending expert note"
        assert dialog.dialog_commands.select_group("Start")
        QTest.mouseClick(dialog.start_storage_button, Qt.LeftButton)
        assert dialog.dialog_commands.bar._group == "Storage"
        assert dialog.models.currentItem().data(0, Qt.UserRole) == identity
    finally:
        discard_synthetic_notes_and_close(dialog); jobs.shutdown()


def test_task_specific_model_entry_skips_generic_start(qt_test_scope, tmp_path):
    from core.model_resource_registry import inspect_model_resource
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    app = qt_test_scope.app
    jobs = BackgroundJobManager()
    registry = ModelResourceRegistry(tmp_path / "profile" / "models.json")
    model = tmp_path / "existing.safetensors"; model.write_bytes(model_bytes())
    registry.register(inspect_model_resource(model), role="lora", family="SDXL",
                      expected_registry=registry.snapshot()[1])
    dialog = ModelWorkspaceDialog(registry, jobs, initial_role="lora", select_plan=True)
    qt_test_scope.show(dialog)
    wait(app, lambda: dialog._task is None and dialog._registry_loaded)
    try:
        assert dialog.dialog_commands.bar._group == "Local Models"
        assert not dialog.start_panel.isVisible() and dialog.management_splitter.isVisible()
    finally:
        discard_synthetic_notes_and_close(dialog); jobs.shutdown()


def test_planning_without_registered_models_keeps_add_path_visible(ui):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    dialog = ui.dialog
    wait(ui.app, lambda: dialog._task is None and dialog._registry_loaded)
    bar = dialog.dialog_commands.bar
    start_index = next(index for index in range(bar.tabs.count()) if bar.tabs.tabData(index) == "Start")
    QTest.mouseClick(bar.tabs, Qt.LeftButton, pos=bar.tabs.tabRect(start_index).center())
    assert dialog.dialog_commands.bar._group == "Start"
    assert dialog._registry_loaded and not dialog._rows
    QTest.mouseClick(dialog.start_choose_button, Qt.LeftButton)
    assert dialog.planning_panel.isVisible() and not dialog.management_splitter.isVisible()
    assert dialog.planning_heading.text() == "Choose a model plan"
    assert dialog.planning_add_button.isVisible()
    assert "No models are registered yet" in dialog.planning_summary.text()
    QTest.mouseClick(dialog.planning_add_button, Qt.LeftButton)
    assert dialog.dialog_commands.bar._group == "Start"
    assert dialog.start_add_panel.isVisible()


def test_start_navigation_preserves_pending_folder_review(ui, tmp_path):
    root = tmp_path / "pending-review"; root.mkdir()
    (root / "one.safetensors").write_bytes(model_bytes())
    dialog = ui.dialog
    dialog.preview_folder(root); wait(ui.app, lambda: dialog._task is None)
    prepare_registration(dialog)
    preview = dialog._index_preview
    checked = set(dialog._folder_checked)
    assert dialog.tabs.currentIndex() == 4
    assert dialog.dialog_commands.select_group("Start")
    assert dialog.start_panel.isVisible()
    assert dialog.dialog_commands.select_group("Local Models")
    assert dialog.tabs.currentIndex() == 4 and dialog.tabs.isTabVisible(4)
    assert dialog._index_preview is preview and dialog._folder_checked == checked
    assert dialog.folder_files.isVisible()


def test_start_keeps_retry_visible_after_registry_load_failure(ui, monkeypatch):
    dialog = ui.dialog
    assert dialog.dialog_commands.select_group("Start")
    monkeypatch.setattr(ui.registry, "snapshot", lambda: (_ for _ in ()).throw(OSError("synthetic registry unavailable")))
    dialog.reload_button.click()
    wait(ui.app, lambda: dialog._task is None)
    assert dialog.start_panel.isVisible() and not dialog._registry_loaded
    assert dialog.start_reload_button.isVisible() and dialog.start_reload_button.isEnabled()
    assert not dialog.start_add_button.isEnabled()
    assert "unavailable" in dialog.start_summary.text().lower()


def test_dialog_ribbon_search_reveals_provider_query_without_lookup(ui):
    dialog = ui.dialog
    commands = {
        command.key: command for command in dialog.dialog_commands.search_commands()
    }
    commands["dialog:find:models.provider_query"].invoke()
    assert dialog.tabs.currentIndex() == 2
    assert not dialog.network_consent.isChecked()
    assert dialog._task is None
    assert not ui.registry.path.exists()


def test_dialog_ribbon_keeps_stop_work_visible_and_locks_navigation_when_busy(ui):
    dialog = ui.dialog
    assert dialog.dialog_commands.select_group("Provider Evidence")
    dialog._task = object()
    dialog._update_actions()
    assert dialog.cancel_work_button.isVisible()
    assert dialog.cancel_work_button.isEnabled()
    assert not dialog.dialog_commands.bar.tabs.isEnabled()
    dialog._task = None
    dialog._update_actions()


def test_single_file_inspection_rejects_protected_scope_before_inspector(ui, monkeypatch, tmp_path):
    import core.model_resource_registry as module
    root = tmp_path / "synthetic-protected-library"
    ui.dialog.workspace.protected_roots = (root,)
    calls = []
    monkeypatch.setattr(module, "inspect_model_resource", lambda *args, **kwargs: calls.append(args))
    ui.dialog.inspect_path(root / "example.safetensors")
    wait(ui.app, lambda: ui.dialog._task is None)
    assert not calls
    assert "separate from image libraries" in ui.dialog.status.text()
    assert ui.dialog._inspection is None
    assert not ui.registry.path.exists()


def test_opening_setup_folders_preserves_model_drafts(ui, monkeypatch):
    import qt_app.folder_locations as folder_ui
    marker = object()
    ui.dialog._index_preview = marker
    ui.dialog.notes.setPlainText("Pending user notes")
    monkeypatch.setattr(folder_ui, "open_folder_locations", lambda *a, **k: None)
    ui.dialog._choose_destination()
    assert ui.dialog._index_preview is marker
    assert ui.dialog.notes.toPlainText() == "Pending user notes"
    assert ui.dialog.default_destination.isReadOnly()
    assert ui.dialog.destination_overrides.isReadOnly()


def test_single_file_inspection_returns_to_visible_registration(ui, tmp_path):
    path = tmp_path / "example.safetensors"
    path.write_bytes(model_bytes())
    ui.dialog.tabs.setCurrentIndex(2)
    ui.dialog.inspect_path(path)
    wait(ui.app, lambda: ui.dialog._task is None)
    assert ui.dialog.tabs.currentIndex() == 0
    assert ui.dialog.use_button.isVisible()
    assert ui.dialog.use_button.text() == "Register Model"
    assert ui.dialog._inspection.path == path
    assert ui.dialog.family.isVisible()
    assert ui.dialog.role.isVisible()
    assert ui.dialog.single_file_panel.isVisible()
    assert path.name in ui.dialog.single_file_summary.text()
    assert not ui.dialog.management_splitter.isVisible()
    assert not ui.dialog.search.isVisible()
    assert not ui.dialog.single_file_identity.isVisible()
    ui.dialog.single_file_identity_toggle.click()
    assert ui.dialog.single_file_identity.isVisible()
    assert str(path) in ui.dialog.single_file_identity.toPlainText()
    ui.dialog.single_file_browse_button.click()
    assert ui.dialog.management_splitter.isVisible()
    assert ui.dialog.single_file_return_button.isVisible()
    ui.dialog.single_file_return_button.click()
    assert ui.dialog.single_file_panel.isVisible()
    assert not ui.dialog.management_splitter.isVisible()
    assert not ui.registry.path.exists()


def test_selected_resource_replaces_previous_base_without_discarding_expert_settings(ui, monkeypatch):
    from core.training_configuration import TrainingConfiguration
    from core.model_workflow_guidance import ModelWorkflowGuidanceService, MachineCapabilityProfile
    from qt_app.model_workflow_guidance_dialog import ModelWorkflowGuidanceDialog
    captured = []
    def inspect(dialog):
        captured.append(dialog)
        return 0
    monkeypatch.setattr(ModelWorkflowGuidanceDialog, "exec", inspect)
    ui.dialog.guidance_configuration = TrainingConfiguration(base_model_id="sha256:" + "a" * 64, batch_size=3, override_reason="Deliberate batch")
    identity = "sha256:" + "b" * 64
    ui.dialog._guidance_ready((ModelWorkflowGuidanceService(), MachineCapabilityProfile(),
                               ui.registry.snapshot()[0], ()), identity)
    configuration = captured[0].current_configuration
    assert configuration.base_model_id == identity
    assert configuration.batch_size == 3
    assert configuration.override_reason == "Deliberate batch"
    assert ui.dialog.guidance_configuration.base_model_id != identity
    captured[0].close()


def test_generation_guidance_review_keeps_training_draft_and_names_generation_route(ui, monkeypatch):
    from core.training_configuration import TrainingConfiguration
    from core.model_workflow_guidance import ModelWorkflowGuidanceService, MachineCapabilityProfile
    from qt_app.model_workflow_guidance_dialog import ModelWorkflowGuidanceDialog
    from PySide6.QtWidgets import QDialog

    original = TrainingConfiguration(batch_size=3, override_reason="Deliberate batch")
    ui.dialog.dialog_commands.select_group("Planning")
    ui.dialog.guidance_configuration = original
    def accept_generation(dialog):
        dialog.workflow.setCurrentIndex(dialog.workflow.findData("generation"))
        dialog.goal.setText("Create an image")
        dialog.build_preview()
        dialog._accept_plan()
        return dialog.result()
    monkeypatch.setattr(ModelWorkflowGuidanceDialog, "exec", accept_generation)
    ui.dialog._guidance_ready((ModelWorkflowGuidanceService(), MachineCapabilityProfile(),
                               ui.registry.snapshot()[0], ()), "")
    assert ui.dialog.guidance_configuration is original
    assert ui.dialog.selected_guidance.request.workflow_kind == "generation"
    assert ui.dialog.selected_generation_configuration is not None
    assert ui.dialog.generation_handoff is not None
    assert ui.dialog.continue_generation_button.isVisible()
    assert "new draft" in ui.dialog.status.text()


def test_provider_file_selection_keeps_exact_attribution_and_opens_version_page(ui, monkeypatch):
    import json
    from core.model_provider_evidence import ProviderEvidenceService, ProviderQuery
    from tests.test_model_provider_evidence import civitai_version
    payload = civitai_version()
    service = ProviderEvidenceService(ui.registry.path.parent / "cache.json",
        fetcher=lambda url, *_: (200, {}, json.dumps(payload).encode(), url))
    result = service.lookup(ProviderQuery("civitai", "version_id", str(payload["id"])), allow_network=True, confirmed=True)
    ui.dialog._provider_loaded(result)
    assert ui.dialog.provider_listings.count() == 1
    file = ui.dialog.download_files.currentData()
    assert file["sha256"] and file["version_id"] == payload["id"]
    assert file["provider"] == "civitai"
    opened = []
    import qt_app.model_workspace_dialog as module
    monkeypatch.setattr(module.QDesktopServices, "openUrl", lambda url: opened.append(url.toString()))
    ui.dialog._open_provider()
    assert opened == [result["items"][0]["page_url"]]


@pytest.mark.parametrize("change", ["goal", "kind", "profile", "version", "base"])
def test_guided_plan_inputs_cannot_silently_reuse_stale_expert_settings(ui, monkeypatch, change):
    from core.model_workflow_guidance import ModelWorkflowGuidanceService, GuidanceRequest, MachineCapabilityProfile
    from core.export_profile import export_profile_by_id
    from qt_app.training_candidate_plan_dialog import TrainingCandidateGoalDialog
    from dataclasses import replace
    base = export_profile_by_id("collectigen.sdxl.tags-only")
    store = SimpleNamespace(all_profiles=lambda: (base,), resolve=lambda _: base)
    dialog = TrainingCandidateGoalDialog(10, store, "explicit", jobs=ui.jobs)
    plan = ModelWorkflowGuidanceService().recommend(GuidanceRequest("Teach style", "style", "circlestone-labs/anima-base-v1.0"), MachineCapabilityProfile())
    dialog._guided_profile = plan.caption_profile
    dialog._guided_configuration = replace(plan.configuration, batch_size=2, override_reason="Deliberate batch")
    dialog.profile_choice.addItem(plan.caption_profile.name, plan.caption_profile.profile_id)
    dialog.profile_choice.setCurrentIndex(1)
    dialog.goal_text.setText("Teach style"); dialog.goal_kind.setCurrentIndex(dialog.goal_kind.findData("style"))
    dialog.target_version.setText(plan.version)
    dialog.base_model_id.setText(plan.configuration.base_model_id)
    dialog._guided_input_signature = dialog._guidance_signature()
    dialog._update_state()
    assert dialog.selected_configuration().batch_size == 2
    if change == "goal": dialog.goal_text.setText("Teach another style")
    elif change == "kind": dialog.goal_kind.setCurrentIndex(dialog.goal_kind.findData("character"))
    elif change == "profile": dialog.profile_choice.setCurrentIndex(0)
    elif change == "version": dialog.target_version.setText("changed-version")
    else: dialog.base_model_id.setText("sha256:" + "c" * 64)
    configuration = dialog.selected_configuration()
    assert configuration.batch_size == 1
    assert configuration.override_reason != "Deliberate batch"
    assert configuration.base_model_id == dialog.base_model_id.text().strip()
    assert configuration.target_model_version == dialog.target_version.text().strip()
    assert configuration.target_model_family == dialog.selected_profile().target_model_family
    assert "Guidance inputs changed" in dialog.profile_detail.text()
    assert not dialog.continue_button.isEnabled()
    assert dialog._guided_configuration.batch_size == 2
    dialog.reject()


def test_dataset_guidance_passes_exact_profile_configuration_and_frozen_images_once(monkeypatch, tmp_path):
    from tests.test_training_candidate_plan_ui import _app, _scope_page, _image
    import qt_app.dataset_page as module
    from qt_app.training_candidate_plan_dialog import TrainingScopeKind
    from core.model_workflow_guidance import ModelWorkflowGuidanceService, GuidanceRequest, MachineCapabilityProfile
    from core.training_candidate_selection import TrainingGoal
    _app(monkeypatch)
    selected = _image(tmp_path / "library" / "image.png")
    page, _, _, _ = _scope_page(tmp_path, (selected,), (selected,))
    guidance = ModelWorkflowGuidanceService().recommend(GuidanceRequest("Teach style", "style", "circlestone-labs/anima-base-v1.0"), MachineCapabilityProfile())
    class Choice:
        _guided_profile = guidance.caption_profile
        def __init__(self, *args, **kwargs): pass
        def exec(self): return module.QDialog.Accepted
        def selected_scope_kind(self): return TrainingScopeKind.SELECTED
        def training_goal(self): return TrainingGoal("Teach style", kind="style", target_model_family=guidance.family, target_model_version=guidance.version)
        def selected_profile(self): return guidance.caption_profile
        def selected_configuration(self): return guidance.configuration
    monkeypatch.setattr(module, "TrainingCandidateGoalDialog", Choice)
    monkeypatch.setattr(module.DatasetPage, "current_stage", lambda _: "complete")
    monkeypatch.setattr(module.DatasetPage, "_storage_scope_ready", lambda *args, **kwargs: True)
    module.DatasetPage.plan_training_dataset_scope(page)
    args, kwargs = page._start_training_candidate_plan.call_args
    assert args[0] == (selected,) and args[2] is guidance.caption_profile
    assert kwargs["configuration"] is guidance.configuration
    assert page._start_training_candidate_plan.call_count == 1
    assert page._training_export_profile_id == ""
