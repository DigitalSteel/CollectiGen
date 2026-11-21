from pathlib import Path
from PySide6.QtGui import QDesktopServices
from time import sleep
from PySide6.QtWidgets import QApplication

from suite_core.manager.krea_training_review import KreaTrainingReviewDialog
from test_krea_training_compatibility import adapter_package


def test_krea_folder_handoff_explains_direct_input_limit(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    result, _, _ = adapter_package(tmp_path)
    package = result.destination
    paths = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: paths.append(url.toLocalFile()) or True)
    dialog = KreaTrainingReviewDialog(package, None, None)
    dialog.show()

    def wait(predicate):
        for _ in range(250):
            if predicate():
                return
            app.processEvents()
            sleep(.02)
        assert predicate(), dialog.status.text()

    try:
        wait(dialog.folder_button.isVisible)
        assert "cannot use this folder directly" in dialog.folder_button.toolTip()
        dialog.folder_button.click()
        wait(lambda: "folder opened" in dialog.status.text())
        assert "cannot use this folder directly" in dialog.status.text()
        assert [Path(path) for path in paths] == [package]
        item = result.verification.manifest["package_plan"]["items"][0]
        caption = package / item["caption_path"]
        caption.write_text("externally changed", encoding="utf-8")
        dialog.folder_button.click()
        wait(lambda: "Package changed" in dialog.status.text())
        assert len(paths) == 1
        assert not dialog.folder_button.isEnabled() and not dialog.tabs.isEnabled()
        assert caption.read_text(encoding="utf-8") == "externally changed"
        dialog.return_button.click()
        assert not dialog.isVisible()
    finally:
        dialog.close()
        app.processEvents()
