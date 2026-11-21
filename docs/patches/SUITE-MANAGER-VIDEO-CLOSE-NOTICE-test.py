from datetime import datetime, timezone
from pathlib import Path
from threading import Event
from types import SimpleNamespace

from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton

from core import video_generation_draft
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
    video.task_choice.setCurrentIndex(video.task_choice.findData("i2v"))
    source = tmp_path / "synthetic.png"
    Image.new("RGB", (32, 32), "red").save(source)
    original_source = source.read_bytes()
    source_choices = []

    def cancel_source(*args):
        source_choices.append(True)
        assert len(source_choices) == 1
        click(video.source_button)
        click(video.close_button)
        assert video.isVisible()
        assert not window.close()
        assert "video draft chooser" in window.statusBar().currentMessage()
        return "", ""

    monkeypatch.setattr(workflow.QFileDialog, "getOpenFileName", cancel_source)
    click(video.source_button)
    assert source_choices == [True] and video._source_ref is None
    assert not window.statusBar().currentMessage()
    assert video.positive.toPlainText() == "A synthetic traveler turns"
    monkeypatch.setattr(workflow.QFileDialog, "getOpenFileName", lambda *args: (str(source), ""))
    click(video.source_button)
    wait(lambda: video._source_ref is not None and not video.has_active_background_work())
    source_ref = video._source_ref.to_dict()
    folder = tmp_path / "Manager" / "video_generation"
    target = folder / "saved.json"
    save_choices = []

    def cancel_save(*args):
        save_choices.append(True)
        assert len(save_choices) == 1
        click(video.save_button)
        click(video.close_button)
        assert video.isVisible()
        assert not window.close()
        assert "video draft chooser" in window.statusBar().currentMessage()
        return "", ""

    monkeypatch.setattr(workflow.QFileDialog, "getSaveFileName", cancel_save)
    click(video.save_button)
    assert save_choices == [True]
    assert not target.exists()
    assert not window.statusBar().currentMessage()
    assert video.positive.toPlainText() == "A synthetic traveler turns"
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
    controls = load_video_draft(target).controls
    assert controls["positive"] == "A synthetic traveler turns"
    assert controls["source_image"] == source_ref
    original = target.read_bytes()
    window.statusBar().showMessage("Another operation has a status.")
    click(video.close_button)
    assert window.statusBar().currentMessage() == "Another operation has a status."
    window.statusBar().clearMessage()
    assert window._video_generation_dialog is None
    monkeypatch.setattr(workflow.QFileDialog, "getOpenFileName", lambda *args: ("", ""))
    click(action("Open Video Draft"))
    assert window._video_generation_dialog is None
    oversized = folder / "oversized.json"
    oversized_bytes = b" " * 33
    oversized.write_bytes(oversized_bytes)
    notices = []
    with monkeypatch.context() as patch:
        patch.setattr(video_generation_draft, "MAX_JSON_BYTES", 32)
        patch.setattr(workflow.QFileDialog, "getOpenFileName", lambda *args: (str(oversized), ""))
        patch.setattr(workflow.QMessageBox, "information",
                      lambda parent, title, message: notices.append((title, message)))
        click(action("Open Video Draft"))
    assert window._video_generation_dialog is None
    assert oversized.read_bytes() == oversized_bytes
    assert target.read_bytes() == original
    (title, message), = notices
    assert title == "Video draft needs attention"
    assert "byte limit" in message and "Choose Open Video Draft again" in message
    monkeypatch.setattr(workflow.QFileDialog, "getOpenFileName", lambda *args: (str(target), ""))
    click(action("Open Video Draft"))
    reopened = window._video_generation_dialog
    assert not window.statusBar().currentMessage()
    assert reopened.positive.toPlainText() == "A synthetic traveler turns"
    different_source = tmp_path / "different.png"
    Image.new("RGB", (32, 32), "blue").save(different_source)
    monkeypatch.setattr(workflow.QFileDialog, "getOpenFileName", lambda *args: (str(different_source), ""))
    click(reopened.source_button)
    wait(lambda: not reopened.has_active_background_work())
    assert reopened._source_ref is None
    assert "differ from the saved draft" in reopened.status.text()
    assert reopened.positive.toPlainText() == "A synthetic traveler turns"
    assert target.read_bytes() == original
    monkeypatch.setattr(workflow.QFileDialog, "getOpenFileName", lambda *args: (str(source), ""))
    click(reopened.source_button)
    wait(lambda: reopened._source_ref is not None and not reopened.has_active_background_work())
    assert reopened._source_ref.to_dict() == source_ref
    retry = folder / "reattached.json"
    monkeypatch.setattr(workflow.QFileDialog, "getSaveFileName", lambda *args: (str(retry), ""))
    click(reopened.save_button)
    wait(lambda: retry.is_file() and not reopened.has_active_background_work())
    assert load_video_draft(retry).controls["source_image"] == source_ref
    evidence = Path.cwd() / "video-planning-evidence"
    evidence.mkdir(exist_ok=True)
    assert window.grab().save(str(evidence / "manager.png"))
    assert reopened.grab().save(str(evidence / "reopened.png"))
    assert window.close()
    assert target.read_bytes() == original
    assert source.read_bytes() == original_source
    assert not (folder / "jobs").exists()
