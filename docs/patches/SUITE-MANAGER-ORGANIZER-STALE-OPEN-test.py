"""The Open action needs a current observation, even with cached launch authority."""
from tools.qt_test_support import QtTestScope
from tests.test_organizer_installation import OrganizerFixture, no_external_actions
from suite_core.tests.test_encyclopedia_acquisition_ui import click, wait, queue_confirmation
from suite_core.manager.organizer_acquisition_ui import OrganizerAcquisitionPanel
from suite_core.manager.resource_executor import ResourceExecutorOwner


def test_organizer_open_requires_fresh_status(tmp_path, monkeypatch):
    fixture = OrganizerFixture(tmp_path, monkeypatch)
    fixture.add()
    owner = ResourceExecutorOwner()
    with QtTestScope() as scope:
        panel = OrganizerAcquisitionPanel(fixture.service, owner)
        scope.show(panel)
        try:
            click(panel.refresh)
            wait(panel)
            queue_confirmation()
            click(panel.install)
            wait(panel)
            assert fixture.store.selected(fixture.store.observe()) is not None
            monkeypatch.setattr(type(fixture.service), "launch_available", property(lambda _: True))
            panel.render()
            assert panel.open_action.isEnabled()
            fixture.service.native_health = lambda _: True
            click(panel.health_accept)
            wait(panel)
            assert panel.installed.phase == "healthy"
            assert not panel.health_accept.isVisible()
            panel.technical.setChecked(True)
            reconcile = fixture.service.reconcile_launch

            def fail():
                raise OSError("Synthetic status read failure")

            monkeypatch.setattr(fixture.service, "reconcile_launch", fail)
            click(panel.health_accept)
            wait(panel)
            assert panel.open_action.isVisible() and not panel.open_action.isEnabled()
            assert "Check app status again" in panel.open_action.toolTip()
            assert "Last observed" in panel.version_summary.text()
            panel.technical.setChecked(False)
            assert panel.health_accept.isVisible()

            monkeypatch.setattr(fixture.service, "reconcile_launch", reconcile)
            click(panel.health_accept)
            wait(panel)
            assert panel.open_action.isEnabled()
        finally:
            panel.timer.stop()
            panel.close()
            owner.begin_close()
