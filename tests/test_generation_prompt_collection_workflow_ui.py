"""Setup preset import to the shared collection and immutable Generate draft."""
from copy import deepcopy
import time

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialog

from core.background_jobs import BackgroundJobManager
from core.generation_planning import load_plan
from core.generation_prompt_templates import PromptPreset
from core.swarm_preset_source import make_swarm_preset_import_service
from qt_app.generation_dialog import GenerationDialog
from qt_app.generation_prompt_templates_dialog import GenerationPromptTemplatesDialog
from qt_app.swarm_onboarding_workflow import open_swarm_onboarding
from tests.test_swarm_onboarding import onboarding_rig


def wait(app, predicate):
    app.processEvents(); deadline = time.monotonic() + 10
    while not predicate() and time.monotonic() < deadline:
        app.processEvents(); time.sleep(.005)
    app.processEvents(); assert predicate()


@pytest.fixture
def journey(tmp_path, qt_test_scope):
    app = QApplication.instance() or QApplication([])
    service, registry, paths, transport, identity, selected = onboarding_rig(tmp_path / "source")
    transport.user_data["presets"] = [{"author": "Synthetic author", "title": "Style/Blue",
        "description": "Synthetic example", "preview_image": "", "is_starred": False,
        "param_map": {"prompt": "blue sculpture", "steps": "20"}}]
    root = tmp_path / "generation"
    importer = make_swarm_preset_import_service(root, paths=paths)
    jobs = BackgroundJobManager(); owner = QDialog()
    generation = GenerationDialog(jobs, storage_root=root, swarm_preset_service=importer)
    generation._draft_timer.stop()
    generation.plan = generation.plan.revise({"positive_prompt": "original scene", "seed": 11})
    generation._refresh_from_plan(); generation._draft_timer.stop()
    yield app, jobs, owner, service, registry, paths, transport, root, importer, generation
    generation.confirm_draft_loss = lambda **kwargs: True
    generation.reject(); owner.reject(); jobs.shutdown(); app.processEvents()


def test_setup_import_collection_choose_apply_and_reopen_keeps_exact_snapshot(journey, monkeypatch):
    app, jobs, owner, source_service, registry, paths, transport, root, importer, generation = journey
    onboarding = open_swarm_onboarding(owner, registry, jobs, settings=source_service.settings,
        manager=paths.manager, settings_path=source_service.settings_path,
        service_factory=lambda snapshot: source_service, generation_storage_root=root,
        preset_import_service=importer)
    wait(app, lambda: onboarding._task is None)
    onboarding.presets.click(); child = onboarding._external_child
    assert child.service.collection.storage_root == root and not transport.calls
    child.consent.setChecked(True); child.read_button.click(); wait(app, lambda: child._task is None)
    assert child.rows.topLevelItemCount() == 1
    child.rows.topLevelItem(0).setCheckState(0, Qt.Checked)
    child.preview_button.click(); wait(app, lambda: child._task is None)
    assert child._review is not None, child.status.text()
    child.apply_button.click(); wait(app, lambda: child._task is None)
    assert child.has_changed, child.status.text()
    child.reject(); wait(app, lambda: onboarding._external_child is None)
    assert "Open Collection" in onboarding.status.text()
    onboarding.reject()
    selected = {}
    def choose_and_apply(editor):
        assert editor.collection.storage_root == root
        editor.open_collection(); browser = editor._child
        wait(app, lambda: browser._task is None)
        assert browser.tree.topLevelItemCount() == 1
        browser.tree.setCurrentItem(browser.tree.topLevelItem(0)); browser.open_button.click()
        wait(app, lambda: editor._child is None and editor._task is None)
        selected["id"] = editor._collection_item_id
        assert editor._collection_loaded_preset.schema_version == 2
        editor.positive_mode.setCurrentIndex(editor.positive_mode.findData("replace"))
        editor.preview_button.click()
        assert editor.apply_button.isEnabled(), editor.status.text()
        editor.apply_button.click()
        return QDialog.Accepted
    monkeypatch.setattr(GenerationPromptTemplatesDialog, "exec", choose_and_apply)
    generation.edit_prompt_templates()
    assert generation.plan.request.positive_prompt == "blue sculpture"
    snapshot = deepcopy(generation.plan.target_context["prompt_templates"])
    path = root / "saved-exact-draft.json"; generation.save_to(path)
    # A later collection correction cannot rewrite the saved generation snapshot.
    loaded = importer.collection.load(selected["id"])
    corrected = PromptPreset.from_dict({**loaded["preset"].to_dict(), "name": "My renamed preset"})
    review = importer.collection.preview_save(corrected, action="update", item_id=selected["id"],
        expected_digest=loaded["storage_digest"])
    importer.collection.apply(review, confirmed=True)
    reopened = load_plan(path)
    assert reopened.target_context["prompt_templates"] == snapshot
    assert reopened.request.positive_prompt == "blue sculpture"


def test_changed_parent_draft_rejects_old_editor_result(journey, monkeypatch):
    app, jobs, owner, source_service, registry, paths, transport, root, importer, generation = journey
    def stale(editor):
        editor.positive_prompt.setPlainText("stale editor text")
        editor.positive_mode.setCurrentIndex(editor.positive_mode.findData("replace"))
        editor.preview_button.click(); assert editor.apply_button.isEnabled()
        generation.plan = generation.plan.revise({"positive_prompt": "newer parent draft"})
        editor.apply_button.click(); return QDialog.Accepted
    monkeypatch.setattr(GenerationPromptTemplatesDialog, "exec", stale)
    generation.edit_prompt_templates()
    assert generation.plan.request.positive_prompt == "newer parent draft"
    assert "changed while presets were open" in generation.status.text()
    assert not transport.calls


def test_preset_browser_receives_saved_view_preferences_without_changing_draft(journey, monkeypatch):
    app, jobs, owner, source_service, registry, paths, transport, root, importer, generation = journey
    generation.settings = source_service.settings
    before = generation.plan.to_dict()
    def browse(editor):
        assert editor.settings is generation.settings
        editor.open_collection()
        browser = editor._child
        wait(app, lambda: browser._task is None)
        assert browser.settings is generation.settings
        browser.reject()
        wait(app, lambda: editor._child is None)
        return QDialog.Rejected
    monkeypatch.setattr(GenerationPromptTemplatesDialog, "exec", browse)
    generation.edit_prompt_templates()
    assert generation.plan.to_dict() == before
    assert not transport.calls


def test_preset_child_work_participates_in_generation_shutdown(journey):
    from types import SimpleNamespace
    app, jobs, owner, source_service, registry, paths, transport, root, importer, generation = journey
    pending = {"active": True}; requested = []
    child = SimpleNamespace(has_active_background_work=lambda: pending["active"],
        request_background_shutdown=lambda: requested.append(True))
    generation._prompt_templates_dialog = child
    assert generation.has_active_background_work()
    assert not generation.request_background_shutdown() and requested == [True]
    pending["active"] = False
    generation._prompt_templates_dialog = None
    assert not generation.has_active_background_work()
    generation.resume_after_cancelled_shutdown()
