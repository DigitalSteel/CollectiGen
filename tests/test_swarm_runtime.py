import json
import os
from pathlib import Path
import socket
import stat
import subprocess
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from types import SimpleNamespace

import pytest

from core.generation_execution import SwarmCompatibilityError
from core.swarm_runtime import (
    DEFAULT_ENDPOINT, MANAGED_COMMIT, SOURCE_UPDATE_BLOCK_REASON, SwarmRuntimeManager,
)
from core.swarm_source_inventory import capture_source_inventory
import core.swarm_runtime as runtime_module


class ReadyAdapter:
    def __init__(self, endpoint):
        self.endpoint = endpoint

    def probe(self):
        return {
            "healthy": True,
            "version": "0.9.synthetic",
            "server_id": "synthetic-server",
            "backend_ids": ["comfy-0"],
        }


class OfflineAdapter:
    def __init__(self, endpoint):
        self.endpoint = endpoint

    def probe(self):
        raise ConnectionError("synthetic endpoint refused the connection")


class OfflineTransport:
    def __init__(self, endpoint): self.endpoint = endpoint
    def post(self, route, payload):
        raise ConnectionError("synthetic endpoint refused the connection")


class OnlineWithoutBackendTransport:
    def __init__(self, endpoint): self.endpoint = endpoint
    def post(self, route, payload):
        if route == "GetNewSession":
            return {"session_id": "session", "version": "0.9.synthetic", "server_id": "synthetic-server"}
        if route == "GetCurrentStatus":
            return {
                "status": {"waiting_gens": 0, "loading_models": 0, "waiting_backends": 0, "live_gens": 0},
                "backend_status": {"status": "running", "any_loading": False},
            }
        if route == "ListBackends": return {}
        raise AssertionError(route)


class StartingBackendTransport(OnlineWithoutBackendTransport):
    def post(self, route, payload):
        if route == "GetCurrentStatus":
            return {
                "status": {"waiting_gens": 0, "loading_models": 0, "waiting_backends": 1, "live_gens": 0},
                "backend_status": {"status": "loading", "any_loading": True},
            }
        if route == "ListBackends":
            return {"0": {"id": 0, "type": "comfyui_selfstart", "enabled": True, "status": "loading"}}
        return super().post(route, payload)


def swarm_root(tmp_path: Path) -> Path:
    root = tmp_path / "SwarmUI"
    (root / "src").mkdir(parents=True)
    (root / "src" / "SwarmUI.csproj").write_text("<Project />", encoding="utf-8")
    (root / "launch-windows.bat").write_text("@echo off\n", encoding="utf-8")
    return root


def _synthetic_extension(root: Path, name: str, revision: str) -> Path:
    extension = root / "src" / "Extensions" / name
    (extension / ".git" / "refs" / "heads").mkdir(parents=True)
    (extension / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="ascii")
    (extension / ".git" / "refs" / "heads" / "main").write_text(revision + "\n", encoding="ascii")
    return extension


def test_source_candidate_baseline_is_explicit_persisted_and_reviewable_offline(tmp_path):
    root = swarm_root(tmp_path)
    _synthetic_extension(root, "Alpha", "a" * 40)
    record = tmp_path / "swarm.json"
    manager = SwarmRuntimeManager(record, adapter_factory=OfflineAdapter, transport_factory=OfflineTransport)
    inspection = manager.inspect_existing(root, DEFAULT_ENDPOINT, probe=False)
    assert inspection.source_inventory == capture_source_inventory(root)
    manager.adopt(inspection)
    saved = json.loads(record.read_text(encoding="utf-8"))["source_inventory"]
    assert saved == inspection.source_inventory
    before = record.read_bytes()
    _synthetic_extension(root, "Beta", "b" * 40)
    (root / "src" / "Extensions" / "Alpha" / ".git" / "refs" / "heads" / "main").write_text("b" * 40, encoding="ascii")
    reopened = SwarmRuntimeManager(record, adapter_factory=OfflineAdapter, transport_factory=OfflineTransport)
    report = reopened.review_installation()
    assert "Alpha: revision changed" in report and "Beta: added" in report
    assert "Live server: unavailable" in report
    assert record.read_bytes() == before
    (root / "src" / "Extensions" / "Alpha").rename(root / "src" / "Extensions" / "Gone")
    assert "Alpha: removed" in reopened.review_installation()


def test_source_inventory_change_stales_inspection_and_legacy_review_is_unavailable(tmp_path):
    root = swarm_root(tmp_path)
    _synthetic_extension(root, "Alpha", "a" * 40)
    record = tmp_path / "swarm.json"
    manager = SwarmRuntimeManager(record, adapter_factory=OfflineAdapter, transport_factory=OfflineTransport)
    inspection = manager.inspect_existing(root, DEFAULT_ENDPOINT, probe=False)
    _synthetic_extension(root, "Beta", "b" * 40)
    with pytest.raises(RuntimeError, match="changed"):
        manager.adopt(inspection)
    assert not record.exists()
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT, probe=False))
    legacy = json.loads(record.read_text(encoding="utf-8"))
    del legacy["source_inventory"]
    record.write_text(json.dumps(legacy), encoding="utf-8")
    prior = record.read_bytes()
    assert "Saved source candidate baseline: unavailable" in manager.review_installation()
    assert record.read_bytes() == prior


def test_mutated_source_preview_cannot_authorize_a_different_saved_baseline(tmp_path):
    root = swarm_root(tmp_path)
    _synthetic_extension(root, "Alpha", "a" * 40)
    manager = SwarmRuntimeManager(tmp_path / "record.json", adapter_factory=OfflineAdapter,
                                  transport_factory=OfflineTransport)
    inspection = manager.inspect_existing(root, DEFAULT_ENDPOINT, probe=False)
    inspection.source_inventory["extensions"][0]["revision"] = "b" * 40
    with pytest.raises(RuntimeError, match="changed"):
        manager.adopt(inspection)
    assert not manager.record_path.exists()


def git_swarm_root(tmp_path: Path) -> Path:
    root = swarm_root(tmp_path)
    def git(*arguments):
        return subprocess.run(
            ["git", "-C", str(root), *arguments], check=True,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    git("init")
    git("config", "core.autocrlf", "false")
    git("config", "user.email", "tests@localhost")
    git("config", "user.name", "Swarm runtime tests")
    git("add", ".")
    git("commit", "-m", "initial source")
    return root


def test_tracked_source_state_checks_only_tracked_staged_and_unstaged_changes(tmp_path):
    root = git_swarm_root(tmp_path)
    manager = SwarmRuntimeManager(tmp_path / "swarm.json")
    launcher = root / "launch-windows.bat"

    assert manager._tracked_source_state(root) == "clean"
    (root / "untracked-model.safetensors").write_text("ignored", encoding="utf-8")
    assert manager._tracked_source_state(root) == "clean"

    launcher.write_text("@echo staged\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(root), "add", "launch-windows.bat"], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    assert manager._tracked_source_state(root) == "modified"
    subprocess.run(["git", "-C", str(root), "restore", "--source=HEAD", "--worktree", "launch-windows.bat"], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    assert manager._tracked_source_state(root) == "modified"

    subprocess.run(["git", "-C", str(root), "restore", "--source=HEAD", "--staged", "--worktree", "launch-windows.bat"], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    assert manager._tracked_source_state(root) == "clean"
    launcher.write_text("@echo unstaged\n", encoding="utf-8")
    assert manager._tracked_source_state(root) == "modified"


def test_tracked_source_state_requires_the_selected_root_to_own_git_metadata(tmp_path):
    parent = tmp_path / "parent"
    parent.mkdir()
    subprocess.run(["git", "-C", str(parent), "init"], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    nested = swarm_root(parent)
    manager = SwarmRuntimeManager(tmp_path / "swarm.json")

    assert manager._tracked_source_state(tmp_path / "missing") == "unavailable"
    assert manager._tracked_source_state(nested) == "unavailable"
    (nested / ".git").write_text("gitdir: missing", encoding="utf-8")
    assert manager._tracked_source_state(nested) == "unavailable"


def test_tracked_source_state_detects_a_dirty_tracked_submodule(tmp_path):
    root = git_swarm_root(tmp_path)
    child = tmp_path / "child-source"
    child.mkdir()
    subprocess.run(["git", "-C", str(child), "init"], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["git", "-C", str(child), "config", "user.email", "tests@localhost"], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["git", "-C", str(child), "config", "user.name", "Swarm runtime tests"], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    (child / "tracked.txt").write_text("initial", encoding="utf-8")
    subprocess.run(["git", "-C", str(child), "add", "."], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["git", "-C", str(child), "commit", "-m", "child"], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["git", "-C", str(root), "-c", "protocol.file.allow=always", "submodule", "add", str(child), "extensions/child"], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["git", "-C", str(root), "commit", "-am", "add child"], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    (root / "extensions" / "child" / "untracked.txt").write_text("ignored", encoding="utf-8")
    assert SwarmRuntimeManager(tmp_path / "swarm.json")._tracked_source_state(root) == "clean"
    (root / "extensions" / "child" / "tracked.txt").write_text("changed", encoding="utf-8")
    assert SwarmRuntimeManager(tmp_path / "swarm.json")._tracked_source_state(root) == "modified"


@pytest.mark.parametrize("failure", [OSError("blocked"), subprocess.TimeoutExpired(["git"], 10)])
def test_tracked_source_state_fails_closed_on_git_errors(tmp_path, monkeypatch, failure):
    root = git_swarm_root(tmp_path)
    manager = SwarmRuntimeManager(tmp_path / "swarm.json")
    monkeypatch.setattr("core.swarm_runtime.subprocess.run", lambda *_args, **_kwargs: (_ for _ in ()).throw(failure))

    assert manager._tracked_source_state(root) == "unavailable"


def test_tracked_source_state_ignores_inherited_git_repository_overrides(tmp_path, monkeypatch):
    root = git_swarm_root(tmp_path / "selected")
    other = git_swarm_root(tmp_path / "other")
    other_launcher = other / "launch-windows.bat"
    other_launcher.write_text("@echo dirty\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(root), "config", "core.worktree", str(other)], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    monkeypatch.setenv("GIT_DIR", str(other / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(other))

    manager = SwarmRuntimeManager(tmp_path / "swarm.json")
    assert manager._tracked_source_state(root) == "clean"
    assert manager._tracked_source_state(root) == "clean"
    (root / "launch-windows.bat").write_text("@echo dirty\n", encoding="utf-8")
    assert manager._tracked_source_state(root) == "modified"


def test_tracked_source_state_fails_closed_when_git_is_missing_or_rejects_the_probe(tmp_path, monkeypatch):
    root = git_swarm_root(tmp_path)
    manager = SwarmRuntimeManager(tmp_path / "swarm.json")
    monkeypatch.setattr("core.swarm_runtime.shutil.which", lambda _name: None)
    assert manager._tracked_source_state(root) == "unavailable"
    monkeypatch.setattr("core.swarm_runtime.shutil.which", lambda _name: "git")
    monkeypatch.setattr("core.swarm_runtime.subprocess.run", lambda *_args, **_kwargs: SimpleNamespace(returncode=128))
    assert manager._tracked_source_state(root) == "unavailable"


@pytest.mark.parametrize("key", ["filter.synthetic.clean", "filter.synthetic.process"])
def test_tracked_source_state_refuses_configured_conversion_filters(tmp_path, key):
    root = git_swarm_root(tmp_path)
    marker = tmp_path / "filter-ran.txt"
    filter_script = tmp_path / "must-not-run.cmd"
    filter_script.write_text(f'@echo off\r\necho ran > "{marker}"\r\n', encoding="utf-8")
    subprocess.run(["git", "-C", str(root), "config", key, str(filter_script)], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    assert SwarmRuntimeManager(tmp_path / "swarm.json")._tracked_source_state(root) == "unavailable"
    assert not marker.exists()


def test_adoption_persists_clean_source_state_and_refuses_a_changed_checkout(tmp_path):
    root = git_swarm_root(tmp_path)
    manager = SwarmRuntimeManager(
        tmp_path / "swarm.json", adapter_factory=ReadyAdapter, transport_factory=OfflineTransport,
    )
    inspection = manager.inspect_existing(root, DEFAULT_ENDPOINT)
    assert inspection.tracked_source_state == "clean"
    manager.adopt(inspection)
    assert json.loads((tmp_path / "swarm.json").read_text(encoding="utf-8"))["tracked_source_state"] == "clean"

    stale = SwarmRuntimeManager(
        tmp_path / "stale.json", adapter_factory=ReadyAdapter, transport_factory=OfflineTransport,
    )
    stale_inspection = stale.inspect_existing(root, DEFAULT_ENDPOINT)
    (root / "launch-windows.bat").write_text("@echo changed\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="installation changed"):
        stale.adopt(stale_inspection)


def test_existing_install_adoption_records_bounded_ownership_and_disconnects_only_record(tmp_path):
    root = swarm_root(tmp_path)
    record = tmp_path / "state" / "swarm.json"
    manager = SwarmRuntimeManager(
        record, adapter_factory=ReadyAdapter, transport_factory=OfflineTransport,
    )

    inspection = manager.inspect_existing(root, DEFAULT_ENDPOINT)
    assert inspection.recognized and inspection.online
    assert inspection.runtime_version == "0.9.synthetic"
    snapshot = manager.adopt(inspection)

    assert snapshot.state == "ready"
    payload = json.loads(record.read_text(encoding="utf-8"))
    assert payload["ownership"] == "adopted"
    assert "models" in payload["user_owned"]
    assert "generation submission" in payload["managed_fields"]

    manager.disconnect()
    assert not record.exists()
    assert root.exists()
    assert (root / "launch-windows.bat").exists()


def test_stopped_existing_install_is_enrollable_and_health_can_recover(tmp_path):
    root = swarm_root(tmp_path)
    manager = SwarmRuntimeManager(
        tmp_path / "swarm.json", adapter_factory=OfflineAdapter,
        transport_factory=OfflineTransport,
    )
    inspection = manager.inspect_existing(root, DEFAULT_ENDPOINT)
    assert inspection.recognized and not inspection.online
    assert "not running" in inspection.issue
    assert manager.adopt(inspection).state == "offline"

    manager.adapter_factory = ReadyAdapter
    snapshot = manager.refresh_health()
    assert snapshot.state == "ready"
    assert snapshot.backend_ids == ("comfy-0",)


def test_live_control_plane_is_not_reported_offline_while_backend_needs_setup(tmp_path):
    root = swarm_root(tmp_path)
    manager = SwarmRuntimeManager(
        tmp_path / "swarm.json", adapter_factory=OfflineAdapter,
        transport_factory=OnlineWithoutBackendTransport,
    )
    inspection = manager.inspect_existing(root, DEFAULT_ENDPOINT)
    assert inspection.control_plane_online
    assert inspection.backend_state == "needs_attention"
    assert "online" in inspection.issue
    snapshot = manager.adopt(inspection)
    assert snapshot.state == "needs_attention"
    assert snapshot.control_plane_online
    assert "finish backend setup" in snapshot.detail


def test_starting_backend_is_reported_as_starting_and_can_recover(tmp_path):
    root = swarm_root(tmp_path)
    manager = SwarmRuntimeManager(
        tmp_path / "swarm.json", adapter_factory=OfflineAdapter,
        transport_factory=StartingBackendTransport,
    )
    snapshot = manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))
    assert snapshot.state == "starting"
    assert snapshot.control_plane_online
    manager.adapter_factory = ReadyAdapter
    assert manager.refresh_health().state == "ready"


def test_install_inspection_rejects_non_swarm_folder_and_non_loopback_endpoint(tmp_path):
    manager = SwarmRuntimeManager(
        tmp_path / "swarm.json", adapter_factory=ReadyAdapter, transport_factory=OfflineTransport,
    )
    inspection = manager.inspect_existing(tmp_path, DEFAULT_ENDPOINT)
    assert not inspection.recognized
    with pytest.raises(ValueError, match="loopback"):
        manager.inspect_existing(swarm_root(tmp_path), "http://example.com:7801")


def test_invalid_management_record_is_not_silently_treated_as_unconfigured(tmp_path):
    record = tmp_path / "swarm.json"
    record.write_text("{not valid", encoding="utf-8")
    manager = SwarmRuntimeManager(record)
    snapshot = manager.snapshot()
    assert snapshot.state == "needs_attention"
    assert snapshot.configured
    assert record.read_text(encoding="utf-8") == "{not valid"


@pytest.mark.parametrize("record_bytes", [
    b'{"schema_version":1,"ownership":"adopted","endpoint":"http://localhost:7801","endpoint":"http://localhost:7802"}',
    b" " * (1024 * 1024 + 1),
], ids=["duplicate-endpoint", "oversize"])
def test_saved_connection_holds_ambiguous_or_oversize_records(tmp_path, record_bytes):
    record = tmp_path / "swarm.json"
    record.write_bytes(record_bytes)
    snapshot = SwarmRuntimeManager(record).snapshot()
    assert snapshot.configured and snapshot.state == "needs_attention"
    assert not snapshot.ownership and not snapshot.control_plane_online
    assert record.read_bytes() == record_bytes


def test_saved_connection_refuses_redirected_record_before_open(tmp_path, monkeypatch):
    from core import training_source_io

    record = tmp_path / "swarm.json"
    record.write_bytes(b"{}")
    original = training_source_io._redirected
    monkeypatch.setattr(training_source_io, "_redirected",
                        lambda path: path == record or original(path))
    snapshot = SwarmRuntimeManager(record).snapshot()
    assert snapshot.state == "needs_attention" and not snapshot.ownership
    assert "redirected source path" in snapshot.detail
    assert record.read_bytes() == b"{}"


def test_checked_adopted_connection_needs_exact_saved_health(tmp_path):
    manager = SwarmRuntimeManager(
        tmp_path / "Manager/swarm_runtime.json",
        adapter_factory=ReadyAdapter, transport_factory=OfflineTransport,
    )
    root = swarm_root(tmp_path)
    manager.adopt(manager.inspect_existing(root, "http://localhost:7803", probe=False))
    assert manager.checked_adopted_connection() is None

    manager.refresh_health()
    assert manager.checked_adopted_connection() == ("http://127.0.0.1:7803", "synthetic-server")
    original = manager.record_path.read_bytes()
    for change in ({"lifecycle_pending": "restart"}, {"server_id": ""}, {"backend_ids": []},
                   {"compatibility_state": "unknown"}, {"ownership": "managed"}):
        record = json.loads(original)
        record.update(change)
        altered = json.dumps(record).encode()
        manager.record_path.write_bytes(altered)
        assert manager.checked_adopted_connection() is None
        assert manager.record_path.read_bytes() == altered


def test_update_check_remains_discovery_only_and_source_update_is_blocked(tmp_path):
    root = swarm_root(tmp_path)

    class Transport:
        calls = []
        def __init__(self, endpoint): self.endpoint = endpoint
        def post(self, route, payload):
            self.calls.append((route, payload))
            if route == "GetNewSession":
                return {"session_id": "session", "server_id": "synthetic-server"}
            if route == "GetGlobalStatus":
                return {"status": {"waiting_gens": 0, "loading_models": 0, "waiting_backends": 0, "live_gens": 0}}
            if route == "CheckForUpdates":
                return {"server": {"count": 2, "preview": ["core", "ui"]}, "extensions": {}, "backends": {}}
            raise AssertionError(route)

    manager = SwarmRuntimeManager(
        tmp_path / "swarm.json", adapter_factory=ReadyAdapter,
        transport_factory=Transport,
    )
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))
    snapshot = manager.check_updates()
    assert snapshot.update_available
    assert snapshot.state == "update_available"
    assert snapshot.headline == "Update available"
    assert "2 SwarmUI update changes" in snapshot.update_summary
    before = (tmp_path / "swarm.json").read_bytes()
    calls = tuple(Transport.calls)
    with pytest.raises(RuntimeError, match="source updates are paused") as error:
        manager.apply_reported_update()
    assert str(error.value) == SOURCE_UPDATE_BLOCK_REASON
    assert (tmp_path / "swarm.json").read_bytes() == before
    assert tuple(Transport.calls) == calls


@pytest.mark.parametrize("source_state", ["clean", "modified", "unavailable"])
@pytest.mark.parametrize("managed", [False, True])
def test_update_block_ignores_source_state_ownership_and_forged_recovery_fields(
    tmp_path, monkeypatch, source_state, managed,
):
    root = swarm_root(tmp_path)

    class Transport:
        calls = []
        def __init__(self, endpoint): self.endpoint = endpoint
        def post(self, route, payload):
            self.calls.append((route, payload))
            if route == "GetNewSession":
                return {"session_id": "session", "server_id": "synthetic-server"}
            if route == "CheckForUpdates": return {"server_updates_count": 1}
            if route == "GetGlobalStatus":
                return {"status": {"waiting_gens": 0, "loading_models": 0, "waiting_backends": 0, "live_gens": 0}}
            raise AssertionError(route)

    manager = SwarmRuntimeManager(
        tmp_path / "swarm.json", adapter_factory=ReadyAdapter, transport_factory=Transport,
    )
    monkeypatch.setattr(manager, "_tracked_source_state", lambda _root: source_state)
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT), managed=managed)
    manager.check_updates()
    record = tmp_path / "swarm.json"
    forged = json.loads(record.read_text(encoding="utf-8"))
    forged.update(full_installation_backup_verified=True, rollback_available=True,
                  pinned_update_target="forged", source_update_authorized=True)
    record.write_text(json.dumps(forged), encoding="utf-8")
    before = record.read_bytes()
    calls = tuple(Transport.calls)
    with pytest.raises(RuntimeError, match="source updates are paused"):
        manager.apply_reported_update()
    with pytest.raises(RuntimeError, match="source updates are paused"):
        manager._request_lifecycle(forged, "update")
    assert record.read_bytes() == before
    assert tuple(Transport.calls) == calls
    assert "lifecycle_pending" not in json.loads(before)


@pytest.mark.parametrize("change", ["disconnect", "endpoint", "replacement"])
def test_update_discovery_keeps_a_changed_or_disconnected_record(tmp_path, change):
    root = swarm_root(tmp_path)
    record_path = tmp_path / "swarm.json"
    retained = {}
    class Transport:
        def __init__(self, _endpoint): pass
        def post(self, route, _payload):
            if route == "GetNewSession": return {"session_id": "synthetic"}
            if route == "CheckForUpdates":
                if change == "disconnect":
                    manager.disconnect()
                    retained["bytes"] = None
                elif change == "endpoint":
                    manager.change_endpoint("http://127.0.0.1:7901")
                    retained["bytes"] = record_path.read_bytes()
                else:
                    import os
                    before_stat = record_path.stat()
                    replacement = tmp_path / "replacement.json"
                    replacement.write_bytes(record_path.read_bytes())
                    os.utime(replacement, ns=(before_stat.st_atime_ns, before_stat.st_mtime_ns + 1_000_000_000))
                    replacement.replace(record_path)
                    retained["bytes"] = record_path.read_bytes()
                return {"server_updates_count": 1}
            if route == "GetGlobalStatus":
                return {"status": {"waiting_gens": 0, "loading_models": 0, "waiting_backends": 0, "live_gens": 0}}
            pytest.fail(f"Unexpected update mutation: {route}")
    manager = SwarmRuntimeManager(record_path, adapter_factory=ReadyAdapter, transport_factory=Transport)
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))
    with pytest.raises(RuntimeError, match="saved connection changed"):
        manager.check_updates()
    assert (record_path.read_bytes() if record_path.exists() else None) == retained["bytes"]


def test_update_check_keeps_legacy_flat_response_compatibility(tmp_path):
    root = swarm_root(tmp_path)

    class LegacyTransport:
        def __init__(self, endpoint): self.endpoint = endpoint
        def post(self, route, payload):
            if route == "GetNewSession": return {"session_id": "session"}
            if route == "GetGlobalStatus": return {"status": {}}
            if route == "CheckForUpdates":
                return {"server_updates_count": 1, "server_updates_preview": ["legacy"]}
            raise AssertionError(route)

    manager = SwarmRuntimeManager(
        tmp_path / "swarm.json", adapter_factory=ReadyAdapter,
        transport_factory=LegacyTransport,
    )
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))
    snapshot = manager.check_updates()
    assert snapshot.update_available
    assert snapshot.state == "update_available"
    assert "1 SwarmUI update change available: legacy" in snapshot.update_summary


def test_review_installation_is_bounded_read_only_and_excludes_unknown_backend_data(tmp_path):
    root = swarm_root(tmp_path)

    class Transport:
        calls = []
        def __init__(self, endpoint): self.endpoint = endpoint
        def post(self, route, payload):
            self.calls.append((route, payload))
            if route == "GetNewSession": return {"session_id": "session", "server_id": "synthetic-server", "version": "1.2.3"}
            if route == "ListServerSettings":
                return {"settings": {"paths": {"value": {
                    "modelroot": {"value": "E:/Two  Spaces/models"},
                    "outputpath": {"value": "E:/outputs"},
                    "datapath": {"value": "E:/data"},
                    "token": {"value": "secret"},
                }}}}
            if route == "ListBackends":
                return {
                    f"backend-{index}": {
                        "id": f"backend-{index}", "type": "comfyui_selfstart",
                        "status": "idle", "enabled": True,
                        "settings": {"token": "secret"}, "current_model": "private-model",
                        "unknown": "do-not-report",
                    } for index in range(120)
                }
            raise AssertionError(route)

    record = tmp_path / "swarm.json"
    manager = SwarmRuntimeManager(record, adapter_factory=ReadyAdapter, transport_factory=Transport)
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))
    before = record.read_text(encoding="utf-8")
    report = manager.review_installation()

    assert "Live server: connected" in report
    assert "Backend backend-0: type comfyui_selfstart; status idle; enabled yes; can load models unavailable; features unavailable." in report
    assert "backend-99" in report and "backend-100" not in report
    assert "secret" not in report and "private-model" not in report and "do-not-report" not in report
    assert "Live runtime version: 1.2.3" in report
    assert "Configured model path: E:/Two  Spaces/models" in report and "Configured output path: E:/outputs" in report
    assert "secret" not in report and str(root / "Models") not in report
    assert len(report) <= 80_000
    assert record.read_text(encoding="utf-8") == before
    assert all(route not in {"UpdateAndRestart", "ShutdownServer", "CheckForUpdates"} for route, _payload in Transport.calls)


@pytest.mark.parametrize("mode", ["valid", "valid-paths", "valid-paths-settings", "absent", "wrong-server", "stale", "changed-record"])
def test_optional_companion_review_preserves_stock_report_record_and_stale_guard(tmp_path, mode):
    from datetime import datetime, timedelta, timezone
    from core.swarm_companion_inventory import API_PIN, COMPANION_VERSION, PATH_PROVENANCE, ROUTE, SCHEMA

    server_id = "eb87b951-6cd0-49fc-ae52-a4bf9b0883a1"
    record = tmp_path / "swarm.json"

    class Adapter(ReadyAdapter):
        def probe(self):
            return {**super().probe(), "server_id": server_id}

    class Transport:
        calls = []
        def __init__(self, endpoint): self.endpoint = endpoint
        def post(self, route, payload, **limits):
            self.calls.append(route)
            if route == "GetNewSession":
                return {"session_id": "session", "server_id": server_id, "version": "synthetic"}
            if route == ROUTE:
                assert limits == {"timeout": 2, "max_bytes": 65536}
                if mode == "absent": raise RuntimeError("not installed")
                now = datetime.now(timezone.utc)
                if mode == "changed-record":
                    saved = json.loads(record.read_text(encoding="utf-8"))
                    saved["server_id"] = "another-server"
                    record.write_text(json.dumps(saved), encoding="utf-8")
                return {
                    "schema": SCHEMA, "companion_version": COMPANION_VERSION, "api_pin": API_PIN,
                    "nonce": payload["nonce"], "server_id": server_id if mode != "wrong-server" else "different",
                    "captured_at": (now - timedelta(minutes=2) if mode == "stale" else now).isoformat(),
                    "process": {"pid": 123, "started_at": (now - timedelta(hours=1)).isoformat()},
                    "paths": {key: {"value": f"D:/Synthetic/Effective/{key}" if mode.startswith("valid-paths") else None,
                                    "provenance": PATH_PROVENANCE}
                              for key in ("data", "settings", "backends")},
                    "extensions": [], "backends": [], "source_identity": None,
                }
            if route == "ListBackends": return {"0": {"id": 0, "type": "synthetic", "status": "idle"}}
            if route == "ListServerSettings" and mode == "valid-paths-settings":
                return {"settings": {"paths": {"value": {key: {"value": "D:/Synthetic/Configured"}
                    for key in ("modelroot", "outputpath", "datapath")}}}}
            raise RuntimeError("stock metric unavailable")

    manager = SwarmRuntimeManager(record, adapter_factory=Adapter, transport_factory=Transport)
    manager.adopt(manager.inspect_existing(swarm_root(tmp_path), DEFAULT_ENDPOINT))
    before = record.read_bytes()
    report = manager.review_installation()
    if mode == "changed-record":
        assert report == "Installation review unavailable. The saved connection changed; review the connection again."
    else:
        assert record.read_bytes() == before
        assert "Live server: connected" in report and "Backend 0: type synthetic" in report
        assert "Stock API process ID: unavailable" in report
        if mode.startswith("valid"):
            assert "Companion process: PID 123" in report
            if mode.startswith("valid-paths"):
                for key in ("data", "settings", "backends"):
                    assert f"Effective runtime {key} path: D:/Synthetic/Effective/{key}" in report
                assert "Actual startup settings path: unavailable" not in report
                assert "Original launch arguments and initial path resolution: unverified" in report
                assert "not a backup target" in report
                assert "native backend versions: unavailable" in report
                if mode == "valid-paths-settings":
                    assert "Configured DataPath setting: D:/Synthetic/Configured" in report
        else:
            assert "Optional runtime companion: unavailable" in report
            assert "Companion process:" not in report
    assert Transport.calls.count(ROUTE) == 1
    assert not set(Transport.calls) & {"ShutdownServer", "UpdateAndRestart", "CheckForUpdates"}


def test_review_installation_projects_only_documented_resource_and_work_metrics(tmp_path):
    root = swarm_root(tmp_path)

    class Transport:
        calls = []
        def __init__(self, endpoint): self.endpoint = endpoint
        def post(self, route, payload):
            self.calls.append((route, payload))
            if route == "GetNewSession":
                return {"session_id": "session", "server_id": "synthetic-server", "pid": 9999}
            if route == "GetServerResourceInfo":
                return {
                    "cpu": {"usage": 12.5, "cores": 16, "private": "do-not-report"},
                    "system_ram": {"total": 1000, "used": 400, "free": 600, "secret": "do-not-report"},
                    "gpus": {str(index): {
                        "id": index, "name": "private GPU", "temperature": 60,
                        "utilization_gpu": 25, "utilization_memory": 50,
                        "total_memory": 100, "used_memory": 40, "free_memory": 60,
                    } for index in range(21)},
                }
            if route == "GetGlobalStatus":
                return {"status": {"waiting_gens": 1, "loading_models": 2, "waiting_backends": 3, "live_gens": 4}, "private": "do-not-report"}
            if route == "ListServerSettings": return {"settings": {}}
            if route == "ListBackends": return {}
            raise AssertionError(route)

    record = tmp_path / "swarm.json"
    manager = SwarmRuntimeManager(record, adapter_factory=ReadyAdapter, transport_factory=Transport)
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))
    before = record.read_text(encoding="utf-8")
    report = manager.review_installation()

    assert "Process CPU usage ratio: 12.5; host cores: 16." in report
    assert "Host RAM: total 1000 B; used 400 B; free 600 B." in report
    assert "GPU 1: VRAM total 100 B; used 40 B; free 60 B; temperature 60 C; GPU use 25%; memory use 50%." in report
    assert "GPU 20:" in report and "GPU 21:" not in report and "GPU list truncated at 20 entries" in report
    assert "Fresh server-wide work: waiting_gens 1; loading_models 2; waiting_backends 3; live_gens 4." in report
    assert "Stock API process ID: unavailable" in report and "Stock API source fingerprint: unavailable" in report
    assert "Configured DataPath setting: unavailable (not proof of active startup paths)" in report
    assert "Original launch arguments and initial path resolution: unverified" in report
    assert "private" not in report and "do-not-report" not in report and "9999" not in report
    assert record.read_text(encoding="utf-8") == before
    assert {route for route, _payload in Transport.calls} == {
        "GetNewSession", "GetServerResourceInfo", "GetGlobalStatus", "ListServerSettings", "ListBackends",
    }


def test_review_installation_rejects_invalid_resource_metrics_without_hiding_other_sections(tmp_path):
    root = swarm_root(tmp_path)

    class Transport:
        def __init__(self, endpoint): self.endpoint = endpoint
        def post(self, route, payload):
            if route == "GetNewSession": return {"session_id": "session", "server_id": "synthetic-server"}
            if route == "GetServerResourceInfo":
                return {
                    "cpu": {"usage": float("nan"), "cores": 1 << 100},
                    "system_ram": {"total": 1 << 100, "used": 11, "free": -1},
                    "gpus": {"bad": {
                        "temperature": -1, "utilization_gpu": 101, "utilization_memory": float("inf"),
                        "total_memory": 1 << 100, "used_memory": 11, "free_memory": -1,
                    }},
                }
            if route == "GetGlobalStatus": return {"status": {"waiting_gens": 0, "loading_models": 0, "waiting_backends": 0, "live_gens": 0}}
            if route == "ListServerSettings": return {"settings": {}}
            if route == "ListBackends": return {}
            raise AssertionError(route)

    manager = SwarmRuntimeManager(tmp_path / "swarm.json", adapter_factory=ReadyAdapter, transport_factory=Transport)
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))
    report = manager.review_installation()

    assert "Process CPU and host cores: unavailable." in report
    assert "Host RAM: unavailable." in report
    assert "GPU 1: unavailable." in report
    assert "Fresh server-wide work: waiting_gens 0; loading_models 0; waiting_backends 0; live_gens 0." in report
    assert "Backends (up to 100): unavailable." in report


def test_review_installation_handles_offline_identity_change_and_record_race_without_mutation(tmp_path):
    root = swarm_root(tmp_path)
    record = tmp_path / "swarm.json"

    class OfflineTransport:
        def __init__(self, endpoint): self.endpoint = endpoint
        def post(self, route, payload): raise ConnectionError("offline secret")

    manager = SwarmRuntimeManager(record, adapter_factory=ReadyAdapter, transport_factory=OfflineTransport)
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))
    before = record.read_text(encoding="utf-8")
    report = manager.review_installation()
    assert "Live server: unavailable." in report and "offline secret" not in report
    assert record.read_text(encoding="utf-8") == before

    class ChangedIdentityTransport:
        calls = []
        def __init__(self, endpoint): self.endpoint = endpoint
        def post(self, route, payload):
            self.calls.append(route)
            if route == "GetNewSession": return {"session_id": "session", "server_id": "different"}
            raise AssertionError(route)

    manager.transport_factory = ChangedIdentityTransport
    assert "Live server: unavailable." in manager.review_installation()
    assert ChangedIdentityTransport.calls == ["GetNewSession"]

    class RaceTransport:
        def __init__(self, endpoint): self.endpoint = endpoint
        def post(self, route, payload):
            if route == "GetNewSession": return {"session_id": "session", "server_id": "synthetic-server"}
            if route == "ListBackends":
                payload = json.loads(record.read_text(encoding="utf-8"))
                payload["last_health_issue"] = "changed during review"
                record.write_text(json.dumps(payload), encoding="utf-8")
                return {}
            raise AssertionError(route)

    manager.transport_factory = RaceTransport
    assert manager.review_installation().startswith("Installation review unavailable. The saved connection changed")


def test_review_installation_lists_only_bounded_local_extension_folder_names_offline(tmp_path):
    root = swarm_root(tmp_path)
    extensions = root / "src" / "Extensions"
    for index in range(101):
        (extensions / f"Extension{index:03}").mkdir(parents=True, exist_ok=True)

    manager = SwarmRuntimeManager(
        tmp_path / "swarm.json", adapter_factory=ReadyAdapter, transport_factory=OfflineTransport,
    )
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))
    report = manager.review_installation()

    assert "Extension inventory (up to 100 folders):" in report
    assert "Extension000" in report and "Extension099" in report and "Extension100" not in report
    assert "(truncated)" in report
    assert "Live server: unavailable." in report


def test_extension_inventory_reports_a_zero_folder_scan_cap(tmp_path):
    root = swarm_root(tmp_path)
    extensions = root / "src" / "Extensions"
    extensions.mkdir(parents=True)
    for index in range(1001):
        (extensions / f"file{index:04}").write_text("x", encoding="utf-8")

    result = SwarmRuntimeManager(tmp_path / "swarm.json")._review_extension_folders(root)
    assert result.startswith("unavailable (directory scan capped at 1000 entries")


def test_extension_inventory_rejects_a_redirected_root_and_review_sections_fail_independently(tmp_path, monkeypatch):
    root = swarm_root(tmp_path)
    manager = SwarmRuntimeManager(tmp_path / "swarm.json")
    original_lstat = Path.lstat
    monkeypatch.setattr(Path, "lstat", lambda path: SimpleNamespace(st_mode=stat.S_IFLNK, st_file_attributes=0) if path == root else original_lstat(path))
    assert manager._review_extension_folders(root).startswith("unavailable")

    class Transport:
        def __init__(self, endpoint): self.endpoint = endpoint
        def post(self, route, payload):
            if route == "GetNewSession": return {"session_id": "session", "server_id": "synthetic-server"}
            if route == "ListServerSettings": return {"settings": {}}
            if route == "ListBackends": raise PermissionError("do not report")
            raise AssertionError(route)

    monkeypatch.undo()
    manager = SwarmRuntimeManager(tmp_path / "swarm.json", adapter_factory=ReadyAdapter, transport_factory=Transport)
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))
    report = manager.review_installation()
    assert "Live server: connected" in report
    assert "Settings next action:" in report and "Backend next action:" in report
    assert "do not report" not in report


def test_review_installation_marks_the_overall_report_cap(tmp_path, monkeypatch):
    root = swarm_root(tmp_path)

    class Transport:
        def __init__(self, endpoint): self.endpoint = endpoint
        def post(self, route, payload):
            if route == "GetNewSession": return {"session_id": "session", "server_id": "synthetic-server"}
            if route == "ListServerSettings": return {"settings": {}}
            if route == "ListBackends": return {str(index): {"id": index, "type": "x", "status": "x", "enabled": True, "features": ["x"]} for index in range(100)}
            raise AssertionError(route)

    manager = SwarmRuntimeManager(tmp_path / "swarm.json", adapter_factory=ReadyAdapter, transport_factory=Transport)
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))
    monkeypatch.setattr(manager, "_review_scalar", lambda _value: "x" * 512)
    monkeypatch.setattr(manager, "_review_backend_scalar", lambda _value: "x" * 512)
    report = manager.review_installation()
    assert len(report) <= 80_000 and report.endswith("[Report truncated at 80000 characters.]")


def test_deployment_preview_is_pinned_and_does_not_create_or_download(tmp_path, monkeypatch):
    monkeypatch.setattr("core.swarm_runtime.shutil.which", lambda name: f"C:/{name}.exe")
    target = tmp_path / "SwarmUI"
    manager = SwarmRuntimeManager(tmp_path / "swarm.json")
    preview = manager.deployment_preview(target, tmp_path / "models")

    assert preview.ready
    assert len(preview.commit) == 40
    assert preview.release
    assert not target.exists()


def test_managed_preparation_clones_pinned_release_and_verifies_exact_commit(tmp_path, monkeypatch):
    monkeypatch.setattr("core.swarm_runtime.shutil.which", lambda name: f"C:/{name}.exe")
    calls = []

    def run(arguments, **kwargs):
        calls.append(tuple(arguments))
        if arguments[1] == "clone":
            target = Path(arguments[-1])
            (target / "src").mkdir(parents=True)
            (target / "src" / "SwarmUI.csproj").write_text("<Project />", encoding="utf-8")
            (target / "launch-windows.bat").write_text("@echo off\n", encoding="utf-8")
            return SimpleNamespace(stdout="")
        return SimpleNamespace(stdout=MANAGED_COMMIT + "\n")

    monkeypatch.setattr("core.swarm_runtime.subprocess.run", run)
    target = tmp_path / "SwarmUI"
    manager = SwarmRuntimeManager(
        tmp_path / "swarm.json", adapter_factory=OfflineAdapter,
    )
    preview = manager.deployment_preview(target, tmp_path / "models")
    inspection = manager.prepare_managed_install(preview)

    assert inspection.recognized
    assert calls[0][1:6] == ("clone", "--branch", preview.release, "--depth", "1")
    assert calls[1][1:4] == ("-C", str(target), "rev-parse")


def test_launch_command_is_bounded_to_reviewed_windows_launcher(tmp_path):
    root = swarm_root(tmp_path)
    manager = SwarmRuntimeManager(
        tmp_path / "swarm.json", adapter_factory=ReadyAdapter, transport_factory=OfflineTransport,
    )
    manager.adopt(manager.inspect_existing(root, "http://localhost:7812"))
    launcher, arguments, working = manager.launch_command()
    assert Path(launcher) == root / "launch-windows.bat"
    assert arguments == ("--launch_mode", "none", "--host", "127.0.0.1", "--port", "7812")
    assert Path(working) == root

    (root / "launch-windows.bat").write_text("@echo changed\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="changed after enrollment"):
        manager.launch_command()


def _offline_start_manager(tmp_path, endpoint=DEFAULT_ENDPOINT, *, record_name="swarm.json", root=None):
    root = root or swarm_root(tmp_path)
    manager = SwarmRuntimeManager(
        tmp_path / record_name, adapter_factory=OfflineAdapter, transport_factory=OfflineTransport,
    )
    manager.adopt(manager.inspect_existing(root, endpoint, probe=False))
    return manager, root


class _SyntheticLauncher:
    def __init__(self, pid):
        self.pid = pid
        self.returncode = None
        self.killed = False
    def poll(self): return self.returncode
    def kill(self): self.killed = True; raise AssertionError("No implicit kill")
    def terminate(self): self.killed = True; raise AssertionError("No implicit termination")


def test_start_retains_one_launcher_across_managers_timeout_and_exit_retry(tmp_path, monkeypatch):
    manager, root = _offline_start_manager(tmp_path)
    launched = []; checked = []
    monkeypatch.setattr(runtime_module, "_loopback_port_available", checked.append)
    def popen(command, **kwargs):
        process = _SyntheticLauncher(1000 + len(launched))
        launched.append((command, kwargs, process))
        return process
    monkeypatch.setattr(runtime_module.subprocess, "Popen", popen)
    first = manager.start_runtime()
    assert first.running and first.pid == 1000 and first.returncode is None
    assert checked == [DEFAULT_ENDPOINT] and len(launched) == 1
    assert launched[0][0][:3] == ["cmd.exe", "/d", "/c"]
    assert launched[0][1]["cwd"] == str(root)
    assert launched[0][1]["executable"].casefold().endswith(r"system32\cmd.exe")
    reopened = SwarmRuntimeManager(manager.record_path, adapter_factory=OfflineAdapter, transport_factory=OfflineTransport)
    assert reopened.start_runtime() == first and len(launched) == 1
    assert reopened.snapshot().state == "starting"
    assert reopened.startup_status().pid == 1000
    launched[0][2].returncode = 7
    assert not reopened.startup_status().running and reopened.startup_status().returncode == 7
    assert reopened.snapshot().state == "offline"
    second = reopened.start_runtime()
    assert second.running and second.pid == 1001 and len(launched) == 2
    assert not launched[0][2].killed


def test_restarted_launcher_from_other_record_supersedes_old_exited_handle(tmp_path, monkeypatch):
    first, root = _offline_start_manager(tmp_path)
    second, _ = _offline_start_manager(tmp_path, record_name="other.json", root=root)
    launched = []
    monkeypatch.setattr(runtime_module, "_loopback_port_available", lambda _endpoint: None)
    monkeypatch.setattr(runtime_module.subprocess, "Popen", lambda *_args, **_kwargs:
                        launched.append(_SyntheticLauncher(4000 + len(launched))) or launched[-1])
    assert first.start_runtime().pid == 4000
    launched[0].returncode = 0
    assert second.start_runtime().pid == 4001
    assert first.startup_status().pid == 4001
    assert first.start_runtime().pid == 4001
    assert len(launched) == 2


def test_start_shared_install_root_concurrency_and_new_install_binding(tmp_path, monkeypatch):
    manager, root = _offline_start_manager(tmp_path)
    other, _ = _offline_start_manager(tmp_path, record_name="other.json", root=root)
    entered, release = Event(), Event()
    checked = []
    def port_check(endpoint):
        checked.append(endpoint)
        entered.set()
        assert release.wait(5)
    monkeypatch.setattr(runtime_module, "_loopback_port_available", port_check)
    launched = []
    monkeypatch.setattr(runtime_module.subprocess, "Popen", lambda *_args, **_kwargs:
                        launched.append(_SyntheticLauncher(2111)) or launched[-1])
    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(manager.start_runtime)
        assert entered.wait(5)
        second = executor.submit(other.start_runtime)
        release.set()
        assert first.result(timeout=5).pid == 2111
        assert second.result(timeout=5).pid == 2111
    assert len(launched) == 1 and len(checked) == 1
    # A different reviewed install no longer inherits the old record's launcher.
    new_root = swarm_root(tmp_path / "new-root")
    manager.adopt(manager.inspect_existing(new_root, DEFAULT_ENDPOINT, probe=False))
    assert manager.startup_status().pid is None


def test_start_retains_previous_endpoint_handle_without_claiming_new_endpoint(tmp_path, monkeypatch):
    manager, _root = _offline_start_manager(tmp_path)
    launched = []
    monkeypatch.setattr(runtime_module, "_loopback_port_available", lambda _endpoint: None)
    monkeypatch.setattr(runtime_module.subprocess, "Popen", lambda *_args, **_kwargs:
                        launched.append(_SyntheticLauncher(2555)) or launched[-1])
    assert manager.start_runtime().running
    manager.change_endpoint("http://127.0.0.1:7999")
    status = manager.startup_status()
    assert status.running and status.pid == 2555 and DEFAULT_ENDPOINT in status.detail
    snapshot = manager.snapshot()
    assert snapshot.state == "needs_attention" and "previous endpoint" in snapshot.detail
    assert manager.start_runtime() == status and len(launched) == 1
    def uncertain(): raise OSError("Synthetic poll fault")
    launched[0].poll = uncertain
    status = manager.startup_status()
    assert status.running and "uncertain" in status.detail
    assert "uncertain" in manager.snapshot().detail
    assert manager.start_runtime() == status and len(launched) == 1
    manager.disconnect()
    assert manager.startup_status().pid is None


def test_start_rejects_port_and_enrollment_or_launcher_change_before_spawn(tmp_path, monkeypatch):
    manager, root = _offline_start_manager(tmp_path)
    calls = []
    monkeypatch.setattr(runtime_module.subprocess, "Popen", lambda *_args, **_kwargs:
                        calls.append(True) or _SyntheticLauncher(3000))
    def occupied(_endpoint):
        raise RuntimeError("The selected loopback port is occupied or unavailable")
    monkeypatch.setattr(runtime_module, "_loopback_port_available", occupied)
    with pytest.raises(RuntimeError, match="occupied"):
        manager.start_runtime()
    assert not calls
    def change_record(_endpoint):
        manager.change_endpoint("http://127.0.0.1:7999")
    monkeypatch.setattr(runtime_module, "_loopback_port_available", change_record)
    with pytest.raises(RuntimeError, match="enrollment changed"):
        manager.start_runtime()
    assert not calls
    def change_launcher(_endpoint):
        (root / "launch-windows.bat").write_text("@echo changed\n", encoding="utf-8")
    monkeypatch.setattr(runtime_module, "_loopback_port_available", change_launcher)
    with pytest.raises(RuntimeError, match="launcher changed"):
        manager.start_runtime()
    assert not calls


def test_start_refuses_enrollment_change_during_fresh_health(tmp_path, monkeypatch):
    manager, _root = _offline_start_manager(tmp_path)
    launched = []
    def changed_health():
        manager.change_endpoint("http://127.0.0.1:7998")
        return manager.snapshot()
    monkeypatch.setattr(manager, "refresh_health", changed_health)
    monkeypatch.setattr(runtime_module, "_loopback_port_available", lambda _endpoint:
                        pytest.fail("Stale enrollment must fail before port review"))
    monkeypatch.setattr(runtime_module.subprocess, "Popen", lambda *_args, **_kwargs:
                        launched.append(True) or _SyntheticLauncher(3111))
    with pytest.raises(RuntimeError, match="enrollment changed"):
        manager.start_runtime()
    assert not launched


@pytest.mark.parametrize("endpoint,expected_host,family", [
    ("http://127.0.0.1:7817", "127.0.0.1", socket.AF_INET),
    ("http://[::1]:7818", "::1", socket.AF_INET6),
])
def test_loopback_port_probe_binds_exact_family_and_rejects_occupied_or_unknown(
    endpoint, expected_host, family, monkeypatch,
):
    sockets = []
    class Socket:
        def __init__(self, requested, kind):
            assert requested == family and kind == socket.SOCK_STREAM
            self.bound = None; self.exclusive = False; sockets.append(self)
        def __enter__(self): return self
        def __exit__(self, *_args): pass
        def setsockopt(self, level, option, value):
            assert level == socket.SOL_SOCKET and option == socket.SO_EXCLUSIVEADDRUSE and value == 1
            self.exclusive = True
        def bind(self, address):
            self.bound = address
            if len(sockets) > 1: raise OSError("Synthetic occupied or unknown port")
    monkeypatch.setattr(runtime_module.socket, "socket", Socket)
    runtime_module._loopback_port_available(endpoint)
    assert sockets[0].bound[:2] == (expected_host, int(endpoint.rsplit(":", 1)[-1]))
    assert sockets[0].exclusive
    with pytest.raises(RuntimeError, match="occupied or unavailable"):
        runtime_module._loopback_port_available(endpoint)


def test_ipv6_launch_command_keeps_ipv6_host_and_online_never_launches(tmp_path, monkeypatch):
    manager, _root = _offline_start_manager(tmp_path, endpoint="http://[::1]:7819")
    assert manager.launch_command()[1] == ("--launch_mode", "none", "--host", "::1", "--port", "7819")
    online = SwarmRuntimeManager(manager.record_path, adapter_factory=ReadyAdapter,
                                 transport_factory=OnlineWithoutBackendTransport)
    monkeypatch.setattr(runtime_module.subprocess, "Popen", lambda *_args, **_kwargs:
                        pytest.fail("An already reachable server must not be launched"))
    status = online.start_runtime()
    assert not status.running and status.pid is None and "already reachable" in status.detail


@pytest.mark.parametrize("family,host", [(socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")])
def test_real_loopback_bind_refuses_occupied_fixture_and_accepts_released_port(family, host):
    # This inert local fixture sends no traffic and is not a SwarmUI server.
    with socket.socket(family, socket.SOCK_STREAM) as occupied:
        occupied.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        occupied.bind((host, 0))
        port = occupied.getsockname()[1]
        endpoint = f"http://[{host}]:{port}" if family == socket.AF_INET6 else f"http://{host}:{port}"
        with pytest.raises(RuntimeError, match="occupied or unavailable"):
            runtime_module._loopback_port_available(endpoint)
    runtime_module._loopback_port_available(endpoint)


def test_windows_batch_launch_with_spaces_uses_exact_safe_arguments(tmp_path, monkeypatch):
    root = tmp_path / "Swarm UI With Spaces"
    (root / "src").mkdir(parents=True)
    (root / "src" / "SwarmUI.csproj").write_text("<Project />", encoding="utf-8")
    launcher = root / "launch-windows.bat"
    launcher.write_text('@echo off\n> "%~dp0observed.txt" echo host=%4 port=%6\n', encoding="utf-8")
    manager = SwarmRuntimeManager(tmp_path / "batch-record.json", adapter_factory=OfflineAdapter,
                                  transport_factory=OfflineTransport)
    manager.adopt(manager.inspect_existing(root, "http://127.0.0.1:7821", probe=False))
    monkeypatch.setattr(runtime_module, "_loopback_port_available", lambda _endpoint: None)
    real_popen = subprocess.Popen
    monkeypatch.setattr(runtime_module.subprocess, "Popen", lambda *args, **kwargs: real_popen(*args, **kwargs))
    status = manager.start_runtime()
    assert status.pid is not None
    handle = runtime_module._STARTUP_BY_RECORD[runtime_module._canonical_key(manager.record_path)]
    assert handle.process.wait(timeout=5) == 0
    assert (root / "observed.txt").read_text(encoding="utf-8").strip() == "host=127.0.0.1 port=7821"


def test_update_discovery_reports_active_work_but_source_update_stays_blocked(tmp_path):
    root = swarm_root(tmp_path)

    class BusyTransport:
        def __init__(self, endpoint): self.endpoint = endpoint
        def post(self, route, payload):
            if route == "GetNewSession": return {"session_id": "session"}
            if route == "GetGlobalStatus":
                return {"status": {"waiting_gens": 1, "loading_models": 0, "waiting_backends": 0, "live_gens": 1}}
            if route == "CheckForUpdates": return {"server_updates_count": 1}
            raise AssertionError(route)

    manager = SwarmRuntimeManager(
        tmp_path / "swarm.json", adapter_factory=ReadyAdapter,
        transport_factory=BusyTransport,
    )
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))
    snapshot = manager.check_updates()
    assert snapshot.state == "busy"
    assert snapshot.active_jobs == 2
    before = (tmp_path / "swarm.json").read_bytes()
    with pytest.raises(RuntimeError, match="source updates are paused"):
        manager.apply_reported_update()
    assert (tmp_path / "swarm.json").read_bytes() == before


@pytest.mark.parametrize(
    ("action", "mutating_route"),
    [
        ("stop", "ShutdownServer"),
        ("restart", "UpdateAndRestart"),
    ],
)
def test_stop_and_restart_refuse_fresh_server_wide_work(
    tmp_path, action, mutating_route,
):
    root = swarm_root(tmp_path)

    class Transport:
        calls = []
        global_statuses = [
            {"status": {"waiting_gens": 1, "loading_models": 0, "waiting_backends": 0, "live_gens": 0}},
        ]
        def __init__(self, endpoint): self.endpoint = endpoint
        def post(self, route, payload):
            self.calls.append((route, payload))
            if route == "GetNewSession":
                return {"session_id": "session", "server_id": "synthetic-server"}
            if route == "GetGlobalStatus": return self.global_statuses.pop(0)
            raise AssertionError(route)

    manager = SwarmRuntimeManager(
        tmp_path / "swarm.json", adapter_factory=ReadyAdapter, transport_factory=Transport,
    )
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))
    with pytest.raises(RuntimeError, match="active or waiting work"):
        manager.request_lifecycle(action)

    assert all(route != mutating_route for route, _payload in Transport.calls)


@pytest.mark.parametrize(
    ("session", "global_status", "message"),
    [
        ({"session_id": "session"}, None, "identity is unavailable"),
        ({"session_id": "session", "server_id": "other-server"}, None, "server changed"),
        ({"session_id": "session", "server_id": "synthetic-server"}, {"status": {"waiting_gens": 0, "loading_models": 0, "waiting_backends": 0}}, "work status is unavailable"),
        ({"session_id": "session", "server_id": "synthetic-server"}, {"status": {"waiting_gens": 0, "loading_models": True, "waiting_backends": 0, "live_gens": 0}}, "work status is unavailable"),
        ({"session_id": "session", "server_id": "synthetic-server"}, {"status": {"waiting_gens": 0, "loading_models": "0", "waiting_backends": 0, "live_gens": 0}}, "work status is unavailable"),
        ({"session_id": "session", "server_id": "synthetic-server"}, {"status": {"waiting_gens": 0, "loading_models": -1, "waiting_backends": 0, "live_gens": 0}}, "work status is unavailable"),
    ],
)
def test_lifecycle_refuses_absent_or_changed_identity_and_invalid_global_status(
    tmp_path, session, global_status, message,
):
    root = swarm_root(tmp_path)

    class Transport:
        calls = []
        def __init__(self, endpoint): self.endpoint = endpoint
        def post(self, route, payload):
            self.calls.append((route, payload))
            if route == "GetNewSession": return session
            if route == "GetGlobalStatus": return global_status
            raise AssertionError(route)

    manager = SwarmRuntimeManager(
        tmp_path / "swarm.json", adapter_factory=ReadyAdapter, transport_factory=Transport,
    )
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))

    with pytest.raises(RuntimeError, match=message):
        manager.request_lifecycle("restart")

    assert all(route not in {"ShutdownServer", "UpdateAndRestart"} for route, _payload in Transport.calls)
    assert "lifecycle_pending" not in json.loads((tmp_path / "swarm.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    ("action", "route", "expected"),
    [
        ("stop", "ShutdownServer", {"session_id": "session"}),
        ("restart", "UpdateAndRestart", {
            "session_id": "session", "doUpdateServer": False,
            "extensionsToUpdate": [], "backendsToUpdate": [], "aggressive": False, "force": True,
        }),
    ],
)
def test_lifecycle_uses_only_the_bounded_stop_and_forced_restart_routes(tmp_path, action, route, expected):
    root = swarm_root(tmp_path)

    class Transport:
        calls = []
        def __init__(self, endpoint): self.endpoint = endpoint
        def post(self, called_route, payload):
            self.calls.append((called_route, payload))
            if called_route == "GetNewSession":
                return {"session_id": "session", "server_id": "synthetic-server"}
            if called_route == "GetGlobalStatus":
                return {"status": {"waiting_gens": 0, "loading_models": 0, "waiting_backends": 0, "live_gens": 0}}
            if called_route == route: return {"success": True, "result": "Accepted"}
            raise AssertionError(called_route)

    manager = SwarmRuntimeManager(
        tmp_path / "swarm.json", adapter_factory=ReadyAdapter, transport_factory=Transport,
    )
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))

    assert manager.request_lifecycle(action) == "Accepted"
    assert Transport.calls[-1] == (route, expected)
    assert manager.snapshot().lifecycle_pending == action


def test_lifecycle_retains_unknown_pending_result_and_never_retries(tmp_path):
    root = swarm_root(tmp_path)

    class Transport:
        calls = []
        def __init__(self, endpoint): self.endpoint = endpoint
        def post(self, route, payload):
            self.calls.append((route, payload))
            if route == "GetNewSession":
                return {"session_id": "session", "server_id": "synthetic-server"}
            if route == "GetGlobalStatus":
                return {"status": {"waiting_gens": 0, "loading_models": 0, "waiting_backends": 0, "live_gens": 0}}
            if route == "ShutdownServer": raise ConnectionError("synthetic dropped reply")
            raise AssertionError(route)

    manager = SwarmRuntimeManager(
        tmp_path / "swarm.json", adapter_factory=ReadyAdapter, transport_factory=Transport,
    )
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))

    with pytest.raises(RuntimeError, match="outcome is unknown"):
        manager.request_lifecycle("stop")
    with pytest.raises(RuntimeError, match="before repeating"):
        manager.request_lifecycle("stop")

    assert [route for route, _payload in Transport.calls].count("ShutdownServer") == 1
    recovered = SwarmRuntimeManager(
        tmp_path / "swarm.json", adapter_factory=ReadyAdapter, transport_factory=Transport,
    )
    assert recovered.snapshot().lifecycle_pending == "stop"
    assert recovered.refresh_health().lifecycle_pending == ""


def test_lifecycle_refuses_a_record_changed_during_the_fresh_work_probe(tmp_path):
    root = swarm_root(tmp_path)
    record = tmp_path / "swarm.json"

    class Transport:
        calls = []
        def __init__(self, endpoint): self.endpoint = endpoint
        def post(self, route, payload):
            self.calls.append((route, payload))
            if route == "GetNewSession":
                return {"session_id": "session", "server_id": "synthetic-server"}
            if route == "GetGlobalStatus":
                replacement = json.loads(record.read_text(encoding="utf-8"))
                replacement["last_health_issue"] = "Synthetic concurrent connection change."
                record.write_text(json.dumps(replacement), encoding="utf-8")
                return {"status": {"waiting_gens": 0, "loading_models": 0, "waiting_backends": 0, "live_gens": 0}}
            raise AssertionError(route)

    manager = SwarmRuntimeManager(record, adapter_factory=ReadyAdapter, transport_factory=Transport)
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))

    with pytest.raises(RuntimeError, match="saved connection changed"):
        manager.request_lifecycle("restart")

    persisted = json.loads(record.read_text(encoding="utf-8"))
    assert persisted["last_health_issue"] == "Synthetic concurrent connection change."
    assert "lifecycle_pending" not in persisted
    assert all(route not in {"ShutdownServer", "UpdateAndRestart"} for route, _payload in Transport.calls)


def test_lifecycle_does_not_recreate_a_record_disconnected_after_the_send(tmp_path):
    root = swarm_root(tmp_path)
    record = tmp_path / "swarm.json"
    manager = None

    class Transport:
        calls = []
        def __init__(self, endpoint): self.endpoint = endpoint
        def post(self, route, payload):
            self.calls.append((route, payload))
            if route == "GetNewSession":
                return {"session_id": "session", "server_id": "synthetic-server"}
            if route == "GetGlobalStatus":
                return {"status": {"waiting_gens": 0, "loading_models": 0, "waiting_backends": 0, "live_gens": 0}}
            if route == "ShutdownServer":
                manager.disconnect()
                return {"success": True, "result": "Accepted"}
            raise AssertionError(route)

    manager = SwarmRuntimeManager(record, adapter_factory=ReadyAdapter, transport_factory=Transport)
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))

    with pytest.raises(RuntimeError, match="action was sent"):
        manager.request_lifecycle("stop")

    assert not record.exists()
    assert [route for route, _payload in Transport.calls].count("ShutdownServer") == 1


def test_recent_logs_are_bounded_and_never_persisted_or_uploaded(tmp_path):
    root = swarm_root(tmp_path)

    class Transport:
        calls = []
        def __init__(self, endpoint): self.endpoint = endpoint
        def post(self, route, payload):
            self.calls.append((route, payload))
            if route == "GetNewSession":
                return {"session_id": "session", "server_id": "synthetic-server"}
            if route == "ListRecentLogMessages":
                return {"data": {
                    "info": [{"timestamp": "time", "message": f"info-{index}"} for index in range(101)],
                    "error": [{"timestamp": "time", "message": "e" * 2_100}],
                    "warning": [],
                }}
            raise AssertionError(route)

    record = tmp_path / "swarm.json"
    manager = SwarmRuntimeManager(record, adapter_factory=ReadyAdapter, transport_factory=Transport)
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))
    before = record.read_text(encoding="utf-8")

    logs = manager.recent_logs()

    assert "info-0" not in logs and "info-100" in logs
    assert "e" * 2_000 in logs and "e" * 2_001 not in logs
    assert len(logs) <= 120_000
    assert record.read_text(encoding="utf-8") == before
    assert [route for route, _payload in Transport.calls] == ["GetNewSession", "ListRecentLogMessages"]


def test_health_clears_stale_busy_count_and_projects_fresh_global_work(tmp_path):
    root = swarm_root(tmp_path)

    class Transport:
        status = {"status": {"waiting_gens": 0, "loading_models": 0, "waiting_backends": 0, "live_gens": 0}}
        def __init__(self, endpoint): self.endpoint = endpoint
        def post(self, route, payload):
            if route == "GetNewSession":
                return {"session_id": "session", "server_id": "synthetic-server"}
            if route == "GetGlobalStatus": return self.status
            raise AssertionError(route)

    record = tmp_path / "swarm.json"
    manager = SwarmRuntimeManager(record, adapter_factory=ReadyAdapter, transport_factory=Transport)
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))
    payload = json.loads(record.read_text(encoding="utf-8"))
    payload.update(active_jobs=9, work_status_known=True)
    record.write_text(json.dumps(payload), encoding="utf-8")

    idle = manager.refresh_health()
    assert idle.state == "ready" and idle.active_jobs == 0 and idle.work_status_known

    Transport.status = {"status": {"waiting_gens": 0, "loading_models": 0, "waiting_backends": 0, "live_gens": 2}}
    busy = manager.refresh_health()
    assert busy.state == "busy" and busy.active_jobs == 2 and busy.work_status_known


def test_health_probe_cannot_resurrect_a_disconnected_record(tmp_path):
    root = swarm_root(tmp_path)
    record = tmp_path / "swarm.json"
    manager = SwarmRuntimeManager(record, adapter_factory=ReadyAdapter, transport_factory=OfflineTransport)
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))

    class DisconnectingAdapter(ReadyAdapter):
        def probe(self):
            manager.disconnect()
            return super().probe()

    manager.adapter_factory = DisconnectingAdapter
    snapshot = manager.refresh_health()
    assert snapshot.state == "not_configured"
    assert not record.exists()


def test_health_probe_cannot_overwrite_a_changed_endpoint(tmp_path):
    root = swarm_root(tmp_path)
    record = tmp_path / "swarm.json"
    manager = SwarmRuntimeManager(record, adapter_factory=ReadyAdapter, transport_factory=OfflineTransport)
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))
    new_endpoint = "http://127.0.0.1:7812"

    class EndpointChangingAdapter(ReadyAdapter):
        def probe(self):
            manager.change_endpoint(new_endpoint)
            return super().probe()

    manager.adapter_factory = EndpointChangingAdapter
    snapshot = manager.refresh_health()
    assert snapshot.endpoint == new_endpoint
    assert snapshot.state == "offline"
    assert json.loads(record.read_text(encoding="utf-8"))["endpoint"] == new_endpoint


class HealthObservationTransport:
    def __init__(self):
        self.server_id = "synthetic-server"
        gib = 1 << 30
        self.resources = {
            "system_ram": {"total": 32 * gib, "used": 12 * gib, "free": 20 * gib,
                           "secret": "do-not-persist"},
            "gpus": {str(index): {
                "name": "private GPU name", "path": "private GPU path",
                "total_memory": 8 * gib, "used_memory": index * gib,
                "free_memory": (8 - index) * gib,
            } for index in range(1, 4)},
            "private": "do-not-persist",
        }
        self.work_fails = False
        self.resource_fails = False

    def post(self, route, payload):
        if route == "GetNewSession":
            return {"session_id": "session", "version": "synthetic", "server_id": self.server_id}
        if route == "GetCurrentStatus":
            return {"status": {"waiting_gens": 0, "loading_models": 0, "waiting_backends": 0, "live_gens": 0},
                    "backend_status": {"status": "running", "any_loading": False}}
        if route == "ListBackends":
            return {"0": {"id": 0, "type": "comfyui_selfstart", "enabled": True, "status": "running"}}
        if route == "GetGlobalStatus":
            if self.work_fails:
                raise ConnectionError("synthetic work route failure")
            return {"status": {"waiting_gens": 0, "loading_models": 0, "waiting_backends": 0, "live_gens": 0}}
        if route == "GetServerResourceInfo":
            if self.resource_fails:
                raise ConnectionError("synthetic resource route failure")
            return self.resources
        raise AssertionError(route)


def _adopt_for_health(tmp_path, transport):
    root = swarm_root(tmp_path)
    record = tmp_path / "swarm.json"
    manager = SwarmRuntimeManager(
        record, adapter_factory=ReadyAdapter, transport_factory=lambda _endpoint: transport,
    )
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))
    return manager, record


def test_typed_compatibility_failure_requires_same_ready_backend_and_can_recover(tmp_path):
    transport = HealthObservationTransport()
    manager, record = _adopt_for_health(tmp_path, transport)

    class IncompatibleAdapter:
        def __init__(self, endpoint): self.endpoint = endpoint
        def probe(self):
            raise SwarmCompatibilityError("parameter_missing", missing_parameters=("prompt",))

    manager.adapter_factory = IncompatibleAdapter
    snapshot = manager.refresh_health()
    assert snapshot.state == "incompatible"
    assert snapshot.compatibility_state == "incompatible"
    assert "required generation parameters" in snapshot.compatibility_issue
    assert "prompt" in snapshot.compatibility_issue
    assert "prompt" in record.read_text(encoding="utf-8")
    manager.adapter_factory = ReadyAdapter
    recovered = manager.refresh_health()
    assert recovered.state == "ready"
    assert recovered.compatibility_state == "supported"
    assert recovered.compatibility_issue == ""


def test_generic_probe_failure_with_running_backend_is_not_backend_unready(tmp_path):
    transport = HealthObservationTransport()
    manager, _record = _adopt_for_health(tmp_path, transport)

    class GenericFailureAdapter:
        def __init__(self, endpoint): self.endpoint = endpoint
        def probe(self): raise ValueError("private API diagnostic")

    manager.adapter_factory = GenericFailureAdapter
    snapshot = manager.refresh_health()
    assert snapshot.state == "needs_attention"
    assert snapshot.compatibility_state == "unavailable"
    assert "Compatibility could not be checked" in snapshot.detail
    assert "backend is not ready" not in snapshot.detail
    assert "private API diagnostic" not in snapshot.detail


def test_starting_and_missing_backends_keep_their_own_states_with_typed_error(tmp_path):
    class IncompatibleAdapter:
        def __init__(self, endpoint): self.endpoint = endpoint
        def probe(self): raise SwarmCompatibilityError("api_malformed")

    for name, transport, expected in (
        ("starting", StartingBackendTransport, "starting"),
        ("missing", OnlineWithoutBackendTransport, "needs_attention"),
    ):
        root = swarm_root(tmp_path / name)
        manager = SwarmRuntimeManager(
            tmp_path / name / "swarm.json", adapter_factory=ReadyAdapter,
            transport_factory=transport,
        )
        manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))
        manager.adapter_factory = IncompatibleAdapter
        snapshot = manager.refresh_health()
        assert snapshot.state == expected
        assert snapshot.compatibility_state == "unknown"
        assert "incompatible" not in snapshot.detail.casefold()


def test_health_resource_projection_is_bounded_and_independent_of_global_work(tmp_path):
    transport = HealthObservationTransport()
    manager, record = _adopt_for_health(tmp_path, transport)
    transport.work_fails = True
    snapshot = manager.refresh_health()
    assert snapshot.compatibility_state == "supported"
    assert snapshot.resource_summary.startswith("RAM 12.0/32.0 GiB used (38%)")
    assert "GPU 1 VRAM" in snapshot.resource_summary
    assert "GPU 2 VRAM" in snapshot.resource_summary
    assert "GPU 3" not in snapshot.resource_summary
    assert "+1 more GPUs" in snapshot.resource_summary
    assert snapshot.resource_checked_at
    assert not snapshot.work_status_known
    persisted = record.read_text(encoding="utf-8")
    assert "do-not-persist" not in persisted and "private GPU" not in persisted
    reopened = SwarmRuntimeManager(record)
    assert reopened.snapshot().resource_summary == snapshot.resource_summary

    transport.work_fails = False
    transport.resources = {
        "system_ram": {"total": 1 << 100, "used": float("nan"), "free": -1},
        "gpus": {"private": {"total_memory": float("inf"), "used_memory": 3, "free_memory": 4}},
    }
    malformed = manager.refresh_health()
    assert malformed.work_status_known
    assert malformed.resource_summary == "RAM unavailable; GPU 1 VRAM unavailable."
    assert "12.0/32.0" not in malformed.resource_summary
    transport.resource_fails = True
    unavailable = manager.refresh_health()
    assert unavailable.work_status_known
    assert unavailable.resource_summary == "RAM unavailable; GPU VRAM unavailable."

    manager.adapter_factory = OfflineAdapter
    manager.transport_factory = OfflineTransport
    offline = manager.refresh_health()
    assert offline.state == "offline"
    assert offline.resource_summary == ""
    assert offline.resource_checked_at == ""
    assert offline.compatibility_state == "unknown"
    assert "12.0/32.0" not in record.read_text(encoding="utf-8")


def test_endpoint_change_clears_health_observations(tmp_path):
    transport = HealthObservationTransport()
    manager, _record = _adopt_for_health(tmp_path, transport)
    assert manager.refresh_health().resource_checked_at
    changed = manager.change_endpoint("http://127.0.0.1:7819")
    assert changed.compatibility_state == "unknown"
    assert changed.resource_summary == ""
    assert changed.resource_checked_at == ""


def test_identity_change_after_successful_probe_clears_support_claim(tmp_path):
    transport = HealthObservationTransport()
    manager, _record = _adopt_for_health(tmp_path, transport)

    class RacingAdapter(ReadyAdapter):
        def probe(self):
            transport.server_id = "different-server"
            return super().probe()

    manager.adapter_factory = RacingAdapter
    snapshot = manager.refresh_health()
    assert snapshot.state == "needs_attention"
    assert snapshot.compatibility_state == "unknown"
    assert snapshot.resource_checked_at == ""
    assert "identity changed" in snapshot.detail


def test_stock_health_rejects_a_replacement_server_before_other_calls(tmp_path, monkeypatch):
    from core.generation_transport import LocalTransport

    root = swarm_root(tmp_path)
    manager = SwarmRuntimeManager(tmp_path / "swarm.json", adapter_factory=ReadyAdapter)
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))
    calls = []

    def replacement(_transport, route, _payload):
        calls.append(route)
        assert route == "GetNewSession"
        return {"session_id": "new-session", "server_id": "replacement", "version": "synthetic"}

    monkeypatch.setattr(LocalTransport, "post", replacement)
    manager.adapter_factory = runtime_module.SwarmLocalAdapter
    snapshot = manager.refresh_health()
    assert calls == ["GetNewSession"]
    assert snapshot.state == "needs_attention" and "identity changed" in snapshot.detail
    assert snapshot.backend_ids == ("comfy-0",)
    assert json.loads(manager.record_path.read_bytes())["server_id"] == "synthetic-server"
    assert manager.checked_adopted_connection() is None


def test_health_refuses_a_changed_server_identity_without_replacing_the_enrollment(tmp_path):
    root = swarm_root(tmp_path)

    class ChangedServerAdapter:
        def __init__(self, endpoint): self.endpoint = endpoint
        def probe(self):
            return {
                "healthy": True, "version": "other-version", "server_id": "other-server",
                "backend_ids": ["other-backend"],
            }

    class Transport:
        calls = []
        def __init__(self, endpoint): self.endpoint = endpoint
        def post(self, route, payload):
            self.calls.append((route, payload))
            if route == "GetNewSession":
                return {"session_id": "session", "server_id": "other-server"}
            if route == "GetGlobalStatus":
                return {"status": {"waiting_gens": 0, "loading_models": 0, "waiting_backends": 0, "live_gens": 0}}
            raise AssertionError(route)

    record = tmp_path / "swarm.json"
    manager = SwarmRuntimeManager(record, adapter_factory=ReadyAdapter, transport_factory=Transport)
    manager.adopt(manager.inspect_existing(root, DEFAULT_ENDPOINT))
    enrolled = json.loads(record.read_text(encoding="utf-8"))
    enrolled_server = enrolled["server_id"]
    enrolled_version = enrolled["runtime_version"]
    enrolled_backends = enrolled["backend_ids"]
    manager.adapter_factory = ChangedServerAdapter

    snapshot = manager.refresh_health()

    assert snapshot.state == "needs_attention"
    assert "server identity changed" in snapshot.detail
    persisted = json.loads(record.read_text(encoding="utf-8"))
    assert persisted["server_id"] == enrolled_server
    assert persisted["runtime_version"] == enrolled_version
    assert persisted["backend_ids"] == enrolled_backends
    with pytest.raises(RuntimeError, match="server changed"):
        manager.request_lifecycle("restart")
    assert all(route not in {"ShutdownServer", "UpdateAndRestart"} for route, _payload in Transport.calls)
