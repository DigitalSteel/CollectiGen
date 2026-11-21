"""Resume an image draft from Generate without an incidental new workspace."""
from __future__ import annotations

import os
import time
from pathlib import Path

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication


@pytest.mark.parametrize("branch", ("empty", "cancel", "existing_cancel", "changed",
                                    "changed_valid", "resume"))
def test_generate_resume_draft_chooses_before_workspace(monkeypatch, tmp_path, qt_test_scope, branch):
    from core.generation_execution import SwarmLocalAdapter
    from core.generation_planning import GenerationPlan, save_plan
    from core.settings import AppSettings
    from qt_app import generation_workflow, main_window
    from qt_app.generation_saved_work_dialog import SavedGenerationWorkDialog

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    profile = tmp_path / "profile"
    monkeypatch.setattr(main_window, "USER_DATA_DIR", profile)
    monkeypatch.setattr(generation_workflow, "USER_DATA_DIR", profile)
    monkeypatch.setattr(generation_workflow, "MODEL_RESOURCES_PATH", tmp_path / "models.json")
    monkeypatch.setattr(SwarmLocalAdapter, "probe", lambda *_args, **_kwargs:
                        (_ for _ in ()).throw(AssertionError("Resuming a draft must not probe a generator")))
    saved = profile / "generation" / "drafts" / "silver-portrait.json"
    if branch != "empty":
        save_plan(saved, GenerationPlan.create(None).revise({
            "goal": "Silver portrait", "positive_prompt": "silver hair, soft light",
        }))
    settings = AppSettings()
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    window = qt_test_scope.show(main_window.TagManagerWindow(
        settings=settings, genuinely_new_profile=False,
    ))
    window.resize(1920, 1080)
    nav = next(window.navigation.item(index) for index in range(window.navigation.count())
               if window.navigation.item(index).text() == "Generate")
    window.navigation.scrollToItem(nav)
    QTest.mouseClick(window.navigation.viewport(), Qt.LeftButton,
                     pos=window.navigation.visualItemRect(nav).center())
    deadline = time.monotonic() + 35
    while not hasattr(window, "generation_page") and time.monotonic() < deadline:
        qt_test_scope.settle(2)
    assert hasattr(window, "generation_page")
    page = window.generation_page
    assert page.active_workspace() is None and page.draft_choice.count() == 0
    existing = None
    if branch == "existing_cancel":
        QTest.mouseClick(page.begin_button, Qt.LeftButton)
        existing = page.active_workspace()
        assert existing is not None and page.draft_choice.count() == 1

    capture_root = os.environ.get("COLLECTIGEN_RESUME_DRAFT_CAPTURE_DIR")
    captures = []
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
        theme = os.environ.get("COLLECTIGEN_RESUME_DRAFT_THEME", "dark")
        assert theme in {"dark", "light"}
        apply_theme(qt_test_scope.app, theme, False)
        output = claim_output_directory(Path(capture_root) / branch)
        visual.OUTPUT = output

        def capture(widget, name):
            report = visual.capture(qt_test_scope.app, widget, name,
                                    1920 if widget is window else 840,
                                    1080 if widget is window else 580)
            captures.append(report)
    else:
        def capture(_widget, _name):
            return

    capture(window, "01_generate_entry")
    phase = ["browse"]
    errors = []
    driver = qt_test_scope.own_timer(QTimer())
    driver.setInterval(25)

    def drive():
        try:
            assert time.monotonic() < deadline, phase[0]
            browser = next((widget for widget in QApplication.topLevelWidgets()
                            if isinstance(widget, SavedGenerationWorkDialog)
                            and widget.isVisible()), None)
            if phase[0] == "browse" and browser is not None and browser._task is None:
                assert browser.kind == "drafts" and browser.selection_only
                assert page.active_workspace() is existing
                assert page.draft_choice.count() == (1 if existing is not None else 0)
                assert browser.import_button.isHidden() and browser.export_button.isHidden()
                if branch == "empty":
                    assert browser.tree.topLevelItemCount() == 0
                    assert "No saved image drafts" in browser.status.text()
                    assert not browser.open_button.isEnabled()
                    capture(browser, "02_empty_choice")
                    phase[0] = "opened"
                    QTest.mouseClick(browser.create_setup_button, Qt.LeftButton)
                    return
                assert browser.tree.topLevelItemCount() == 1
                row = browser.tree.topLevelItem(0)
                QTest.mouseClick(browser.tree.viewport(), Qt.LeftButton,
                                 pos=browser.tree.visualItemRect(row).center())
                assert browser.open_button.isEnabled()
                capture(browser, "02_saved_choice")
                if branch in {"cancel", "existing_cancel"}:
                    phase[0] = "done"
                    QTest.mouseClick(browser.close_button, Qt.LeftButton)
                    return
                if branch == "changed":
                    saved.write_text("{changed and unreadable", encoding="utf-8")
                    phase[0] = "changed_hold"
                elif branch == "changed_valid":
                    save_plan(saved, GenerationPlan.create(None).revise({
                        "goal": "Changed elsewhere", "positive_prompt": "another prompt",
                    }), expected_digest=browser._selected_item()["content_digest"])
                    phase[0] = "changed_hold"
                else:
                    phase[0] = "opened"
                QTest.mouseClick(browser.open_button, Qt.LeftButton)
            elif phase[0] == "changed_hold":
                footer = window.statusBar().footer
                if "Image draft needs attention" not in footer.details.toPlainText():
                    return
                assert page.active_workspace() is None and page.draft_choice.count() == 0
                capture(window, "03_changed_file_hold")
                phase[0] = "done"
            elif phase[0] == "opened":
                dialog = page.active_workspace()
                if dialog is None:
                    return
                assert page.draft_choice.count() == 1
                if branch == "resume":
                    assert dialog.plan.goal == "Silver portrait"
                    assert dialog.plan.request.positive_prompt == "silver hair, soft light"
                    assert page.draft_choice.currentText() == "Draft: silver-portrait"
                else:
                    assert branch == "empty" and dialog.plan.request.positive_prompt == ""
                assert not dialog.has_active_background_work()
                capture(window, "03_opened_workspace")
                phase[0] = "done"
        except Exception as exc:
            errors.append(repr(exc))
            phase[0] = "done"
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget, SavedGenerationWorkDialog) and widget.isVisible():
                    widget.reject()

    driver.timeout.connect(drive)
    driver.start()
    QTest.mouseClick(page.resume_button, Qt.LeftButton)
    while phase[0] != "done" and not errors and time.monotonic() < deadline:
        QTest.qWait(20)
    driver.stop()
    assert not errors, "\n".join(errors)
    assert phase[0] == "done"
    if branch in {"cancel", "existing_cancel", "changed", "changed_valid"}:
        assert page.active_workspace() is existing
        assert page.draft_choice.count() == (1 if existing is not None else 0)
    if capture_root:
        assert captures and not any(report["issues"] for report in captures)
