from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from time import monotonic, sleep

from PIL import Image
from PySide6.QtCore import QTimer
from PySide6.QtGui import QFont, QFontDatabase
from qt_app.generation_saved_work_dialog import SavedGenerationWorkDialog
from PySide6.QtWidgets import QApplication, QFileDialog, QPushButton

from core.generation_planning import GenerationPlan, load_plan_with_digest, save_plan
from qt_app import generation_workflow
from suite_core.manager.window import create_window, unconfigured


def test_manager_remix_from_selected_image(tmp_path, monkeypatch):
    def denied(*args, **kwargs):
        raise AssertionError("Offline Remix attempted runtime lookup")

    monkeypatch.setattr(generation_workflow, "_saved_runtime_connection", denied)
    app = QApplication.instance() or QApplication([])
    font = QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
    assert font >= 0
    app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))
    capture = Path("generate-planning-placement-visual")
    capture.mkdir(exist_ok=True)
    session = SimpleNamespace(state="ready", admitted=SimpleNamespace(layout=SimpleNamespace(data_root=tmp_path)))
    window = create_window(unconfigured(datetime.now(timezone.utc)), normal_entry_session=session)
    window.resize(1920, 1080)
    window.show()
    window.navigation.setCurrentRow(window.page_rows["Applications"])
    button = next(b for b in window.findChildren(QPushButton) if b.text().startswith("Plan a Remix"))
    assert button.isVisible()
    app.processEvents()
    assert button.mapTo(window, button.rect().topLeft()).y() < window.categories_toggle.mapTo(window, window.categories_toggle.rect().topLeft()).y()
    assert window.grab().save(str(capture / 'applications.png'))
    source = tmp_path / "synthetic.png"
    Image.new("RGB", (32, 32), "blue").save(source)
    before = source.read_bytes()
    try:
        monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: ("", ""))
        button.click()
        assert getattr(window, "_generation_dialog", None) is None
        monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(source), ""))
        button.click()
        deadline = monotonic() + 5
        while getattr(window, "_generation_dialog", None) is None and monotonic() < deadline:
            app.processEvents()
            sleep(.01)
        dialog = window._generation_dialog
        dialog.resize(1350,850)
        app.processEvents()
        assert dialog.grab().save(str(capture / 'remix.png'))
        assert "then save or export the draft" in dialog.status.text()
        assert "offline review" in dialog.workflow_context.labels["using"].text()
        assert dialog.remix_source and dialog.plan.source_identity
        assert not dialog.runtime_allowed and dialog.submit_button.isHidden()
        assert source.read_bytes() == before
        target = tmp_path / "remix-draft.json"
        monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (str(target), ""))
        dialog.save_button.click()
        deadline = monotonic() + 5
        while dialog.has_active_background_work() and monotonic() < deadline:
            app.processEvents()
            sleep(.01)
        saved, _ = load_plan_with_digest(target)
        assert saved.source_identity == dialog.plan.source_identity
        assert source.read_bytes() == before
        assert dialog.close()
        Image.new("RGB", (32, 32), "red").save(source)
        changed = source.read_bytes()
        assert before != changed
        source_identity = generation_workflow._source_identity
        monkeypatch.setattr(generation_workflow, "_source_identity", denied)
        timer = QTimer(window)
        timer.setInterval(20)
        def start_blank():
            browser = QApplication.activeModalWidget()
            if isinstance(browser, SavedGenerationWorkDialog):
                timer.stop()
                browser.create_setup_button.click()
        timer.timeout.connect(start_blank)
        timeout = QTimer(window)
        timeout.setSingleShot(True)
        timeout.timeout.connect(lambda: QApplication.activeModalWidget() and QApplication.activeModalWidget().reject())
        timer.start()
        timeout.start(4000)
        window.generate_plan_button.click()
        timeout.stop()
        timer.stop()
        reopened = window._generation_dialog
        reopened.more_draft_actions_button.click()
        monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(target), ""))
        reopened.load_button.click()
        deadline = monotonic() + 5
        while reopened.has_active_background_work() and monotonic() < deadline:
            app.processEvents()
            sleep(.01)
        assert reopened.plan.to_dict() == saved.to_dict()
        assert "recorded source was not reverified" in reopened.status.text()
        assert source.read_bytes() == changed
        monkeypatch.setattr(generation_workflow, "_source_identity", source_identity)
        assert not reopened.reconnect_source_button.isHidden()
        monkeypatch.setattr(QFileDialog, "getOpenFileNames", lambda *args: ([str(source)], ""))
        reopened.reconnect_source_button.click()
        deadline = monotonic() + 5
        while reopened.has_active_background_work() and monotonic() < deadline:
            app.processEvents()
            sleep(.01)
        assert "do not match the saved source hashes" in reopened.status.text()
        assert not callable(reopened.source_image_provider)
        assert reopened.plan.to_dict() == saved.to_dict()
        source.write_bytes(before)
        reopened.reconnect_source_button.click()
        deadline = monotonic() + 5
        while reopened.has_active_background_work() and monotonic() < deadline:
            app.processEvents()
            sleep(.01)
        assert callable(reopened.source_image_provider)
        assert "Exact source images reconnected for offline review" in reopened.status.text()
        assert reopened.plan.to_dict() == saved.to_dict()
        assert reopened.submit_button.isHidden()
        blank = GenerationPlan.create(None)
        blank_path = tmp_path / "source-free.json"
        save_plan(blank_path, blank)
        monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(blank_path), ""))
        reopened.load_button.click()
        deadline = monotonic() + 5
        while reopened.has_active_background_work() and monotonic() < deadline:
            app.processEvents()
            sleep(.01)
        assert reopened.plan.to_dict() == blank.to_dict()
        assert not reopened.remix_source and not reopened.source_image_bytes
        assert reopened.source_image_provider is None and reopened.source_current_provider is None
        assert reopened.reconnect_source_button.isHidden()
        assert load_plan_with_digest(target)[0].to_dict() == saved.to_dict()
        assert reopened.close()
        assert window.close()
    finally:
        window.close()
        app.processEvents()
