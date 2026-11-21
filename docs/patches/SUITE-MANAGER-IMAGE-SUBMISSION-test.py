from pathlib import Path
from datetime import datetime, timezone
from time import sleep
from types import SimpleNamespace

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.swarm_runtime import SwarmRuntimeManager
from qt_app import generation_workflow
from test_generation_execution import FakeAdapter, prepared
from suite_core.manager.window import create_window, unconfigured
from test_swarm_runtime import OfflineTransport, ReadyAdapter, swarm_root


def test_manager_submits_reviewed_image_through_checked_connection(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    old_font = app.font()
    font = QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
    assert font >= 0
    app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))
    data = tmp_path / "SuiteData"
    record = data / "Manager/swarm_runtime.json"
    manager = SwarmRuntimeManager(record, adapter_factory=ReadyAdapter, transport_factory=OfflineTransport)
    manager.adopt(manager.inspect_existing(swarm_root(tmp_path), "http://localhost:7803"))
    manager.refresh_health()
    assert manager.checked_adopted_connection() is not None
    session = SimpleNamespace(state="ready", admitted=SimpleNamespace(layout=SimpleNamespace(data_root=data)))
    window = create_window(unconfigured(datetime.now(timezone.utc)), normal_entry_session=session)
    window.resize(1920, 1080)
    window.show()
    window.navigation.setCurrentRow(window.page_rows["Applications"])
    calls = []

    class Adapter(FakeAdapter):
        resource_observation = None

        def __init__(self, endpoint, *, memory_evidence_provider, expected_server_id):
            super().__init__()
            assert endpoint == "http://127.0.0.1:7803"
            assert expected_server_id == "synthetic-server"
        def probe(self):
            calls.append("probe")
            return {"adapter_id": "swarmui_local", "version": "synthetic", "fingerprint": "fixture"}
        def bind_model(self, name, path, registry):
            calls.append("bind")
            return {"name": name, "resource_id": "sha256:" + "a" * 64}
        def prepare(self, plan, binding, registry, *, source_current):
            calls.append("prepare")
            return prepared()

    monkeypatch.setattr("core.generation_execution.SwarmLocalAdapter", Adapter)
    monkeypatch.setattr(generation_workflow, "choose_generation_draft",
                        lambda host, **kwargs: generation_workflow.open_generation_workspace(host, force_new=True))
    window.generate_plan_button.click()
    dialog = window._generation_dialog
    def wait(predicate):
        for _ in range(300):
            if predicate():
                return
            QTest.qWait(10)
            sleep(0.01)
        assert predicate()

    try:
        assert dialog.storage_root == data / "Manager/generation"
        assert dialog.endpoint.isReadOnly() and not dialog.submit_button.isVisible()
        state = getattr(window, "generation_state", None) or window._offline_generation_state
        assert not state().generation_runtime_allowed
        assert not calls
        dialog.tabs.setCurrentIndex(dialog._readiness_tab_index)
        dialog.positive.setPlainText("Synthetic prompt")
        assert dialog.check_button.isVisible()
        dialog.check_button.click()
        wait(lambda: dialog.adapter is not None and not dialog._pending)
        dialog.local_model_name.setText("Fixture")
        dialog.local_model_path.setText(str(tmp_path / "fixture.safetensors"))
        dialog.bind_button.click()
        wait(lambda: dialog.binding is not None and not dialog._pending)
        dialog.safety_ack.setChecked(True)
        dialog.prepare_button.click()
        wait(lambda: dialog.prepared is not None and not dialog._pending)
        assert calls == ["probe", "bind", "prepare"]
        assert dialog.submit_button.isVisible() and dialog.submit_button.isEnabled(), dialog.submit_button.toolTip()
        adapter = dialog.adapter
        assert adapter.calls == 0
        assert dialog.grab().save(str(tmp_path / "reviewed-request.png"))
        dialog.submit_button.click()
        wait(lambda: bool(dialog.receipt) and dialog.receipt.get("state") == "verified")
        assert adapter.calls == 1
        assert dialog.storage_root in Path(dialog.receipt["outputs"][0]["path"]).parents
        assert not dialog.ingest_button.isVisible()
        manager.disconnect()
        dialog.submit_button.click()
        assert "connection changed" in dialog.status.text()
        assert adapter.calls == 1
        assert dialog.adapter is None and dialog.prepared is None
        assert calls == ["probe", "bind", "prepare"]
    finally:
        dialog.deleteLater()
        window._generation_dialog = None
        window.close()
        app.processEvents()
        app.setFont(old_font)
        QFontDatabase.removeApplicationFont(font)
