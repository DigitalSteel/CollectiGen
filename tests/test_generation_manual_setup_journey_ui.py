"""Real Generate entry to a source-free setup and a separate saved image draft."""
from __future__ import annotations

import os
import time
from pathlib import Path

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QCheckBox, QDialog, QDialogButtonBox


def test_generate_create_setup_then_apply_to_new_saved_draft(monkeypatch, tmp_path, qt_test_scope):
    from core.generation_execution import SwarmLocalAdapter
    from core.generation_planning import load_plan
    from core.generation_recipes import load_recipe
    from core.settings import AppSettings
    from qt_app import generation_workflow, main_window
    from qt_app.generation_manual_setup_dialog import ManualGenerationSetupDialog
    from qt_app.generation_recipe_dialog import GenerationRecipeDialog
    from qt_app.generation_saved_work_dialog import SavedGenerationWorkDialog
    from qt_app.generation_setup_source_dialog import GenerationSetupSourceDialog

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    profile = tmp_path / "profile"
    monkeypatch.setattr(main_window, "USER_DATA_DIR", profile)
    monkeypatch.setattr(generation_workflow, "USER_DATA_DIR", profile)
    monkeypatch.setattr(generation_workflow, "MODEL_RESOURCES_PATH", tmp_path / "models.json")
    import core.paths as paths
    monkeypatch.setattr(paths, "MODEL_RESOURCES_PATH", tmp_path / "models.json")
    monkeypatch.setattr(SwarmLocalAdapter, "probe", lambda *_args, **_kwargs:
                        (_ for _ in ()).throw(AssertionError("A setup must not probe a generator")))
    settings = AppSettings()
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    app = qt_test_scope.app
    state = ["source"]
    errors = []
    deadline = time.monotonic() + 75
    active = [False]
    capture_root = os.environ.get("COLLECTIGEN_MANUAL_SETUP_CAPTURE_DIR")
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
        apply_theme(app, "dark", False)
        output = claim_output_directory(Path(capture_root))
        visual.OUTPUT = output
    def capture(widget, name):
        if capture_root:
            reports.append(visual.capture(app, widget, name,
                1920 if widget is window else 1000, 1080 if widget is window else 700))
    def click(widget):
        assert widget is not None and widget.isVisible() and widget.isEnabled(), state[0]
        QTest.mouseClick(widget, Qt.LeftButton,
                         pos=QPoint(12, widget.height() // 2) if isinstance(widget, QCheckBox) else QPoint())
    def wait(predicate):
        while not predicate() and not errors and time.monotonic() < deadline:
            QTest.qWait(20)
        assert not errors, errors
        assert predicate(), state[0]
    window = qt_test_scope.show(main_window.TagManagerWindow(
        settings=settings, genuinely_new_profile=False))
    navigation = window.navigation
    item = next(navigation.item(index) for index in range(navigation.count())
                if navigation.item(index).text() == "Generate")
    navigation.scrollToItem(item)
    QTest.mouseClick(navigation.viewport(), Qt.LeftButton,
                     pos=navigation.visualItemRect(item).center())
    wait(lambda: hasattr(window, "generation_page"))
    page = window.generation_page
    capture(window, "01_generate_entry")
    assert not (profile / "generation" / "drafts").exists()

    def drive():
        if active[0]: return
        active[0] = True
        try:
            visible = [widget for widget in QApplication.topLevelWidgets() if widget.isVisible()]
            source_choice = next((widget for widget in visible if isinstance(widget, GenerationSetupSourceDialog)), None)
            composer = next((widget for widget in visible if isinstance(widget, ManualGenerationSetupDialog)), None)
            browser = next((widget for widget in visible if isinstance(widget, SavedGenerationWorkDialog)), None)
            review = next((widget for widget in visible if isinstance(widget, GenerationRecipeDialog)), None)
            if state[0] == "source" and source_choice is not None:
                assert source_choice.manual.isChecked()
                state[0] = "compose"
                click(source_choice.buttons.button(QDialogButtonBox.Ok))
            elif state[0] == "compose" and composer is not None:
                composer.name.setText("Rainy portrait")
                composer.part_fields["character"].setText("blue eyes")
                composer.part_fields["scene"].setText("rainy street")
                composer.part_fields["style"].setText("watercolor")
                assert not composer.preview.isVisible()
                capture(composer, "02_compose_before_review")
                click(composer.review_button)
                assert composer.recipe["settings"] == {}
                assert composer.preview.isVisible()
                capture(composer, "03_review_text_only_setup")
                state[0] = "saving"
                click(composer.save_button)
            elif state[0] == "browse" and browser is not None:
                if browser._task is not None: return
                row = next(browser.tree.topLevelItem(index)
                           for index in range(browser.tree.topLevelItemCount())
                           if browser.tree.topLevelItem(index).text(0) == "Rainy portrait")
                browser.tree.scrollToItem(row)
                QTest.mouseClick(browser.tree.viewport(), Qt.LeftButton,
                                 pos=browser.tree.visualItemRect(row).center())
                capture(browser, "04_choose_saved_setup")
                state[0] = "review_apply"
                click(browser.open_button)
            elif state[0] == "review_apply" and review is not None:
                assert review.prompts.isEnabled()
                assert "positive prompt" in review.prompts.text()
                click(review.prompts)
                assert "blue eyes, rainy street, watercolor" in review.preview.toPlainText()
                capture(review, "05_review_application")
                state[0] = "applied"
                click(review.apply_button)
        except Exception as exc:
            errors.append(f"{state[0]}: {type(exc).__name__}: {exc}")
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget, QDialog) and widget.isVisible():
                    widget.reject()
        finally:
            active[0] = False

    driver = qt_test_scope.own_timer(QTimer())
    driver.setInterval(25)
    driver.timeout.connect(drive)
    try:
        state[0] = "source"
        driver.start()
        click(page.create_setup_button)
        wait(lambda: state[0] == "saving" and not any(
            isinstance(widget, ManualGenerationSetupDialog) and widget.isVisible()
            for widget in QApplication.topLevelWidgets()))
        driver.stop()
        recipes = list((profile / "generation" / "recipes").glob("*.json"))
        assert len(recipes) == 1
        assert [part["kind"] for part in load_recipe(recipes[0])["prompt_parts"]] == [
            "character", "scene", "style"]
        assert not (profile / "generation" / "drafts").exists()
        click(page.begin_button)
        wait(lambda: getattr(window, "_generation_dialog", None) is not None)
        request = window._generation_dialog
        assert not request.load_recipe_button.isVisible()
        assert request.request_tools_toggle.isVisible()
        click(request.request_tools_toggle)
        request.tabs.currentWidget().ensureWidgetVisible(request.load_recipe_button)
        assert request.load_recipe_button.isVisible()
        state[0] = "browse"
        driver.start()
        click(request.load_recipe_button)
        wait(lambda: state[0] == "applied" and not request._pending)
        driver.stop()
        assert request.plan.request.positive_prompt == "blue eyes, rainy street, watercolor"
        assert request.plan.request.model_hash == ""
        assert "This setup did not select a main model" in request.model_setup_status.text()
        assert request.binding is None and request.prepared is None
        capture(request, "06_applied_new_request")
        draft_path = request._draft_path
        click(request.close_button)
        wait(lambda: window._generation_dialog is None and draft_path.is_file())
        assert load_plan(draft_path).request.positive_prompt == "blue eyes, rainy street, watercolor"
        assert not (profile / "generation" / "jobs").exists()
        if capture_root:
            assert len(reports) == 6 and all(not report["issues"] for report in reports)
    finally:
        driver.stop()
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, QDialog) and widget.isVisible(): widget.reject()
