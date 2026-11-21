from datetime import datetime, timezone
from time import sleep
from types import SimpleNamespace

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.generation_execution import GenerationExecutionService
from qt_app import generation_workflow
from suite_core.manager.window import create_window, unconfigured
from test_generation_execution import FakeAdapter, ImmediateJobs, prepared


def test_manager_reviews_verified_job_without_runtime_or_ingest(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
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
        assert (job / "receipt.json").read_bytes() == receipt_bytes
        (job / "result.tags.json").write_bytes(b"changed")
        dialog.recover_button.click()
        wait(lambda: "changed" in dialog.status.text() and not dialog._pending)
    finally:
        dialog.deleteLater()
        window._generation_dialog = None
        window.close()
        app.processEvents()
