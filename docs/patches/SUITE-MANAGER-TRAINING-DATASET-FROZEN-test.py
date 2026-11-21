import json
import zipfile
from hashlib import sha256
import tempfile
import shutil
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QFileDialog

from core.training_file_inventory import SoftwareInventoryService
from core.training_package import TrainingPackageService
from core.training_process import TrainingProcessError
from suite_core.discovery.manager_runtime_detached_admission import admit_detached, produce_detached_inventory
from test_training_dataset_proof import PREFIX, PROFILE, VERSION, inert_pair, raw, resign_artifact
from suite_core.manager.__main__ import main
from suite_core.manager.entry_binding import launch_manager, validate_normal_launch
from suite_core.manager import __main__ as manager_main
from suite_core.manager.bootstrap_entry import NormalEntrySession
from unittest.mock import patch
from suite_core.manager.frozen_entry import run as frozen_run
from suite_core.manager.bootstrap_entry import EntryHold
from suite_core.discovery.manager_runtime_detached_admission import PAYLOAD_ENTRY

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

suite = work / "suite"
code = suite / "Apps/Manager/current"
data = suite / "Data"
owned = data / "Manager" / "TrainingReview"
installed = code / "training-worker" / "python"
owned.mkdir(parents=True)
shutil.copytree(runtime, installed)
package_archive, kwargs = inert_pair(work)
old_plan = admit_detached(package_archive, **kwargs)
assert old_plan.provision_training_worker(kwargs["detached_inventory_bytes"], code_root=code, data_root=data) is None
assert not list(owned.iterdir())
with zipfile.ZipFile(package_archive, "a", zipfile.ZIP_DEFLATED) as archive:
    for relative, _, _ in inventory.files:
        archive.write(installed / relative, PREFIX + "training-worker/python/" + relative)
proof = produce_detached_inventory(package_archive, inventory_profile=PROFILE,
                                   expected_version=VERSION, expected_channel="beta")
release = json.loads(kwargs["manifest_bytes"])
release["artifacts"][0]["portable_manifest_sha256"] = sha256(proof).hexdigest()
kwargs.update(detached_inventory_bytes=proof, expected_inventory_sha256=sha256(proof).hexdigest(),
              manifest_bytes=raw(release))
resign_artifact(package_archive, kwargs)
plan = admit_detached(package_archive, **kwargs)
assert not plan.production_install_authorized
try:
    plan.provision_training_worker(proof + b" ", code_root=code, data_root=data)
except ValueError:
    assert not list(owned.iterdir())
else:
    raise AssertionError("Modified proof admitted")

exe = installed / "python.exe"
original = exe.read_bytes()
exe.write_bytes(b"X" + original[1:])
try:
    plan.provision_training_worker(proof, code_root=code, data_root=data)
except TrainingProcessError:
    assert not list(owned.rglob("worker-inventory.json"))
else:
    raise AssertionError("Changed installed worker admitted")
exe.write_bytes(original)
installed_before = software.capture(installed)
executable = code / PAYLOAD_ENTRY
settings = data / "settings.json"
settings.write_text("{}", encoding="utf-8")
argv = ("--suite-mode", "portable", "--suite-code-parent", str(suite),
        "--suite-data-parent", str(data), "--manager-settings-path", str(settings))
admitted = validate_normal_launch(argv, executable=executable)
session = object.__new__(NormalEntrySession)
session.admitted = admitted
session.state = "offered"
captured = []

def capture_main(arguments, **options):
    captured.append((arguments, options))
    return 17

def launch(**options):
    return launch_manager(normal_entry_session=session, argv=argv, executable=executable, **options)

executable.write_bytes(b"different Manager")
with patch.object(manager_main, "main", capture_main):
    try:
        launch(signed_training_worker=(plan, proof))
    except EntryHold as error:
        assert "training_worker_manager_identity_changed" in str(error)
    else:
        raise AssertionError("Mismatched Manager executable accepted")
    assert not captured
    assert launch() == 17
    assert "dataset_verifier" not in captured.pop()[1]
    with zipfile.ZipFile(package_archive) as archive:
        executable.write_bytes(archive.read(PREFIX + PAYLOAD_ENTRY))
    events = []

    class SDK:
        def set_auto_apply_on_startup(self, value):
            assert value is False
            return self

        def run(self):
            events.append("sdk")

    class Channel:
        def close(self):
            events.append("close")

    def provider(*, session, admitted):
        assert session is outer_session and admitted == outer_session.admitted
        assert session.state == "offered"
        events.append("proof")
        return plan, proof

    def target(**options):
        events.append("entry")
        result = launch_manager(**options)
        session.state = "local_accepted"
        return result

    outer_session = session
    def accept(*args, **kwargs):
        events.append("admit")
        return session

    with patch.object(NormalEntrySession, "accept", side_effect=accept):
        assert frozen_run(argv, executable=executable, channel_factory=Channel,
                          expected_launcher_sha256="a" * 64, sdk_factory=SDK,
                          manager_launch=target, training_proof_provider=provider) == 17
    assert events == ["admit", "sdk", "proof", "entry", "close"]

    arguments, options = captured.pop()
    assert arguments == [] and options["normal_entry_session"] is session
    verifier = options["dataset_verifier"]
    assert verifier.inventory.manifest_sha256 == installed_before.fingerprint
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
                      package=package.package_fingerprint, installed_inventory=installed_before.fingerprint, refusals=3, frozen_events=events, worker_file_count=len(inventory.files), proof=sha256(proof).hexdigest())))
