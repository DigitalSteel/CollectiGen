from types import SimpleNamespace

import pytest


@pytest.fixture
def dialog(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.swarm_model_paths_dialog import SwarmModelPathsDialog, ROLE_LABELS
    app = QApplication.instance() or QApplication([])
    calls = []
    values = {field: f"Original/{label}" for field, label in ROLE_LABELS.items()}
    inventory = SimpleNamespace(model_root="Models;D:/Shared Models", values=values)
    recovery = [None]

    def preview(new_values, *, expected):
        assert expected is inventory
        calls.append("preview")
        return SimpleNamespace(before=values.copy(), after=new_values.copy(),
                               changes=tuple(k for k in values if values[k] != new_values[k]))

    def apply(change):
        calls.append(("apply", change))
        recovery[0] = SimpleNamespace(status="applied", kind="apply")
        return recovery[0]

    service = SimpleNamespace(
        read=lambda: inventory, recovery=lambda: recovery[0], preview=preview, apply=apply,
        preview_restore=lambda: SimpleNamespace(before={"sdmodelfolder": "Changed"},
            after={"sdmodelfolder": "Original/Checkpoints"}, changes=("sdmodelfolder",)),
        restore=lambda change: calls.append(("restore", change)),
        reconcile=lambda: recovery[0],
    )
    window = SwarmModelPathsDialog(None, service=service)

    def run(message, operation, completed, **options):
        window.status.setText(message)
        try:
            completed(operation())
        except Exception as exc:
            window._failed(str(exc))
        window._update_actions()

    window._run = run
    window.show()
    app.processEvents()
    yield window, service, calls, recovery, app
    window._task = None
    window.close()
    app.processEvents()


def test_review_cancel_and_exact_apply_have_separate_authority(dialog):
    window, _, calls, _, app = dialog
    assert not window.apply_button.isEnabled()
    window.load_current()
    assert not calls
    window.fields["sdmodelfolder"].setText("Original/Checkpoints;D:/Shared Models/XL")
    window.review_button.click()
    assert calls == ["preview"]
    assert "Before: Original/Checkpoints" in window.details.toPlainText()
    assert "After:  Original/Checkpoints;D:/Shared Models/XL" in window.details.toPlainText()
    assert window.apply_button.isEnabled()
    # A further edit must invalidate the exact preview, including programmatic changes.
    window.fields["sdmodelfolder"].setText("Different")
    assert not window.apply_button.isEnabled()
    window.review_button.click()
    changes = []
    window.configuration_changed.connect(lambda: changes.append(True))
    window.apply_button.click()
    assert [call[0] for call in calls if isinstance(call, tuple)] == ["apply"]
    assert changes == [True]
    assert not window.apply_button.isEnabled()
    assert "verified" in window.status.text()
    assert window.restore_button.isEnabled()
    window.close_button.click()
    app.processEvents()
    assert not window.isVisible()


def test_collectigen_folder_suggestions_preserve_entries_and_require_review(dialog,tmp_path):
    window,_,calls,_,_=dialog
    snapshot={"workspace":{"family_destinations":{"Images:SDXL":str(tmp_path/"Models"/"SDXL")}}}
    window.model_registry=SimpleNamespace(snapshot=lambda:(snapshot,"current"))
    window.load_current();window.propose_button.click()
    assert not calls and not window.apply_button.isEnabled()
    assert window.fields["sdlorafolder"].text().startswith("Original/LoRAs;")
    assert window.fields["sdlorafolder"].text().endswith(str(tmp_path/"Models"/"SDXL"/"LoRAs"))
    assert "existing entries retained" in window.status.text()
    window.review_button.click()
    assert calls==["preview"] and window.apply_button.isEnabled()
    window.apply_button.click()
    assert len([call for call in calls if isinstance(call,tuple)])==1
    assert not (tmp_path/"Models").exists()


def _tiered_handoff(dialog, tmp_path, monkeypatch):
    from contextlib import contextmanager
    from core.model_storage_policy import root_generation
    from PySide6.QtCore import Qt
    import core.model_engine_locations as projection_module
    window, service, calls, recovery, app = dialog
    fast = str(tmp_path / "Fast")
    generation = root_generation(fast)
    state = {"workspace": {"storage_policy": {"schema_version": 1, "mode": "tiered",
             "fast_root": fast, "cache_limit_bytes": 2**30}},
        "model_cache": {"schema_version": 1,
            "root_generations": {generation: {"schema_version": 1, "root": fast}},
            "entries": {"entry": {"root_generation": generation, "path": str(tmp_path / "Fast" / "model.safetensors")}},
            "operations": {"prepared": {"kind": "prepare", "phase": "complete", "root_generation": generation,
                "entry_ids": ["entry"], "qualification": "unknown"}},
            "leases": {"manual": {"entry_ids": ["entry"], "state": "active"}}}}
    window.model_registry = SimpleNamespace(snapshot=lambda: (state, "unchanged"))
    after = {key: str(tmp_path / "Fast" / key) for key in window.fields}
    projection = SimpleNamespace(values=after, held=(), before_model_root="Original root",
        after_model_root=fast, review_text="Remove previous archive folders. Companion requirements: Unknown.")
    def project(snapshot, inventory, selected, *, registry_token):
        assert selected == ("prepared",) and registry_token == "unchanged"
        return projection
    monkeypatch.setattr(projection_module, "project_swarm_hot_folders", project)
    qualification = SimpleNamespace(projection=projection)
    guard_state = {"active": False, "fail": False}
    @contextmanager
    def guard(value, **callbacks):
        assert value is qualification
        if guard_state["fail"]:
            raise ValueError("A prepared Fast copy changed")
        calls.append("guard_enter")
        guard_state["active"] = True
        try:
            yield
        finally:
            guard_state["active"] = False
            calls.append("guard_exit")
    def qualify(value, **callbacks):
        assert value is projection
        calls.append("qualify")
        return qualification
    window.hot_service = window._injected_hot_service = SimpleNamespace(qualify=qualify, guard=guard)
    def preview(values, *, model_root, expected):
        assert guard_state["active"] and values == after and model_root == fast
        calls.append("managed_preview")
        return SimpleNamespace(before=expected.values, after=values,
            changes=tuple(values), model_root=expected.model_root, after_model_root=fast, root_changed=True)
    service.preview_managed_paths = preview
    previous_apply = service.apply
    def apply(change):
        assert guard_state["active"]
        return previous_apply(change)
    service.apply = apply
    window.load_current()
    assert window.prepared.topLevelItemCount() == 1
    assert not window.fields["sdmodelfolder"].isEnabled()
    assert not window.review_button.isEnabled()
    window.prepared.topLevelItem(0).setCheckState(0, Qt.Checked)
    return state, guard_state, projection


def test_hot_folder_review_and_apply_each_hold_exact_qualification(dialog, tmp_path, monkeypatch):
    window, _, calls, _, _ = dialog
    _tiered_handoff(dialog, tmp_path, monkeypatch)
    window.propose_button.click()
    assert calls == ["qualify"] and not window.apply_button.isEnabled()
    assert "Companion requirements: Unknown" in window.details.toPlainText()
    window.review_button.click()
    assert calls == ["qualify", "guard_enter", "managed_preview", "guard_exit"]
    assert "Model root" in window.details.toPlainText()
    window.apply_button.click()
    assert calls[-3] == "guard_enter" and calls[-1] == "guard_exit"
    assert calls[-2][0] == "apply"


def test_hot_folder_changed_copy_or_protected_boundary_prevents_apply(dialog, tmp_path, monkeypatch):
    window, _, calls, _, _ = dialog
    _, guard, _ = _tiered_handoff(dialog, tmp_path, monkeypatch)
    window.propose_button.click()
    window.review_button.click()
    guard["fail"] = True
    window.apply_button.click()
    assert "Fast copy changed" in window.status.text()
    assert not any(isinstance(call, tuple) and call[0] == "apply" for call in calls)
    guard["fail"] = False
    window.propose_button.click()
    window.review_button.click()
    window.boundary_provider = lambda: (str(tmp_path / "new protected"),)
    window.apply_button.click()
    assert "Protected storage folders changed" in window.status.text()
    assert not any(isinstance(call, tuple) and call[0] == "apply" for call in calls)


def test_hot_folder_programmatic_edit_invalidates_qualification_and_single_mode_flip_holds(dialog, tmp_path, monkeypatch):
    window, _, calls, _, _ = dialog
    state, _, _ = _tiered_handoff(dialog, tmp_path, monkeypatch)
    window.propose_button.click()
    window.fields["sdmodelfolder"].setText("D:/Unreviewed archive")
    assert window._hot_qualification is None
    assert not window.review_button.isEnabled() and not window.apply_button.isEnabled()
    window.propose_button.click()
    window.review_button.click()
    state["workspace"]["storage_policy"]["mode"] = "single"
    window.apply_button.click()
    assert "storage mode changed" in window.status.text()
    assert not any(isinstance(call, tuple) and call[0] == "apply" for call in calls)


def test_folder_checks_use_shared_progress_and_keep_cancellation_delivery(dialog):
    import threading
    import time
    from core.background_jobs import BackgroundJobManager
    from PySide6.QtTest import QTest
    window, _, _, _, app = dialog
    jobs = BackgroundJobManager()
    release = threading.Event()
    window.jobs = jobs
    window._run = type(window)._run.__get__(window)
    completed = []
    def work(job):
        cancel, progress = window._callbacks(job)
        progress(2**32, 2**34, "Checking a large synthetic model")
        while not release.wait(.01):
            if cancel():
                raise InterruptedError("Stopped synthetic checks")
        return "done"
    try:
        window._run("Qualifying Fast copies", work, completed.append, with_context=True, cancellable=True)
        task = window._task
        deadline = time.monotonic() + 3
        while jobs.get(task.job_id).current == 0 and time.monotonic() < deadline:
            app.processEvents(); QTest.qWait(5)
        progress = jobs.get(task.job_id)
        assert (progress.current, progress.total) == (4096, 16384)
        assert window._window_job_progress.task is task
        assert not window.close_button.isEnabled() and window.stop_button.isEnabled()
        window.stop_button.click()
        deadline = time.monotonic() + 3
        while window._task is not None and time.monotonic() < deadline:
            app.processEvents(); QTest.qWait(5)
        assert window._task is None and completed == []
        assert "stop was requested" in window.status.text()
        assert window.close_button.isEnabled()
    finally:
        release.set()
        jobs.shutdown()


@pytest.mark.parametrize("when",["before_review","after_review"])
def test_changed_collectigen_layout_blocks_suggested_engine_write(dialog,tmp_path,when):
    window,_,calls,_,_=dialog
    token=["before"]
    snapshot={"workspace":{"destination_overrides":{"vae":str(tmp_path/"VAEs")}}}
    window.model_registry=SimpleNamespace(snapshot=lambda:(snapshot,token[0]))
    window.load_current();window.propose_button.click()
    if when=="after_review":window.review_changes()
    token[0]="changed"
    if when=="before_review":window.review_changes()
    else:window.apply_changes()
    assert not any(isinstance(call,tuple) for call in calls)
    assert not window.apply_button.isEnabled()
    assert "changed" in window.status.text()


def test_closing_a_review_does_not_write(dialog):
    window, _, calls, _, app = dialog
    window.load_current()
    window.fields["sdlorafolder"].setText("D:/Loras")
    window.review_changes()
    window.reject()
    app.processEvents()
    assert calls == ["preview"]


def test_unknown_outcome_preserves_draft_and_exposes_read_only_recovery(dialog):
    window, service, calls, recovery, _ = dialog
    window.load_current()
    window.fields["sdmodelfolder"].setText("Requested")
    window.review_changes()

    def interrupted(_preview):
        recovery[0] = SimpleNamespace(status="uncertain", kind="apply")
        raise RuntimeError("Outcome unknown. Check Recovery before another write.")

    service.apply = interrupted
    window.apply_changes()
    assert window.fields["sdmodelfolder"].text() == "Requested"
    assert not window.apply_button.isEnabled()
    assert window.reconcile_button.isEnabled()
    assert not window.restore_button.isEnabled()
    assert not window.review_button.isEnabled()
    assert "Outcome unknown" in window.status.text()
    recovery[0] = SimpleNamespace(status="applied", kind="apply")
    window.check_recovery()
    assert window.restore_button.isEnabled()
    assert calls == ["preview"]
    window.review_restore()
    assert window.apply_button.text() == "Restore Folders"
    assert "Original/Checkpoints" in window.details.toPlainText()
    window.apply_changes()
    assert calls[-1][0] == "restore"


def test_damaged_recovery_blocks_new_review_without_discarding_draft(dialog):
    window, service, calls, _, _ = dialog
    window.load_current()
    window.fields["sdmodelfolder"].setText("Requested")

    def damaged():
        raise RuntimeError("Saved recovery is damaged; inspect it before another write.")

    service.recovery = damaged
    window._read_recovery()
    window._update_actions()
    assert window.fields["sdmodelfolder"].text() == "Requested"
    assert not window.review_button.isEnabled()
    assert not window.apply_button.isEnabled()
    assert window.close_button.isEnabled()
    assert "damaged" in window.recovery_label.text()
    assert not calls


def test_busy_dialog_blocks_duplicate_actions_and_close(dialog):
    window, _, _, _, app = dialog
    window.load_current()
    window._task = object()
    window._update_actions()
    assert not window.review_button.isEnabled()
    assert not window.close_button.isEnabled()
    assert not window.reload_button.isEnabled()
    window.close()
    window.reject()
    app.processEvents()
    assert window.isVisible()


def test_offline_open_keeps_recovery_and_close_available(dialog):
    window, service, _, recovery, _ = dialog
    recovery[0] = SimpleNamespace(status="uncertain", kind="apply")

    def offline():
        raise RuntimeError("SwarmUI is offline. Reconnect, then read current folders.")

    service.read = offline
    window.load_current()
    assert "offline" in window.status.text()
    assert window.reconcile_button.isEnabled()
    assert window.close_button.isEnabled()
    assert not window.review_button.isEnabled()


def test_add_folder_keeps_existing_roles_and_cancel_is_read_only(dialog, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    window, _, calls, _, _ = dialog
    window.load_current()
    before = {key: field.text() for key, field in window.fields.items()}
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *a: "")
    window._add_folder("sdlorafolder")
    assert {key: field.text() for key, field in window.fields.items()} == before
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *a: "D:/Shared/Loras")
    window._add_folder("sdlorafolder")
    assert window.fields["sdlorafolder"].text().startswith(before["sdlorafolder"] + ";")
    assert window.fields["sdmodelfolder"].text() == before["sdmodelfolder"]
    assert not calls


def test_setup_model_folder_entry_obeys_enrollment_and_busy_gate(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from core.swarm_runtime import SwarmSnapshot
    from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
    app = QApplication.instance() or QApplication([])
    state = [SwarmSnapshot("not_configured", "Not configured", "", False)]
    widget = SwarmRuntimeWidget(SimpleNamespace(ai_models_directory=""),
        manager=SimpleNamespace(snapshot=lambda: state[0]))
    try:
        assert not widget.model_paths_button.isEnabled()
        state[0] = SwarmSnapshot("offline", "Offline", "", True)
        widget.refresh_snapshot()
        assert widget.model_paths_button.isEnabled()  # Offline recovery remains reachable.
        widget._set_busy(True)
        assert not widget.model_paths_button.isEnabled()
    finally:
        widget.close()
        app.processEvents()


def test_async_setup_apply_reopen_restore_and_disconnect_journey(tmp_path, monkeypatch):
    """Exercise real manager/service/Qt workers with only synthetic API state."""
    import json
    import time
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from core.swarm_model_paths import ROLE_FIELDS, SwarmModelPaths
    from core.swarm_runtime import SwarmRuntimeManager, DEFAULT_ENDPOINT
    from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    original = {field: f"Original/{field}" for field in ROLE_FIELDS}
    values = dict(original)
    writes = []

    class Transport:
        def __init__(self, endpoint):
            assert endpoint == DEFAULT_ENDPOINT

        def post(self, route, payload):
            if route == "GetNewSession":
                return {"session_id": "synthetic-session", "server_id": "synthetic-server"}
            if route == "GetGlobalStatus":
                return {"status": {key: 0 for key in ("waiting_gens", "loading_models", "waiting_backends", "live_gens")}}
            if route == "ListServerSettings":
                return {"settings": {"paths": {"type": "group", "is_secret": False, "value": {
                    key: {"type": "text", "is_secret": False, "value": value}
                    for key, value in dict(values, modelroot="Models").items()
                }}}}
            if route == "ChangeServerSettings":
                writes.append(payload["settings"].copy())
                values.update({key.removeprefix("paths."): value for key, value in payload["settings"].items()})
                return {"success": True}
            raise AssertionError(route)

    record_path = tmp_path / "runtime.json"
    record_path.write_text(json.dumps(dict(
        schema_version=1, ownership="adopted", endpoint=DEFAULT_ENDPOINT,
        server_id="synthetic-server", install_root=str(tmp_path / "SwarmUI"),
        adopted_at="synthetic-time", control_plane_online=True, work_status_known=True,
    )), encoding="utf-8")
    manager = SwarmRuntimeManager(record_path, transport_factory=Transport)
    widget = SwarmRuntimeWidget(SimpleNamespace(ai_models_directory=""), manager=manager)
    widget.set_request_return_available(True)
    widget.show()

    def settled(dialog):
        deadline = time.monotonic() + 5
        while dialog._task is not None and time.monotonic() < deadline:
            app.processEvents()
            QTest.qWait(5)
        assert dialog._task is None, dialog.status.text()
        app.processEvents()

    try:
        widget.model_paths_button.click()
        dialog = widget._model_paths_dialog
        assert dialog is not None
        settled(dialog)
        assert dialog.inventory is not None
        dialog.fields["sdmodelfolder"].setText("Original/sdmodelfolder;D:/Synthetic/Checkpoints")
        dialog.review_button.click()
        settled(dialog)
        assert not writes
        dialog.apply_button.click()
        settled(dialog)
        assert writes == [{"paths.sdmodelfolder": "Original/sdmodelfolder;D:/Synthetic/Checkpoints"}]
        assert "verified" in dialog.status.text()
        dialog.close()
        QTest.qWait(10)
        app.processEvents()
        # A new service instance uses the retained recovery artifact after reopening.
        widget.review_model_paths()
        dialog = widget._model_paths_dialog
        settled(dialog)
        assert dialog.restore_button.isEnabled()
        values["sdlorafolder"] = "External/Unrelated/Loras"
        dialog.restore_button.click()
        settled(dialog)
        assert dialog.apply_button.text() == "Restore Folders"
        dialog.apply_button.click()
        settled(dialog)
        assert writes[-1] == {"paths.sdmodelfolder": original["sdmodelfolder"]}
        assert values["sdlorafolder"] == "External/Unrelated/Loras"
        assert len(writes) == 2
        dialog.close()
        QTest.qWait(10)
        returned = []
        widget.return_requested.connect(lambda: returned.append(True))
        widget.return_to_request_button.click()
        assert returned == [True]
        manager.disconnect()
        assert not record_path.exists()
        assert SwarmModelPaths(manager).recovery() is not None
        assert len(writes) == 2
    finally:
        dialog = widget._model_paths_dialog
        if dialog is not None:
            settled(dialog)
            dialog.close()
        widget.close()
        app.processEvents()
