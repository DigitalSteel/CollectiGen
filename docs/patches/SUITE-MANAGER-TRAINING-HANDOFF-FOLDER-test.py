from datetime import datetime, timezone
from pathlib import Path
from time import sleep
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog

from suite_core.manager import krea_training_review
from suite_core.manager.window import create_window, unconfigured
from training_adapter_fixtures import adapter_package


@pytest.mark.parametrize("valid", [True, False])
def test_manager_opens_only_the_reviewed_package_folder(tmp_path, monkeypatch, valid):
    app = QApplication.instance() or QApplication([])
    package, registry, _ = adapter_package(
        tmp_path, roles=("training", "validation"),
        update_config={"target_model_family": "SDXL", "output_kind": "lora"},
    )
    root = package.destination
    if not valid:
        (root / "collectigen-training-manifest.json").write_bytes(b"{}")
    before = {path: path.read_bytes() for path in root.rglob("*") if path.is_file()}
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: str(root))
    urls = []
    results = iter([False, True])

    def open_folder(url):
        urls.append(url.toLocalFile())
        return next(results)

    monkeypatch.setattr(krea_training_review.QDesktopServices, "openUrl", open_folder)
    session = SimpleNamespace(state="ready", admitted=SimpleNamespace(
        layout=SimpleNamespace(data_root=tmp_path)))
    window = create_window(unconfigured(datetime.now(timezone.utc)),
                           normal_entry_session=session, krea_registry_path=registry.path)
    original_font = app.font()
    font = QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
    assert font >= 0
    app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))
    window.resize(1920, 1080)
    window.show()
    window.navigation.setCurrentRow(window.page_rows["Applications"])
    errors = []

    def check_review():
        review = window._krea_review_dialog
        try:
            for _ in range(700):
                if not review.status.text().startswith("Checking the selected package"):
                    break
                QTest.qWait(10)
                sleep(0.01)
            assert review.folder_button.isVisible() == valid, review.status.text()
            if valid:
                assert review.grab().save(str(tmp_path / "verified-handoff.png"))
                review.folder_button.click()
                assert "could not be opened" in review.status.text()
                review.folder_button.click()
                assert [Path(path) for path in urls] == [root] * 2
                assert "Trainer readiness is unverified" in review.status.text()
            else:
                assert not urls
        except Exception as error:
            errors.append(error)
        finally:
            review.return_button.click()

    try:
        QTimer.singleShot(0, check_review)
        window.krea_training_review_button.click()
        assert not errors, errors
        assert window._krea_review_dialog is None
        assert {path: path.read_bytes() for path in root.rglob("*") if path.is_file()} == before
        assert window.close()
    finally:
        window.close()
        app.processEvents()
        app.setFont(original_font)
        QFontDatabase.removeApplicationFont(font)
