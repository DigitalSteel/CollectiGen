"""Visible Generate entry reuses saved setups without incidental request drafts."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QCheckBox, QDialog, QDialogButtonBox


@pytest.mark.parametrize("branch,theme", (
    ("create_apply", "dark"), ("cancel", "dark"),
    ("empty_create", "dark"), ("changed_file", "dark"),
    ("cancel_review", "dark"), ("cancel_review", "light"),
    ("late_changed", "dark"), ("late_changed", "light"),
    ("repaired_retry", "dark"), ("repaired_retry", "light"),
))
def test_generate_use_saved_setup_entry(monkeypatch, tmp_path, qt_test_scope, branch, theme):
    from core.generation_execution import SwarmLocalAdapter
    from core.generation_planning import load_plan
    from core.generation_recipes import load_recipe, make_manual_recipe
    from core.generation_saved_work import save_named_recipe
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
                        (_ for _ in ()).throw(AssertionError("Saved setup review must not probe a generator")))
    setup_name = "Saved silver portrait"
    prompt = "silver hair, watercolor"
    recipe_path = [None]
    original_recipe = [None]
    if branch in ("cancel", "cancel_review", "changed_file", "late_changed", "repaired_retry"):
        recipe_path[0] = save_named_recipe(profile / "generation", make_manual_recipe(
            setup_name, [{"kind": "character", "text": "silver hair"},
                         {"kind": "style", "text": "watercolor"}],
        ))
        original_recipe[0] = recipe_path[0].read_bytes()

    settings = AppSettings()
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    window = qt_test_scope.show(main_window.TagManagerWindow(
        settings=settings, genuinely_new_profile=False,
    ))
    window.resize(1920, 1080)
    phase = ["source" if branch == "create_apply" else "browse"]
    errors = []
    deadline = time.monotonic() + 60
    captures = []
    capture_root = os.environ.get("COLLECTIGEN_SAVED_SETUP_ENTRY_CAPTURE_DIR")
    if capture_root:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            qt_test_scope.app.setFont(QFont("Segoe UI", 10))
        apply_theme(qt_test_scope.app, theme, False)
        output = claim_output_directory(Path(capture_root) /
                                        (branch if theme == "dark" else f"{branch}-{theme}"))
        visual.OUTPUT = output

    def capture(widget, name):
        if capture_root:
            if widget is window:
                size = (1920, 1080)
            elif isinstance(widget, (ManualGenerationSetupDialog, GenerationRecipeDialog)):
                size = (980, 820)
            else:
                size = (widget.width(), widget.height())
            captures.append(visual.capture(qt_test_scope.app, widget, name, *size))

    def click(widget):
        assert widget.isVisible() and widget.isEnabled(), f"{phase[0]}: {widget.text()}"
        point = QPoint(12, widget.height() // 2) if isinstance(widget, QCheckBox) else widget.rect().center()
        QTest.mouseClick(widget, Qt.LeftButton, pos=point)

    def wait(predicate):
        while not predicate() and not errors and time.monotonic() < deadline:
            QTest.qWait(20)
        assert not errors, "\n".join(errors)
        assert predicate(), phase[0]

    def no_draft():
        assert getattr(window, "_generation_dialog", None) is None
        assert not (profile / "generation" / "drafts").exists()

    nav = next(window.navigation.item(index) for index in range(window.navigation.count())
               if window.navigation.item(index).text() == "Generate")
    window.navigation.scrollToItem(nav)
    QTest.mouseClick(window.navigation.viewport(), Qt.LeftButton,
                     pos=window.navigation.visualItemRect(nav).center())
    wait(lambda: hasattr(window, "generation_page") and window.generation_page.isVisible())
    page = window.generation_page
    no_draft()
    assert page.use_setup_button.isVisible()
    capture(window, "01_generate_saved_setup_entry")
    driver = qt_test_scope.own_timer(QTimer())
    driver.setInterval(25)

    def drive():
        try:
            assert time.monotonic() < deadline, phase[0]
            visible = [widget for widget in QApplication.topLevelWidgets() if widget.isVisible()]
            source = next((widget for widget in visible if isinstance(widget, GenerationSetupSourceDialog)), None)
            composer = next((widget for widget in visible if isinstance(widget, ManualGenerationSetupDialog)), None)
            browser = next((widget for widget in visible if isinstance(widget, SavedGenerationWorkDialog)), None)
            review = next((widget for widget in visible if isinstance(widget, GenerationRecipeDialog)), None)
            if phase[0] == "source" and source is not None:
                no_draft()
                assert source.manual.isChecked()
                capture(source, "02_manual_source")
                phase[0] = "compose"
                click(source.buttons.button(QDialogButtonBox.Ok))
            elif phase[0] == "compose" and composer is not None:
                no_draft()
                composer.name.setFocus()
                QTest.keyClick(composer.name, Qt.Key_A, Qt.ControlModifier)
                QTest.keyClicks(composer.name, setup_name)
                for kind, text in (("character", "silver hair"), ("style", "watercolor")):
                    composer.part_fields[kind].setFocus()
                    QTest.keyClicks(composer.part_fields[kind], text)
                phase[0] = "save_review"
                click(composer.review_button)
            elif phase[0] == "save_review" and composer is not None:
                assert composer.preview.isVisible()
                capture(composer, "03_review_authored_setup")
                phase[0] = "saved"
                click(composer.save_button)
            elif phase[0] == "saved" and composer is None:
                no_draft()
                saved = list((profile / "generation" / "recipes").glob("*.json"))
                assert len(saved) == 1
                recipe_path[0] = saved[0]
                original_recipe[0] = saved[0].read_bytes()
                assert load_recipe(saved[0])["name"] == setup_name
                assert page.isVisible()
                capture(window, "04_saved_return_without_draft")
                phase[0] = "done" if branch == "empty_create" else "browse"
                if branch != "empty_create":
                    QTimer.singleShot(0, lambda: click(page.use_setup_button))
            elif phase[0] in ("browse", "browse_repaired") and browser is not None:
                if browser._task is not None:
                    return
                no_draft()
                assert browser.selection_only
                assert not browser.import_button.isVisible()
                assert not browser.export_button.isVisible()
                assert not browser.swarm_setup_button.isVisible()
                if branch == "empty_create":
                    assert browser.tree.topLevelItemCount() == 0
                    assert not browser.open_button.isEnabled()
                    capture(browser, "02_empty_saved_setup_recovery")
                    phase[0] = "source"
                    click(browser.create_setup_button)
                    return
                row = next(browser.tree.topLevelItem(index)
                           for index in range(browser.tree.topLevelItemCount())
                           if browser.tree.topLevelItem(index).text(0) == setup_name)
                browser.tree.scrollToItem(row)
                QTest.mouseClick(browser.tree.viewport(), Qt.LeftButton,
                                 pos=browser.tree.visualItemRect(row).center())
                assert browser.open_button.isEnabled()
                capture(browser, "05_choose_saved_setup_before_new_draft")
                if branch == "cancel":
                    phase[0] = "done"
                    click(browser.close_button)
                else:
                    if branch in ("changed_file", "repaired_retry") and phase[0] == "browse":
                        # Simulate an external edit after the bounded list has loaded.
                        recipe_path[0].write_text("{ corrupt synthetic setup", encoding="utf-8")
                        phase[0] = "changed_hold"
                    elif branch == "late_changed":
                        # The source can change after the shell's first read,
                        # before the separate request loads its review.
                        original_review = window._review_saved_generation_setup
                        def changed_after_first_read(path):
                            recipe_path[0].write_text("{ corrupt synthetic setup", encoding="utf-8")
                            return original_review(path)
                        monkeypatch.setattr(window, "_review_saved_generation_setup", changed_after_first_read)
                        phase[0] = "late_hold"
                    else:
                        phase[0] = "apply_review"
                    click(browser.open_button)
            elif phase[0] in ("changed_hold", "late_hold"):
                footer = window.statusBar().footer
                if "Saved setup needs attention" not in footer.details.toPlainText():
                    return
                no_draft()
                assert footer.notice.isVisible()
                assert "No new draft was opened" in footer.details.toPlainText()
                click(footer.details_button)
                assert footer.details.isVisible()
                capture(window, "06_setup_changed_after_selection" if phase[0] == "late_hold"
                        else "06_changed_setup_refused")
                click(footer.details_button)
                if branch == "repaired_retry":
                    recipe_path[0].write_bytes(original_recipe[0])
                    assert load_recipe(recipe_path[0])["name"] == setup_name
                    phase[0] = "browse_repaired"
                    QTimer.singleShot(0, lambda: click(page.use_setup_button))
                else:
                    phase[0] = "done"
            elif phase[0] == "apply_review" and review is not None:
                assert not review.prompts.isChecked()
                click(review.prompts)
                assert prompt in review.preview.toPlainText()
                capture(review, "06_explicit_application_review")
                if branch == "cancel_review":
                    phase[0] = "done"
                    click(review.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel))
                else:
                    phase[0] = "applied"
                    click(review.apply_button)
        except Exception as exc:
            errors.append(f"{phase[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget, QDialog) and widget.isVisible():
                    widget.reject()

    driver.timeout.connect(drive)
    try:
        driver.start()
        click(page.create_setup_button if branch == "create_apply" else page.use_setup_button)
        wait(lambda: phase[0] in ("done", "applied"))
        driver.stop()
        if branch in ("create_apply", "repaired_retry"):
            request = window._generation_dialog
            wait(lambda: not request._pending)
            assert request.plan.request.positive_prompt == prompt
            assert request.plan.request.model_hash == ""
            assert request.binding is None and request.prepared is None
            capture(window, "07_applied_separate_image_request")
            draft_path = request._draft_path
            click(request.close_button)
            wait(lambda: window._generation_dialog is None and draft_path.is_file())
            assert load_plan(draft_path).request.positive_prompt == prompt
        else:
            no_draft()
        assert not (profile / "generation" / "jobs").exists()
        if branch not in ("changed_file", "late_changed"):
            assert recipe_path[0].read_bytes() == original_recipe[0]
        else:
            assert recipe_path[0].read_text(encoding="utf-8") == "{ corrupt synthetic setup"
        assert page.isVisible() and page.use_setup_button.isEnabled()
        capture(window, "08_return_to_generate")
        if capture_root:
            assert all(not report["issues"] for report in captures), [
                (report["name"], report["issues"]) for report in captures if report["issues"]]
            from tools.test_evidence import build_test_evidence
            from version import VERSION
            (output / "report.json").write_text(json.dumps({
                "route": f"Generate > Use Saved Setup > {branch}", "theme": theme,
                "captures": captures,
                "provenance": build_test_evidence(Path(__file__).resolve().parents[1], VERSION, Path(__file__)),
            }, indent=2), encoding="utf-8")
    finally:
        driver.stop()
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, QDialog) and widget.isVisible():
                widget.reject()
        if capture_root and theme == "light":
            apply_theme(qt_test_scope.app, "dark", False)
