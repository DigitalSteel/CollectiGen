from datetime import datetime, timezone
from pathlib import Path
from threading import Event
from types import SimpleNamespace

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton

from core.video_generation_draft import load_video_draft
from qt_app import video_generation_dialog as dialog_module
from qt_app import video_generation_workflow as workflow
from suite_core.manager.window import create_window, unconfigured


def test_manager_video_plan_save_close_reopen(tmp_path, monkeypatch):
    def denied(*args, **kwargs):
        raise AssertionError("Offline Video tried to read runtime settings")
    monkeypatch.setattr(dialog_module.VideoGenerationDialog, "_apply_local_setup", denied)
    app = QApplication.instance() or QApplication([])
    font = QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
    assert font >= 0
    app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))
    session = SimpleNamespace(state="ready", admitted=SimpleNamespace(
        layout=SimpleNamespace(data_root=tmp_path)))
    window = create_window(unconfigured(datetime.now(timezone.utc)), normal_entry_session=session)
    window.resize(1920, 1080)
    window.show()
    index = window.navigation.model().index(window.page_rows["Applications"], 0)
    QTest.mouseClick(window.navigation.viewport(), Qt.LeftButton,
                     pos=window.navigation.visualRect(index).center())

    def click(button):
        assert button.isVisible() and button.isEnabled(), button.text()
        QTest.mouseClick(button, Qt.LeftButton)

    def action(prefix):
        return next(button for button in window.findChildren(QPushButton)
                    if button.text().startswith(prefix))

    def wait(check):
        for _ in range(300):
            app.processEvents()
            if check():
                return
            QTest.qWait(10)
        assert check()

    click(action("Plan a Video"))
    video = window._video_generation_dialog
    assert video.windowTitle() == "Plan a Video"
    assert not video.runtime_allowed
    for button in (video.setup_jump_button, video.start_button, video.preview_setup_button,
                   video.submit_button, video.finish_video_button, video.more_actions_button):
        assert not button.isVisible()
    video.positive.setPlainText("A synthetic traveler turns")
    folder = tmp_path / "Manager" / "video_generation"
    target = folder / "saved.json"
    monkeypatch.setattr(workflow.QFileDialog, "getSaveFileName", lambda *args: (str(target), ""))
    entered, release = Event(), Event()
    real_save = dialog_module.save_video_draft
    def hold(path, draft):
        entered.set()
        assert release.wait(5)
        return real_save(path, draft)
    monkeypatch.setattr(dialog_module, "save_video_draft", hold)
    try:
        click(video.save_button)
        wait(entered.is_set)
        assert not window.close()
        assert window._video_generation_dialog is video
        assert not target.exists()
        assert window.statusBar().currentMessage().startswith("Close held.")
    finally:
        release.set()
    wait(lambda: target.is_file() and not video.has_active_background_work())
    assert not window.statusBar().currentMessage()
    assert load_video_draft(target).controls["positive"] == "A synthetic traveler turns"
    original = target.read_bytes()
    window.statusBar().showMessage("Another operation has a status.")
    click(video.close_button)
    assert window.statusBar().currentMessage() == "Another operation has a status."
    window.statusBar().clearMessage()
    assert window._video_generation_dialog is None
    monkeypatch.setattr(workflow.QFileDialog, "getOpenFileName", lambda *args: ("", ""))
    click(action("Open Video Draft"))
    assert window._video_generation_dialog is None
    monkeypatch.setattr(workflow.QFileDialog, "getOpenFileName", lambda *args: (str(target), ""))
    click(action("Open Video Draft"))
    reopened = window._video_generation_dialog
    assert not window.statusBar().currentMessage()
    assert reopened.positive.toPlainText() == "A synthetic traveler turns"
    evidence = Path.cwd() / "video-planning-evidence"
    evidence.mkdir(exist_ok=True)
    assert window.grab().save(str(evidence / "manager.png"))
    assert reopened.grab().save(str(evidence / "reopened.png"))
    reopened.positive.setPlainText("Unsaved replacement")
    monkeypatch.setattr(workflow.QFileDialog, "getOpenFileName", lambda *args: ("", ""))
    seen = []
    def respond(button):
        box = QApplication.activeModalWidget()
        if isinstance(box, QMessageBox):
            seen.append(box.informativeText())
            box.button(button).click()
    QTimer.singleShot(20, lambda: respond(QMessageBox.Discard))
    click(action("Open Video Draft"))
    assert len(seen) == 1 and "local runtime" not in seen[0]
    assert reopened.positive.toPlainText() == "Unsaved replacement"
    QTimer.singleShot(20, lambda: respond(QMessageBox.Cancel))
    assert not window.close()
    assert len(seen) == 2
    assert reopened.positive.toPlainText() == "Unsaved replacement"
    QTimer.singleShot(20, lambda: respond(QMessageBox.Discard))
    assert window.close()
    assert len(seen) == 3
    assert target.read_bytes() == original
    assert not (folder / "jobs").exists()
