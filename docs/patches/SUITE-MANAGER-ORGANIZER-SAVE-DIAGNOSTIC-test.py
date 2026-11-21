"""Verify details and connection-only retry after an Organizer save failure."""
from tools.qt_test_support import QtTestScope
from tests.test_organizer_installation import OrganizerFixture, no_external_actions
from suite_core.tests.test_encyclopedia_acquisition_ui import click, wait, queue_confirmation
from suite_core.manager.organizer_acquisition_ui import OrganizerAcquisitionPanel
from suite_core.manager.resource_executor import ResourceExecutorOwner


def test_organizer_retry_save_retains_diagnostic_until_success(tmp_path, monkeypatch):
    fixture = OrganizerFixture(tmp_path, monkeypatch)
    fixture.add()
    owner = ResourceExecutorOwner()
    save = fixture.store.save
    diagnostic = "Synthetic connection save denied"

    def deny(*args, **kwargs):
        raise OSError(diagnostic)

    with QtTestScope() as scope:
        panel = OrganizerAcquisitionPanel(fixture.service, owner)
        scope.show(panel)
        try:
            monkeypatch.setattr(fixture.store, "save", deny)
            click(panel.refresh)
            wait(panel)
            queue_confirmation()
            click(panel.install)
            wait(panel)
            assert "Retry Save" in panel.status.text(), panel.details.toPlainText()
            assert diagnostic not in panel.status.text()
            assert diagnostic in panel.details.toPlainText()
            calls = list(fixture.calls)
            monkeypatch.setattr(fixture.store, "save", save)
            click(panel.retry_save)
            wait(panel)
            assert fixture.store.selected(fixture.store.observe()) is not None
            assert fixture.calls == calls
            assert diagnostic not in panel.details.toPlainText()
            assert "Restart Manager" in panel.details.toPlainText()
        finally:
            panel.timer.stop()
            panel.close()
            owner.begin_close()
