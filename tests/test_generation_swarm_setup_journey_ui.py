"""Visible Generate -> SwarmUI Setup -> retained-plan return, using synthetic state."""
from __future__ import annotations

import os
import time
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest


def _click_list(view, text):
    item = next(view.item(index) for index in range(view.count())
        if view.item(index).text() == text)
    view.scrollToItem(item)
    QTest.mouseClick(view.viewport(), Qt.LeftButton,
        pos=view.visualItemRect(item).center())


def test_generate_plan_opens_task_led_swarm_setup_and_returns_unchanged(
        monkeypatch, tmp_path, qt_test_scope):
    from core.generation_execution import SwarmLocalAdapter
    from core.generation_planning import load_plan
    from core.settings import AppSettings
    from qt_app import generation_workflow, main_window

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    profile = tmp_path / "profile"
    monkeypatch.setattr(main_window, "USER_DATA_DIR", profile)
    monkeypatch.setattr(generation_workflow, "USER_DATA_DIR", profile)
    monkeypatch.setattr(generation_workflow, "MODEL_RESOURCES_PATH", tmp_path / "models.json")
    monkeypatch.setattr(SwarmLocalAdapter, "probe", lambda *_a, **_kw:
        (_ for _ in ()).throw(AssertionError("No generator probe is part of Setup navigation")))
    saved = tmp_path / "saved-for-setup.json"
    monkeypatch.setattr("qt_app.generation_dialog.QFileDialog.getSaveFileName",
        lambda *_a, **_kw: (str(saved), ""))
    settings = AppSettings()
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    window = qt_test_scope.show(main_window.TagManagerWindow(
        settings=settings, genuinely_new_profile=False), size=(1920, 1080))

    capture_root = os.environ.get("COLLECTIGEN_SWARM_SETUP_CAPTURE_DIR")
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
            qt_test_scope.app.setFont(QFont("Segoe UI", 10))
        theme = os.environ.get("COLLECTIGEN_SWARM_SETUP_THEME", "dark")
        assert theme in {"dark", "light"}
        apply_theme(qt_test_scope.app, theme, False)
        visual.OUTPUT = claim_output_directory(Path(capture_root))

        def capture(widget, name):
            reports.append(visual.capture(qt_test_scope.app, widget, name,
                                          1920 if widget is window else 1220,
                                          1080 if widget is window else 850))
    else:
        def capture(_widget, _name):
            return

    _click_list(window.navigation, "Generate")
    deadline = time.monotonic() + 15
    while not hasattr(window, "generation_page") and time.monotonic() < deadline:
        qt_test_scope.settle(2)
    page = window.generation_page
    QTest.mouseClick(page.begin_button, Qt.LeftButton)
    dialog = page.active_workspace()
    assert dialog is not None
    while dialog._pending and time.monotonic() < deadline:
        qt_test_scope.settle(2)
    assert not dialog._pending
    dialog.positive.setFocus()
    QTest.keyClicks(dialog.positive, "Synthetic night garden")
    qt_test_scope.settle()
    before = dialog.plan.to_dict()
    readiness = next(index for index in range(dialog.tabs.count())
        if dialog.tabs.tabText(index) == "Readiness")
    tabs = dialog.tabs.tabBar()
    QTest.mouseClick(tabs, Qt.LeftButton, pos=tabs.tabRect(readiness).center())
    assert dialog.setup_button.isVisible()
    capture(dialog, "01_generation_readiness")
    QTest.mouseClick(dialog.setup_button, Qt.LeftButton)
    while (not saved.exists() or getattr(window, "_generation_setup_return", None) is None) and time.monotonic() < deadline:
        qt_test_scope.settle(2)
    assert saved.exists() and load_plan(saved).to_dict() == before
    assert not dialog.isVisible()

    panel = window.setup_page.swarm_runtime
    assert panel.return_to_request_button.isVisible()
    assert panel.task_nav.currentRow() == 0
    capture(window, "02_connect_or_install")
    _click_list(panel.task_nav, "Maintenance")
    assert panel.configuration_backups_button.isVisible()
    assert panel.return_to_request_button.isVisible()
    capture(window, "03_maintenance")
    _click_list(panel.task_nav, "Connect or install")
    assert panel.use_existing_button.isVisible()
    QTest.mouseClick(panel.return_to_request_button, Qt.LeftButton)
    qt_test_scope.settle()
    assert dialog.isVisible() and dialog.plan.to_dict() == before
    assert dialog.positive.toPlainText() == "Synthetic night garden"
    assert window.navigation.currentItem().text() == "Generate"
    assert getattr(window, "_generation_setup_return", None) is None
    capture(dialog, "04_generation_return")
    if capture_root:
        assert len(reports) == 4 and not any(report["issues"] for report in reports)
    dialog.close()
