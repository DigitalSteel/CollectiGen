"""Read-only package review from Manager Applications before runtime setup."""
from datetime import datetime, timezone
from time import monotonic

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog

from core import training_package
from suite_core.manager.krea_training_review import KreaTrainingReviewDialog
from suite_core.manager.window import create_window, unconfigured
from test_krea_training_compatibility import adapter_package


@pytest.mark.parametrize("family, fault", [("SDXL", None), ("Krea 2", None),
                                          ("SDXL", "caption"), ("SDXL", "inspection_limit")])
def test_read_only_training_review_without_registry_or_worker(tmp_path, monkeypatch, family, fault):
    package, _, _ = adapter_package(tmp_path, update_config={"target_model_family": family})
    folder = package.destination
    before = {path.relative_to(folder): path.read_bytes() for path in folder.rglob("*") if path.is_file()}
    app = QApplication.instance() or QApplication([])
    font = QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
    assert font >= 0
    app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))
    window = create_window(unconfigured(datetime.now(timezone.utc)))
    window.resize(1920, 1080)
    window.show()
    window.navigation.setCurrentRow(window.page_rows["Applications"])
    app.processEvents()
    button = window.krea_training_review_button
    seen = {}
    deadline = 0

    def inspect_dialog():
        dialog = app.activeModalWidget()
        if isinstance(dialog, KreaTrainingReviewDialog) and (
                not dialog.status.text().startswith("Checking") or monotonic() >= deadline):
            seen.update(status=dialog.status.text(), tabs=dialog.tabs.isEnabled(),
                        captions=tuple(dialog.tabs.widget(index).toPlainText()
                                       for index in range(dialog.tabs.count())
                                       if dialog.tabs.tabText(index) in {"Captions", "Dataset"}),
                        dataset=dialog.dataset_button.isVisible(),
                        text=dialog.sections[0].toPlainText())
            QTest.mouseClick(dialog.return_button, Qt.LeftButton)
        elif monotonic() < deadline:
            QTimer.singleShot(20, inspect_dialog)

    try:
        assert button.isVisible() and button.isEnabled()
        monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: str(folder))
        if fault == "inspection_limit":
            limits = training_package.TrainingPackageVerificationLimits(manifest_bytes=32)
            with monkeypatch.context() as patch:
                patch.setattr(training_package, "TrainingPackageVerificationLimits", lambda: limits)
                deadline = monotonic() + 15
                QTimer.singleShot(0, inspect_dialog)
                QTest.mouseClick(button, Qt.LeftButton)
            assert not seen["tabs"] and not seen["dataset"]
            assert "exceeds the review limits. Choose a smaller package" in seen["status"]
            assert package.verification.package_fingerprint not in seen["text"]
            assert button.isVisible() and button.isEnabled()
            assert {path.relative_to(folder): path.read_bytes()
                    for path in folder.rglob("*") if path.is_file()} == before
            seen.clear()
        if fault == "caption":
            item = package.verification.manifest["package_plan"]["items"][0]
            caption_path = item["caption_path"]
            caption = folder / caption_path
            changed = before[caption.relative_to(folder)] + b"\nchanged"
            caption.write_bytes(changed)
            deadline = monotonic() + 15
            QTimer.singleShot(0, inspect_dialog)
            QTest.mouseClick(button, Qt.LeftButton)
            assert not seen["tabs"] and not seen["dataset"]
            assert all("changed" not in text and item["image_path"] not in text
                       for text in seen["captions"])
            assert "The selected package could not be verified" in seen["status"]
            assert "export a fresh package from Training" in seen["status"]
            assert "return to Applications" in seen["status"]
            assert caption.read_bytes() == changed
            assert button.isVisible() and button.isEnabled()
            caption.write_bytes(before[caption.relative_to(folder)])
            seen.clear()
        deadline = monotonic() + 15
        QTimer.singleShot(0, inspect_dialog)
        QTest.mouseClick(button, Qt.LeftButton)
        assert not seen["dataset"]
        if family == "SDXL":
            assert seen["tabs"] and "Trainer readiness is unverified" in seen["status"]
            assert package.verification.package_fingerprint in seen["text"]
            if fault == "caption":
                assert any(item["image_path"] in text for text in seen["captions"])
        else:
            assert seen["tabs"] and "needs an admitted model registry" in seen["status"]
            assert package.verification.package_fingerprint in seen["text"]
            assert "Registered base and trainer readiness are unverified" in seen["text"]
        assert button.isVisible() and window.close()
        assert {path.relative_to(folder): path.read_bytes()
                for path in folder.rglob("*") if path.is_file()} == before
    finally:
        window.close()
        app.processEvents()
