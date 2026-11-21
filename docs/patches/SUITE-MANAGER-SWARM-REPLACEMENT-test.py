from time import sleep

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.generation_execution import SwarmLocalAdapter
from core.generation_transport import LocalTransport
from core.swarm_runtime import SwarmRuntimeManager
from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
from test_swarm_runtime import ReadyAdapter, swarm_root


def test_checked_manager_connection_refuses_replacement_before_capabilities(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    manager = SwarmRuntimeManager(tmp_path / "Manager/swarm_runtime.json", adapter_factory=ReadyAdapter)
    manager.adopt(manager.inspect_existing(swarm_root(tmp_path), "http://localhost:7803"))
    manager.adapter_factory = SwarmLocalAdapter
    calls = []

    def replaced(_transport, route, _payload):
        calls.append(route)
        assert route == "GetNewSession"
        return {"session_id": "fixture", "server_id": "replacement", "version": "synthetic"}

    monkeypatch.setattr(LocalTransport, "post", replaced)
    widget = SwarmRuntimeWidget(None, manager=manager, adoption_only=True)
    widget.show()
    try:
        assert not calls and widget.health_button.isVisible()
        widget.health_button.click()
        for _ in range(300):
            if widget._task is None:
                break
            QTest.qWait(10)
            sleep(0.01)
        assert widget._task is None
        assert calls == ["GetNewSession"]
        assert "identity changed" in widget.state_detail.text()
        assert "planning mode" in widget.state_detail.text()
        assert manager.checked_adopted_connection() is None
    finally:
        widget.close()
        app.processEvents()
