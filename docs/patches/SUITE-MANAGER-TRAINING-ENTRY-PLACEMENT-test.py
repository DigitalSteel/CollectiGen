import json
import tempfile
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QFileDialog

from core.training_file_inventory import SoftwareInventoryService
from core.training_package import TrainingPackageService
from core.training_process import ProcessInventory
from core.training_dataset_binding import ReviewedDatasetVerifier
from suite_core.manager.__main__ import main

runtime = Path("worker-python-startup-7n_gzqwa/python").resolve()
manifest = runtime.parent / "worker-inventory.json"
software = SoftwareInventoryService()
inventory = software.load(runtime, manifest)
assert inventory.fingerprint == "407300932307aa5b273decc6c0af7329d25b5b0fc46e7b4a4602b90974da7d14"
assert software.capture(runtime) == inventory
destination = Path("training-admission-khd8ery6/package").resolve()
package = TrainingPackageService().verify(destination)
assert package.valid, package.issues
before = software.capture(destination)
work = Path(tempfile.mkdtemp(prefix="training-dataset-ui-", dir=".")).resolve()

verifier = ReviewedDatasetVerifier(
    ProcessInventory(str(runtime), str(manifest), inventory.fingerprint, len(inventory.files),
                     inventory.byte_count), "python.exe", work)
from PySide6.QtCore import QSettings
QSettings.setDefaultFormat(QSettings.IniFormat)
for scope in (QSettings.UserScope, QSettings.SystemScope):
    QSettings.setPath(QSettings.IniFormat, scope, str(work / "qsettings"))
settings = work / "settings.json"
settings.write_text("{}", encoding="utf-8")
QFileDialog.getExistingDirectory = lambda *args: str(destination)
frames = []

def inspect_entry(window, app):
    font = QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
    assert font >= 0
    app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))
    window.resize(1920, 1080)
    window.navigation.setCurrentRow(window.page_rows["Applications"])
    assert window.krea_training_review_button.isVisible()
    action = window.krea_training_review_button
    assert action.mapTo(window, action.rect().topLeft()).y() < window.categories_toggle.mapTo(window, window.categories_toggle.rect().topLeft()).y()
    assert window.grab().save("training-entry-placement.png")
    timer = QTimer(window)
    timer.setInterval(25)
    timeout = QTimer(window)
    timeout.setSingleShot(True)
    timeout.timeout.connect(lambda: window._krea_review_dialog and window._krea_review_dialog.reject())

    def inspect():
        dialog = window._krea_review_dialog
        if dialog is None or not dialog.tabs.isEnabled():
            return
        if not frames:
            frames.append((dialog.status.text(), dialog.dataset_button.isVisible()))
            dialog.dataset_button.click()
        elif "Dataset inspection" in dialog.status.text() or "usable receipt" in dialog.status.text():
            frames.append((dialog.status.text(), dialog.sections[0].toPlainText()))
            assert dialog.grab().save("training-summary-readiness.png")
            timer.stop()
            dialog.return_button.click()

    def review():
        try:
            window.krea_training_review_button.click()
        finally:
            timeout.stop()
            timer.stop()
            window.close()
            app.quit()

    timer.timeout.connect(inspect)
    timer.start()
    timeout.start(45000)
    QTimer.singleShot(0, review)

assert main([], settings_path=settings, diagnostics_root=work / "diagnostics",
            entry_probe=inspect_entry, dataset_verifier=verifier) == 0
assert len(frames) == 2, frames
assert frames[0][1] is True
assert "Dataset inspection passed" in frames[1][0] and "Trainer readiness is unverified" in frames[1][0]
assert "Training images inspected: 2" in frames[1][1]
assert "Evaluation images inspected: 1" in frames[1][1]
assert "Planned training exposures per epoch: 6" in frames[1][1]
receipt = frames[1][1].split("Dataset inspection receipt: ")[1].strip()
assert len(receipt) == 64
assert software.capture(destination) == before
assert software.capture(runtime) == inventory
print(json.dumps(dict(frames=frames, receipt=receipt, runtime=inventory.fingerprint,
                      package=package.package_fingerprint)))
