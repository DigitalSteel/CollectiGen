"""Synthetic visible Rules entry, non-native file selection and exact Pack completion."""
from __future__ import annotations

import json
import os
from pathlib import Path

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QImage, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QAbstractButton, QDialogButtonBox, QFileDialog, QLineEdit


def test_rules_pack_export_import_cancel_and_saved_completion(monkeypatch, tmp_path, qt_test_scope):
    from core import TagDatabase
    from core.app_state import AppState
    from core.settings import AppSettings
    from core.knowledge_pack import export_knowledge_pack
    from qt_app import automation_page, main_window, knowledge_pack_actions
    from qt_app.knowledge_pack_dialog import KnowledgePackExportDialog, KnowledgePackImportDialog
    from qt_app.components import window_status_footer

    def seed(root, tag):
        user = root / "data" / "user"; user.mkdir(parents=True)
        defaults = root / "data" / "defaults"; defaults.mkdir(parents=True)
        (defaults / "foundation_tags.json").write_text('{"schema_version":5,"tags":[],"merge_rules":[]}', encoding="utf-8")
        (defaults / "categories.json").write_text('{"schema_version":4,"categories":[{"id":"other","name":"Other"}]}', encoding="utf-8")
        (user / "tags.json").write_text(json.dumps({"schema_version":5,"tags":[{
            "id":tag,"display":tag,"category":"other"}],"merge_rules":[]}), encoding="utf-8")
        (defaults / "automation_rules.json").write_text("{}", encoding="utf-8")
        return user, defaults

    root = tmp_path / "destination"; user, defaults = seed(root, "existing_trait")
    source = tmp_path / "source"; seed(source, "new_outfit_trait")
    incoming = export_knowledge_pack(source, source / "incoming.zip")
    output_pack = root / "shared.zip"
    before = (user / "tags.json").read_bytes()
    for module in (automation_page, main_window):
        monkeypatch.setattr(module, "USER_DATA_DIR", user)
        monkeypatch.setattr(module, "DEFAULTS_DIR", defaults)
    monkeypatch.setattr(knowledge_pack_actions, "__file__", str(root / "qt_app" / "knowledge_pack_actions.py"))
    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    settings = AppSettings(); settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False; settings.check_updates_on_startup = False
    knowledge = TagDatabase(user / "tags.json")
    state = AppState(settings=settings, knowledge=knowledge)
    app = qt_test_scope.app
    capture_root = os.environ.get("COLLECTIGEN_PACK_CAPTURE_DIR")
    captures = []
    if capture_root:
        from qt_app.theme import apply_theme
        from PySide6.QtGui import QFont, QFontDatabase
        from tools.test_evidence import claim_output_directory
        for name in ("segoeui.ttf", "segoeuib.ttf"):
            assert QFontDatabase.addApplicationFont(str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / name)) >= 0
        app.setFont(QFont("Segoe UI", 10))
        apply_theme(app, os.environ.get("COLLECTIGEN_PACK_THEME", "dark"), False)
        output = claim_output_directory(Path(capture_root))
    window = qt_test_scope.show(main_window.TagManagerWindow(settings=settings, state=state, genuinely_new_profile=False))
    window.resize(1920, 1080); qt_test_scope.settle(3)

    def capture(stage, dialog=None):
        if not capture_root: return
        canvas = QImage(1920, 1080, QImage.Format_ARGB32); canvas.fill(Qt.black)
        painter = QPainter(canvas); painter.drawPixmap(0, 0, window.grab())
        if dialog is not None:
            painter.drawPixmap(QPoint((1920-dialog.width())//2, (1080-dialog.height())//2), dialog.grab())
        painter.end()
        path = output / f"{len(captures)+1:02d}_{stage}.png"; assert canvas.save(str(path))
        captures.append({"stage":stage,"file":str(path)})

    def click(widget):
        assert widget.isVisible() and widget.isEnabled()
        QTest.mouseClick(widget, Qt.LeftButton)

    item = next(window.navigation.item(i) for i in range(window.navigation.count())
                if window.navigation.item(i).text() == "Rules & Automation")
    window.navigation.scrollToItem(item)
    QTest.mouseClick(window.navigation.viewport(), Qt.LeftButton, pos=window.navigation.visualItemRect(item).center())
    page = window.automation_page
    qt_test_scope.settle(3)
    tabs = window.command_bar.tabs
    index = next(i for i in range(tabs.count()) if tabs.tabData(i) == "Knowledge Packs")
    QTest.mouseClick(tabs, Qt.LeftButton, pos=tabs.tabRect(index).center())
    qt_test_scope.settle(2); capture("pack_entry")
    def command(label):
        return next(button for button in window.command_bar.findChildren(QAbstractButton)
                    if button.isVisible() and button.text().replace("&", "") == label)

    # The static file API uses the same visible Qt chooser, forced non-native
    # for deterministic keyboard interaction; no file choice is injected.
    def choose_file(parent, title, *_args, **_kwargs):
        dialog = QFileDialog(parent, title)
        dialog.setOption(QFileDialog.DontUseNativeDialog, True)
        saving = title.startswith("Export")
        dialog.setAcceptMode(QFileDialog.AcceptSave if saving else QFileDialog.AcceptOpen)
        dialog.setFileMode(QFileDialog.AnyFile if saving else QFileDialog.ExistingFile)
        return (dialog.selectedFiles()[0], "ZIP") if dialog.exec() else ("", "")
    monkeypatch.setattr(knowledge_pack_actions.QFileDialog, "getSaveFileName", choose_file)
    monkeypatch.setattr(knowledge_pack_actions.QFileDialog, "getOpenFileName", choose_file)
    mode = ["export"]; driven = set(); errors = []
    driver = QTimer(); driver.setInterval(30)
    def drive():
        dialog = QApplication.activeModalWidget()
        if dialog is None or dialog in driven: return
        driven.add(dialog)
        try:
            if isinstance(dialog, QFileDialog):
                field = dialog.findChild(QLineEdit, "fileNameEdit")
                assert field is not None
                field.setFocus(); QTest.keyClick(field, Qt.Key_A, Qt.ControlModifier)
                QTest.keyClicks(field, str(output_pack if mode[0] == "export" else incoming))
                click(dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Save if mode[0] == "export" else QDialogButtonBox.Open))
            else:
                assert isinstance(dialog, (KnowledgePackExportDialog, KnowledgePackImportDialog))
                index = dialog.model.index(0, 0)
                assert index.isValid()
                QTest.mouseClick(dialog.table.viewport(), Qt.LeftButton, pos=dialog.table.visualRect(index).center())
                assert "Stable ID:" in dialog.selected_details.toPlainText()
                if isinstance(dialog, KnowledgePackImportDialog):
                    dialog.review_filter.setFocus(); QTest.keyClick(dialog.review_filter, Qt.Key_Down)
                    assert dialog.model.total_count == 0
                    assert "No items need attention" in dialog.result_status.text()
                    QTest.keyClick(dialog.review_filter, Qt.Key_Up)
                    assert dialog.model.total_count > 0
                    index = dialog.model.index(0, 0)
                    QTest.mouseClick(dialog.table.viewport(), Qt.LeftButton, pos=dialog.table.visualRect(index).center())
                capture(mode[0] + "_review", dialog)
                if mode[0] == "cancel": click(dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel))
                else: click(dialog.export_button if mode[0] == "export" else dialog.apply_button)
        except BaseException as exc:
            errors.append(f"{type(exc).__name__}: {exc}"); dialog.reject()
    driver.timeout.connect(drive); driver.start()
    try:
        click(command("Export Knowledge Pack…"))
        assert not errors, errors
        assert output_pack.exists()
        assert "Knowledge Pack exported: shared.zip" in window_status_footer(window).notice.text()
        capture("export_complete")
        mode[0] = "cancel"; driven.clear()
        click(command("Import Knowledge Pack…"))
        assert not errors, errors
        assert (user / "tags.json").read_bytes() == before
        mode[0] = "import"; driven.clear()
        click(command("Import Knowledge Pack…"))
        assert not errors, errors
        assert "new_outfit_trait" in TagDatabase(user / "tags.json").tags
        assert "Import complete" in window_status_footer(window).notice.text()
        assert "Restart CollectiGen to reload Knowledge" in window_status_footer(window).notice.text()
        capture("import_complete")
    finally: driver.stop()
    if capture_root:
        (output / "report.json").write_text(json.dumps({"scope":"visible Rules Pack export, import cancellation and saved completion",
            "backend":"non-native synthetic Qt chooser","captures":captures,
            "geometry":"Modal geometry traversal is a separate component check; these are ordered journey captures."}, indent=2), encoding="utf-8")


def test_pack_hold_filter_and_full_selected_reason_are_bounded(tmp_path, qt_test_scope):
    from core.knowledge_pack import KnowledgePackImportPlan, KnowledgePackRecordDecision
    from qt_app.knowledge_pack_dialog import KnowledgePackImportDialog
    reason = "Keep this exact existing character trait. <b>literal evidence</b> " * 45
    decisions = tuple(KnowledgePackRecordDecision(f"trait_{i}", "tag", f"Character trait {i}",
        "hold" if i == 204 else "add", reason if i == 204 else "New reviewed trait") for i in range(205))
    plan = KnowledgePackImportPlan(str(tmp_path / "synthetic.zip"), "pack", "authority", 8,
        "explicit", (("tags", 205),), (), record_decisions=decisions)
    app = qt_test_scope.app
    capture_root = os.environ.get("COLLECTIGEN_PACK_CAPTURE_DIR")
    if capture_root:
        from qt_app.theme import apply_theme
        from PySide6.QtGui import QFont
        app.setFont(QFont("Segoe UI", 10))
        apply_theme(app, os.environ.get("COLLECTIGEN_PACK_THEME", "dark"), False)
    dialog = qt_test_scope.show(KnowledgePackImportDialog(plan)); qt_test_scope.settle(2)
    assert dialog.model.loaded_count == 200 and dialog.model.total_count == 205
    assert not dialog.apply_button.isEnabled()
    dialog.review_filter.setFocus(); QTest.keyClick(dialog.review_filter, Qt.Key_Down)
    assert dialog.model.loaded_count == dialog.model.total_count == 1
    index = dialog.model.index(0, 0)
    QTest.mouseClick(dialog.table.viewport(), Qt.LeftButton, pos=dialog.table.visualRect(index).center())
    assert "trait_204" in dialog.selected_details.toPlainText()
    assert reason in dialog.selected_details.toPlainText()
    assert dialog.selected_details.height() <= 104
    assert dialog.plan is plan and not dialog.apply_button.isEnabled()
    if capture_root:
        import qt_visual_test as visual
        from tools.test_evidence import claim_output_directory
        output = claim_output_directory(Path(capture_root) / "components")
        path = output / "held_selected_decision.png"; assert dialog.grab().save(str(path))
        issues = visual.inspect(dialog)
        assert not issues, issues
        (output / "report.json").write_text(json.dumps({"scope":"component-only pack hold readability",
            "captures":[{"file":str(path),"issues":issues}]}, indent=2), encoding="utf-8")
    dialog.review_filter.setFocus(); QTest.keyClick(dialog.review_filter, Qt.Key_Up)
    assert dialog.model.total_count == 205 and dialog.selected_details.toPlainText() == ""
    assert dialog.plan is plan


def test_pack_global_blocker_stays_visible_when_hold_filter_has_no_rows(tmp_path, qt_test_scope):
    from core.knowledge_pack import KnowledgePackImportPlan, KnowledgePackRecordDecision
    from qt_app.knowledge_pack_dialog import KnowledgePackImportDialog
    issue = "The pack's reviewed default base differs from this installation. Keep local Knowledge and inspect a fresh pack."
    plan = KnowledgePackImportPlan(str(tmp_path / "synthetic.zip"), "pack", "authority", 8,
        "explicit", (("tags", 1),), (), record_decisions=(KnowledgePackRecordDecision(
            "trait", "tag", "Character trait", "add", "New reviewed trait"),), issues=(issue,))
    dialog = qt_test_scope.show(KnowledgePackImportDialog(plan)); qt_test_scope.settle(2)
    assert issue in dialog.issue_details.toPlainText()
    assert not dialog.apply_button.isEnabled()
    dialog.review_filter.setFocus(); QTest.keyClick(dialog.review_filter, Qt.Key_Down)
    assert dialog.model.total_count == 0
    assert dialog.issue_details.isVisible() and issue in dialog.issue_details.toPlainText()
    assert "Whole-pack blockers" in dialog.result_status.text()
    assert dialog.plan is plan and not dialog.apply_button.isEnabled()
