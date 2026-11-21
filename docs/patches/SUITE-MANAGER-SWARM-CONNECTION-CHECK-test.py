import json
from time import sleep

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.swarm_runtime import SwarmRuntimeManager
from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
from test_swarm_runtime import ReadyAdapter, swarm_root


def test_manager_checks_only_the_saved_connection_on_explicit_action(tmp_path):
    app = QApplication.instance() or QApplication([])
    installation = swarm_root(tmp_path)
    record = tmp_path / "Manager/swarm_runtime.json"
    calls = []

    class Adapter(ReadyAdapter):
        def probe(self):
            calls.append(self.endpoint)
            return super().probe()

    class Transport:
        def __init__(self, endpoint):
            assert endpoint == "http://127.0.0.1:7803"

        def post(self, route, payload):
            if route == "GetNewSession":
                return {"session_id": "fixture-session", "server_id": "synthetic-server"}
            if route == "GetGlobalStatus":
                return {"status": dict(waiting_gens=0, loading_models=0, waiting_backends=0, live_gens=0)}
            assert route == "GetServerResourceInfo"
            return {}

    manager = SwarmRuntimeManager(record, adapter_factory=Adapter, transport_factory=Transport)
    manager.adopt(manager.inspect_existing(installation, "http://localhost:7803", probe=False))
    before = record.read_bytes()
    widget = SwarmRuntimeWidget(None, manager=manager, adoption_only=True)
    widget.show()
    try:
        assert not calls and widget.health_button.isVisible() and widget.health_button.isEnabled()
        widget.endpoint.setText("http://127.0.0.1:7804")
        widget.health_button.click()
        assert not calls and record.read_bytes() == before
        assert "Review and save" in widget.state_detail.text()

        widget.endpoint.setText("http://127.0.0.1:7803")
        widget.health_button.click()
        for _ in range(300):
            if widget._task is None:
                break
            QTest.qWait(10)
            sleep(0.01)
        assert calls == ["http://127.0.0.1:7803"] and widget._task is None
        assert "compatible backend" in widget.state_detail.text()
        assert "planning mode" in widget.state_detail.text()
        saved = json.loads(record.read_bytes())
        assert saved["endpoint"] == "http://127.0.0.1:7803"
        assert saved["server_id"] == "synthetic-server"
    finally:
        widget.close()
        app.processEvents()
