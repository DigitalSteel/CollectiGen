"""Synthetic configuration backup user decisions and asynchronous lifecycle."""
from types import SimpleNamespace
import time

import pytest


@pytest.fixture
def dialog(monkeypatch, tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.swarm_configuration_backup_dialog import SwarmConfigurationBackupDialog
    app = QApplication.instance() or QApplication([])
    calls = []
    files = tuple(SimpleNamespace(role=role, path=str(tmp_path / f"{role}.fds"), size=12, sha256="a" * 64)
                  for role in ("settings", "backends"))
    preview = SimpleNamespace(files=files, total_bytes=24)
    summary = SimpleNamespace(backup_id="a" * 32, status="complete", created_at="2026-09-16T12:00:00Z",
                              total_bytes=24, files=files, message="Manifest complete; verify archived bytes before use")
    report = SimpleNamespace(status="verified", message="Archived bytes verified", files=tuple(
        SimpleNamespace(**vars(file), status="verified") for file in files))
    service = SimpleNamespace(backup_dir=tmp_path / "backups",
        preview=lambda *args, **kwargs: calls.append(("preview", args)) or preview,
        create=lambda value, **kwargs: calls.append(("create", value)) or summary,
        list_backups=lambda: [summary],
        verify=lambda *args, **kwargs: calls.append(("verify", args)) or report,
        compare=lambda *args, **kwargs: calls.append(("compare", args)) or report,
        safe_backup_path=lambda value: tmp_path / "backups" / value)
    window = SwarmConfigurationBackupDialog(None, service=service)
    def run(message, operation, completed):
        window.status.setText(message)
        try:
            completed(operation(lambda *_: None, lambda: False))
        except InterruptedError:
            window._cancelled()
        except Exception as exc:
            window._failed(str(exc))
        window._update_actions()
    window._run = run
    window.show()
    app.processEvents()
    yield window, service, calls, summary, app
    window._task = None
    window.close()
    app.processEvents()


def test_exact_review_edit_invalidation_create_and_reopen(dialog):
    window, service, calls, summary, _ = dialog
    assert not window.review_button.isEnabled()
    for role in window.fields:
        window.fields[role].setText(f"C:/Synthetic/{role}.custom")
    window.review_button.click()
    assert calls[0][0] == "preview"
    assert "SHA-256" in window.preview_details.toPlainText()
    assert "credentials" in window.preview_details.toPlainText()
    assert window.create_button.isEnabled()
    window.fields["settings"].setText("C:/Synthetic/changed")
    assert not window.create_button.isEnabled()
    window.review_button.click()
    window.create_button.click()
    assert len([call for call in calls if call[0] == "create"]) == 1
    assert window.tabs.currentIndex() == 1
    assert window._selected() == summary
    assert "saved and verified" in window.status.text()
    window.verify_button.click()
    assert "verified" in window.saved_details.toPlainText()
    window.compare_button.click()
    assert calls[-1][0] == "compare"
    window.load_backups(select_id=summary.backup_id)
    assert "Manifest complete" in window.saved_details.toPlainText()


def test_failed_preview_preserves_paths_without_enabling_create(dialog):
    window, service, _, _, _ = dialog
    def fail(*args, **kwargs):
        raise RuntimeError("Selected source changed. Review again.")
    service.preview = fail
    for edit in window.fields.values():
        edit.setText("C:/Synthetic/file")
    window.review_button.click()
    assert "changed" in window.status.text()
    assert all(edit.text() for edit in window.fields.values())
    assert not window.create_button.isEnabled()


def test_incomplete_copy_can_be_inspected_but_not_opened_or_compared(dialog):
    window, _, _, summary, _ = dialog
    summary.status = "incomplete"
    window._received_backups([summary], summary.backup_id)
    window._update_actions()
    assert window.verify_button.isEnabled()
    assert not window.open_button.isEnabled()
    assert not window.compare_button.isEnabled()


def test_open_folder_requires_fresh_successful_verification(dialog, monkeypatch):
    from PySide6.QtGui import QDesktopServices
    window, service, calls, summary, _ = dialog
    opened = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: opened.append(url.toLocalFile()) or True)
    window._received_backups([summary], summary.backup_id)
    window._update_actions()
    window.open_button.click()
    assert calls[-1][0] == "verify" and len(opened) == 1
    service.verify = lambda *a, **k: SimpleNamespace(status="invalid", message="Corrupt backup", files=())
    window.open_button.click()
    assert len(opened) == 1
    assert "Corrupt" in window.status.text()


def test_disconnected_history_remains_verifiable(dialog):
    window, _, _, summary, _ = dialog
    window.configured = False
    window._received_backups([summary], summary.backup_id)
    window._update_actions()
    assert window.verify_button.isEnabled()
    assert not window.compare_button.isEnabled()
    assert not window.review_button.isEnabled()
    window.verify_button.click()
    assert "verified" in window.status.text()


def _coverage_report(backup_id, *, verified=True):
    from core.swarm_recovery_scope import CoverageObservation, FileObservation
    return SimpleNamespace(observations=(CoverageObservation("configuration-archive", backup_id,
        "archive-integrity-verified" if verified else "unavailable",
        tuple(FileObservation(role, 12, "a" * 64) for role in ("settings", "backends")) if verified else (),
        observed_at="2026-09-18T12:00:00Z"),))


def test_coverage_is_explicit_offline_scoped_and_does_not_prepare_recovery(dialog):
    from core.swarm_recovery_scope import validate_scope, validate_selections
    window, service, calls, summary, _ = dialog
    def review(declaration, *, backup_id, progress, should_cancel):
        scope = validate_scope(declaration)
        assert validate_selections(scope, backup_id, ()) == ()
        assert scope.installation_ref == "not-checked"
        assert all(row.classification == "credential-bearing" for row in scope.components)
        calls.append(("coverage", backup_id))
        return _coverage_report(backup_id)
    service.review_recovery_scope = review
    window.configured = False
    assert not window.coverage_button.isEnabled()
    window._received_backups([summary], summary.backup_id)
    window._update_actions()
    assert not calls  # opening/selecting never reviews evidence implicitly
    window.coverage_button.click()
    assert calls == [("coverage", summary.backup_id)]
    details = window.saved_details.toPlainText()
    for phrase in ("match their saved fingerprints", "FULL INSTALLATION RECOVERY IS NOT AVAILABLE",
                   "passwords or API keys", "not been checked", "Prepare Recovery Files"):
        assert phrase in details
    assert window.recovery_preview is None and window.recovery_destination.text() == ""
    assert not window.recovery_create_button.isEnabled()
    window.history.clearSelection()
    assert not window.coverage_button.isEnabled()
    assert not window.saved_details.toPlainText()


def test_coverage_unavailable_and_retry_never_reuses_previous_success(dialog):
    window, service, _, summary, _ = dialog
    window._received_backups([summary], summary.backup_id)
    window._update_actions()
    service.review_recovery_scope = lambda *a, **k: _coverage_report(summary.backup_id)
    window.coverage_button.click()
    assert "SHA-256" in window.saved_details.toPlainText()
    service.review_recovery_scope = lambda *a, **k: _coverage_report(summary.backup_id, verified=False)
    window.coverage_button.click()
    assert "integrity is unavailable" in window.saved_details.toPlainText()
    assert "SHA-256" not in window.saved_details.toPlainText()
    def cancelled(*a, **k): raise InterruptedError()
    service.review_recovery_scope = cancelled
    window.coverage_button.click()
    assert not window.saved_details.toPlainText() and "cancelled" in window.status.text()


def test_coverage_completion_cannot_describe_a_new_selection(dialog):
    window, _, _, summary, _ = dialog
    window._received_backups([summary], summary.backup_id)
    window._update_actions()
    callbacks = []
    window._run = lambda message, operation, completed: callbacks.append(completed)
    window.coverage_button.click()
    replacement = SimpleNamespace(**{**vars(summary), "backup_id": "b" * 32})
    window._received_backups([replacement], replacement.backup_id)
    callbacks[0](_coverage_report(summary.backup_id))
    assert "selection changed" in window.status.text()
    assert "SHA-256" not in window.saved_details.toPlainText()


def test_coverage_busy_gate_and_keyboard_home(dialog):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    window, service, calls, summary, app = dialog
    window.tabs.setCurrentIndex(1)
    window._received_backups([summary], summary.backup_id)
    service.review_recovery_scope = lambda *a, **k: calls.append(("coverage", k["backup_id"])) or _coverage_report(summary.backup_id)
    window._task = object()
    window._update_actions()
    assert not window.coverage_button.isEnabled()
    window.review_coverage()
    assert not calls
    window._task = None
    window._update_actions()
    window.coverage_button.setFocus()
    app.processEvents()
    QTest.keyClick(window.coverage_button, Qt.Key_Space)
    assert calls == [("coverage", summary.backup_id)]


def test_recovery_review_requires_deliberate_creation_and_invalidates_on_scope_change(dialog, tmp_path):
    window, service, calls, summary, _ = dialog
    preview = SimpleNamespace(backup_id=summary.backup_id, destination=str(tmp_path / "recovery"),
                              files=summary.files, total_bytes=summary.total_bytes)
    report = SimpleNamespace(backup_id=summary.backup_id, destination=preview.destination,
        status="verified", message="Recovery copy verified; originals unchanged.",
        files=tuple(SimpleNamespace(**vars(file), status="verified") for file in summary.files))
    service.preview_materialization = lambda *args, **kwargs: calls.append(("recovery-review", args)) or preview
    service.materialize = lambda value, **kwargs: calls.append(("recovery-create", value)) or report
    window.configured = False
    window._received_backups([summary], summary.backup_id)
    window._update_actions()
    window.recovery_button.click()
    assert window.tabs.currentIndex() == 2 and not calls
    window.recovery_destination.setText(preview.destination)
    window.recovery_review_button.click()
    assert calls[-1][0] == "recovery-review" and len(calls) == 1
    assert window.recovery_create_button.isEnabled()
    assert "credentials" in window.recovery_details.toPlainText()
    window.recovery_destination.setText(str(tmp_path / "different"))
    assert not window.recovery_create_button.isEnabled() and window.recovery_preview is None
    assert "selection changed" in window.status.text()
    window.recovery_destination.setText(preview.destination)
    window.recovery_review_button.click()
    window.recovery_create_button.click()
    assert calls[-1][0] == "recovery-create"
    assert not window.recovery_create_button.isEnabled()
    assert "not an installed or restored" in window.recovery_details.toPlainText()
    window.recovery_review_button.click()
    window.history.clearSelection()
    assert window.recovery_preview is None and not window.recovery_create_button.isEnabled()


def test_recovery_open_requires_fresh_verification_and_failed_copy_is_not_reusable(dialog, monkeypatch, tmp_path):
    from PySide6.QtGui import QDesktopServices
    window, service, calls, summary, _ = dialog
    window._received_backups([summary], summary.backup_id)
    window.recovery_destination.setText(str(tmp_path / "recovery"))
    opened = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: opened.append(url.toLocalFile()) or True)
    report = SimpleNamespace(backup_id=summary.backup_id, destination=str(tmp_path / "recovery"),
                             status="invalid", message="Recovery copy changed", files=())
    service.verify_materialization = lambda *args, **kwargs: calls.append(("recovery-verify", args)) or report
    window.recovery_open_button.click()
    assert calls[-1][0] == "recovery-verify" and not opened
    report.status = "verified"
    window.recovery_open_button.click()
    assert len(opened) == 1
    window.recovery_preview = object()
    window._failed("Incomplete recovery folder retained; originals unchanged.")
    assert window.recovery_preview is None and not window.recovery_create_button.isEnabled()
    assert window.recovery_destination.text() == report.destination


def test_real_worker_cancellation_prevents_close_until_safe_completion(dialog):
    from qt_app.swarm_configuration_backup_dialog import SwarmConfigurationBackupDialog
    window, _, _, _, app = dialog
    window._run = SwarmConfigurationBackupDialog._run.__get__(window)
    def operation(progress, cancel):
        while not cancel():
            time.sleep(0.005)
        raise InterruptedError()
    window._run("Copying", operation, lambda result: pytest.fail("cancelled operation completed"))
    assert not window.close_button.isEnabled()
    window.reject()
    assert window.isVisible()
    window.cancel_button.click()
    deadline = time.monotonic() + 5
    while window._task is not None and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.005)
    assert window._task is None
    assert window.close_button.isEnabled()
    assert "cancelled" in window.status.text()


def test_setup_entry_allows_saved_backups_without_connection(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from core.swarm_runtime import SwarmRuntimeManager
    from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
    from qt_app.swarm_configuration_backup_dialog import SwarmConfigurationBackupDialog
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(SwarmConfigurationBackupDialog, "load_backups", lambda self: None)
    widget = SwarmRuntimeWidget(SimpleNamespace(ai_models_directory=""),
                               manager=SwarmRuntimeManager(tmp_path / "record.json"))
    widget.show()
    try:
        assert widget.configuration_backups_button.isEnabled()
        widget.configuration_backups_button.click()
        backup = widget._configuration_backups_dialog
        assert backup.tabs.currentIndex() == 1
        assert not backup.review_button.isEnabled()
        widget.review_configuration_backups()
        assert widget._configuration_backups_dialog is backup
        backup.close()
    finally:
        widget.close()
        app.processEvents()


def test_real_service_worker_create_reopen_change_compare_and_offline_verify(tmp_path, monkeypatch):
    import json
    from PySide6.QtWidgets import QApplication
    from core.swarm_runtime import SwarmRuntimeManager
    from qt_app.swarm_configuration_backup_dialog import SwarmConfigurationBackupDialog
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    record = tmp_path / "record.json"
    record.write_text(json.dumps(dict(schema_version=1, ownership="adopted", adopted_at="synthetic",
        endpoint="http://127.0.0.1:7801", server_id="synthetic", install_root=str(tmp_path / "runtime"))), encoding="utf-8")
    manager = SwarmRuntimeManager(record)
    files = [tmp_path / name for name in ("settings.custom", "backends.custom")]
    for file in files:
        file.write_bytes(b"synthetic opaque\x00\xff")
    window = SwarmConfigurationBackupDialog(manager)
    def finish():
        deadline = time.monotonic() + 8
        while window._task is not None and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.005)
        assert window._task is None, window.status.text()
    try:
        window.show()
        for role, file in zip(window.fields, files):
            window.fields[role].setText(str(file))
        window.review_button.click()
        finish()
        assert window.create_button.isEnabled(), window.status.text()
        window.create_button.click()
        finish()
        assert "saved and verified" in window.status.text()
        selected = window._selected().backup_id
        window.close()
        window = SwarmConfigurationBackupDialog(manager)
        window.show()
        window.load_backups(select_id=selected)
        finish()
        window.tabs.setCurrentIndex(1)
        files[0].write_bytes(b"synthetic edited settings")
        window.compare_button.click()
        finish()
        assert "Server settings: changed" in window.saved_details.toPlainText()
        assert "Backend settings: unchanged" in window.saved_details.toPlainText()
        record.unlink()
        window.verify_button.click()
        finish()
        assert "Server settings: verified" in window.saved_details.toPlainText()
        assert files[0].read_bytes() == b"synthetic edited settings"
        window.configured = False
        window._update_actions()
        window.coverage_button.click()
        finish()
        assert "match their saved fingerprints" in window.saved_details.toPlainText()
        assert "FULL INSTALLATION RECOVERY IS NOT AVAILABLE" in window.saved_details.toPlainText()
        assert not record.exists()
        assert files[0].read_bytes() == b"synthetic edited settings"
        window.recovery_button.click()
        destination = tmp_path / "recovered-config"
        window.recovery_destination.setText(str(destination))
        window.recovery_review_button.click()
        finish()
        assert window.recovery_create_button.isEnabled(), window.status.text()
        assert not destination.exists()
        window.recovery_create_button.click()
        finish()
        assert "verified" in window.status.text().lower(), window.status.text()
        assert (destination / "settings.fds").read_bytes() == b"synthetic opaque\x00\xff"
        assert (destination / "backends.fds").read_bytes() == b"synthetic opaque\x00\xff"
        assert files[0].read_bytes() == b"synthetic edited settings"
        assert not record.exists()
        window.close()
        window = SwarmConfigurationBackupDialog(manager, configured=False)
        window.show()
        window.load_backups(select_id=selected)
        finish()
        window.recovery_button.click()
        window.recovery_destination.setText(str(destination))
        window.recovery_verify_button.click()
        finish()
        assert "Server settings: verified" in window.recovery_details.toPlainText()
        (destination / "settings.fds").write_bytes(b"changed recovery copy")
        window.recovery_verify_button.click()
        finish()
        assert "Server settings: verified" not in window.recovery_details.toPlainText()
        assert files[0].read_bytes() == b"synthetic edited settings"
    finally:
        finish()
        window.close()
        app.processEvents()
