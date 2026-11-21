from __future__ import annotations

import json
import os
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QMessageBox
    # Legacy cases explicitly discard during cleanup; close-choice behavior is
    # exercised separately by the draft continuity tests.
    monkeypatch.setattr(QMessageBox, "warning", lambda *_args: QMessageBox.Discard)
    return QApplication.instance() or QApplication([])


class _Jobs:
    def __init__(self): self.cancelled = []
    def cancel(self, job_id): self.cancelled.append(job_id)


class _SharedJobs(_Jobs):
    def __init__(self): super().__init__(); self.jobs = {}; self.calls = []; self.listeners = {}
    def submit(self, name, worker, **kwargs):
        job = SimpleNamespace(id=f"job-{len(self.jobs)}", state="running", result=None, error="", name=name)
        self.jobs[job.id] = job; self.calls.append((name, kwargs)); return job
    def submit_observed(self, name, worker, listener, **kwargs):
        job = self.submit(name, worker, **kwargs); self.listeners[job.id] = listener; return job, "observer"
    def get(self, job_id): return self.jobs.get(job_id)
    def complete(self, job_id, result):
        job = self.jobs[job_id]; job.result = result; job.state = "complete"; self.listeners[job_id](job); job.result = None


def _source():
    from core.annotation import GenerationRecord, GenerationResource, GenerationStage
    return GenerationRecord(
        positive_prompt="synthetic source", negative_prompt="synthetic negative",
        model="source.safetensors", model_hash="a" * 64, width=768, height=1024,
        seed=42, sampler="Euler", resources=[GenerationResource(role="lora", name="synthetic-lora")],
        stages=[GenerationStage(kind="first_pass", label="Synthetic first pass")], raw={"opaque": {"kept": True}},
    )


def _dialog(tmp_path):
    from qt_app.generation_dialog import GenerationDialog
    return GenerationDialog(_Jobs(), storage_root=tmp_path, source_record=_source(), source_identity={"sha256": "b" * 64}, knowledge_fragments=({"id": "synthetic", "label": "Synthetic fragment", "group": "prompt_fragment", "reviewed": True, "included": True},))


def _capture_setup_retry(app, widget, stage):
    root = os.environ.get("COLLECTIGEN_SETUP_SAVE_CAPTURE_DIR")
    if not root:
        return
    import qt_visual_test as visual
    from PySide6.QtGui import QFont, QFontDatabase
    from tools.test_evidence import claim_output_directory
    from qt_app.theme import apply_theme
    if os.name == "nt":
        font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        for name in ("segoeui.ttf", "segoeuib.ttf"):
            assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
        app.setFont(QFont("Segoe UI", 10))
    apply_theme(app, "dark", False)
    visual.OUTPUT = claim_output_directory(Path(root) / stage)
    report = visual.capture(app, widget, stage, 1000, 650)
    assert not report["issues"], report["issues"]


def test_intents_and_edit_invalidate_prepared_plan(app, tmp_path):
    dialog = _dialog(tmp_path)
    dialog.show()
    assert dialog.intent.isVisible()
    assert dialog.intent.model().item(dialog.intent.findData("reproduce")).isEnabled()
    assert dialog.intent.currentData() == "reproduce"
    dialog.intent.setCurrentIndex(dialog.intent.findData("variation"))
    dialog.goal.setText("Synthetic variation")
    dialog.prepared = {"valid": True, "request": {"synthetic": True}}
    dialog.positive.setPlainText("changed only in the request")
    assert dialog.plan.intent == "variation"
    assert dialog.prepared is None
    assert dialog.source_record.positive_prompt == "synthetic source"
    assert dialog.plan.source.positive_prompt == "synthetic source"
    assert dialog.plan.request.positive_prompt == "changed only in the request"


def test_source_free_request_does_not_offer_recorded_reproduction(app, tmp_path):
    from qt_app.generation_dialog import GenerationDialog
    dialog = GenerationDialog(_Jobs(), storage_root=tmp_path)
    dialog.show()
    assert dialog.intent.isVisible()
    assert dialog.intent.currentData() == "new"
    assert not dialog.intent.model().item(dialog.intent.findData("reproduce")).isEnabled()
    assert "existing recorded generation" in dialog.intent.itemData(
        dialog.intent.findData("reproduce"), Qt.ToolTipRole
    )
    dialog.reject()


def test_resource_picker_receives_configured_settings(app, tmp_path, monkeypatch):
    import qt_app.model_selector_dialog as module
    dialog = _dialog(tmp_path)
    dialog.registry = object()
    dialog.settings = SimpleNamespace(ai_models_directory=str(tmp_path / "models"))
    received = []
    class Selector:
        def __init__(self, *args, **kwargs): received.append(kwargs)
        def exec(self): return 0
    monkeypatch.setattr(module, "ModelSelectorDialog", Selector)
    dialog.choose_registered_resource()
    assert received[0]["settings"] is dialog.settings
    dialog.reject()


def test_saved_draft_and_setup_acceptance_do_not_require_instance_enum(app, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QDialog
    from qt_app import generation_recipe_dialog, generation_saved_work_dialog

    dialog = _dialog(tmp_path)
    dialog._draft_saved_digest = dialog.plan.digest
    calls = []
    class Browser:
        selected_path = str(tmp_path / "saved.json")
        selected_digest = None
        background_work_finished = SimpleNamespace(connect=lambda _callback: None)
        def __init__(self, *_args, **_kwargs): pass
        def exec(self): return QDialog.Accepted
        def has_active_background_work(self): return False
    monkeypatch.setattr(generation_saved_work_dialog, "SavedGenerationWorkDialog", Browser)
    dialog._run = lambda name, _prepare, _done: calls.append(name)
    dialog.resume_saved_draft()
    assert calls == ["load"]

    recipe = {"name": "Synthetic setup"}
    class Preview:
        selected_plan = dialog.plan
        def __init__(self, *_args, **_kwargs): pass
        def exec(self): return QDialog.Accepted
    monkeypatch.setattr(generation_recipe_dialog, "GenerationRecipeDialog", Preview)
    dialog._run = lambda name, _prepare, done: (calls.append(name), done((recipe, [], None)))
    dialog.load_recipe()
    assert calls == ["load", "load-recipe"]
    dialog.reject()


def test_setup_review_refuses_changed_selected_digest(app, tmp_path, monkeypatch):
    from core.generation_recipes import make_manual_recipe, recipe_storage_digest, save_recipe

    dialog = _dialog(tmp_path)
    original = dialog.plan.digest
    dialog._draft_saved_digest = original
    reviewed = make_manual_recipe("Saved settings", [], settings={"steps": 24})
    changed = {**reviewed, "settings": {"steps": 31}}
    path = tmp_path / "setup.json"
    save_recipe(path, changed)
    refused = []

    def run(_name, prepare, _done, failed):
        with pytest.raises(ValueError, match="selected setup changed") as error:
            prepare()
        failed(str(error.value))

    monkeypatch.setattr(dialog, "_run", run)
    dialog.load_recipe(selected_path=path, selected_digest=recipe_storage_digest(reviewed),
                       on_unapplied=lambda error, saved: refused.append((error, saved)))

    assert refused == [("The selected setup changed. Reopen the list and review it again.", False)]
    assert dialog.plan.digest == original
    dialog.reject()


def test_save_reusable_setup_acceptance_does_not_require_instance_enum(app, tmp_path, monkeypatch):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QDialogButtonBox, QLineEdit
    import core.generation_recipes as recipes
    dialog = _dialog(tmp_path)
    monkeypatch.setattr(recipes, "make_recipe", lambda *_args, **_kwargs: {"name": "My setup"})
    calls = []
    dialog._run = lambda name, _prepare, done, _failed=None: (calls.append(name), done(tmp_path / "saved.json"))
    def approve():
        options = next(widget for widget in QApplication.topLevelWidgets()
                       if widget.isVisible() and widget.windowTitle() == "Save Reusable Generation Setup")
        options.findChild(QLineEdit).setText("My setup")
        options.findChild(QDialogButtonBox).button(QDialogButtonBox.Save).click()
    QTimer.singleShot(0, approve)
    dialog.save_recipe()
    assert calls == ["save-recipe"]
    dialog._draft_saved_digest = dialog.plan.digest
    dialog.reject()


def test_save_reusable_setup_can_keep_only_deliberate_parts(app, tmp_path, monkeypatch):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QCheckBox, QDialogButtonBox, QLineEdit, QPushButton
    import core.generation_recipes as recipes
    dialog = _dialog(tmp_path)
    captured = []
    monkeypatch.setattr(recipes, "make_recipe", lambda *_args, **kwargs:
                        (captured.append(kwargs), {"name": "Selective setup"})[1])
    dialog._run = lambda name, _prepare, done, _failed=None: (captured.append(name), done(tmp_path / "saved.json"))
    def approve():
        options = next(widget for widget in QApplication.topLevelWidgets()
                       if widget.isVisible() and widget.windowTitle() == "Save Reusable Generation Setup")
        options.findChild(QLineEdit).setText("Selective setup")
        next(button for button in options.findChildren(QPushButton)
             if button.text() == "Customize Saved Parts…").click()
        choices = {choice.text(): choice for choice in options.findChildren(QCheckBox)}
        choices["Include my positive and negative prompts as optional templates"].click()
        choices["Model and LoRA choices"].click()
        choices["Finishing preferences"].click()
        options.findChild(QDialogButtonBox).button(QDialogButtonBox.Save).click()
    QTimer.singleShot(0, approve)
    dialog.save_recipe()
    assert captured == [{"include_prompts": True, "include_model": False,
                         "include_sampling": True, "include_finishing": False}, "save-recipe"]
    dialog._draft_saved_digest = dialog.plan.digest
    dialog.reject()


def test_manual_setup_failure_keeps_named_review_and_retry_saves_once(app, tmp_path):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QDialogButtonBox, QLabel, QLineEdit
    from core.generation_recipes import load_recipe
    from core.generation_planning import GenerationPlan

    dialog = _dialog(tmp_path)
    dialog.plan = GenerationPlan.create(None).revise({"positive_prompt": "synthetic setup"})
    dialog._refresh_from_plan()
    assert dialog._ordinary_input_issue()[0] == ""
    attempts = []
    errors = []
    def run(_key, prepare, done, failed=None):
        attempts.append(prepare)
        if len(attempts) == 1:
            failed("synthetic storage failure")
        else:
            done(prepare())
        return True
    dialog._run = run
    def drive():
        options = next(widget for widget in QApplication.topLevelWidgets()
                       if widget.isVisible() and widget.windowTitle() == "Save Reusable Generation Setup")
        try:
            name = options.findChild(QLineEdit)
            name.setText("Keep my choices")
            save = options.findChild(QDialogButtonBox).button(QDialogButtonBox.Save)
            save.click()
            assert options.isVisible() and options.isEnabled()
            assert name.text() == "Keep my choices"
            assert "synthetic storage failure" in options.findChild(QLabel, "warningLabel").text()
            assert not list((tmp_path / "recipes").glob("*.json"))
            _capture_setup_retry(app, options, "manual_failure_retry")
            save.click()
        except Exception as exc:
            errors.append(repr(exc))
            options.save_in_progress = False
            options.reject()
    QTimer.singleShot(0, drive)
    dialog.save_recipe()
    assert not errors, errors
    assert len(attempts) == 2
    paths = list((tmp_path / "recipes").glob("*.json"))
    assert len(paths) == 1 and load_recipe(paths[0])["name"] == "Keep my choices"
    dialog._draft_saved_digest = dialog.plan.digest
    dialog.reject()


def test_manual_setup_pending_save_blocks_duplicate_and_close(app, tmp_path):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QDialogButtonBox, QLineEdit
    from core.generation_planning import GenerationPlan

    dialog = _dialog(tmp_path)
    dialog.plan = GenerationPlan.create(None)
    dialog._refresh_from_plan()
    pending = []
    dialog._run = lambda _key, _prepare, done, failed=None: (pending.append((done, failed)), True)[1]
    def drive():
        options = next(widget for widget in QApplication.topLevelWidgets()
                       if widget.isVisible() and widget.windowTitle() == "Save Reusable Generation Setup")
        options.findChild(QLineEdit).setText("Pending setup")
        buttons = options.findChild(QDialogButtonBox)
        buttons.button(QDialogButtonBox.Save).click()
        assert len(pending) == 1 and options.isVisible() and not options.isEnabled()
        options.reject()
        options.close()
        buttons.button(QDialogButtonBox.Save).click()
        assert len(pending) == 1 and options.isVisible()
        pending[0][1]("synthetic save did not complete")
        assert options.isEnabled() and options.isVisible()
        buttons.button(QDialogButtonBox.Cancel).click()
    QTimer.singleShot(0, drive)
    dialog.save_recipe()
    assert not list((tmp_path / "recipes").glob("*.json"))
    dialog._draft_saved_digest = dialog.plan.digest
    dialog.reject()


def test_manual_setup_retry_after_lost_completion_does_not_duplicate(app, tmp_path):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QDialogButtonBox, QLineEdit
    from core.generation_planning import GenerationPlan

    dialog = _dialog(tmp_path)
    dialog.plan = GenerationPlan.create(None)
    dialog._refresh_from_plan()
    attempts = []
    def run(_key, prepare, done, failed=None):
        attempts.append(prepare())
        if len(attempts) == 1:
            failed("synthetic lost completion")
        else:
            done(attempts[-1])
        return True
    dialog._run = run
    def drive():
        options = next(widget for widget in QApplication.topLevelWidgets()
                       if widget.isVisible() and widget.windowTitle() == "Save Reusable Generation Setup")
        options.findChild(QLineEdit).setText("One published setup")
        save = options.findChild(QDialogButtonBox).button(QDialogButtonBox.Save)
        save.click()
        assert options.isVisible() and len(list((tmp_path / "recipes").glob("*.json"))) == 1
        save.click()
    QTimer.singleShot(0, drive)
    dialog.save_recipe()
    assert len(attempts) == 2 and attempts[0] == attempts[1]
    assert len(list((tmp_path / "recipes").glob("*.json"))) == 1
    dialog._draft_saved_digest = dialog.plan.digest
    dialog.reject()


def test_image_setup_failure_keeps_reviewed_text_and_retry_saves_once(app, tmp_path):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
    from core.generation_recipes import load_recipe
    from qt_app.generation_image_setup_dialog import ImageGenerationSetupDialog

    dialog = _dialog(tmp_path)
    dialog.source_records = ()
    attempts = []
    errors = []
    def run(_key, prepare, done, failed=None):
        attempts.append(prepare)
        if len(attempts) == 1:
            failed("synthetic storage failure")
        else:
            done(prepare())
        return True
    dialog._run = run
    def drive():
        options = next(widget for widget in QApplication.topLevelWidgets()
                       if isinstance(widget, ImageGenerationSetupDialog) and widget.isVisible())
        try:
            options.name.setText("Chosen image trait")
            options.text_tree.topLevelItem(0).setCheckState(0, Qt.Checked)
            options.review_button.click()
            assert options.recipe["prompts"]["positive_prompt"] == "Synthetic fragment"
            options.save_button.click()
            assert options.isVisible() and options.isEnabled()
            assert options.name.text() == "Chosen image trait"
            assert options.text_tree.topLevelItem(0).checkState(0) == Qt.Checked
            assert "synthetic storage failure" in options.review_status.text()
            assert not list((tmp_path / "recipes").glob("*.json"))
            _capture_setup_retry(app, options, "image_failure_retry")
            options.save_button.click()
        except Exception as exc:
            errors.append(repr(exc))
            options.save_in_progress = False
            options.reject()
    QTimer.singleShot(0, drive)
    dialog.start_setup_from_image()
    deadline = time.monotonic() + 5
    while dialog._image_setup_dialog is not None and time.monotonic() < deadline:
        QTest.qWait(10)
    assert dialog._image_setup_dialog is None
    assert not errors, errors
    assert len(attempts) == 2
    paths = list((tmp_path / "recipes").glob("*.json"))
    assert len(paths) == 1
    assert load_recipe(paths[0])["prompts"]["positive_prompt"] == "Synthetic fragment"
    dialog._draft_saved_digest = dialog.plan.digest
    dialog.reject()


def test_image_setup_changed_selection_refuses_stale_publication(app, tmp_path):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
    from qt_app.generation_image_setup_dialog import ImageGenerationSetupDialog

    dialog = _dialog(tmp_path)
    dialog.source_records = ()
    dialog.source_current_provider = lambda: {"sha256": "c" * 64}
    dialog._run = lambda *_args, **_kwargs: (_ for _ in ()).throw(
        AssertionError("A changed image must not dispatch a setup save"))
    def drive():
        options = next(widget for widget in QApplication.topLevelWidgets()
                       if isinstance(widget, ImageGenerationSetupDialog) and widget.isVisible())
        options.name.setText("Old selection")
        options.text_tree.topLevelItem(0).setCheckState(0, Qt.Checked)
        options.review_button.click()
        options.save_button.click()
        assert options.isVisible() and not options.save_button.isEnabled()
        assert "selected image changed" in options.review_status.text()
        assert options.name.text() == "Old selection"
        options.reject()
    QTimer.singleShot(0, drive)
    dialog.start_setup_from_image()
    deadline = time.monotonic() + 5
    while dialog._image_setup_dialog is not None and time.monotonic() < deadline:
        QTest.qWait(10)
    assert dialog._image_setup_dialog is None
    assert not list((tmp_path / "recipes").glob("*.json"))
    dialog._draft_saved_digest = dialog.plan.digest
    dialog.reject()


@pytest.mark.parametrize("button,role", [("choose_resource_button", "checkpoint"),
    ("add_lora_button", "lora"), ("choose_vae_button", "vae"), ("choose_other_resource_button", "unet")])
def test_model_actions_open_typed_picker_and_cancel_preserves_request(app, tmp_path, monkeypatch, button, role):
    import qt_app.model_selector_dialog as module
    dialog = _dialog(tmp_path)
    dialog.registry = object()
    dialog._update_actions()
    before = dialog.plan.to_dict()
    calls = []
    class Selector:
        def __init__(self, *args, **kwargs): calls.append(kwargs["role"])
        def exec(self): return 0
    monkeypatch.setattr(module, "ModelSelectorDialog", Selector)
    getattr(dialog, button).click()
    assert calls == [role]
    assert dialog.plan.to_dict() == before
    dialog._pending["synthetic"] = (None, 0, None)
    dialog._update_actions()
    assert not getattr(dialog, button).isEnabled()
    dialog._pending.clear()
    dialog.reject()


def test_model_additions_are_disclosed_and_generic_role_is_expert_only(app, tmp_path):
    dialog = _dialog(tmp_path)
    dialog.show(); app.processEvents()
    assert dialog.choose_resource_button.isVisible() and dialog.optional_model_toggle.isVisible()
    assert not dialog.add_lora_button.isVisible()
    before = dialog.plan.to_dict()
    dialog.optional_model_toggle.setChecked(True)
    assert dialog.add_lora_button.isVisible()
    assert dialog.choose_vae_button.isVisible()
    assert not dialog.other_components.isVisible() and not dialog.model.isVisible()
    dialog.optional_model_toggle.setChecked(False)
    assert not dialog.add_lora_button.isVisible()
    dialog.expert_settings.setChecked(True)
    assert dialog.other_components.isVisible() and dialog.model.isVisible()
    assert dialog.plan.to_dict() == before
    dialog.optional_model_toggle.setChecked(True)
    dialog.review_models_button.click()
    assert dialog.tabs.currentIndex() == 1
    dialog.reject()


def test_next_step_reveals_manual_model_entry_without_registry(app, tmp_path):
    from qt_app.generation_dialog import GenerationDialog
    dialog = GenerationDialog(_Jobs(), storage_root=tmp_path)
    dialog.show(); dialog.seed.setText("0"); app.processEvents()
    dialog._show_next_step(); app.processEvents()
    assert app.focusWidget() is dialog.positive and not dialog.expert_settings.isChecked()
    dialog.positive.setPlainText("A synthetic image")
    dialog._show_next_step(); app.processEvents()
    assert dialog.expert_settings.isChecked() and dialog.model.isVisible()
    assert dialog.plan.request.seed == 0
    assert dialog.tabs.currentIndex() == 0
    dialog.reject()


def test_vae_choice_replaces_only_vae_and_summary_survives_plan_reload(app, tmp_path):
    from core.annotation import GenerationResource
    from core.generation_planning import load_plan, save_plan
    dialog = _dialog(tmp_path)
    source = dialog.plan.source.to_dict()
    for index, (role, name) in enumerate((("checkpoint", "Main"), ("lora", "Light"),
            ("lora", "Ink"), ("vae", "Old VAE"), ("vae", "New VAE"))):
        digest = str(index + 1) * 64
        dialog._apply_selected_resource(GenerationResource(id="sha256:" + digest,
            role=role, name=name, hashes={"sha256": digest}), "synthetic.safetensors")
    assert [item.name for item in dialog.plan.request.resources if item.role == "vae"] == ["New VAE"]
    assert {item.name for item in dialog.plan.request.resources if item.role == "lora"} >= {"Light", "Ink"}
    assert dialog.main_model_choice.text() == "Main"
    assert "VAE: New VAE" in dialog.additions_summary.text()
    assert dialog.plan.source.to_dict() == source
    path = tmp_path / "typed-model-plan.json"
    save_plan(path, dialog.plan)
    dialog.plan = load_plan(path); dialog._refresh_from_plan()
    assert dialog.main_model_choice.text() == "Main"
    assert "VAE: New VAE" in dialog.additions_summary.text()
    dialog.reject()


def test_advanced_view_retains_stages_resources_and_exact_source(app, tmp_path):
    dialog = _dialog(tmp_path)
    encoded = dialog.advanced_json.toPlainText()
    assert "synthetic-lora" in encoded
    assert "Synthetic first pass" in encoded
    assert '"kept": true' in encoded
    assert dialog.fragment_tree.topLevelItemCount() == 1


def test_advanced_json_revises_request_without_recalculating_digest_and_refuses_raw_source(app, tmp_path):
    dialog = _dialog(tmp_path)
    edited = json.loads(dialog.advanced_json.toPlainText())
    edited["request"]["seed"] = 987
    edited["request"]["stages"][0]["label"] = "Synthetic revised stage"
    # The displayed digest and request fingerprint intentionally remain stale.
    dialog.advanced_json.setPlainText(json.dumps(edited))
    dialog.apply_advanced_json()
    assert dialog.plan.request.seed == 987, dialog.status.text()
    assert dialog.plan.request.stages[0].label == "Synthetic revised stage"
    assert any(change["path"] == "request.seed" for change in dialog.plan.diff())
    assert dialog.plan.source.raw == {"opaque": {"kept": True}}
    tampered = dialog.plan.to_dict(); tampered["source_record"]["positive_prompt"] = "not permitted"
    dialog.advanced_json.setPlainText(json.dumps(tampered))
    dialog.apply_advanced_json()
    assert "immutable source" in dialog.status.text().casefold()


def test_pending_advanced_json_survives_form_and_fragment_edits_until_deliberate_choice(
    app, tmp_path, monkeypatch,
):
    from PySide6.QtWidgets import QMessageBox
    dialog = _dialog(tmp_path)
    dialog.show()
    dialog.tabs.setCurrentIndex(next(index for index in range(dialog.tabs.count())
        if dialog.tabs.tabText(index) == "Advanced"))
    dialog.advanced_tasks.setCurrentIndex(1)
    edited = json.loads(dialog.advanced_json.toPlainText())
    edited["request"]["seed"] = 987
    pending = json.dumps(edited, indent=2)
    dialog.advanced_json.setPlainText(pending)
    assert dialog._advanced_json_pending()
    assert dialog.discard_advanced_button.isVisible()

    dialog.positive.setPlainText("A newer prompt")
    assert dialog.plan.request.positive_prompt == "A newer prompt"
    assert dialog.advanced_json.toPlainText() == pending
    assert "changed after editing began" in dialog.advanced_pending_note.text()
    assert dialog.apply_advanced_button.text() == "Review Replacement…"
    dialog.advanced_tasks.setCurrentIndex(0)
    node = dialog.fragment_tree.topLevelItem(0)
    node.setCheckState(0, Qt.Unchecked)
    dialog.advanced_tasks.setCurrentIndex(1)
    assert dialog.advanced_json.toPlainText() == pending
    assert not dialog._draft_inputs_valid()

    choices = iter((QMessageBox.Cancel, QMessageBox.Yes))
    monkeypatch.setattr(QMessageBox, "warning", lambda *_args: next(choices))
    dialog.apply_advanced_json()
    assert dialog.plan.request.positive_prompt == "A newer prompt"
    assert dialog.advanced_json.toPlainText() == pending
    dialog.apply_advanced_json()
    assert dialog.plan.request.seed == 987
    assert dialog.plan.request.positive_prompt == edited["request"]["positive_prompt"]
    assert not dialog._advanced_json_pending()
    assert not dialog.discard_advanced_button.isVisible()
    dialog.close()


def test_invalid_pending_advanced_json_keeps_text_until_explicit_discard(app, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    dialog = _dialog(tmp_path)
    dialog.show()
    dialog.advanced_json.setPlainText("{ unfinished")
    dialog.goal.setText("Newer planning note")
    dialog._refresh_from_plan()
    assert dialog.advanced_json.toPlainText() == "{ unfinished"
    dialog.apply_advanced_json()
    assert "not applied" in dialog.status.text()
    assert dialog.advanced_json.toPlainText() == "{ unfinished"
    monkeypatch.setattr(QMessageBox, "warning", lambda *_args: QMessageBox.Cancel)
    dialog.discard_advanced_json()
    assert dialog.advanced_json.toPlainText() == "{ unfinished"
    monkeypatch.setattr(QMessageBox, "warning", lambda *_args: QMessageBox.Discard)
    dialog.discard_advanced_json()
    assert not dialog._advanced_json_pending()
    assert json.loads(dialog.advanced_json.toPlainText())["goal"] == "Newer planning note"
    dialog.close()


def test_save_load_and_export_are_pure_plan_actions(app, tmp_path):
    dialog = _dialog(tmp_path)
    dialog.goal.setText("Synthetic goal")
    path = tmp_path / "plan.json"
    dialog.save_to(path)
    assert path.exists()
    exported = json.loads(dialog.export_bytes().decode("utf-8"))
    assert exported["goal"] == "Synthetic goal"
    loaded = _dialog(tmp_path).load_from(path)
    assert loaded.goal == "Synthetic goal"
    assert loaded.source.raw == {"opaque": {"kept": True}}


def test_full_workspace_export_keeps_default_picker_options(app, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog

    dialog = _dialog(tmp_path)
    selected_options = []

    def cancel_picker(*args, options):
        selected_options.append(options)
        return "", ""

    monkeypatch.setattr(QFileDialog, "getSaveFileName", cancel_picker)
    dialog.more_draft_actions_button.click()
    dialog.export_button.click()
    assert selected_options == [QFileDialog.Option(0)]
    assert not dialog.has_active_background_work()
    dialog.close()


def test_planning_workspace_load_keeps_a_resumable_local_copy(app, tmp_path, monkeypatch):
    from core.background_jobs import BackgroundJobManager
    from core.generation_planning import GenerationPlan, load_plan, save_plan
    from qt_app.generation_dialog import GenerationDialog

    external = tmp_path / "transfer" / "portable.json"
    plan = GenerationPlan.create(None).revise({"positive_prompt": "Synthetic imported request"})
    save_plan(external, plan)
    original = external.read_bytes()
    workspace = tmp_path / "workspace"
    jobs = BackgroundJobManager()
    dialog = GenerationDialog(jobs, storage_root=workspace, runtime_allowed=False)
    choices = iter(("", str(external)))

    def choose_plan(*args):
        assert dialog.has_active_background_work()
        assert not dialog.close() and dialog.isVisible()
        return next(choices), ""

    monkeypatch.setattr("qt_app.generation_dialog.QFileDialog.getOpenFileName", choose_plan)

    try:
        dialog.show()
        dialog.more_draft_actions_button.click()
        assert dialog.load_button.isVisible()
        dialog.load_button.click()
        assert not dialog.has_active_background_work()
        assert not list((workspace / "drafts").glob("*.json"))
        dialog.load_button.click()
        deadline = time.monotonic() + 5
        while dialog.has_active_background_work() and time.monotonic() < deadline:
            app.processEvents()
            QTest.qWait(5)
        assert not dialog.has_active_background_work()
        assert dialog.plan.digest == plan.digest
        assert "Imported a local draft" in dialog.status.text()
        assert dialog.close()
        local_copy, = (workspace / "drafts").glob("*.json")
        assert load_plan(local_copy).digest == plan.digest
        assert external.read_bytes() == original
    finally:
        jobs.shutdown()
        dialog.close()


def test_planning_workspace_export_is_portable_and_create_only(app, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    from core.background_jobs import BackgroundJobManager
    from core.generation_planning import load_plan
    from qt_app.generation_dialog import GenerationDialog

    jobs = BackgroundJobManager()
    dialog = GenerationDialog(jobs, storage_root=tmp_path, runtime_allowed=False)
    dialog.show()
    dialog.more_draft_actions_button.click()
    assert dialog.export_button.isVisible()
    transfer = tmp_path / "transfer"
    transfer.mkdir()
    target = transfer / "request.json"
    def choose_target(*args, options):
        assert options == QFileDialog.DontConfirmOverwrite
        assert dialog.has_active_background_work()
        assert not dialog.close()
        assert dialog.isVisible()
        dialog._draft_timer.timeout.emit()
        assert not dialog._pending
        assert not dialog._draft_path.exists()
        return str(target), ""

    monkeypatch.setattr(QFileDialog, "getSaveFileName", choose_target)
    tokens = dialog._save_tokens.copy()

    def export():
        dialog.export_button.click()
        deadline = time.monotonic() + 5
        while dialog.has_active_background_work() and time.monotonic() < deadline:
            app.processEvents()
            QTest.qWait(5)
        assert not dialog.has_active_background_work()

    try:
        dialog.goal.setText("Unsaved export draft")
        export()
        assert "Portable request exported and verified" in dialog.status.text()
        assert list(transfer.iterdir()) == [target]
        assert load_plan(target).digest == dialog.plan.digest
        original = target.read_bytes()

        export()
        assert "already exists" in dialog.status.text()
        assert target.read_bytes() == original
        assert dialog._save_tokens == tokens
        dialog.close()
        deadline = time.monotonic() + 5
        while dialog.isVisible() and time.monotonic() < deadline:
            app.processEvents()
            QTest.qWait(5)
        assert not dialog.isVisible()
        assert load_plan(dialog._draft_path).goal == "Unsaved export draft"
    finally:
        jobs.shutdown()
        dialog.close()


def test_setup_handoff_saves_exact_plan_before_signalling_and_invalidates_execution(app, tmp_path, monkeypatch):
    from core.generation_planning import load_plan
    dialog = _dialog(tmp_path)
    dialog.setup_available = True; dialog._update_actions()
    dialog.adapter = object(); dialog.binding = {"name": "old"}; dialog.prepared = {"valid": True}
    dialog.safety_ack.setChecked(True)
    before = dialog.plan.to_dict()
    saved = tmp_path / "setup-plan.json"
    monkeypatch.setattr("qt_app.generation_dialog.QFileDialog.getSaveFileName", lambda *a: (str(saved), ""))
    calls = []
    def run(key, operation, done):
        assert key == "save-for-setup"
        done(operation())
    monkeypatch.setattr(dialog, "_run", run)
    dialog.setup_requested.connect(lambda: calls.append(load_plan(saved).to_dict()))
    dialog._choose_setup()
    assert calls == [before]
    assert dialog.plan.to_dict() == before
    assert dialog.adapter is None and dialog.binding is None and dialog.prepared is None
    assert dialog.safety_ack.isChecked()
    assert not dialog.submit_button.isEnabled()
    dialog.close()


def test_setup_cancel_and_pending_advanced_edits_never_leave_plan(app, tmp_path, monkeypatch):
    dialog = _dialog(tmp_path)
    dialog.setup_available = True; dialog._update_actions()
    handoffs = []
    dialog.setup_requested.connect(lambda: handoffs.append(True))
    monkeypatch.setattr("qt_app.generation_dialog.QFileDialog.getSaveFileName", lambda *a: ("", ""))
    monkeypatch.setattr(dialog, "_run", lambda *a: pytest.fail("Must not save"))
    dialog._choose_setup()
    before = dialog.plan.to_dict()
    pending = dict(before, goal="unapplied advanced draft")
    dialog.advanced_json.setPlainText(json.dumps(pending))
    dialog._choose_setup()
    assert "pending Advanced changes" in dialog.status.text()
    assert handoffs == [] and dialog.plan.to_dict() == before
    dialog.close()


def test_setup_save_failure_and_active_work_refuse_handoff(app, tmp_path, monkeypatch):
    dialog = _dialog(tmp_path)
    dialog.setup_available = True; dialog._update_actions()
    handoffs = []
    dialog.setup_requested.connect(lambda: handoffs.append(True))
    jobs = _SharedJobs(); dialog.jobs = jobs
    monkeypatch.setattr("qt_app.generation_dialog.QFileDialog.getSaveFileName", lambda *a: (str(tmp_path / "plan.json"), ""))
    dialog._choose_setup()
    key = "save-for-setup"
    task, generation, _done = dialog._pending[key]
    dialog._deliver_io_failure((key, task, generation, "Synthetic disk full"))
    assert not handoffs and "disk full" in dialog.status.text()
    assert dialog.setup_button.isEnabled()
    dialog._submitted_progress = SimpleNamespace(state="running")
    dialog._update_actions()
    assert not dialog.setup_button.isEnabled()
    dialog._choose_setup()
    assert len(jobs.calls) == 1 and not handoffs
    dialog.close()


def test_setup_return_retains_source_guard_and_requires_all_execution_checks(app, tmp_path):
    dialog = _dialog(tmp_path)
    guard = lambda: {"sha256": "changed"}
    dialog.source_current_provider = guard
    dialog.local_model_name.setText("chosen model")
    dialog.adapter = object(); dialog.binding = {"name": "old"}; dialog.prepared = {"valid": True}
    dialog.safety_ack.setChecked(True)
    before = dialog.plan.to_dict()
    dialog.resume_from_setup("http://127.0.0.1:7901")
    assert dialog.plan.to_dict() == before
    assert dialog.source_current_provider is guard
    assert dialog.endpoint.text() == "http://127.0.0.1:7901"
    assert dialog.local_model_name.text() == "chosen model"
    assert dialog.adapter is None and dialog.binding is None and dialog.prepared is None
    assert dialog.safety_ack.isChecked()
    assert dialog.check_button.isEnabled()
    assert not dialog.bind_button.isEnabled() and not dialog.prepare_button.isEnabled()
    assert not dialog.submit_button.isEnabled() and not dialog._pending
    assert dialog.tabs.tabText(dialog.tabs.currentIndex()) == "Readiness"
    dialog.close()


def test_setup_edit_during_save_keeps_new_draft_open(app, tmp_path, monkeypatch):
    dialog = _dialog(tmp_path)
    dialog.setup_available = True; dialog._update_actions()
    saved_path = tmp_path / "plan.json"
    monkeypatch.setattr("qt_app.generation_dialog.QFileDialog.getSaveFileName", lambda *a: (str(saved_path), ""))
    pending = []
    monkeypatch.setattr(dialog, "_run", lambda key, operation, done: pending.append((operation, done)))
    handoffs = []
    dialog.setup_requested.connect(lambda: handoffs.append(True))
    dialog._choose_setup()
    dialog.positive.setPlainText("newer draft while saving")
    operation, done = pending[0]
    done(operation())
    assert not handoffs
    assert dialog.plan.request.positive_prompt == "newer draft while saving"
    assert "changed while saving" in dialog.status.text()
    from core.generation_planning import load_plan
    assert load_plan(saved_path).request.positive_prompt == "synthetic source"
    dialog.close()


def test_save_tracks_loaded_bytes_and_refuses_external_replacement(app, tmp_path):
    from core.generation_planning import GenerationPlanStaleError, save_plan
    dialog = _dialog(tmp_path); path = tmp_path / "plan.json"
    token = dialog.save_to(path)
    replacement = dialog.plan.revise({"goal": "external"}, source="synthetic")
    save_plan(path, replacement, expected_digest=token)
    with pytest.raises(GenerationPlanStaleError):
        dialog.save_to(path)


def test_submission_requires_preparation_and_explicit_safety_ack(app, tmp_path):
    dialog = _dialog(tmp_path)
    dialog.show()
    assert not dialog.submit_button.isEnabled()
    dialog.safety_ack.setChecked(True)
    dialog.prepared = {"valid": True, "request": {"synthetic": True}}
    dialog._update_actions()
    assert dialog.submit_button.isEnabled() and dialog.submit_button.isVisible()
    assert not dialog.next_step_button.isVisible()
    dialog.negative.setPlainText("revised")
    assert not dialog.submit_button.isEnabled()


def test_expert_disclosure_and_next_step_preserve_the_exact_plan(app, tmp_path):
    dialog = _dialog(tmp_path)
    dialog.steps.setValue(31)
    before = dialog.plan.to_dict()
    dialog.expert_settings.setChecked(True)
    assert not dialog.sampling_group.isHidden()
    dialog.expert_settings.setChecked(False)
    assert dialog.sampling_group.isHidden()
    assert dialog.plan.to_dict() == before
    assert "source.safetensors" in dialog.workflow_context.labels["model"].text()
    assert "Image references: 1" in dialog.workflow_context.labels["using"].text()
    dialog.next_step_button.click()
    assert dialog.tabs.tabText(dialog.tabs.currentIndex()) == "Readiness"
    assert dialog.plan.to_dict() == before
    assert dialog.adapter is None and dialog.prepared is None
    assert dialog._pending == {}
    assert "unreviewed" in dialog.workflow_context.labels["result"].text()


def test_workflow_summary_follows_preflight_review_and_invalidation(app, tmp_path):
    dialog = _dialog(tmp_path)
    dialog.adapter = object()
    dialog.binding = {"name": "synthetic"}
    dialog.prepared = {"valid": True}
    dialog._update_actions()
    assert "review is still required" in dialog.workflow_context.labels["readiness"].text()
    dialog.next_step_button.click()
    assert dialog.tabs.currentIndex() == 1
    dialog.safety_ack.setChecked(True)
    assert "needs a readiness check" in dialog.workflow_context.labels["readiness"].text()
    dialog.prepared = {"valid": True}
    dialog._update_actions()
    assert "Ready for deliberate" in dialog.workflow_context.labels["readiness"].text()
    dialog.positive.setPlainText("Revised request")
    assert "needs a readiness check" in dialog.workflow_context.labels["readiness"].text()
    assert not dialog.submit_button.isEnabled()


def test_summary_distinguishes_submission_cancellation_and_terminal_outcome(app, tmp_path):
    dialog = _dialog(tmp_path)
    dialog.goal.setText("Named image request")
    dialog.tabs.setCurrentIndex(dialog._results_tab_index)
    dialog._pending["submit"] = (None, 0, None)
    dialog._update_actions()
    assert "Submitting" in dialog.workflow_context.labels["readiness"].text()
    assert dialog.workflow_context.labels["using"].text().splitlines()[0] == "Named image request"
    assert "Image references: 1" in dialog.workflow_context.labels["using"].text()
    assert dialog.workflow_context.labels["result"].text() == "The current image result is pending."
    dialog._pending.clear()
    progress = SimpleNamespace(state="running", id="synthetic-job")
    dialog._submitted_progress = progress
    dialog._submitted_job_id = progress.id
    dialog._update_actions()
    assert "in progress" in dialog.workflow_context.labels["readiness"].text()
    dialog.cancel_submission()
    assert dialog.jobs.cancelled == [progress.id]
    assert "Cancellation requested" in dialog.workflow_context.labels["readiness"].text()
    assert "cancel" not in dialog.workflow_context.labels["next_step"].text().lower()
    progress.state = "cancelled"
    dialog._poll_submission()
    assert "Generation ended: cancelled" in dialog.workflow_context.labels["readiness"].text()


def test_close_and_escape_hide_active_generation_and_keep_later_receipt(app, tmp_path, monkeypatch):
    from test_generation_saved_work_ui import ImmediateTask
    monkeypatch.setattr("qt_app.generation_dialog.CoordinatedCallTask", ImmediateTask)
    dialog = _dialog(tmp_path)
    closed = []
    dialog.workspace_closed.connect(lambda: closed.append(True))
    dialog.positive.setPlainText('Synthetic retained prompt')
    before = dialog.plan.to_dict()
    progress = SimpleNamespace(state='running', id='synthetic-job', message='', current=0, total=0)
    dialog._submitted_progress = progress
    dialog._submitted_job_id = progress.id
    dialog.show(); app.processEvents()
    dialog.close(); app.processEvents()
    assert not dialog.isVisible() and not dialog._closed and not closed
    assert dialog.plan.to_dict() == before and dialog._submitted_progress is progress
    dialog.show(); app.processEvents()
    QTest.keyClick(dialog, Qt.Key_Escape); app.processEvents()
    assert not dialog.isVisible() and not dialog._closed and not closed
    dialog._receive_submission_completion({'receipt': {'job_id': 'synthetic-job', 'state': 'verified', 'outputs': [{'path': 'synthetic.png'}]}})
    progress.state = 'complete'
    dialog._poll_submission()
    assert dialog.receipt['state'] == 'verified' and dialog.ingest_button.isEnabled()
    dialog.show(); app.processEvents()
    assert dialog.plan.to_dict() == before and dialog.receipt['job_id'] == 'synthetic-job'
    dialog.close(); app.processEvents()
    assert dialog._closed and closed == [True]


def test_close_during_submission_keeps_task_and_completion_callback(app, tmp_path, monkeypatch):
    from test_generation_saved_work_ui import ImmediateTask
    monkeypatch.setattr("qt_app.generation_dialog.CoordinatedCallTask", ImmediateTask)
    dialog = _dialog(tmp_path)
    cancelled = []
    task = SimpleNamespace(cancel=lambda: cancelled.append(True))
    completed = []
    dialog._pending['submit'] = (task, dialog._generation, completed.append)
    dialog.show(); app.processEvents()
    dialog.close(); app.processEvents()
    assert not dialog.isVisible() and not dialog._closed and not cancelled
    assert 'submit' in dialog._pending
    dialog._deliver_io_completion(('submit', task, dialog._generation, completed.append, 'submitted'))
    assert completed == ['submitted'] and not dialog._pending
    dialog.show(); dialog.close(); app.processEvents()
    assert dialog._closed and not cancelled


def test_receipt_arriving_before_submission_callback_stays_visible(app, tmp_path, monkeypatch):
    dialog = _dialog(tmp_path)
    dialog.safety_ack.setChecked(True)
    dialog.prepared = {'valid': True, 'request': {}}
    callbacks = []
    monkeypatch.setattr(dialog, '_run', lambda key, _call, done: callbacks.append((key, done)))
    dialog.submit_reviewed()
    assert callbacks[0][0] == 'submit'
    dialog._receive_submission_completion({'receipt': {'job_id': 'synthetic-job', 'state': 'verified', 'outputs': [{'path': 'synthetic.png'}]}})
    callbacks[0][1](SimpleNamespace(id='synthetic-job', state='complete', message='Synthetic done', current=1, total=1))
    assert dialog.receipt['state'] == 'verified'
    assert 'Verified results' in dialog.result_notice.text()
    assert not dialog._progress_timer.isActive()
    dialog.close()


@pytest.mark.parametrize('unavailable', [False, True])
def test_fresh_history_has_honest_empty_or_unavailable_state(app, tmp_path, monkeypatch, unavailable):
    from core.background_jobs import BackgroundJobManager
    from core.generation_execution import GenerationExecutionService
    from qt_app.generation_dialog import GenerationDialog

    def history(_self):
        if unavailable:
            raise ValueError('Synthetic private detail must not enter the status')
        return []
    monkeypatch.setattr(GenerationExecutionService, 'history', history)
    jobs = BackgroundJobManager()
    dialog = GenerationDialog(jobs, storage_root=tmp_path)
    try:
        dialog.load_history(on_open=True)
        deadline = time.monotonic() + 5
        while dialog._pending and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.005)
        assert not dialog._pending and dialog.tabs.currentIndex() == 0
        assert ('unavailable' if unavailable else 'No retained generation jobs') in dialog.result_notice.text()
        assert 'private detail' not in dialog.result_notice.text()
    finally:
        dialog.close(); jobs.shutdown(); app.processEvents()


def test_localhost_is_required_before_connection_check(app, tmp_path):
    dialog = _dialog(tmp_path)
    dialog.endpoint.setText("https://example.invalid")
    dialog.check_connection()
    assert "localhost" in dialog.status.text().casefold()


def test_verified_receipt_emits_only_rechecked_paths(app, tmp_path, monkeypatch):
    from core.generation_execution import GenerationExecutionService
    dialog = _dialog(tmp_path); received = []
    pending = []
    monkeypatch.setattr(dialog, "_run", lambda key, call, done, failed=None: pending.append((call, done)))
    checked = []
    def verify(_service, receipt):
        checked.append(receipt)
        return ["synthetic.png"]
    monkeypatch.setattr(GenerationExecutionService, "verified_output_paths", verify)
    dialog.ingest_requested.connect(received.append)
    dialog.receive_receipt({"state": "unknown", "outputs": [{"path": "not-imported.png"}]})
    dialog.send_verified_to_ingest(); assert received == []
    dialog.receive_receipt({"state": "verified", "outputs": [{"path": "synthetic.png", "sha256": "c" * 64}]})
    dialog.send_verified_to_ingest()
    assert not received and not checked and len(pending) == 1
    call, done = pending.pop()
    done(call())
    assert checked == [dialog.receipt]
    assert received == [["synthetic.png"]]

    dialog.send_verified_to_ingest()
    call, done = pending.pop()
    paths = call()
    dialog.receive_receipt({"state": "unknown", "outputs": []})
    done(paths)
    assert received == [["synthetic.png"]]
    assert "selected result changed" in dialog.result_notice.text()
    dialog.close()


def test_dialog_is_usable_at_1080p_geometry(app, tmp_path):
    dialog = _dialog(tmp_path)
    dialog.resize(1000, 760); dialog.show(); app.processEvents()
    assert dialog.width() <= 1920
    assert dialog.height() <= 1080
    assert dialog.submit_button.parentWidget() is not dialog.tabs
    dialog.close()


def test_numeric_input_keeps_complete_typed_values(app, tmp_path):
    dialog = _dialog(tmp_path)
    dialog.seed.setText("123"); dialog.cfg_scale.setText("7.5")
    assert dialog.plan.request.seed == 123
    assert dialog.plan.request.cfg_scale == 7.5
    dialog.seed.setText("12x")
    assert "numbers" in dialog.status.text()
    assert dialog.plan.request.seed == 123


def test_seed_choices_are_visible_without_expert_settings_and_persist(app, tmp_path, monkeypatch):
    from core import generation_planning
    dialog = _dialog(tmp_path)
    dialog.show(); app.processEvents()
    try:
        assert [dialog.seed_mode.itemText(i) for i in range(3)] == ["Same Seed", "Specific Seed", "Random Seed"]
        assert dialog.seed_mode.isVisible() and dialog.seed.isVisible()
        assert not dialog.expert_settings.isChecked()
        assert dialog.seed_mode.currentData() == "same" and dialog.seed.text() == "42"
        source = dialog.plan.source.to_dict()
        dialog.seed_mode.setCurrentIndex(1)
        assert not dialog.seed.isReadOnly()
        dialog.seed.setText("0")
        assert dialog.plan.request.seed == 0 and dialog.plan.seed_choice == "specific"
        monkeypatch.setattr(generation_planning.secrets, "randbelow", lambda upper: 0)
        dialog.prepared = {"valid": True}
        dialog.seed_mode.setCurrentIndex(2)
        assert dialog.plan.request.seed == 1 and dialog.seed.isReadOnly()
        assert dialog.prepared is None and dialog.random_seed_button.isVisible()
        assert dialog._pending == {}
        path = tmp_path / "random.json"
        dialog.save_to(path); dialog.load_from(path)
        assert dialog.seed_mode.currentData() == "random" and dialog.plan.request.seed == 1
        dialog.goal.setText("Changed goal without reroll")
        dialog.expert_settings.setChecked(True); dialog.expert_settings.setChecked(False)
        assert dialog.plan.request.seed == 1
        dialog.random_seed_button.click()
        assert dialog.plan.request.seed == 2
        dialog.seed_mode.setCurrentIndex(0)
        assert dialog.plan.request.seed == 42 and dialog.seed.isReadOnly()
        assert dialog.plan.source.to_dict() == source
    finally:
        dialog.close()


def test_seed_choice_uses_loaded_source_and_missing_source_is_explained(app, tmp_path, monkeypatch):
    from core.generation_planning import GenerationPlan, save_plan
    from qt_app.generation_dialog import GenerationDialog
    dialog = GenerationDialog(_Jobs(), storage_root=tmp_path)
    assert not dialog.seed_mode.model().item(0).isEnabled()
    assert dialog.plan.seed_choice == "random"
    assert "saved with this plan" in dialog.seed_detail.text()
    path = tmp_path / "other-source.json"
    save_plan(path, GenerationPlan.create(_source()).choose_seed("specific", 123))
    dialog.load_from(path)
    assert dialog.seed_mode.model().item(0).isEnabled()
    dialog.seed_mode.setCurrentIndex(0)
    assert dialog.plan.request.seed == 42
    dialog.close()


@pytest.mark.parametrize("invalid", ["", "-1", "9223372036854775808", "not a seed"])
def test_invalid_specific_seed_blocks_preparation_and_submission(app, tmp_path, invalid):
    dialog = _dialog(tmp_path)
    dialog.seed_mode.setCurrentIndex(1)
    dialog.seed.setText(invalid)
    dialog.adapter = object(); dialog.binding = {"name": "test"}
    dialog.safety_ack.setChecked(True)
    dialog.prepared = {"valid": True}
    dialog._update_actions()
    assert not dialog.submit_button.isEnabled() and not dialog.prepare_button.isEnabled()
    assert not dialog.save_button.isEnabled() and not dialog.export_button.isEnabled()
    dialog.prepare_request(); dialog.submit_reviewed()
    assert not dialog._pending and dialog.plan.request.seed == 42
    assert "valid seed" in dialog.status.text()
    dialog.close()


def test_invalid_visible_cfg_cannot_prepare_submit_or_save_previous_request(app, tmp_path, monkeypatch):
    from qt_app.generation_setup_save import SetupSaveDialog
    dialog = _dialog(tmp_path)
    dialog.show(); app.processEvents()
    dialog.expert_settings.setChecked(True)
    dialog.cfg_scale.setText("7.5")
    assert dialog.plan.request.cfg_scale == 7.5
    dialog.adapter = object(); dialog.binding = {"name": "synthetic"}
    dialog.safety_ack.setChecked(True)
    dialog.cfg_scale.setText("7e")
    assert dialog.cfg_scale.text() == "7e" and dialog.plan.request.cfg_scale == 7.5
    dialog.prepared = {"valid": True}
    dialog._update_actions()
    assert not dialog.prepare_button.isEnabled()
    assert not dialog.submit_button.isEnabled()
    assert not dialog.save_recipe_button.isEnabled()
    assert not dialog.save_button.isEnabled() and not dialog.export_button.isEnabled()
    assert "CFG scale" in dialog.workflow_context.labels["next_step"].text()
    dialog.expert_settings.setChecked(False)
    dialog.next_step_button.click()
    assert dialog.expert_settings.isChecked() and app.focusWidget() is dialog.cfg_scale
    dialog.prepare_request(); assert not dialog._pending
    dialog.submit_reviewed(); assert not dialog._pending
    monkeypatch.setattr(SetupSaveDialog, "exec", lambda _dialog: 0)
    dialog.save_recipe()
    assert "CFG scale" in dialog.status.text()
    assert dialog.prepared == {"valid": True}
    dialog.cfg_scale.setText("8")
    assert dialog.plan.request.cfg_scale == 8.0 and dialog.prepared is None
    assert dialog.prepare_button.isEnabled() and dialog.save_recipe_button.isEnabled()
    dialog.close()


@pytest.mark.parametrize("sampling", [
    {"seed": 0, "cfg_scale": 0.0, "width": 768, "height": 1024, "steps": 20},
    {"seed": None, "cfg_scale": None, "width": None, "height": None, "steps": None},
    {"seed": 42, "cfg_scale": 7.5, "width": 32768, "height": 32, "steps": 20000},
])
def test_loaded_expert_values_survive_unrelated_guided_edits(app, tmp_path, sampling):
    dialog = _dialog(tmp_path)
    dialog.plan = dialog.plan.revise({"request": sampling}, source="synthetic")
    path = tmp_path / "expert-plan.json"
    dialog.save_to(path)
    dialog.load_from(path)
    before = dialog.plan.request.to_dict()
    source = dialog.plan.source.to_dict()
    if sampling["seed"] == 0:
        assert dialog.seed.text() == "0"
        assert float(dialog.cfg_scale.text()) == 0
    if sampling["steps"] is None:
        assert dialog.steps.text() == "Unspecified"
        assert dialog.size_width.text() == "Unspecified"
    if sampling["width"] == 32768:
        assert "Width: 32768" in dialog.sampling_notice.text()
    dialog.expert_settings.setChecked(True)
    dialog.expert_settings.setChecked(False)
    dialog.goal.setText("A new goal label")
    assert dialog.plan.request.to_dict() == before
    dialog.positive.setPlainText("A deliberately revised prompt")
    assert dialog.plan.request.to_dict() == {**before, "positive_prompt": "A deliberately revised prompt"}
    assert dialog.plan.source.to_dict() == source
    assert dialog._pending == {} and dialog.prepared is None
    dialog.steps.setValue(31)
    assert dialog.plan.request.steps == 31
    for key in ("seed", "cfg_scale", "width", "height"):
        assert getattr(dialog.plan.request, key) == sampling[key]
    dialog.save_to(path)
    dialog.load_from(path)
    assert dialog.plan.request.steps == 31
    assert dialog.plan.request.seed == sampling["seed"]
    dialog.close()


def test_next_step_keyboard_reveals_and_focuses_without_execution(app, tmp_path):
    from PySide6.QtTest import QTest
    dialog = _dialog(tmp_path)
    dialog.show(); app.processEvents()
    targets = []

    def reveal(expected):
        before = dialog.plan.to_dict()
        dialog._update_actions()
        dialog.next_step_button.setFocus()
        QTest.keyClick(dialog.next_step_button, Qt.Key_Space)
        app.processEvents()
        assert app.focusWidget() is expected
        assert dialog.plan.to_dict() == before
        assert dialog._pending == {}
        assert not dialog.jobs.cancelled
        targets.append(expected)

    try:
        reveal(dialog.check_button)
        dialog.adapter = object()
        reveal(dialog.bind_button)
        dialog.binding = {"name": "synthetic"}
        reveal(dialog.safety_ack)
        assert not dialog.safety_ack.isChecked()
        dialog.safety_ack.setChecked(True)
        reveal(dialog.prepare_button)
        dialog.prepared = {"valid": True}
        reveal(dialog.submit_button)
        dialog.receipt = {"state": "verified", "outputs": [{"path": "synthetic.png"}]}
        reveal(dialog.submit_button)
        dialog.tabs.setCurrentIndex(dialog._results_tab_index)
        scroll = dialog.tabs.currentWidget()
        assert dialog.ingest_button.isVisible() and dialog.ingest_button.isEnabled()
        assert scroll.viewport().rect().contains(dialog.ingest_button.mapTo(scroll.viewport(), dialog.ingest_button.rect().center()))
        assert len(targets) == 6
    finally:
        dialog.close()


def test_load_and_connection_changes_clear_stale_preparation(app, tmp_path):
    dialog = _dialog(tmp_path); path = tmp_path / "saved.json"; dialog.save_to(path)
    dialog.prepared = {"valid": True}; dialog.binding = {"name": "old"}; dialog.receipt = {"state": "verified"}
    dialog.load_from(path)
    assert dialog.prepared is None and dialog.binding is None and dialog.receipt is None
    dialog.adapter = object(); dialog.binding = {"name": "bound"}; dialog.prepared = {"valid": True}
    dialog.endpoint.setText("http://127.0.0.1:7802")
    assert dialog.adapter is None and dialog.binding is None and dialog.prepared is None


def test_binding_fields_preserve_checked_connection_and_bind_visible_values(app, tmp_path, monkeypatch):
    dialog = _dialog(tmp_path)
    calls = []
    adapter = SimpleNamespace(bind_model=lambda *args: calls.append(args) or {"name": args[0], "resource_id": "sha256:" + "c" * 64})
    dialog.adapter = adapter; dialog.binding = {"old": True}; dialog.prepared = {"valid": True}
    dialog.local_model_name.setText("folder/new.safetensors")
    dialog.local_model_path.setText(str(tmp_path / "new.safetensors"))
    assert dialog.adapter is adapter and dialog.binding is None and dialog.prepared is None
    assert dialog.bind_button.isEnabled()
    monkeypatch.setattr(dialog, "_run", lambda key, call, done: done(call()))
    dialog.bind_button.click()
    assert calls == [("folder/new.safetensors", tmp_path / "new.safetensors", None)]
    assert dialog.plan.request.model == "folder/new.safetensors"
    assert dialog.prepare_button.isEnabled()
    dialog.close()


def test_request_next_step_is_not_replaced_by_retained_history(app, tmp_path):
    dialog = _dialog(tmp_path)
    dialog.show(); app.processEvents()
    dialog.history_choice.addItem("Older verified job", {"job_id": "old"})
    dialog._history_context = True
    dialog.tabs.setCurrentIndex(3)
    assert "selected recent job is not open" in dialog.workflow_context.labels["readiness"].text()
    dialog.tabs.setCurrentIndex(0)
    before = dialog.plan.to_dict()
    dialog.next_step_button.click(); app.processEvents()
    assert app.focusWidget() is dialog.check_button
    assert "generator has not been checked" in dialog.workflow_context.labels["readiness"].text()
    assert dialog.plan.to_dict() == before and not dialog._pending
    dialog.close()


def test_recent_job_selection_holds_other_receipt_actions_and_pixels(app, tmp_path, monkeypatch):
    from PySide6.QtGui import QPixmap

    dialog = _dialog(tmp_path)
    dialog.show(); app.processEvents()
    receipt_a = {"job_id": "job-a", "state": "verified", "outputs": [{"path": "a.png"}]}
    receipt_b = {"job_id": "job-b", "state": "verified", "outputs": [{"path": "b.png"}]}
    for receipt, title in ((receipt_a, "First image"), (receipt_b, "Second image")):
        receipt["prepared"] = {"plan": dialog.plan.revise({"goal": title}).to_dict()}
    dialog.history_choice.addItem("First image · verified", receipt_a)
    dialog.history_choice.addItem("Second image · verified", receipt_b)
    dialog.receive_receipt(receipt_a)
    dialog.outcome_toggle.setChecked(True)
    dialog.outcome_goal.setText("Keep the first image's style")
    dialog.set_ingest_identity({"path": "first-ingested.png"})
    pixels = QPixmap(8, 8); pixels.fill(Qt.red)
    dialog.result_preview.set_image(pixels, "a.png")
    dialog.result_preview.show()
    dialog.tabs.setCurrentIndex(3)
    app.processEvents()
    assert dialog.ingest_button.isEnabled() and dialog.result_preview.path == Path("a.png")

    dialog.history_choice.setCurrentIndex(1)
    dialog._select_history()
    assert dialog.receipt == receipt_a
    assert not dialog.result_preview.isVisible() and dialog.result_preview.path is None
    assert all(not button.isEnabled() for button in (
        dialog.preview_result_button, dialog.finish_result_button,
        dialog.ingest_button, dialog.result_action_button, dialog.record_outcome_button))
    assert "Second image" in dialog.opened_result_status.text()
    assert "not open" in dialog.workflow_context.labels["readiness"].text()
    with monkeypatch.context() as scoped:
        scoped.setattr(dialog, "_run", lambda *_args, **_kwargs: pytest.fail(
            "An unopened selected job cannot use the previous receipt"))
        dialog.preview_verified_result()
        dialog.finish_result()
        dialog.create_result_draft()
        dialog.send_verified_to_ingest()
        dialog.record_outcome()

    dialog.receive_receipt(receipt_b)
    assert dialog.ingest_button.isEnabled() and not dialog.result_preview.isVisible()
    assert dialog.outcome_goal.text() == "" and dialog.ingest_identity == {}
    dialog.history_choice.setCurrentIndex(0)
    dialog._select_history()
    dialog.receive_receipt(receipt_a)
    assert dialog.outcome_goal.text() == "Keep the first image's style"
    assert dialog.ingest_identity == {"path": "first-ingested.png"}
    dialog.close()


def test_recent_job_refresh_preserves_selection_and_opened_authority(app, tmp_path, monkeypatch):
    from core.generation_execution import GenerationExecutionService

    dialog = _dialog(tmp_path)
    first = {"job_id": "job-a", "state": "verified", "outputs": [{"path": "a.png"}]}
    second = {"job_id": "job-b", "state": "verified", "outputs": [{"path": "b.png"}]}
    dialog.history_choice.addItem("First", first)
    dialog.history_choice.addItem("Second", second)
    dialog.receive_receipt(first)
    dialog.history_choice.setCurrentIndex(1)
    dialog._select_history()
    inventory = [[second, first]]
    monkeypatch.setattr(GenerationExecutionService, "history", lambda _service: inventory[0])
    with monkeypatch.context() as scoped:
        scoped.setattr(dialog, "_run", lambda _key, call, done:
            (done(call()), dialog._update_actions()))
        dialog.load_history()
    assert dialog.history_choice.currentData()["job_id"] == "job-b"
    assert dialog.receipt["job_id"] == "job-a" and not dialog.ingest_button.isEnabled()
    dialog.history_choice.setCurrentIndex(1)
    dialog._select_history()
    assert dialog.history_choice.currentData()["job_id"] == "job-a"
    assert dialog.ingest_button.isEnabled() and "Opened result" in dialog.opened_result_status.text()
    dialog.history_choice.setCurrentIndex(0)
    dialog._select_history()
    inventory[0] = [first]
    with monkeypatch.context() as scoped:
        scoped.setattr(dialog, "_run", lambda _key, call, done:
            (done(call()), dialog._update_actions()))
        dialog.load_history()
    assert dialog.history_choice.currentData()["job_id"] == "job-a"
    assert dialog.ingest_button.isEnabled()
    dialog.close()


@pytest.mark.parametrize("state", ["preflight", "running"])
def test_busy_request_cannot_be_replaced_or_rebound(app, tmp_path, state):
    dialog = _dialog(tmp_path)
    dialog.adapter = object(); dialog.binding = {"name": "bound"}
    if state == "preflight": dialog._pending["prepare"] = (None, 1, None)
    else: dialog._submitted_progress = SimpleNamespace(state="running")
    dialog._update_actions()
    assert not dialog.positive.isEnabled() and not dialog.safety_ack.isEnabled()
    assert not dialog.load_button.isEnabled() and not dialog.endpoint.isEnabled()
    assert not dialog.local_model_name.isEnabled() and not dialog.recover_button.isEnabled()
    assert not dialog.check_button.isEnabled() and not dialog.bind_button.isEnabled()
    assert not dialog.prepare_button.isEnabled()
    dialog._pending.clear(); dialog._submitted_progress = None
    dialog._update_actions()
    assert dialog.positive.isEnabled() and dialog.load_button.isEnabled() and dialog.check_button.isEnabled()
    dialog.close()


def test_preflight_uses_snapshot_and_discards_result_after_draft_changes(app, tmp_path, monkeypatch):
    dialog = _dialog(tmp_path)
    dialog.source_current_provider = lambda: {"sha256": "b" * 64}
    seen, callbacks = [], []
    def prepare(plan, binding, *_args, **_kwargs):
        seen.append(plan.request.positive_prompt)
        return {"valid": True, "request": {"synthetic": True}}
    dialog.adapter = SimpleNamespace(prepare=prepare)
    dialog.binding = {"name": "bound"}
    monkeypatch.setattr(dialog, "_run", lambda key, call, done: callbacks.append((call, done)))
    dialog.prepare_request()
    dialog.positive.setPlainText("Changed after preflight was queued")
    call, done = callbacks.pop()
    done(call())
    assert seen == ["synthetic source"]
    assert dialog.prepared is None and "changed during preflight" in dialog.status.text()
    dialog.close()


def test_failed_preflight_does_not_report_ready_or_fetch_guidance(app, tmp_path, monkeypatch):
    dialog = _dialog(tmp_path)
    dialog.binding = {"name": "bound"}
    monkeypatch.setattr(dialog, "_run", lambda *args: pytest.fail("blocked request has no guidance"))
    dialog._prepared({"valid": False, "blockers": ["unsupported resource"]})
    dialog._update_actions()
    assert not dialog.submit_button.isEnabled() and "Preflight blocked" in dialog.status.text()
    dialog.save_to(tmp_path / "blocked-draft.json")
    dialog.close()


def test_revised_request_clears_terminal_job_guidance_but_retains_history(app, tmp_path):
    dialog = _dialog(tmp_path)
    dialog._submitted_progress = SimpleNamespace(state="complete")
    dialog._submitted_job_id = "prior-job"
    dialog.receipt = {"state": "verified", "job_id": "prior-job"}
    dialog.history_choice.addItem("Prior job", dialog.receipt)
    dialog.positive.setPlainText("New synthetic request")
    assert dialog.receipt is None and dialog._submitted_progress is None
    assert dialog.history_choice.count() == 1
    assert "generator has not been checked" in dialog.workflow_context.labels["readiness"].text()
    dialog.close()


def test_shared_io_job_and_late_callback_are_safe(app, tmp_path):
    from qt_app.generation_dialog import GenerationDialog
    jobs = _SharedJobs(); dialog = GenerationDialog(jobs, storage_root=tmp_path)
    received = []
    dialog._run("probe", lambda: {"healthy": True}, received.append)
    assert jobs.calls[0][1]["resource"] == "io"
    jobs.complete("job-0", {"healthy": True}); app.processEvents(); assert received == [{"healthy": True}]
    dialog._run("late", lambda: {"ignored": True}, received.append)
    dialog._generation += 1; jobs.complete("job-1", {"ignored": True}); app.processEvents()
    assert received == [{"healthy": True}]


def test_real_shared_manager_delivers_probe_and_prepare_results_before_cleanup(app, tmp_path, monkeypatch):
    from core.background_jobs import BackgroundJobManager
    from core.generation_execution import SwarmLocalAdapter
    from qt_app.generation_dialog import GenerationDialog

    class _Adapter:
        def __init__(self, endpoint, *, memory_evidence_provider=None):
            self.endpoint = endpoint
            self.source_current_provider = None
            self.memory_evidence_provider = memory_evidence_provider
        def probe(self): return {"adapter_id": "swarmui_local", "version": "synthetic", "fingerprint": "synthetic-capability"}
        def prepare(self, plan, binding, registry, *, source_current=None):
            assert source_current == {"sha256": "b" * 64}
            return {"valid": True, "request": {"synthetic": True}, "capabilities": {"version": "synthetic"}}

    monkeypatch.setattr("core.generation_execution.SwarmLocalAdapter", _Adapter)
    jobs = BackgroundJobManager(limits={"io": 1})
    dialog = GenerationDialog(
        jobs, storage_root=tmp_path, source_record=_source(), source_identity={"sha256": "b" * 64},
        source_current_provider=lambda: {"sha256": "b" * 64},
    )
    try:
        dialog.check_connection()
        deadline = time.monotonic() + 3
        while dialog.adapter is None and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.005)
        assert isinstance(dialog.adapter, _Adapter)
        dialog.binding = {"resource_id": "sha256:" + "a" * 64}
        dialog.prepare_request()
        while (dialog.prepared is None or dialog._pending) and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.005)
        assert dialog.prepared and dialog.prepared["valid"] is True
        assert not dialog._pending
    finally:
        dialog.close(); jobs.shutdown()


def test_fragments_only_change_prompt_after_explicit_apply(app, tmp_path):
    dialog = _dialog(tmp_path)
    before = dialog.plan.request.positive_prompt
    node = dialog.fragment_tree.topLevelItem(0)
    node.setCheckState(0,  Qt.Checked)
    assert dialog.plan.request.positive_prompt == before
    dialog.apply_selected_fragments()
    assert "Synthetic fragment" in dialog.plan.request.positive_prompt


def test_outfit_browser_filters_without_revising_draft_and_preserves_hidden_choices(app, tmp_path):
    from qt_app.generation_dialog import GenerationDialog
    outfits = (
        {"id": "coat", "name": "Coat", "text": "blue coat, silver trim", "reviewed": True,
         "associated_character_ids": ["a"], "source": "synthetic-owner"},
        {"id": "boots", "name": "Boots", "text": "tall brown boots", "reviewed": True,
         "associated_character_ids": ["b"]},
        {"id": "scarf", "name": "Scarf", "text": "red scarf", "reviewed": True,
         "associated_character_ids": []},
    )
    dialog = GenerationDialog(_Jobs(), storage_root=tmp_path,
        characters=({"id": "a", "name": "A"}, {"id": "b", "name": "B"}), outfits=outfits)
    dialog.show()
    dialog.tabs.setCurrentIndex(next(index for index in range(dialog.tabs.count())
        if dialog.tabs.tabText(index) == "Advanced"))
    def shown_ids():
        return [dialog.fragment_tree.topLevelItem(index).data(0, Qt.UserRole)["id"]
                for index in range(dialog.fragment_tree.topLevelItemCount())]
    baseline = dialog.plan.digest
    dialog.prepared = {"valid": True}
    pending = json.loads(dialog.advanced_json.toPlainText())
    pending["goal"] = "Pending expert goal"
    dialog.advanced_json.setPlainText(json.dumps(pending))
    dialog.wearer_choice.setCurrentIndex(dialog.wearer_choice.findData("a"))
    assert shown_ids() == ["coat"]
    dialog.outfit_scope_choice.setCurrentIndex(dialog.outfit_scope_choice.findData("other"))
    assert shown_ids() == ["boots"]
    dialog.outfit_scope_choice.setCurrentIndex(dialog.outfit_scope_choice.findData("generic"))
    assert shown_ids() == ["scarf"]
    assert dialog.plan.digest == baseline and dialog.prepared == {"valid": True}
    assert dialog._advanced_json_pending()
    assert json.loads(dialog.advanced_json.toPlainText())["goal"] == "Pending expert goal"
    dialog.outfit_scope_choice.setCurrentIndex(dialog.outfit_scope_choice.findData("associated"))
    dialog.fragment_tree.topLevelItem(0).setCheckState(0, Qt.Checked)
    assert dialog.plan.request.positive_prompt == ""
    assert dialog.plan.knowledge_fragments[0]["text"] == "blue coat, silver trim"
    assert dialog.plan.knowledge_fragments[0]["source"] == "synthetic-owner"
    dialog.outfit_scope_choice.setCurrentIndex(dialog.outfit_scope_choice.findData("other"))
    assert "1 checked outfit detail" in dialog.outfit_scope_note.text()
    assert dialog.apply_fragments_button.isEnabled()
    assert dialog.plan.knowledge_fragments[0]["included"] is True
    dialog.discard_advanced_json()
    dialog.apply_selected_fragments()
    assert dialog.plan.request.positive_prompt == "blue coat, silver trim"
    path = tmp_path / "outfit-draft.json"
    dialog.save_to(path)
    dialog.load_from(path)
    assert dialog.plan.knowledge_fragments[0]["source"] == "synthetic-owner"
    assert dialog.plan.request.positive_prompt == "blue coat, silver trim"
    customized = json.loads(dialog.advanced_json.toPlainText())
    customized["knowledge_fragments"][0]["text"] = "authored blue coat detail"
    dialog.advanced_json.setPlainText(json.dumps(customized))
    dialog.apply_advanced_json()
    dialog.outfit_scope_choice.setCurrentIndex(dialog.outfit_scope_choice.findData("associated"))
    assert dialog.fragment_tree.topLevelItem(0).text(1) == "authored blue coat detail"
    assert dialog.plan.knowledge_fragments[0]["text"] == "authored blue coat detail"
    dialog.close()


def test_selected_image_fragments_show_readable_text_and_apply_only_new_reviewed_choice(app, tmp_path):
    from qt_app.generation_dialog import GenerationDialog
    description = "Synthetic blue coat with silver trim " + "and a clear moonlit background " * 5
    dialog = GenerationDialog(_Jobs(), storage_root=tmp_path, knowledge_fragments=(
        {"id": "image-0-0", "text": "blue coat", "kind": "Tag", "reviewed": True},
        {"id": "image-0-1", "text": description, "kind": "Description", "reviewed": True},
    ))
    dialog.show()
    dialog.tabs.setCurrentIndex(next(index for index in range(dialog.tabs.count())
        if dialog.tabs.tabText(index) == "Advanced"))
    assert not dialog.wearer_choice.isVisible()
    assert not dialog.outfit_scope_choice.isVisible()
    node = dialog.fragment_tree.topLevelItem(0)
    long_node = dialog.fragment_tree.topLevelItem(1)
    assert node.text(1) == "blue coat" and node.text(2) == "Tag"
    assert node.data(0, Qt.UserRole)["id"] == "image-0-0"
    assert long_node.text(1).endswith("…")
    assert long_node.toolTip(1) == description
    assert long_node.data(1, Qt.AccessibleTextRole) == description
    assert not dialog.apply_fragments_button.isEnabled()
    node.setCheckState(0, Qt.Checked)
    assert dialog.apply_fragments_button.isEnabled()
    before = dialog.plan.request.positive_prompt
    dialog.apply_selected_fragments()
    assert dialog.plan.request.positive_prompt == before + "blue coat"
    assert not dialog.apply_fragments_button.isEnabled()
    dialog.prepared = {"valid": True}
    dialog.apply_selected_fragments()
    assert dialog.prepared == {"valid": True}
    assert "No new reviewed fragment" in dialog.status.text()
    dialog.close()


def test_advanced_fragment_controls_yield_to_no_fragments(app, tmp_path):
    from qt_app.generation_dialog import GenerationDialog
    dialog = GenerationDialog(_Jobs(), storage_root=tmp_path)
    dialog.show()
    dialog.tabs.setCurrentIndex(next(index for index in range(dialog.tabs.count())
        if dialog.tabs.tabText(index) == "Advanced"))
    assert dialog.advanced_tasks.tabText(0) == "Reusable Prompt Text"
    assert dialog.advanced_tasks.tabText(1) == "Full Request JSON"
    assert dialog.advanced_tasks.currentIndex() == 1
    assert dialog.advanced_json.isVisible()
    dialog.advanced_tasks.setCurrentIndex(0)
    assert dialog.fragment_empty_note.isVisible()
    assert "No prompt fragments" in dialog.fragment_empty_note.text()
    assert not dialog.fragment_tree.isVisible()
    assert not dialog.fragment_actions_widget.isVisible()
    assert not dialog.advanced_json.isVisible()
    dialog.close()


def test_generation_guidance_revises_sampling_and_preserves_source_and_prompts(app, tmp_path):
    from core.model_workflow_guidance import GuidanceRequest, GenerationConfigurationRecommendation
    dialog = _dialog(tmp_path)
    source = dialog.plan.source.to_dict()
    before = dialog.plan.request.to_dict()
    dialog.binding = {"name": "old"}; dialog.prepared = {"valid": True}; dialog.receipt = {"old": True}
    configuration = GenerationConfigurationRecommendation.from_request(width=1024, height=1024,
        steps=24, cfg_scale=None, sampler="", scheduler="")
    guidance = SimpleNamespace(request=GuidanceRequest("Test", workflow_kind="generation"), companion_requirements=())
    dialog.apply_model_guidance(guidance, configuration)
    assert dialog.plan.source.to_dict() == source
    assert dialog.plan.request.positive_prompt == before["positive_prompt"]
    assert dialog.plan.request.resources == dialog.source_record.resources
    assert dialog.plan.request.seed == 42
    assert (dialog.plan.request.width, dialog.plan.request.steps, dialog.plan.request.sampler) == (1024, 24, "")
    assert dialog.prepared is None and dialog.binding is None and dialog.receipt is None


def test_generation_guidance_invalid_companion_keeps_entire_plan(app, tmp_path):
    from core.model_workflow_guidance import GuidanceRequest, GenerationConfigurationRecommendation, ResourceBinding
    dialog = _dialog(tmp_path)
    before = dialog.plan.to_dict()
    configuration = GenerationConfigurationRecommendation.from_request(width=1024, height=1024,
        steps=24, cfg_scale=7, sampler="Euler", scheduler="")
    guidance = SimpleNamespace(request=GuidanceRequest("Test", workflow_kind="generation",
        resource_bindings=(ResourceBinding("unknown", "sha256:" + "c" * 64),)), companion_requirements=())
    dialog.apply_model_guidance(guidance, configuration)
    assert dialog.plan.to_dict() == before
    assert "requirement changed" in dialog.status.text()


def test_generation_guidance_refuses_changed_registry_before_revising_request(app, tmp_path):
    from core.model_workflow_guidance import GuidanceRequest, GenerationConfigurationRecommendation
    dialog = _dialog(tmp_path)
    dialog.registry = SimpleNamespace(snapshot=lambda: ({"resources": {}}, "changed-revision"))
    before = dialog.plan.to_dict()
    configuration = GenerationConfigurationRecommendation.from_request(width=1024, height=1024,
        steps=24, cfg_scale=7, sampler="Euler", scheduler="")
    guidance = SimpleNamespace(request=GuidanceRequest("Test", workflow_kind="generation"), companion_requirements=())

    assert not dialog.apply_model_guidance(guidance, configuration, expected_registry_revision="reviewed-revision")
    assert dialog.plan.to_dict() == before
    assert "Registered models changed" in dialog.status.text()


def test_generation_guidance_without_registry_holds_exact_model_choice(app, tmp_path):
    from core.model_workflow_guidance import GuidanceRequest, GenerationConfigurationRecommendation
    dialog = _dialog(tmp_path)
    assert dialog.registry is None
    before = dialog.plan.to_dict()
    configuration = GenerationConfigurationRecommendation.from_request(width=1024, height=1024,
        steps=24, cfg_scale=7, sampler="Euler", scheduler="")
    guidance = SimpleNamespace(request=GuidanceRequest("Test", workflow_kind="generation",
        base_model_id="sha256:" + "c" * 64), companion_requirements=())
    dialog.apply_model_guidance(guidance, configuration)
    assert dialog.plan.to_dict() == before
    assert "Models or Dataset" in dialog.status.text()


def test_generation_guidance_keeps_distinct_roles_and_exact_display_labels(app, tmp_path):
    from core.generation_planning import load_plan, save_plan
    from core.model_workflow_guidance import (GuidanceRequest,
        GenerationConfigurationRecommendation, ResourceBinding)
    from qt_app.generation_workflow import _resource_display_label

    dialog = _dialog(tmp_path)
    identity = "sha256:" + "c" * 64
    record = {"identity": {"resource_id": identity},
        "locations": [{"path": str(tmp_path / "dual-resource.safetensors")}],
        "declarations": [{"role": "checkpoint", "family": "SDXL"},
            {"role": "lora", "family": "SDXL"}], "lineage": [], "user": {}}
    dialog.registry = SimpleNamespace(snapshot=lambda: ({"resources": {identity: record}}, "revision"))
    configuration = GenerationConfigurationRecommendation.from_request(width=1024, height=1024,
        steps=24, cfg_scale=7, sampler="Euler", scheduler="")
    guidance = SimpleNamespace(request=GuidanceRequest("Synthetic goal", workflow_kind="generation",
        base_model_id=identity, resource_bindings=(ResourceBinding("style", identity),)),
        companion_requirements=(SimpleNamespace(slot="style", role="lora"),))
    dialog.apply_model_guidance(guidance, configuration)
    chosen = [item for item in dialog.plan.request.resources if item.id == identity]
    assert {item.role for item in chosen} == {"checkpoint", "lora"}
    assert all(_resource_display_label(item, dialog.plan.target_context) == "dual-resource.safetensors"
               for item in chosen)
    assert dialog.plan.request.model == ""
    target = tmp_path / "guided-plan.json"
    save_plan(target, dialog.plan)
    reopened = load_plan(target)
    assert {item.role for item in reopened.request.resources if item.id == identity} == {"checkpoint", "lora"}
    assert all(_resource_display_label(item, reopened.target_context) == "dual-resource.safetensors"
               for item in reopened.request.resources if item.id == identity)


def test_selected_resources_keep_distinct_roles_and_multiple_loras(app, tmp_path):
    from core.annotation import GenerationResource
    from core.generation_planning import load_plan, save_plan
    from qt_app.generation_dialog import GenerationDialog

    dialog = GenerationDialog(_Jobs(), storage_root=tmp_path)
    shared = "a" * 64
    checkpoint = GenerationResource(id="sha256:" + shared, role="checkpoint",
        hashes={"sha256": shared})
    shared_lora = GenerationResource(id="sha256:" + shared, role="lora",
        hashes={"sha256": shared})
    second_lora = GenerationResource(id="sha256:" + "b" * 64, role="lora",
        hashes={"sha256": "b" * 64})
    replacement = GenerationResource(id="sha256:" + "c" * 64, role="checkpoint",
        hashes={"sha256": "c" * 64})

    for resource in (checkpoint, shared_lora, second_lora):
        dialog._apply_selected_resource(resource, "synthetic.safetensors",
            display_label=f"{resource.role}-{resource.hashes['sha256'][:8]}.safetensors")
    assert [(item.role, item.hashes["sha256"]) for item in dialog.plan.request.resources] == [
        ("checkpoint", shared), ("lora", shared), ("lora", "b" * 64),
    ]
    before = dialog.plan.to_dict()
    dialog._apply_selected_resource(shared_lora, "synthetic.safetensors")
    assert dialog.plan.to_dict() == before
    assert "already in the request" in dialog.status.text()
    dialog._apply_selected_resource(replacement, "replacement.safetensors")
    assert [(item.role, item.hashes["sha256"]) for item in dialog.plan.request.resources] == [
        ("lora", shared), ("lora", "b" * 64), ("checkpoint", "c" * 64),
    ]
    labels = dialog.plan.target_context["resource_display_labels"]
    assert len(labels) == 2
    assert all(item["role"] == "lora" for item in labels)
    target = tmp_path / "resource-plan.json"
    save_plan(target, dialog.plan)
    assert load_plan(target).request.resources == dialog.plan.request.resources


def test_remove_selected_resource_revises_only_that_binding(app, tmp_path):
    from core.annotation import GenerationResource
    from core.generation_planning import load_plan, save_plan

    dialog = _dialog(tmp_path)
    assert not dialog.remove_resource_button.isEnabled()
    source = dialog.plan.source.to_dict()
    checkpoint = GenerationResource(id="sha256:" + "c" * 64, role="checkpoint",
        hashes={"sha256": "c" * 64})
    dialog._apply_selected_resource(checkpoint, "synthetic-checkpoint.safetensors",
        display_label="synthetic-checkpoint.safetensors")
    assert dialog.main_model_choice.text() == "synthetic-checkpoint.safetensors"
    assert dialog.resource_tree.topLevelItem(dialog.resource_tree.topLevelItemCount() - 1).text(1) == "synthetic-checkpoint.safetensors"
    assert dialog.plan.request.model == ""
    assert dialog.plan.request.resources[-1].name == ""
    saved = tmp_path / "labeled-plan.json"
    save_plan(saved, dialog.plan)
    dialog.plan = load_plan(saved); dialog._refresh_from_plan()
    assert dialog.main_model_choice.text() == "synthetic-checkpoint.safetensors"
    assert dialog._chosen_model_summary().startswith("synthetic-checkpoint.safetensors")
    dialog.binding = {"synthetic": True}
    dialog.prepared = {"valid": True, "request": {"synthetic": True}}
    dialog.receipt = {"old": True}
    dialog.resource_tree.setCurrentItem(dialog.resource_tree.topLevelItem(0))
    assert dialog.remove_resource_button.isEnabled()
    dialog._pending["synthetic"] = (None, 0, None)
    dialog._update_actions()
    assert not dialog.remove_resource_button.isEnabled()
    dialog._pending.clear()
    dialog._submitted_progress = SimpleNamespace(state="running")
    dialog._update_actions()
    assert not dialog.remove_resource_button.isEnabled()
    dialog._submitted_progress = None
    dialog._update_actions()
    assert dialog.remove_resource_button.isEnabled()
    dialog.remove_resource_button.click()
    assert [item.role for item in dialog.plan.request.resources] == ["checkpoint"]
    assert dialog.plan.source.to_dict() == source
    assert dialog.binding is None and dialog.prepared is None and dialog.receipt is None
    assert not dialog.remove_resource_button.isEnabled()
    assert any(item["path"] == "request.resources" for item in dialog.plan.diff())

    dialog.resource_tree.setCurrentItem(dialog.resource_tree.topLevelItem(0))
    dialog.remove_resource_button.click()
    assert not dialog.plan.request.resources
    assert "resource_display_labels" not in dialog.plan.target_context
    assert dialog.plan.request.model == dialog.plan.request.model_hash == ""
    assert dialog.local_model_name.text() == dialog.local_model_path.text() == ""
    assert dialog.plan.source.to_dict() == source
