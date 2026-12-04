"""Synthetic local Swarm preset to reviewed canonical setup UI."""
import json
import os
from pathlib import Path
from types import SimpleNamespace

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog

from core.annotation import GenerationResource
from core.generation_recipes import load_recipe
from core.generation_saved_work import read_recipe_import_evidence
from qt_app import swarm_setup_file_dialog as module


class _Jobs:
    def __init__(self):
        self.calls = 0

    def submit_observed(self, _name, call, listener, **_kwargs):
        self.calls += 1
        job = SimpleNamespace(id=f"job-{self.calls}", state="queued", result=None,
                              error="", cancel_requested=False, update=lambda *_args: None)
        try:
            job.result = call(job)
            job.state = "complete"
        except Exception as exc:
            job.error = str(exc)
            job.state = "failed"
        listener(job)
        return job, ""


def _file(tmp_path, *, prompt="silver hair", steps="24"):
    path = tmp_path / "swarm-presets.json"
    payload = {"Portrait Style": {
        "title": "Portrait Style", "description": "Synthetic public fixture",
        "param_map": {"prompt": prompt, "negativeprompt": "", "steps": steps,
                      "cfgscale": "4.5", "seed": "123", "model": "some-model.safetensors"},
    }}
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _composition_file(tmp_path):
    path = tmp_path / "swarm-presets.json"
    path.write_text(json.dumps({
        "Character": {"title": "Character", "param_map": {
            "prompt": "silver hair", "negativeprompt": "blur", "steps": "24",
            "model": "unverified-model.safetensors",
        }},
        "Style": {"title": "Style", "param_map": {
            "prompt": "cinematic lighting", "negativeprompt": "", "steps": "30",
            "loras": "unverified-style-lora",
        }},
    }), encoding="utf-8")
    return path


def _show(qt_test_scope, tmp_path, monkeypatch, path, *, registry=None):
    monkeypatch.setattr(module.QFileDialog, "getOpenFileName",
                        lambda *_args, **_kwargs: (str(path), "JSON"))
    dialog = qt_test_scope.show(module.SwarmSetupFileDialog(
        _Jobs(), tmp_path / "generation", registry=registry, parent=None,
    ), size=(960, 800))
    QTest.mouseClick(dialog.choose_file_button, Qt.LeftButton)
    assert dialog.preset_choice.isVisible()
    dialog.preset_choice.setCurrentIndex(1)
    return dialog


def _click_tab(dialog, scroll):
    index = dialog.task_tabs.indexOf(scroll)
    QTest.mouseClick(dialog.task_tabs.tabBar(), Qt.LeftButton,
                     pos=dialog.task_tabs.tabBar().tabRect(index).center())
    assert dialog.task_tabs.currentWidget() is scroll


def _click_scrolled_control(dialog, control):
    """Exercise the visible action after navigating to its named section."""
    scroll = next(scroll for scroll in (dialog.source_scroll, dialog.match_scroll,
                                       dialog.setup_scroll) if scroll.isAncestorOf(control))
    _click_tab(dialog, scroll)
    scroll.ensureWidgetVisible(control)
    QApplication.processEvents()
    assert control.isVisible()
    QTest.mouseClick(control, Qt.LeftButton)


def test_source_details_show_ordered_loras_and_inherited_strength(qt_test_scope, tmp_path, monkeypatch):
    path = _file(tmp_path)
    payload = json.loads(path.read_bytes())
    payload["Portrait Style"]["param_map"].update(loras="style-b, style-a", loraweights="0.4, -0.2")
    path.write_text(json.dumps(payload), encoding="utf-8")
    dialog = _show(qt_test_scope, tmp_path, monkeypatch, path)
    _click_scrolled_control(dialog, dialog.details_toggle)
    assert dialog.source_details.isVisible()
    details = dialog.source_details.toPlainText()
    assert "No LoRA is added to the setup by this preview" in details
    assert details.index("style-b · model 0.4 · text encoder 0.4") < details.index(
        "style-a · model -0.2 · text encoder -0.2")
    assert details.count("inherits model strength") == 2


def test_lora_precision_holds_before_matching_but_other_setup_choices_remain_available(
        qt_test_scope, tmp_path, monkeypatch):
    path = _file(tmp_path)
    payload = json.loads(path.read_bytes())
    payload["Portrait Style"]["param_map"].update(loras="style-b", loraweights="0.4001")
    path.write_text(json.dumps(payload), encoding="utf-8")
    dialog = _show(qt_test_scope, tmp_path, monkeypatch, path, registry=object())
    _click_scrolled_control(dialog, dialog.details_toggle)
    assert "three decimal places" in dialog.source_details.toPlainText()
    _click_scrolled_control(dialog, dialog.use_preset_button)
    _click_tab(dialog, dialog.match_scroll)
    assert not dialog.match_loras.isVisible()
    assert dialog._resource_reference_rows["model"][2].isVisible()
    assert dialog.part_fields["other"].text() == "silver hair"


def test_match_source_loras_cancels_then_saves_order_and_strengths(qt_test_scope, tmp_path, monkeypatch):
    path = _file(tmp_path)
    payload = json.loads(path.read_bytes())
    payload["Portrait Style"]["param_map"] = {"loras": "style-b, style-a", "loraweights": "0.4, -0.2",
                                              "loratencweights": "0, 0.7"}
    path.write_text(json.dumps(payload), encoding="utf-8")
    original = path.read_bytes()
    rows = [{"id": f"sha256:{char * 64}", "role": "lora", "name": "Similar style",
             "hashes": {"sha256": char * 64}, "weights": {}, "provenance": {}}
            for char in "ba"]
    choices = iter((rows[0], None, rows[0], rows[1]))
    titles = []

    def choose(_parent, _registry, _jobs, role, *, title, **_kwargs):
        assert role == "lora"
        titles.append(title)
        return next(choices)

    monkeypatch.setattr(module, "choose_registered_setup_resource", choose)
    dialog = _show(qt_test_scope, tmp_path, monkeypatch, path, registry=object())
    _click_scrolled_control(dialog, dialog.use_preset_button)
    _click_scrolled_control(dialog, dialog.match_loras)
    assert dialog.resource_tree.topLevelItemCount() == 0
    _click_scrolled_control(dialog, dialog.match_loras)
    assert [title.rsplit(" ", 1)[-1] for title in titles] == ["style-b", "style-a"] * 2
    _click_tab(dialog, dialog.setup_scroll)
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.save_button.isEnabled(), dialog.status.text()
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert dialog.saved_path, dialog.status.text()
    saved = load_recipe(dialog.saved_path)
    assert [(row["id"], row["weights"]) for row in saved["resources"]] == [
        (rows[0]["id"], {"model": .4, "text_encoder": 0}),
        (rows[1]["id"], {"model": -.2, "text_encoder": .7}),
    ]
    evidence = read_recipe_import_evidence(tmp_path / "generation", dialog.saved_path)["import"]
    assert [row["name"] for row in evidence["resolved_loras"]] == ["style-b", "style-a"]
    assert path.read_bytes() == original


def test_source_model_review_uses_exact_picker_and_saves_only_checked_match(
        qt_test_scope, tmp_path, monkeypatch):
    from qt_app import generation_workflow, model_selector_dialog

    path = _file(tmp_path)
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["Portrait Style"]["param_map"]["vae"] = "source-vae.safetensors"
    path.write_text(json.dumps(payload), encoding="utf-8")
    resources = {
        "checkpoint": GenerationResource(id="sha256:" + "a" * 64, role="checkpoint",
            name="Registered checkpoint", hashes={"sha256": "a" * 64}, compatibility=["SDXL"]),
        "vae": GenerationResource(id="sha256:" + "b" * 64, role="vae",
            name="Registered VAE", hashes={"sha256": "b" * 64}, compatibility=["SDXL"]),
    }
    attempts = []
    class Selector:
        def __init__(self, *_args, **kwargs):
            self.role = kwargs["role"]
            self.selected_resource_id = resources[self.role].id
            self.selected_role = self.role
            self.selected_family = "SDXL"
        def exec(self):
            attempts.append(self.role)
            return QDialog.Rejected if len(attempts) == 1 else QDialog.Accepted
    monkeypatch.setattr(model_selector_dialog, "ModelSelectorDialog", Selector)
    monkeypatch.setattr(generation_workflow, "_registered_resource_with_label",
                        lambda _registry, resource_id, **_kwargs: next(
                            (resource, resource.name) for resource in resources.values()
                            if resource.id == resource_id))
    dialog = _show(qt_test_scope, tmp_path, monkeypatch, path, registry=object())
    QTest.mouseClick(dialog.use_preset_button, Qt.LeftButton)
    _click_tab(dialog, dialog.match_scroll)
    assert dialog.source_resource_group.isVisible()
    scroll = dialog.match_scroll
    model_button = dialog._resource_reference_rows["model"][2]
    scroll.ensureWidgetVisible(model_button)
    QTest.mouseClick(model_button, Qt.LeftButton)
    assert not dialog._resource_choices and dialog.resource_tree.topLevelItemCount() == 0
    scroll.ensureWidgetVisible(model_button)
    QTest.mouseClick(model_button, Qt.LeftButton)
    vae_button = dialog._resource_reference_rows["vae"][2]
    scroll.ensureWidgetVisible(vae_button)
    QTest.mouseClick(vae_button, Qt.LeftButton)
    assert attempts == ["checkpoint", "checkpoint", "vae"]
    assert dialog.resource_tree.topLevelItemCount() == 2
    assert "main model, VAE" in dialog.source_resource_status.text()
    dialog.resource_tree.topLevelItem(1).setCheckState(0, Qt.Unchecked)
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.save_button.isEnabled(), dialog.status.text()
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert dialog.saved_path is not None, dialog.status.text()
    recipe = load_recipe(dialog.saved_path)
    assert [row["role"] for row in recipe["resources"]] == ["checkpoint"]
    evidence = read_recipe_import_evidence(tmp_path / "generation", dialog.saved_path)["import"]
    assert evidence["resolved_resources"] == [{
        "field": "model", "source_value": "some-model.safetensors",
        "role": "checkpoint", "resource_id": resources["checkpoint"].id,
        "sha256": "a" * 64,
    }]
    assert any(row["field"] == "vae" for row in evidence["held_fields"])


def test_composed_source_conflicts_require_source_then_exact_choice(
        qt_test_scope, tmp_path, monkeypatch):
    from qt_app import generation_workflow, model_selector_dialog

    path = _composition_file(tmp_path)
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["Character"]["param_map"]["vae"] = "same-vae.safetensors"
    payload["Style"]["param_map"].update({
        "model": "other-model.safetensors", "vae": "same-vae.safetensors"})
    path.write_text(json.dumps(payload), encoding="utf-8")
    resources = {
        role: GenerationResource(id="sha256:" + digest * 64, role=role,
            name=f"Exact {role}", hashes={"sha256": digest * 64}, compatibility=["SDXL"])
        for role, digest in (("checkpoint", "a"), ("vae", "b"))
    }
    class Selector:
        def __init__(self, *_args, **kwargs):
            self.role = kwargs["role"]
            self.selected_resource_id = resources[self.role].id
            self.selected_role = self.role
            self.selected_family = "SDXL"
        def exec(self):
            return QDialog.Accepted
    monkeypatch.setattr(model_selector_dialog, "ModelSelectorDialog", Selector)
    monkeypatch.setattr(generation_workflow, "_registered_resource_with_label",
                        lambda _registry, resource_id, **_kwargs: next(
                            (resource, resource.name) for resource in resources.values()
                            if resource.id == resource_id))
    dialog = _show(qt_test_scope, tmp_path, monkeypatch, path, registry=object())
    QTest.mouseClick(dialog.compose_toggle, Qt.LeftButton)
    QTest.mouseClick(dialog.add_block_button, Qt.LeftButton)
    dialog.preset_choice.setCurrentIndex(2)
    QTest.mouseClick(dialog.add_block_button, Qt.LeftButton)
    for field in ("negative_prompt", "steps"):
        control = dialog._conflict_controls[field]
        control.setCurrentIndex(1)
    _click_scrolled_control(dialog, dialog.use_composition_button)
    _click_tab(dialog, dialog.match_scroll)
    assert dialog.source_resource_group.isVisible()
    model_source = dialog._resource_source_controls["model"]
    assert model_source.count() == 3
    assert model_source.currentData() is None
    assert not dialog._resource_reference_rows["model"][2].isEnabled()
    model_source.setCurrentIndex(2)
    model_button = dialog._resource_reference_rows["model"][2]
    _click_scrolled_control(dialog, model_button)
    assert dialog.resource_tree.topLevelItemCount() == 1
    model_source.setCurrentIndex(1)
    assert dialog.resource_tree.topLevelItemCount() == 0
    assert dialog._resource_choices == {}
    model_source.setCurrentIndex(2)
    _click_scrolled_control(dialog, model_button)
    vae_source = dialog._resource_source_controls["vae"]
    assert vae_source.count() == 3  # Even identical names have explicit contributors.
    assert "same VAE" in dialog._resource_reference_rows["vae"][1].text()
    vae_source.setCurrentIndex(1)
    _click_scrolled_control(dialog, dialog._resource_reference_rows["vae"][2])
    assert dialog.resource_tree.topLevelItemCount() == 2
    dialog.use_composed_presets()  # Reaccepting unchanged source keeps exact choices.
    assert dialog.resource_tree.topLevelItemCount() == 2
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.save_button.isEnabled(), dialog.status.text()
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert dialog.saved_path is not None, dialog.status.text()
    evidence = read_recipe_import_evidence(tmp_path / "generation", dialog.saved_path)["import"]
    assert {(row["field"], row["preset_key"]) for row in evidence["resolved_resources"]} == {
        ("model", "Style"), ("vae", "Character")}
    assert [row["role"] for row in load_recipe(dialog.saved_path)["resources"]] == [
        "checkpoint", "vae"]


def test_changed_composed_source_keeps_authored_text_but_clears_old_exact_match(
        qt_test_scope, tmp_path, monkeypatch):
    from qt_app import generation_workflow, model_selector_dialog

    path = _composition_file(tmp_path)
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["Style"]["param_map"]["model"] = "old-style-model.safetensors"
    path.write_text(json.dumps(payload), encoding="utf-8")
    exact = GenerationResource(id="sha256:" + "a" * 64, role="checkpoint",
        name="Exact", hashes={"sha256": "a" * 64}, compatibility=["SDXL"])
    class Selector:
        selected_resource_id = exact.id
        selected_role = "checkpoint"
        selected_family = "SDXL"
        def __init__(self, *_args, **_kwargs):
            pass
        def exec(self):
            return QDialog.Accepted
    monkeypatch.setattr(model_selector_dialog, "ModelSelectorDialog", Selector)
    monkeypatch.setattr(generation_workflow, "_registered_resource_with_label",
                        lambda *_args, **_kwargs: (exact, exact.name))
    dialog = _show(qt_test_scope, tmp_path, monkeypatch, path, registry=object())
    QTest.mouseClick(dialog.compose_toggle, Qt.LeftButton)
    QTest.mouseClick(dialog.add_block_button, Qt.LeftButton)
    dialog.preset_choice.setCurrentIndex(2)
    QTest.mouseClick(dialog.add_block_button, Qt.LeftButton)
    for field in ("negative_prompt", "steps"):
        dialog._conflict_controls[field].setCurrentIndex(1)
    _click_scrolled_control(dialog, dialog.use_composition_button)
    dialog.part_fields["other"].setText("my authored version")
    source_choice = dialog._resource_source_controls["model"]
    source_choice.setCurrentIndex(2)
    _click_scrolled_control(dialog, dialog._resource_reference_rows["model"][2])
    assert dialog.resource_tree.topLevelItemCount() == 1
    payload["Style"]["param_map"]["model"] = "new-style-model.safetensors"
    path.write_text(json.dumps(payload), encoding="utf-8")
    QTest.mouseClick(dialog.refresh_file_button, Qt.LeftButton)
    assert dialog.use_composition_button.isEnabled()
    _click_scrolled_control(dialog, dialog.use_composition_button)
    assert dialog.part_fields["other"].text() == "my authored version"
    assert dialog.resource_tree.topLevelItemCount() == 0
    assert source_choice.currentData() is None
    assert dialog.source_resource_group.isEnabled()


def test_local_swarm_preset_requires_review_and_saves_only_supported_fields(
        qt_test_scope, tmp_path, monkeypatch):
    path = _file(tmp_path)
    before = path.read_bytes()
    dialog = _show(qt_test_scope, tmp_path, monkeypatch, path)
    assert "seed" not in dialog.source_summary.text()
    assert "2 source fields held" in dialog.source_summary.text()
    assert not dialog.review_button.isEnabled()
    QTest.mouseClick(dialog.details_toggle, Qt.LeftButton)
    assert "seed" in dialog.source_details.toPlainText()
    assert "exact registered" in dialog.source_details.toPlainText()
    assert "123" in dialog.source_details.toPlainText()
    QTest.mouseClick(dialog.use_preset_button, Qt.LeftButton)
    assert dialog.task_tabs.currentWidget() is dialog.setup_scroll
    assert dialog.part_fields["other"].text() == "silver hair"
    assert dialog.negative_choice.isChecked()
    assert dialog.negative.toPlainText() == ""
    assert dialog.steps_choice.isChecked() and dialog.steps.value() == 24
    assert dialog.guidance_choice.isChecked() and dialog.guidance.value() == 4.5
    assert dialog.resource_tree.topLevelItemCount() == 0
    _click_tab(dialog, dialog.source_scroll)
    assert dialog.preset_choice.currentData() == "Portrait Style"
    _click_tab(dialog, dialog.match_scroll)
    assert dialog.source_resource_group.isVisible()
    _click_tab(dialog, dialog.setup_scroll)
    assert dialog.part_fields["other"].text() == "silver hair"
    assert not dialog.save_button.isEnabled()
    capture_dir = os.environ.get("COLLECTIGEN_SWARM_SETUP_CAPTURE_DIR")
    if capture_dir:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            qt_test_scope.app.setFont(QFont("Segoe UI", 10))
        apply_theme(qt_test_scope.app, "dark", False)
        output = claim_output_directory(Path(capture_dir))
        visual.OUTPUT = output
        geometry = visual.capture(qt_test_scope.app, dialog, "review_local_swarm_preset", 960, 800)
        assert not geometry["issues"], geometry["issues"]
        (output / "report.json").write_text(json.dumps(geometry, indent=2), encoding="utf-8")
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.save_button.isEnabled()
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert dialog.saved_path is not None, dialog.status.text()
    recipe = load_recipe(dialog.saved_path)
    assert recipe["prompt_parts"] == [{"kind": "other", "text": "silver hair"}]
    assert recipe["negative_prompt"] == ""
    assert recipe["settings"] == {"steps": 24, "cfg_scale": 4.5}
    assert recipe.get("resources", []) == []
    assert path.read_bytes() == before


def test_composed_presets_require_visible_conflict_choices_and_save_ordered_evidence(
        qt_test_scope, tmp_path, monkeypatch):
    path = _composition_file(tmp_path)
    before = path.read_bytes()
    dialog = _show(qt_test_scope, tmp_path, monkeypatch, path)
    assert dialog.compose_toggle.isVisible()
    QTest.mouseClick(dialog.compose_toggle, Qt.LeftButton)
    assert dialog.add_block_button.isVisible()
    QTest.mouseClick(dialog.add_block_button, Qt.LeftButton)
    dialog.preset_choice.setCurrentIndex(2)
    QTest.mouseClick(dialog.add_block_button, Qt.LeftButton)
    assert dialog.block_list.count() == 2
    assert not dialog.use_composition_button.isEnabled()
    assert set(dialog._conflict_controls) == {"negative_prompt", "steps"}
    assert dialog.composition_details_toggle.isVisible()
    QTest.mouseClick(dialog.composition_details_toggle, Qt.LeftButton)
    assert "unverified-model.safetensors" in dialog.composition_details.toPlainText()
    assert "unverified-style-lora" in dialog.composition_details.toPlainText()
    QTest.mouseClick(dialog.composition_details_toggle, Qt.LeftButton)
    dialog.block_list.setCurrentRow(1)
    _click_scrolled_control(dialog, dialog.move_block_up_button)
    assert dialog._composition_keys == ["Style", "Character"]
    for field, key in (("steps", "Style"), ("negative_prompt", "Character")):
        control = dialog._conflict_controls[field]
        control.setCurrentIndex(next(index for index in range(control.count())
                                     if control.itemData(index) == key))
    assert dialog.use_composition_button.isEnabled()
    assert "Chosen:" in dialog.composition_summary.text()
    assert "steps from Style" in dialog.composition_summary.text()
    QTest.mouseClick(dialog.use_composition_button, Qt.LeftButton)
    assert dialog.part_fields["other"].text() == "cinematic lighting, silver hair"
    assert dialog.steps_choice.isChecked() and dialog.steps.value() == 30
    assert dialog.negative_choice.isChecked() and dialog.negative.toPlainText() == "blur"
    assert dialog.resource_tree.topLevelItemCount() == 0
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    assert dialog.save_button.isEnabled()
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert dialog.saved_path is not None, dialog.status.text()
    recipe = load_recipe(dialog.saved_path)
    assert recipe["prompt_parts"] == [
        {"kind": "other", "text": "cinematic lighting, silver hair"},
    ]
    evidence = read_recipe_import_evidence(tmp_path / "generation", dialog.saved_path)["import"]
    assert [item["key"] for item in evidence["selected_presets"]] == ["Style", "Character"]
    assert evidence["choices"] == {"steps": "Style", "negative_prompt": "Character"}
    assert path.read_bytes() == before


def test_composition_details_collapse_when_combination_is_removed(
        qt_test_scope, tmp_path, monkeypatch):
    dialog = _show(qt_test_scope, tmp_path, monkeypatch, _composition_file(tmp_path))
    QTest.mouseClick(dialog.compose_toggle, Qt.LeftButton)
    QTest.mouseClick(dialog.add_block_button, Qt.LeftButton)
    dialog.preset_choice.setCurrentIndex(2)
    QTest.mouseClick(dialog.add_block_button, Qt.LeftButton)
    QTest.mouseClick(dialog.composition_details_toggle, Qt.LeftButton)
    assert dialog.composition_details.isVisible()
    dialog.block_list.setCurrentRow(1)
    _click_scrolled_control(dialog, dialog.remove_block_button)
    assert dialog.block_list.count() == 1
    assert not dialog.composition_details_toggle.isVisible()
    assert not dialog.composition_details.isVisible()


def test_changed_composed_source_holds_save_and_refresh_preserves_authored_text(
        qt_test_scope, tmp_path, monkeypatch):
    path = _composition_file(tmp_path)
    dialog = _show(qt_test_scope, tmp_path, monkeypatch, path)
    QTest.mouseClick(dialog.compose_toggle, Qt.LeftButton)
    QTest.mouseClick(dialog.add_block_button, Qt.LeftButton)
    dialog.preset_choice.setCurrentIndex(2)
    QTest.mouseClick(dialog.add_block_button, Qt.LeftButton)
    for field in ("negative_prompt", "steps"):
        control = dialog._conflict_controls[field]
        control.setCurrentIndex(next(index for index in range(control.count())
                                     if control.itemData(index) == "Style"))
    QTest.mouseClick(dialog.use_composition_button, Qt.LeftButton)
    dialog.part_fields["other"].setText("my authored character and style")
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    path.write_text(path.read_text(encoding="utf-8").replace(
        "cinematic lighting", "soft lighting"), encoding="utf-8")
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert dialog.saved_path is None and "changed" in dialog.status.text().lower()
    assert dialog.task_tabs.currentWidget() is dialog.source_scroll
    assert dialog.refresh_file_button.isVisible()
    assert not dialog.save_button.isEnabled()
    assert dialog.part_fields["other"].text() == "my authored character and style"
    _click_scrolled_control(dialog, dialog.refresh_file_button)
    assert dialog._composition_keys == ["Character", "Style"]
    assert dialog.use_composition_button.isEnabled()
    QTest.mouseClick(dialog.use_composition_button, Qt.LeftButton)
    assert dialog.part_fields["other"].text() == "my authored character and style"
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert dialog.saved_path is not None, dialog.status.text()
    assert load_recipe(dialog.saved_path)["prompt_parts"] == [
        {"kind": "other", "text": "my authored character and style"},
    ]
    retained = read_recipe_import_evidence(tmp_path / "generation", dialog.saved_path)["import"]
    assert retained["mapped"]["positive_prompt"] == "silver hair, soft lighting"


def test_stale_swarm_file_holds_save_and_refresh_keeps_authored_text(
        qt_test_scope, tmp_path, monkeypatch):
    path = _file(tmp_path)
    dialog = _show(qt_test_scope, tmp_path, monkeypatch, path)
    QTest.mouseClick(dialog.use_preset_button, Qt.LeftButton)
    dialog.part_fields["other"].setText("my revised silver hair")
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    path.write_text(path.read_text(encoding="utf-8").replace("silver hair", "red hair"),
                    encoding="utf-8")
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert dialog.saved_path is None and dialog.isVisible()
    assert "changed" in dialog.status.text().lower()
    assert dialog.task_tabs.currentWidget() is dialog.source_scroll
    assert dialog.refresh_file_button.isVisible()
    assert not dialog.save_button.isEnabled()
    assert dialog.part_fields["other"].text() == "my revised silver hair"
    _click_scrolled_control(dialog, dialog.refresh_file_button)
    dialog.preset_choice.setCurrentIndex(1)
    assert "red hair" in dialog.source_summary.text() or "prompt text" in dialog.source_summary.text()
    assert "Keep My Edits" in dialog.use_preset_button.text()
    QTest.mouseClick(dialog.use_preset_button, Qt.LeftButton)
    assert dialog.part_fields["other"].text() == "my revised silver hair"
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert dialog.saved_path is not None, dialog.status.text()
    assert load_recipe(dialog.saved_path)["prompt_parts"] == [
        {"kind": "other", "text": "my revised silver hair"},
    ]


def test_changed_source_after_partial_publication_uses_new_save_operation(
        qt_test_scope, tmp_path, monkeypatch):
    from core import generation_saved_work as saved_work

    path = _file(tmp_path)
    dialog = _show(qt_test_scope, tmp_path, monkeypatch, path)
    QTest.mouseClick(dialog.use_preset_button, Qt.LeftButton)
    dialog.part_fields["other"].setText("my authored style")
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    real_save = saved_work.save_recipe
    attempts = []

    def fail_once(target, recipe):
        attempts.append(target)
        if len(attempts) == 1:
            raise OSError("synthetic interruption before setup publication")
        return real_save(target, recipe)

    monkeypatch.setattr(saved_work, "save_recipe", fail_once)
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    first_operation = dialog._operation_id
    assert dialog.saved_path is None and "not confirmed" in dialog.status.text()
    assert (tmp_path / "generation" / "recipe_import_evidence" / f"{first_operation}.json").exists()
    path.write_text(path.read_text(encoding="utf-8").replace("silver hair", "red hair"),
                    encoding="utf-8")
    QTest.mouseClick(dialog.refresh_file_button, Qt.LeftButton)
    dialog.preset_choice.setCurrentIndex(1)
    QTest.mouseClick(dialog.use_preset_button, Qt.LeftButton)
    QTest.mouseClick(dialog.review_button, Qt.LeftButton)
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    assert dialog.saved_path is not None, dialog.status.text()
    assert dialog._operation_id != first_operation
    assert len(list((tmp_path / "generation" / "recipes").glob("*.json"))) == 1
    assert load_recipe(dialog.saved_path)["prompt_parts"] == [
        {"kind": "other", "text": "my authored style"},
    ]
    receipt = read_recipe_import_evidence(tmp_path / "generation", dialog.saved_path)
    assert receipt["import"]["selected_row"]["param_map"]["prompt"] == "red hair"
