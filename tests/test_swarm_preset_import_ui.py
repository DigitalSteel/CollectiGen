"""Synthetic source imports into the real canonical preset collection."""
from copy import deepcopy
from threading import Event
import time
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt

from core.background_jobs import BackgroundJobManager
from core.generation_saved_work import PromptPresetCollection
from core.swarm_preset_import import SwarmPresetImportService, PINNED_REVISION
from qt_app.swarm_preset_import_dialog import SwarmPresetImportDialog


def wait(app, predicate):
    deadline = time.monotonic() + 10
    while not predicate() and time.monotonic() < deadline:
        app.processEvents(); time.sleep(.005)
    app.processEvents(); assert predicate()


def preset_import_rig(tmp_path):
    projection = {"schema_version": 1, "source_revision": PINNED_REVISION,
        "server_fingerprint": "a" * 64, "account_fingerprint": "b" * 64,
        "presets": [{"author": "Synthetic author", "title": "Portrait / soft light", "description": "Synthetic",
            "preview_image": "https://example.invalid/artwork-not-fetched", "is_starred": False,
            "param_map": {"prompt": "soft {value} light", "negativeprompt": "grain", "steps": "24"}}]}
    calls = []
    def reader(*, consent=False, cancelled=None):
        calls.append(consent)
        assert consent is True
        return deepcopy(projection)
    collection = PromptPresetCollection(tmp_path)
    service = SwarmPresetImportService(collection, reader)
    return SimpleNamespace(projection=projection, calls=calls, collection=collection, service=service)


@pytest.fixture
def ui(qt_test_scope, tmp_path):
    from PySide6.QtWidgets import QApplication
    rig = preset_import_rig(tmp_path)
    jobs = BackgroundJobManager(); dialogs = []
    def open_dialog():
        dialog = SwarmPresetImportDialog(jobs, service=rig.service)
        dialogs.append(dialog); dialog.show()
        return dialog
    yield SimpleNamespace(**rig.__dict__, jobs=jobs, app=QApplication.instance(), open=open_dialog)
    for dialog in dialogs: dialog.reject()
    jobs.shutdown(); QApplication.instance().processEvents()


def read(ui, dialog):
    dialog.consent.setChecked(True); dialog.read_button.click()
    wait(ui.app, lambda: dialog._task is None)
    assert dialog.rows.topLevelItemCount(), dialog.status.text()


def select_and_preview(ui, dialog):
    dialog.rows.topLevelItem(0).setCheckState(0, Qt.Checked)
    dialog.preview_button.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog._review is not None, dialog.status.text()


def test_explicit_consent_read_review_first_import_reopen_and_repeat(ui):
    dialog = ui.open()
    assert not ui.calls and not dialog.read_button.isEnabled()
    read(ui, dialog); select_and_preview(ui, dialog)
    assert dialog.apply_button.isEnabled() and "AFTER IMPORT" in dialog.details.toPlainText()
    imported = []; dialog.imported.connect(imported.append)
    dialog.apply_button.click(); wait(ui.app, lambda: dialog._task is None)
    assert imported and imported[0]["outcomes"][0]["state"] == "saved"
    item = ui.collection.load(imported[0]["outcomes"][0]["item_id"])
    assert item["preset"].schema_version == 2
    reopened = ui.open(); read(ui, reopened); select_and_preview(ui, reopened)
    assert reopened._review["operations"][0]["action"] == "keep_local"


def test_changed_source_conflict_defaults_keep_and_reviewed_update_visible(ui):
    dialog = ui.open(); read(ui, dialog); select_and_preview(ui, dialog)
    dialog.apply_button.click(); wait(ui.app, lambda: dialog._task is None)
    ui.projection["presets"][0]["param_map"]["negativeprompt"] = "changed negative"
    read(ui, dialog); select_and_preview(ui, dialog)
    assert dialog._review["operations"][0]["action"] == "keep_local"
    row = dialog.rows.topLevelItem(0); key = row.data(0, Qt.UserRole)["source_key"]
    dialog._actions[key].setCurrentIndex(dialog._actions[key].findData("update"))
    assert dialog._review is None
    dialog.preview_button.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog._review["operations"][0]["action"] == "update"
    assert "changed negative" in dialog.details.toPlainText()


def test_held_fields_and_duplicate_identities_are_visible_without_artwork(ui):
    ui.projection["presets"][0]["param_map"]["prompt"] = "<region:0,0,1,1> unsupported"
    ui.projection["presets"].append(deepcopy(ui.projection["presets"][0]))
    dialog = ui.open(); read(ui, dialog)
    item = dialog.rows.topLevelItem(0)
    assert "Duplicate" in item.text(2)
    assert not item.flags() & Qt.ItemIsUserCheckable
    assert not dialog.apply_button.isEnabled()


def test_source_change_after_review_cannot_write_collection(ui):
    dialog = ui.open(); read(ui, dialog); select_and_preview(ui, dialog)
    ui.projection["account_fingerprint"] = "c" * 64
    dialog.apply_button.click(); wait(ui.app, lambda: dialog._task is None)
    assert "changed" in dialog.status.text() and dialog._review is None
    assert not ui.collection.directory.exists()


def test_selection_or_consent_change_invalidates_prepared_import(ui):
    dialog = ui.open(); read(ui, dialog); select_and_preview(ui, dialog)
    dialog.rows.topLevelItem(0).setCheckState(0, Qt.Unchecked)
    assert dialog._review is None and not dialog.apply_button.isEnabled()
    select_and_preview(ui, dialog)
    dialog.consent.setChecked(False)
    assert dialog._projection is None and dialog.rows.topLevelItemCount() == 0


def test_close_waits_for_active_source_read(ui, monkeypatch):
    dialog = ui.open(); entered = Event(); release = Event()
    original = ui.service.read
    def blocked(**kwargs):
        entered.set(); release.wait(5); return original(**kwargs)
    monkeypatch.setattr(ui.service, "read", blocked)
    dialog.consent.setChecked(True); dialog.read_button.click(); wait(ui.app, entered.is_set)
    callbacks = []
    assert not dialog.request_parent_close(lambda: callbacks.append(True)) and not callbacks
    release.set(); wait(ui.app, lambda: dialog._task is None)
    assert callbacks == [True] and not dialog.has_changed
