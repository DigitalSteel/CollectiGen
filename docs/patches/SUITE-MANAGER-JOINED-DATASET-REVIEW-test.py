from threading import Event
from time import sleep

import pytest
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from suite_core.manager.krea_training_review import KreaTrainingReviewDialog
from training_adapter_fixtures import adapter_package


def wait(predicate):
    for _ in range(300):
        if predicate():
            return
        QTest.qWait(10)
        sleep(0.01)
    assert predicate()


@pytest.mark.parametrize("cancel", [False, True])
def test_dataset_review_rejects_wrong_identity_or_drains_on_close(tmp_path, cancel):
    app = QApplication.instance() or QApplication([])
    package, _, _ = adapter_package(tmp_path, roles=("training", "validation"),
                                    update_config={"target_model_family": "SDXL", "output_kind": "lora", "repeats": 3})
    root = package.destination
    before = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    entered, release = Event(), Event()
    cancellation = []

    def verifier(verification, *, should_cancel):
        assert verification.package_fingerprint == package.verification.package_fingerprint
        entered.set()
        assert release.wait(5)
        cancellation.append(should_cancel())
        return {"status": "admitted", "preflight_receipt_sha256": "a" * 64,
                "binding": {"package_fingerprint": "b" * 64}}

    dialog = KreaTrainingReviewDialog(root, None, None, dataset_verifier=verifier)
    dialog.show()
    try:
        wait(lambda: not dialog.status.text().startswith("Checking"))
        assert dialog.dataset_button.isVisible(), dialog.status.text()
        dialog.dataset_button.click()
        wait(entered.is_set)
        if cancel:
            assert not dialog.close() and dialog.isVisible()
            assert "Waiting for the review worker" in dialog.status.text()
            assert not dialog.return_button.isEnabled()
        release.set()
        if cancel:
            wait(lambda: not dialog.isVisible())
        else:
            wait(dialog.dataset_button.isEnabled)
            assert "did not match this package" in dialog.status.text()
        assert cancellation == [cancel]
        assert "Dataset inspection receipt" not in dialog.sections[0].toPlainText()
        assert {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()} == before
    finally:
        release.set()
        dialog.close()
        app.processEvents()


def test_manager_close_waits_for_original_dataset_review(tmp_path, monkeypatch):
    from datetime import datetime, timezone

    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QFileDialog

    from suite_core.manager.window import create_window, unconfigured

    app = QApplication.instance() or QApplication([])
    package, _, _ = adapter_package(
        tmp_path, roles=("training", "validation"),
        update_config={"target_model_family": "SDXL", "output_kind": "lora", "repeats": 3},
    )
    root = package.destination
    before = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    entered, release = Event(), Event()
    observed = []
    errors = []

    def verifier(verification, *, should_cancel):
        entered.set()
        assert release.wait(5)
        observed.append((verification.package_fingerprint, should_cancel()))
        return {"status": "held"}

    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: str(root))
    window = create_window(unconfigured(datetime.now(timezone.utc)), dataset_verifier=verifier)
    window.resize(1920, 1080)
    window.show()
    window.navigation.setCurrentRow(window.page_rows["Applications"])
    app.processEvents()

    def check_close():
        dialog = window._krea_review_dialog
        try:
            assert dialog is not None
            wait(dialog.dataset_button.isVisible)
            dialog.dataset_button.click()
            wait(entered.is_set)
            original = dialog._future
            assert not window.close()
            assert window.isVisible() and dialog.isVisible()
            assert dialog._future is original and not original.done()
            assert "Waiting for the review worker" in dialog.status.text()
            assert not dialog.return_button.isEnabled()
        except Exception as exc:
            errors.append(exc)
            if dialog is not None:
                dialog.reject()
        finally:
            release.set()

    try:
        assert window.krea_training_review_button.isVisible()
        QTimer.singleShot(0, check_close)
        window.krea_training_review_button.click()
        assert not errors, errors
        wait(lambda: not window.isVisible())
        assert window._krea_review_dialog is None
        assert observed == [(package.verification.package_fingerprint, True)]
        assert {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()} == before
    finally:
        release.set()
        window.close()
        app.processEvents()
