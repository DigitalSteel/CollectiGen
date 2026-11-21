from types import SimpleNamespace

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.component_acquisition import ExactOfferHold
from suite_core.manager.organizer_acquisition_ui import OrganizerAcquisitionPanel
from suite_core.manager.resource_executor import ResourceExecutorOwner


def test_organizer_changed_offer_is_held_without_install(tmp_path):
    app = QApplication.instance() or QApplication([])
    failures = [ExactOfferHold("fixture mismatch"), OSError("fixture network error")]
    def discover(**kwargs):
        raise failures.pop(0)
    service = SimpleNamespace(install_available=True, launch_available=False,
                              native_owner=None, discover=discover)
    owner = ResourceExecutorOwner()
    panel = OrganizerAcquisitionPanel(service, owner)
    panel.resize(1000, 740)
    panel.show()

    def refresh():
        assert panel.refresh.isVisible() and panel.refresh.isEnabled()
        QTest.mouseClick(panel.refresh, Qt.LeftButton)
        for _ in range(300):
            if panel.future is None:
                return
            QTest.qWait(10)
        assert panel.future is None
    try:
        refresh()
        assert "installation is held" in panel.status.text()
        assert "release details approved for this Manager build" in panel.status.text()
        assert "fixture mismatch" in panel.details.toPlainText()
        assert panel.offer is None and panel.reviewed is None
        assert not panel.install.isVisible()
        refresh()
        assert "Choose Check Again to retry" in panel.status.text()
        assert not panel.install.isVisible()
        assert list(tmp_path.iterdir()) == []
    finally:
        panel.close()
        owner.begin_close()
        app.processEvents()
