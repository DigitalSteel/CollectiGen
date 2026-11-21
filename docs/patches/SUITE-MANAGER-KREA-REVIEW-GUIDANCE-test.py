from datetime import datetime, timezone
from time import monotonic

from PySide6.QtCore import QTimer
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication, QFileDialog, QLabel

from core.krea_training_compatibility import KreaTrainingCompatibilityService
from suite_core.manager.window import create_window, unconfigured
from test_krea_training_compatibility import adapter_package


def test_manager_applications_explains_krea_review_without_registry(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    previous_font = app.font()
    font = QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
    assert font >= 0
    app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))
    result, _, _ = adapter_package(tmp_path)
    package = result.destination
    before = {p: p.read_bytes() for p in package.rglob("*") if p.is_file()}
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: str(package))

    def deny_report(*args, **kwargs):
        raise AssertionError("An unadmitted registry must not be consulted")

    monkeypatch.setattr(KreaTrainingCompatibilityService, "report", deny_report)
    window = create_window(unconfigured(datetime.now(timezone.utc)))
    window.resize(1920, 1080)
    window.show()
    window.navigation.setCurrentRow(window.page_rows["Applications"])
    errors, reviewed = [], []
    timer = QTimer(window)
    deadline = monotonic() + 12

    def inspect_dialog():
        dialog = window._krea_review_dialog
        if dialog is None:
            return
        try:
            assert monotonic() < deadline, dialog.status.text()
            if not dialog.tabs.isEnabled():
                return
            labels = " ".join(label.text() for label in dialog.findChildren(QLabel) if label.isVisible())
            assert "SDXL LoRA, Krea 2 LoRA, or collection-bound package" in labels
            assert "registered-base check needs an admitted model registry" in labels
            assert "Training cannot start here" in labels
            assert dialog.tabs.tabText(3) == "Captions"
            assert dialog.grab().save(str(tmp_path / "krea-review-guidance.png"))
            reviewed.append(True)
        except Exception as exc:
            errors.append(exc)
        timer.stop()
        dialog.return_button.click()

    timer.timeout.connect(inspect_dialog)
    timer.start(50)
    try:
        assert window.krea_training_review_button.isVisible()
        window.krea_training_review_button.click()
        if errors:
            raise errors[0]
        assert reviewed and window._krea_review_dialog is None
        assert {p: p.read_bytes() for p in package.rglob("*") if p.is_file()} == before
        assert window.close()
    finally:
        timer.stop()
        window.close()
        app.setFont(previous_font)
        QFontDatabase.removeApplicationFont(font)
