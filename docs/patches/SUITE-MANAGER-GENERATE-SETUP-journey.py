from datetime import datetime, timezone
from types import SimpleNamespace
import time

from PySide6.QtCore import QPoint, QTimer, Qt
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QPushButton
from core.generation_planning import load_plan
from qt_app import generation_workflow
from qt_app.generation_manual_setup_dialog import ManualGenerationSetupDialog
from qt_app.generation_recipe_dialog import GenerationRecipeDialog
from qt_app.generation_saved_work_dialog import SavedGenerationWorkDialog
from suite_core.manager.window import create_window, unconfigured

def test_visible_setup_save_and_reuse(tmp_path, monkeypatch):
    def denied(*args, **kwargs):
        raise AssertionError("Offline Setup attempted generator lookup")
    monkeypatch.setattr(generation_workflow, "_saved_runtime_connection", denied)
    session = SimpleNamespace(state="ready", admitted=SimpleNamespace(
        layout=SimpleNamespace(data_root=tmp_path)))
    app = QApplication.instance() or QApplication([])
    font = QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
    app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))
    window = create_window(unconfigured(datetime.now(timezone.utc)), normal_entry_session=session)
    window.resize(1920, 1080)
    window.show()
    index = window.navigation.model().index(window.page_rows["Applications"], 0)
    QTest.mouseClick(window.navigation.viewport(), Qt.LeftButton,
                     pos=window.navigation.visualRect(index).center())
    assert window.navigation.currentIndex() == index
    capture = tmp_path / "setup-evidence"
    capture.mkdir(exist_ok=True)
    def click(button):
        assert button.isVisible() and button.isEnabled(), button.text()
        QTest.mouseClick(button, Qt.LeftButton)
    def action(label):
        return next(b for b in window.findChildren(QPushButton) if b.text() == label)
    def wait(predicate):
        deadline = time.monotonic() + 8
        while not predicate() and not errors and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(.01)
        assert not errors, errors
        assert predicate(), phase
    phase = "compose"
    errors = []
    driving = False
    def drive():
        nonlocal phase, driving
        if driving:
            return
        driving = True
        try:
            dialogs = [w for w in QApplication.topLevelWidgets() if w.isVisible()]
            if phase == "compose":
                dialog = next((w for w in dialogs if isinstance(w, ManualGenerationSetupDialog)), None)
                if dialog is None:
                    return
                assert not window.close()
                dialog.name.setText("Rainy portrait")
                dialog.part_fields["scene"].setText("rainy street")
                click(dialog.review_button)
                assert dialog.grab().save(str(capture / "02-review-save.png"))
                phase = "saved"
                click(dialog.save_button)
            elif phase in {"choose", "stale", "cancel"}:
                browser = next((w for w in dialogs if isinstance(w, SavedGenerationWorkDialog)), None)
                if browser is None or not browser.tree.topLevelItemCount():
                    return
                row = browser.tree.topLevelItem(0)
                QTest.mouseClick(browser.tree.viewport(), Qt.LeftButton,
                                 pos=browser.tree.visualItemRect(row).center())
                assert browser.grab().save(str(capture / "03-select.png"))
                if phase == "stale":
                    recipe.write_bytes(original.replace(b"rainy street", b"sunny street"))
                    phase = "stale-opened"
                else:
                    phase = "review" if phase == "choose" else "cancel-review"
                click(browser.open_button)
            elif phase in {"review", "cancel-review"}:
                review = next((w for w in dialogs if isinstance(w, GenerationRecipeDialog)), None)
                if review is None:
                    return
                if phase == "cancel-review":
                    phase = "canceled"
                    QTest.keyClick(review, Qt.Key_Escape)
                else:
                    QTest.mouseClick(review.prompts, Qt.LeftButton, pos=QPoint(12, review.prompts.height() // 2))
                    assert "rainy street" in review.preview.toPlainText()
                    assert review.grab().save(str(capture / "04-apply-review.png"))
                    phase = "applied"
                    click(review.apply_button)
        except Exception as exc:
            errors.append(repr(exc))
            for dialog in QApplication.topLevelWidgets():
                if isinstance(dialog, QDialog) and dialog.isVisible():
                    dialog.reject()
        finally:
            driving = False
    timer = QTimer()
    timer.timeout.connect(drive)
    timer.start(25)
    timeout = QTimer()
    timeout.setSingleShot(True)
    def abort():
        errors.append("Timed out while " + phase)
        for dialog in QApplication.topLevelWidgets():
            if isinstance(dialog, QDialog) and dialog.isVisible():
                dialog.reject()
    timeout.timeout.connect(abort)
    timeout.start(25000)
    try:
        assert window.grab().save(str(capture / "01-manager.png"))
        click(action("Create Generation Setup…"))
        root = tmp_path / "Manager" / "generation"
        recipes = list((root / "recipes").glob("*.json"))
        assert phase == "saved" and len(recipes) == 1
        recipe = recipes[0]
        original = recipe.read_bytes()
        assert not (root / "drafts").exists()
        phase = "stale"
        click(action("Use Saved Setup…"))
        wait(lambda: phase == "stale-opened" and window._generation_dialog is None)
        assert "Setup could not be opened" in window.statusBar().currentMessage()
        recipe.write_bytes(original)
        phase = "cancel"
        click(action("Use Saved Setup…"))
        wait(lambda: phase == "canceled" and window._generation_dialog is None)
        assert not list((root / "drafts").glob("*.json"))
        phase = "choose"
        click(action("Use Saved Setup…"))
        wait(lambda: phase == "applied" and window._generation_dialog is not None
             and not window._generation_dialog._pending)
        request = window._generation_dialog
        assert request.plan.request.positive_prompt == "rainy street"
        assert not request.runtime_allowed and not request.submit_button.isVisible()
        assert request.grab().save(str(capture / "05-offline-plan.png"))
        draft = request._draft_path
        click(request.close_button)
        wait(lambda: window._generation_dialog is None and draft.is_file())
        assert load_plan(draft).request.positive_prompt == "rainy street"
        assert recipe.read_bytes() == original
        assert not (root / "jobs").exists()
        assert window.close()
    finally:
        timer.stop()
        timeout.stop()
