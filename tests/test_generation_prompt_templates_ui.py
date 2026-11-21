from PySide6.QtWidgets import QDialog
import json

from core.generation_prompt_templates import PromptPreset
from qt_app.generation_prompt_templates_dialog import GenerationPromptTemplatesDialog


def request():
    return {"positive_prompt": "old scene", "negative_prompt": "grain",
            "seed": 11, "steps": 18, "cfg_scale": 4.5, "model": "pinned model"}


def _browse_presets():
    return [{"schema_version": 1, "preset_id": identity, "name": "Portrait/" + identity,
             "positive_prompt": identity + " scene", "negative_prompt": "", "settings": {"steps": 30}}
            for identity in ("first", "second")]


def test_browsing_and_cancel_open_preserve_edited_text_choices_and_preview(qt_test_scope, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    dialog = GenerationPromptTemplatesDialog(request(), initial_context={"presets": _browse_presets()})
    dialog.preset_browser.select_resource("first"); dialog.open_preset_button.click()
    dialog.positive_prompt.setPlainText("unsaved editor text")
    dialog.positive_mode.setCurrentIndex(dialog.positive_mode.findData("replace"))
    dialog.setting_checks["steps"].setChecked(True)
    dialog.preview_button.click()
    payload = dialog._preview_payload; before = dialog.preview_text.toPlainText()
    dialog.workflow_tabs.setCurrentIndex(0)
    dialog.preset_browser.select_resource("second")
    dialog.preset_browser.search.setText("second")
    dialog.preset_browser.browser.view_mode.setCurrentIndex(3)
    assert dialog._preview_payload is payload and dialog.preview_text.toPlainText() == before
    assert dialog.positive_prompt.toPlainText() == "unsaved editor text"
    assert not dialog.apply_button.isEnabled()
    asked = []
    monkeypatch.setattr(QMessageBox, "question", lambda *args: asked.append(args) or QMessageBox.Cancel)
    dialog.open_preset_button.click()
    assert asked and dialog._preview_payload is payload
    assert dialog.preset_id.text() == "first" and dialog.setting_checks["steps"].isChecked()
    dialog.workflow_tabs.setCurrentIndex(1)
    assert dialog.apply_button.isEnabled()
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.Discard)
    dialog.open_preset_button.click()
    assert dialog.preset_id.text() == "second" and dialog._preview_payload is None
    assert dialog.workflow_tabs.currentIndex() == 1


def test_settings_only_choice_requires_explicit_discard_for_open_or_new(qt_test_scope, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    dialog = GenerationPromptTemplatesDialog(request(), initial_context={"presets": _browse_presets()})
    dialog.preset_browser.select_resource("first"); dialog.open_preset_button.click()
    dialog.setting_checks["steps"].setChecked(True)
    asked = []
    monkeypatch.setattr(QMessageBox, "question", lambda *args: asked.append(args) or QMessageBox.Cancel)
    dialog.preset_browser.select_resource("second"); dialog.open_preset_button.click()
    dialog.new_button.click()
    assert len(asked) == 2 and dialog.preset_id.text() == "first"
    assert dialog.setting_checks["steps"].isChecked()
    assert "application choices" in asked[0][2]


def test_save_in_draft_retains_application_choices(qt_test_scope):
    dialog = GenerationPromptTemplatesDialog(request())
    dialog.preset_id.setText("kept"); dialog.preset_name.setText("Kept")
    dialog.positive_mode.setCurrentIndex(dialog.positive_mode.findData("append"))
    dialog.setting_checks["steps"].setChecked(True)
    dialog.save_button.click()
    assert dialog.positive_mode.currentData() == "append" and dialog.setting_checks["steps"].isChecked()
    assert dialog.preset_browser.selected_descriptor().preset_id == "kept"


def test_preview_apply_keeps_pinned_settings_and_resolves_wildcards(qt_test_scope):
    dialog = GenerationPromptTemplatesDialog(request())
    dialog.preset_name.setText("Lighting")
    dialog.positive_prompt.setPlainText("<wildcard:light> portrait")
    dialog.negative_prompt.setPlainText("blur")
    dialog.positive_mode.setCurrentIndex(2)
    dialog.negative_mode.setCurrentIndex(2)
    dialog.wildcard_name.setText("light")
    dialog.wildcard_choices.setPlainText("soft\nhard")
    dialog.preview_button.click()
    assert dialog.apply_button.isEnabled()
    readable = dialog.preview_text.toPlainText()
    assert "Positive prompt · Replace current\nBefore:\nold scene\nAfter:\n" in readable
    assert "Negative prompt · Replace current\nBefore:\ngrain\nAfter:\nblur" in readable
    assert "Wildcard choices\nSeed: 11\nlight · choice " in readable
    assert "resolved_after" not in readable
    assert "resolved_after" in dialog.preview_details.toPlainText()
    assert dialog.preview_tabs.currentIndex() == 0
    dialog.apply_button.click()
    result = dialog.result_payload()
    assert dialog.result() == QDialog.Accepted
    assert result["request"]["model"] == "pinned model"
    assert result["request"]["steps"] == 18
    assert result["request"]["positive_prompt"] in {"soft portrait", "hard portrait"}
    assert result["context"]["authored_positive_prompt"] == "<wildcard:light> portrait"
    assert result["context"]["catalog"] == {"light": ["soft", "hard"]}
    assert result["context"]["resolved_tokens"][0]["name"] == "light"


def test_any_edit_invalidates_preview_and_cancel_returns_nothing(qt_test_scope):
    dialog = GenerationPromptTemplatesDialog(request())
    dialog.preview_button.click()
    assert dialog.apply_button.isEnabled()
    dialog.seed.setText("12")
    assert not dialog.apply_button.isEnabled()
    assert dialog.preview_text.toPlainText() == ""
    assert dialog.preview_details.toPlainText() == ""
    dialog.apply_preview()
    assert dialog.result_payload() is None
    dialog.preview_button.click()
    assert dialog.apply_button.isEnabled()
    dialog.wildcard_choices.setPlainText("new choice")
    assert not dialog.apply_button.isEnabled()
    dialog.reject()
    assert dialog.result_payload() is None


def test_named_preset_save_browse_and_selected_setting_override(qt_test_scope):
    dialog = GenerationPromptTemplatesDialog(request())
    dialog.preset_id.setText("portrait")
    dialog.preset_name.setText("Portrait")
    dialog.positive_prompt.setPlainText("new portrait")
    dialog.save_button.click()
    assert dialog.preset_list.count() == 1
    assert dialog.preset_list.item(0).text() == "Portrait"
    assert "Preset ID: portrait" in dialog.preset_list.item(0).toolTip()
    assert dialog.presets["portrait"].settings["steps"] == 18
    dialog.current_request["steps"] = 25
    dialog.preset_list.setCurrentRow(0); dialog.open_preset_button.click()
    dialog.positive_mode.setCurrentIndex(2)
    dialog.setting_checks["steps"].setChecked(True)
    dialog.preview_button.click()
    assert dialog.apply_button.isEnabled()
    assert "Selected settings\nSteps: 25 → 18" in dialog.preview_text.toPlainText()
    dialog.apply_button.click()
    result = dialog.result_payload()
    assert result["request"]["positive_prompt"] == "new portrait"
    assert result["request"]["steps"] == 18
    assert result["context"]["presets"][0]["preset_id"] == "portrait"


def test_missing_wildcard_blocks_preview_and_shows_recovery(qt_test_scope):
    dialog = GenerationPromptTemplatesDialog(request())
    dialog.positive_prompt.setPlainText("<wildcard:missing>")
    dialog.positive_mode.setCurrentIndex(2)
    dialog.preview_button.click()
    assert not dialog.apply_button.isEnabled()
    assert "missing from the selected catalog" in dialog.status.text()
    dialog.wildcard_name.setText("missing")
    dialog.wildcard_choices.setPlainText("available")
    dialog.preview_button.click()
    assert dialog.apply_button.isEnabled()


def test_saved_preset_unknown_fields_keep_exact_hash_on_preview(qt_test_scope):
    saved = {"schema_version": 1, "preset_id": "saved", "name": "Saved",
             "positive_prompt": "authored", "negative_prompt": "",
             "settings": {"steps": 30}, "future_note": {"owner": "local"}}
    dialog = GenerationPromptTemplatesDialog(request(), initial_context={"presets": [saved]})
    dialog.preset_list.setCurrentRow(0); dialog.open_preset_button.click()
    dialog.positive_mode.setCurrentIndex(2)
    dialog.preview_button.click()
    assert dialog.apply_button.isEnabled()
    dialog.apply_button.click()
    assert dialog.result_payload()["context"]["preset_sha256"] == PromptPreset.from_dict(saved).content_sha256


def test_local_json_export_import_roundtrip_without_implicit_apply(qt_test_scope, monkeypatch, tmp_path):
    from PySide6.QtWidgets import QFileDialog
    exported = tmp_path / "prompts.json"
    dialog = GenerationPromptTemplatesDialog(request())
    dialog.preset_id.setText("portrait")
    dialog.preset_name.setText("Portrait")
    dialog.save_preset()
    dialog.wildcard_name.setText("light")
    dialog.wildcard_choices.setPlainText("soft\nhard")
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (str(exported), ""))
    dialog.export_json()
    bundle = json.loads(exported.read_text(encoding="utf-8"))
    assert bundle["presets"][0]["preset_id"] == "portrait"
    assert bundle["catalog"] == {"light": ["soft", "hard"]}
    reopened = GenerationPromptTemplatesDialog(request())
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(exported), ""))
    reopened.import_json()
    assert reopened.preset_list.count() == 1
    assert reopened.catalog == {"light": ["soft", "hard"]}
    assert reopened.result_payload() is None


def test_export_declined_overwrite_keeps_existing_bytes(qt_test_scope, monkeypatch, tmp_path):
    from PySide6.QtWidgets import QFileDialog, QMessageBox
    exported = tmp_path / "existing.json"
    exported.write_bytes(b"original")
    dialog = GenerationPromptTemplatesDialog(request())
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (str(exported), ""))
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.No)
    dialog.export_json()
    assert exported.read_bytes() == b"original"
    assert "not changed" in dialog.status.text()


def _wait_io(dialog):
    import time
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance(); deadline = time.monotonic() + 10
    while dialog._task is not None and time.monotonic() < deadline:
        app.processEvents(); time.sleep(.005)
    app.processEvents(); assert dialog._task is None


def test_collection_create_cancel_editor_reopen_and_snapshot_stays_independent(qt_test_scope, tmp_path):
    from core.background_jobs import BackgroundJobManager
    from core.generation_saved_work import PromptPresetCollection
    jobs = BackgroundJobManager(); collection = PromptPresetCollection(tmp_path)
    dialog = GenerationPromptTemplatesDialog(request(), jobs=jobs, storage_root=tmp_path)
    try:
        dialog.preset_id.setText("portrait"); dialog.preset_name.setText("Portrait collection")
        dialog.positive_prompt.setPlainText("stored portrait")
        dialog.save_collection_button.click()
        review = dialog._child
        review.preview_button.click(); _wait_io(dialog)
        assert review.confirm_button.isEnabled() and "stored portrait" in review.preview_text.toPlainText()
        review.confirm_button.click(); _wait_io(dialog)
        assert dialog.collection_saved and dialog.result_payload() is None
        identity = dialog._collection_item_id
        dialog.reject()
        assert collection.load(identity)["preset"].positive_prompt == "stored portrait"
        reopened = GenerationPromptTemplatesDialog(request(), jobs=jobs, storage_root=tmp_path)
        reopened.open_collection(); browser = reopened._child; _wait_io(browser)
        browser.tree.topLevelItem(0).setSelected(True)
        assert browser.open_button.isEnabled() and browser.export_button.isEnabled()
        browser.open_button.click(); _wait_io(reopened)
        assert reopened.positive_prompt.toPlainText() == "stored portrait"
        loaded = collection.load(identity)
        updated = PromptPreset.from_dict({**loaded["preset"].to_dict(), "positive_prompt": "later collection edit"})
        collection.apply(collection.preview_save(updated, action="update", item_id=identity, expected_digest=loaded["storage_digest"]), confirmed=True)
        reopened.positive_mode.setCurrentIndex(reopened.positive_mode.findData("replace"))
        reopened.preview_button.click(); reopened.apply_button.click()
        assert reopened.result_payload()["request"]["positive_prompt"] == "stored portrait"
        assert reopened.result_payload()["context"]["presets"][0]["positive_prompt"] == "stored portrait"
    finally:
        dialog.reject(); jobs.shutdown()


def test_imported_compose_held_side_and_omissions_require_independent_choices(qt_test_scope, tmp_path):
    from tests.test_swarm_preset_import_ui import preset_import_rig
    rig = preset_import_rig(tmp_path)
    rig.projection["presets"][0]["param_map"].update(negativeprompt="<region:0,0,1,1> held", model="unbound.safetensors")
    source = rig.service.read(consent=True); preset = rig.service.candidates(source)[0]["preset"]
    dialog = GenerationPromptTemplatesDialog(request(), initial_context={"presets": [preset.to_dict()]})
    dialog.preset_list.setCurrentRow(0); dialog.open_preset_button.click()
    assert dialog.preset_list.item(0).text() == preset.name
    assert preset.preset_id in dialog.preset_list.item(0).toolTip().replace("\u200b", "")
    assert dialog.negative_prompt.isReadOnly() and dialog.negative_mode.count() == 1
    assert dialog.positive_mode.findData("compose") >= 0 and dialog.positive_mode.findData("replace") == -1
    dialog.positive_mode.setCurrentIndex(dialog.positive_mode.findData("compose"))
    dialog.setting_checks["steps"].setChecked(True)
    dialog.preview_button.click()
    assert not dialog.apply_button.isEnabled() and "acknowledge" in dialog.status.text()
    dialog.acknowledge_omissions.setChecked(True); dialog.preview_button.click()
    assert dialog.apply_button.isEnabled(), dialog.status.text()
    readable = dialog.preview_text.toPlainText()
    assert "Omitted source fields\n" in readable and "model" in readable
    assert "Steps: 18 → 24" in readable
    assert "No wildcard expansion. Imported prompt text is preserved exactly." in readable
    dialog.apply_button.click(); result = dialog.result_payload()
    assert result["request"]["positive_prompt"] == "soft old scene light"
    assert result["request"]["negative_prompt"] == "grain" and result["request"]["model"] == "pinned model"
    assert result["request"]["steps"] == 24
    assert result["context"]["presets"][0]["schema_version"] == 2
    assert "model" in result["context"]["preset_application"]["omitted_fields"]


def test_imported_scalar_subset_does_not_expand_kept_local_wildcards(qt_test_scope, tmp_path):
    from tests.test_swarm_preset_import_ui import preset_import_rig
    rig = preset_import_rig(tmp_path)
    rig.projection["presets"][0]["param_map"] = {"steps": "24"}
    preset = rig.service.candidates(rig.service.read(consent=True))[0]["preset"]
    current = {**request(), "positive_prompt": "<wildcard:local>"}
    dialog = GenerationPromptTemplatesDialog(current, initial_context={"presets": [preset.to_dict()], "catalog": {"local": ["must not expand"]}})
    dialog.preset_list.setCurrentRow(0); dialog.open_preset_button.click(); dialog.setting_checks["steps"].setChecked(True)
    dialog.preview_button.click(); assert dialog.apply_button.isEnabled(), dialog.status.text()
    dialog.apply_button.click(); result = dialog.result_payload()
    assert result["request"]["positive_prompt"] == "<wildcard:local>" and result["context"]["resolved_tokens"] == []


def test_save_imported_in_draft_preserves_schema_and_source_settings(qt_test_scope, tmp_path):
    from tests.test_swarm_preset_import_ui import preset_import_rig
    rig = preset_import_rig(tmp_path)
    preset = rig.service.candidates(rig.service.read(consent=True))[0]["preset"]
    dialog = GenerationPromptTemplatesDialog(request(), initial_context={"presets": [preset.to_dict()]})
    dialog.preset_list.setCurrentRow(0); dialog.open_preset_button.click(); dialog.save_button.click()
    stored = dialog.presets[preset.preset_id]
    assert stored.schema_version == 2 and stored.settings["steps"] == 24
    assert stored.extra_fields == preset.extra_fields


def test_collection_stale_update_fails_without_discarding_editor(qt_test_scope, tmp_path):
    from core.background_jobs import BackgroundJobManager
    from core.generation_saved_work import PromptPresetCollection
    jobs = BackgroundJobManager(); collection = PromptPresetCollection(tmp_path)
    preset = PromptPreset("saved", "Saved", "first", "")
    collection.apply(collection.preview_save(preset), confirmed=True)
    loaded = collection.load("saved")
    dialog = GenerationPromptTemplatesDialog(request(), jobs=jobs, collection=collection)
    try:
        dialog._loaded_collection("saved", loaded)
        dialog.positive_prompt.setPlainText("my draft edit"); dialog.save_to_collection()
        child = dialog._child; child.action.setCurrentIndex(child.action.findData("update"))
        child.preview_button.click(); _wait_io(dialog)
        assert child.confirm_button.isEnabled()
        other = PromptPreset("saved", "Saved", "concurrent edit", "")
        collection.apply(collection.preview_save(other, action="update", item_id="saved", expected_digest=loaded["storage_digest"]), confirmed=True)
        child.confirm_button.click(); _wait_io(dialog)
        assert "changed" in child.status_label.text()
        assert dialog.positive_prompt.toPlainText() == "my draft edit"
        assert collection.load("saved")["preset"].positive_prompt == "concurrent edit"
    finally:
        dialog.reject(); jobs.shutdown()


def test_parent_close_drains_collection_worker_and_child_once(qt_test_scope, tmp_path, monkeypatch):
    from threading import Event
    from core.background_jobs import BackgroundJobManager
    from core.generation_saved_work import PromptPresetCollection
    from PySide6.QtWidgets import QApplication
    import time
    entered = Event(); release = Event(); jobs = BackgroundJobManager()
    collection = PromptPresetCollection(tmp_path)
    original = collection.preview_save
    def blocked(*args, **kwargs):
        entered.set(); release.wait(5); return original(*args, **kwargs)
    monkeypatch.setattr(collection, "preview_save", blocked)
    dialog = GenerationPromptTemplatesDialog(request(), jobs=jobs, collection=collection)
    try:
        dialog.save_to_collection(); dialog._child.preview_button.click()
        deadline = time.monotonic() + 5
        while not entered.is_set() and time.monotonic() < deadline: QApplication.instance().processEvents(); time.sleep(.005)
        assert entered.is_set()
        callbacks = []
        assert not dialog.request_parent_close(lambda: callbacks.append(True))
        assert not callbacks
        release.set(); _wait_io(dialog)
        assert callbacks == [True] and dialog._child is None and dialog.result_payload() is None
        assert not collection.directory.exists()
    finally:
        release.set(); dialog.reject(); jobs.shutdown()


def test_future_draft_preset_is_retained_without_edit_or_apply(qt_test_scope):
    future = {"schema_version": 99, "preset_id": "future", "name": "Future preset",
        "positive_prompt": "retained", "negative_prompt": "", "settings": {"steps": 9}, "future_rule": {"inert": True}}
    dialog = GenerationPromptTemplatesDialog(request(), initial_context={"presets": [future]})
    dialog.preset_list.setCurrentRow(0); dialog.open_preset_button.click()
    assert dialog.positive_prompt.isReadOnly() and dialog.preset_name.isReadOnly()
    assert not dialog.preview_button.isEnabled() and not dialog.apply_button.isEnabled()
    dialog.save_button.click()
    assert dialog.presets["future"].to_dict() == future
    dialog.new_button.click()
    assert dialog.preview_button.isEnabled() and not dialog.positive_prompt.isReadOnly()
