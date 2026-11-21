"""Shared-dialog evidence only; no application root, Reader or user profile."""
from dataclasses import replace
from datetime import date
import json
import os
from pathlib import Path
from time import monotonic

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox, QPushButton


def wait_for(predicate):
    deadline = monotonic() + 8
    while not predicate() and monotonic() < deadline:
        QTest.qWait(10)
    assert predicate()


@pytest.mark.parametrize('theme', ['dark', 'light'])
def test_help_selected_provenance_is_exact_optional_and_never_stale(qt_test_scope, monkeypatch, theme):
    from core.learning_help_catalog import help_guide_topics
    import qt_app.learning_help_search as ui
    from qt_app.components import ContextHelpDialog
    from qt_app.theme import apply_theme

    unknown, = help_guide_topics([('synthetic:unknown', 'Recovery guide',
        '## Recovery\n\nReview recovery before retry.', 'synthetic:unknown')])
    known = replace(unknown, topic_id='synthetic:known', title='Review <b>ß</b>',
        revision='exact-revision-2', source='synthetic:source:<literal>/' + 'long-evidence-ß/' * 40,
        author='Synthetic author ß', reviewer='Synthetic reviewer',
        license='Synthetic license <literal>', as_of=date(2026, 10, 28),
        applicability=(('Synthetic tool', '1.0'), ('Synthetic adapter', '2.0')))
    monkeypatch.setattr(ui, 'bundled_help_topics', lambda: (unknown, known))
    app = qt_test_scope.app
    font_id = QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf')
    assert font_id >= 0
    app.setFont(QFont(QFontDatabase.applicationFontFamilies(font_id)[0], 10))
    apply_theme(app, theme, False)
    output, reports = None, []
    if os.environ.get('LRN01B_CAPTURE_DIR'):
        import qt_visual_test as visual
        from tools.test_evidence import claim_output_directory
        output = claim_output_directory(Path(os.environ['LRN01B_CAPTURE_DIR']) / theme)
        monkeypatch.setattr(visual, 'OUTPUT', output)

    def capture(dialog, stage):
        if output:
            QTest.qWait(50)
            reports.append(visual.capture(app, dialog, stage, 880, 650))

    origin = qt_test_scope.show(ContextHelpDialog('Synthetic guidance', unknown.body))
    original = origin.guide.toPlainText()
    entry = next(button for button in origin.findChildren(QPushButton)
                 if button.accessibleName() == 'Search all local Help guides')
    QTest.mouseClick(entry, Qt.LeftButton)
    dialog = origin._learning_search_dialog
    assert dialog.isVisible() and not dialog.details_button.isEnabled()
    assert not dialog.guide_details.isVisible()
    capture(dialog, '01_empty')
    QTest.keyClicks(dialog.query, 'review')
    QTest.keyClick(dialog.query, Qt.Key_Return)
    wait_for(lambda: dialog.results.count() == 2)
    # Select through the visible list, independently of ranking.
    item = next(dialog.results.item(i) for i in range(dialog.results.count())
                if dialog.results.item(i).data(Qt.UserRole).topic.topic_id == unknown.topic_id)
    QTest.mouseClick(dialog.results.viewport(), Qt.LeftButton,
                     pos=dialog.results.visualItemRect(item).center())
    assert 'not recorded' in dialog.source.text()
    assert not dialog.guide_details.isVisible()
    capture(dialog, '02_selected_compact')
    for _ in range(12):
        if dialog.details_button.hasFocus():
            break
        QTest.keyClick(dialog, Qt.Key_Tab)
    assert dialog.details_button.hasFocus()
    QTest.keyClick(dialog.details_button, Qt.Key_Space)
    assert dialog.guide_details.isVisible() and dialog.guide_details.isReadOnly()
    text = dialog.guide_details.toPlainText()
    assert '0001' not in text and 'As-of date: not recorded' in text
    for name in ('Author', 'Reviewer', 'License'):
        assert f'{name}: Not recorded per guide' in text
    capture(dialog, '03_unknown_details')
    item = next(dialog.results.item(i) for i in range(dialog.results.count())
                if dialog.results.item(i).data(Qt.UserRole).topic.topic_id == known.topic_id)
    QTest.mouseClick(dialog.results.viewport(), Qt.LeftButton,
                     pos=dialog.results.visualItemRect(item).center())
    assert dialog.guide_details.isVisible()
    text = dialog.guide_details.toPlainText()
    for value in (known.source, known.revision, known.author, known.reviewer,
                  known.license, '2026-10-28', 'Synthetic adapter: 2.0'):
        assert value in text
    assert 'not recorded' not in dialog.source.text()
    assert known.title in dialog.source.text()
    assert 'do not verify freshness or compatibility' in text
    capture(dialog, '04_exact_details')
    dialog.activateWindow()
    wait_for(dialog.isActiveWindow)
    QTest.mouseClick(dialog.guide_details.viewport(), Qt.LeftButton)
    assert dialog.guide_details.hasFocus()
    QTest.keyClick(dialog.guide_details, Qt.Key_End, Qt.ControlModifier)
    assert dialog.guide_details.verticalScrollBar().value() > 0
    capture(dialog, '04b_details_end')
    QTest.mouseClick(dialog.open_button, Qt.LeftButton)
    assert dialog._reader.isVisible()
    assert 'Review recovery before retry.' in dialog._reader.guide.toPlainText()
    QTest.mouseClick(dialog._reader.findChild(QDialogButtonBox).button(QDialogButtonBox.Close), Qt.LeftButton)
    dialog.activateWindow()
    QTest.mouseClick(dialog.query, Qt.LeftButton)
    QTest.keyClick(dialog.query, Qt.Key_A, Qt.ControlModifier)
    QTest.keyClick(dialog.query, Qt.Key_Backspace)
    assert not dialog.results.count() and not dialog.details_button.isEnabled()
    assert not dialog.guide_details.isVisible() and not dialog.guide_details.toPlainText()
    assert known.source not in dialog.source.text() and not dialog.source.toolTip()
    capture(dialog, '05_cleared')
    assert origin.guide.toPlainText() == original
    if output:
        (output / 'report.json').write_text(json.dumps({
            'platform': app.platformName(), 'device_pixel_ratio': dialog.devicePixelRatioF(),
            'reports': reports}, indent=2), encoding='utf-8')
    QTest.mouseClick(dialog.buttons.button(QDialogButtonBox.Close), Qt.LeftButton)
