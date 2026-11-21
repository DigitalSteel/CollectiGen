"""Visible Generate alternatives handoff without implying candidate readiness."""

import json
import os
import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QFileDialog, QLineEdit
from shiboken6 import isValid


def _wait_for(predicate, *, seconds=20):
    deadline = time.monotonic() + seconds
    while not predicate() and time.monotonic() < deadline:
        QTest.qWait(20)
    assert predicate()


def test_generate_alternatives_readiness_return_and_saved_group(monkeypatch, tmp_path, qt_test_scope):
    from core.generation_experiments import load_experiment
    from core.generation_execution import SwarmLocalAdapter
    from core.generation_planning import load_plan_with_digest
    from core.settings import AppSettings
    from core.swarm_runtime import SwarmRuntimeManager, SwarmSnapshot
    from qt_app import generation_workflow
    from qt_app.generation_saved_work_dialog import SavedGenerationWorkDialog
    from qt_app.main_window import TagManagerWindow

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    monkeypatch.setattr(generation_workflow, "USER_DATA_DIR", tmp_path)
    monkeypatch.setattr(generation_workflow, "MODEL_RESOURCES_PATH", tmp_path / "models.json")
    monkeypatch.setattr(SwarmRuntimeManager, "snapshot", lambda _manager: SwarmSnapshot(
        "offline", "Offline", "Synthetic offline runtime", True,
        endpoint="http://127.0.0.1:7901", ownership="adopted"))
    monkeypatch.setattr(SwarmLocalAdapter, "probe", lambda *_args, **_kwargs:
                        (_ for _ in ()).throw(AssertionError("Readiness navigation must not probe")))
    settings = AppSettings()
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    app = QApplication.instance()
    capture_dir = os.environ.get("COLLECTIGEN_GENERATE_ALTERNATIVES_CAPTURE_DIR")
    reports = []
    if capture_dir:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            app.setFont(QFont("Segoe UI", 10))
        theme = os.environ.get("COLLECTIGEN_GENERATE_ALTERNATIVES_THEME", "dark")
        assert theme in {"dark", "light"}
        apply_theme(app, theme, False)
        output = claim_output_directory(Path(capture_dir))
        visual.OUTPUT = output

    def capture(widget, name, width=1220, height=850):
        if capture_dir:
            reports.append(visual.capture(app, widget, name, width, height))

    window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False), size=(1920, 1080))
    item = next(window.navigation.item(index) for index in range(window.navigation.count())
                if window.navigation.item(index).text() == "Generate")
    QTest.mouseClick(window.navigation.viewport(), Qt.LeftButton,
                     pos=window.navigation.visualItemRect(item).center())
    _wait_for(lambda: hasattr(window, "generation_page"))
    page = window.generation_page
    assert page.begin_button.isVisible()
    QTest.mouseClick(page.begin_button, Qt.LeftButton)
    _wait_for(lambda: getattr(window, "_generation_dialog", None) is not None)
    owner = window._generation_dialog
    assert owner.tabs.tabText(owner.tabs.currentIndex()) == "Request"
    QTest.mouseClick(owner.positive, Qt.LeftButton)
    QTest.keyClicks(owner.positive, "Synthetic cobalt sculpture")
    _wait_for(lambda: owner.positive.toPlainText() == "Synthetic cobalt sculpture")
    owner.tabs.currentWidget().ensureWidgetVisible(owner.experiment_button)
    QTest.mouseClick(owner.experiment_button, Qt.LeftButton)
    _wait_for(lambda: owner._experiment_dialog is not None and owner._experiment_dialog.isVisible())
    group = owner._experiment_dialog
    assert not group.readiness_handoff.isVisible()
    QTest.mouseClick(group.group_name, Qt.LeftButton)
    QTest.keyClicks(group.group_name, "Synthetic seed comparison")
    QTest.mouseClick(group.axis, Qt.LeftButton)
    for _ in range(4):
        QTest.keyClick(group.axis, Qt.Key_Down)
    QTest.keyClick(group.axis, Qt.Key_Enter)
    assert group.axis.currentData() == "seed"
    assert group.values.isVisible()
    QTest.mouseClick(group.values, Qt.LeftButton)
    QTest.keyClicks(group.values, "11")
    QTest.keyClick(group.values, Qt.Key_Return)
    QTest.keyClicks(group.values, "12")
    assert group.build.isEnabled()
    assert "Enter between 1 and 32" not in group.status.text()
    capture(group, "comparison_choice")
    QTest.mouseClick(group.build, Qt.LeftButton)
    _wait_for(lambda: group.experiment is not None and group.digest is not None and not group.busy())
    saved_path = group.path
    saved, saved_digest = load_experiment(saved_path)
    assert saved_digest == group.digest and len(saved["candidates"]) == 2
    assert [row["plan"]["request"]["seed"] for row in saved["candidates"]] == [11, 12]
    assert not group.review.isEnabled() and group.readiness_button.isVisible()
    assert "generator has not been checked" in group.readiness_notice.text()
    first_item = group.tree.topLevelItem(0)
    QTest.mouseClick(group.tree.viewport(), Qt.LeftButton,
                     pos=group.tree.visualItemRect(first_item).center())
    selected_id = group.selected()[0]["id"]
    group_id = group.experiment["id"]
    digest = group.digest
    capture(group, "saved_group_blocked")

    QTest.mouseClick(group.readiness_button, Qt.LeftButton)
    assert not group.isVisible()
    assert owner.tabs.tabText(owner.tabs.currentIndex()) == "Readiness"
    assert owner.alternatives_return_button.isVisible()
    assert owner.adapter is None and owner.binding is None
    capture(owner, "readiness_handoff")
    QTest.mouseClick(owner.alternatives_return_button, Qt.LeftButton)
    assert group.isVisible() and owner._experiment_dialog is group
    assert group.experiment["id"] == group_id and group.digest == digest
    assert group.selected()[0]["id"] == selected_id
    assert not group.review.isEnabled()
    assert owner.positive.toPlainText() == "Synthetic cobalt sculpture"
    capture(group, "returned_group")

    QTest.mouseClick(group.close_button, Qt.LeftButton)
    assert not group.isVisible()
    owner.tabs.currentWidget().ensureWidgetVisible(owner.experiment_button)
    QTest.mouseClick(owner.experiment_button, Qt.LeftButton)
    assert group.isVisible() and group.experiment["id"] == group_id
    browser_deadline = time.monotonic() + 20
    browser_errors = []

    # A separate new-group draft must never masquerade as the saved group's settings.
    workspace_tabs = group.workspaces.tabBar()
    QTest.mouseClick(workspace_tabs, Qt.LeftButton,
                     pos=workspace_tabs.tabRect(0).center())
    assert group.build.isVisible() and not group.tree.isVisible()
    assert group.isVisible()
    QTest.mouseClick(group.group_name, Qt.LeftButton)
    QTest.keyClick(group.group_name, Qt.Key_A, Qt.ControlModifier)
    QTest.keyClicks(group.group_name, "Different guidance draft")
    QTest.mouseClick(group.axis, Qt.LeftButton)
    QTest.keyClick(group.axis, Qt.Key_Up)
    QTest.keyClick(group.axis, Qt.Key_Up)
    assert group.axis.currentData() == "cfg_scale"
    QTest.mouseClick(group.values, Qt.LeftButton)
    QTest.keyClick(group.values, Qt.Key_A, Qt.ControlModifier)
    QTest.keyClicks(group.values, "6")
    QTest.keyClick(group.values, Qt.Key_Return)
    QTest.keyClicks(group.values, "8")
    group.draft_first.click()
    assert group.build.isEnabled() and not group.draft_first.isChecked()
    assert group.isVisible()
    assert not group.status.isVisible()
    capture(group, "separate_new_group_draft")
    QTest.mouseClick(workspace_tabs, Qt.LeftButton,
                     pos=workspace_tabs.tabRect(1).center())
    assert group.workspaces.currentIndex() == 1
    assert group.tree.isVisible() and not group.group_name.isVisible()

    saved_bytes = saved_path.read_bytes()
    change_during_selection = True

    def open_saved_group():
        try:
            browser = next((widget for widget in QApplication.topLevelWidgets()
                            if isinstance(widget, SavedGenerationWorkDialog) and widget.isVisible()), None)
            if browser is None or browser.tree.topLevelItemCount() == 0 or browser._task is not None:
                assert time.monotonic() < browser_deadline
                QTimer.singleShot(25, open_saved_group)
                return
            row = next((browser.tree.topLevelItem(i) for i in range(browser.tree.topLevelItemCount())
                        if "Synthetic seed comparison" in browser.tree.topLevelItem(i).text(0)), None)
            assert row is not None
            QTest.mouseClick(browser.tree.viewport(), Qt.LeftButton,
                             pos=browser.tree.visualItemRect(row).center())
            assert browser.open_button.isEnabled()
            if change_during_selection:
                updated = {**saved, "name": "Changed while selected"}
                saved_path.write_text(json.dumps(updated), encoding="utf-8")
            QTest.mouseClick(browser.open_button, Qt.LeftButton)
        except Exception as exc:
            browser_errors.append(exc)
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget, SavedGenerationWorkDialog) and widget.isVisible():
                    widget.reject()

    QTimer.singleShot(0, open_saved_group)
    QTest.mouseClick(group.load, Qt.LeftButton)
    assert not browser_errors, browser_errors
    _wait_for(lambda: "selected saved group changed" in group.status.text() and not group.busy())
    assert group.experiment["id"] == group_id and group.digest == saved_digest
    assert group.path == saved_path
    assert json.loads(saved_path.read_bytes())["name"] == "Changed while selected"
    capture(group, "changed_saved_group_refused")

    saved_path.write_bytes(saved_bytes)
    change_during_selection = False
    browser_deadline = time.monotonic() + 20
    QTimer.singleShot(0, open_saved_group)
    QTest.mouseClick(group.load, Qt.LeftButton)
    assert not browser_errors, browser_errors
    _wait_for(lambda: "Group reopened" in group.status.text() and not group.busy())
    assert group.experiment["id"] == group_id
    assert group.path == saved_path
    assert len(group.experiment["candidates"]) == 2
    assert "Synthetic seed comparison" in group.group_summary.text()
    assert "Different guidance draft" not in group.group_summary.text()
    assert not group.review.isEnabled() and group.readiness_button.isVisible()
    assert owner.positive.toPlainText() == "Synthetic cobalt sculpture"
    capture(group, "reopened_saved_group")
    QTest.mouseClick(workspace_tabs, Qt.LeftButton,
                     pos=workspace_tabs.tabRect(0).center())
    assert group.group_name.text() == "Different guidance draft"
    assert group.axis.currentData() == "cfg_scale"
    assert group.values.toPlainText() == "6\n8"
    assert not group.draft_first.isChecked()
    QTest.mouseClick(workspace_tabs, Qt.LeftButton,
                     pos=workspace_tabs.tabRect(1).center())
    original_request = owner.plan.to_dict()
    selected_row = group.tree.topLevelItem(1)
    QTest.mouseClick(group.tree.viewport(), Qt.LeftButton,
                     pos=group.tree.visualItemRect(selected_row).center())
    chosen = group.selected()[0]
    assert chosen["plan"]["request"]["seed"] == 12
    assert group.use.isVisible() and group.use.isEnabled()
    assert group.use.text() == "Create Draft from Candidate…"
    capture(group, "selected_candidate_draft_action")
    QTest.mouseClick(group.use, Qt.LeftButton)
    _wait_for(lambda: window._generation_dialog is not owner and not group.isVisible())
    draft = window._generation_dialog
    assert draft.plan.plan_id != chosen["plan"]["plan_id"]
    assert draft.plan.request.seed == 12
    assert draft.plan.request.positive_prompt == "Synthetic cobalt sculpture"
    assert draft.adapter is None and draft.binding is None and draft.prepared is None
    assert owner.plan.to_dict() == original_request
    assert load_experiment(saved_path)[1] == saved_digest
    capture(draft, "candidate_draft_request")

    target = draft.storage_root / "selected-candidate-draft.json"
    native = app.testAttribute(Qt.AA_DontUseNativeDialogs)
    app.setAttribute(Qt.AA_DontUseNativeDialogs, True)
    try:
        def choose_file(role):
            errors = []
            deadline = time.monotonic() + 15
            def select():
                chooser = next((widget for widget in app.topLevelWidgets()
                                if isinstance(widget, QFileDialog) and widget.isVisible()), None)
                if chooser is None:
                    if time.monotonic() < deadline:
                        QTimer.singleShot(25, select)
                    else:
                        errors.append("The visible draft file chooser did not open.")
                    return
                try:
                    field = chooser.findChild(QLineEdit, "fileNameEdit")
                    assert field is not None and field.isVisible()
                    QTest.mouseClick(field, Qt.LeftButton)
                    QTest.keyClick(field, Qt.Key_A, Qt.ControlModifier)
                    QTest.keyClicks(field, str(target) if role == QDialogButtonBox.Save else target.name)
                    QTest.keyClick(field, Qt.Key_Tab)
                    button = chooser.findChild(QDialogButtonBox).button(role)
                    assert button is not None and button.isEnabled()
                    QTest.mouseClick(button, Qt.LeftButton)
                    if chooser.isVisible():
                        QTimer.singleShot(100, lambda: QTest.mouseClick(button, Qt.LeftButton)
                                          if isValid(chooser) and chooser.isVisible() else None)
                except Exception as exc:
                    errors.append(f"{type(exc).__name__}: {exc}")
                    chooser.reject()
                QTimer.singleShot(5000, lambda: chooser.reject()
                                  if isValid(chooser) and chooser.isVisible() else None)
            QTimer.singleShot(0, select)
            return errors

        save_errors = choose_file(QDialogButtonBox.Save)
        QTest.mouseClick(draft.save_button, Qt.LeftButton)
        assert not save_errors, save_errors
        _wait_for(lambda: target.is_file() and not draft._pending)
        saved_draft, _ = load_plan_with_digest(target)
        assert saved_draft.digest == draft.plan.digest
        capture(draft, "saved_candidate_draft")

        QTest.mouseClick(draft.close_button, Qt.LeftButton)
        _wait_for(lambda: draft not in page._dialogs)
        QTest.mouseClick(page.begin_button, Qt.LeftButton)
        _wait_for(lambda: window._generation_dialog not in (None, owner, draft))
        reopened = window._generation_dialog
        assert reopened is not owner and reopened is not draft
        open_errors = choose_file(QDialogButtonBox.Open)
        QTest.mouseClick(reopened.more_draft_actions_button, Qt.LeftButton)
        assert reopened.load_button.isVisible()
        QTest.mouseClick(reopened.load_button, Qt.LeftButton)
        assert not open_errors, open_errors
        _wait_for(lambda: reopened.plan.digest == saved_draft.digest and not reopened._pending)
        assert reopened.plan.request.seed == 12
        assert reopened.plan.request.positive_prompt == "Synthetic cobalt sculpture"
        assert reopened.adapter is None and reopened.binding is None and reopened.prepared is None
        assert owner.plan.to_dict() == original_request
        assert load_experiment(saved_path)[1] == saved_digest
        capture(reopened, "reopened_candidate_draft")
    finally:
        app.setAttribute(Qt.AA_DontUseNativeDialogs, native)
    if capture_dir:
        assert len(reports) == 11 and all(not row["issues"] for row in reports)
        (output / "report.json").write_text(json.dumps({"captures": reports}, indent=2), encoding="utf-8")
