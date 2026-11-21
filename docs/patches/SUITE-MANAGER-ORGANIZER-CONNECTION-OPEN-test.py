from dataclasses import replace
from pathlib import Path

from PySide6.QtGui import QFont, QFontDatabase
from suite_core.manager.organizer_acquisition_ui import OrganizerAcquisitionPanel
from suite_core.manager.resource_executor import ResourceExecutorOwner
from tests.test_organizer_installation import OrganizerFixture
from tools.qt_test_support import QtTestScope


def test_pending_organizer_connection_never_offers_open(tmp_path, monkeypatch):
    fixture = OrganizerFixture(tmp_path, monkeypatch)
    fixture.add()
    installed = fixture.install().installed
    monkeypatch.setattr(type(fixture.service), "launch_available", property(lambda self: True))
    queued = []
    executor = ResourceExecutorOwner()
    with QtTestScope() as scope:
        previous_font = scope.app.font()
        font = QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
        assert font >= 0
        scope.app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))
        panel = OrganizerAcquisitionPanel(fixture.service, executor)
        scope.show(panel, size=(1100, 780))
        monkeypatch.setattr(panel, "_start", lambda operation, work: queued.append(operation))
        try:
            panel.installed = replace(installed, connection_pending=True)
            panel.publication_pending = False
            panel.render()
            assert 'finish saving its connection' in panel.version_summary.text()
            assert not panel.open_action.isVisible() and not panel.open_action.isEnabled()
            panel.open_organizer()
            assert queued == []
            assert panel.grab().save(str(Path(tmp_path) / "connection-pending.png"))
            panel.installed = installed
            panel.render()
            assert panel.open_action.isVisible() and panel.open_action.isEnabled()
            panel.open_action.click()
            assert queued == ["Opening Organizer"]
        finally:
            panel.timer.stop()
            panel.close()
            executor.begin_close()
            scope.app.setFont(previous_font)
            QFontDatabase.removeApplicationFont(font)
