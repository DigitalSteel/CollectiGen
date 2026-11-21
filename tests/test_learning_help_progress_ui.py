"""Delayed shared-Help component route; no Root/Reader or normal profile."""
import json
import os
from pathlib import Path
from threading import Event
from time import monotonic

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox, QPushButton
from shiboken6 import isValid


def wait_for(predicate):
    until = monotonic() + 10
    while not predicate() and monotonic() < until:
        QTest.qWait(10)
    assert predicate()


@pytest.mark.parametrize('theme', ['dark', 'light'])
def test_delayed_help_activity_cancel_failure_retry_completion_and_close(qt_test_scope, monkeypatch, theme):
    import qt_app.learning_help_search as ui
    from core.learning_help_catalog import help_guide_topics
    from qt_app.components import ContextHelpDialog
    from qt_app.theme import apply_theme
    topics = help_guide_topics([('synthetic:recovery', 'Recovery guide',
        '## Recovery\n\nReview before retry.', 'synthetic:LRN-01C')])
    monkeypatch.setattr(ui, 'bundled_help_topics', lambda: topics)
    original = ui.search_help_guides
    entered = [Event() for _ in range(4)]
    release = [Event() for _ in range(4)]
    calls = []
    def delayed(*args, **kwargs):
        n = len(calls)
        calls.append(n)
        entered[n].set()
        if n != 2:
            assert release[n].wait(15)
        if n in (0, 3):
            assert not kwargs['should_continue']()
            raise InterruptedError('synthetic physical drain complete')
        if n == 1:
            raise RuntimeError('synthetic search unavailable')
        return original(*args, **kwargs)
    monkeypatch.setattr(ui, 'search_help_guides', delayed)
    app = qt_test_scope.app
    font = QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf')
    assert font >= 0
    app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))
    apply_theme(app, theme, False)
    output, reports = None, []
    if os.environ.get('LRN01C_CAPTURE_DIR'):
        import qt_visual_test as visual
        from tools.test_evidence import claim_output_directory
        output = claim_output_directory(Path(os.environ['LRN01C_CAPTURE_DIR']) / theme)
        monkeypatch.setattr(visual, 'OUTPUT', output)
    def capture(dialog, stage):
        if output:
            QTest.qWait(40)
            reports.append(visual.capture(app, dialog, stage, 880, 650))
    origin = qt_test_scope.show(ContextHelpDialog('Synthetic Help', topics[0].body))
    original_text = origin.guide.toPlainText()
    entry = next(b for b in origin.findChildren(QPushButton)
                 if b.accessibleName() == 'Search all local Help guides')
    QTest.mouseClick(entry, Qt.LeftButton)
    dialog = origin._learning_search_dialog
    try:
        capture(dialog, '01_start')
        QTest.keyClicks(dialog.query, 'review')
        QTest.keyClick(dialog.query, Qt.Key_Return)
        wait_for(entered[0].is_set)
        wait_for(lambda: 'Elapsed 1s' in dialog.activity_scope.text())
        assert dialog.activity.active and dialog.activity.isVisible()
        assert 'All local guides' in dialog.activity_scope.text()
        phase = dialog.activity._phase
        QTest.qWait(160)
        if dialog.activity._motion_enabled():
            assert dialog.activity._phase != phase
        else:
            assert not dialog.activity._timer.isActive()
        QTest.mouseClick(dialog.query, Qt.LeftButton)
        assert dialog.query.hasFocus() and not dialog.grab().isNull()
        capture(dialog, '02_searching')
        QTest.mouseClick(dialog.cancel_button, Qt.LeftButton)
        assert dialog.activity.active and 'Stopping' in dialog.activity_scope.text()
        assert 'cancelled' in dialog.status.text()
        capture(dialog, '03_cancel_drain')
        release[0].set()
        wait_for(lambda: dialog._task is None)
        assert not dialog.activity.active and not dialog.activity.isVisible()
        assert dialog.query.text() == 'review' and not dialog.results.count()
        capture(dialog, '04_cancelled')
        QTest.mouseClick(dialog.search_button, Qt.LeftButton)
        wait_for(entered[1].is_set)
        release[1].set()
        wait_for(lambda: 'unavailable' in dialog.status.text() and dialog._task is None)
        assert not dialog.activity.isVisible() and dialog.query.text() == 'review'
        capture(dialog, '05_unavailable')
        QTest.mouseClick(dialog.search_button, Qt.LeftButton)
        wait_for(lambda: dialog.results.count() == 1 and dialog._task is None)
        assert not dialog.activity.active
        QTest.keyClick(dialog.query, Qt.Key_Down)
        QTest.mouseClick(dialog.open_button, Qt.LeftButton)
        assert 'Review before retry.' in dialog._reader.guide.toPlainText()
        QTest.mouseClick(dialog._reader.findChild(QDialogButtonBox).button(QDialogButtonBox.Close), Qt.LeftButton)
        assert dialog.results.currentItem() is not None
        assert 'Guide: Recovery guide' in dialog.source.text()
        capture(dialog, '06_completed')
        QTest.mouseClick(dialog.search_button, Qt.LeftButton)
        wait_for(entered[3].is_set)
        QTest.mouseClick(dialog.buttons.button(QDialogButtonBox.Close), Qt.LeftButton)
        assert dialog.isVisible() and dialog.activity.active
        assert 'Closing' in dialog.activity_scope.text()
        capture(dialog, '07_close_drain')
        release[3].set()
        wait_for(lambda: not isValid(dialog) or not dialog.isVisible())
        assert origin.guide.toPlainText() == original_text
        if output:
            (output/'report.json').write_text(json.dumps({'platform':app.platformName(),
                'ratio':origin.devicePixelRatioF(), 'reports':reports},indent=2),encoding='utf-8')
    finally:
        for gate in release:
            gate.set()
        if isValid(dialog):
            wait_for(lambda: dialog._task is None)


def test_replacement_search_keeps_old_scope_until_physical_retirement(qt_test_scope, monkeypatch):
    import qt_app.learning_help_search as ui
    from core.learning_help_catalog import help_guide_topics
    topics = help_guide_topics([
        ('one', 'Recovery guide', 'Review recovery.', 'synthetic:one'),
        ('two', 'Caption guide', 'Review captions.', 'synthetic:two')])
    entered, release = [Event(), Event()], [Event(), Event()]
    original, calls = ui.search_help_guides, []
    def held(values, query, **kwargs):
        n = len(calls)
        calls.append(kwargs.get('guide_id'))
        entered[n].set()
        assert release[n].wait(10)
        if n == 0:
            kwargs.pop('should_continue')
        return original(values, query, **kwargs)
    monkeypatch.setattr(ui, 'search_help_guides', held)
    dialog = qt_test_scope.show(ui.LearningHelpSearchDialog(topics=topics))
    try:
        QTest.keyClicks(dialog.query, 'review')
        QTest.keyClick(dialog.query, Qt.Key_Return)
        wait_for(entered[0].is_set)
        QTest.mouseClick(dialog.scope, Qt.LeftButton)
        QTest.keyClick(dialog.scope, Qt.Key_Down)
        QTest.keyClick(dialog.scope, Qt.Key_Return)
        assert dialog.scope.currentText() == 'Recovery guide'
        QTest.mouseClick(dialog.query, Qt.LeftButton)
        QTest.keyClick(dialog.query, Qt.Key_Return)
        assert len(calls) == 1 and not dialog.results.count()
        assert 'All local guides' in dialog.activity_scope.text()
        assert 'Stopping' in dialog.activity_scope.text()
        release[0].set()
        wait_for(entered[1].is_set)
        assert not dialog.results.count()
        assert 'Recovery guide' in dialog.activity_scope.text()
        assert 'All local guides' not in dialog.activity_scope.text()
        release[1].set()
        wait_for(lambda: dialog._task is None and dialog.results.count() == 1)
        assert calls == [None, 'one']
        assert dialog.results.item(0).data(Qt.UserRole).topic.topic_id == 'one'
    finally:
        for gate in release:
            gate.set()
        wait_for(lambda: dialog._task is None)
