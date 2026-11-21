"""Visible Generate entry keeps a new request separate from retained jobs."""

import time
import json
import os
from pathlib import Path

from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QFileDialog, QLabel, QLineEdit, QMessageBox, QWidget
from shiboken6 import isValid


def _wait_for(predicate, *, seconds=12):
    deadline = time.monotonic() + seconds
    while not predicate() and time.monotonic() < deadline:
        QTest.qWait(20)
    assert predicate()


def test_generate_empty_guidance_stays_beside_action_and_yields_to_draft(qt_test_scope):
    from qt_app.generation_page import GenerationPage

    class Draft(QWidget):
        workspace_closed = Signal()

    page = qt_test_scope.show(GenerationPage())
    page.resize(1220, 850)
    qt_test_scope.settle(2)
    assert page.empty_panel.isVisible()
    assert not page.draft_choice.isVisible()
    assert "Remix" in page.empty.text()
    assert 0 < page.empty.mapTo(page, QPoint(0, 0)).y() - page.begin_button.mapTo(page, QPoint(0, 0)).y() < 100

    page.media_choice.setCurrentIndex(page.media_choice.findData("video"))
    qt_test_scope.settle(2)
    assert "Wan2.2" in page.empty.text()
    assert not page.resume_button.isVisible()

    page.media_choice.setCurrentIndex(page.media_choice.findData("image"))
    draft = Draft()
    page.add_workspace(draft)
    qt_test_scope.settle(2)
    assert page.workspaces.isVisible()
    assert not any(label.isVisible() and "Create an image from a prompt" in label.text()
                   for label in page.findChildren(QLabel))
    assert not page.empty_panel.isVisible()
    assert page.draft_choice.isVisible()
    page.remove_workspace(draft)
    qt_test_scope.settle(2)
    assert page.empty_panel.isVisible()
    assert not page.draft_choice.isVisible()


def test_generate_entry_browse_outfits_then_apply_and_save_exact_text(monkeypatch, tmp_path, qt_test_scope):
    from core.character_database import CharacterDatabase
    from core.generation_planning import load_plan_with_digest
    from core.settings import AppSettings
    from qt_app import generation_workflow
    from qt_app.main_window import TagManagerWindow

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    monkeypatch.setattr(generation_workflow, "USER_DATA_DIR", tmp_path)
    monkeypatch.setattr(generation_workflow, "MODEL_RESOURCES_PATH", tmp_path / "models.json")
    settings = AppSettings()
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    capture_dir = os.environ.get("COLLECTIGEN_OUTFIT_BROWSER_CAPTURE_DIR")
    reports = []
    if capture_dir:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            QApplication.instance().setFont(QFont("Segoe UI", 10))
        apply_theme(QApplication.instance(), os.environ.get("COLLECTIGEN_OUTFIT_BROWSER_THEME", "dark"), False)
        output = Path(capture_dir)
        output.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr(visual, "OUTPUT", output)
    def capture(widget, name):
        if capture_dir:
            reports.append(visual.capture(QApplication.instance(), widget, name, 1920, 1080))
    window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False))
    records = CharacterDatabase(tmp_path / "characters")
    character = records.add_character("Synthetic Ada")
    other = records.add_character("Synthetic Bea")
    records.add_outfit("Silver Coat", character_ids=[character.id], sdxl_tags=["blue coat", "silver trim"])
    records.add_outfit("Boots", character_ids=[other.id], sdxl_tags=["brown boots"])
    records.add_outfit("Scarf", sdxl_tags=["red scarf"])
    window.state.characters = records
    navigation = window.navigation
    item = next(navigation.item(index) for index in range(navigation.count())
                if navigation.item(index).text() == "Generate")
    navigation.scrollToItem(item)
    QTest.mouseClick(navigation.viewport(), Qt.LeftButton, pos=navigation.visualItemRect(item).center())
    _wait_for(lambda: hasattr(window, "generation_page"))
    QTest.mouseClick(window.generation_page.begin_button, Qt.LeftButton)
    _wait_for(lambda: getattr(window, "_generation_dialog", None) is not None)
    dialog = window._generation_dialog
    advanced_index = next(index for index in range(dialog.tabs.count())
                          if dialog.tabs.tabText(index) == "Advanced")
    QTest.mouseClick(dialog.tabs.tabBar(), Qt.LeftButton,
                     pos=dialog.tabs.tabBar().tabRect(advanced_index).center())
    capture(dialog, "outfit_choose_character")
    initial_digest = dialog.plan.digest
    dialog.wearer_choice.setCurrentIndex(dialog.wearer_choice.findData(character.id))
    assert dialog.fragment_tree.topLevelItemCount() == 1
    assert dialog.fragment_tree.topLevelItem(0).text(1) == "blue coat, silver trim"
    capture(dialog, "outfit_associated")
    dialog.outfit_scope_choice.setCurrentIndex(dialog.outfit_scope_choice.findData("other"))
    assert dialog.fragment_tree.topLevelItem(0).text(1) == "brown boots"
    dialog.outfit_scope_choice.setCurrentIndex(dialog.outfit_scope_choice.findData("generic"))
    assert dialog.fragment_tree.topLevelItem(0).text(1) == "red scarf"
    capture(dialog, "outfit_generic")
    assert dialog.plan.digest == initial_digest
    dialog.outfit_scope_choice.setCurrentIndex(dialog.outfit_scope_choice.findData("associated"))
    assert dialog.advanced_tasks.currentIndex() == 0
    assert dialog.advanced_tasks.tabText(0) == "Reusable Prompt Text"
    assert dialog.advanced_tasks.tabText(1) == "Full Request JSON"
    row = dialog.fragment_tree.topLevelItem(0)
    assert dialog.fragment_tree.isVisible() and dialog.fragment_tree.visualItemRect(row).isValid()
    QTest.mouseClick(dialog.fragment_tree.viewport(), Qt.LeftButton,
                     pos=QPoint(24, dialog.fragment_tree.visualItemRect(row).center().y()))
    assert dialog.plan.knowledge_fragments[0]["included"] is True
    dialog.outfit_scope_choice.setCurrentIndex(dialog.outfit_scope_choice.findData("other"))
    assert "1 checked outfit detail" in dialog.outfit_scope_note.text()
    capture(dialog, "outfit_hidden_checked")
    QTest.mouseClick(dialog.advanced_tasks.tabBar(), Qt.LeftButton,
                     pos=dialog.advanced_tasks.tabBar().tabRect(1).center())
    assert dialog.advanced_json.isVisible() and not dialog.apply_fragments_button.isVisible()
    QTest.mouseClick(dialog.advanced_json.viewport(), Qt.LeftButton)
    QTest.keyClick(dialog.advanced_json, Qt.Key_End, Qt.ControlModifier)
    QTest.keyClicks(dialog.advanced_json, " ")
    pending_json = dialog.advanced_json.toPlainText()
    assert dialog.discard_advanced_button.isVisible()
    capture(dialog, "pending_full_json")
    QTest.mouseClick(dialog.advanced_tasks.tabBar(), Qt.LeftButton,
                     pos=dialog.advanced_tasks.tabBar().tabRect(0).center())
    assert dialog.fragment_tree.isVisible() and not dialog.apply_advanced_button.isVisible()
    QTest.mouseClick(dialog.apply_fragments_button, Qt.LeftButton)
    assert dialog.plan.request.positive_prompt == "blue coat, silver trim"
    capture(dialog, "outfit_applied")
    QTest.mouseClick(dialog.advanced_tasks.tabBar(), Qt.LeftButton,
                     pos=dialog.advanced_tasks.tabBar().tabRect(1).center())
    assert dialog.advanced_json.toPlainText() == pending_json
    assert dialog.apply_advanced_button.text() == "Review Replacement…"
    with monkeypatch.context() as messages:
        messages.setattr(QMessageBox, "warning", lambda *_args: QMessageBox.Cancel)
        QTest.mouseClick(dialog.apply_advanced_button, Qt.LeftButton)
    assert dialog.plan.request.positive_prompt == "blue coat, silver trim"
    assert dialog.advanced_json.toPlainText() == pending_json
    capture(dialog, "stale_json_kept")
    with monkeypatch.context() as messages:
        messages.setattr(QMessageBox, "warning", lambda *_args: QMessageBox.Discard)
        QTest.mouseClick(dialog.discard_advanced_button, Qt.LeftButton)
    assert not dialog._advanced_json_pending()
    assert json.loads(dialog.advanced_json.toPlainText())["request"]["positive_prompt"] == "blue coat, silver trim"
    saved_path = dialog._draft_path
    QTest.mouseClick(dialog.close_button, Qt.LeftButton)
    _wait_for(lambda: saved_path.is_file() and window._generation_dialog is None)
    saved, _digest = load_plan_with_digest(saved_path)
    assert saved.request.positive_prompt == "blue coat, silver trim"
    assert saved.knowledge_fragments[0]["included"] is True
    if capture_dir:
        assert not {Path(report["file"]).name: report["issues"] for report in reports if report["issues"]}
        (output / "report.json").write_text(json.dumps({"captures": reports}, indent=2), encoding="utf-8")


def test_generate_entry_invalid_expert_value_routes_to_correction_before_saved_draft(
    monkeypatch, tmp_path, qt_test_scope,
):
    from core.generation_planning import load_plan_with_digest
    from core.settings import AppSettings
    from qt_app import generation_workflow
    from qt_app.main_window import TagManagerWindow

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    monkeypatch.setattr(generation_workflow, "USER_DATA_DIR", tmp_path)
    monkeypatch.setattr(generation_workflow, "MODEL_RESOURCES_PATH", tmp_path / "models.json")
    settings = AppSettings()
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    capture_dir = os.environ.get("COLLECTIGEN_INVALID_REQUEST_CAPTURE_DIR")
    reports = []
    if capture_dir:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            QApplication.instance().setFont(QFont("Segoe UI", 10))
        apply_theme(QApplication.instance(), os.environ.get("COLLECTIGEN_INVALID_REQUEST_THEME", "dark"), False)
        output = Path(capture_dir)
        output.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr(visual, "OUTPUT", output)
    def capture(widget, name):
        if capture_dir:
            reports.append(visual.capture(QApplication.instance(), widget, name, 1220, 850))
    window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False))
    navigation = window.navigation
    item = next(navigation.item(index) for index in range(navigation.count())
                if navigation.item(index).text() == "Generate")
    navigation.scrollToItem(item)
    QTest.mouseClick(navigation.viewport(), Qt.LeftButton, pos=navigation.visualItemRect(item).center())
    _wait_for(lambda: hasattr(window, "generation_page"))
    QTest.mouseClick(window.generation_page.begin_button, Qt.LeftButton)
    _wait_for(lambda: getattr(window, "_generation_dialog", None) is not None)
    dialog = window._generation_dialog
    if capture_dir:
        dialog.resize(1220, 850)
        QTest.qWait(30)
    QTest.mouseClick(dialog.positive.viewport(), Qt.LeftButton)
    QTest.keyClicks(dialog.positive, "Synthetic portrait in soft light")
    capture(dialog, "request_start")
    dialog.tabs.currentWidget().ensureWidgetVisible(dialog.expert_settings)
    QTest.qWait(30)
    QTest.mouseClick(dialog.expert_settings, Qt.LeftButton,
                     pos=QPoint(12, dialog.expert_settings.height() // 2))
    assert dialog.expert_settings.isChecked()
    assert dialog.cfg_scale.isVisible()
    QTest.mouseClick(dialog.cfg_scale, Qt.LeftButton)
    QTest.keyClicks(dialog.cfg_scale, "7.5")
    assert dialog.plan.request.cfg_scale == 7.5
    QTest.keyClick(dialog.cfg_scale, Qt.Key_A, Qt.ControlModifier)
    QTest.keyClicks(dialog.cfg_scale, "7e")
    assert dialog.cfg_scale.text() == "7e" and dialog.plan.request.cfg_scale != "7e"
    assert "CFG scale" in dialog.workflow_context.labels["next_step"].text()
    assert not dialog.save_button.isEnabled() and not dialog.export_button.isEnabled()
    capture(dialog, "invalid_cfg")
    dialog.tabs.currentWidget().ensureWidgetVisible(dialog.expert_settings)
    QTest.qWait(30)
    QTest.mouseClick(dialog.expert_settings, Qt.LeftButton,
                     pos=QPoint(12, dialog.expert_settings.height() // 2))
    assert not dialog.expert_settings.isChecked()
    QTest.mouseClick(dialog.next_step_button, Qt.LeftButton)
    QTest.qWait(30)
    assert dialog.expert_settings.isChecked() and dialog.cfg_scale.isVisible()
    request_scroll = dialog.tabs.currentWidget()
    cfg_top = dialog.cfg_scale.mapTo(request_scroll.viewport(), QPoint(0, 0)).y()
    assert 0 <= cfg_top <= request_scroll.viewport().height() - dialog.cfg_scale.height()
    capture(dialog, "correction_focus")
    QTest.keyClick(dialog.cfg_scale, Qt.Key_A, Qt.ControlModifier)
    QTest.keyClicks(dialog.cfg_scale, "8")
    assert dialog.plan.request.cfg_scale == 8.0 and dialog.save_button.isEnabled()
    capture(dialog, "corrected_request")
    saved_path = dialog._draft_path
    QTest.mouseClick(dialog.close_button, Qt.LeftButton)
    _wait_for(lambda: saved_path.is_file() and window._generation_dialog is None)
    saved, _digest = load_plan_with_digest(saved_path)
    assert saved.request.cfg_scale == 8.0
    assert saved.request.positive_prompt == "Synthetic portrait in soft light"
    if capture_dir:
        assert not {Path(report["file"]).name: report["issues"] for report in reports if report["issues"]}
        (output / "report.json").write_text(json.dumps({"captures": reports}, indent=2), encoding="utf-8")


def test_generate_start_new_keeps_request_and_saved_draft_during_expert_history(
    monkeypatch, tmp_path, qt_test_scope,
):
    from core.generation_execution import GenerationExecutionService, SwarmLocalAdapter
    from core.generation_planning import load_plan_with_digest
    from core.settings import AppSettings
    from core.swarm_runtime import SwarmRuntimeManager, SwarmSnapshot
    from qt_app import generation_workflow
    from qt_app.main_window import TagManagerWindow

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    monkeypatch.setattr(generation_workflow, "USER_DATA_DIR", tmp_path)
    monkeypatch.setattr(generation_workflow, "MODEL_RESOURCES_PATH", tmp_path / "models.json")
    snapshot_calls = []
    monkeypatch.setattr(SwarmRuntimeManager, "snapshot", lambda _manager:
                        (snapshot_calls.append(True) or SwarmSnapshot(
                            "offline", "Offline", "Synthetic enrolled endpoint", True,
                            endpoint="http://127.0.0.1:7901", ownership="adopted")))
    storage = tmp_path / "generation"
    storage.mkdir()
    target = storage / "new-image-plan.json"
    history_calls = []
    receipt = {"job_id": "gen-" + "a" * 32, "state": "verified", "prepared": {"plan": {"goal": "Older image"}}}
    monkeypatch.setattr(
        GenerationExecutionService, "history",
        lambda _service: (history_calls.append("history") or [receipt]),
    )
    monkeypatch.setattr(GenerationExecutionService, "recover", lambda *_args, **_kwargs:
                        (_ for _ in ()).throw(AssertionError("No automatic recovery")))
    monkeypatch.setattr(SwarmLocalAdapter, "probe", lambda *_args, **_kwargs:
                        (_ for _ in ()).throw(AssertionError("No automatic probe")))
    settings = AppSettings()
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    app = QApplication.instance()
    native = app.testAttribute(Qt.AA_DontUseNativeDialogs)
    app.setAttribute(Qt.AA_DontUseNativeDialogs, True)
    capture_dir = os.environ.get("COLLECTIGEN_GENERATE_SAVED_DRAFT_CAPTURE_DIR")
    reports = []
    if capture_dir:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            app.setFont(QFont("Segoe UI", 10))
        theme = os.environ.get("COLLECTIGEN_GENERATE_SAVED_DRAFT_THEME", "dark")
        assert theme in {"dark", "light"}
        apply_theme(app, theme, False)
        output = Path(capture_dir)
        output.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr(visual, "OUTPUT", output)

    def capture(widget, name):
        if capture_dir:
            reports.append(visual.capture(app, widget, name, 1220, 850))
    try:
        window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False))
        navigation = window.navigation
        item = next(navigation.item(index) for index in range(navigation.count())
                    if navigation.item(index).text() == "Generate")
        navigation.scrollToItem(item)
        QTest.mouseClick(navigation.viewport(), Qt.LeftButton,
                         pos=navigation.visualItemRect(item).center())
        _wait_for(lambda: hasattr(window, "generation_page"))
        page = window.generation_page
        assert page.begin_button.text() == "Start New Image…"
        assert page.empty_panel.isVisible()
        if capture_dir:
            reports.append(visual.capture(app, window, "generate_empty", 1920, 1080))
        QTest.mouseClick(page.begin_button, Qt.LeftButton)
        _wait_for(lambda: getattr(window, "_generation_dialog", None) is not None)
        dialog = window._generation_dialog
        assert dialog.tabs.tabText(dialog.tabs.currentIndex()) == "Request"
        capture(dialog, "new_request")
        assert dialog.next_step_button.isVisible()
        assert not dialog.submit_button.isVisible()
        assert not dialog.load_button.isVisible()
        QTest.mouseClick(dialog.more_draft_actions_button, Qt.LeftButton)
        assert dialog.load_button.isVisible() and dialog.export_button.isVisible()
        capture(dialog, "draft_actions_open")
        QTest.mouseClick(dialog.more_draft_actions_button, Qt.LeftButton)
        assert "Image prompt" in dialog.workflow_context.labels["next_step"].text()
        assert not dialog.goal.isVisible() and not dialog.negative.isVisible()
        QTest.mouseClick(dialog.next_step_button, Qt.LeftButton)
        focused = app.focusWidget()
        assert dialog.tabs.currentIndex() == 0
        if not capture_dir:  # The screenshot helper may leave the app inactive.
            assert focused is not None and (
                focused is dialog.positive or dialog.positive.isAncestorOf(focused)
            ), focused
        assert snapshot_calls and dialog.endpoint.text() == "http://127.0.0.1:7901"
        assert dialog.adapter is None and dialog.binding is None and dialog.prepared is None
        QTest.mouseClick(dialog.tabs.tabBar(), Qt.LeftButton,
                         pos=dialog.tabs.tabBar().tabRect(4).center())
        assert dialog.tabs.tabText(dialog.tabs.currentIndex()) == "Readiness"
        dialog.tabs.currentWidget().ensureWidgetVisible(dialog.manual_connection)
        QTest.qWait(40)
        assert dialog.manual_connection.isVisible()
        QTest.mouseClick(dialog.manual_connection, Qt.LeftButton,
                         pos=QPoint(12, dialog.manual_connection.height() // 2))
        assert dialog.manual_connection.isChecked()
        assert dialog.endpoint.isVisible() and dialog.endpoint.text() == "http://127.0.0.1:7901"
        QTest.mouseClick(dialog.tabs.tabBar(), Qt.LeftButton,
                         pos=dialog.tabs.tabBar().tabRect(0).center())
        assert dialog.history_choice.count() == 0 and history_calls == []
        assert dialog.positive.isVisible()
        assert dialog.prompt_helpers_toggle.isVisible()
        assert not dialog.prompt_helpers_toggle.isChecked()
        assert not dialog.prompt_tag_search.isVisible()
        assert dialog.model_guidance_button.isVisible()
        assert not dialog.refresh_model_details_button.isVisible()
        assert dialog.output_customization.isVisible()
        assert not dialog.final_width.isVisible()
        assert dialog.optional_model_toggle.isVisible()
        assert not dialog.add_lora_button.isVisible()
        assert not dialog.save_recipe_button.isVisible()
        QTest.mouseClick(dialog.request_details_toggle, Qt.LeftButton,
                         pos=QPoint(12, dialog.request_details_toggle.height() // 2))
        QTest.mouseClick(dialog.goal, Qt.LeftButton)
        QTest.keyClicks(dialog.goal, "Keep the sculpture mood consistent")
        assert dialog.plan.goal == "Keep the sculpture mood consistent"
        assert not dialog.plan.request.positive_prompt
        assert "Image prompt" in dialog.workflow_context.labels["next_step"].text()
        QTest.mouseClick(dialog.request_details_toggle, Qt.LeftButton,
                         pos=QPoint(12, dialog.request_details_toggle.height() // 2))
        prompt = "A new synthetic cobalt sculpture in soft light"
        QTest.mouseClick(dialog.positive, Qt.LeftButton)
        QTest.keyClicks(dialog.positive, prompt)
        assert dialog.positive.toPlainText() == prompt
        QTest.mouseClick(dialog.request_details_toggle, Qt.LeftButton,
                         pos=QPoint(12, dialog.request_details_toggle.height() // 2))
        assert dialog.goal.isVisible() and dialog.negative.isVisible()
        QTest.mouseClick(dialog.negative, Qt.LeftButton)
        QTest.keyClicks(dialog.negative, "No lettering")
        assert dialog.plan.goal == "Keep the sculpture mood consistent"
        assert dialog.plan.request.negative_prompt == "No lettering"
        capture(dialog, "prompt_details_open")
        QTest.mouseClick(dialog.request_details_toggle, Qt.LeftButton,
                         pos=QPoint(12, dialog.request_details_toggle.height() // 2))
        assert not dialog.goal.isVisible() and not dialog.negative.isVisible()
        assert "2 entered" in dialog.request_details_toggle.text()
        assert dialog.positive.toPlainText() == prompt
        dialog.tabs.currentWidget().ensureWidgetVisible(dialog.prompt_helpers_toggle)
        QTest.qWait(50)
        QTest.mouseClick(dialog.prompt_helpers_toggle, Qt.LeftButton,
                         pos=QPoint(12, dialog.prompt_helpers_toggle.height() // 2))
        assert dialog.prompt_helpers_toggle.isChecked()
        assert dialog.prompt_tag_search.isVisible()
        assert dialog.positive.toPlainText() == prompt
        QTest.mouseClick(dialog.prompt_helpers_toggle, Qt.LeftButton,
                         pos=QPoint(12, dialog.prompt_helpers_toggle.height() // 2))
        assert not dialog.prompt_tag_search.isVisible()
        dialog.tabs.currentWidget().ensureWidgetVisible(dialog.output_customization)
        QTest.mouseClick(dialog.output_customization, Qt.LeftButton,
                         pos=QPoint(12, dialog.output_customization.height() // 2))
        assert dialog.final_width.isVisible() and dialog.size_width.isVisible()
        QTest.mouseClick(dialog.final_width, Qt.LeftButton)
        QTest.keyClick(dialog.final_width, Qt.Key_A, Qt.ControlModifier)
        QTest.keyClicks(dialog.final_width, "1536")
        QTest.keyClick(dialog.final_width, Qt.Key_Tab)
        QTest.mouseClick(dialog.final_height, Qt.LeftButton)
        QTest.keyClick(dialog.final_height, Qt.Key_A, Qt.ControlModifier)
        QTest.keyClicks(dialog.final_height, "1024")
        QTest.keyClick(dialog.final_height, Qt.Key_Tab)
        assert dialog.final_width.value() == 1536
        assert dialog.final_height.value() == 1024
        assert dialog.plan.target_context["output_goal"]["final_width"] == 1536
        capture(dialog, "custom_output_open")
        dialog.tabs.currentWidget().ensureWidgetVisible(dialog.output_customization)
        QTest.mouseClick(dialog.output_customization, Qt.LeftButton,
                         pos=QPoint(12, dialog.output_customization.height() // 2))
        assert not dialog.final_width.isVisible()
        assert "1536" in dialog.output_summary.text()
        dialog.tabs.currentWidget().ensureWidgetVisible(dialog.optional_model_toggle)
        QTest.mouseClick(dialog.optional_model_toggle, Qt.LeftButton,
                         pos=QPoint(12, dialog.optional_model_toggle.height() // 2))
        assert dialog.add_lora_button.isVisible()
        QTest.mouseClick(dialog.optional_model_toggle, Qt.LeftButton,
                         pos=QPoint(12, dialog.optional_model_toggle.height() // 2))
        assert not dialog.add_lora_button.isVisible()
        dialog.tabs.currentWidget().ensureWidgetVisible(dialog.request_tools_toggle)
        QTest.mouseClick(dialog.request_tools_toggle, Qt.LeftButton,
                         pos=QPoint(12, dialog.request_tools_toggle.height() // 2))
        assert dialog.save_recipe_button.isVisible() and dialog.load_recipe_button.isVisible()
        QTest.mouseClick(dialog.request_tools_toggle, Qt.LeftButton,
                         pos=QPoint(12, dialog.request_tools_toggle.height() // 2))
        assert not dialog.save_recipe_button.isVisible()

        advanced_index = next(index for index in range(dialog.tabs.count())
                              if dialog.tabs.tabText(index) == "Advanced")
        QTest.mouseClick(dialog.tabs.tabBar(), Qt.LeftButton,
                         pos=dialog.tabs.tabBar().tabRect(advanced_index).center())
        assert dialog.advanced_tasks.currentIndex() == 1
        QTest.mouseClick(dialog.advanced_tasks.tabBar(), Qt.LeftButton,
                         pos=dialog.advanced_tasks.tabBar().tabRect(0).center())
        assert dialog.fragment_empty_note.isVisible()
        assert not dialog.fragment_tree.isVisible()
        assert not dialog.fragment_actions_widget.isVisible()
        capture(dialog, "empty_advanced_fragments")
        QTest.mouseClick(dialog.advanced_tasks.tabBar(), Qt.LeftButton,
                         pos=dialog.advanced_tasks.tabBar().tabRect(1).center())
        QTest.mouseClick(dialog.advanced_json.viewport(), Qt.LeftButton)
        QTest.keyClick(dialog.advanced_json, Qt.Key_End, Qt.ControlModifier)
        QTest.keyClicks(dialog.advanced_json, " pending expert note")
        pending_text = dialog.advanced_json.toPlainText()
        assert pending_text.endswith(" pending expert note")
        assert dialog.discard_advanced_button.isVisible()
        QTest.mouseClick(dialog.tabs.tabBar(), Qt.LeftButton,
                         pos=dialog.tabs.tabBar().tabRect(0).center())
        QTest.mouseClick(dialog.positive.viewport(), Qt.LeftButton)
        QTest.keyClick(dialog.positive, Qt.Key_End, Qt.ControlModifier)
        QTest.keyClicks(dialog.positive, " in a gallery")
        prompt += " in a gallery"
        assert dialog.plan.request.positive_prompt == prompt
        QTest.mouseClick(dialog.tabs.tabBar(), Qt.LeftButton,
                         pos=dialog.tabs.tabBar().tabRect(advanced_index).center())
        assert dialog.advanced_json.toPlainText() == pending_text
        assert "changed after editing began" in dialog.advanced_pending_note.text()
        capture(dialog, "pending_advanced_json")
        with monkeypatch.context() as messages:
            messages.setattr(QMessageBox, "warning", lambda *_args: QMessageBox.Discard)
            QTest.mouseClick(dialog.discard_advanced_button, Qt.LeftButton)
        assert not dialog._advanced_json_pending()
        assert dialog.plan.request.positive_prompt == prompt
        assert json.loads(dialog.advanced_json.toPlainText())["request"]["positive_prompt"] == prompt
        QTest.mouseClick(dialog.tabs.tabBar(), Qt.LeftButton,
                         pos=dialog.tabs.tabBar().tabRect(0).center())

        def choose_visible_file():
            chooser = next((widget for widget in app.topLevelWidgets()
                            if isinstance(widget, QFileDialog) and widget.isVisible()), None)
            if chooser is None:
                if time.monotonic() >= chooser_deadline:
                    return
                QTimer.singleShot(20, choose_visible_file)
                return
            field = chooser.findChild(QLineEdit, "fileNameEdit")
            assert field is not None and field.isVisible()
            QTest.mouseClick(field, Qt.LeftButton)
            QTest.keyClick(field, Qt.Key_A, Qt.ControlModifier)
            QTest.keyClicks(field, str(target))
            assert field.text() == str(target)
            save = chooser.findChild(QDialogButtonBox).button(QDialogButtonBox.Save)
            assert save is not None and save.isEnabled()
            QTest.mouseClick(save, Qt.LeftButton)
            if chooser.isVisible():
                QTimer.singleShot(100, lambda: QTest.mouseClick(save, Qt.LeftButton)
                                  if isValid(chooser) and chooser.isVisible() else None)
            QTimer.singleShot(5000, lambda: chooser.reject()
                              if isValid(chooser) and chooser.isVisible() else None)

        chooser_deadline = time.monotonic() + 12
        QTimer.singleShot(0, choose_visible_file)
        QTest.mouseClick(dialog.save_button, Qt.LeftButton)
        _wait_for(lambda: target.is_file() and not dialog._pending)
        saved, _digest = load_plan_with_digest(target)
        assert saved.request.positive_prompt == prompt
        assert saved.goal == "Keep the sculpture mood consistent"
        assert saved.request.negative_prompt == "No lettering"
        assert saved.target_context["output_goal"]["final_width"] == 1536
        capture(dialog, "saved_request")
        assert history_calls == [] and dialog.tabs.currentIndex() == 0

        tabs = dialog.tabs.tabBar()
        QTest.mouseClick(tabs, Qt.LeftButton, pos=tabs.tabRect(3).center())
        assert dialog.history_button.text() == "Refresh Recent Jobs"
        QTest.mouseClick(dialog.history_button, Qt.LeftButton)
        _wait_for(lambda: dialog.history_choice.count() == 1 and not dialog._pending)
        assert history_calls == ["history"] and dialog.receipt is None
        assert not any(label.isVisible() and "Create an image from a prompt" in label.text()
                       for label in page.findChildren(QLabel))
        assert dialog.workflow_heading.text() == "Review generation jobs"
        assert "Older image" in dialog.workflow_context.labels["using"].text()
        assert dialog.workflow_context.labels["result"].text() == "The saved job outcome."
        capture(page, "review_recent_jobs")
        QTest.mouseClick(tabs, Qt.LeftButton, pos=tabs.tabRect(0).center())
        assert dialog.workflow_heading.text().startswith("Review a complete request")
        assert dialog.positive.toPlainText() == prompt
        assert load_plan_with_digest(target)[0].request.positive_prompt == prompt

        QTest.mouseClick(dialog.close_button, Qt.LeftButton)
        _wait_for(lambda: window._generation_dialog is None)
        QTest.mouseClick(page.begin_button, Qt.LeftButton)
        _wait_for(lambda: window._generation_dialog is not None)
        reopened = window._generation_dialog
        assert reopened.positive.toPlainText() == ""

        open_errors = []
        chooser_seen = []
        def choose_saved_file():
            chooser = next((widget for widget in app.topLevelWidgets()
                            if isinstance(widget, QFileDialog) and widget.isVisible()), None)
            if chooser is None:
                if time.monotonic() < chooser_deadline:
                    QTimer.singleShot(20, choose_saved_file)
                return
            chooser_seen.append(True)
            try:
                field = chooser.findChild(QLineEdit, "fileNameEdit")
                assert field is not None and field.isVisible()
                QTest.mouseClick(field, Qt.LeftButton)
                QTest.keyClick(field, Qt.Key_A, Qt.ControlModifier)
                QTest.keyClicks(field, target.name)
                QTest.keyClick(field, Qt.Key_Tab)
                assert [Path(path) for path in chooser.selectedFiles()] == [target]
                open_button = chooser.findChild(QDialogButtonBox).button(QDialogButtonBox.Open)
                assert open_button is not None and open_button.isEnabled()
                QTest.mouseClick(open_button, Qt.LeftButton)
                if chooser.isVisible():
                    QTimer.singleShot(100, lambda: QTest.mouseClick(open_button, Qt.LeftButton)
                                      if isValid(chooser) and chooser.isVisible() else None)
            except Exception as exc:
                open_errors.append(f"{type(exc).__name__}: {exc}")
                chooser.reject()
            QTimer.singleShot(5000, lambda: chooser.reject()
                              if isValid(chooser) and chooser.isVisible() else None)

        chooser_deadline = time.monotonic() + 20
        QTimer.singleShot(0, choose_saved_file)
        QTest.mouseClick(reopened.more_draft_actions_button, Qt.LeftButton)
        assert reopened.load_button.isVisible()
        QTest.mouseClick(reopened.load_button, Qt.LeftButton)
        assert not open_errors, open_errors
        deadline = time.monotonic() + 12
        while reopened.positive.toPlainText() != prompt and time.monotonic() < deadline:
            QTest.qWait(20)
        assert reopened.positive.toPlainText() == prompt, (
            chooser_seen, reopened.status.text(), reopened.draft_status.text(), tuple(reopened._pending))
        assert reopened.tabs.tabText(reopened.tabs.currentIndex()) == "Request"
        assert reopened.plan.request.positive_prompt == prompt
        assert reopened.plan.goal == "Keep the sculpture mood consistent"
        assert reopened.plan.request.negative_prompt == "No lettering"
        assert not reopened.goal.isVisible() and not reopened.negative.isVisible()
        assert "2 entered" in reopened.request_details_toggle.text()
        assert reopened.plan.target_context["output_goal"]["final_width"] == 1536
        assert not reopened.final_width.isVisible()
        assert "1536" in reopened.output_summary.text()
        assert reopened.plan.digest == load_plan_with_digest(target)[0].digest
        QTest.mouseClick(reopened.more_draft_actions_button, Qt.LeftButton)
        capture(reopened, "reopened_request")
        if capture_dir:
            assert not {Path(report["file"]).name: report["issues"] for report in reports if report["issues"]}
            (output / "report.json").write_text(json.dumps({"captures": reports}, indent=2), encoding="utf-8")
    finally:
        app.setAttribute(Qt.AA_DontUseNativeDialogs, native)
