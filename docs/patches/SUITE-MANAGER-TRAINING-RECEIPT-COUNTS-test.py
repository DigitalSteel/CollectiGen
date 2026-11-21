from time import sleep

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from suite_core.manager.krea_training_review import KreaTrainingReviewDialog
from training_adapter_fixtures import adapter_package


def _wait_for(predicate):
    for _ in range(250):
        if predicate():
            return
        QTest.qWait(10)
        sleep(0.01)
    assert predicate()


def test_incomplete_dataset_receipt_refuses_pass_and_allows_retry(tmp_path):
    app = QApplication.instance() or QApplication([])
    package, _, _ = adapter_package(tmp_path, roles=("training", "validation"),
                                    update_config={"target_model_family": "SDXL", "output_kind": "lora", "repeats": 3})
    calls = []

    def verify(verification, *, should_cancel):
        calls.append(verification.package_fingerprint)
        reply = {"status": "admitted", "preflight_receipt_sha256": "a" * 64,
                 "binding": {"package_fingerprint": verification.package_fingerprint}}
        if len(calls) == 2:
            reply["summary"] = {"training_images": 1, "evaluation_images": 1, "epoch_exposures": 2}
        if len(calls) == 3:
            reply["summary"] = {"training_images": 1, "evaluation_images": 1, "epoch_exposures": 3}
        return reply

    dialog = KreaTrainingReviewDialog(package.destination, None, None, dataset_verifier=verify)
    dialog.show()
    try:
        _wait_for(lambda: dialog.status.text() != "Checking the selected package…")
        assert dialog.dataset_button.isVisible(), dialog.status.text()
        dialog.dataset_button.click()
        _wait_for(lambda: "incomplete inspection counts" in dialog.status.text())
        assert dialog.dataset_button.isEnabled()
        assert "Dataset inspection receipt" not in dialog.sections[0].toPlainText()
        dialog.dataset_button.click()
        _wait_for(lambda: "counts did not match this package" in dialog.status.text())
        assert dialog.dataset_button.isEnabled()
        assert "Dataset inspection receipt" not in dialog.sections[0].toPlainText()
        dialog.dataset_button.click()
        _wait_for(lambda: "Dataset inspection passed" in dialog.status.text())
        assert "Trainer readiness is unverified" in dialog.status.text()
        assert "Training images inspected: 1" in dialog.sections[0].toPlainText()
        assert "Evaluation images inspected: 1" in dialog.sections[0].toPlainText()
        assert "Planned training exposures per epoch: 3" in dialog.sections[0].toPlainText()
        assert calls == [package.verification.package_fingerprint] * 3
    finally:
        dialog.close()
        app.processEvents()


def test_dataset_verifier_invalidates_review_of_changed_package(tmp_path):
    app = QApplication.instance() or QApplication([])
    package, _, _ = adapter_package(
        tmp_path, update_config={"target_model_family": "SDXL", "output_kind": "lora"},
    )
    item = package.verification.manifest["package_plan"]["items"][0]
    caption = package.destination / item["caption_path"]

    def verify(verification, *, should_cancel):
        return {
            "status": "held", "reason": "package_unavailable_or_changed",
            "preflight_receipt_sha256": "a" * 64,
            "binding": {"package_fingerprint": verification.package_fingerprint},
        }

    dialog = KreaTrainingReviewDialog(package.destination, None, None, dataset_verifier=verify)
    dialog.resize(1100, 750)
    dialog.show()
    try:
        _wait_for(dialog.dataset_button.isVisible)
        caption.write_bytes(b"externally changed")
        QTest.mouseClick(dialog.dataset_button, Qt.LeftButton)
        _wait_for(lambda: "choose a current package" in dialog.status.text())
        assert not dialog.tabs.isEnabled()
        assert not any(button.isEnabled() for button in (
            dialog.folder_button, dialog.adapter_button, dialog.dataset_button,
        ))
        assert caption.read_bytes() == b"externally changed"
        assert dialog.return_button.isEnabled()
        dialog.return_button.click()
        assert not dialog.isVisible()
    finally:
        dialog.close()
        app.processEvents()
