from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from time import monotonic, sleep
from threading import Event

from PIL import Image
from PySide6.QtWidgets import QApplication, QFileDialog, QPushButton

from core.generation_planning import load_plan_with_digest
from qt_app import generation_workflow
from suite_core.manager.window import create_window, unconfigured


def test_manager_remix_from_selected_image(tmp_path, monkeypatch):
    def denied(*args, **kwargs):
        raise AssertionError("Offline Remix attempted runtime lookup")

    monkeypatch.setattr(generation_workflow, "_saved_runtime_connection", denied)
    app = QApplication.instance() or QApplication([])
    session = SimpleNamespace(state="ready", admitted=SimpleNamespace(layout=SimpleNamespace(data_root=tmp_path)))
    window = create_window(unconfigured(datetime.now(timezone.utc)), normal_entry_session=session)
    window.resize(1920, 1080)
    window.show()
    window.navigation.setCurrentRow(window.page_rows["Applications"])
    button = next(b for b in window.findChildren(QPushButton) if b.text().startswith("Plan a Remix"))
    assert button.isVisible()
    source = tmp_path / "synthetic.png"
    Image.new("RGB", (32, 32), "blue").save(source)
    before = source.read_bytes()
    entered, release = Event(), Event()
    original_identity = generation_workflow._source_identity
    def hold(*args, **kwargs):
        entered.set()
        assert release.wait(5)
        return original_identity(*args, **kwargs)
    monkeypatch.setattr(generation_workflow, "_source_identity", hold)
    try:
        chooser_calls = []

        def cancel_while_closing(*args):
            chooser_calls.append(True)
            assert len(chooser_calls) == 1
            button.click()
            window.generate_plan_button.click()
            assert not window.close() and window.isVisible()
            assert "Finish or close the image chooser" in window.statusBar().currentMessage()
            return "", ""

        monkeypatch.setattr(QFileDialog, "getOpenFileName", cancel_while_closing)
        button.click()
        assert chooser_calls == [True]
        assert not window.statusBar().currentMessage()
        assert getattr(window, "_generation_dialog", None) is None
        picker_calls = []
        monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (picker_calls.append(True) or str(source), ""))
        button.click()
        assert entered.wait(2)
        button.click()
        assert picker_calls == [True]
        assert not window.close() and window.isVisible()
        assert "wait for image source preparation" in window.statusBar().currentMessage()
        release.set()
        deadline = monotonic() + 5
        while getattr(window, "_generation_dialog", None) is None and monotonic() < deadline:
            app.processEvents()
            sleep(.01)
        dialog = window._generation_dialog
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
        digest = dialog.plan.digest
        button.click()
        assert picker_calls == [True]
        assert window._generation_dialog is dialog and dialog.plan.digest == digest
        assert "close this Generate draft before choosing a Remix image" in dialog.status.text()
        assert dialog.close()
        assert window.close()
    finally:
        release.set()
        window.close()
        app.processEvents()
