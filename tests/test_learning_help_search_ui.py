"""Focused offscreen coverage of the integrated shared Help search entry."""
import json
import os
from pathlib import Path
from threading import Event, get_ident
from time import monotonic

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox, QPushButton
from shiboken6 import isValid


def wait_for(predicate):
    deadline = monotonic() + 8
    while not predicate() and monotonic() < deadline:
        QTest.qWait(10)
    assert predicate()


@pytest.fixture
def topics():
    from core.learning_help_catalog import help_guide_topics
    return help_guide_topics([
        ("synthetic:one", "Recovery guide", "## Start\n\nKeep the recovery copy.\n\n## Review\n\nReview before retry.", "synthetic:one"),
        ("synthetic:two", "Caption guide", "## Captions\n\nReview training captions.", "synthetic:two"),
    ])


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_visible_help_search_to_original_guide_keyboard_and_no_results(qt_test_scope, monkeypatch, theme):
    from qt_app.components import ContextHelpDialog
    from qt_app.help_content import WORKSPACE_HELP, SECTION_HELP
    from qt_app.theme import apply_theme
    app = qt_test_scope.app
    font_id = QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
    assert font_id >= 0
    original_guides = dict(WORKSPACE_HELP), dict(SECTION_HELP)
    reports = []
    capture_root = os.environ.get("COLLECTIGEN_LEARNING_HELP_CAPTURE_DIR")
    output = None
    if capture_root:
        import qt_visual_test as visual
        from tools.test_evidence import claim_output_directory
        output = claim_output_directory(Path(capture_root) / theme)
        monkeypatch.setattr(visual, "OUTPUT", output)
    def capture(widget, name, width=880, height=650):
        if output:
            reports.append(visual.capture(app, widget, name, width, height))
    try:
        app.setFont(QFont(QFontDatabase.applicationFontFamilies(font_id)[0], 10))
        apply_theme(app, theme, False)
        origin = qt_test_scope.show(ContextHelpDialog("Dataset", WORKSPACE_HELP["dataset"]))
        original_text = origin.guide.toPlainText()
        buttons = [b for b in origin.findChildren(QPushButton)
                   if b.accessibleName() == "Search all local Help guides"]
        assert len(buttons) == 1
        button = buttons[0]
        QTest.mouseClick(button, Qt.LeftButton)
        dialog = origin._learning_search_dialog
        assert dialog.isVisible()
        capture(dialog, "01_search")
        QTest.keyClicks(dialog.query, "training captions")
        QTest.keyClick(dialog.query, Qt.Key_Return)
        wait_for(lambda: "matching guides" in dialog.status.text())
        assert dialog.results.count() > 0 and not dialog.open_button.isEnabled()
        QTest.keyClick(dialog.query, Qt.Key_Down)
        assert dialog.results.hasFocus() and dialog.open_button.isEnabled()
        chosen = dialog.results.currentItem().data(Qt.UserRole).topic
        assert "not recorded" in dialog.source.text()
        assert dialog.source.toolTip() == chosen.source
        assert "##" not in dialog.preview.toPlainText()
        capture(dialog, "02_results")
        QTest.keyClick(dialog.results, Qt.Key_Return)
        reader = dialog._reader
        assert reader.isVisible() and reader.topics.count() > 1
        reader.topics.setFocus()
        QTest.keyClick(reader.topics, Qt.Key_End)
        assert reader.guide.textCursor().block().text() == reader.topics.currentText()
        assert chosen.body in (*WORKSPACE_HELP.values(), *SECTION_HELP.values())
        capture(reader, "03_original_guide", 640, 520)
        QTest.mouseClick(reader.findChild(QDialogButtonBox).button(QDialogButtonBox.Close), Qt.LeftButton)
        dialog.activateWindow()
        wait_for(dialog.isActiveWindow)
        QTest.keyClick(dialog, Qt.Key_F, Qt.ControlModifier)
        assert dialog.query.hasFocus()
        QTest.keyClicks(dialog.query, "unmatchedsyntheticword")
        assert dialog.results.count() == 0 and not dialog.open_button.isEnabled()
        QTest.keyClick(dialog.query, Qt.Key_Return)
        wait_for(lambda: dialog.status.text().startswith("No matching"))
        capture(dialog, "04_no_results")
        QTest.keyClick(dialog, Qt.Key_Escape)
        wait_for(lambda: not isValid(dialog) or not dialog.isVisible())
        assert origin.guide.toPlainText() == original_text
        assert (dict(WORKSPACE_HELP), dict(SECTION_HELP)) == original_guides
        if output:
            assert not [v for v in reports if v["issues"]], reports
            (output / "report.json").write_text(json.dumps(dict(scope="integrated Help dialog; offscreen component route", views=reports), indent=2) + "\n", encoding="utf-8")
    finally:
        assert QFontDatabase.removeApplicationFont(font_id)


def test_guide_filter_and_empty_query_clear_stale_selection(qt_test_scope, topics):
    from qt_app.learning_help_search import LearningHelpSearchDialog
    dialog = qt_test_scope.show(LearningHelpSearchDialog(topics=topics))
    QTest.keyClicks(dialog.query, "review")
    QTest.keyClick(dialog.query, Qt.Key_Return)
    wait_for(lambda: dialog.results.count() == 2)
    dialog.results.setCurrentRow(0)
    dialog.scope.setFocus()
    QTest.keyClick(dialog.scope, Qt.Key_End)
    assert not dialog.results.count() and not dialog.open_button.isEnabled()
    QTest.mouseClick(dialog.search_button, Qt.LeftButton)
    wait_for(lambda: dialog.results.count() == 1)
    assert dialog.results.item(0).text() == "Caption guide"
    dialog.query.clear()
    QTest.keyClick(dialog.query, Qt.Key_Return)
    assert not dialog.results.count() and dialog.status.text().startswith("Enter words")


def test_changed_query_drops_slow_result_then_runs_latest(qt_test_scope, monkeypatch, topics):
    import qt_app.learning_help_search as ui
    original = ui.search_help_guides
    entered, release = Event(), Event()
    calls = []
    def delayed(values, query, **kwargs):
        calls.append((query, get_ident()))
        if query == "recovery":
            entered.set()
            assert release.wait(5)
            # Deliberately finish an obsolete result despite cancellation.
            kwargs.pop("should_continue")
        return original(values, query, **kwargs)
    monkeypatch.setattr(ui, "search_help_guides", delayed)
    dialog = qt_test_scope.show(ui.LearningHelpSearchDialog(topics=topics))
    try:
        QTest.keyClicks(dialog.query, "recovery")
        QTest.keyClick(dialog.query, Qt.Key_Return)
        wait_for(entered.is_set)
        dialog.query.selectAll()
        QTest.keyClicks(dialog.query, "captions")
        QTest.keyClick(dialog.query, Qt.Key_Return)
        assert dialog.results.count() == 0 and len(calls) == 1
        release.set()
        wait_for(lambda: dialog.results.count() == 1)
        assert dialog.results.item(0).text() == "Caption guide"
        assert all(thread != get_ident() for _, thread in calls)
    finally:
        release.set()
        wait_for(lambda: dialog._task is None)


@pytest.mark.parametrize("action", ["cancel", "close"])
def test_cooperative_cancel_and_close_drain(qt_test_scope, monkeypatch, topics, action):
    import qt_app.learning_help_search as ui
    entered, observed_cancel, release = Event(), Event(), Event()
    def blocked(values, query, *, should_continue, **kwargs):
        entered.set()
        deadline = monotonic() + 5
        while should_continue() and monotonic() < deadline:
            Event().wait(0.005)
        assert not should_continue()
        observed_cancel.set()
        assert release.wait(5)
        raise InterruptedError("synthetic cancelled search")
    monkeypatch.setattr(ui, "search_help_guides", blocked)
    dialog = qt_test_scope.show(ui.LearningHelpSearchDialog(topics=topics))
    try:
        QTest.keyClicks(dialog.query, "review")
        QTest.keyClick(dialog.query, Qt.Key_Return)
        wait_for(entered.is_set)
        if action == "close":
            QTest.mouseClick(dialog.buttons.button(QDialogButtonBox.Close), Qt.LeftButton)
            assert dialog.isVisible() and dialog._closing
            assert "Closing" in dialog.status.text()
        else:
            QTest.mouseClick(dialog.cancel_button, Qt.LeftButton)
            assert "cancelled" in dialog.status.text()
        wait_for(observed_cancel.is_set)
        release.set()
        if action == "close":
            wait_for(lambda: not isValid(dialog) or not dialog.isVisible())
        else:
            wait_for(lambda: dialog._task is None)
            assert not dialog.results.count() and not dialog.open_button.isEnabled()
    finally:
        release.set()


def test_unavailable_search_keeps_original_reading_and_retry(qt_test_scope, monkeypatch, topics):
    import qt_app.learning_help_search as ui
    original = ui.search_help_guides
    def unavailable(*args, **kwargs):
        raise RuntimeError("synthetic unavailable FTS5")
    monkeypatch.setattr(ui, "search_help_guides", unavailable)
    dialog = qt_test_scope.show(ui.LearningHelpSearchDialog(topics=topics))
    QTest.keyClicks(dialog.query, "review")
    QTest.keyClick(dialog.query, Qt.Key_Return)
    wait_for(lambda: "unavailable" in dialog.status.text())
    assert not dialog.results.count() and not dialog.open_button.isEnabled()
    monkeypatch.setattr(ui, "search_help_guides", original)
    QTest.mouseClick(dialog.search_button, Qt.LeftButton)
    wait_for(lambda: dialog.results.count() == 2)


def test_reader_search_join_returns_to_existing_results(qt_test_scope, topics):
    from qt_app.learning_help_search import LearningHelpSearchDialog
    dialog = qt_test_scope.show(LearningHelpSearchDialog(topics=topics))
    QTest.keyClicks(dialog.query, "review")
    QTest.keyClick(dialog.query, Qt.Key_Return)
    wait_for(lambda: dialog.results.count() == 2)
    QTest.keyClick(dialog.query, Qt.Key_Down)
    QTest.keyClick(dialog.results, Qt.Key_Return)
    reader = dialog._reader
    buttons = [b for b in reader.findChildren(QPushButton)
               if b.accessibleName() == "Search all local Help guides"]
    assert len(buttons) == 1
    button = buttons[0]
    QTest.mouseClick(button, Qt.LeftButton)
    wait_for(lambda: not isValid(reader) or not reader.isVisible())
    assert dialog.isVisible() and dialog.query.text() == "review"
    assert dialog.results.count() == 2 and dialog.open_button.isEnabled()


def test_parent_destruction_cancels_worker_without_widget_delivery(qt_test_scope, monkeypatch, topics):
    import qt_app.learning_help_search as ui
    from qt_app.components import ContextHelpDialog
    entered, cancelled = Event(), Event()
    def read(values, query, *, should_continue, **kwargs):
        entered.set()
        deadline = monotonic() + 5
        while should_continue() and monotonic() < deadline:
            Event().wait(0.005)
        assert not should_continue()
        cancelled.set()
        raise InterruptedError("owner closed")
    monkeypatch.setattr(ui, "search_help_guides", read)
    origin = qt_test_scope.show(ContextHelpDialog("Synthetic", "Read-only guide"))
    dialog = qt_test_scope.show(ui.LearningHelpSearchDialog(origin, topics=topics))
    QTest.keyClicks(dialog.query, "review")
    QTest.keyClick(dialog.query, Qt.Key_Return)
    wait_for(entered.is_set)
    task = dialog._task
    origin.close()
    wait_for(cancelled.is_set)
    wait_for(task.is_finished)
    assert not isValid(dialog)
