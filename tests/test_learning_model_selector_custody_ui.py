"""Selector write-outcome custody with memory data; no service jobs execute."""
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def selector(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QLabel, QLineEdit, QCheckBox, QPushButton
    import qt_app.model_selector_dialog as module
    from qt_app.modal_feedback import FeedbackEnabledDialog
    real_task = module.CoordinatedCallTask
    class Signal:
        def __init__(self): self.callbacks = []
        def connect(self, callback): self.callbacks.append(callback)
        def emit(self, *args):
            for callback in self.callbacks: callback(*args)
    class Task:
        def __init__(self, manager, name, callable_, **kwargs):
            self.callable = callable_
            self.manager = manager
            self.job_id = "memory"
            self.signals = SimpleNamespace(**{k: Signal() for k in ("complete", "failed", "cancelled")})
        def start(self): pass
    class Selector(module.ModelSelectorDialog):
        def __init__(self):
            FeedbackEnabledDialog.__init__(self)
            self.status = QLabel(self)
            self.stop_work_button = QPushButton("Stop Work", self)
            self.search = QLineEdit(self)
            self.display_name = QLineEdit("New name", self)
            self.favorite = QCheckBox(self); self.favorite.setChecked(True)
            self._task = None
            self._closing = False
            self._reload_pending = False
            self._preference_drafts = {}
            self._revision = "old revision"
            self.collect_for_import = False
            self.task_focused = False
            self.errors = []
            self.loads = []
            self.cancels = []
            self.jobs = SimpleNamespace(cancel=self.cancels.append, get=lambda job_id: None)
            self.browser = SimpleNamespace(close_artwork=lambda: None)
            self.selected_resource_id = self.selected_role = self.selected_family = self.selected_path = ""
            self.selected_component_model_id = ""
        def _load(self): self.loads.append(True)
        def _update_actions(self): pass
        def _failed(self, message): self.errors.append(message)
        def _confirm_preference_close(self): return True
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(module, "CoordinatedCallTask", Task)
    d = Selector(); d.show(); app.processEvents()
    yield SimpleNamespace(dialog=d, module=module, real_task=real_task, app=app)
    d._task = None; d.reject(); d.deleteLater(); app.processEvents()


def write(kind):
    from core.model_selection import VerifiedModelSelection
    if kind == "preferences":
        draft = ("New name", True, "Saved name", False)
        return (kind, ("id", draft, "New name", True, "old revision")), "saved revision"
    if kind == "managed_pack":
        return (kind, ("pack-id", "component", "synthetic/pack", "old revision")), "pack-id"
    return (kind, ("id", "checkpoint", "SDXL", "old revision")), VerifiedModelSelection("id", "checkpoint", "SDXL", "synthetic/model", "component")


@pytest.mark.parametrize("kind", ["preferences", "managed_pack", "use"])
@pytest.mark.parametrize("terminal", ["complete", "cancelled", "failed"])
@pytest.mark.parametrize("closing", [False, True])
def test_three_returned_write_outcomes_survive_terminal_delivery_once(selector, kind, terminal, closing):
    from PySide6.QtWidgets import QDialog
    d = selector.dialog
    operation, value = write(kind)
    if kind == "preferences": d._preference_drafts["id"] = operation[1][1]
    followups = []
    d._run("Memory write", lambda job: value, followups.append, operation=operation)
    task = d._task
    assert task.callable(object()) is value
    if closing: d.reject()
    if terminal == "complete": task.signals.complete.emit(value)
    elif terminal == "failed": task.signals.failed.emit("late coordinator failure")
    else: task.signals.cancelled.emit()
    outcomes = d._selector_operation_outcomes
    assert len(outcomes) == 1 and outcomes[0] == {"kind": kind, "context": operation[1],
        "result": value, "acknowledged": True, "error": ""}
    assert outcomes[0]["result"] is value
    assert followups == ([value] if not closing and terminal == "complete" else [])
    if closing: assert not d.isVisible() and d.result() == QDialog.Rejected
    if kind == "preferences": assert "id" not in d._preference_drafts
    assert not any((d.selected_resource_id, d.selected_role, d.selected_family, d.selected_path, d.selected_component_model_id))
    task.signals.complete.emit(value); task.signals.cancelled.emit()
    d._task = object(); current = d._task
    task.signals.failed.emit("stale")
    assert d._task is current and d._selector_operation_outcomes is outcomes


@pytest.mark.parametrize("closing", [False, True])
def test_new_preference_draft_is_not_retired_by_old_success_or_foreground_refresh(selector, closing):
    d = selector.dialog
    operation, result = write("preferences")
    d._preference_drafts["id"] = operation[1][1]
    row = SimpleNamespace(resource_id="id", role="checkpoint", family="SDXL")
    d._run("Memory preference", lambda job: result, lambda value: d._preferences_saved(row), operation=operation)
    task = d._task; task.callable(object())
    newer = ("Later edit", False, "New name", True)
    d._preference_drafts["id"] = newer
    if closing: d.reject()
    task.signals.complete.emit(result)
    assert d._preference_drafts["id"] == newer
    assert d._selector_operation_outcomes[0]["acknowledged"]
    assert d.loads == ([] if closing else [True])


@pytest.mark.parametrize("invoke", [False, True])
def test_no_return_does_not_manufacture_an_operation_acknowledgement(selector, invoke):
    d = selector.dialog
    operation, _ = write("preferences")
    def failed(job): raise ValueError("synthetic write failed before returning")
    d._run("Memory failure", failed, lambda value: pytest.fail("successful callback"), operation=operation)
    task = d._task
    if invoke:
        with pytest.raises(ValueError): task.callable(object())
    d.reject(); task.signals.cancelled.emit()
    assert not getattr(d, "_selector_operation_outcomes", ())


def test_unavailable_selection_is_control_data_not_a_recorded_use(selector):
    d = selector.dialog
    operation, _ = write("use")
    value = selector.module._UnavailableChoice("id", "checkpoint", "SDXL", "missing memory location")
    callback = []
    d._run("Memory unavailable", lambda job: value, callback.append, operation=operation)
    task = d._task; task.callable(object()); task.signals.complete.emit(value)
    record = d._selector_operation_outcomes[0]
    assert record["result"] is value and not record["acknowledged"] and record["error"] == ""
    assert callback == [value] and d.errors == []


@pytest.mark.parametrize("kind,value", [("preferences", None), ("managed_pack", "wrong identity"), ("use", ("id", "checkpoint", "SDXL"))])
@pytest.mark.parametrize("closing", [False, True])
def test_projection_failure_retains_raw_return_and_holds_ui_followup(selector, kind, value, closing):
    d = selector.dialog
    operation, _ = write(kind)
    d._reload_pending = True
    d._run("Memory projection", lambda job: value, lambda value: pytest.fail("unqualified followup"), operation=operation)
    task = d._task; task.callable(object())
    if closing: d.reject()
    task.signals.complete.emit(value)
    record = d._selector_operation_outcomes[0]
    assert record["result"] is value and not record["acknowledged"]
    assert "Reload before retrying" in record["error"] and d.loads == []
    assert bool(d.errors) is (not closing)


def test_non_mutating_call_keeps_its_original_completion_policy(selector):
    d = selector.dialog; values = []
    d._run("Memory read", lambda job: "metadata", values.append)
    task = d._task; task.callable(object()); task.signals.complete.emit("metadata")
    assert not hasattr(task, "_selector_return") and not getattr(d, "_selector_operation_outcomes", ())
    assert values == ["metadata"]


def test_real_coordinator_cancelled_signal_keeps_a_returned_usage_record(selector, monkeypatch):
    d = selector.dialog
    monkeypatch.setattr(selector.module, "CoordinatedCallTask", selector.real_task)
    monkeypatch.setattr(selector.real_task, "start", lambda task: None)
    operation, result = write("use")
    d._run("Memory usage", lambda job: result, lambda value: pytest.fail("UI replay"), operation=operation)
    task = d._task; task.callable(object()); d.reject()
    task._finished(SimpleNamespace(id="original-memory-job",state="cancelled")); selector.app.processEvents()
    assert d._selector_operation_outcomes[0]["acknowledged"] and not d.selected_resource_id


@pytest.mark.parametrize("route", ["preferences", "managed_pack", "use", "import"])
def test_only_named_write_routes_opt_in_without_executing_their_service_callable(selector, route):
    d = selector.dialog; calls = []
    row = SimpleNamespace(resource_id="id", role="checkpoint", family="SDXL", display_name="Saved name", favorite=False, default_name="Saved name")
    d._active_preference_id = "id"
    d._active_preference_baseline = ("Saved name", False, "Saved name")
    d._current_row = lambda: row
    d._run = lambda *args, **kwargs: calls.append((args, kwargs))
    def forbidden(*args, **kwargs): pytest.fail("a service callable executed")
    d.service = SimpleNamespace(save_preferences=forbidden, verify_and_record=forbidden, protected_roots=())
    d.registry = SimpleNamespace(register_managed_pack=forbidden)
    d.component_source = SimpleNamespace(target=forbidden)
    d._pack_preview = (SimpleNamespace(resource_id="pack-id", identity={"model_id": "component"}, path=Path("synthetic/pack")), "old revision")
    if route == "preferences":
        d._preference_drafts["id"] = ("New name", True, "Saved name", False)
        d._save_preferences()
    elif route == "managed_pack": d._register_managed_pack()
    elif route == "use": d._use()
    else:
        d.collect_for_import = True
        d._collect_file_choice = lambda: calls.append(((), {}))
        d._use()
    assert len(calls) == 1
    operation = calls[0][1].get("operation")
    assert (operation[0] if operation else None) == (route if route != "import" else None)


def test_acknowledging_one_preference_draft_preserves_other_resources(selector):
    d = selector.dialog
    operation, result = write("preferences")
    other = ("Another draft", False, "Another saved name", True)
    d._preference_drafts = {"id": operation[1][1], "other": other}
    d._run("Memory preference", lambda job: result, lambda value: None, operation=operation)
    task = d._task; task.callable(object()); task.signals.complete.emit(result)
    assert d._preference_drafts == {"other": other}


def test_typed_usage_return_with_wrong_declaration_is_retained_without_ack(selector):
    from core.model_selection import VerifiedModelSelection
    d = selector.dialog
    operation, _ = write("use")
    result = VerifiedModelSelection("id", "vae", "SDXL", "synthetic/model")
    d._run("Memory mismatch", lambda job: result, lambda value: pytest.fail("wrong declaration accepted"), operation=operation)
    task = d._task; task.callable(object()); task.signals.complete.emit(result)
    record = d._selector_operation_outcomes[0]
    assert record["result"] is result and not record["acknowledged"] and record["error"]


def test_late_first_task_cannot_replace_a_later_acknowledgement(selector):
    d = selector.dialog
    operation, first = write("managed_pack")
    d._run("First memory write", lambda job: first, lambda value: None, operation=operation)
    old = d._task; old.callable(object()); old.signals.complete.emit(first)
    operation, second = write("use")
    d._run("Second memory write", lambda job: second, lambda value: None, operation=operation)
    current = d._task; current.callable(object()); current.signals.complete.emit(second)
    records = d._selector_operation_outcomes
    old.signals.complete.emit("unrelated stale value")
    assert d._selector_operation_outcomes is records
    assert [row["result"] for row in records] == [first, second]
