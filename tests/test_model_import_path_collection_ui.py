from types import SimpleNamespace

import pytest

from core.swarm_model_paths import SwarmModelPaths
from tests.test_swarm_model_paths import FakeManager, FakeTransport
from tests.test_model_workspace_ui import wait


@pytest.fixture
def collection(monkeypatch, tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.swarm_model_paths_dialog import SwarmModelPathsDialog
    app = QApplication.instance() or QApplication([])
    transport = FakeTransport(); manager = FakeManager(tmp_path, transport)
    service = SwarmModelPaths(manager)
    dialog = SwarmModelPathsDialog(manager, service=service, collect_for_import=True)
    dialog.show(); app.processEvents()
    yield SimpleNamespace(app=app, dialog=dialog, transport=transport, service=service)
    wait(app, lambda: dialog._task is None)
    dialog.reject(); app.processEvents()


def read_and_review(collection):
    dialog = collection.dialog
    dialog.load_current(); wait(collection.app, lambda: dialog._task is None)
    dialog.fields["sdmodelfolder"].setText("chosen-checkpoints")
    dialog.review_changes(); wait(collection.app, lambda: dialog._task is None)
    assert dialog.apply_button.isEnabled(), dialog.status.text()


def test_collect_exact_path_choice_without_changing_server(collection):
    dialog = collection.dialog
    assert not collection.transport.calls
    read_and_review(collection)
    assert dialog.restore_button.isHidden() and not dialog.restore_button.isEnabled()
    assert "Import Plan" in dialog.apply_button.text()
    dialog.apply_button.click(); collection.app.processEvents()
    choice = dialog.selected_import_choice
    assert choice["mode"] == "single" and choice["values"]["sdmodelfolder"] == "chosen-checkpoints"
    assert choice["inventory"]["values"]["sdmodelfolder"] == "old-sdmodelfolder"
    assert not any(method == "ChangeServerSettings" for method, _ in collection.transport.calls)
    assert collection.service.recovery() is None


def test_changed_field_invalidates_collected_preview(collection):
    read_and_review(collection)
    collection.dialog.fields["sdmodelfolder"].setText("different")
    assert not collection.dialog.apply_button.isEnabled()
    collection.dialog.apply_changes()
    assert collection.dialog.selected_import_choice is None
    assert not any(method == "ChangeServerSettings" for method, _ in collection.transport.calls)


def test_cancel_path_collection_keeps_server_unchanged(collection):
    read_and_review(collection)
    collection.dialog.reject(); collection.app.processEvents()
    assert collection.dialog.selected_import_choice is None
    assert collection.service.recovery() is None


def test_parent_close_waits_for_active_read_and_continues_once(collection, monkeypatch):
    import threading
    entered, release = threading.Event(), threading.Event()
    original = collection.service.read
    def read():
        entered.set()
        if not release.wait(5): raise RuntimeError("synthetic read timed out")
        return original()
    monkeypatch.setattr(collection.service, "read", read)
    called = []
    collection.dialog.load_current()
    wait(collection.app, entered.is_set)
    try:
        assert not collection.dialog.request_parent_close(lambda: called.append(True))
        assert collection.dialog.has_active_background_work() and collection.dialog.isVisible()
        assert called == []
    finally:
        release.set()
    wait(collection.app, lambda: collection.dialog._task is None and not collection.dialog.isVisible())
    assert called == [True]
