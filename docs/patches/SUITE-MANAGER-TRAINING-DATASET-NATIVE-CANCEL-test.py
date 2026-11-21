import json
import tempfile
from threading import Event
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QFileDialog

from core.training_file_inventory import SoftwareInventoryService
from core.training_package import TrainingPackageService
from core.training_process import ProcessInventory, TrainingProcessService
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
entered, cancelled, allow_drain = Event(), Event(), Event()
original_execute = TrainingProcessService.execute
calls = []
outcomes = []
live_at_cancel = []

class FirstPoll:
    def __init__(self, delegate):
        self.delegate = delegate

    def __getattr__(self, name):
        return getattr(self.delegate, name)

    def poll(self, plan, owner, control):
        from time import monotonic, sleep

        assert owner.poll() is None
        entered.set()
        deadline = monotonic() + 20
        while not control() and monotonic() < deadline:
            sleep(0.01)
        assert control()
        live_at_cancel.append(owner.poll() is None)
        cancelled.set()
        assert allow_drain.wait(10)


def observed_execute(self, *args, running_observer, **kwargs):
    calls.append(True)
    if len(calls) == 1:
        running_observer = FirstPoll(running_observer)
    result = original_execute(self, *args, running_observer=running_observer, **kwargs)
    outcomes.append(dict(status=result.status, tree_stopped=result.tree_stopped,
                         exit_code=result.exit_code, journal_tip=result.journal_tip))
    return result

TrainingProcessService.execute = observed_execute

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
            frames.append(("ready", dialog.dataset_button.isVisible()))
            dialog.dataset_button.click()
        elif len(frames) == 1 and entered.is_set():
            frames.append(("running", dialog.status.text()))
            dialog.return_button.click()
        elif len(frames) == 2 and cancelled.is_set():
            frames.append(("draining", dialog.status.text(), dialog.isVisible(),
                           dialog.return_button.isEnabled()))
            allow_drain.set()
        elif len(frames) == 3 and len(calls) == 1:
            dialog.dataset_button.click()
        elif len(frames) == 3 and "Dataset inspection" in dialog.status.text():
            frames.append(("retried", dialog.status.text(), dialog.sections[0].toPlainText()))
            timer.stop()
            dialog.return_button.click()

    def review():
        try:
            window.krea_training_review_button.click()
            assert window._krea_review_dialog is None
            assert len(frames) == 3, frames
            window.krea_training_review_button.click()
        finally:
            allow_drain.set()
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
assert len(frames) == 4, frames
assert frames[0] == ("ready", True)
assert "isolated worker" in frames[1][1]
assert "Waiting for the review worker" in frames[2][1] and frames[2][2:] == (True, False)
assert "Dataset inspection passed" in frames[3][1] and "Trainer readiness is unverified" in frames[3][1]
assert len(calls) == 2
assert live_at_cancel == [True]
assert [item["status"] for item in outcomes] == ["cancelled", "exited_unverified"]
assert all(item["tree_stopped"] and item["journal_tip"] for item in outcomes)
receipt = frames[3][2].split("Dataset inspection receipt: ")[1].strip()
assert len(receipt) == 64
assert software.capture(destination) == before
assert software.capture(runtime) == inventory
print(json.dumps(dict(frames=frames, receipt=receipt, runtime=inventory.fingerprint,
                      package=package.package_fingerprint, process_outcomes=outcomes, live_at_cancel=live_at_cancel)))
