"""Actual shared Help controls with explicit synthetic reading-state ownership."""
import os
import ast
from pathlib import Path
from threading import Event
from time import monotonic

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QMessageBox, QPushButton
from shiboken6 import isValid

from core.learning_library import LearningLibrary, bundled_cohort
from qt_app.help_content import WORKSPACE_HELP, SECTION_HELP


def wait_for(predicate):
    deadline = monotonic() + 10
    while not predicate() and monotonic() < deadline:
        QTest.qWait(10)
    assert predicate()


@pytest.fixture
def entry(qt_test_scope, monkeypatch, tmp_path):
    import qt_app.learning_help_search as helper
    from qt_app.learning_library_dialog import LearningLibraryDialog
    library = LearningLibrary(tmp_path/'explicit-synthetic-library', bundled_cohort())
    created = []
    def create(parent, context):
        dialog = LearningLibraryDialog(parent, library=library, context=context,
            topic_id=helper.LEARNING_CONTEXT_TOPICS.get(context))
        created.append(dialog)
        return dialog
    monkeypatch.setattr(helper, '_new_learning_library_dialog', create)
    font = QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf')
    assert font >= 0
    qt_test_scope.app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app, 'dark', False)
    yield library, created
    # Failure cleanup only. Successful assertions use actual visible choices.
    monkeypatch.setattr(QMessageBox, 'warning', lambda *args: QMessageBox.Discard)
    assert QFontDatabase.removeApplicationFont(font)


@pytest.mark.parametrize('context', [*WORKSPACE_HELP, *SECTION_HELP])
def test_each_existing_help_context_opens_exact_library_topic(qt_test_scope, entry, context):
    from qt_app.components import ContextHelpDialog
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    library, created = entry
    help_text = (WORKSPACE_HELP if context in WORKSPACE_HELP else SECTION_HELP)[context]
    origin = qt_test_scope.show(ContextHelpDialog(context, help_text, learning_context=context), size=(640, 520))
    original = origin.guide.toPlainText()
    button = next(b for b in origin.findChildren(QPushButton)
                  if b.accessibleName() == 'Open offline Learning Library')
    QTest.mouseClick(button, Qt.LeftButton)
    dialog = origin._learning_library_dialog
    wait_for(lambda: dialog._task is None and dialog._reader is not None)
    assert dialog._current.topic.topic_id == LEARNING_CONTEXT_TOPICS[context]
    assert context in dialog._current.contexts
    assert dialog._reader.isVisible() and dialog.context_button.isChecked()
    assert library.history()[0][:2] == (dialog._current.topic.topic_id, dialog._current.topic.revision)
    QTest.mouseClick(button, Qt.LeftButton)
    assert created == [dialog] and origin._learning_library_dialog is dialog
    root = os.environ.get('LRN_FULL_ENTRY_CAPTURE_DIR')
    if root:
        output = Path(root)/context
        output.mkdir(parents=True, exist_ok=False)
        QTest.qWait(50)
        assert origin.grab().save(str(output/'01_context_help.png'))
        assert dialog.grab().save(str(output/'02_library.png'))
        assert dialog._reader.grab().save(str(output/'03_exact_topic.png'))
    QTest.mouseClick(dialog.buttons.button(QDialogButtonBox.Close), Qt.LeftButton)
    wait_for(lambda: not isValid(dialog) or not dialog.isVisible())
    assert origin.guide.toPlainText() == original
    QTest.mouseClick(origin.findChild(QDialogButtonBox).button(QDialogButtonBox.Close), Qt.LeftButton)


def test_original_help_close_respects_child_unsaved_note_and_actual_cancel(qt_test_scope, entry):
    from qt_app.components import ContextHelpDialog
    _, _created = entry
    origin = qt_test_scope.show(ContextHelpDialog('Dataset', WORKSPACE_HELP['dataset']), size=(640, 520))
    button = next(b for b in origin.findChildren(QPushButton) if b.accessibleName() == 'Open offline Learning Library')
    QTest.mouseClick(button, Qt.LeftButton)
    dialog = origin._learning_library_dialog
    wait_for(lambda: dialog._task is None and dialog._reader is not None)
    dialog._reader.close()
    QTest.mouseClick(dialog.notes_button, Qt.LeftButton)
    QTest.keyClicks(dialog.note, 'Keep this pending note')
    choices = []
    def cancel_visible_choice():
        message = next(w for w in qt_test_scope.app.topLevelWidgets() if isinstance(w, QMessageBox) and w.isVisible())
        choices.append(message.text())
        QTest.mouseClick(message.button(QMessageBox.Cancel), Qt.LeftButton)
    QTimer.singleShot(50, cancel_visible_choice)
    QTest.mouseClick(origin.findChild(QDialogButtonBox).button(QDialogButtonBox.Close), Qt.LeftButton)
    assert choices and origin.isVisible() and dialog.isVisible()
    assert dialog.note.toPlainText() == 'Keep this pending note'
    QTest.mouseClick(dialog.save_note_button, Qt.LeftButton)
    wait_for(lambda: dialog._task is None)
    QTest.mouseClick(origin.findChild(QDialogButtonBox).button(QDialogButtonBox.Close), Qt.LeftButton)
    wait_for(lambda: not isValid(origin) or not origin.isVisible())


def test_note_editing_is_disabled_while_the_exact_save_is_physically_pending(qt_test_scope, entry, monkeypatch):
    from qt_app.learning_library_dialog import LearningLibraryDialog
    library, _ = entry
    dialog = qt_test_scope.show(LearningLibraryDialog(library=library, topic_id='learning:metadata'), size=(960,680))
    wait_for(lambda: dialog._task is None and dialog._reader is not None)
    dialog._reader.close()
    QTest.mouseClick(dialog.notes_button, Qt.LeftButton)
    QTest.keyClicks(dialog.note, 'Exact requested text')
    entered, release = Event(), Event()
    original = library.save_note
    def delayed(*args, **kwargs):
        entered.set()
        assert release.wait(10)
        return original(*args, **kwargs)
    monkeypatch.setattr(library, 'save_note', delayed)
    try:
        QTest.mouseClick(dialog.save_note_button, Qt.LeftButton)
        wait_for(entered.is_set)
        assert not dialog.note.isEnabled()
        assert dialog.note.toPlainText() == 'Exact requested text'
        release.set()
        wait_for(lambda: dialog._task is None)
        assert dialog.note.isEnabled() and library.note('learning:metadata') == 'Exact requested text'
    finally:
        release.set()
        wait_for(lambda: dialog._task is None)


def test_shutdown_adapter_respects_a_marked_library_without_closing_other_dialogs(qt_test_scope, entry, monkeypatch):
    from qt_app.learning_library_dialog import LearningLibraryDialog
    from qt_app.learning_help_search import close_learning_libraries
    library, _ = entry
    owner = qt_test_scope.show(QDialog(), size=(640,520))
    unrelated = QDialog(owner)
    unrelated.show()
    dialog = LearningLibraryDialog(owner, library=library, topic_id='learning:metadata')
    dialog.show()
    wait_for(lambda: dialog._task is None and dialog._reader is not None)
    dialog._reader.close()
    QTest.mouseClick(dialog.notes_button, Qt.LeftButton)
    QTest.keyClicks(dialog.note, 'Retain this draft')
    monkeypatch.setattr(QMessageBox, 'warning', lambda *a, **k: QMessageBox.Cancel)
    assert not close_learning_libraries(owner)
    assert dialog.isVisible() and unrelated.isVisible()
    assert dialog.note.toPlainText() == 'Retain this draft'
    QTest.mouseClick(dialog.save_note_button, Qt.LeftButton)
    wait_for(lambda: dialog._task is None)
    assert close_learning_libraries(owner)
    assert unrelated.isVisible() and library.note('learning:metadata') == 'Retain this draft'


def test_main_window_source_places_learning_close_gate_before_other_shutdown():
    # Source wiring evidence only: do not construct/launch the held normal Root.
    source = Path('qt_app/main_window.py').read_text(encoding='utf-8')
    window = next(node for node in ast.parse(source).body if isinstance(node, ast.ClassDef) and node.name == 'TagManagerWindow')
    close = next(node for node in window.body if isinstance(node, ast.FunctionDef) and node.name == 'closeEvent')
    assert isinstance(close.body[0], ast.ImportFrom) and close.body[0].module == 'learning_help_search'
    gate = close.body[1]
    assert isinstance(gate, ast.If) and isinstance(gate.test, ast.UnaryOp)
    assert isinstance(gate.test.operand, ast.Call) and gate.test.operand.func.id == 'close_learning_libraries'
    assert any(isinstance(node, ast.Return) for node in gate.body)
    assert any(isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
               and node.func.attr == 'ignore' for node in ast.walk(gate))
