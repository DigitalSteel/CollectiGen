"""Synthetic complete detached-package UI and async decision boundaries."""
from pathlib import Path
from threading import Event

import pytest


@pytest.fixture
def ui(monkeypatch, tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.swarm_companion_package_dialog import SwarmCompanionPackageDialog
    from tools.swarm_companion_package_visual import synthetic_service, wait_idle
    app = QApplication.instance() or QApplication([])
    service, manager, archive = synthetic_service(tmp_path / "fixture")
    window = SwarmCompanionPackageDialog(manager, service=service, configured=True,
                                        protected_roots=(str(tmp_path / "library"),))
    window.show()
    app.processEvents()
    yield window, service, manager, archive, app, tmp_path
    if window._task is not None:
        window.cancel_operation()
        wait_idle(app, window)
    window.close()
    app.processEvents()


def idle(ui):
    from tools.swarm_companion_package_visual import wait_idle
    wait_idle(ui[4], ui[0])


def test_explicit_preview_create_and_restart_recovery_flow(ui, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    from qt_app.swarm_companion_package_dialog import SwarmCompanionPackageDialog
    from core.swarm_companion_installation import SwarmCompanionInstallation
    window, _service, manager, archive, app, tmp = ui
    target = tmp / "package"
    window.destination.setText(str(target))
    assert not target.exists() and not window.create_button.isEnabled()
    window.preview_button.click(); idle(ui)
    assert window.create_button.isEnabled() and not target.exists()
    assert "Reviewed packaging material only" in window.preview_details.toPlainText()
    window.destination.setText(str(tmp / "changed"))
    assert not window.create_button.isEnabled()
    window.destination.setText(str(target))
    window.preview_button.click(); idle(ui)
    window.create_button.click(); idle(ui)
    assert target.is_dir()
    assert str(target) in window.existing_details.toPlainText()
    assert "receipt saved" in window.existing_details.toPlainText()
    manager.record_path.unlink()
    reopened = SwarmCompanionPackageDialog(manager, configured=False,
        service=SwarmCompanionInstallation.for_manager(manager))
    reopened.show(); app.processEvents()
    try:
        assert not reopened.preview_button.isEnabled() and reopened.reopen_button.isEnabled()
        monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: str(target))
        reopened.reopen_button.click()
        assert not reopened.existing_details.toPlainText()
        reopened.verify_button.click()
        from tools.swarm_companion_package_visual import wait_idle
        wait_idle(app, reopened)
        assert "match their recorded hashes" in reopened.status.text()
        reopened.recovery_button.click(); wait_idle(app, reopened)
        assert "Unchanged owned payload files: 4" in reopened.existing_details.toPlainText()
        assert not archive.list_backups()
    finally:
        reopened.close(); app.processEvents()


def test_missing_candidate_retry_and_reopen_remain_available(ui):
    window, service, _manager, _archive, _app, tmp = ui
    service.available = False
    window.destination.setText(str(tmp / "package"))
    window.preview_button.click(); idle(ui)
    assert "unavailable" in window.status.text()
    assert window.reopen_button.isEnabled() and not window.create_button.isEnabled()
    service.available = True
    window.preview_button.click(); idle(ui)
    assert window.create_button.isEnabled()


@pytest.mark.parametrize("action", ["preview", "verify", "recovery"])
def test_library_overlap_rejected_before_service_or_stat(ui, monkeypatch, action):
    window, service, _manager, _archive, _app, tmp = ui
    calls = []
    monkeypatch.setattr("core.model_workspace._assert_unredirected", lambda p: calls.append("stat"))
    for name in ("preview_qualified", "verify", "preview_recovery"):
        monkeypatch.setattr(service, name, lambda *a, **k: calls.append("service"))
    target = str(tmp / "library" / "Local Only" / "package")
    if action == "preview":
        window.destination.setText(target)
        window.preview_button.click()
    else:
        window.existing_path.setText(target)
        (window.verify_button if action == "verify" else window.recovery_button).click()
    idle(ui)
    assert calls == []
    assert "separate from image libraries" in window.status.text()


def test_changed_unknown_and_unanchored_package_reports_preserve_files(ui):
    from core.swarm_companion_installation import FILES, SwarmCompanionInstallation
    window, _service, _manager, _archive, _app, tmp = ui
    target = tmp / "package"
    window.destination.setText(str(target))
    window.preview_button.click(); idle(ui)
    window.create_button.click(); idle(ui)
    (target / FILES[0]).write_bytes(b"changed")
    (target / "unknown.txt").write_bytes(b"retain")
    before = {p.name: p.read_bytes() for p in target.iterdir()}
    window.verify_button.click(); idle(ui)
    assert "needs review" in window.status.text()
    window.recovery_button.click(); idle(ui)
    text = window.existing_details.toPlainText()
    assert "Retain — changed" in text and "Retain — unknown" in text
    window.service = SwarmCompanionInstallation()
    window.recovery_button.click(); idle(ui)
    assert "ownership unavailable" in window.existing_details.toPlainText()
    assert {p.name: p.read_bytes() for p in target.iterdir()} == before


def test_async_cancel_safe_close_and_retry(ui):
    window, service, _manager, _archive, app, tmp = ui
    entered = Event()
    original = service.preview_qualified

    def blocked(*args, should_cancel, **kwargs):
        entered.set()
        while not should_cancel():
            Event().wait(.01)
        raise InterruptedError("cancelled")

    service.preview_qualified = blocked
    window.destination.setText(str(tmp / "package"))
    window.preview_button.click()
    assert entered.wait(2)
    assert not window.close_button.isEnabled() and window.cancel_button.isEnabled()
    window.close(); app.processEvents()
    assert window.isVisible()
    window.reject(); app.processEvents()
    assert window.isVisible()
    window.accept(); window.done(1); app.processEvents()
    assert window.isVisible()
    window.cancel_button.click(); idle(ui)
    assert "cancelled" in window.status.text() and window.close_button.isEnabled()
    assert not window.create_button.isEnabled()
    service.preview_qualified = original
    window.preview_button.click(); idle(ui)
    assert window.create_button.isEnabled()


def test_failed_create_keeps_attempted_folder_for_recovery(ui):
    window, service, _manager, _archive, _app, tmp = ui
    target = tmp / "package"
    window.destination.setText(str(target))
    window.preview_button.click(); idle(ui)

    def partial(preview, **kwargs):
        Path(preview.destination).mkdir()
        (Path(preview.destination) / "partial.tmp").write_bytes(b"keep")
        raise RuntimeError("Synthetic copy failure.")

    service.materialize = partial
    window.create_button.click(); idle(ui)
    assert window.tabs.currentIndex() == 1
    assert window.existing_path.text() == str(target)
    assert "partial package" in window.status.text()
    assert not window.create_button.isEnabled()
    window.verify_button.click(); idle(ui)
    assert "incomplete" in window.status.text()
    assert (target / "partial.tmp").read_bytes() == b"keep"


def test_scheduling_failure_returns_to_idle(ui):
    from types import SimpleNamespace
    window, _service, _manager, _archive, _app, tmp = ui

    def fail(_):
        raise RuntimeError("synthetic pool failure")

    window.pool = SimpleNamespace(start=fail)
    window.destination.setText(str(tmp / "package"))
    window.preview_button.click()
    assert window._task is None and window.close_button.isEnabled()
    assert not window.progress.isVisible()
    assert "could not be started" in window.status.text()
    assert not window.create_button.isEnabled()


def test_programmatic_destination_change_drops_inflight_preview(ui):
    window, service, _manager, _archive, _app, tmp = ui
    preview = service.preview_qualified(tmp / "original")
    window.destination.setText(str(tmp / "changed"))
    window._show_preview(preview)
    window._update_actions()
    assert window.preview is None and not window.create_button.isEnabled()
    assert "changed during review" in window.status.text()
