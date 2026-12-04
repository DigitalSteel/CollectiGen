"""Visible Generate-to-local-Swarm-setup-to-separate-reviewed-draft route."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QLabel,
                               QMessageBox, QPlainTextEdit, QPushButton)


@pytest.mark.parametrize("compose,resolve_model,resolve_loras", (
    (False, False, False), (True, False, False), (False, True, False), (True, True, False),
    (False, False, True)),
                         ids=("one-preset", "composed-presets", "exact-source-model",
                              "composed-exact-resources", "ordered-loras"))
def test_generate_local_swarm_setup_to_reviewed_new_draft(monkeypatch, tmp_path, qt_test_scope,
                                                           compose, resolve_model, resolve_loras):
    from core.generation_execution import SwarmLocalAdapter
    from core.generation_planning import load_plan
    from core.generation_recipes import load_recipe
    from core.generation_saved_work import read_recipe_import_evidence
    from core.model_resource_registry import ModelResourceRegistry, inspect_model_resource
    from core.settings import AppSettings
    from qt_app import generation_workflow, main_window, swarm_setup_file_dialog
    from qt_app.generation_recipe_dialog import GenerationRecipeDialog
    from qt_app.generation_saved_work_dialog import SavedGenerationWorkDialog, SetupExportReviewDialog
    from qt_app.swarm_setup_file_dialog import SwarmSetupFileDialog
    from qt_app.model_selector_dialog import ModelSelectorDialog
    from qt_app.components import DisclosureButton

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    profile = tmp_path / "profile"
    for module in (main_window, generation_workflow):
        monkeypatch.setattr(module, "USER_DATA_DIR", profile)
    monkeypatch.setattr(generation_workflow, "MODEL_RESOURCES_PATH", tmp_path / "models.json")
    import core.paths as paths
    monkeypatch.setattr(paths, "MODEL_RESOURCES_PATH", tmp_path / "models.json")
    exact_hash = ""
    exact_vae_hash = ""
    lora_ids = []
    if resolve_loras:
        registry = ModelResourceRegistry(tmp_path / "models.json")
        header = json.dumps({"w": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}).encode()
        for name, body in (("exact-style-b", b"1234"), ("exact-style-a", b"5678")):
            model = tmp_path / f"{name}.safetensors"
            model.write_bytes(len(header).to_bytes(8, "little") + header + body)
            inspected = inspect_model_resource(model)
            registry.register(inspected, role="lora", family="SDXL",
                              expected_registry=registry.snapshot()[1])
            lora_ids.append(inspected.resource_id)
    if resolve_model:
        model = tmp_path / "exact-registered-checkpoint.safetensors"
        header = json.dumps({"w": {"dtype": "F32", "shape": [1],
                                   "data_offsets": [0, 4]}}).encode("utf-8")
        model.write_bytes(len(header).to_bytes(8, "little") + header + b"1234")
        registry = ModelResourceRegistry(tmp_path / "models.json")
        inspected = inspect_model_resource(model)
        registry.register(inspected, role="checkpoint", family="SDXL",
                          expected_registry=registry.snapshot()[1])
        exact_hash = inspected.resource_id.removeprefix("sha256:")
        if compose:
            vae = tmp_path / "exact-registered-vae.safetensors"
            vae.write_bytes(len(header).to_bytes(8, "little") + header + b"5678")
            inspected_vae = inspect_model_resource(vae)
            registry.register(inspected_vae, role="vae", family="SDXL",
                              expected_registry=registry.snapshot()[1])
            exact_vae_hash = inspected_vae.resource_id.removeprefix("sha256:")
    monkeypatch.setattr(SwarmLocalAdapter, "probe", lambda *_args, **_kwargs:
                        (_ for _ in ()).throw(AssertionError("Setup review must not probe a generator")))
    source = tmp_path / "swarm-export.json"
    source_rows = {"Portrait": {
        "title": "Portrait", "description": "Synthetic local export",
        "param_map": {"prompt": "silver hair", "negativeprompt": "",
                      "steps": "24", "seed": "123", "model": "unverified-model.safetensors"},
    }}
    if resolve_loras:
        source_rows["Portrait"]["param_map"].update(
            loras="style-b, style-a", loraweights="0.4, -0.2", loratencweights="0, 0.7")
    if compose:
        source_rows["Style"] = {
            "title": "Style", "description": "Synthetic style block",
            "param_map": {"prompt": "cinematic lighting", "negativeprompt": "blur",
                          "steps": "30", "loras": "unverified-style.safetensors"},
        }
        if resolve_model:
            source_rows["Portrait"]["param_map"]["vae"] = "shared-vae.safetensors"
            source_rows["Style"]["param_map"].update({
                "model": "other-style-model.safetensors", "vae": "shared-vae.safetensors"})
    source.write_text(json.dumps(source_rows), encoding="utf-8")
    expected_prompt = "silver hair, cinematic lighting" if compose else "silver hair"
    source_bytes = source.read_bytes()
    monkeypatch.setattr(swarm_setup_file_dialog.QFileDialog, "getOpenFileName",
                        lambda *_args, **_kwargs: (str(source), "JSON"))
    export_path = tmp_path / "reviewed-swarm-preset.json"
    monkeypatch.setattr(swarm_setup_file_dialog.QFileDialog, "getSaveFileName",
                        lambda *_args, **_kwargs: (str(export_path), "JSON"))
    settings = AppSettings()
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    app = qt_test_scope.app
    capture_root = os.environ.get("COLLECTIGEN_SWARM_SETUP_JOURNEY_CAPTURE_DIR")
    reports = []
    if capture_root:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            app.setFont(QFont("Segoe UI", 10))
        theme = os.environ.get("COLLECTIGEN_SWARM_SETUP_JOURNEY_THEME", "dark")
        assert theme in {"dark", "light"}
        apply_theme(app, theme, False)
        output = claim_output_directory(Path(capture_root))
        visual.OUTPUT = output

    def capture(widget, name):
        if capture_root:
            import qt_visual_test as visual
            report = visual.capture(app, widget, name,
                                    1920 if widget is window else
                                    960 if isinstance(widget, SwarmSetupFileDialog) else 840,
                                    1080 if widget is window else
                                    800 if isinstance(widget, SwarmSetupFileDialog) else
                                    widget.height() if widget.windowTitle() == "Saved Setup Source and Omissions" else 580)
            reports.append(report)

    def click(button):
        assert button.isVisible() and button.isEnabled(), (phase[0], button.text())
        QTest.mouseClick(button, Qt.LeftButton,
                         pos=QPoint(12, button.height() // 2)
                         if isinstance(button, QCheckBox) else QPoint())

    def choose_combo(control, key):
        click(control)
        QTest.keyClick(control, key)
        QTest.keyClick(control, Qt.Key_Return)

    def open_section(importer, scroll):
        tabs = importer.task_tabs
        bar = tabs.tabBar()
        QTest.mouseClick(bar, Qt.LeftButton,
                         pos=bar.tabRect(tabs.indexOf(scroll)).center())
        assert tabs.currentWidget() is scroll

    window = qt_test_scope.show(main_window.TagManagerWindow(
        settings=settings, genuinely_new_profile=False,
    ))
    window.resize(1920, 1080)
    navigation = window.navigation
    item = next(navigation.item(index) for index in range(navigation.count())
                if navigation.item(index).text() == "Generate")
    navigation.scrollToItem(item)
    QTest.mouseClick(navigation.viewport(), Qt.LeftButton,
                     pos=navigation.visualItemRect(item).center())
    deadline = time.monotonic() + 75
    while not hasattr(window, "generation_page") and time.monotonic() < deadline:
        qt_test_scope.settle(2)
    assert hasattr(window, "generation_page")
    click(window.generation_page.begin_button)
    while getattr(window, "_generation_dialog", None) is None and time.monotonic() < deadline:
        qt_test_scope.settle(2)
    request = window._generation_dialog
    assert request is not None
    if not request.load_recipe_button.isVisible():
        click(request.request_tools_toggle)
    request.tabs.currentWidget().ensureWidgetVisible(request.load_recipe_button)
    assert request.load_recipe_button.isVisible()
    phase = ["browse"]
    selecting_role = ["checkpoint"]
    lora_index = [0]
    errors = []
    active = [False]
    driver = qt_test_scope.own_timer(QTimer())
    driver.setInterval(25)

    def drive():
        if active[0]:
            return
        active[0] = True
        try:
            assert time.monotonic() < deadline, phase[0]
            visible = [widget for widget in QApplication.topLevelWidgets() if widget.isVisible()]
            browser = next((widget for widget in visible
                            if isinstance(widget, SavedGenerationWorkDialog)), None)
            importer = next((widget for widget in visible
                             if isinstance(widget, SwarmSetupFileDialog)), None)
            review = next((widget for widget in visible
                           if isinstance(widget, GenerationRecipeDialog)), None)
            picker = next((widget for widget in visible
                           if isinstance(widget, ModelSelectorDialog)), None)
            choice = next((widget for widget in visible
                           if isinstance(widget, QMessageBox)
                           and widget.windowTitle() == "Generation Setup saved"), None)
            source_details = next((widget for widget in visible
                                   if isinstance(widget, QDialog)
                                   and widget.windowTitle() == "Saved Setup Source and Omissions"), None)
            if phase[0] == "browse" and browser is not None and browser._task is None:
                assert browser.swarm_setup_button.isVisible()
                capture(browser, "01_saved_setup_entry")
                phase[0] = "choose_file"
                QTimer.singleShot(0, lambda: click(browser.swarm_setup_button))
            elif phase[0] == "choose_file" and importer is not None:
                capture(importer, "02_choose_source")
                phase[0] = "choose_preset"
                click(importer.choose_file_button)
            elif phase[0] == "choose_preset" and importer is not None:
                if importer._source_task is not None:
                    return
                assert importer.preset_choice.count() == (3 if compose else 2)
                choose_combo(importer.preset_choice, Qt.Key_Down)
                assert importer.preset_choice.currentData() == "Portrait"
                assert "silver hair" in importer.source_summary.text()
                capture(importer, "03_review_source")
                if compose:
                    click(importer.compose_toggle)
                    click(importer.add_block_button)
                    choose_combo(importer.preset_choice, Qt.Key_End)
                    assert importer.preset_choice.currentData() == "Style"
                    click(importer.add_block_button)
                    assert not importer.use_composition_button.isEnabled()
                    phase[0] = "resolve_conflicts"
                else:
                    phase[0] = "edit"
                    click(importer.use_preset_button)
            elif phase[0] == "resolve_conflicts" and importer is not None:
                assert importer._source_task is None
                assert set(importer._conflict_controls) == {"negative_prompt", "steps"}
                assert not importer.use_composition_button.isEnabled()
                QTest.qWait(80)
                scroll = importer.source_scroll
                target = next(iter(importer._conflict_controls.values()))
                assert importer.task_tabs.currentWidget() is scroll
                scroll.ensureWidgetVisible(target)
                assert target.isVisible()
                capture(importer, "03_compose_conflicts_unresolved")
                click(importer.composition_details_toggle)
                assert "unverified-model.safetensors" in importer.composition_details.toPlainText()
                assert "unverified-style.safetensors" in importer.composition_details.toPlainText()
                capture(importer, "03_compose_exact_omissions")
                click(importer.composition_details_toggle)
                for field in ("negative_prompt", "steps"):
                    control = importer._conflict_controls[field]
                    choose_combo(control, Qt.Key_End)
                    assert control.currentData() == "Style"
                capture(importer, "03_compose_conflicts_resolved")
                phase[0] = "edit"
                click(importer.use_composition_button)
            elif phase[0] == "edit" and importer is not None:
                assert importer.task_tabs.currentWidget() is importer.setup_scroll
                assert importer.part_fields["other"].text() == expected_prompt
                assert importer.negative_choice.isChecked()
                assert importer.negative.toPlainText() == ("blur" if compose else "")
                assert importer.resource_tree.topLevelItemCount() == 0
                capture(importer, "04_edit_setup")
                if resolve_loras:
                    open_section(importer, importer.match_scroll)
                    importer.match_scroll.ensureWidgetVisible(importer.match_loras)
                    capture(importer, "04_match_source_loras")
                    phase[0] = "lora_picker"
                    QTimer.singleShot(0, lambda: click(importer.match_loras))
                elif resolve_model:
                    open_section(importer, importer.match_scroll)
                    assert importer.source_resource_group.isVisible()
                    if compose:
                        source_choice = importer._resource_source_controls["model"]
                        assert source_choice.currentData() is None
                        assert not importer._resource_reference_rows["model"][2].isEnabled()
                        importer.match_scroll.ensureWidgetVisible(source_choice)
                        capture(importer, "04_source_model_conflict")
                        choose_combo(source_choice, Qt.Key_End)
                        assert source_choice.currentData()[0] == "Style"
                    button = importer._resource_reference_rows["model"][2]
                    importer.match_scroll.ensureWidgetVisible(button)
                    phase[0] = "resource_picker"
                    QTimer.singleShot(0, lambda: click(button))
                else:
                    phase[0] = "review_save"
                    click(importer.review_button)
            elif phase[0] == "lora_picker" and picker is not None and picker._task is None:
                if picker.models.topLevelItemCount() == 0 and picker.show_unknown_button.isVisible():
                    click(picker.show_unknown_button)
                    return
                index = lora_index[0]
                assert f"Match LoRA {index + 1} of 2" in picker.windowTitle()
                assert any(label.isVisible() and picker.windowTitle() in label.text()
                           for label in picker.findChildren(QLabel))
                selected = next(item for item in (
                    picker.models.topLevelItem(i) for i in range(picker.models.topLevelItemCount()))
                    if item.data(0, Qt.UserRole).resource_id == lora_ids[index])
                QTest.mouseClick(picker.models.viewport(), Qt.LeftButton,
                                 pos=QPoint(100, picker.models.visualItemRect(selected).center().y()))
                capture(picker, f"04_choose_lora_{index + 1}")
                phase[0] = "lora_picker_ready"
            elif phase[0] == "lora_picker_ready" and picker is not None and picker.use_button.isEnabled():
                lora_index[0] += 1
                phase[0] = "lora_picker" if lora_index[0] < 2 else "lora_return"
                QTimer.singleShot(0, lambda: click(picker.use_button))
            elif phase[0] == "lora_return" and picker is None and importer is not None:
                assert "2 source LoRAs" in importer.source_resource_status.text()
                open_section(importer, importer.setup_scroll)
                phase[0] = "review_save"
                click(importer.review_button)
            elif phase[0] == "resource_picker" and picker is not None and picker._task is None:
                if (selecting_role[0] == "vae" and picker.models.topLevelItemCount() == 0
                        and picker.show_unknown_button.isVisible()):
                    click(picker.show_unknown_button)
                    return
                assert picker.models.topLevelItemCount() == 1
                selected = picker.models.topLevelItem(0)
                QTest.mouseClick(picker.models.viewport(), Qt.LeftButton,
                                 pos=QPoint(100, picker.models.visualItemRect(selected).center().y()))
                assert picker.models.currentItem() is selected, picker.pending_choice.text()
                capture(picker, "04_choose_exact_registered_" + selecting_role[0])
                phase[0] = "picker_ready"
            elif phase[0] == "picker_ready" and picker is not None and picker.use_button.isEnabled():
                phase[0] = "resource_return"
                QTimer.singleShot(0, lambda: click(picker.use_button))
            elif phase[0] == "resource_return" and picker is None and importer is not None:
                assert importer.resource_tree.topLevelItemCount() == (
                    2 if selecting_role[0] == "vae" else 1)
                if compose and selecting_role[0] == "checkpoint":
                    capture(importer, "04_exact_model_in_setup")
                    source_choice = importer._resource_source_controls["vae"]
                    assert source_choice.currentData() is None
                    importer.match_scroll.ensureWidgetVisible(source_choice)
                    choose_combo(source_choice, Qt.Key_Down)
                    assert source_choice.currentData()[0] == "Portrait"
                    button = importer._resource_reference_rows["vae"][2]
                    importer.match_scroll.ensureWidgetVisible(button)
                    selecting_role[0] = "vae"
                    phase[0] = "resource_picker"
                    QTimer.singleShot(0, lambda: click(button))
                else:
                    assert "model" in importer.source_resource_status.text()
                    capture(importer, "04_exact_model_in_setup" if not compose else
                            "04_exact_model_and_vae_in_setup")
                    importer.task_tabs.tabBar().setFocus()
                    QTest.keyClick(importer.task_tabs.tabBar(), Qt.Key_Right)
                    assert importer.task_tabs.currentWidget() is importer.setup_scroll
                    assert importer.part_fields["other"].text() == expected_prompt
                    phase[0] = "review_save"
                    click(importer.review_button)
            elif phase[0] == "review_save" and importer is not None:
                assert importer.save_button.isEnabled()
                capture(importer, "05_review_save")
                phase[0] = "saved_choice"
                QTimer.singleShot(0, lambda: click(importer.save_button))
            elif phase[0] == "saved_choice" and choice is not None:
                action = next(button for button in choice.buttons()
                              if button.text() == "Keep for Later")
                assert source.read_bytes() == source_bytes
                source.unlink()
                phase[0] = "saved_browser"
                click(action)
            elif (phase[0] == "saved_choice" and importer is not None
                  and not importer.save_in_progress
                  and importer.status.text().startswith("Setup was not confirmed saved")):
                raise AssertionError(importer.status.text())
            elif phase[0] == "saved_browser" and browser is not None and browser._task is None:
                assert browser.tree.topLevelItemCount() == 1
                row = browser.tree.topLevelItem(0)
                QTest.mouseClick(browser.tree.viewport(), Qt.LeftButton,
                                 pos=browser.tree.visualItemRect(row).center())
                assert browser.import_details_button.isVisible()
                capture(browser, "06_saved_import_details_entry")
                phase[0] = "source_details"
                QTimer.singleShot(0, lambda: click(browser.import_details_button))
            elif phase[0] == "source_details" and source_details is not None:
                assert any("editable setup may differ" in label.text()
                           for label in source_details.findChildren(QLabel))
                toggle = next(button for button in source_details.findChildren(DisclosureButton)
                              if "Exact Source" in button.text())
                capture(source_details, "07_source_details_summary")
                click(toggle)
                details = source_details.findChild(QPlainTextEdit)
                assert details is not None
                assert "unverified-model.safetensors" in details.toPlainText()
                assert '"seed": "123"' in details.toPlainText()
                assert expected_prompt in details.toPlainText()
                if resolve_model:
                    assert "explicit_exact_resource_choices_at_save" in details.toPlainText()
                if resolve_loras:
                    assert "ordered_exact_lora_matches_at_save" in details.toPlainText()
                if compose:
                    assert "unverified-style.safetensors" in details.toPlainText()
                    assert "selected_presets_in_order" in details.toPlainText()
                    if resolve_model:
                        assert '"preset_key": "Style"' in details.toPlainText()
                        assert '"preset_key": "Portrait"' in details.toPlainText()
                capture(source_details, "08_exact_source_and_omissions")
                phase[0] = "export_cancel" if not (compose or resolve_model or resolve_loras) else "reopen_apply"
                close = next(button for button in source_details.findChildren(QPushButton)
                             if button.text() == "Close")
                QTimer.singleShot(0, lambda: click(close))
            elif phase[0] == "export_cancel" and browser is not None and browser.isVisible():
                phase[0] = "export_cancel_review"
                QTimer.singleShot(0, lambda: click(browser.export_button))
            elif phase[0] == "export_cancel_review":
                export_review = next((widget for widget in visible if isinstance(widget, SetupExportReviewDialog)), None)
                if export_review is not None:
                    assert not export_review.include_prompts.isChecked()
                    assert expected_prompt not in export_review.details.toPlainText()
                    capture(export_review, "08a_export_prompt_opt_in")
                    phase[0] = "export_retry"
                    QTimer.singleShot(0, lambda: click(export_review.cancel_button))
            elif phase[0] == "export_retry" and browser is not None and browser.isVisible():
                assert not export_path.exists()
                phase[0] = "export_swarm_review"
                QTimer.singleShot(0, lambda: click(browser.export_button))
            elif phase[0] == "export_swarm_review":
                export_review = next((widget for widget in visible if isinstance(widget, SetupExportReviewDialog)), None)
                if export_review is not None:
                    choose_combo(export_review.format, Qt.Key_Down)
                    click(export_review.include_prompts)
                    assert expected_prompt in export_review.details.toPlainText()
                    assert "seed" not in export_review.details.toPlainText()
                    assert "unverified-model" not in export_review.details.toPlainText()
                    capture(export_review, "08b_review_swarm_export")
                    click(export_review.disclosure)
                    capture(export_review, "08c_exact_exported_json")
                    phase[0] = "export_complete"
                    QTimer.singleShot(0, lambda: click(export_review.export_button))
            elif phase[0] == "export_complete" and browser is not None and browser._task is None:
                assert export_path.is_file()
                assert "exported and verified" in browser.status.text()
                from core.swarm_setup_file_import import read_swarm_setup_file
                exported = read_swarm_setup_file(export_path).presets[0]
                assert exported.positive_prompt == expected_prompt
                assert exported.settings == {"steps": 24}
                assert not exported.held_fields
                capture(browser, "08d_export_verified")
                phase[0] = "reopen_apply"
            elif phase[0] == "reopen_apply" and browser is not None and browser.isVisible():
                phase[0] = "review_apply"
                QTimer.singleShot(0, lambda: click(browser.open_button))
            elif phase[0] == "review_apply" and review is not None:
                assert expected_prompt in review.preview.toPlainText() or review.prompts.isEnabled()
                click(review.prompts)
                assert expected_prompt in review.preview.toPlainText()
                phase[0] = "applied"
                click(review.apply_button)
        except Exception as exc:
            errors.append(f"{phase[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget, QDialog) and widget.isVisible():
                    widget.reject()
        finally:
            active[0] = False

    driver.timeout.connect(drive)
    try:
        driver.start()
        click(request.load_recipe_button)
        while phase[0] != "applied" and not errors and time.monotonic() < deadline:
            QTest.qWait(20)
        driver.stop()
        if phase[0] != "applied":
            active_importer = next((widget for widget in QApplication.topLevelWidgets()
                                    if isinstance(widget, SwarmSetupFileDialog)), None)
            diagnostic = (f"importer status: {active_importer.status.text()}; "
                          f"save in progress: {active_importer.save_in_progress}"
                          if active_importer is not None else "importer closed")
            assert not errors, "\n".join(errors) + "\n" + diagnostic
            assert phase[0] == "applied", f"{phase[0]}: {diagnostic}"
        assert phase[0] == "applied"
        while request._pending and time.monotonic() < deadline:
            QTest.qWait(20)
        assert request.plan.request.positive_prompt == expected_prompt
        assert request.plan.request.model_hash == exact_hash
        if resolve_loras:
            assert [(row.id, row.weights) for row in request.plan.request.resources] == [
                (lora_ids[0], {"model": .4, "text_encoder": 0}),
                (lora_ids[1], {"model": -.2, "text_encoder": .7}),
            ]
        assert not source.exists()
        recipes = list((profile / "generation" / "recipes").glob("*.json"))
        assert len(recipes) == 1
        assert load_recipe(recipes[0])["prompt_parts"] == [
            {"kind": "other", "text": expected_prompt},
        ]
        retained = read_recipe_import_evidence(profile / "generation", recipes[0])["import"]
        if compose:
            assert [row["key"] for row in retained["selected_presets"]] == ["Portrait", "Style"]
            assert retained["choices"] == {"negative_prompt": "Style", "steps": "Style"}
            if resolve_model:
                assert {(row["field"], row["preset_key"]) for row in retained["resolved_resources"]} == {
                    ("model", "Style"), ("vae", "Portrait")}
                assert {row["role"] for row in load_recipe(recipes[0])["resources"]} == {
                    "checkpoint", "vae"}
                assert exact_vae_hash in str(load_recipe(recipes[0])["resources"])
        else:
            assert retained["selected_key"] == "Portrait"
            if resolve_model:
                assert retained["resolved_resources"][0]["source_value"] == "unverified-model.safetensors"
                assert retained["resolved_resources"][0]["sha256"] == exact_hash
        draft_path = request._draft_path
        capture(request, "09_applied_draft")
        click(request.close_button)
        while (getattr(window, "_generation_dialog", None) is not None
               or not draft_path.is_file()) and time.monotonic() < deadline:
            QTest.qWait(20)
        assert load_plan(draft_path).request.positive_prompt == expected_prompt
        assert not (profile / "generation" / "jobs").exists()
        if capture_root:
            expected_count = (12 if resolve_loras else 17 if compose and resolve_model else 12 if compose else
                              11 if resolve_model else 13)
            assert len(reports) == expected_count and all(
                not report["issues"] for report in reports
            )
            from tools.test_evidence import build_test_evidence
            from version import VERSION
            (output / "report.json").write_text(json.dumps({
                "route": "Generate > Saved Setups > Create from SwarmUI Preset",
                "theme": theme, "composition": compose, "captures": reports,
                "provenance": build_test_evidence(Path(__file__).resolve().parents[1],
                                                   VERSION, Path(__file__)),
            }, indent=2), encoding="utf-8")
    finally:
        driver.stop()
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, QDialog) and widget.isVisible():
                widget.reject()
