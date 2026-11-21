"""Visible saved-setup roundtrip with synthetic exact checkpoint authority."""

import json
import os
import time
from pathlib import Path

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QLineEdit
import pytest


@pytest.mark.skipif(
    os.environ.get("COLLECTIGEN_RUN_GENERATE_RECIPE_JOURNEY") != "1" and
    not os.environ.get("COLLECTIGEN_GENERATE_RECIPE_CAPTURE_DIR"),
    reason="Opt-in real-shell Qt route: order-sensitive stall after the legacy Generate dialog module; focused checks remain default.",
)
@pytest.mark.parametrize("recover_location,extra_lora,both_missing", [
    (False, False, False), (True, False, False), (True, True, False), (True, True, True),
])
def test_generate_registered_checkpoint_setup_cancel_apply_and_saved_readback(
    monkeypatch, tmp_path, qt_test_scope, recover_location, extra_lora, both_missing,
):
    import core.paths as paths
    from core.generation_execution import SwarmLocalAdapter
    from core.generation_planning import load_plan
    from core.generation_recipes import load_recipe
    from core.model_resource_registry import ModelResourceRegistry
    from core.settings import AppSettings
    from qt_app import generation_workflow
    from qt_app.generation_recipe_dialog import GenerationRecipeDialog
    from qt_app.generation_saved_work_dialog import SavedGenerationWorkDialog
    from qt_app.main_window import TagManagerWindow
    from qt_app.model_selector_dialog import ModelSelectorDialog
    from qt_app.model_workspace_dialog import ExactModelCopyDialog
    from tests.test_model_companion_readiness import model

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    registry_path = tmp_path / "profile" / "models.json"
    monkeypatch.setattr(paths, "MODEL_RESOURCES_PATH", registry_path)
    monkeypatch.setattr(generation_workflow, "MODEL_RESOURCES_PATH", registry_path)
    monkeypatch.setattr(generation_workflow, "USER_DATA_DIR", tmp_path)
    monkeypatch.setattr(SwarmLocalAdapter, "probe", lambda *_args, **_kwargs:
                        (_ for _ in ()).throw(AssertionError("Setup reuse must not probe a generator")))
    registry = ModelResourceRegistry(registry_path)
    inspection = model(tmp_path / "models" / "recipe-checkpoint.safetensors")
    registry.register(inspection, role="checkpoint", family="SDXL", expected_registry=registry.snapshot()[1])
    lora_inspection = model(tmp_path / "models" / "portrait-detail.safetensors", payload=3) if extra_lora else None
    if lora_inspection is not None:
        registry.register(lora_inspection, role="lora", family="SDXL", expected_registry=registry.snapshot()[1])
    missing_inspection = lora_inspection or inspection
    missing_role = "lora" if extra_lora else "checkpoint"
    settings = AppSettings(ai_models_directory=str(inspection.path.parent))
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    app = qt_test_scope.app
    state = ["idle"]
    driving = [False]
    errors = []
    deadline = time.monotonic() + 120
    reports = []
    unrelated_identity = [None]
    exact_copy_path = tmp_path / "relocated" / missing_inspection.path.name
    checkpoint_copy_path = tmp_path / "relocated" / inspection.path.name
    wrong_copy = tmp_path / "relocated" / "wrong-checkpoint.safetensors"
    copy_choices = iter((str(wrong_copy), str(exact_copy_path),
                         *((str(exact_copy_path), str(checkpoint_copy_path)) if both_missing else ())))
    capture_root = os.environ.get("COLLECTIGEN_GENERATE_RECIPE_CAPTURE_DIR")
    if capture_root:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            app.setFont(QFont("Segoe UI", 10))
        apply_theme(app, "dark", False)
        output = Path(capture_root) / ("two_missing_stale" if both_missing else
                                      "multi_resource" if extra_lora else
                                      "recovery" if recover_location else "ordinary")
        output.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr(visual, "OUTPUT", output)

    def capture(widget, name):
        if capture_root:
            reports.append(visual.capture(app, widget, name, 1220, 850))

    def click(widget):
        assert widget is not None and widget.isVisible() and widget.isEnabled(), state[0]
        if isinstance(widget, QCheckBox):
            QTest.mouseClick(widget, Qt.LeftButton, pos=QPoint(12, widget.height() // 2))
        else:
            QTest.mouseClick(widget, Qt.LeftButton)

    def type_text(widget, text):
        click(widget)
        QTest.keyClick(widget, Qt.Key_A, Qt.ControlModifier)
        QTest.keyClicks(widget, text)

    def wait(predicate):
        while not predicate() and not errors and time.monotonic() < deadline:
            QTest.qWait(20)
            time.sleep(.001)
        assert not errors, "\n".join(errors)
        assert predicate(), (state[0], getattr(plan, "status", None).text() if plan else "")

    def request_control(widget):
        plan.tabs.currentWidget().ensureWidgetVisible(widget)
        QTest.qWait(30)
        assert widget.isVisible()

    def drive():
        if driving[0]: return
        driving[0] = True
        try:
            assert time.monotonic() < deadline, state[0]
            visible = [widget for widget in QApplication.topLevelWidgets() if widget.isVisible()]
            selector = next((widget for widget in visible if isinstance(widget, ModelSelectorDialog)), None)
            browser = next((widget for widget in visible if isinstance(widget, SavedGenerationWorkDialog)), None)
            review = next((widget for widget in visible if isinstance(widget, GenerationRecipeDialog)), None)
            exact_copy = next((widget for widget in visible if isinstance(widget, ExactModelCopyDialog)), None)
            options = next((widget for widget in visible
                            if widget.windowTitle() == "Save Reusable Generation Setup"), None)
            if state[0] in {"choose", "choose_lora"} and selector is not None:
                if selector._task is not None: return
                cards = selector.browser.cards
                assert cards.isVisible()
                selected_inspection = lora_inspection if state[0] == "choose_lora" else inspection
                row = next((cards.item(index) for index in range(cards.count())
                            if cards.item(index).data(Qt.UserRole).resource_id == selected_inspection.resource_id), None)
                if row is None:
                    if (state[0] == "choose_lora" and selector.compatibility_filter.currentData() == "compatible"
                            and selector.show_unknown_button.isVisible()):
                        click(selector.show_unknown_button)
                    return
                cards.scrollToItem(row)
                QTest.mouseClick(cards.viewport(), Qt.LeftButton,
                                 pos=cards.visualItemRect(row).center())
                state[0] = "verify_lora" if state[0] == "choose_lora" else "verify_choice"
            elif state[0] in {"verify_choice", "verify_lora"} and selector is not None:
                if selector._task is not None or not selector.use_button.isEnabled(): return
                state[0] = "chosen_lora" if state[0] == "verify_lora" else "chosen"
                click(selector.use_button)
            elif state[0] == "save" and options is not None:
                type_text(options.findChild(QLineEdit), "Studio checkpoint setup")
                click(options.findChild(QCheckBox))
                capture(options, "save_named_setup")
                state[0] = "saved"
                click(options.findChild(QDialogButtonBox).button(QDialogButtonBox.Save))
            elif state[0] in {"browse_cancel", "browse_apply", "browse_apply_after_recovery"} and browser is not None:
                if browser._task is not None: return
                row = next(browser.tree.topLevelItem(index)
                           for index in range(browser.tree.topLevelItemCount())
                           if browser.tree.topLevelItem(index).text(0) == "Studio checkpoint setup")
                browser.tree.scrollToItem(row)
                QTest.mouseClick(browser.tree.viewport(), Qt.LeftButton,
                                 pos=browser.tree.visualItemRect(row).center())
                capture(browser, "saved_setup_" + state[0])
                state[0] = ("cancel_review" if state[0] == "browse_cancel" else
                            "apply_review_after_recovery" if state[0] == "browse_apply_after_recovery" else
                            "apply_review")
                click(browser.open_button)
            elif state[0] == "browse_draft" and browser is not None:
                if browser._task is not None: return
                row = next(browser.tree.topLevelItem(index)
                           for index in range(browser.tree.topLevelItemCount())
                           if Path(browser.tree.topLevelItem(index).data(0, Qt.UserRole)) == draft_path)
                browser.tree.scrollToItem(row)
                QTest.mouseClick(browser.tree.viewport(), Qt.LeftButton,
                                 pos=browser.tree.visualItemRect(row).center())
                capture(browser, "resume_exact_saved_draft")
                state[0] = "draft_opened"
                click(browser.open_button)
            elif state[0] in {"cancel_review", "apply_review", "apply_review_after_recovery"} and review is not None:
                assert not review.prompts.isChecked() and review.prompts.isEnabled()
                assert "Steps: 37" in review.preview.toPlainText()
                assert not review.exact.isVisible()
                assert "Registered Checkpoint" not in review.preview.toPlainText()
                if state[0] == "cancel_review":
                    capture(review, "review_before_cancel")
                    click(review.show_exact)
                    assert review.exact.isVisible()
                    assert inspection.resource_id in review.exact.toPlainText()
                    capture(review, "review_exact_resources")
                    state[0] = "cancelled"
                    click(review.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel))
                else:
                    # Prompt replacement is a separate visible, deliberate choice.
                    click(review.prompts)
                    assert "saved studio prompt" in review.preview.toPlainText()
                    capture(review, "review_prompt_override")
                    if state[0] == "apply_review_after_recovery":
                        assert not review.locate_exact_button.isVisible()
                        capture(review, "review_after_separate_location_save")
                        state[0] = "applied"
                        click(review.findChild(QDialogButtonBox).button(QDialogButtonBox.Apply))
                    elif recover_location:
                        assert review.locate_exact_button.isVisible()
                        assert "unavailable" in review.resource_notes.text()
                        if both_missing:
                            assert review.missing_resource_choice.count() == 2
                            QTest.qWait(30)
                            combo = review.missing_resource_choice
                            combo.setFocus()
                            QTest.keyClick(combo, Qt.Key_End)
                            assert review.selected_recoverable_resource() == (lora_inspection.resource_id, "lora")
                            assert not review.exact.isVisible()
                            capture(review, "two_missing_choose_lora")
                        capture(review, "unavailable_checkpoint_review")
                        state[0] = "copy_cancel"
                        QTimer.singleShot(0, review.locate_exact_button.click)
                    else:
                        state[0] = "applied"
                        click(review.findChild(QDialogButtonBox).button(QDialogButtonBox.Apply))
            elif state[0] == "copy_cancel" and exact_copy is not None:
                assert exact_copy.back.text() == "Back to Setup Review"
                state[0] = "review_recover"
                click(exact_copy.back)
            elif state[0] == "review_recover" and review is not None and exact_copy is None:
                assert review.prompts.isChecked()
                assert plan.plan.to_dict() == before
                state[0] = "copy_wrong"
                QTimer.singleShot(0, review.locate_exact_button.click)
            elif state[0] == "copy_wrong" and exact_copy is not None:
                state[0] = "wrong_inspecting"
                click(exact_copy.choose)
            elif state[0] == "wrong_inspecting" and exact_copy is not None:
                if exact_copy._task is not None: return
                assert not exact_copy.apply.isEnabled()
                assert exact_copy.status.text()
                capture(exact_copy, "wrong_copy_refused")
                state[0] = "exact_inspecting"
                click(exact_copy.choose)
            elif state[0] == "exact_inspecting" and exact_copy is not None:
                if exact_copy._task is not None: return
                assert exact_copy.apply.isEnabled(), exact_copy.status.text()
                capture(exact_copy, "exact_copy_approval")
                if both_missing:
                    unrelated = model(tmp_path / "models" / "unrelated.safetensors", payload=5)
                    registry.register(unrelated, role="vae", family="SDXL",
                                      expected_registry=registry.snapshot()[1])
                    unrelated_identity[0] = unrelated.resource_id
                    assert registry.resolve(unrelated.resource_id, role="vae").status == "identity_verified"
                    state[0] = "copy_stale"
                else:
                    state[0] = "copy_attaching"
                click(exact_copy.apply)
            elif state[0] == "copy_stale" and exact_copy is not None:
                if exact_copy._task is not None: return
                assert not exact_copy.attached and not exact_copy.apply.isEnabled()
                assert "Back to Setup Review" in exact_copy.status.text()
                assert registry.resolve(lora_inspection.resource_id, role="lora").status == "unavailable"
                capture(exact_copy, "stale_registry_reopen_guidance")
                state[0] = "review_after_stale"
                click(exact_copy.back)
            elif state[0] == "review_after_stale" and review is not None and exact_copy is None:
                assert review.prompts.isChecked()
                assert review.selected_recoverable_resource() == (lora_inspection.resource_id, "lora")
                state[0] = "copy_retry"
                QTimer.singleShot(0, review.locate_exact_button.click)
            elif state[0] == "copy_retry" and exact_copy is not None:
                assert exact_copy.revision == registry.snapshot()[1]
                state[0] = "copy_retry_inspecting"
                click(exact_copy.choose)
            elif state[0] == "copy_retry_inspecting" and exact_copy is not None:
                if exact_copy._task is not None: return
                assert exact_copy.apply.isEnabled(), exact_copy.status.text()
                state[0] = "copy_attaching"
                click(exact_copy.apply)
            elif state[0] == "copy_attaching" and review is not None and exact_copy is None:
                if plan._pending: return
                assert review.location_saved and review.prompts.isChecked()
                assert registry.resolve(missing_inspection.resource_id, role=missing_role).status == "identity_verified"
                if both_missing:
                    assert review.locate_exact_button.isVisible()
                    assert review.missing_resource_choice.count() == 1
                    assert review.selected_recoverable_resource() == (inspection.resource_id, "checkpoint")
                    capture(review, "checkpoint_still_missing")
                    state[0] = "copy_checkpoint"
                    QTimer.singleShot(0, review.locate_exact_button.click)
                else:
                    assert not review.locate_exact_button.isVisible(), review.resource_notes.text()
                    capture(review, "rechecked_setup_review")
                    state[0] = "attached_cancelled"
                    click(review.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel))
            elif state[0] == "copy_checkpoint" and exact_copy is not None:
                state[0] = "copy_checkpoint_inspecting"
                click(exact_copy.choose)
            elif state[0] == "copy_checkpoint_inspecting" and exact_copy is not None:
                if exact_copy._task is not None: return
                assert exact_copy.apply.isEnabled(), exact_copy.status.text()
                state[0] = "copy_checkpoint_attaching"
                click(exact_copy.apply)
            elif state[0] == "copy_checkpoint_attaching" and review is not None and exact_copy is None:
                if plan._pending: return
                assert registry.resolve(inspection.resource_id, role="checkpoint").status == "identity_verified"
                assert not review.locate_exact_button.isVisible(), review.resource_notes.text()
                assert review.prompts.isChecked()
                capture(review, "both_locations_rechecked")
                state[0] = "attached_cancelled"
                click(review.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel))
        except Exception as exc:
            errors.append(f"{state[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget, QDialog) and widget.isVisible(): widget.reject()
        finally:
            driving[0] = False

    driver = qt_test_scope.own_timer(QTimer())
    driver.setInterval(25)
    driver.timeout.connect(drive)
    plan = None
    try:
        window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False))
        navigation = window.navigation
        item = next(navigation.item(index) for index in range(navigation.count())
                    if navigation.item(index).text() == "Generate")
        navigation.scrollToItem(item)
        QTest.mouseClick(navigation.viewport(), Qt.LeftButton, pos=navigation.visualItemRect(item).center())
        wait(lambda: hasattr(window, "generation_page"))
        click(window.generation_page.begin_button)
        wait(lambda: getattr(window, "_generation_dialog", None) is not None)
        plan = window._generation_dialog
        request_control(plan.positive)
        type_text(plan.positive, "saved studio prompt")
        state[0] = "choose"
        driver.start()
        request_control(plan.choose_resource_button)
        click(plan.choose_resource_button)
        wait(lambda: state[0] == "chosen" and not plan._pending)
        driver.stop()
        if extra_lora:
            state[0] = "choose_lora"
            driver.start()
            request_control(plan.add_lora_button)
            click(plan.add_lora_button)
            wait(lambda: state[0] == "chosen_lora" and not plan._pending)
            driver.stop()
            assert any(row.id == lora_inspection.resource_id for row in plan.plan.request.resources)
        assert plan.plan.request.model == ""
        assert plan.plan.request.model_hash == inspection.resource_id.removeprefix("sha256:")
        request_control(plan.expert_settings)
        click(plan.expert_settings)
        request_control(plan.steps)
        type_text(plan.steps, "24")
        QTest.keyClick(plan.steps, Qt.Key_Tab)
        assert plan.plan.request.steps == 24
        capture(plan, "registered_checkpoint_setup")
        state[0] = "save"
        driver.start()
        request_control(plan.request_tools_toggle)
        click(plan.request_tools_toggle)
        assert plan.save_recipe_button.isVisible() and plan.load_recipe_button.isVisible()
        request_control(plan.save_recipe_button)
        click(plan.save_recipe_button)
        wait(lambda: state[0] == "saved" and not plan._pending)
        driver.stop()
        recipe_paths = list((plan.storage_root / "recipes").glob("*.json"))
        assert len(recipe_paths) == 1, plan.status.text()
        recipe = load_recipe(recipe_paths[0])
        assert recipe["settings"]["model_hash"] == plan.plan.request.model_hash
        assert recipe["resources"][0]["role"] == "checkpoint"
        if extra_lora:
            assert any(row["id"] == lora_inspection.resource_id and row["role"] == "lora"
                       for row in recipe["resources"])
        assert recipe["resources"][0]["compatibility"] == ["SDXL"]
        assert recipe["resources"][0]["display_label"] == inspection.path.name
        assert recipe["prompts"]["positive_prompt"] == "saved studio prompt"
        request_control(plan.steps)
        type_text(plan.steps, "37")
        QTest.keyClick(plan.steps, Qt.Key_Tab)
        request_control(plan.positive)
        type_text(plan.positive, "new draft prompt")
        before = plan.plan.to_dict()
        state[0] = "browse_cancel"
        driver.start()
        request_control(plan.load_recipe_button)
        click(plan.load_recipe_button)
        wait(lambda: state[0] == "cancelled" and not plan._pending)
        driver.stop()
        assert plan.plan.to_dict() == before
        if recover_location:
            exact_copy_path.parent.mkdir(parents=True, exist_ok=True)
            missing_inspection.path.rename(exact_copy_path)
            if both_missing:
                inspection.path.rename(checkpoint_copy_path)
                assert registry.resolve(inspection.resource_id, role="checkpoint").status == "unavailable"
            model(wrong_copy, payload=2)
            assert registry.resolve(missing_inspection.resource_id, role=missing_role).status == "unavailable"
            monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *_args, **_kwargs:
                                (next(copy_choices), ""))
        state[0] = "browse_apply"
        driver.start()
        click(plan.load_recipe_button)
        if recover_location:
            wait(lambda: state[0] == "attached_cancelled" and not plan._pending)
            driver.stop()
            assert plan.plan.to_dict() == before
            assert registry.resolve(missing_inspection.resource_id, role=missing_role).status == "identity_verified"
            assert "location saved in Models" in plan.status.text()
            state[0] = "browse_apply_after_recovery"
            driver.start()
            click(plan.load_recipe_button)
        wait(lambda: state[0] == "applied" and not plan._pending)
        driver.stop()
        assert plan.plan.request.steps == 24
        assert plan.plan.request.positive_prompt == "saved studio prompt"
        assert plan.plan.request.model == ""
        assert plan.plan.request.model_hash == inspection.resource_id.removeprefix("sha256:")
        assert plan.plan.request.resources[0].hashes["sha256"] == plan.plan.request.model_hash
        if extra_lora:
            assert any(row.id == lora_inspection.resource_id for row in plan.plan.request.resources)
        assert plan._chosen_model_summary().startswith(inspection.path.name)
        assert plan.binding is None and plan.prepared is None and plan.receipt is None
        assert plan.plan.request.seed == before["request"]["seed"]
        if recover_location:
            saved_record = registry.snapshot()[0]["resources"][missing_inspection.resource_id]
            assert any(row["path"] == str(exact_copy_path) for row in saved_record["locations"])
            if both_missing:
                checkpoint_record = registry.snapshot()[0]["resources"][inspection.resource_id]
                assert any(row["path"] == str(checkpoint_copy_path)
                           for row in checkpoint_record["locations"])
                assert unrelated_identity[0] in registry.snapshot()[0]["resources"]
        capture(plan, "applied_setup")
        draft_path = plan._draft_path
        click(plan.close_button)
        wait(lambda: window._generation_dialog is None)
        saved = load_plan(draft_path)
        assert saved.request.to_dict() == plan.plan.request.to_dict()
        assert not (plan.storage_root / "jobs").exists()
        if recover_location:
            state[0] = "browse_draft"
            driver.start()
            click(window.generation_page.resume_button)
            wait(lambda: state[0] == "draft_opened" and window._generation_dialog is not None
                 and not window._generation_dialog._pending
                 and window._generation_dialog.plan.request.positive_prompt == "saved studio prompt")
            driver.stop()
            reopened = window._generation_dialog
            assert reopened.plan.request.to_dict() == saved.request.to_dict()
            assert registry.resolve(missing_inspection.resource_id, role=missing_role).status == "identity_verified"
            capture(reopened, "reopened_exact_request")
            click(reopened.close_button)
            wait(lambda: window._generation_dialog is None)
        if capture_root:
            assert not {Path(report["file"]).name: report["issues"] for report in reports if report["issues"]}
            (output / "report.json").write_text(json.dumps({"captures": reports}, indent=2), encoding="utf-8")
    finally:
        driver.stop()
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, QDialog) and widget.isVisible(): widget.reject()
