"""Visible Training-to-Generate template return and saved comparison authority."""

import json
import os
import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox


def test_training_evaluation_template_return_and_saved_comparison(
        monkeypatch, tmp_path, qt_test_scope):
    import core.paths as paths
    from core.generation_planning import load_plan
    from core.model_resource_registry import ModelResourceRegistry
    from core.settings import AppSettings
    from qt_app import generation_workflow
    from qt_app.main_window import TagManagerWindow
    from qt_app.model_selector_dialog import ModelSelectorDialog
    from qt_app.training_evaluation_dialog import TrainingEvaluationDialog
    from tests.test_model_companion_readiness import model

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    registry_path = tmp_path / "profile" / "models.json"
    monkeypatch.setattr(paths, "MODEL_RESOURCES_PATH", registry_path)
    monkeypatch.setattr(generation_workflow, "MODEL_RESOURCES_PATH", registry_path)
    monkeypatch.setattr(paths, "USER_DATA_DIR", tmp_path)
    monkeypatch.setattr(generation_workflow, "USER_DATA_DIR", tmp_path)
    checkpoint = model(tmp_path / "models" / "comparison-base.safetensors")
    registry = ModelResourceRegistry(registry_path)
    registry.register(checkpoint, role="checkpoint", family="SDXL",
                      expected_registry=registry.snapshot()[1])
    saved = tmp_path / "fixed-comparison.json"
    monkeypatch.setattr(
        "qt_app.training_evaluation_dialog.QFileDialog.getSaveFileName",
        lambda *_args: (str(saved), ""),
    )
    monkeypatch.setattr(
        "qt_app.training_evaluation_dialog.QFileDialog.getOpenFileName",
        lambda *_args: (str(saved), ""),
    )
    settings = AppSettings(ai_models_directory=str(checkpoint.path.parent))
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    app = qt_test_scope.app
    capture_root = os.environ.get("COLLECTIGEN_TRAINING_EVALUATION_CAPTURE_DIR")
    capture_theme = os.environ.get("COLLECTIGEN_TRAINING_EVALUATION_THEME", "dark")
    reports = []
    if capture_root:
        import qt_visual_test as visual
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory, build_test_evidence
        from version import VERSION
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            app.setFont(QFont("Segoe UI", 10))
        assert capture_theme in {"dark", "light"}
        apply_theme(app, capture_theme, False)
        output = claim_output_directory(Path(capture_root))
        monkeypatch.setattr(visual, "OUTPUT", output)

    def capture(widget, name):
        if capture_root:
            size = (1920, 1080) if widget is window else (1180, 800)
            reports.append(visual.capture(app, widget, name, *size))

    def click(widget):
        assert widget is not None and widget.isVisible() and widget.isEnabled(), state[0]
        widget.setFocus()
        QTest.keyClick(widget, Qt.Key_Space)

    def tab(widget, label):
        bar = widget.tabBar()
        index = next(i for i in range(bar.count()) if label in bar.tabText(i))
        QTest.mouseClick(bar, Qt.LeftButton, pos=bar.tabRect(index).center())
        assert widget.currentIndex() == index, (label, index, widget.currentIndex())

    def fill_spin(field, value):
        assert field.isVisible() and field.isEnabled(), (field.accessibleName(), field.value())
        field.setFocus()
        QTest.keyClick(field, Qt.Key_A, Qt.ControlModifier)
        QTest.keyClicks(field, str(value))
        QTest.keyClick(field, Qt.Key_Tab)

    def fill_text(field, value):
        assert field.isVisible() and field.isEnabled()
        field.setFocus()
        QTest.keyClick(field, Qt.Key_A, Qt.ControlModifier)
        QTest.keyClicks(field, value)
        QTest.keyClick(field, Qt.Key_Tab)

    def later(next_state, callback):
        state[0] = next_state
        def run():
            try:
                callback()
            except Exception as exc:
                errors.append(f"{state[0]}: {type(exc).__name__}: {exc}")
        QTimer.singleShot(0, run)

    state = ["training"]
    errors = []
    driving = [False]
    first_generation = [None]
    adopted_evaluation = [None]
    frozen_steps = [None]
    deadline = time.monotonic() + 35
    window = None

    def drive():
        if driving[0]:
            return
        driving[0] = True
        try:
            if time.monotonic() >= deadline:
                return
            visible = [widget for widget in QApplication.topLevelWidgets() if widget.isVisible()]
            evaluation = next((widget for widget in visible
                               if isinstance(widget, TrainingEvaluationDialog)), None)
            selector = next((widget for widget in visible
                             if isinstance(widget, ModelSelectorDialog)), None)
            message = next((widget for widget in visible
                            if isinstance(widget, QMessageBox)), None)
            generation = getattr(window, "_generation_dialog", None)
            if message is not None and state[0] in {"closed_generate", "closed_adopted_source"}:
                assert message.windowTitle() == "Unsaved Image Draft"
                later(state[0], lambda: click(message.button(QMessageBox.Discard)))
                return
            if state[0] == "training":
                page = getattr(window, "training_page", None)
                if page is None or not page.isVisible():
                    return
                tab(page.stages, "Evaluate")
                capture(window, "01_training_evaluate")
                later("evaluation", lambda: click(page.evaluation_button))
            elif state[0] == "evaluation" and evaluation is not None:
                assert not evaluation.create.isEnabled()
                assert not evaluation.results_splitter.isVisible()
                assert not evaluation.note_panel.isVisible()
                capture(evaluation, "02_choose_template")
                later("first_generate", lambda: click(evaluation.open_generate))
            elif state[0] == "first_generate" and generation is not None:
                if (not generation.training_comparison_return_button.isVisible()
                        or generation.has_active_background_work()):
                    return
                first_generation[0] = generation
                capture(window, "03_generate_return_available")
                later("closed_generate", lambda: click(generation.close_button))
            elif state[0] == "closed_generate" and evaluation is not None:
                if first_generation[0] is None or not first_generation[0]._closed:
                    return
                assert "Generate closed" in evaluation.status.text()
                assert not evaluation.create.isEnabled()
                capture(evaluation, "04_closed_source_recovery")
                later("second_generate", lambda: click(evaluation.open_generate))
            elif state[0] == "second_generate" and generation is not None:
                if (generation is first_generation[0]
                        or not generation.training_comparison_return_button.isVisible()
                        or not generation.choose_resource_button.isEnabled()):
                    return
                assert generation._closed is False
                generation.tabs.currentWidget().ensureWidgetVisible(generation.choose_resource_button)
                later("choose_model", lambda: click(generation.choose_resource_button))
            elif state[0] == "choose_model" and selector is not None:
                if selector._task is not None:
                    return
                cards = selector.browser.cards
                row = next((cards.item(i) for i in range(cards.count())
                            if cards.item(i).data(Qt.UserRole).resource_id == checkpoint.resource_id), None)
                if row is None:
                    return
                cards.scrollToItem(row)
                QTest.mouseClick(cards.viewport(), Qt.LeftButton,
                                 pos=cards.visualItemRect(row).center())
                state[0] = "use_model"
            elif state[0] == "use_model" and selector is not None:
                if selector._task is not None or not selector.use_button.isEnabled():
                    return
                later("model_selected", lambda: click(selector.use_button))
            elif state[0] == "model_selected" and generation is not None:
                if generation._pending or not generation.plan.request.resources:
                    return
                assert generation.isVisible(), (window.navigation.currentRow(), generation.tabs.currentIndex())
                assert any(row.role == "checkpoint" for row in generation.plan.request.resources)
                tab(generation.tabs, "Request")
                generation.tabs.currentWidget().ensureWidgetVisible(generation.output_customization)
                if generation.output_customization.isChecked():
                    generation.output_customization.setFocus()
                    QTest.keyClick(generation.output_customization, Qt.Key_Space)
                generation.output_customization.setFocus()
                QTest.keyClick(generation.output_customization, Qt.Key_Space)
                assert generation.size_width.isVisible(), (
                    generation.output_customization.isChecked(),
                    generation.size_width.isHidden(),
                    generation.size_width.parentWidget().isHidden(),
                    generation.tabs.currentIndex())
                for field, value in ((generation.size_width, 1024),
                                     (generation.size_height, 1024)):
                    generation.tabs.currentWidget().ensureWidgetVisible(field)
                    fill_spin(field, value)
                generation.tabs.currentWidget().ensureWidgetVisible(generation.expert_settings)
                if not generation.expert_settings.isChecked():
                    generation.expert_settings.setFocus()
                    QTest.keyClick(generation.expert_settings, Qt.Key_Space)
                generation.tabs.currentWidget().ensureWidgetVisible(generation.steps)
                fill_spin(generation.steps, 30)
                for field, value in ((generation.cfg_scale, "7"),
                                     (generation.sampler, "euler"),
                                     (generation.scheduler, "normal")):
                    generation.tabs.currentWidget().ensureWidgetVisible(field)
                    fill_text(field, value)
                if generation.plan.request.steps != 30:
                    return
                capture(window, "05_exact_model_selected")
                later("returned", lambda: click(generation.training_comparison_return_button))
            elif state[0] == "returned" and evaluation is not None:
                if "Returned from Generate" not in evaluation.status.text():
                    return
                assert window.navigation.currentRow() == 8
                assert not evaluation.create.isEnabled()
                later("adopted", lambda: click(evaluation.use_template))
            elif state[0] == "adopted" and evaluation is not None:
                if evaluation._template_plan is None:
                    return
                assert evaluation.create.isEnabled(), evaluation.status.text()
                adopted_evaluation[0] = evaluation
                frozen_steps[0] = evaluation._template_plan.request.steps
                capture(evaluation, "06_template_adopted")
                later("advanced_generate", lambda: click(evaluation.open_generate))
            elif state[0] == "advanced_generate" and generation is not None and evaluation is None:
                if not generation.training_comparison_return_button.isVisible():
                    return
                tab(generation.tabs, "Request")
                generation.tabs.currentWidget().ensureWidgetVisible(generation.steps)
                fill_spin(generation.steps, 37)
                state[0] = "advanced_edited"
            elif state[0] == "advanced_edited" and generation is not None:
                if generation.plan.request.steps != 37:
                    return
                assert adopted_evaluation[0]._template_plan.request.steps == frozen_steps[0]
                capture(window, "07_advanced_change")
                later("freeze_preserved", lambda: click(generation.training_comparison_return_button))
            elif state[0] == "freeze_preserved" and evaluation is not None:
                if "Returned from Generate" not in evaluation.status.text():
                    return
                assert evaluation._template_plan.request.steps == frozen_steps[0]
                later("close_after_adoption", lambda: click(evaluation.open_generate))
            elif state[0] == "close_after_adoption" and generation is not None and evaluation is None:
                if (not generation.training_comparison_return_button.isVisible()
                        or generation.has_active_background_work()):
                    return
                later("closed_adopted_source", lambda: click(generation.close_button))
            elif state[0] == "closed_adopted_source" and evaluation is not None:
                if "previously selected template remains fixed" not in evaluation.status.text():
                    return
                assert evaluation._template_plan.request.steps == frozen_steps[0]
                evaluation.prompts.setPlainText("A synthetic blue cube")
                later("saved", lambda: click(evaluation.create))
            elif state[0] == "saved" and evaluation is not None:
                if evaluation._task is not None or evaluation.session is None:
                    return
                assert saved.exists()
                assert evaluation.path == saved
                assert load_plan(saved).request.steps == frozen_steps[0]
                capture(evaluation, "08_saved_comparison")
                later("reopened", lambda: click(evaluation.open_saved))
            elif state[0] == "reopened" and evaluation is not None:
                if evaluation._task is not None or evaluation.session is None:
                    return
                assert evaluation.path == saved
                assert len(evaluation.cells) >= 1
                assert evaluation.results_splitter.isVisible()
                assert evaluation.no_results.isVisible()
                assert not evaluation.preview_panel.isVisible()
                assert not evaluation.note_panel.isVisible()
                assert not evaluation.preview_button.isVisible()
                assert not evaluation.generate.isVisible()
                assert "1 fixed image ·" in evaluation.summary.text()
                assert "Select the verified row to preview it." in evaluation.summary.text()
                assert not evaluation.open_generate.isVisible()
                assert not evaluation.spec.isVisible()
                assert evaluation.open_saved.text() == "Open Another Comparison…"
                assert evaluation._template_plan is None
                assert load_plan(saved).request.steps == frozen_steps[0]
                capture(evaluation, "09_reopened_comparison")
                state[0] = "done"
                driver.stop()
        except Exception as exc:
            errors.append(f"{state[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget, QDialog) and widget.isVisible() and widget is not window:
                    widget.reject()
        finally:
            driving[0] = False

    driver = qt_test_scope.own_timer(QTimer())
    driver.setInterval(35)
    driver.timeout.connect(drive)
    watchdog = qt_test_scope.own_timer(QTimer())
    watchdog.setSingleShot(True)

    def dismiss_timed_out_modal():
        modal = QApplication.activeModalWidget()
        if isinstance(modal, QDialog):
            detail = modal.text() if isinstance(modal, QMessageBox) else ""
            errors.append(f"{state[0]}: timed out in {modal.windowTitle()}: {detail}")
            modal.done(QDialog.Rejected)

    watchdog.timeout.connect(dismiss_timed_out_modal)
    watchdog.start(35000)
    try:
        window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False))
        item = next(window.navigation.item(i) for i in range(window.navigation.count())
                    if window.navigation.item(i).text() == "Training")
        window.navigation.scrollToItem(item)
        QTest.mouseClick(window.navigation.viewport(), Qt.LeftButton,
                         pos=window.navigation.visualItemRect(item).center())
        driver.start()
        while state[0] != "done" and not errors and time.monotonic() < deadline:
            QTest.qWait(20)
            time.sleep(.002)
        assert not errors, "\n".join(errors)
        assert state[0] == "done", f"{state[0]}: " + repr([
            (widget.status.text(), widget._template_plan is not None)
            for widget in QApplication.topLevelWidgets()
            if isinstance(widget, TrainingEvaluationDialog)])
        if capture_root:
            assert not {Path(report["file"]).name: report["issues"]
                        for report in reports if report["issues"]}
            evidence = build_test_evidence(Path(__file__).resolve().parents[1], VERSION,
                                           Path(__file__))
            (output / "report.json").write_text(json.dumps({**evidence,
                "scope": "Training Evaluate to Generate template return, frozen save and reopen",
                "theme": capture_theme,
                "captures": reports}, indent=2), encoding="utf-8")
    finally:
        driver.stop()
        watchdog.stop()
