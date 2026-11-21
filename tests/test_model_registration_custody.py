"""Task-local, memory-only registration outcomes; no registry/model operations."""
from types import SimpleNamespace
from pathlib import Path

import pytest


@pytest.fixture
def custody(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.model_resource_dialog import ModelResourceDialog
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    import qt_app.model_resource_dialog as module
    import qt_app.job_progress as progress
    real_task = module.CoordinatedCallTask

    class Signal:
        def __init__(self): self.callbacks = []
        def connect(self, callback): self.callbacks.append(callback)
        def emit(self, *args):
            for callback in self.callbacks: callback(*args)

    class Task:
        def __init__(self, manager, name, function, **options):
            self.function = function
            self.job_id = "memory-job"
            self.signals = SimpleNamespace(**{k: Signal() for k in ("complete", "failed", "cancelled")})
        def start(self): pass
        def cancel(self): pass

    class Dialog(ModelResourceDialog):
        _acknowledge_registration = ModelWorkspaceDialog._acknowledge_registration
        _model_return_context = ModelWorkspaceDialog._model_return_context
        def _load(self): pass
        def _update_actions(self): pass
        def _failed(self, error): self.errors.append(error)

    monkeypatch.setattr(module, "CoordinatedCallTask", Task)
    monkeypatch.setattr(progress, "bind_job_progress", lambda *a, **k: SimpleNamespace(finish=lambda task: None))
    app = QApplication.instance() or QApplication([])
    cancelled = []
    dialog = Dialog(object(), SimpleNamespace(cancel=cancelled.append), "SDXL")
    dialog.registration_applied = False
    dialog._known_folder_context = {}
    dialog.errors = []
    dialog.selected_for_selector_id = ""
    dialog.selected_import_choice = None
    dialog.selected_companion_choice = None
    app.processEvents()
    yield SimpleNamespace(dialog=dialog, app=app, cancelled=cancelled, real_task=real_task)
    dialog._task = None
    dialog.reject()
    dialog.deleteLater()
    app.processEvents()


@pytest.mark.parametrize("kind", ["single", "folder"])
@pytest.mark.parametrize("terminal", ["complete", "cancelled", "failed"])
def test_completed_registration_survives_close_without_choice_or_ui_replay(custody, kind, terminal):
    from PySide6.QtWidgets import QDialog
    from core.model_workspace import IndexRegistration
    d = custody.dialog
    identity = "sha256:" + "a" * 64
    value = identity if kind == "single" else IndexRegistration(2, "b" * 64)
    ids = (identity,)  # Two selected files may have the same content identity.
    acknowledgements, followups = [], []
    def acknowledge(result):
        acknowledgements.append(result)
        d._acknowledge_registration(result, ids, expected_count=None if kind == "single" else 2)
    d.show()
    d._run("Memory registration", lambda job: value, followups.append, acknowledge=acknowledge)
    task = d._task
    assert task.function(object()) is value
    d.reject()
    assert custody.cancelled == ["memory-job"] and d._task is task
    if terminal == "complete": task.signals.complete.emit(value)
    elif terminal == "failed": task.signals.failed.emit("late coordinator failure")
    else: task.signals.cancelled.emit()
    assert d.result() == QDialog.Rejected and not d.isVisible()
    assert d.registration_applied and d._known_folder_context == {"registered": True}
    assert d._acknowledged_registration_ids == ids
    assert d._registration_outcome == {"result": value, "error": ""}
    assert acknowledgements == [value] and followups == [] and d.errors == []
    assert not d.selected_resource_id and not d.selected_for_selector_id
    assert d.selected_import_choice is None and d.selected_companion_choice is None
    # Duplicate and stale terminal deliveries cannot acknowledge again.
    task.signals.complete.emit(value)
    task.signals.cancelled.emit()
    d._task = object()
    current = d._task
    task.signals.failed.emit("stale")
    assert d._task is current and acknowledgements == [value]


@pytest.mark.parametrize("mode", ["never_invoked", "raises", "recovery"])
def test_no_success_is_invented_without_a_successful_return(custody, mode):
    from core.model_resource_registry import ResourceRecoveryRequired
    d = custody.dialog
    acks = []
    def operation(job):
        if mode == "recovery": raise ResourceRecoveryRequired("memory recovery hold")
        raise RuntimeError("memory operation failed")
    d._run("Memory failure", operation, lambda result: None, acknowledge=acks.append)
    task = d._task
    if mode == "raises":
        with pytest.raises(RuntimeError): task.function(object())
    elif mode == "recovery": task.function(object())
    d.reject()
    task.signals.cancelled.emit()
    assert acks == [] and not d.registration_applied
    assert not hasattr(d, "_registration_outcome")


def test_foreground_acknowledgement_precedes_existing_callback(custody):
    d = custody.dialog
    order = []
    result = object()
    d._run("Memory", lambda job: result, lambda value: order.append(("callback", value)),
        acknowledge=lambda value: order.append(("ack", value)))
    task = d._task
    task.function(object())
    task.signals.complete.emit(result)
    assert order == [("ack", result), ("callback", result)] and d._task is None


@pytest.mark.parametrize("closing", [False, True])
def test_projection_failure_preserves_raw_outcome_and_does_not_retry(custody, closing):
    d = custody.dialog
    calls = []
    result = object()
    def acknowledge(value):
        calls.append(value)
        d._acknowledge_registration(value, ("expected",))
    d._run("Memory", lambda job: result, lambda value: pytest.fail("UI followup after failed acknowledgement"), acknowledge=acknowledge)
    task = d._task
    task.function(object())
    if closing: d.reject()
    task.signals.complete.emit(result)
    task.signals.complete.emit(result)
    assert calls == [result] and not d.registration_applied
    assert d._registration_outcome["result"] is result
    assert "Reload before retrying" in d._registration_outcome["error"]
    assert bool(d.errors) is (not closing)


def test_unrelated_worker_retains_default_completion_policy(custody):
    d = custody.dialog
    callbacks = []
    d._run("Memory read", lambda job: "read", callbacks.append)
    task = d._task
    assert not hasattr(task, "_registration_return")
    task.function(object())
    task.signals.complete.emit("read")
    assert callbacks == ["read"] and not d.registration_applied


@pytest.mark.parametrize("route", ["register", "resolve", "import"])
def test_single_file_opt_in_is_not_transferred_to_resolve_or_import(custody, route):
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    d = custody.dialog
    calls = []
    # Invoke only the route builder; never execute its submitted callable.
    d._run = lambda *a, **k: calls.append((a, k))
    d._inspection = None if route == "resolve" else SimpleNamespace(path=Path("synthetic/model"), resource_id="captured-id")
    d.collect_for_import = route == "import"
    d.role = SimpleNamespace(currentText=lambda: "checkpoint")
    d._records = {}
    d.workspace = object()
    d.family.setText("SDXL")
    ModelWorkspaceDialog._use(d)
    assert len(calls) == 1
    hook = calls[0][1].get("acknowledge")
    assert (hook is not None) is (route == "register")
    if hook:
        hook("captured-id")
        assert d.registration_applied and d._acknowledged_registration_ids == ("captured-id",)


@pytest.mark.parametrize("collect", [False, True])
def test_reviewed_folder_opt_in_is_not_transferred_to_import_capture(custody, monkeypatch, collect):
    from PySide6.QtWidgets import QDialog
    from core.model_workspace import IndexRegistration
    import qt_app.model_workspace_dialog as module
    d = custody.dialog
    path = Path("synthetic/model")
    selected = SimpleNamespace(path=path, resource_id="folder-id")
    d._index_preview = SimpleNamespace(root=path.parent, inspections=(selected,), held=())
    d._review_requires_check = False
    d._folder_checked = {path}
    d._folder_assignments = {path: object()}
    d._file_entries = lambda: ()
    d.folder_files = SimpleNamespace(topLevelItemCount=lambda: 0)
    d.collect_for_import = collect
    d._initial_import_review = None
    d._current_scan_review = lambda: "memory review"
    calls = []
    d._run = lambda *a, **k: calls.append((a, k))
    d.workspace = object()
    monkeypatch.setattr(module, "SelectedModelFilesDialog", lambda *a, **k: SimpleNamespace(exec=lambda: QDialog.Accepted))
    module.ModelWorkspaceDialog._apply_index(d)
    assert len(calls) == 1
    hook = calls[0][1].get("acknowledge")
    assert (hook is not None) is (not collect)
    if hook:
        receipt = IndexRegistration(1, "t" * 64)
        hook(receipt)
        assert d.registration_applied and d._acknowledged_registration_ids == ("folder-id",)


def test_real_coordinator_cancelled_signal_uses_retained_memory_return(custody, monkeypatch):
    import qt_app.model_resource_dialog as module
    d = custody.dialog
    monkeypatch.setattr(module, "CoordinatedCallTask", custody.real_task)
    # The real signal mapping runs, but no job or registry callable is submitted.
    monkeypatch.setattr(custody.real_task, "start", lambda task: None)
    d._run("Memory", lambda job: "identity", lambda value: pytest.fail("UI replay"),
        acknowledge=lambda value: d._acknowledge_registration(value, ("identity",)))
    task = d._task
    task.callable(object())
    d.reject()
    task._finished(SimpleNamespace(state="cancelled"))
    custody.app.processEvents()
    assert d._task is None and d.registration_applied
    assert d._registration_outcome["result"] == "identity"


@pytest.mark.parametrize("result,identities,count", [
    ("wrong", ("expected",), None),
    ("expected", (), None),
    ("expected", ("expected", "other"), None),
    (None, ("expected",), None),
    (SimpleNamespace(count=1, registry_token="synthetic"), ("expected",), 1),
])
def test_invalid_projection_does_not_acknowledge(custody, result, identities, count):
    d = custody.dialog
    with pytest.raises(ValueError):
        d._acknowledge_registration(result, identities, expected_count=count)
    assert not d.registration_applied and d._known_folder_context == {}


@pytest.mark.parametrize("find_existing", [False, True])
def test_rejected_registration_refreshes_parent_without_adopting_a_choice(custody, monkeypatch, find_existing):
    from PySide6.QtWidgets import QDialog
    from qt_app.model_selector_dialog import ModelSelectorDialog
    import qt_app.model_workspace_dialog as module
    calls = []
    parent = SimpleNamespace(_task=None, allow_manage=True, registry=object(), jobs=object(),
        service=SimpleNamespace(protected_roots=()), settings={},
        role_filter=SimpleNamespace(currentData=lambda: "checkpoint"),
        _reload_selected_resource_id="previous choice", _reload_from_models=False,
        _clear_filters=lambda: calls.append("refresh filters"), _load=lambda: calls.append("reload"))
    child = SimpleNamespace(exec=lambda: QDialog.Rejected, registration_applied=True,
        selected_for_selector_id="must not be adopted")
    monkeypatch.setattr(module, "ModelWorkspaceDialog", lambda *a, **k: child)
    ModelSelectorDialog._manage_models(parent, find_existing=find_existing)
    assert calls == (["refresh filters"] if find_existing else ["reload"])
    assert parent._reload_selected_resource_id == "previous choice" and not parent._reload_from_models
