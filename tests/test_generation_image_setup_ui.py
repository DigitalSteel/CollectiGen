"""Synthetic image-evidence setup choices; no user image or runtime is read."""
import time
from types import SimpleNamespace
from unittest.mock import Mock

from PIL import Image
from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QMessageBox

from core.annotation import GenerationRecord, GenerationResource
from qt_app.generation_image_setup_dialog import ImageGenerationSetupDialog, _SavedTextPartDialog


def _records():
    checkpoint = GenerationResource(id="checkpoint", role="checkpoint",
        name="portrait.safetensors", hashes={"sha256": "a" * 64}, compatibility=["SDXL"])
    lora = GenerationResource(id="lora", role="lora", name="eyes.safetensors",
        hashes={"sha256": "b" * 64}, weights={"model": .7, "text_encoder": .4})
    return (GenerationRecord(model="portrait.safetensors", model_hash="a" * 64,
                             resources=[checkpoint, lora], positive_prompt="whole original prompt",
                             steps=24, width=832, height=1216, raw="PRIVATE_RAW_SENTINEL"),)


def _fragments():
    return ({"id": "tag-1", "text": "blue eyes", "group": "prompt_fragment", "reviewed": True},
            {"id": "description-1", "text": "rainy street", "group": "prompt_fragment", "reviewed": True},
            {"id": "pending", "text": "unreviewed claim", "group": "prompt_fragment", "reviewed": False})


def _click_scrolled(dialog, widget):
    scroll = dialog.models_scroll if dialog.models_scroll.isAncestorOf(widget) else dialog.scroll
    dialog.task_tabs.setCurrentWidget(scroll)
    scroll.ensureWidgetVisible(widget, 0, 24)
    QApplication.processEvents()
    assert widget.isVisible() and widget.isEnabled()
    QTest.mouseClick(widget, Qt.LeftButton)


def test_image_setup_source_preview_keeps_content_safety_and_stale_guard(
        qt_test_scope, monkeypatch, tmp_path):
    import qt_app.generation_image_setup_dialog as module

    source = tmp_path / "synthetic.png"
    Image.new("RGB", (80, 50), "blue").save(source)
    policy = SimpleNamespace(preview_state=lambda _path, **_kwargs: {
        "rating": "adult", "basis": "Synthetic policy", "checking": False,
        "requires_blur": True, "blurred": True,
    })
    monkeypatch.setattr(module, "content_safety_policy", lambda: policy)
    identity = {"source": "synthetic"}
    current = {"identity": identity}
    dialog = qt_test_scope.show(ImageGenerationSetupDialog(
        (), (), suggestion_source=source, source_identity=identity,
        source_current_provider=lambda: current["identity"],
    ), size=(900, 760))
    deadline = time.monotonic() + 5
    while dialog._source_preview_task is not None and time.monotonic() < deadline:
        qt_test_scope.app.processEvents()
        time.sleep(.01)
    assert dialog._source_preview_task is None
    assert dialog.source_preview.path == source
    assert not dialog.source_preview.viewer._source.isNull()
    assert dialog.source_preview.viewer.image_label.graphicsEffect() is not None
    assert dialog.source_preview.reveal_button.isVisible()
    dialog.reject()

    current["identity"] = {"source": "changed"}
    stale = qt_test_scope.show(ImageGenerationSetupDialog(
        (), (), suggestion_source=source, source_identity=identity,
        source_current_provider=lambda: current["identity"],
    ), size=(900, 760))
    deadline = time.monotonic() + 5
    while stale._source_preview_task is not None and time.monotonic() < deadline:
        qt_test_scope.app.processEvents()
        time.sleep(.01)
    assert stale._source_preview_task is None
    assert stale.source_preview.viewer._source.isNull()
    assert "changed" in stale.source_preview_note.text()
    stale.reject()


def test_saved_description_can_be_trimmed_into_character_part_without_duplicate(qt_test_scope):
    dialog = qt_test_scope.show(ImageGenerationSetupDialog((), _fragments()), size=(850, 720))
    dialog.name.setText("Blue-eyed portrait")
    row = dialog.text_tree.topLevelItem(1)
    row.setCheckState(0, Qt.Checked)
    dialog.text_tree.setCurrentItem(row)
    assert dialog.edit_saved_text_button.isEnabled()

    def edit_copy():
        editor = QApplication.activeModalWidget()
        assert isinstance(editor, _SavedTextPartDialog)
        assert editor.edited_text.toPlainText() == "rainy street"
        editor.edited_text.setPlainText("blue-eyed character")
        editor.purpose.setCurrentIndex(0)
        QTest.mouseClick(editor.use_button, Qt.LeftButton)

    QTimer.singleShot(0, edit_copy)
    QTest.mouseClick(dialog.edit_saved_text_button, Qt.LeftButton)
    assert row.checkState(0) == Qt.Unchecked
    assert row.data(0, Qt.UserRole) == "rainy street"
    assert dialog.part_checks["character"].isChecked()
    assert "unchanged" in dialog.saved_text_status.text()
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.recipe["prompt_parts"] == [{"kind": "character", "text": "blue-eyed character"}]
    assert "rainy street" not in str(dialog.recipe)


def test_saved_text_cancel_and_declined_replacement_keep_choices(qt_test_scope, monkeypatch):
    dialog = qt_test_scope.show(ImageGenerationSetupDialog((), _fragments()), size=(850, 720))
    row = dialog.text_tree.topLevelItem(0)
    row.setCheckState(0, Qt.Checked)
    dialog.text_tree.setCurrentItem(row)
    dialog.part_fields["character"].setText("existing character")
    dialog.part_checks["character"].setChecked(True)

    def cancel_copy():
        editor = QApplication.activeModalWidget()
        assert isinstance(editor, _SavedTextPartDialog)
        QTest.mouseClick(editor.buttons.button(QDialogButtonBox.Cancel), Qt.LeftButton)

    QTimer.singleShot(0, cancel_copy)
    QTest.mouseClick(dialog.edit_saved_text_button, Qt.LeftButton)
    assert row.checkState(0) == Qt.Checked
    assert dialog.part_fields["character"].text() == "existing character"

    monkeypatch.setattr(QMessageBox, "question", lambda *_args: QMessageBox.Cancel)
    def edit_copy():
        editor = QApplication.activeModalWidget()
        assert isinstance(editor, _SavedTextPartDialog)
        editor.edited_text.setPlainText("new character")
        QTest.mouseClick(editor.use_button, Qt.LeftButton)
    QTimer.singleShot(0, edit_copy)
    QTest.mouseClick(dialog.edit_saved_text_button, Qt.LeftButton)
    assert row.checkState(0) == Qt.Checked
    assert dialog.part_fields["character"].text() == "existing character"


def test_image_setup_requires_explicit_text_and_review_before_saving(qt_test_scope):
    dialog = qt_test_scope.show(ImageGenerationSetupDialog(_records(), _fragments()), size=(850, 720))
    assert dialog.record_choice.currentData() == 0
    assert not any(choice.isChecked() for choice in (
        dialog.include_model, dialog.include_sampling,
        dialog.include_prompt, dialog.include_negative,
    ))
    assert [dialog.task_tabs.tabText(index) for index in range(dialog.task_tabs.count())] == [
        "Prompt Text", "Image Suggestions", "Models & Settings",
    ]
    assert dialog.review_button.mapTo(dialog, QPoint(0, 0)).y() > dialog.task_tabs.geometry().bottom()
    assert dialog.text_tree.topLevelItemCount() == 2
    assert not dialog.save_button.isEnabled()
    assert not dialog.exact.isVisible()
    assert dialog.exact_toggle.isHidden()
    assert dialog.task_tabs.currentWidget() is dialog.scroll
    dialog.name.setText("Blue eyes in rain")
    _click_scrolled(dialog, dialog.include_model)
    dialog.text_tree.topLevelItem(0).setCheckState(0, Qt.Checked)
    assert not dialog.save_button.isEnabled()
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.save_button.isEnabled()
    assert dialog.exact_toggle.isVisible()
    assert dialog.recipe["settings"]["model_hash"] == "a" * 64
    assert "width" not in dialog.recipe["settings"]
    assert "steps" not in dialog.recipe["settings"]
    assert [item["role"] for item in dialog.recipe["resources"]] == ["checkpoint", "lora"]
    assert dialog.recipe["prompts"]["positive_prompt"] == "blue eyes"
    assert "whole original prompt" not in str(dialog.recipe)
    assert "PRIVATE_RAW_SENTINEL" not in str(dialog.recipe)
    dialog.text_tree.topLevelItem(1).setCheckState(0, Qt.Checked)
    assert not dialog.save_button.isEnabled()
    assert dialog.exact_toggle.isHidden()
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.recipe["prompts"]["positive_prompt"] == "blue eyes, rainy street"
    assert dialog.exact_toggle.isVisible()
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert dialog.result_payload() == dialog.recipe


def test_image_setup_multiple_records_need_explicit_choice_and_cancel_is_inert(qt_test_scope):
    records = _records() + (GenerationRecord(model="other.safetensors", steps=30),)
    dialog = qt_test_scope.show(ImageGenerationSetupDialog(records, _fragments()), size=(850, 720))
    assert dialog.record_choice.currentData() is None
    assert not dialog.include_model.isEnabled()
    dialog.name.setText("Text only")
    dialog.text_tree.topLevelItem(0).setCheckState(0, Qt.Checked)
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.recipe["settings"] == {}
    assert "resources" not in dialog.recipe
    dialog.record_choice.setCurrentIndex(2)
    assert not dialog.save_button.isEnabled()
    assert not dialog.include_sampling.isChecked()
    dialog.reject()
    assert dialog.result_payload() is None


def test_image_setup_discloses_individual_recorded_loras_without_default_clutter(qt_test_scope):
    source = _records()[0]
    outfit = GenerationResource(id="outfit", role="lora", name="outfit.safetensors",
        hashes={"sha256": "c" * 64}, weights={"model": .6})
    record = GenerationRecord.from_dict(source.to_dict())
    record.resources.append(outfit)
    dialog = qt_test_scope.show(ImageGenerationSetupDialog((record,), ()), size=(850, 720))
    assert not dialog.edit_saved_text_button.isVisible()
    assert not dialog.lora_toggle.isVisible()
    assert not dialog.lora_tree.isVisible()
    dialog.name.setText("Eyes, not outfit")
    _click_scrolled(dialog, dialog.include_model)
    assert dialog.lora_toggle.isVisible()
    QTest.mouseClick(dialog.lora_toggle, Qt.LeftButton)
    assert dialog.lora_tree.isVisible()
    assert dialog.lora_tree.topLevelItemCount() == 2
    assert "model 0.7" in dialog.lora_tree.topLevelItem(0).text(2)
    dialog.lora_tree.topLevelItem(1).setCheckState(0, Qt.Unchecked)
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.save_button.isEnabled()
    assert [row["id"] for row in dialog.recipe["resources"]] == ["checkpoint", "lora"]
    assert all(row["id"] != "outfit" for row in dialog.recipe["resources"])
    dialog.reject()
    assert dialog.result_payload() is None


def test_image_setup_expert_omits_recorded_components_and_chooses_registered_ones(
    qt_test_scope, monkeypatch,
):
    from qt_app import generation_workflow, model_selector_dialog

    record = GenerationRecord.from_dict(_records()[0].to_dict())
    record.resources.append(GenerationResource(
        id="recorded-vae", role="vae", name="old-vae.safetensors",
        hashes={"sha256": "c" * 64}, compatibility=["SDXL"],
    ))
    choices = iter(("new-checkpoint", "new-lora"))
    selected = {
        "new-checkpoint": GenerationResource(
            id="new-checkpoint", role="checkpoint", name="chosen-base.safetensors",
            hashes={"sha256": "d" * 64}, compatibility=["SDXL"],
        ),
        "new-lora": GenerationResource(
            id="new-lora", role="lora", name="chosen-style.safetensors",
            hashes={"sha256": "e" * 64}, compatibility=["SDXL"],
        ),
    }
    class Selector:
        def __init__(self, *_args, **kwargs):
            key = next(choices)
            self.selected_resource_id = key
            self.selected_role = selected[key].role
            self.selected_family = "SDXL"
            assert kwargs["role"] == self.selected_role
        def exec(self): return QDialog.Accepted
    monkeypatch.setattr(model_selector_dialog, "ModelSelectorDialog", Selector)
    monkeypatch.setattr(generation_workflow, "_registered_resource_with_label",
        lambda _registry, resource_id, **_kwargs: (selected[resource_id], resource_id))
    dialog = qt_test_scope.show(ImageGenerationSetupDialog(
        (record,), _fragments(), registry=object()), size=(900, 760))
    assert not dialog.resource_panel.isVisible()
    dialog.name.setText("Keep eyes with new base")
    _click_scrolled(dialog, dialog.include_model)
    dialog.text_tree.topLevelItem(0).setCheckState(0, Qt.Checked)
    _click_scrolled(dialog, dialog.resource_toggle)
    assert dialog.recorded_resource_tree.topLevelItemCount() == 2
    _click_scrolled(dialog, dialog.choose_checkpoint)
    _click_scrolled(dialog, dialog.add_lora)
    assert dialog.recorded_resource_tree.topLevelItem(0).checkState(0) == Qt.Unchecked
    dialog.recorded_resource_tree.topLevelItem(1).setCheckState(0, Qt.Unchecked)
    added_lora = dialog.chosen_resource_tree.topLevelItem(1)
    dialog.chosen_resource_tree.itemWidget(added_lora, 2).setValue(.8)
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.save_button.isEnabled(), dialog.review_status.text()
    assert dialog.recipe["schema_version"] == 3
    assert dialog.recipe["settings"]["model_hash"] == "d" * 64
    assert [row["id"] for row in dialog.recipe["resources"]] == [
        "lora", "new-checkpoint", "new-lora",
    ]
    assert dialog.recipe["resources"][-1]["weights"]["model"] == .8
    assert "vae" not in dialog.recipe["settings"]
    assert "Recorded exact components kept: 1" in dialog.review_status.text()


def test_image_setup_can_choose_exact_model_without_recorded_generator(qt_test_scope, monkeypatch):
    from qt_app import generation_workflow, model_selector_dialog

    checkpoint = GenerationResource(
        id="chosen-checkpoint", role="checkpoint", name="chosen-base.safetensors",
        hashes={"sha256": "f" * 64}, compatibility=["SDXL"],
    )
    class Selector:
        def __init__(self, *_args, **kwargs):
            assert kwargs["role"] == "checkpoint"
            self.selected_resource_id = checkpoint.id
            self.selected_role = checkpoint.role
            self.selected_family = "SDXL"
        def exec(self): return QDialog.Accepted
    monkeypatch.setattr(model_selector_dialog, "ModelSelectorDialog", Selector)
    monkeypatch.setattr(generation_workflow, "_registered_resource_with_label",
        lambda *_args, **_kwargs: (checkpoint, "Chosen base"))
    dialog = qt_test_scope.show(ImageGenerationSetupDialog(
        (), _fragments(), registry=object()), size=(900, 760))
    dialog.name.setText("Blue eyes, chosen model")
    assert not dialog.include_model.isEnabled()
    dialog.text_tree.topLevelItem(0).setCheckState(0, Qt.Checked)
    _click_scrolled(dialog, dialog.resource_toggle)
    _click_scrolled(dialog, dialog.choose_checkpoint)
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.save_button.isEnabled(), dialog.review_status.text()
    assert dialog.recipe["schema_version"] == 3
    assert dialog.recipe["settings"] == {"model": "", "model_hash": "f" * 64}
    assert [row["id"] for row in dialog.recipe["resources"]] == ["chosen-checkpoint"]


def test_image_setup_unusable_recorded_strength_does_not_break_review(qt_test_scope):
    record = GenerationRecord.from_dict(_records()[0].to_dict())
    record.resources[1].weights = {"model": "not-a-number"}
    dialog = qt_test_scope.show(ImageGenerationSetupDialog((record,), ()), size=(850, 720))
    dialog.name.setText("Bad recorded strength")
    _click_scrolled(dialog, dialog.include_model)
    _click_scrolled(dialog, dialog.lora_toggle)
    assert "unusable recorded value" in dialog.lora_tree.topLevelItem(0).text(2)
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert not dialog.save_button.isEnabled()
    assert dialog.review_status.text()
    dialog.lora_tree.topLevelItem(0).setCheckState(0, Qt.Unchecked)
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.save_button.isEnabled()
    assert [row["role"] for row in dialog.recipe["resources"]] == ["checkpoint"]


def test_swarm_image_setup_shows_and_saves_explicit_zero_encoder_strength(qt_test_scope):
    from core.generation_metadata import parse_generation_payload

    record = parse_generation_payload({"sui_image_params": {
        "loras": ["eyes"], "loraweights": [.7], "loratencweights": [0],
        "lorahashes": {"eyes": "b" * 64},
    }}, source_field="Comment")
    original = record.to_dict()
    dialog = qt_test_scope.show(ImageGenerationSetupDialog((record,), ()), size=(850, 720))
    dialog.name.setText("Swarm image detail")
    _click_scrolled(dialog, dialog.include_model)
    _click_scrolled(dialog, dialog.lora_toggle)
    row = dialog.lora_tree.topLevelItem(0)
    assert row.text(2) == "model 0.7, text encoder 0"
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.save_button.isEnabled(), dialog.review_status.text()
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert dialog.result_payload()["resources"][0]["weights"] == {"model": .7, "text_encoder": 0}
    assert record.to_dict() == original


def test_image_setup_strength_override_requires_explicit_change_and_reviews_before_after(qt_test_scope):
    record = GenerationRecord.from_dict(_records()[0].to_dict())
    record.resources[1].weights = {"model": .123456789, "text_encoder": .4}
    dialog = qt_test_scope.show(ImageGenerationSetupDialog((record,), ()), size=(850, 720))
    dialog.name.setText("Eye detail")
    assert not dialog.reset_lora_strengths.isVisible()
    _click_scrolled(dialog, dialog.include_model)
    _click_scrolled(dialog, dialog.lora_toggle)
    controls = dialog._lora_strength_controls[1]
    assert not controls["model"][0].isChecked()
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.recipe["resources"][1]["weights"]["model"] == .123456789
    QTest.mouseClick(controls["model"][0], Qt.LeftButton)
    assert not dialog.save_button.isEnabled()
    assert dialog.reset_lora_strengths.isVisible()
    _click_scrolled(dialog, dialog.lora_toggle)
    assert not dialog.reset_lora_strengths.isVisible()
    QTest.mouseClick(dialog.lora_toggle, Qt.LeftButton)
    assert dialog.reset_lora_strengths.isVisible()
    controls["model"][1].setValue(.85)
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.recipe["resources"][1]["weights"] == {"model": .85, "text_encoder": .4}
    assert "0.123456789 → 0.85" in dialog.strength_review.text()
    assert "authored_strength_changes" in dialog.exact.toPlainText()
    QTest.mouseClick(dialog.reset_lora_strengths, Qt.LeftButton)
    assert not dialog.save_button.isEnabled()
    assert not dialog.reset_lora_strengths.isVisible()
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.recipe["resources"][1]["weights"]["model"] == .123456789


def test_image_setup_bad_recorded_strength_can_be_corrected_without_changing_source(qt_test_scope):
    record = GenerationRecord.from_dict(_records()[0].to_dict())
    record.resources[1].weights = {"model": "invalid"}
    dialog = qt_test_scope.show(ImageGenerationSetupDialog((record,), ()), size=(850, 720))
    dialog.name.setText("Corrected eyes")
    _click_scrolled(dialog, dialog.include_model)
    _click_scrolled(dialog, dialog.lora_toggle)
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert not dialog.save_button.isEnabled()
    controls = dialog._lora_strength_controls[1]
    QTest.mouseClick(controls["model"][0], Qt.LeftButton)
    controls["model"][1].setValue(.8)
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.save_button.isEnabled()
    assert dialog.recipe["resources"][1]["weights"] == {"model": .8}
    assert "Unusable recorded value → 0.8" in dialog.strength_review.text()
    assert record.resources[1].weights == {"model": "invalid"}


def test_image_setup_record_switch_clears_only_unsaved_strength_changes(qt_test_scope):
    records = _records() + (GenerationRecord(model="other.safetensors", steps=30),)
    dialog = qt_test_scope.show(ImageGenerationSetupDialog(records, _fragments()), size=(850, 720))
    dialog.record_choice.setCurrentIndex(1)
    _click_scrolled(dialog, dialog.include_model)
    _click_scrolled(dialog, dialog.lora_toggle)
    first = dialog._lora_strength_controls[1]["model"]
    QTest.mouseClick(first[0], Qt.LeftButton)
    first[1].setValue(.85)
    assert dialog._selected_lora_weight_overrides() == {1: {"model": .85}}
    dialog.record_choice.setCurrentIndex(2)
    assert dialog._selected_lora_weight_overrides() == {}
    assert not dialog.reset_lora_strengths.isVisible()
    dialog.record_choice.setCurrentIndex(1)
    assert dialog._selected_lora_weight_overrides() == {}
    assert records[0].resources[1].weights == {"model": .7, "text_encoder": .4}


def test_image_setup_keeps_ai_caption_unselected_until_user_edits_and_checks_part(qt_test_scope):
    dialog = qt_test_scope.show(ImageGenerationSetupDialog(_records(), _fragments()), size=(850, 720))
    assert not dialog.parts_panel.isVisible()
    assert not dialog.suggest_button.isEnabled()  # No image path or job was supplied in this component test.
    dialog.name.setText("Pose idea")
    dialog._suggestion_task = object()
    candidate = SimpleNamespace(
        kind="other", text="A character stands beneath a tree.",
        source_label="Local AI suggestion (uncertain)", model_id="synthetic/captioner",
    )
    dialog._suggestion_complete(dialog._suggestion_task,
        SimpleNamespace(proposals=(candidate,), notes=("Unclassified local caption",)))
    assert dialog.parts_panel.isVisible()
    assert dialog.part_fields["other"].toPlainText() == ""
    assert dialog.suggestion_review.isVisible()
    assert dialog.suggestion_text.toPlainText() == candidate.text
    assert "Local AI suggestion (uncertain)" in dialog.suggestion_candidate_source.text()
    assert not dialog.part_checks["other"].isChecked()
    assert "uncertain local suggestion" in dialog.suggestion_status.text()
    assert dialog.suggestion_source_toggle.isVisible()
    assert not dialog.suggestion_source_detail.isVisible()
    QTest.mouseClick(dialog.suggestion_source_toggle, Qt.LeftButton)
    assert dialog.suggestion_source_detail.isVisible()
    assert "synthetic/captioner" in dialog.suggestion_source_detail.text()
    assert "not the image's generating model" in dialog.suggestion_source_detail.text()
    dialog.suggestion_target.setCurrentIndex(dialog.suggestion_target.findData("pose"))
    dialog.suggestion_text.setPlainText("standing beneath a tree")
    dialog.use_suggestion_button.click()
    assert dialog.part_checks["pose"].isChecked()
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.recipe["schema_version"] == 3
    assert "chosen prompt text" in dialog.review_status.text()
    assert dialog.recipe["prompt_parts"] == [{"kind": "pose", "text": "standing beneath a tree"}]
    assert candidate.text not in str(dialog.recipe)


def test_image_setup_manual_prompt_editor_is_one_disclosure_from_default(qt_test_scope):
    dialog = qt_test_scope.show(ImageGenerationSetupDialog(_records(), _fragments()), size=(850, 720))
    assert not dialog.parts_panel.isVisible()
    assert not dialog.manual_parts_panel.isVisible()
    assert dialog.manual_parts_toggle.isVisible()
    dialog.name.setText("Manual image idea")
    dialog.manual_parts_toggle.click()
    assert dialog.manual_parts_panel.isVisible()
    dialog.part_fields["style"].setText("soft watercolor")
    dialog.part_checks["style"].setChecked(True)
    dialog.review_button.click()
    assert dialog.recipe["prompt_parts"] == [{"kind": "style", "text": "soft watercolor"}]
    assert not dialog.parts_panel.isVisible()


def test_image_setup_limits_caption_only_model_to_general_goal(qt_test_scope):
    from core.ai_interrogation import FLORENCE2_MODEL, JOYCAPTION_MODEL
    settings = SimpleNamespace(plain_language_model=FLORENCE2_MODEL)
    dialog = qt_test_scope.show(ImageGenerationSetupDialog((), (), settings=settings), size=(850, 720))
    assert dialog.suggestion_goal.count() == 1
    assert dialog.suggestion_goal.currentData() == ("other",)
    settings.plain_language_model = JOYCAPTION_MODEL
    dialog.refresh_suggestion_goals()
    assert dialog.suggestion_goal.count() == 6
    assert dialog.suggestion_goal.currentData() == ("other",)


def test_image_setup_retry_keeps_authored_text_and_separate_candidates(qt_test_scope, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    dialog = qt_test_scope.show(ImageGenerationSetupDialog(_records(), _fragments()), size=(850, 720))
    dialog.name.setText("Retained character")
    dialog.part_fields["character"].setText("my authored character")
    dialog.part_checks["character"].setChecked(True)
    first = object(); dialog._suggestion_task = first
    dialog._suggestion_complete(first, SimpleNamespace(proposals=(SimpleNamespace(
        kind="character", text="uncertain blue coat", source_label="Local AI suggestion (uncertain)",
        model_id="synthetic/joy"),), notes=()))
    assert dialog.part_fields["character"].text() == "my authored character"
    assert dialog.suggestion_choice.count() == 1
    dialog.suggestion_text.setPlainText("edited blue coat")
    second = object(); dialog._suggestion_task = second
    dialog._suggestion_complete(second, SimpleNamespace(proposals=(SimpleNamespace(
        kind="scene", text="rainy street", source_label="Local AI suggestion (uncertain)",
        model_id="synthetic/joy"),), notes=()))
    assert dialog.suggestion_choice.count() == 2
    dialog.suggestion_choice.setCurrentIndex(0)
    assert dialog.suggestion_text.toPlainText() == "edited blue coat"
    monkeypatch.setattr(QMessageBox, "question", lambda *_args, **_kwargs: QMessageBox.Cancel)
    dialog.use_suggestion_button.click()
    assert dialog.part_fields["character"].text() == "my authored character"
    monkeypatch.setattr(QMessageBox, "question", lambda *_args, **_kwargs: QMessageBox.Yes)
    dialog.use_suggestion_button.click()
    assert dialog.part_fields["character"].text() == "edited blue coat"
    dialog.suggestion_choice.setCurrentIndex(1)
    dialog.discard_suggestion_button.click()
    assert dialog.suggestion_choice.count() == 1
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.recipe["prompt_parts"] == [{"kind": "character", "text": "edited blue coat"}]


def test_image_setup_suggestion_failure_and_cancel_keep_authored_parts(qt_test_scope):
    dialog = qt_test_scope.show(ImageGenerationSetupDialog((), ()), size=(850, 720))
    dialog.part_fields["style"].setText("watercolor")
    dialog.part_checks["style"].setChecked(True)
    active = Mock()
    dialog._suggestion_task = active
    dialog._suggestion_failed(active, "Synthetic model unavailable")
    assert "Synthetic model unavailable" in dialog.suggestion_status.text()
    assert dialog._selected_parts() == ({"kind": "style", "text": "watercolor"},)
    dialog._suggestion_task = active
    dialog.reject()
    active.cancel.assert_called_once_with()
    assert dialog.result_payload() is None
