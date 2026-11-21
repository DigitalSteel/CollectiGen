"""Verified Krea package review without admitted model-registry access."""
from pathlib import Path
from time import monotonic, sleep

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from suite_core.manager.krea_training_review import KreaTrainingReviewDialog
from test_krea_training_compatibility import adapter_package


@pytest.mark.parametrize("damaged_registry", [False, True])
def test_krea_package_retains_manual_review_without_registry(tmp_path, monkeypatch, damaged_registry):
    app = QApplication.instance() or QApplication([])
    previous_font = app.font()
    font = QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
    assert font >= 0
    app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))
    from core.krea_training_compatibility import KreaTrainingCompatibilityService

    def deny_report(*args, **kwargs):
        raise AssertionError("No compatibility report is allowed without admitted registry access")

    result, _, _ = adapter_package(tmp_path)
    registry_path = None
    if damaged_registry:
        registry_path = tmp_path / "damaged-model-resources.json"
        registry_path.write_bytes(b"{broken registry")
    else:
        monkeypatch.setattr(KreaTrainingCompatibilityService, "report", deny_report)
    package = result.destination
    before = {p.relative_to(package): p.read_bytes() for p in package.rglob("*") if p.is_file()}
    item = result.verification.manifest["package_plan"]["items"][0]
    dialog = KreaTrainingReviewDialog(package, registry_path, None)
    dialog.show()
    try:
        deadline = monotonic() + 12
        while dialog.status.text().startswith("Checking") and monotonic() < deadline:
            app.processEvents()
            sleep(.02)
        assert dialog.tabs.isEnabled(), dialog.status.text()
        assert dialog.tabs.tabText(2) == "Dataset"
        assert dialog.tabs.tabText(3) == "Captions"
        QTest.mouseClick(dialog.tabs.tabBar(), Qt.LeftButton,
                         pos=dialog.tabs.tabBar().tabRect(3).center())
        captions = dialog.tabs.currentWidget()
        assert captions.isReadOnly()
        assert item["image_path"] in captions.toPlainText()
        assert before[Path(item["caption_path"])].decode().strip() in captions.toPlainText()
        configuration = result.verification.manifest["training_configuration"]
        adapter = configuration["adapter"]
        settings = dialog.sections[1].toPlainText()
        assert f"Package adapter: {adapter['id']} (version {adapter['version']})" in settings
        assert f"Settings schema: {configuration['schema_version']}" in settings
        assert "does not contain a trainer-specific configuration" in settings
        expected = ("model registry needs attention" if damaged_registry else
                    "Krea 2 compatibility review needs an admitted model registry")
        assert expected in dialog.status.text()
        assert "Registered base and trainer readiness are unverified" in dialog.sections[0].toPlainText()
        assert not dialog.adapter_button.isVisible()
        assert dialog.grab().save(str(tmp_path / "krea-manual-review.png"))
        assert not dialog.dataset_button.isVisible()
        QTest.mouseClick(dialog.return_button, Qt.LeftButton)
        assert not dialog.isVisible()
        assert {p.relative_to(package): p.read_bytes() for p in package.rglob("*") if p.is_file()} == before
        if damaged_registry:
            assert registry_path.read_bytes() == b"{broken registry"
    finally:
        dialog.close()
        app.processEvents()
        app.setFont(previous_font)
        QFontDatabase.removeApplicationFont(font)
