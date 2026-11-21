from datetime import datetime, timezone
from pathlib import Path
from threading import Event
from types import SimpleNamespace

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QPushButton
from time import sleep

from core.video_generation_draft import load_video_draft
from qt_app import video_generation_dialog as dialog_module
from qt_app import video_generation_workflow as workflow
from suite_core.manager.window import create_window, unconfigured


def test_manager_video_draft_saves_registered_model_without_runtime(tmp_path, monkeypatch):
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
            sleep(.01)
        assert check()

    click(action("Plan a Video"))
    video = window._video_generation_dialog
    assert video.windowTitle() == "Plan a Video"
    assert not video.runtime_allowed
    for button in (video.setup_jump_button, video.start_button, video.preview_setup_button,
                   video.submit_button, video.finish_video_button, video.more_actions_button):
        assert not button.isVisible()
    from qt_app import model_selector_dialog
    picked = "sha256:" + "a" * 64
    selected_path = str(tmp_path / "synthetic-model.safetensors")

    class Selector:
        selected_resource_id = picked

        def __init__(self, *args, **kwargs):
            assert kwargs["allow_manage"] is False
            assert "Runtime readiness is unchecked" in kwargs["choice_scope_label"]
            self.selected_path = selected_path

        def exec(self):
            return QDialog.Accepted

    monkeypatch.setattr(model_selector_dialog, "ModelSelectorDialog", Selector)
    assert video.section_bar.isVisible() and video.section_bar.count() == 2
    QTest.mouseClick(video.section_bar, Qt.LeftButton, pos=video.section_bar.tabRect(1).center())
    click(video.model_buttons["transformer"])
    assert video.model_labels["transformer"].text() == picked
    assert video.grab().save(str(tmp_path / "manager-video-models.png"))
    QTest.mouseClick(video.section_bar, Qt.LeftButton, pos=video.section_bar.tabRect(0).center())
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
    finally:
        release.set()
    wait(lambda: target.is_file() and not video.has_active_background_work())
    assert load_video_draft(target).controls["positive"] == "A synthetic traveler turns"
    draft = load_video_draft(target)
    assert draft.controls["models"]["transformer"] == picked
    original = target.read_bytes()
    assert selected_path.encode() not in original
    click(video.close_button)
    assert window._video_generation_dialog is None
    monkeypatch.setattr(workflow.QFileDialog, "getOpenFileName", lambda *args: ("", ""))
    click(action("Open Video Draft"))
    assert window._video_generation_dialog is None
    monkeypatch.setattr(workflow.QFileDialog, "getOpenFileName", lambda *args: (str(target), ""))
    click(action("Open Video Draft"))
    reopened = window._video_generation_dialog
    assert reopened.positive.toPlainText() == "A synthetic traveler turns"
    assert reopened.model_labels["transformer"].text() == picked
    assert not reopened.start_button.isVisible() and not reopened.submit_button.isVisible()
    assert window.close()
    assert target.read_bytes() == original
    assert not (folder / "jobs").exists()
