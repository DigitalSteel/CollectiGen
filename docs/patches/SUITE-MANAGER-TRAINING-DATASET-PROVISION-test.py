import json
import tempfile
import shutil
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QFileDialog

from core.training_file_inventory import SoftwareInventoryService
from core.training_package import TrainingPackageService
from core.training_process import TrainingProcessError
from tools.build_manager_distribution import tree_inventory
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

installed = work / "installed"
owned = work / "owned"
owned.mkdir()
shutil.copytree(runtime, installed)
rows = tree_inventory(runtime)
local_manifest = owned / "worker-inventory.json"

def refuses():
    try:
        ReviewedDatasetVerifier.from_verified_file_rows(installed, rows, local_manifest, owned)
    except TrainingProcessError:
        assert not local_manifest.exists()
    else:
        raise AssertionError("Changed installation admitted")

extra = installed / "unexpected.txt"
extra.write_bytes(b"unexpected")
refuses()
extra.unlink()
exe = installed / "python.exe"
original = exe.read_bytes()
exe.unlink()
refuses()
exe.write_bytes(b"X" + original[1:])
refuses()
exe.write_bytes(original)
installed_before = software.capture(installed)
verifier = ReviewedDatasetVerifier.from_verified_file_rows(installed, rows, local_manifest, owned)
assert verifier.inventory.manifest_sha256 != inventory.fingerprint
assert software.load(installed, local_manifest) == installed_before
from PySide6.QtCore import QSettings
QSettings.setDefaultFormat(QSettings.IniFormat)
for scope in (QSettings.UserScope, QSettings.SystemScope):
    QSettings.setPath(QSettings.IniFormat, scope, str(work / "qsettings"))
settings = work / "settings.json"
settings.write_text("{}", encoding="utf-8")
QFileDialog.getExistingDirectory = lambda *args: str(destination)
frames = []

def inspect_entry(window, app):
    window.resize(1920, 1080)
    window.navigation.setCurrentRow(window.page_rows["Applications"])
    assert window.krea_training_review_button.isVisible()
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
receipt = frames[1][1].split("Dataset inspection receipt: ")[1].strip()
assert len(receipt) == 64
assert software.capture(destination) == before
assert software.capture(runtime) == inventory
assert software.capture(installed) == installed_before
print(json.dumps(dict(frames=frames, receipt=receipt, runtime=inventory.fingerprint,
                      package=package.package_fingerprint, installed_inventory=installed_before.fingerprint, refusals=3)))
