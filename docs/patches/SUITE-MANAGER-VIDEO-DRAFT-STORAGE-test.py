from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QApplication, QWidget

from core.background_jobs import BackgroundJobManager
from core.video_generation_draft import load_video_draft
from qt_app import video_generation_workflow as workflow


def test_scoped_video_draft_storage(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    host = QWidget()
    data_root = tmp_path / "Manager"
    directory = data_root / "video_generation"
    host.state = SimpleNamespace(jobs=BackgroundJobManager(), settings=None,
                                 generation_data_root=data_root)
    dialog = workflow.open_video_generation_workspace(host)
    assert dialog.storage_root == directory
    assert dialog.scoped_drafts
    assert dialog.runtime_binding is None
    dialog.positive.setPlainText("Synthetic traveler")
    outside = tmp_path / "outside.json"
    inside = directory / "inside.json"
    monkeypatch.setattr(workflow.QFileDialog, "getSaveFileName", lambda *args: (str(outside), ""))
    assert not dialog.save_draft()
    assert not outside.exists()
    stream = directory / "inside.json:alternate.json"
    monkeypatch.setattr(workflow.QFileDialog, "getSaveFileName", lambda *args: (str(stream), ""))
    assert not dialog.save_draft()

    def run(label, operation, completed, **kwargs):
        completed(operation())

    monkeypatch.setattr(dialog, "_run", run)
    monkeypatch.setattr(workflow.QFileDialog, "getSaveFileName", lambda *args: (str(inside), ""))
    assert dialog.save_draft()
    assert load_video_draft(inside).controls["positive"] == "Synthetic traveler"
    original = inside.read_bytes()
    assert not dialog.save_draft()
    assert inside.read_bytes() == original

    outside.write_bytes(original)
    refused = []
    monkeypatch.setattr(workflow.QMessageBox, "information", lambda *args: refused.append(args[1]))
    monkeypatch.setattr(workflow.QFileDialog, "getOpenFileName", lambda *args: (str(outside), ""))
    dialog.positive.setPlainText("Current work")
    dialog._choose_draft_to_load()
    assert dialog.positive.toPlainText() == "Current work"
    assert workflow.choose_video_generation_draft(host) is None
    assert refused == ["Video draft needs attention"]
    assert outside.read_bytes() == original

    monkeypatch.setattr(workflow.QFileDialog, "getOpenFileName", lambda *args: (str(inside), ""))
    dialog._choose_draft_to_load()
    assert dialog.positive.toPlainText() == "Synthetic traveler"
    dialog.close_workspace()
    app.processEvents()
    assert host._video_generation_dialog is None
    reopened = workflow.choose_video_generation_draft(host)
    assert reopened.positive.toPlainText() == "Synthetic traveler"
    reopened.close_workspace()
    assert host._video_generation_dialog is None
    assert host.state.jobs.shutdown(wait=False)
    assert inside.read_bytes() == original
