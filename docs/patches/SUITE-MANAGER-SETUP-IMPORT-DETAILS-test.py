"""Exercise stale import provenance through the staged Generate browser."""
import json
from time import monotonic, sleep

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QPushButton

from core.background_jobs import BackgroundJobManager
from core.generation_recipes import make_manual_recipe
from core.generation_saved_work import save_named_recipe
from core.swarm_setup_file_import import read_swarm_setup_file, selected_swarm_setup_evidence
from qt_app.generation_saved_work_dialog import SavedGenerationWorkDialog


def test_review_import_details_refuses_replaced_setup(tmp_path):
    app = QApplication.instance() or QApplication([])
    font = QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
    assert font >= 0
    app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))

    def save(root, title):
        source = tmp_path / (title + ".json")
        source.write_text(json.dumps({title: {"title": title, "param_map": {"steps": "24"}}}),
                          encoding="utf-8")
        evidence = selected_swarm_setup_evidence(read_swarm_setup_file(source), title)
        recipe = make_manual_recipe(title, [], settings={"steps": 24})
        return save_named_recipe(root, recipe, operation_id="a" * 32, import_evidence=evidence)

    root = tmp_path / "saved"
    original = save(root, "Original")
    other_root = tmp_path / "other"
    other = save(other_root, "Replacement")
    receipt = root / "recipe_import_evidence" / original.name
    browser = SavedGenerationWorkDialog(BackgroundJobManager(), root, "recipes")
    browser.show()

    def wait(predicate):
        deadline = monotonic() + 10
        while not predicate() and monotonic() < deadline:
            app.processEvents()
            sleep(.01)
        assert predicate(), browser.status.text()

    def select():
        wait(lambda: not browser.has_active_background_work() and browser.tree.topLevelItemCount() == 1)
        rect = browser.tree.visualItemRect(browser.tree.topLevelItem(0))
        QTest.mouseClick(browser.tree.viewport(), Qt.LeftButton, pos=rect.center())
        assert browser.import_details_button.isVisible()

    displayed = []
    deadline = monotonic() + 15

    def close_details():
        modal = app.activeModalWidget()
        if isinstance(modal, QDialog) and modal is not browser:
            displayed.extend(label.text() for label in modal.findChildren(QLabel))
            close = next(button for button in modal.findChildren(QPushButton) if button.text() == "Close")
            QTest.mouseClick(close, Qt.LeftButton)
        elif monotonic() < deadline:
            QTimer.singleShot(20, close_details)

    try:
        select()
        original.write_bytes(other.read_bytes())
        receipt.write_bytes((other_root / "recipe_import_evidence" / other.name).read_bytes())
        expected = original.read_bytes(), receipt.read_bytes()
        QTimer.singleShot(20, close_details)
        QTest.mouseClick(browser.import_details_button, Qt.LeftButton)
        wait(lambda: not browser.has_active_background_work())
        assert not displayed
        assert "Refresh the list and select it again" in browser.status.text()
        QTest.mouseClick(browser.refresh_button, Qt.LeftButton)
        select()
        QTest.mouseClick(browser.import_details_button, Qt.LeftButton)
        wait(lambda: any("Imported from SwarmUI preset: Replacement" in text for text in displayed))
        assert (original.read_bytes(), receipt.read_bytes()) == expected
        assert browser.close()
    finally:
        browser.close()
        app.processEvents()
