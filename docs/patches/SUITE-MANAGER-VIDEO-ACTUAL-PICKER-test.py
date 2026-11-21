from datetime import datetime, timezone
from pathlib import Path
from threading import Event
from types import SimpleNamespace

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton
from time import sleep

from core.video_generation_draft import load_video_draft
from qt_app import video_generation_dialog as dialog_module
from qt_app import video_generation_workflow as workflow
from suite_core.manager.window import create_window, unconfigured


def test_manager_video_draft_uses_actual_registered_model_picker(tmp_path, monkeypatch):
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
    from core.model_resource_registry import inspect_model_resource
    from qt_app.model_selector_dialog import ModelSelectorDialog
    from test_model_selector_ui import _model

    selected = _model(tmp_path / "synthetic-wan-transformer.safetensors")
    selected_path = str(selected)
    picked = video.registry.register(inspect_model_resource(selected), role="unet", family="Wan2.2",
                                     expected_registry=video.registry.snapshot()[1])
    registry_before = video.registry.snapshot()[0]
    model_before = selected.read_bytes()
    monkeypatch.setattr(dialog_module, "_wan_recipe_declarations",
                        lambda component: ((picked, "unet", "Wan2.2"),) if component == "transformer" else ())
    assert video.section_bar.isVisible() and video.section_bar.count() == 2
    QTest.mouseClick(video.section_bar, Qt.LeftButton, pos=video.section_bar.tabRect(1).center())
    events = []
    errors = []
    timer = QTimer(video)
    timer.setInterval(100)
    ticks = 0

    def pick_model():
        nonlocal ticks
        ticks += 1
        picker = app.activeModalWidget()
        try:
            if ticks >= 100:
                raise AssertionError((events, type(picker).__name__, picker.status.text() if isinstance(picker, ModelSelectorDialog) else None))
            if not isinstance(picker, ModelSelectorDialog) or picker._task is not None:
                return
            if events:
                return
            assert not picker.allow_manage and not picker.find_models_button.isVisible()
            assert "Runtime readiness is unchecked" in picker.choice_scope_label
            assert picker.models.topLevelItemCount() == 1
            item = picker.models.topLevelItem(0)
            picker.models.setFocus()
            QTest.keyClick(picker.models, Qt.Key_Home)
            if picker.models.currentItem() is not item:
                return
            if picker.use_button.isEnabled():
                events.append("Use Model")
                click(picker.use_button)
        except Exception as error:
            errors.append(error)
            timer.stop()
            if picker is not None:
                picker.reject()

    timer.timeout.connect(pick_model)
    timer.start()
    try:
        click(video.model_buttons["transformer"])
    finally:
        timer.stop()
    if errors:
        raise errors[0]
    assert events == ["Use Model"]
    registry_after = video.registry.snapshot()[0]
    usage = registry_after["resources"][picked]["user"]
    assert usage.pop("use_count") == 1
    assert usage.pop("last_used_at")
    assert usage.pop("last_used_role") == "unet"
    assert usage.pop("last_used_family") == "Wan2.2"
    if not usage and "user" not in registry_before["resources"][picked]:
        del registry_after["resources"][picked]["user"]
    assert registry_after == registry_before
    assert selected.read_bytes() == model_before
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
