from types import SimpleNamespace

import pytest
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.component_acquisition import ExactOfferHold
from suite_core.manager.organizer_acquisition_ui import OrganizerAcquisitionPanel
from suite_core.manager.resource_executor import ResourceExecutorOwner


@pytest.mark.parametrize("outcome", ["changed_offer", "cancelled_download", "cancelled_staging"])
def test_confirmed_organizer_install_settles_safely(tmp_path, monkeypatch, outcome):
    app = QApplication.instance() or QApplication([])
    installed = SimpleNamespace(selected=None, pending=False, connection_pending=False, phase=None)
    release = SimpleNamespace(software_version="0.4.23-alpha.1", key_id="fixture",
                              artifact=SimpleNamespace(size_bytes=10, sha256="a"*64))
    offer = SimpleNamespace(release=release, locator=SimpleNamespace(tag="fixture"), release_notes="Fixture")
    review = SimpleNamespace(offer=offer, destination=tmp_path/"organizer")
    calls = []

    def observe():
        calls.append("observe")
        return installed

    def install(value, *, confirmed, **kwargs):
        assert confirmed and value is review
        calls.append("install")
        if outcome == "changed_offer":
            raise ExactOfferHold("fixture mismatch after confirmation")
        installed.pending = outcome == "cancelled_staging"
        raise InterruptedError("fixture cancellation")

    service = SimpleNamespace(install_available=True, launch_available=False, native_owner=None,
                              discover=lambda **kw: (offer,), observe=observe,
                              review=lambda value, *, should_cancel: review, install=install)
    owner = ResourceExecutorOwner()
    panel = OrganizerAcquisitionPanel(service, owner)
    panel.show()
    monkeypatch.setattr(panel, "confirm_installation", lambda value: value is review)

    def wait_for(predicate):
        for _ in range(400):
            if predicate():
                return
            app.processEvents()
            QTest.qWait(10)
        assert predicate()

    try:
        panel.refresh.click()
        wait_for(lambda: panel.offer is offer and panel.future is None)
        assert panel.install.isVisible()
        panel.install.click()
        expected = {
            "changed_offer": "installation is held",
            "cancelled_download": "Installation cancelled. Choose Check Again",
            "cancelled_staging": "Installation stopped. Review the recovery action",
        }
        wait_for(lambda: expected[outcome] in panel.status.text() and panel.future is None)
        if outcome == "changed_offer":
            assert "release details approved for this Manager build" in panel.status.text()
            assert "Your installation is unchanged" in panel.status.text()
            assert calls == ["observe", "install"]
            assert "fixture mismatch after confirmation" in panel.details.toPlainText()
        else:
            assert calls == ["observe", "install", "observe"]
        assert panel.recover.isVisible() == (outcome == "cancelled_staging")
        assert panel.refresh.isVisible() == (outcome != "cancelled_staging")
        assert panel.offer is None and panel.reviewed is None and not panel.install.isVisible()
        assert list(tmp_path.iterdir()) == []
    finally:
        panel.close()
        owner.begin_close()
        app.processEvents()
