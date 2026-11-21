"""The read-only Manager package review dispatches only an eligible dataset check."""

from datetime import datetime, timezone
from time import monotonic, sleep
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog

from suite_core.manager.krea_training_review import KreaTrainingReviewDialog
from suite_core.manager.window import create_window, unconfigured
from training_adapter_fixtures import adapter_package


@pytest.mark.parametrize("package_changed", [False, True])
def test_dataset_check_respects_review_state(tmp_path, monkeypatch, package_changed):
    from PySide6.QtGui import QDesktopServices

    app = QApplication.instance() or QApplication([])
    package, registry, _ = adapter_package(
        tmp_path, update_config={"target_model_family": "SDXL", "output_kind": "lora"}
    )
    before = {path: path.read_bytes() for path in package.destination.rglob("*") if path.is_file()}
    checks = []

    def verify(verified, *, should_cancel):
        checks.append(verified.package_fingerprint)
        assert not should_cancel()
        if len(checks) > 1:
            return {}
        manifest = verified.manifest
        training = manifest["counts"]["training"]
        return {
            "status": "admitted",
            "preflight_receipt_sha256": "a" * 64,
            "binding": {"package_fingerprint": verified.package_fingerprint},
            "summary": {
                "training_images": training,
                "evaluation_images": manifest["counts"]["included_images"] - training,
                "epoch_exposures": training * manifest["training_configuration"]["weighting"]["repeats"],
            },
        }

    opened = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: opened.append(url) or True)

    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *args: str(package.destination))
    session = SimpleNamespace(state="ready", admitted=SimpleNamespace(layout=SimpleNamespace(data_root=tmp_path)))
    window = create_window(unconfigured(datetime.now(timezone.utc)), normal_entry_session=session,
                           krea_registry_path=registry.path, dataset_verifier=verify)
    window.resize(1920, 1080)
    window.show()
    window.navigation.setCurrentRow(window.page_rows["Applications"])
    def wait(predicate):
        end = monotonic() + 5
        while not predicate() and monotonic() < end:
            app.processEvents()
            sleep(0.01)
        assert predicate()

    def review(dialog):
        assert window._krea_review_dialog is dialog
        dialog.show()
        try:
            wait(dialog.dataset_button.isVisible)
            original = dialog._future
            dialog.dataset_button.hide()
            dialog._verify_dataset()
            assert dialog._future is original
            dialog.dataset_button.show()
            dialog.dataset_button.setEnabled(False)
            dialog._verify_dataset()
            assert dialog._future is original
            dialog.dataset_button.setEnabled(True)
            dialog._adapter_preview = object()
            dialog._verify_dataset()
            assert dialog._future is original
            dialog._adapter_preview = None
            dialog._cancel.set()
            dialog._verify_dataset()
            assert dialog._future is original
            dialog._cancel.clear()
            assert checks == []

            QTest.mouseClick(dialog.dataset_button, Qt.LeftButton)
            wait(lambda: not dialog._checking_dataset)
            assert checks == [package.verification.package_fingerprint]
            assert "Dataset inspection passed" in dialog.status.text()
            assert "Dataset inspection receipt: " + "a" * 64 in dialog.sections[0].toPlainText()

            if package_changed:
                item = package.verification.manifest["package_plan"]["items"][0]
                caption = package.destination / item["caption_path"]
                before[caption] += b" synthetic external change"
                caption.write_bytes(before[caption])
            QTest.mouseClick(dialog.folder_button, Qt.LeftButton)
            if package_changed:
                wait(lambda: "Package changed" in dialog.status.text())
                assert not opened and not dialog.tabs.isEnabled()
                assert not dialog.dataset_button.isEnabled()
                assert "Dataset inspection receipt:" not in dialog.sections[0].toPlainText()
                assert len(checks) == 1
                assert all(path.read_bytes() == raw for path, raw in before.items())
                return
            wait(lambda: dialog.dataset_button.isEnabled())
            QTest.mouseClick(dialog.dataset_button, Qt.LeftButton)
            wait(lambda: not dialog._checking_dataset)
            assert checks == [package.verification.package_fingerprint] * 2
            assert "no usable receipt" in dialog.status.text()
            assert dialog.dataset_button.isEnabled()
            assert "Dataset inspection receipt:" not in dialog.sections[0].toPlainText()
            assert package.verification.package_fingerprint in dialog.sections[0].toPlainText()
            assert all(path.read_bytes() == raw for path, raw in before.items())
        finally:
            dialog._adapter_preview = None
            dialog.reject()

    monkeypatch.setattr(KreaTrainingReviewDialog, "exec", review)
    try:
        QTest.mouseClick(window.krea_training_review_button, Qt.LeftButton)
        assert checks
    finally:
        window.close()
