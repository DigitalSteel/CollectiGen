from datetime import datetime, timezone
import json

import pytest
from time import sleep
from types import SimpleNamespace

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.generation_execution import GenerationExecutionService
from qt_app import generation_workflow
from suite_core.manager.window import create_window, unconfigured
from test_generation_execution import FakeAdapter, ImmediateJobs, prepared


@pytest.mark.parametrize('verify_organizer', [False, True], ids=['manager', 'organizer'])
def test_manager_copies_exact_receipt_path_without_runtime_or_ingest(tmp_path, monkeypatch, verify_organizer):
    app = QApplication.instance() or QApplication([])
    old_font = app.font()
    font = QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
    assert font >= 0
    app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))
    data = tmp_path / "SuiteData"
    service = GenerationExecutionService(data / "Manager/generation", ImmediateJobs())
    receipt = service.submit(FakeAdapter(), prepared(), confirmed=True).result
    assert receipt["state"] == "verified"
    job = service._path(receipt["job_id"])
    receipt_bytes = (job / "receipt.json").read_bytes()
    session = SimpleNamespace(state="ready", admitted=SimpleNamespace(layout=SimpleNamespace(data_root=data)))
    window = create_window(unconfigured(datetime.now(timezone.utc)), normal_entry_session=session)
    window.resize(1920, 1080)
    window.show()
    window.navigation.setCurrentRow(window.page_rows["Applications"])

    def deny(*args, **kwargs):
        raise AssertionError("A verified result review must never call runtime recovery")

    monkeypatch.setattr(GenerationExecutionService, "recover", deny)
    monkeypatch.setattr(generation_workflow, "choose_generation_draft",
                        lambda host, **kwargs: generation_workflow.open_generation_workspace(host, force_new=True))
    window.generate_plan_button.click()
    dialog = window._generation_dialog

    def wait(predicate):
        for _ in range(300):
            if predicate():
                return
            QTest.qWait(10)
            sleep(0.01)
        assert predicate()

    try:
        assert dialog.tabs.tabText(3) == "Verified Results" and dialog.tabs.isTabVisible(3)
        dialog.tabs.setCurrentIndex(3)
        dialog.history_button.click()
        wait(lambda: dialog.history_choice.count() == 1 and not dialog._pending)
        dialog.recover_button.click()
        wait(lambda: dialog.receipt is not None and not dialog._pending)
        assert dialog.receipt["job_id"] == receipt["job_id"]
        assert dialog.preview_result_button.isVisible() and not dialog.ingest_button.isVisible()
        dialog.preview_result_button.click()
        wait(lambda: dialog.result_preview.isVisible() and not dialog._pending)
        assert not dialog.submit_button.isVisible()
        assert dialog.copy_receipt_path_button.isVisible()
        dialog.copy_receipt_path_button.click()
        wait(lambda: not dialog._pending and "Receipt path copied" in dialog.status.text())
        assert app.clipboard().text() == str(job / "receipt.json")
        (tmp_path / "copied-receipt-path.txt").write_text(app.clipboard().text(), encoding="utf-8")
        assert dialog.grab().save(str(tmp_path / "receipt-path.png"))
        if verify_organizer:
            from qt_app.ingest_page import IngestPage, QFileDialog
            monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (app.clipboard().text(), ""))
            previews = []
            organizer_page = SimpleNamespace(
                _batch_task=None,
                _add_images_start_folder=lambda: str(tmp_path),
                _start_ingest_import_preview=lambda *args, **kwargs: previews.append((args, kwargs)),
            )
            IngestPage.choose_manager_generation_result(organizer_page)
            (kind, sources), options = previews.pop()
            assert kind == "files" and sources == [job / "result.png"]
            assert options["preserve_source"]
            handoff, = options["verified_versions"]
            assert dict(handoff.verify())[str(sources[0])] == receipt["outputs"][0]["sha256"]
        app.clipboard().setText("unchanged")
        assert (job / "receipt.json").read_bytes() == receipt_bytes
        changed_receipt = json.loads(receipt_bytes)
        changed_receipt["state"] = "failed"
        (job / "receipt.json").write_text(json.dumps(changed_receipt), encoding="utf-8")
        dialog.copy_receipt_path_button.click()
        wait(lambda: "retained result changed" in dialog.status.text() and not dialog._pending)
        assert app.clipboard().text() == "unchanged"
        (job / "receipt.json").write_bytes(receipt_bytes)
        sidecar = job / "result.tags.json"
        original_sidecar = sidecar.read_bytes()
        try:
            sidecar.write_bytes(b"changed")
            dialog.copy_receipt_path_button.click()
            wait(lambda: "changed" in dialog.status.text() and not dialog._pending)
            assert app.clipboard().text() == "unchanged"
        finally:
            sidecar.write_bytes(original_sidecar)
    finally:
        dialog.deleteLater()
        window._generation_dialog = None
        window.close()
        app.processEvents()
        app.setFont(old_font)
        QFontDatabase.removeApplicationFont(font)
