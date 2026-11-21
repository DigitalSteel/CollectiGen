"""Source-free Generation Setup authoring with no generator or image access."""
from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog

from core.annotation import GenerationResource
from core.generation_recipes import load_recipe
from qt_app.generation_manual_setup_dialog import ManualGenerationSetupDialog


class _ImmediateJobs:
    def __init__(self, failures=0):
        self.failures = failures
        self.calls = 0

    def submit_observed(self, _name, call, listener, **_kwargs):
        self.calls += 1
        if self.calls <= self.failures:
            job = SimpleNamespace(id=f"job-{self.calls}", state="failed", result=None,
                                  error="synthetic storage failure")
        else:
            job = SimpleNamespace(id=f"job-{self.calls}", state="complete", result=call(None), error="")
        listener(job)
        return job, ""


def test_manual_prompt_setup_failure_retains_review_then_saves(qt_test_scope, tmp_path):
    jobs = _ImmediateJobs(failures=1)
    dialog = qt_test_scope.show(ManualGenerationSetupDialog(jobs, tmp_path), size=(860, 660))
    dialog.name.setText("Rainy portrait")
    dialog.part_fields["character"].setText("blue eyes")
    dialog.part_fields["scene"].setText("rainy street")
    dialog.part_fields["style"].setText("watercolor")
    assert not dialog.save_button.isEnabled()
    assert not dialog.preview.isVisible()
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.save_button.isEnabled()
    assert dialog.preview.isVisible()
    assert "blue eyes, rainy street, watercolor" in dialog.preview.toPlainText()
    assert dialog.recipe["settings"] == {} and "resources" not in dialog.recipe
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert dialog.isVisible() and dialog.save_button.isEnabled()
    assert dialog.preview.isVisible()
    assert "synthetic storage failure" in dialog.status.text()
    assert dialog.name.text() == "Rainy portrait"
    assert dialog.part_fields["style"].text() == "watercolor"
    assert not list((tmp_path / "recipes").glob("*.json"))
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert not dialog.isVisible() and jobs.calls == 2
    saved = load_recipe(dialog.saved_path)
    assert saved["prompt_parts"] == [
        {"kind": "character", "text": "blue eyes"},
        {"kind": "scene", "text": "rainy street"},
        {"kind": "style", "text": "watercolor"},
    ]
    assert len(list((tmp_path / "recipes").glob("*.json"))) == 1


def test_manual_setup_edit_hides_stale_review_until_reviewed_again(qt_test_scope, tmp_path):
    dialog = qt_test_scope.show(ManualGenerationSetupDialog(_ImmediateJobs(), tmp_path),
                                size=(860, 660))
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert not dialog.preview.isVisible() and not dialog.save_button.isEnabled()
    dialog.name.setText("Portrait style")
    dialog.part_fields["style"].setText("watercolor")
    assert not dialog.preview.isVisible()
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.preview.isVisible() and dialog.save_button.isEnabled()
    dialog.part_fields["style"].setText("oil painting")
    assert not dialog.preview.isVisible()
    assert not dialog.preview.toPlainText()
    assert not dialog.save_button.isEnabled()
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.preview.isVisible()
    assert "oil painting" in dialog.preview.toPlainText()
    assert "watercolor" not in dialog.preview.toPlainText()


def test_manual_setup_cancel_has_no_save_or_request(qt_test_scope, tmp_path):
    jobs = _ImmediateJobs()
    dialog = qt_test_scope.show(ManualGenerationSetupDialog(jobs, tmp_path), size=(860, 660))
    dialog.name.setText("Discarded")
    dialog.part_fields["pose"].setText("turning left")
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.save_button.isEnabled()
    dialog.reject()
    assert jobs.calls == 0 and not (tmp_path / "recipes").exists()


def test_manual_setup_advanced_exact_resources_strengths_and_optional_settings(
    qt_test_scope, tmp_path, monkeypatch,
):
    from qt_app import generation_workflow, model_selector_dialog

    resources = {
        "base": GenerationResource(id="sha256:" + "a" * 64, role="checkpoint",
            name="Registered Checkpoint", hashes={"sha256": "a" * 64}, compatibility=["SDXL"]),
        "eyes": GenerationResource(id="sha256:" + "b" * 64, role="lora",
            name="Registered LoRA", hashes={"sha256": "b" * 64}, compatibility=["SDXL"]),
        "outfit": GenerationResource(id="sha256:" + "c" * 64, role="lora",
            name="Registered LoRA", hashes={"sha256": "c" * 64}, compatibility=["SDXL"]),
    }
    choices = iter(("base", "eyes", "outfit"))
    class Selector:
        def __init__(self, *_args, **kwargs):
            self.key = next(choices)
            self.selected_resource_id = resources[self.key].id
            self.selected_role = resources[self.key].role
            self.selected_family = "SDXL"
            assert kwargs["role"] == self.selected_role
        def exec(self): return QDialog.Accepted
    monkeypatch.setattr(model_selector_dialog, "ModelSelectorDialog", Selector)
    monkeypatch.setattr(generation_workflow, "_registered_resource_with_label",
                        lambda _registry, resource_id, **_kwargs: next(
                            (value, key.title()) for key, value in resources.items()
                            if value.id == resource_id))
    jobs = _ImmediateJobs()
    dialog = qt_test_scope.show(ManualGenerationSetupDialog(
        jobs, tmp_path, registry=object()), size=(860, 700))
    dialog.name.setText("Eyes and size")
    QTest.mouseClick(dialog.advanced_toggle, Qt.LeftButton)
    QTest.mouseClick(dialog.choose_checkpoint, Qt.LeftButton)
    QTest.mouseClick(dialog.add_lora, Qt.LeftButton)
    QTest.mouseClick(dialog.add_lora, Qt.LeftButton)
    assert dialog.resource_tree.topLevelItemCount() == 3
    eyes = dialog.resource_tree.topLevelItem(1)
    outfit = dialog.resource_tree.topLevelItem(2)
    dialog.resource_tree.itemWidget(eyes, 2).setValue(.7)
    dialog.resource_tree.itemWidget(eyes, 3).setValue(.4)
    outfit.setCheckState(0, Qt.Unchecked)
    dialog.size_choice.setChecked(True)
    dialog.width_spin.setValue(832)
    dialog.height_spin.setValue(1216)
    dialog.steps_choice.setChecked(True)
    dialog.steps.setValue(28)
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.save_button.isEnabled(), dialog.status.text()
    assert [row["hashes"]["sha256"] for row in dialog.recipe["resources"]] == ["a" * 64, "b" * 64]
    assert dialog.recipe["resources"][1]["weights"] == {"model": .7, "text_encoder": .4}
    assert dialog.recipe["settings"] == {"model": "", "model_hash": "a" * 64,
                                         "width": 832, "height": 1216, "steps": 28}
    assert dialog.preview.isVisible()
    dialog.resource_tree.itemWidget(eyes, 2).setValue(.8)
    assert not dialog.preview.isVisible() and not dialog.save_button.isEnabled()
    assert dialog.advanced_toggle.isChecked()
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.preview.isVisible() and dialog.save_button.isEnabled()
    assert dialog.recipe["resources"][1]["weights"] == {"model": .8, "text_encoder": .4}
    capture_root = os.environ.get("COLLECTIGEN_MANUAL_SETUP_ADVANCED_CAPTURE_DIR")
    if capture_root:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        app = qt_test_scope.app
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            app.setFont(QFont("Segoe UI", 10))
        apply_theme(app, "dark", False)
        visual.OUTPUT = claim_output_directory(Path(capture_root))
        report = visual.capture(app, dialog, "advanced_manual_setup", 1000, 700)
        assert not report["issues"], report["issues"]
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert load_recipe(dialog.saved_path) == dialog.recipe
