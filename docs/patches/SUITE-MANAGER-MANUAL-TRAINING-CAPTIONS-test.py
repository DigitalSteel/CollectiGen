"""Read-only caption review for a verified manual Training handoff."""
from pathlib import Path
from time import monotonic, sleep

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from suite_core.manager.krea_training_review import KreaTrainingReviewDialog
from test_krea_training_compatibility import adapter_package


def test_verified_sdxl_captions_visible_without_worker_or_registry(tmp_path):
    app = QApplication.instance() or QApplication([])
    result, _, _ = adapter_package(tmp_path, update_config={"target_model_family": "SDXL"})
    package = result.destination
    before = {p.relative_to(package): p.read_bytes() for p in package.rglob("*") if p.is_file()}
    item = result.verification.manifest["package_plan"]["items"][0]
    dialog = KreaTrainingReviewDialog(package, None, None)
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
        assert "Trainer readiness is unverified" in dialog.status.text()
        assert not dialog.dataset_button.isVisible()
        QTest.mouseClick(dialog.return_button, Qt.LeftButton)
        assert not dialog.isVisible()
        assert {p.relative_to(package): p.read_bytes() for p in package.rglob("*") if p.is_file()} == before
    finally:
        dialog.close()
        app.processEvents()


def test_manual_caption_preview_bounds_rows_and_text():
    items = [{"role": "training", "image_path": f"image-{i}.png",
              "caption_path": f"caption-{i}.txt"} for i in range(101)]
    artifacts = [{"path": item["caption_path"], "package_caption": "x" * 4096 + "tail"}
                 for item in items]
    text = KreaTrainingReviewDialog._manual_captions(
        {"package_plan": {"items": items}, "artifacts": artifacts})
    assert "image-99.png" in text and "image-100.png" not in text
    assert "Showing 100 of 101 captions" in text
    assert "Caption preview shortened" in text and "tail" not in text
