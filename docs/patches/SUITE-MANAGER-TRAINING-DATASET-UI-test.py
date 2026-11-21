import json
import tempfile
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QFileDialog

from core.background_jobs import BackgroundJobManager
from core.training_adapter_preview import SdxlLoraRecipe
from core.training_dataset_binding import ContainedDatasetPreparationService
from core.training_dataset_preparation import assess_manifest, digest
from core.training_file_inventory import SoftwareInventoryService
from core.training_package import TrainingPackageService
from core.training_process import ProcessInventory
from suite_core.manager.window import create_window, unconfigured

runtime = Path("worker-python-startup-7n_gzqwa/python").resolve()
manifest = runtime.parent / "worker-inventory.json"
software = SoftwareInventoryService()
inventory = software.load(runtime, manifest)
assert inventory.fingerprint == "407300932307aa5b273decc6c0af7329d25b5b0fc46e7b4a4602b90974da7d14"
assert software.capture(runtime) == inventory
owner = ContainedDatasetPreparationService.from_reviewed_worker_inventory(
    ProcessInventory(str(runtime), str(manifest), inventory.fingerprint, len(inventory.files),
                     inventory.byte_count), "python.exe")
destination = Path("training-admission-khd8ery6/package").resolve()
package = TrainingPackageService().verify(destination)
assert package.valid, package.issues
before = software.capture(destination)
work = Path(tempfile.mkdtemp(prefix="training-dataset-ui-", dir=".")).resolve()
jobs = BackgroundJobManager()
results = []

def verify(package, *, should_cancel):
    assert Path(package.destination) == destination
    selection = dict(root=str(destination), package_fingerprint=package.package_fingerprint,
                     manifest_sha256=digest(package.manifest), recipe=asdict(SdxlLoraRecipe()))
    result = owner.check(selection, assess_manifest(package.manifest), work, jobs, should_cancel=should_cancel)
    results.append(result)
    return result

app = QApplication([])
window = create_window(unconfigured(datetime.now(timezone.utc)), dataset_verifier=verify)
window.resize(1920, 1080)
window.show()
window.navigation.setCurrentRow(window.page_rows["Applications"])
QFileDialog.getExistingDirectory = lambda *args: str(destination)
assert window.krea_training_review_button.isVisible()
frames = []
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
        frames.append((dialog.status.text(), bool(results), dialog.dataset_button.isVisible()))
        dialog.dataset_button.click()
    elif "Dataset inspection" in dialog.status.text() or "usable receipt" in dialog.status.text():
        frames.append((dialog.status.text(), dialog.sections[0].toPlainText()))
        timer.stop()
        dialog.return_button.click()

timer.timeout.connect(inspect)
timer.start()
timeout.start(45000)
try:
    window.krea_training_review_button.click()
    assert len(frames) == 2, frames
    assert frames[0][1:] == (False, True), frames[0]
    assert len(results) == 1 and results[0]["status"] == "admitted", results
    receipt = results[0]["preflight_receipt_sha256"]
    assert receipt in frames[1][1] and "Trainer readiness is unverified" in frames[1][0]
    assert not results[0]["execution_ready"]
    assert window._krea_review_dialog is None
    assert software.capture(destination) == before
    assert software.capture(runtime) == inventory
    print(json.dumps(dict(frames=frames, receipt=receipt, runtime=inventory.fingerprint,
                          package=package.package_fingerprint, execution_ready=False)))
finally:
    timeout.stop()
    timer.stop()
    window.close()
    jobs.shutdown(wait=True)
