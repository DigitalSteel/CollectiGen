from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from time import monotonic, sleep
from hashlib import sha256
import json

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
        assert dialog.remix_source and dialog.plan.source_identity
        assert not dialog.runtime_allowed and dialog.submit_button.isHidden()
        assert source.read_bytes() == before
        dialog.image_task.setCurrentIndex(dialog.image_task.findData("reference_image"))
        reference = tmp_path / "synthetic-reference.png"
        Image.new("RGB", (32, 32), "red").save(reference)
        chooser_calls = []

        def cancel_reference(button, empty_selection):
            chooser_calls.append(button)
            assert chooser_calls.count(button) == 1
            button.click()
            assert not dialog.close()
            assert not window.close() and window.isVisible()
            return empty_selection, ""

        unmodified = dialog.plan.to_dict()
        assert dialog.references_button.isVisible()
        monkeypatch.setattr(QFileDialog, "getOpenFileNames", lambda *_: cancel_reference(dialog.references_button, []))
        dialog.references_button.click()
        assert dialog.plan.to_dict() == unmodified
        monkeypatch.setattr(QFileDialog, "getOpenFileNames", lambda *_: ([str(reference)], ""))
        dialog.references_button.click()
        deadline = monotonic() + 5
        while dialog.has_active_background_work() and monotonic() < deadline:
            app.processEvents()
            sleep(.01)
        assert len(dialog.plan.source_identity["collection"]) == 2
        app.processEvents()
        replace = next(button for button in dialog.reference_cards.findChildren(QPushButton)
                       if button.text() == "Replace…" and button.isVisible())
        added = dialog.plan.to_dict()
        monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *_: cancel_reference(replace, ""))
        replace.click()
        assert chooser_calls == [dialog.references_button, replace]
        assert dialog.plan.to_dict() == added
        assert not dialog.has_active_background_work()
        target = tmp_path / "remix-draft.json"
        save_chooser_calls = []

        def cancel_save(*args):
            save_chooser_calls.append(True)
            assert len(save_chooser_calls) == 1
            dialog.save_button.click()
            assert not dialog.close()
            assert not window.close() and window.isVisible()
            assert "Close held" in window.statusBar().currentMessage()
            return "", ""

        monkeypatch.setattr(QFileDialog, "getSaveFileName", cancel_save)
        dialog.save_button.click()
        assert save_chooser_calls == [True]
        assert not target.exists()
        assert not dialog.has_active_background_work()
        assert dialog.isVisible()
        monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (str(target), ""))
        dialog.save_button.click()
        deadline = monotonic() + 5
        while dialog.has_active_background_work() and monotonic() < deadline:
            app.processEvents()
            sleep(.01)
        saved, _ = load_plan_with_digest(target)
        assert saved.source_identity == dialog.plan.source_identity
        assert source.read_bytes() == before
        export_path = tmp_path / "portable-request.json"
        monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args, **kwargs: (str(export_path), ""))
        dialog.more_draft_actions_button.click()
        assert dialog.export_button.isVisible()
        dialog.export_button.click()
        deadline = monotonic() + 5
        while dialog.has_active_background_work() and monotonic() < deadline:
            app.processEvents()
            sleep(.01)
        exported, _ = load_plan_with_digest(export_path)
        assert exported.to_dict() == saved.to_dict()
        document = json.dumps(json.loads(export_path.read_bytes()), ensure_ascii=False)
        assert source.name not in document and str(source.parent) not in document
        assert reference.name not in document
        assert exported.source_identity["collection"][1]["image_sha256"] == sha256(reference.read_bytes()).hexdigest()
        assert exported.source_identity["collection"][0]["image_sha256"] == sha256(before).hexdigest()
        import base64
        assert base64.b64encode(before).decode() not in document
        assert source.read_bytes() == before
        portable_bytes = export_path.read_bytes()
        monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(export_path), ""))
        dialog.load_button.click()
        deadline = monotonic() + 5
        while dialog.has_active_background_work() and monotonic() < deadline:
            app.processEvents()
            sleep(.01)
        assert "original request file was preserved" in dialog.status.text()
        assert dialog.plan.to_dict() == exported.to_dict()
        assert not callable(dialog.source_image_provider)
        assert dialog.reconnect_source_button.isVisible()
        assert dialog.submit_button.isHidden()
        assert export_path.read_bytes() == portable_bytes
        assert source.read_bytes() == before
        assert dialog.close()
        assert window.close()
    finally:
        window.close()
        app.processEvents()
