"""Synthetic recipe preview and explicit apply interaction."""
import os
from pathlib import Path

from PySide6.QtWidgets import QDialog

from core.annotation import GenerationResource
from core.generation_planning import GenerationPlan
from core.generation_recipes import make_manual_recipe, make_recipe, portable_recipe_resource
from core.generation_regions import empty_region_spec
from qt_app.generation_recipe_dialog import GenerationRecipeDialog


def plan(prompt, steps):
    return GenerationPlan.create(None).revise({"positive_prompt": prompt,
        "steps": steps, "model": "synthetic.safetensors", "model_hash": "a" * 64})


def test_duplicate_lora_setup_shows_recovery_without_enabling_apply(qt_test_scope):
    lora = portable_recipe_resource(GenerationResource(id="shared-lora", role="lora",
        name="Exact LoRA", hashes={"sha256": "b" * 64}, weights={"model": .3}))
    recipe = make_manual_recipe("Older setup", [], resources=(lora,))
    recipe["resources"].append({**lora, "weights": {"model": .7}})
    draft = plan("Keep this draft", 20)
    dialog = qt_test_scope.show(GenerationRecipeDialog(recipe, draft))
    assert "Choose each LoRA once in Create Setup" in dialog.preview.toPlainText()
    assert not dialog.apply_button.isEnabled()
    dialog.apply()
    assert dialog.selected_plan is None and dialog.result() != QDialog.Accepted


def test_recipe_preview_prompt_opt_in_apply_and_cancel(qt_test_scope):
    saved = plan("saved words", 35)
    current = plan("my words", 20)
    original = current.to_dict()
    dialog = GenerationRecipeDialog(make_recipe("Setup", saved, include_prompts=True), current,
                                    resource_notes=("Synthetic model available",))
    assert dialog.selected_plan.request.steps == 35
    assert dialog.selected_plan.request.positive_prompt == "my words"
    assert "Steps: 20 → 35" in dialog.preview.toPlainText()
    assert dialog.prompts.isEnabled()
    dialog.prompts.setChecked(True)
    assert dialog.selected_plan.request.positive_prompt == "saved words"
    dialog.prompts.setChecked(False)
    assert dialog.selected_plan.request.positive_prompt == "my words"
    dialog.apply()
    assert dialog.result() == QDialog.Accepted
    assert dialog.selected_plan.request.steps == 35
    assert current.to_dict() == original
    cancelled = GenerationRecipeDialog(make_recipe("Setup", saved), current)
    assert not cancelled.prompts.isEnabled()
    assert cancelled.selected_plan.request.positive_prompt == "my words"
    cancelled.reject()
    assert cancelled.result() != QDialog.Accepted


def test_registered_checkpoint_review_keeps_exact_identity_one_disclosure_away(qt_test_scope):
    digest = "c" * 64
    resource = GenerationResource(id="sha256:" + digest, role="checkpoint",
        name="Registered Checkpoint", hashes={"sha256": digest}, compatibility=["SDXL"])
    saved = GenerationPlan.create(None).revise({"model": "", "model_hash": digest,
        "resources": [resource.to_dict()], "steps": 24,
        "target_context": {"resource_display_labels": [{"resource_id": resource.id,
            "role": "checkpoint", "family": "SDXL", "label": "Portrait SDXL"}]}})
    current = GenerationPlan.create(None).revise({"steps": 37})
    dialog = qt_test_scope.show(GenerationRecipeDialog(make_recipe("Portrait setup", saved), current))
    assert "Steps: 37 → 24" in dialog.preview.toPlainText()
    assert digest not in dialog.preview.toPlainText()
    assert not dialog.exact.isVisible()
    assert dialog.height() <= 450
    dialog.show_exact.click()
    assert dialog.exact.isVisible()
    assert "Portrait SDXL" in dialog.exact.toPlainText()
    assert resource.id in dialog.exact.toPlainText()
    assert "Recorded family: SDXL" in dialog.exact.toPlainText()
    assert dialog.height() <= 620
    dialog.reject()


def test_partial_setup_apply_names_existing_lora_that_will_remain(qt_test_scope):
    old_checkpoint = GenerationResource(id="sha256:" + "a" * 64, role="checkpoint",
        name="Old checkpoint", hashes={"sha256": "a" * 64})
    new_checkpoint = GenerationResource(id="sha256:" + "b" * 64, role="checkpoint",
        name="New checkpoint", hashes={"sha256": "b" * 64})
    existing_lora = GenerationResource(id="sha256:" + "c" * 64, role="lora",
        name="Existing outfit LoRA", hashes={"sha256": "c" * 64},
        weights={"model": .7, "text_encoder": .5})
    current = GenerationPlan.create(None).revise({
        "model": "", "model_hash": "a" * 64,
        "resources": [old_checkpoint.to_dict(), existing_lora.to_dict()],
    })
    recipe = make_manual_recipe("New base", [],
        settings={"model": "", "model_hash": "b" * 64},
        resources=(portable_recipe_resource(new_checkpoint),))
    capture_root = os.environ.get("COLLECTIGEN_SETUP_RETAINED_CAPTURE_DIR")
    if capture_root:
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            qt_test_scope.app.setFont(QFont("Segoe UI", 10))
        apply_theme(qt_test_scope.app, "dark", False)
    dialog = qt_test_scope.show(GenerationRecipeDialog(recipe, current))
    assert not dialog.prompts.isVisible()
    review = dialog.preview.toPlainText()
    assert "Kept from this request (not supplied by the setup): LoRA: Existing outfit LoRA." in review
    assert "Remove any you do not want in Request afterward." in review
    assert "Old checkpoint" in review and "New checkpoint" in review
    assert [resource.name for resource in dialog.selected_plan.request.resources] == [
        "Existing outfit LoRA", "New checkpoint"]
    if capture_root:
        import qt_visual_test as visual
        from tools.test_evidence import claim_output_directory
        visual.OUTPUT = claim_output_directory(Path(capture_root))
        report = visual.capture(qt_test_scope.app, dialog, "retained_lora_apply_review", 1220, 850)
        assert not report["issues"]
    dialog.reject()
    assert [resource.name for resource in current.request.resources] == [
        "Old checkpoint", "Existing outfit LoRA"]


def test_unavailable_checkpoint_recovery_preserves_pending_prompt_choice(qt_test_scope):
    digest = "d" * 64
    resource = GenerationResource(id="sha256:" + digest, role="checkpoint",
        name="Portrait checkpoint", hashes={"sha256": digest}, compatibility=["SDXL"])
    saved = GenerationPlan.create(None).revise({"model": "", "model_hash": digest,
        "resources": [resource.to_dict()], "positive_prompt": "saved portrait", "steps": 24})
    current = GenerationPlan.create(None).revise({"positive_prompt": "current portrait", "steps": 37})
    chosen = []
    dialog = qt_test_scope.show(GenerationRecipeDialog(
        make_recipe("Portrait setup", saved, include_prompts=True), current,
        resource_notes=("Portrait checkpoint: unavailable.",),
        recoverable_resource=(resource.id, "checkpoint"), locate_exact=lambda: chosen.append(True),
    ))
    assert dialog.locate_exact_button.isVisible()
    assert "Cancel leaves this request unchanged" in dialog.location_boundary.text()
    dialog.prompts.click()
    assert dialog.selected_plan.request.positive_prompt == "saved portrait"
    dialog.locate_exact_button.click()
    assert chosen == [True]
    dialog.mark_location_saved()
    dialog.set_location_rechecking(True)
    assert not dialog.apply_button.isEnabled()
    dialog.set_location_rechecking(False)
    dialog.set_resource_review(())
    assert not dialog.locate_exact_button.isVisible()
    assert dialog.location_boundary.isVisible()
    assert dialog.prompts.isChecked()
    assert dialog.selected_plan.request.positive_prompt == "saved portrait"
    dialog.reject()
    assert current.request.positive_prompt == "current portrait"


def test_multiple_missing_setup_components_require_explicit_choice(qt_test_scope):
    checkpoint = GenerationResource(id="sha256:" + "d" * 64, role="checkpoint",
        name="Portrait checkpoint", hashes={"sha256": "d" * 64}, compatibility=["SDXL"])
    lora = GenerationResource(id="sha256:" + "e" * 64, role="lora",
        name="Portrait detail", hashes={"sha256": "e" * 64}, compatibility=["SDXL"],
        weights={"model": 0.7, "clip": 0.5})
    saved = GenerationPlan.create(None).revise({"model": "", "model_hash": "d" * 64,
        "resources": [checkpoint.to_dict(), lora.to_dict()], "positive_prompt": "saved look"})
    current = GenerationPlan.create(None).revise({"positive_prompt": "current look"})
    chosen = []
    capture_root = os.environ.get("COLLECTIGEN_MULTI_SETUP_CHOICE_CAPTURE_DIR")
    if capture_root:
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            qt_test_scope.app.setFont(QFont("Segoe UI", 10))
        apply_theme(qt_test_scope.app, "dark", False)
    rows = ((checkpoint.id, "checkpoint", "Portrait checkpoint"),
            (lora.id, "lora", "Portrait detail"))
    dialog = qt_test_scope.show(GenerationRecipeDialog(
        make_recipe("Portrait setup", saved, include_prompts=True), current,
        resource_notes=("Two files are unavailable.",), recoverable_resources=rows,
        locate_exact=lambda: chosen.append(dialog.selected_recoverable_resource()),
    ))
    assert dialog.missing_resource_choice.isVisible()
    assert dialog.missing_resource_choice.count() == 2
    assert dialog.locate_exact_button.isVisible()
    if capture_root:
        import qt_visual_test as visual
        from tools.test_evidence import claim_output_directory
        visual.OUTPUT = claim_output_directory(Path(capture_root))
        report = visual.capture(qt_test_scope.app, dialog, "choose_missing_component", 1220, 850)
        assert not report["issues"]
    dialog.prompts.click()
    dialog.missing_resource_choice.setCurrentIndex(1)
    dialog.locate_exact_button.click()
    assert chosen == [(lora.id, "lora")]
    dialog.set_resource_review(("Checkpoint still unavailable.",),
        recoverable_resources=(rows[0],))
    assert not dialog.missing_resource_choice.isVisible()
    assert dialog.selected_recoverable_resource() == (checkpoint.id, "checkpoint")
    assert dialog.prompts.isChecked()
    assert dialog.selected_plan.request.positive_prompt == "saved look"
    dialog.reject()
    assert current.request.positive_prompt == "current look"


def test_recipe_dialog_shows_retained_regions_and_explicit_canvas_review(qt_test_scope):
    spec = empty_region_spec(512, 512)
    spec["regions"] = [dict(x=.1, y=.1, width=.4, height=.4,
                            strength=.8, prompt="private region description")]
    current = plan("my global", 20).revise({"width": 512, "height": 512,
        "target_context": {"regional_prompt": spec}})
    saved = plan("recipe global", 30).revise({"width": 768, "height": 768})
    dialog = GenerationRecipeDialog(make_recipe("Larger setup", saved, include_prompts=True), current)
    visible = dialog.preview.toPlainText()
    assert "Regional Prompts:" in visible
    assert "512 × 512" in visible and "768 × 768" in visible
    assert "Review Regional Prompts" in visible and "remove all regions" in visible
    assert "private region description" not in visible
    dialog.prompts.setChecked(True)
    assert "recipe global" in dialog.preview.toPlainText()
    assert "Review Regional Prompts" in dialog.preview.toPlainText()
    assert dialog.selected_plan.target_context["regional_prompt"] == spec
