"""Original release-notes class in isolation; no Root or installed notes access."""
import ast
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QTextBrowser,
    QVBoxLayout,
)

from core.release_notes import ReleaseNoteEntry
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font


def original_dialog():
    source = Path('qt_app/main_window.py').read_text(encoding='utf-8-sig')
    tree = ast.parse(source)
    definition = next(n for n in tree.body if isinstance(n, ast.ClassDef)
                      and n.name == 'ReleaseNotesDialog')
    namespace = dict(globals(), PRODUCT_NAME='CollectiGen')
    exec(compile(ast.Module(body=[definition], type_ignores=[]),
                 'qt_app/main_window.py', 'exec'), namespace)
    return namespace['ReleaseNotesDialog']


def entries():
    return (
        ReleaseNoteEntry('0.2.0', '2026-10-30',
                         '# Synthetic current release\n\n## Improvements\n\n'
                         'Read saved descriptions without changing image files.\n\n'
                         'These are synthetic review notes, not installed release claims.'),
        ReleaseNoteEntry('0.1.0', '2026-10-01',
                         '# Synthetic earlier release\n\n'
                         + '\n\n'.join(f'### Change {i}\n\nSynthetic offline reading detail {i}.'
                                       for i in range(1, 25))
                         + '\n\nEnd of synthetic earlier notes.'),
    )


@pytest.mark.parametrize('theme', ['light', 'dark'])
def test_original_release_chooser_keyboard_reading_and_close(
        qt_test_scope, theme, guided_source_font):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app, theme)
    supplied = entries()
    dialog = original_dialog()(supplied)
    qt_test_scope.show(dialog, size=(760, 620))
    assert dialog.entries is supplied and dialog.viewer.isReadOnly()
    assert dialog.release_chooser.accessibleName() == 'Release history'
    assert dialog.release_chooser.currentText() == supplied[0].label
    assert 'Synthetic current release' in dialog.viewer.toPlainText()
    capture(dialog, theme + '-release-notes', '01_current')
    dialog.release_chooser.setFocus()
    QTest.keyClick(dialog.release_chooser, Qt.Key_Down)
    assert dialog.release_chooser.currentText() == supplied[1].label
    assert 'Synthetic earlier release' in dialog.viewer.toPlainText()
    assert 'Synthetic current release' not in dialog.viewer.toPlainText()
    qt_test_scope.settle(2)  # Let the replacement document finish layout.
    assert dialog.viewer.verticalScrollBar().maximum() > 0
    dialog.viewer.setFocus()
    for _ in range(40):
        QTest.keyClick(dialog.viewer, Qt.Key_PageDown)
    qt_test_scope.settle(2)
    assert dialog.viewer.verticalScrollBar().value() > 0
    assert dialog.viewer.verticalScrollBar().value() == dialog.viewer.verticalScrollBar().maximum()
    capture(dialog, theme + '-release-notes', '02_earlier_tail')
    # Changing the release through the visible keyboard control replaces the
    # document; no persistence, update, download or network actor is supplied.
    dialog.release_chooser.setFocus()
    QTest.keyClick(dialog.release_chooser, Qt.Key_Up)
    assert dialog.viewer.verticalScrollBar().value() == 0
    assert 'Synthetic current release' in dialog.viewer.toPlainText()
    results = []
    dialog.finished.connect(results.append)
    box = dialog.findChild(QDialogButtonBox)
    QTest.mouseClick(box.button(QDialogButtonBox.Close), Qt.LeftButton)
    assert not dialog.isVisible() and results == [QDialog.Rejected]
    assert dialog.entries is supplied


def test_original_release_notes_escape_and_empty_input(qt_test_scope):
    cls = original_dialog()
    with pytest.raises(ValueError, match='No CollectiGen release history'):
        cls(())
    dialog = cls(entries())
    qt_test_scope.show(dialog, size=(760, 620))
    QTest.keyClick(dialog, Qt.Key_Escape)
    assert not dialog.isVisible() and dialog.result() == QDialog.Rejected
