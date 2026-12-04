from types import SimpleNamespace

import pytest

from core.swarm_runtime import DEFAULT_ENDPOINT, SwarmRuntimeManager, SwarmSnapshot


class ReadyAdapter:
    def __init__(self, endpoint): self.endpoint = endpoint
    def probe(self):
        return {"healthy": True, "version": "synthetic", "server_id": "server", "backend_ids": ["backend"]}


def _app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_setup_swarm_widget_makes_missing_and_managed_states_obvious(monkeypatch, tmp_path):
    app = _app(monkeypatch)
    from qt_app.swarm_runtime_widget import SwarmRuntimeWidget

    manager = SwarmRuntimeManager(tmp_path / "record.json", adapter_factory=ReadyAdapter)
    settings = SimpleNamespace(ai_models_directory=str(tmp_path / "models"))
    widget = SwarmRuntimeWidget(settings, manager=manager)
    widget.show(); app.processEvents()
    try:
        assert widget.state_label.text().startswith("Not configured")
        assert widget.task_nav.currentRow() == 0
        assert widget.use_existing_button.isVisible()
        assert not widget.model_paths_button.isVisible()
        widget.install_root.setText("C:/Synthetic/Unsubmitted SwarmUI")
        widget.select_task("maintenance")
        assert widget.configuration_backups_button.isVisible()
        widget.select_task("connect")
        assert widget.install_root.text() == "C:/Synthetic/Unsubmitted SwarmUI"
        assert widget.use_existing_button.isEnabled()
        assert widget.install_button.isEnabled()
        assert not widget.health_button.isEnabled()
        assert "model library" in widget.model_note.text()
        assert not widget.request_return_context.isVisible()

        root = tmp_path / "SwarmUI"
        (root / "src").mkdir(parents=True)
        (root / "src" / "SwarmUI.csproj").write_text("<Project />", encoding="utf-8")
        (root / "launch-windows.bat").write_text("@echo off\n", encoding="utf-8")
        manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))
        widget.refresh_snapshot(); app.processEvents()
        widget.select_default_task()
        assert widget.task_nav.currentRow() == 1
        assert widget.health_button.isVisible()
        widget.select_task("models")
        assert widget.model_paths_button.isVisible() and widget.onboarding_button.isVisible()
        widget.select_task("run")
        assert widget.state_label.text().startswith("Ready")
        assert widget.health_button.isEnabled()
        assert "Backend ID: backend" in widget.state_detail.text()
        assert widget.start_button.text() == "SwarmUI Running"
        assert not widget.start_button.isEnabled()
        assert widget.open_button.isEnabled()
        assert widget.disconnect_button.isEnabled()
        assert not widget.install_button.isEnabled()
    finally:
        widget.close(); app.processEvents()


def test_setup_swarm_widget_returns_to_a_suspended_plan_without_runtime_action(tmp_path, monkeypatch):
    app = _app(monkeypatch)
    from qt_app.swarm_runtime_widget import SwarmRuntimeWidget

    snapshot = SwarmSnapshot(
        "not_configured", "Not configured", "Choose a setup path.", False,
    )

    class Manager:
        def __init__(self):
            self.snapshot_calls = 0

        def snapshot(self):
            self.snapshot_calls += 1
            return snapshot

    manager = Manager()
    widget = SwarmRuntimeWidget(
        SimpleNamespace(ai_models_directory=str(tmp_path / "models")), manager=manager,
    )
    widget.show(); app.processEvents()
    returned = []
    widget.return_requested.connect(lambda: returned.append(True))
    try:
        widget.set_request_return_available(True)
        assert widget.task_nav.currentRow() == 0
        assert widget.request_return_context.isVisible()
        assert widget.return_to_request_button.isEnabled()
        calls_before_return = manager.snapshot_calls

        widget.return_to_request_button.click(); app.processEvents()

        assert returned == [True]
        assert manager.snapshot_calls == calls_before_return

        widget.refresh_snapshot(); app.processEvents()
        assert widget.request_return_context.isVisible()
        assert widget.return_to_request_button.isEnabled()
    finally:
        widget.close(); app.processEvents()


def test_swarm_import_return_opens_model_task_without_hiding_return(tmp_path, monkeypatch):
    app = _app(monkeypatch)
    from qt_app.swarm_runtime_widget import SwarmRuntimeWidget

    snapshot = SwarmSnapshot(
        "offline", "Offline", "Check the local connection before reading models.", True,
        install_root=str(tmp_path / "SwarmUI"), endpoint=DEFAULT_ENDPOINT,
    )
    widget = SwarmRuntimeWidget(
        SimpleNamespace(ai_models_directory=str(tmp_path / "models")),
        manager=SimpleNamespace(snapshot=lambda: snapshot),
    )
    widget.show(); app.processEvents()
    try:
        widget.set_request_return_available(True, context="model_import")
        assert widget.task_nav.currentRow() == 2
        assert widget.model_paths_button.isVisible()
        assert widget.return_to_request_button.text() == "Return to Model Import"
        widget.select_task("run")
        assert widget.health_button.isVisible()
        assert widget.return_to_request_button.isVisible()
        widget.select_task("models")
        assert widget.return_to_request_button.isEnabled()
    finally:
        widget.close(); app.processEvents()


def test_setup_swarm_widget_routes_live_backend_problem_to_swarm_setup(monkeypatch, tmp_path):
    app = _app(monkeypatch)
    from qt_app.swarm_runtime_widget import SwarmRuntimeWidget

    snapshot = SwarmSnapshot(
        "needs_attention", "Needs attention",
        "SwarmUI is online, but its backend needs setup.", True,
        endpoint="http://127.0.0.1:7801", install_root=str(tmp_path / "SwarmUI"),
        control_plane_online=True, backend_state="needs_attention",
    )

    class Manager:
        def snapshot(self): return snapshot

    opened = []
    monkeypatch.setattr(
        "qt_app.swarm_runtime_widget.QDesktopServices.openUrl",
        lambda url: opened.append(url.toString()) or True,
    )
    widget = SwarmRuntimeWidget(
        SimpleNamespace(ai_models_directory=str(tmp_path / "models")), manager=Manager(),
    )
    widget.show(); app.processEvents()
    try:
        assert widget.start_button.text() == "Open SwarmUI Setup…"
        assert widget.start_button.isEnabled()
        assert widget.open_button.isEnabled()
        widget.start_button.click(); app.processEvents()
        assert opened == ["http://127.0.0.1:7801"]
    finally:
        widget.close(); app.processEvents()


def test_startup_timeout_keeps_recheck_and_return_available_without_relaunch(monkeypatch, tmp_path):
    app = _app(monkeypatch)
    from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
    from qt_app.pages import DashboardPage
    state = [SwarmSnapshot("offline", "Offline", "Synthetic offline runtime.", True,
                          install_root=str(tmp_path))]
    status = SimpleNamespace(running=True, pid=1234, returncode=None,
                             detail="The retained launcher is still running.")
    calls = []
    def start():
        calls.append("start")
        state[0] = SwarmSnapshot("starting", "Starting", status.detail, True,
                                install_root=str(tmp_path))
        return status
    def check():
        calls.append("check")
        return state[0]
    manager = SimpleNamespace(snapshot=lambda: state[0], startup_status=lambda: status,
                              start_runtime=start, refresh_health=check)
    widget = SwarmRuntimeWidget(SimpleNamespace(ai_models_directory=""), manager=manager)
    dashboard = DashboardPage()
    widget.status_changed.connect(dashboard.set_swarm_status)
    widget._run = lambda _label, operation, completed: (completed(operation()), widget.refresh_snapshot())
    widget.set_request_return_available(True)
    widget.return_requested.connect(lambda: calls.append("return"))
    widget.show()
    try:
        widget.start_button.click()
        assert calls == ["start"]
        assert widget._startup_timer.isActive()
        assert not widget.start_button.isEnabled()
        assert dashboard.swarm_primary_button.text() == "View Startup…"
        widget._startup_checks_remaining = 1
        widget._startup_checked(state[0]); widget.refresh_snapshot()
        assert not widget._startup_timer.isActive()
        assert "Automatic startup checks have finished" in widget.state_detail.text()
        assert widget.health_button.isEnabled()
        assert not widget.start_button.isEnabled()
        widget.health_button.click()
        assert calls == ["start", "check"]
        state[0] = SwarmSnapshot("ready", "Ready", "Synthetic ready runtime.", True,
                                install_root=str(tmp_path), control_plane_online=True, work_status_known=True)
        widget.health_button.click()
        assert widget.state_label.text().startswith("Ready")
        assert "Automatic startup" not in widget.state_detail.text()
        assert dashboard.swarm_primary_button.text() == "Plan or Resume Generation…"
        widget.return_to_request_button.click()
        assert calls == ["start", "check", "check", "return"]
    finally:
        widget._startup_timer.stop()
        widget.close(); dashboard.close(); app.processEvents()


def test_startup_reports_launcher_exit_and_stops_polling_changed_connection(monkeypatch, tmp_path):
    app = _app(monkeypatch)
    from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
    state = [SwarmSnapshot("offline", "Offline", "Synthetic offline runtime.", True,
                          install_root=str(tmp_path))]
    warnings, checks = [], []
    manager = SimpleNamespace(snapshot=lambda: state[0],
        startup_status=lambda: SimpleNamespace(running=False, pid=1234, returncode=7),
        refresh_health=lambda: checks.append("check") or state[0])
    monkeypatch.setattr("qt_app.swarm_runtime_widget.QMessageBox.warning", lambda *args: warnings.append(args[2]))
    widget = SwarmRuntimeWidget(SimpleNamespace(ai_models_directory=""), manager=manager)
    try:
        widget._startup_target = (state[0].install_root, state[0].endpoint)
        widget._startup_checks_remaining = 3
        widget._startup_checked(state[0]); widget.refresh_snapshot()
        assert len(warnings) == 1 and "code 7" in warnings[0]
        assert widget._startup_checks_remaining == 0
        assert widget.start_button.isEnabled()
        assert "code 7" in widget.state_detail.text()
        widget._startup_checks_remaining = 3
        state[0] = SwarmSnapshot("offline", "Offline", "Another connection.", True,
                                install_root=str(tmp_path / "another"))
        widget._poll_startup()
        assert checks == []
        assert widget._startup_checks_remaining == 0
        assert "code 7" not in widget.state_detail.text()
        widget._startup_checks_remaining = 3
        widget._startup_timer.start(1000)
        widget._failed("Synthetic health persistence failure")
        assert widget._startup_checks_remaining == 0
        assert not widget._startup_timer.isActive()
        assert widget.health_button.isEnabled()
        assert "Use Check Connection to retry" in widget.state_detail.text()
    finally:
        widget._startup_timer.stop()
        widget.close(); app.processEvents()


@pytest.mark.parametrize("occupied", [False, True])
def test_real_start_worker_gates_launch_and_recovers_to_saved_plan(monkeypatch, tmp_path, occupied):
    import time
    from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
    from core.swarm_runtime import SwarmRuntimeManager
    app = _app(monkeypatch)
    ready, launched, warnings = [False], [], []
    root = tmp_path / "Synthetic Swarm"
    (root / "src").mkdir(parents=True)
    (root / "src" / "SwarmUI.csproj").write_text("<Project />", encoding="utf-8")
    (root / "launch-windows.bat").write_text("@echo off\n", encoding="utf-8")
    class Adapter:
        def __init__(self, endpoint): pass
        def probe(self):
            if not ready[0]: raise ConnectionError("Synthetic server offline")
            return dict(version="synthetic", server_id="server", backend_ids=["0"])
    class Transport:
        def __init__(self, endpoint): pass
        def post(self, route, payload):
            if not ready[0]: raise ConnectionError("Synthetic server offline")
            if route == "GetNewSession": return dict(session_id="session", server_id="server")
            if route == "GetGlobalStatus":
                return dict(status=dict(waiting_gens=0, loading_models=0, waiting_backends=0, live_gens=0))
            if route == "GetServerResourceInfo": return {}
            raise AssertionError(route)
    manager = SwarmRuntimeManager(tmp_path / "record.json", adapter_factory=Adapter, transport_factory=Transport)
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))
    process = SimpleNamespace(pid=7654, returncode=None, poll=lambda: None)
    def popen(*args, **kwargs):
        launched.append((args, kwargs))
        return process
    def available(endpoint):
        assert endpoint == "http://[::1]:7891"
        if occupied: raise RuntimeError("The selected loopback port is occupied; no launcher was started.")
    monkeypatch.setattr("core.swarm_runtime.subprocess.Popen", popen)
    monkeypatch.setattr("core.swarm_runtime._loopback_port_available", available)
    monkeypatch.setattr("qt_app.swarm_runtime_widget.QMessageBox.warning", lambda *args: warnings.append(args[2]))
    widget = SwarmRuntimeWidget(SimpleNamespace(ai_models_directory=""), manager=manager)
    widget.set_request_return_available(True)
    returned = []
    widget.return_requested.connect(lambda: returned.append(True))
    def finish():
        deadline = time.monotonic() + 5
        while widget._task is not None and time.monotonic() < deadline:
            app.processEvents(); time.sleep(0.005)
        assert widget._task is None
    try:
        widget.show()
        widget.endpoint.setText("http://[::1]:7891")
        widget.start_button.click(); finish()
        if occupied:
            assert len(warnings) == 1 and "occupied" in warnings[0]
            assert launched == []
            assert not widget._startup_timer.isActive()
            assert widget.health_button.isEnabled()
        else:
            assert len(launched) == 1
            assert launched[0][0][0][-3:] == ["::1", "--port", "7891"]
            assert widget.state_label.text().startswith("Starting")
            widget._startup_checks_remaining = 1
            widget._startup_checked(manager.snapshot()); widget.refresh_snapshot()
            assert manager.startup_status().running
            # Recreating a manager cannot lose the retained launcher before readiness.
            assert SwarmRuntimeManager(manager.record_path).startup_status().pid == process.pid
            widget.health_button.click(); finish()
            assert len(launched) == 1
            ready[0] = True
            widget.health_button.click(); finish()
            assert widget.state_label.text().startswith("Ready")
            assert manager.startup_status().running
            widget.return_to_request_button.click()
            assert returned == [True]
            assert warnings == []
    finally:
        widget._startup_timer.stop()
        widget.close(); app.processEvents()


def test_dashboard_local_generation_card_routes_setup_generation_and_update(monkeypatch):
    app = _app(monkeypatch)
    from qt_app.pages import DashboardPage

    page = DashboardPage(); page.show(); app.processEvents()
    actions = []
    generation = []
    page.swarm_setup_requested.connect(actions.append)
    page.generation_requested.connect(lambda: generation.append(True))
    try:
        page.set_swarm_status(SwarmSnapshot(
            "not_configured", "Not configured", "Choose a setup path.", False,
        ))
        assert page.local_generation.isVisible()
        assert page.swarm_primary_button.text() == "Set Up Local Generation…"
        page.swarm_primary_button.click()

        page.set_swarm_status(SwarmSnapshot(
            "offline", "Offline", "Reconnect the local runtime.", True,
        ))
        assert page.swarm_primary_button.text() == "Start or Repair…"
        assert not page.generation_work_button.isVisible()
        assert page.swarm_primary_button.isVisible()
        page.swarm_primary_button.click()

        page.set_swarm_status(SwarmSnapshot(
            "update_available", "Update available", "Local generation is ready.", True,
            update_available=True, update_summary="16 SwarmUI update changes available",
            control_plane_online=True, backend_state="ready",
        ))
        assert page.swarm_state.text() == "Update available"
        assert page.swarm_update_button.isVisible()
        assert page.swarm_update_button.text() == "Review Update…"
        page.swarm_update_button.click()

        page.set_swarm_status(SwarmSnapshot(
            "ready", "Ready", "Local generation is ready.", True,
        ))
        assert page.swarm_primary_button.text() == "Plan or Resume Generation…"
        assert not page.generation_work_button.isVisible()
        assert not page.swarm_primary_button.isVisible()
        page.set_swarm_status(SwarmSnapshot("busy", "Busy", "Server work is active.", True, active_jobs=1))
        assert page.swarm_primary_button.text() == "View Generation Work…"
        assert not page.swarm_primary_button.isVisible()
        assert actions == ["setup", "setup", "update"]
        assert generation == []
    finally:
        page.close(); app.processEvents()


def test_dashboard_projects_memory_observation_and_routes_compatibility_without_execution(monkeypatch):
    app = _app(monkeypatch)
    from qt_app.pages import DashboardPage
    page = DashboardPage()
    actions = []
    page.swarm_setup_requested.connect(actions.append)
    page.show()
    try:
        page.set_swarm_status(SwarmSnapshot(
            "incompatible", "Incompatible", "A required generation parameter is unavailable.", True,
            compatibility_state="incompatible", compatibility_issue="Required parameter: exactbackendid",
            resource_summary="RAM 12.0/32.0 GiB used (38%); GPU 1 VRAM 6.0/16.0 GiB used (38%).",
            resource_checked_at="2026-09-16T12:00:00Z", control_plane_online=True,
        ))
        assert page.swarm_primary_button.text() == "Review Compatibility…"
        assert "RAM 12.0/32.0 GiB" in page.swarm_detail.text()
        assert "does not estimate request capacity" in page.swarm_detail.text()
        assert "Server-wide work is unverified" in page.swarm_detail.text()
        page.swarm_primary_button.click()
        page.swarm_check_button.click()
        assert actions == ["compatibility", "reconnect"]
        page.set_swarm_status(SwarmSnapshot("offline", "Offline", "Reconnect.", True))
        assert page.swarm_detail.isHidden()
        assert "12.0/32.0" not in page.swarm_detail.text()
        page.set_swarm_status(SwarmSnapshot("not_configured", "Not configured", "Set up.", False))
        assert not page.swarm_check_button.isVisible()
    finally:
        page.close(); app.processEvents()


def test_setup_compatibility_review_recheck_and_return_share_one_state(monkeypatch, tmp_path):
    app = _app(monkeypatch)
    from PySide6.QtWidgets import QPlainTextEdit
    from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
    state = [SwarmSnapshot("incompatible", "Incompatible", "Required API parameter missing.", True,
        control_plane_online=True, install_root=str(tmp_path), compatibility_state="incompatible",
        compatibility_issue="SwarmUI lacks required generation parameters: exactbackendid")]
    calls = []
    def recheck():
        calls.append("check")
        state[0] = SwarmSnapshot("ready", "Ready", "Supported API available.", True,
            control_plane_online=True, work_status_known=True, compatibility_state="supported",
            install_root=str(tmp_path), resource_summary="RAM 1.0/16.0 GiB used (6%).",
            resource_checked_at="2026-09-16T12:00:00Z")
        return state[0]
    manager = SimpleNamespace(snapshot=lambda: state[0], refresh_health=recheck)
    monkeypatch.setattr("qt_app.swarm_runtime_widget.QDesktopServices.openUrl",
                        lambda url: calls.append("external") or True)
    widget = SwarmRuntimeWidget(SimpleNamespace(ai_models_directory=""), manager=manager)
    widget._run = lambda _label, operation, completed: (completed(operation()), widget.refresh_snapshot())
    widget.set_request_return_available(True)
    widget.return_requested.connect(lambda: calls.append("return"))
    widget.show()
    try:
        widget.start_button.click()
        report = widget._compatibility_dialog
        assert report.isVisible()
        assert "exactbackendid" in report.findChild(QPlainTextEdit).toPlainText()
        assert calls == []
        report.close(); app.processEvents()
        widget.health_button.click()
        assert widget.state_label.text().startswith("Ready")
        assert "RAM 1.0/16.0" in widget.state_detail.text()
        widget.return_to_request_button.click()
        assert calls == ["check", "return"]
        widget._startup_checks_remaining = 5
        widget._startup_checked(SwarmSnapshot("incompatible", "Incompatible", "Review API.", True))
        assert widget._startup_checks_remaining == 0
        widget._startup_checks_remaining = 5
        widget._startup_checked(SwarmSnapshot("needs_attention", "Needs attention", "API unavailable.", True,
            control_plane_online=True, compatibility_state="unavailable"))
        assert widget._startup_checks_remaining == 0
    finally:
        widget.close(); app.processEvents()


def test_dashboard_compatibility_dispatch_only_opens_canonical_review(monkeypatch):
    from qt_app.main_window import TagManagerWindow
    calls = []
    runtime = SimpleNamespace(setFocus=lambda *_: None, refresh_health=lambda: calls.append("check"),
        open_runtime=lambda: calls.append("external"), apply_update=lambda: calls.append("update"),
        review_compatibility=lambda: calls.append("review"),
        select_task=lambda task: calls.append(("task", task)),
        select_default_task=lambda: calls.append(("task", "default")))
    host = SimpleNamespace(navigation=SimpleNamespace(setCurrentRow=lambda index: calls.append(("page", index))),
        _ensure_page=lambda index: None,
        setup_page=SimpleNamespace(show_section=lambda *args: calls.append(args), swarm_runtime=runtime))
    monkeypatch.setattr("qt_app.main_window.QTimer.singleShot", lambda delay, callback: callback())
    TagManagerWindow.open_swarm_setup(host, "compatibility")
    assert calls == [("page", 6), ("components_downloads", "local_generation"),
        ("task", "run"), "review"]


def test_real_adapter_health_worker_recovers_compatibility_and_clears_offline_observations(monkeypatch, tmp_path):
    import json
    import time
    from core.generation_execution import SwarmLocalAdapter
    from qt_app.pages import DashboardPage
    from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
    app = _app(monkeypatch)
    state = {"missing": True, "offline": False}
    calls = []
    class Transport:
        def __init__(self, endpoint): self.endpoint = endpoint
        def post(self, route, payload):
            calls.append(route)
            if state["offline"]:
                raise ConnectionError("Synthetic offline")
            if route == "GetNewSession":
                return dict(session_id="synthetic-session", server_id="synthetic-server", version="synthetic")
            if route in {"GetCurrentStatus", "GetGlobalStatus"}:
                return dict(backend_status=dict(status="running", any_loading=False),
                    status=dict(waiting_gens=0, loading_models=0, waiting_backends=0, live_gens=0))
            if route == "ListBackends":
                return {"0": dict(id=0, type="comfyui_selfstart", enabled=True, status="running")}
            if route == "ListT2IParams":
                names = {"prompt", "negativeprompt", "model", "width", "height", "seed", "steps",
                         "cfgscale", "sampler", "scheduler", "donotsave", "exactbackendid", "automaticvae"}
                if state["missing"]: names.remove("exactbackendid")
                return {"list": [{"id": name} for name in sorted(names)]}
            if route == "GetServerResourceInfo":
                return dict(system_ram=dict(total=16 * 2**30, used=4 * 2**30, free=12 * 2**30), gpus={})
            raise AssertionError(route)
    record = tmp_path / "runtime.json"
    record.write_text(json.dumps(dict(schema_version=1, ownership="adopted", adopted_at="synthetic",
        endpoint=DEFAULT_ENDPOINT, install_root=str(tmp_path), server_id="synthetic-server")), encoding="utf-8")
    manager = SwarmRuntimeManager(record, transport_factory=Transport,
        adapter_factory=lambda endpoint: SwarmLocalAdapter(endpoint, transport=Transport(endpoint)))
    dashboard = DashboardPage()
    widget = SwarmRuntimeWidget(SimpleNamespace(ai_models_directory=""), manager=manager)
    widget.status_changed.connect(dashboard.set_swarm_status)
    widget.set_request_return_available(True)
    returned = []
    widget.return_requested.connect(lambda: returned.append(True))
    def finish():
        deadline = time.monotonic() + 5
        while widget._task is not None and time.monotonic() < deadline:
            app.processEvents(); time.sleep(0.005)
        assert widget._task is None
    try:
        widget.show()
        widget.health_button.click(); finish()
        assert manager.snapshot().state == "incompatible"
        assert dashboard.swarm_primary_button.property("swarmAction") == "compatibility"
        widget.start_button.click()
        assert widget._compatibility_dialog.isVisible()
        widget._compatibility_dialog.close(); app.processEvents()
        state["missing"] = False
        widget.health_button.click(); finish()
        assert manager.snapshot().state == "ready"
        assert "RAM 4.0/16.0 GiB" in dashboard.swarm_detail.text()
        widget.return_to_request_button.click()
        assert returned == [True]
        state["offline"] = True
        widget.health_button.click(); finish()
        assert manager.snapshot().state == "offline"
        assert "4.0/16.0" not in dashboard.swarm_detail.text()
        assert SwarmRuntimeManager(record).snapshot().resource_summary == ""
        assert set(calls) <= {"GetNewSession", "GetCurrentStatus", "GetGlobalStatus", "ListT2IParams", "ListBackends", "GetServerResourceInfo"}
    finally:
        finish()
        widget.close(); dashboard.close(); app.processEvents()


@pytest.mark.parametrize("known,jobs,pending,enabled", [
    (True, 0, "", True), (False, 0, "", False),
    (True, 2, "", False), (True, 0, "stop", False),
])
def test_runtime_lifecycle_actions_require_known_idle_state(monkeypatch, tmp_path, known, jobs, pending, enabled):
    app = _app(monkeypatch)
    from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
    snapshot = SwarmSnapshot(
        "ready", "Ready", "Synthetic runtime.", True,
        control_plane_online=True, work_status_known=known, active_jobs=jobs,
        lifecycle_pending=pending, update_available=True,
    )
    widget = SwarmRuntimeWidget(SimpleNamespace(ai_models_directory=""),
                                manager=SimpleNamespace(snapshot=lambda: snapshot))
    try:
        for button in (widget.stop_button, widget.restart_button):
            assert button.isEnabled() == enabled
        assert widget.update_button.isEnabled()  # Cached read-only review is safe during server work.
        widget._task = object()
        widget.refresh_snapshot()
        assert not widget.stop_button.isEnabled()
        assert not widget.logs_button.isEnabled()
        assert not widget.update_button.isEnabled()
    finally:
        widget._task = None
        widget.close(); app.processEvents()


@pytest.mark.parametrize("state,known,jobs,pending", [
    ("ready", True, 0, ""), ("busy", True, 2, ""),
    ("offline", False, 0, ""), ("needs_attention", True, 0, "restart"),
])
def test_update_review_preserves_enrollment_and_saved_request_without_dispatch(
    monkeypatch, tmp_path, state, known, jobs, pending,
):
    import json
    from PySide6.QtWidgets import QPlainTextEdit
    from core.swarm_runtime import SOURCE_UPDATE_BLOCK_REASON
    from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
    app = _app(monkeypatch)
    root = tmp_path / "SwarmUI"
    (root / "src").mkdir(parents=True)
    (root / "src" / "SwarmUI.csproj").write_text("<Project />", encoding="utf-8")
    (root / "launch-windows.bat").write_text("@echo off\n", encoding="utf-8")
    record = tmp_path / "swarm.json"
    manager = SwarmRuntimeManager(record, adapter_factory=ReadyAdapter)
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))
    payload = json.loads(record.read_text(encoding="utf-8"))
    payload.update(update_available=True, update_summary="2 synthetic source updates",
                   control_plane_online=state != "offline", active_jobs=jobs,
                   work_status_known=known, lifecycle_pending=pending,
                   last_health_issue="Offline" if state == "offline" else "")
    record.write_text(json.dumps(payload), encoding="utf-8")
    before = record.read_bytes()
    def forbidden(*_args, **_kwargs):
        pytest.fail("Read-only update review must not probe, dispatch, or queue work")
    monkeypatch.setattr(manager, "transport_factory", forbidden)
    monkeypatch.setattr(manager, "apply_reported_update", forbidden)
    widget = SwarmRuntimeWidget(SimpleNamespace(ai_models_directory=""), manager=manager)
    monkeypatch.setattr(widget, "_run", forbidden)
    returned = []
    widget.return_requested.connect(lambda: returned.append(True))
    widget.set_request_return_available(True)
    widget.show(); app.processEvents()
    try:
        assert widget.update_button.isEnabled()
        widget.update_button.click(); app.processEvents()
        dialog = widget._update_review_dialog
        assert dialog.isVisible()
        viewer = dialog.findChild(QPlainTextEdit)
        assert viewer.isReadOnly()
        assert SOURCE_UPDATE_BLOCK_REASON in viewer.toPlainText()
        assert "2 synthetic source updates" in viewer.toPlainText()
        assert "creating one does not enable updates" in viewer.toPlainText()
        dialog.close(); app.processEvents()
        widget.return_to_request_button.click()
        assert returned == [True]
        assert record.read_bytes() == before
    finally:
        widget.close(); app.processEvents()


@pytest.mark.parametrize("action", ["stop", "restart"])
def test_runtime_lifecycle_confirmation_cancels_or_dispatches_once(monkeypatch, action):
    app = _app(monkeypatch)
    from PySide6.QtWidgets import QMessageBox
    from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
    snapshot = SwarmSnapshot("ready", "Ready", "Synthetic runtime.", True,
                             control_plane_online=True, work_status_known=True)
    calls = []
    widget = SwarmRuntimeWidget(SimpleNamespace(ai_models_directory=""), manager=SimpleNamespace(
        snapshot=lambda: snapshot, request_lifecycle=lambda choice: calls.append(choice),
    ))
    monkeypatch.setattr(widget, "_run", lambda _label, operation, completed: completed(operation()))
    try:
        monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.Cancel)
        widget.review_lifecycle(action)
        assert calls == []
        monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.Yes)
        widget.review_lifecycle(action)
        assert calls == [action]
        widget._set_busy(True)
        widget.review_lifecycle(action)
        assert calls == [action]
    finally:
        widget.close(); app.processEvents()


@pytest.mark.parametrize("state,expected", [
    ("clean", "No tracked changes"),
    ("modified", "Local changes detected; updates blocked"),
    ("unavailable", "Not verified; updates blocked"),
])
@pytest.mark.parametrize("scan", ["complete", "partial", "unavailable"])
def test_adoption_preview_discloses_source_state_and_keeps_cancel_read_only(monkeypatch, state, expected, scan):
    app = _app(monkeypatch)
    from PySide6.QtWidgets import QMessageBox
    from core.swarm_runtime import SwarmInspection
    from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
    adopted, previews = [], []
    widget = SwarmRuntimeWidget(SimpleNamespace(ai_models_directory=""), manager=SimpleNamespace(
        snapshot=lambda: SwarmSnapshot("offline", "Offline", "Synthetic.", False),
        adopt=adopted.append,
    ))
    inspection = SwarmInspection("C:/Synthetic/SwarmUI", DEFAULT_ENDPOINT, True,
        tracked_source_state=state, source_inventory={"schema_version": 1, "status": scan,
            "root_revision": "a" * 40, "extensions": [] if scan == "unavailable" else [
                {"name": "SyntheticExtension", "revision": "b" * 40, "status": "available"}]})
    def question(box):
        from PySide6.QtCore import Qt
        previews.append(box.text())
        assert box.standardButton(box.defaultButton()) == QMessageBox.Cancel
        assert box.textFormat() == Qt.PlainText
        if scan != "unavailable":
            assert "SyntheticExtension" in box.detailedText()
            assert "b" * 40 in box.detailedText()
        assert f"Source candidate scan: {scan}" in box.text()
        assert "Incomplete scans cannot establish" in box.text()
        assert "Activation" in box.detailedText() or "activation" in box.detailedText()
        return QMessageBox.Cancel
    monkeypatch.setattr(QMessageBox, "exec", question)
    try:
        widget._confirm_existing(inspection)
        assert expected in previews[0]
        assert "excludes untracked files" in previews[0]
        assert "does not verify configuration or backups" in previews[0]
        assert adopted == []
        monkeypatch.setattr(QMessageBox, "exec", lambda self: QMessageBox.Yes)
        queued = []
        monkeypatch.setattr(widget, "_run", lambda label, operation, completed: queued.append((operation, completed)))
        widget._confirm_existing(inspection)
        assert adopted == []  # Git freshness checks must not run on the UI thread.
        assert len(queued) == 1
        queued[0][1](queued[0][0]())
        assert adopted == [inspection]  # Enrollment remains distinct from update permission.
    finally:
        widget.close(); app.processEvents()


def test_source_baseline_is_reviewed_saved_and_compared_after_offline_reopen(monkeypatch, tmp_path):
    import json
    import time
    from PySide6.QtWidgets import QMessageBox, QPlainTextEdit
    from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
    app = _app(monkeypatch)
    root = tmp_path / "Synthetic Swarm"
    extension = root / "src" / "Extensions" / "SyntheticExtension"
    (root / ".git").mkdir(parents=True)
    (root / ".git" / "HEAD").write_text("a" * 40 + "\n", encoding="ascii")
    (extension / ".git").mkdir(parents=True)
    (extension / ".git" / "HEAD").write_text("b" * 40 + "\n", encoding="ascii")
    (root / "src" / "SwarmUI.csproj").write_text("<Project />", encoding="utf-8")
    (root / "launch-windows.bat").write_text("@echo off\n", encoding="utf-8")
    class Offline:
        def __init__(self, endpoint): pass
        def probe(self): raise ConnectionError("Synthetic offline")
        def post(self, *args): raise ConnectionError("Synthetic offline")
    monkeypatch.setattr(SwarmRuntimeManager, "_tracked_source_state", staticmethod(lambda _root: "clean"))
    def manager():
        return SwarmRuntimeManager(tmp_path / "record.json", adapter_factory=Offline, transport_factory=Offline)
    active = manager()
    inspection = active.inspect_existing(root, DEFAULT_ENDPOINT, probe=False)
    confirmed = []
    def confirm(box):
        confirmed.append(box.detailedText())
        return QMessageBox.Yes
    monkeypatch.setattr(QMessageBox, "exec", confirm)
    settings = SimpleNamespace(ai_models_directory="")
    widget = SwarmRuntimeWidget(settings, manager=active)
    def finish(target):
        deadline = time.monotonic() + 5
        while target._task is not None and time.monotonic() < deadline:
            app.processEvents(); time.sleep(0.005)
        assert target._task is None
    try:
        widget._confirm_existing(inspection); finish(widget)
        assert "SyntheticExtension" in confirmed[0] and "b" * 40 in confirmed[0]
        saved = active.record_path.read_bytes()
        assert json.loads(saved)["source_inventory"] == inspection.source_inventory
    finally:
        widget.close(); app.processEvents()
    (extension / ".git" / "HEAD").write_text("c" * 40 + "\n", encoding="ascii")
    reopened = SwarmRuntimeWidget(settings, manager=manager())
    try:
        reopened.review_installation(); finish(reopened)
        report = reopened._installation_dialog.findChild(QPlainTextEdit).toPlainText()
        assert "SyntheticExtension" in report
        assert "b" * 40 in report and "c" * 40 in report
        assert "changed" in report.casefold()
        assert active.record_path.read_bytes() == saved
        assert len(confirmed) == 1
    finally:
        if reopened._installation_dialog is not None: reopened._installation_dialog.close()
        reopened.close(); app.processEvents()


@pytest.mark.parametrize("configured,online,working,enabled", [
    (False, False, False, False), (True, False, False, True),
    (True, True, False, True), (True, True, True, False),
])
def test_installation_review_is_explicit_available_offline_and_busy_guarded(
    monkeypatch, configured, online, working, enabled,
):
    app = _app(monkeypatch)
    from PySide6.QtWidgets import QPlainTextEdit, QDialogButtonBox
    from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
    calls = []
    report = "Configured model root: C:/Synthetic/Models\nUnavailable: backend version\n<script>literal</script>"
    manager = SimpleNamespace(
        snapshot=lambda: SwarmSnapshot("ready" if online else "offline", "Synthetic", "Read-only.",
                                       configured, control_plane_online=online),
        review_installation=lambda: calls.append("review") or report,
    )
    widget = SwarmRuntimeWidget(SimpleNamespace(ai_models_directory=""), manager=manager)
    monkeypatch.setattr(widget, "_run", lambda _label, operation, completed: completed(operation()))
    try:
        assert calls == []  # Opening Setup never fetches an installation report.
        if working:
            widget._task = object()
            widget.refresh_snapshot()
        assert widget.review_installation_button.isEnabled() == enabled
        widget.review_installation()
        assert calls == (["review"] if enabled else [])
        if enabled:
            dialog = widget._installation_dialog
            assert dialog.windowTitle() == "SwarmUI Installation Review"
            viewer = dialog.findChild(QPlainTextEdit)
            assert viewer.isReadOnly() and viewer.toPlainText() == report
            assert dialog.findChild(QDialogButtonBox).standardButtons() == QDialogButtonBox.Close
            dialog.close(); app.processEvents()
            assert calls == ["review"]
            widget.review_installation()
            assert calls == ["review", "review"]
            assert widget._installation_dialog.findChild(QPlainTextEdit).toPlainText() == report
    finally:
        widget._task = None
        widget.close(); app.processEvents()


def test_runtime_logs_are_explicit_read_only_plain_text(monkeypatch):
    app = _app(monkeypatch)
    from PySide6.QtWidgets import QPlainTextEdit
    from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
    snapshot = SwarmSnapshot("ready", "Ready", "Synthetic runtime.", True,
                             control_plane_online=True, work_status_known=True)
    calls = []
    def logs():
        calls.append("logs")
        return "<b>synthetic private text</b>"
    widget = SwarmRuntimeWidget(SimpleNamespace(ai_models_directory=""), manager=SimpleNamespace(
        snapshot=lambda: snapshot, recent_logs=logs,
    ))
    monkeypatch.setattr(widget, "_run", lambda _label, operation, completed: completed(operation()))
    try:
        assert calls == []
        widget.logs_button.click(); app.processEvents()
        viewer = widget._logs_dialog.findChild(QPlainTextEdit)
        assert viewer.isReadOnly()
        assert viewer.toPlainText() == "<b>synthetic private text</b>"
        assert calls == ["logs"]
    finally:
        if widget._logs_dialog is not None:
            widget._logs_dialog.close()
        widget.close(); app.processEvents()


def test_companion_entry_disconnected_singleton_no_open_time_io(monkeypatch, tmp_path):
    app = _app(monkeypatch)
    from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
    from core.swarm_companion_installation import SwarmCompanionInstallation
    from PySide6.QtCore import QEvent
    calls = []
    snapshot = SwarmSnapshot("not_configured", "Not configured", "Synthetic.", False)
    manager = SimpleNamespace(record_path=tmp_path / "missing.json",
                              snapshot=lambda: calls.append("snapshot") or snapshot)
    widget = SwarmRuntimeWidget(SimpleNamespace(ai_models_directory=""), manager=manager)
    monkeypatch.setattr(SwarmCompanionInstallation, "preview_qualified", lambda *a, **k: calls.append("proof"))
    try:
        before = list(calls)
        assert widget.companion_package_button.isEnabled()
        widget.companion_package_button.click(); app.processEvents()
        first = widget._companion_package_dialog
        assert first is not None and first.reopen_button.isEnabled()
        assert not first.preview_button.isEnabled()
        widget.companion_package_button.click(); app.processEvents()
        assert widget._companion_package_dialog is first and calls == before
        assert not manager.record_path.exists()
        widget._set_busy(True)
        assert not widget.companion_package_button.isEnabled()
        first.close()
        app.sendPostedEvents(None, QEvent.DeferredDelete); app.processEvents()
        assert widget._companion_package_dialog is None
    finally:
        widget.close(); app.processEvents()
