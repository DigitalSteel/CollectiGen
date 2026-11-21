from datetime import datetime, timezone
import json
from time import sleep
from types import SimpleNamespace

from PySide6.QtCore import QTimer
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton

from core.generation_transport import LocalTransport
from suite_core.manager.window import create_window, unconfigured
from test_swarm_runtime import swarm_root


def test_manager_reviews_and_saves_only_its_own_swarm_record(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    original_font = app.font()
    font = QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
    assert font >= 0
    app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))
    installation = swarm_root(tmp_path)
    before = {path: path.read_bytes() for path in installation.rglob("*") if path.is_file()}
    data = tmp_path / "SuiteData"
    record = data / "Manager/swarm_runtime.json"
    session = SimpleNamespace(state="ready", admitted=SimpleNamespace(
        layout=SimpleNamespace(data_root=data),
    ))
    window = create_window(unconfigured(datetime.now(timezone.utc)), normal_entry_session=session)
    window.resize(1920, 1080)
    window.show()
    window.navigation.setCurrentRow(window.page_rows["Applications"])
    button, = [item for item in window.findChildren(QPushButton)
               if item.text().startswith("Review Generator Connection")]
    errors = []
    decisions = iter((QMessageBox.Cancel, QMessageBox.Yes))

    def deny(*args, **kwargs):
        raise AssertionError("The adoption screen must not contact a generator")

    monkeypatch.setattr(LocalTransport, "post", deny)
    monkeypatch.setattr(QMessageBox, "exec", lambda box: next(decisions))

    def wait(predicate):
        for _ in range(300):
            if predicate():
                return
            QTest.qWait(10)
            sleep(0.01)
        assert predicate()

    def review_and_save():
        dialog = window._generation_setup_dialog
        panel = dialog.review
        try:
            assert not window.close()
            assert window.isVisible()
            assert panel.use_existing_button.isVisible()
            assert not panel.install_button.isVisible() and not panel.task_nav.isVisible()
            panel.install_root.setText(str(installation))
            panel.endpoint.setText("http://localhost:7803")
            panel.use_existing_button.click()
            wait(lambda: panel._task is None)
            assert not record.exists()
            panel.use_existing_button.click()
            wait(lambda: record.is_file() and panel._task is None)
            assert "Saved for Manager" in panel.state_label.text()
            assert "has not been checked" in panel.state_detail.text()
            assert dialog.grab().save(str(tmp_path / "manager-generator-adoption.png"))
        except Exception as error:
            errors.append(error)
        finally:
            dialog.reject()

    try:
        QTimer.singleShot(0, review_and_save)
        button.click()
        assert not errors, errors
        payload = json.loads(record.read_bytes())
        assert payload["endpoint"] == "http://127.0.0.1:7803" and payload["ownership"] == "adopted"
        assert not payload["control_plane_online"]
        state = getattr(window, "generation_state", None) or window._offline_generation_state
        assert not state().generation_runtime_allowed
        assert {path: path.read_bytes() for path in installation.rglob("*") if path.is_file()} == before
        assert window.close()
    finally:
        window.close()
        app.processEvents()
        app.setFont(original_font)
        QFontDatabase.removeApplicationFont(font)
