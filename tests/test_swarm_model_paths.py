"""Synthetic SwarmUI API and local recovery tests; no live folders or server."""
from __future__ import annotations

import json
import os
import hashlib
from pathlib import Path
from copy import deepcopy

import pytest

from core.swarm_model_paths import (
    ModelPathError, ROLE_FIELDS, SwarmModelPaths,
)
from core.swarm_runtime import SwarmRuntimeManager


def _settings(values, root="Models"):
    children = {
        key: {"type": "text", "value": value, "is_secret": False}
        for key, value in values.items()
    }
    children["modelroot"] = {"type": "text", "value": root, "is_secret": False}
    children["outputfolder"] = {"type": "text", "value": "secret-output", "is_secret": False}
    return {
        "settings": {
            "paths": {"type": "group", "value": children, "is_secret": False},
            "credentials": {"type": "group", "value": {"token": "TOP_SECRET"}, "is_secret": True},
        }
    }


class FakeTransport:
    def __init__(self):
        self.values = {key: f"old-{key}" for key in ROLE_FIELDS}
        self.root = "Models"
        self.server_id = "server-a"
        self.jobs = 0
        self.calls = []
        self.send_mode = "success"
        self.missing = ""

    def post(self, method, payload):
        self.calls.append((method, payload))
        if method == "ListServerSettings":
            response = _settings(self.values, self.root)
            if self.missing:
                del response["settings"]["paths"]["value"][self.missing]
            return response
        assert method == "ChangeServerSettings"
        if self.send_mode == "lost_before":
            raise OSError("synthetic connection loss")
        if self.send_mode == "partial":
            key, value = next(iter(payload["settings"].items()))
            self.set_path(key, value)
            return {"success": True}
        for key, value in payload["settings"].items():
            self.set_path(key, value)
        if self.send_mode == "lost_after":
            raise OSError("synthetic reply loss")
        if self.send_mode == "rejected":
            return {"error": "synthetic rejection"}
        return {"success": True}

    def set_path(self, key, value):
        if key == "paths.modelroot":
            self.root = value
        else:
            self.values[key.removeprefix("paths.")] = value


class FakeManager:
    def __init__(self, tmp_path, transport):
        self.record_path = tmp_path / "swarm_runtime.json"
        self.transport = transport
        self.record = {
            "endpoint": "http://127.0.0.1:7801", "server_id": "server-a",
            "install_root": "synthetic-install", "model_root": "synthetic-models",
            "ownership": "adopted", "adopted_at": "synthetic-time",
            "source_revision": "synthetic-revision",
        }
        self.save()

    def save(self):
        self.record_path.write_text(json.dumps(self.record), encoding="utf-8")

    def _load(self):
        return dict(self.record), ""

    def _server_session(self, record):
        if self.transport.server_id != record["server_id"]:
            raise RuntimeError("The SwarmUI server changed")
        return self.transport, "synthetic-session"

    def _global_work(self, transport, session_id):
        return transport.jobs


@pytest.fixture
def rig(tmp_path):
    transport = FakeTransport()
    manager = FakeManager(tmp_path, transport)
    return SwarmModelPaths(manager), manager, transport


def _preview(service, **values):
    inventory = service.read()
    return service.preview(values, expected=inventory)


def test_model_path_operation_binding_precedes_send_and_restore_has_new_identity(rig):
    service, _, transport = rig
    refs = []
    def started(reference):
        refs.append(deepcopy(reference))
        raw = Path(reference["locator"]).read_bytes()
        assert reference["fingerprint"] == hashlib.sha256(raw).hexdigest()
        assert reference["owner"] == "swarm_model_paths" and reference["reference_kind"] == "immutable_receipt"
        assert service.recovery().operation_id == reference["operation_id"]
        assert len([call for call in transport.calls if call[0] == "ChangeServerSettings"]) == len(refs) - 1
        reference["evidence"]["kind"] = "mutated"
    applied = service.apply(_preview(service, sdmodelfolder="new"), operation_started=started)
    restored = service.restore(service.preview_restore(), operation_started=started)
    assert applied.status == restored.status == "applied"
    assert refs[0]["operation_id"] == applied.operation_id
    assert refs[1]["operation_id"] == restored.operation_id != applied.operation_id
    assert refs[1]["evidence"] == {"kind": "restore", "parent_id": applied.operation_id}


def test_model_path_callback_failure_records_definite_not_sent_and_never_retries(rig):
    service, _, transport = rig
    refs = []
    def fail(reference):
        refs.append(reference)
        raise LookupError("binding unavailable")
    with pytest.raises(ModelPathError, match="binding"):
        service.apply(_preview(service, sdmodelfolder="new"), operation_started=fail)
    held = service.recovery()
    assert held.status == "not_applied" and held.operation_id == refs[0]["operation_id"]
    assert service.reconcile().status == "not_applied"
    assert all(method != "ChangeServerSettings" for method, _ in transport.calls)


@pytest.mark.parametrize("drift", ["busy", "settings", "enrollment"])
def test_post_binding_final_guards_still_block_swarm_write(rig, drift):
    service, manager, transport = rig
    refs = []
    def started(reference):
        refs.append(reference)
        if drift == "busy":
            transport.jobs = 1
        elif drift == "settings":
            transport.values["sdmodelfolder"] = "external-change"
        else:
            manager.record["adopted_at"] = "changed"
            manager.save()
    with pytest.raises(ModelPathError, match="No change was sent"):
        service.apply(_preview(service, sdmodelfolder="new"), operation_started=started)
    assert len(refs) == 1 and service.recovery().status == "not_applied"
    assert all(method != "ChangeServerSettings" for method, _ in transport.calls)


def test_noop_swarm_preview_never_emits_operation_binding(rig):
    service, _, transport = rig
    preview = _preview(service, sdmodelfolder="old-sdmodelfolder")
    with pytest.raises(ModelPathError):
        service.apply(preview, operation_started=lambda _: pytest.fail("No-op cannot create an operation"))
    assert all(method != "ChangeServerSettings" for method, _ in transport.calls)


def _managed(service, *, root="D:/Fast", changed=True):
    inventory = service.read()
    values = {key: "D:/Fast/" + key for key in ROLE_FIELDS} if changed else inventory.values
    return service.preview_managed_paths(values, model_root=root, expected=inventory)


def test_managed_root_and_seven_roles_apply_and_restore_exactly(rig):
    service, manager, transport = rig
    before = service.read()
    enrollment = manager.record_path.read_bytes()
    preview = _managed(service)
    assert preview.model_root == "Models" and preview.after_model_root == "D:/Fast" and preview.root_changed
    result = service.apply(preview)
    assert result.root_changed and result.status == "applied"
    payload = [p for m, p in transport.calls if m == "ChangeServerSettings"][-1]
    assert set(payload["settings"]) == {"paths." + key for key in (*ROLE_FIELDS, "modelroot")}
    assert service.reconcile().status == "applied"
    state = json.loads((service.recovery_dir / "latest.json").read_text())
    assert state["schema_version"] == 2
    assert manager.record_path.read_bytes() == enrollment
    restored = service.restore(service.preview_restore())
    assert restored.status == "applied"
    assert service.read().values == before.values and transport.root == before.model_root


def test_managed_root_only_transition_and_restore(rig):
    service, _, transport = rig
    preview = _managed(service, changed=False)
    assert not preview.changes and preview.root_changed
    service.apply(preview)
    payload = [p for m, p in transport.calls if m == "ChangeServerSettings"][-1]
    assert payload["settings"] == {"paths.modelroot": "D:/Fast"}
    assert service.reconcile().status == "applied"
    service.restore(service.preview_restore())
    assert transport.root == "Models"


@pytest.mark.parametrize("mode,status", [("lost_before", "not_applied"), ("lost_after", "applied"), ("partial", "conflict")])
def test_managed_uncertain_write_reconciles_root_and_roles_without_resend(rig, mode, status):
    service, _, transport = rig
    transport.send_mode = mode
    with pytest.raises(ModelPathError, match="uncertain"):
        service.apply(_managed(service))
    assert service.reconcile().status == status
    assert sum(method == "ChangeServerSettings" for method, _ in transport.calls) == 1


def test_managed_restore_preserves_unrelated_role_edit_and_holds_external_root(rig):
    service, _, transport = rig
    service.apply(_managed(service, changed=False))
    transport.values["sdlorafolder"] = "Independent edit"
    restore = service.preview_restore()
    assert not restore.changes
    service.restore(restore)
    assert transport.root == "Models" and transport.values["sdlorafolder"] == "Independent edit"
    service.apply(_managed(service, changed=False))
    transport.root = "External root"
    assert service.reconcile().status == "conflict"
    with pytest.raises(ModelPathError):
        service.preview_restore()


def test_managed_final_guard_blocks_root_change_before_send(rig, monkeypatch):
    service, _, transport = rig
    original = service._new_journal
    def changed(preview):
        result = original(preview)
        transport.root = "Concurrent root"
        return result
    monkeypatch.setattr(service, "_new_journal", changed)
    with pytest.raises(ModelPathError, match="No change was sent"):
        service.apply(_managed(service))
    assert not any(method == "ChangeServerSettings" for method, _ in transport.calls)


def test_managed_readback_requires_all_seven_reviewed_roles(rig, monkeypatch):
    service, _, transport = rig
    original = transport.post
    def concurrent(method, payload):
        result = original(method, payload)
        if method == "ChangeServerSettings":
            transport.values["sdlorafolder"] = "External fallback"
        return result
    monkeypatch.setattr(transport, "post", concurrent)
    with pytest.raises(ModelPathError, match="uncertain"):
        service.apply(_managed(service, changed=False))


def test_legacy_schema_one_receipt_without_revision_binding_remains_restorable(rig):
    import hashlib
    service, _, transport = rig
    service.apply(_preview(service, sdlorafolder="new-loras"))
    state_path = service.recovery_dir / "latest.json"
    state = json.loads(state_path.read_text())
    assert state["schema_version"] == 1
    baseline_path = service.recovery_dir / (state["operation_id"] + ".json")
    baseline = json.loads(baseline_path.read_text())
    baseline["binding"].pop("source_revision")
    assert "after_model_root" not in baseline
    raw = json.dumps(baseline).encode()
    baseline_path.write_bytes(raw)
    state["baseline_sha256"] = hashlib.sha256(raw).hexdigest()
    state_path.write_text(json.dumps(state))
    reopened = SwarmModelPaths(service.manager)
    assert reopened.reconcile().status == "applied"
    reopened.restore(reopened.preview_restore())
    assert transport.values["sdlorafolder"] == "old-sdlorafolder" and transport.root == "Models"


@pytest.mark.parametrize("root,values", [("", None), ("D:/Fast", {}), ("D:/Fast", {k: "" for k in ROLE_FIELDS})])
def test_managed_review_requires_nonempty_root_and_all_roles(rig, root, values):
    service, _, _ = rig
    before = service.read()
    with pytest.raises(ModelPathError):
        service.preview_managed_paths(before.values if values is None else values, model_root=root, expected=before)


def test_read_preview_and_cancel_are_read_only(rig):
    service, _, transport = rig
    original = service.read()
    proposed = service.preview({"sdmodelfolder": "D:/models;shared"}, expected=original)
    assert proposed.changes == ("sdmodelfolder",)
    assert proposed.before["sdmodelfolder"] == "old-sdmodelfolder"
    assert proposed.after["sdmodelfolder"] == "D:/models;shared"
    assert not service.recovery_dir.exists()
    assert all(method != "ChangeServerSettings" for method, _ in transport.calls)
    assert "credentials" not in repr(original)


def test_apply_sends_exact_narrow_payload_and_verified_recovery(rig):
    service, _, transport = rig
    preview = _preview(service, sdmodelfolder="new-checkpoints", sdlorafolder="D:/lora")
    receipt = service.apply(preview)
    assert receipt.status == "applied"
    assert receipt.changes == ("sdmodelfolder", "sdlorafolder")
    sends = [payload for method, payload in transport.calls if method == "ChangeServerSettings"]
    assert sends == [{
        "session_id": "synthetic-session",
        "settings": {"paths.sdmodelfolder": "new-checkpoints", "paths.sdlorafolder": "D:/lora"},
    }]
    assert len(list(service.recovery_dir.glob("[0-9a-f]*.json"))) == 1
    persisted = (service.recovery_dir / "latest.json").read_text(encoding="utf-8")
    assert "TOP_SECRET" not in persisted
    assert service.recovery() == receipt


def test_stale_inventory_busy_and_identity_fail_before_write(rig):
    service, manager, transport = rig
    inventory = service.read()
    transport.values["sdlorafolder"] = "external"
    with pytest.raises(ModelPathError, match="changed"):
        service.preview({"sdmodelfolder": "new"}, expected=inventory)
    preview = _preview(service, sdmodelfolder="new")
    transport.jobs = 1
    with pytest.raises(ModelPathError, match="active"):
        service.apply(preview)
    assert not (service.recovery_dir / "latest.json").exists()
    preview = _preview(service, sdmodelfolder="new")
    transport.jobs = 0
    transport.server_id = "server-b"
    with pytest.raises(ModelPathError, match="server changed"):
        service.apply(preview)
    assert all(method != "ChangeServerSettings" for method, _ in transport.calls)
    transport.server_id = "server-a"
    preview = _preview(service, sdmodelfolder="new")
    manager.record["adopted_at"] = "reenrolled"
    manager.save()
    with pytest.raises(ModelPathError, match="enrollment changed"):
        service.apply(preview)


@pytest.mark.parametrize("mode,expected", [("lost_before", "not_applied"), ("lost_after", "applied")])
def test_unknown_outcome_is_retained_and_reconciled_without_retry(rig, mode, expected):
    service, _, transport = rig
    transport.send_mode = mode
    preview = _preview(service, sdmodelfolder="new")
    with pytest.raises(ModelPathError, match="uncertain"):
        service.apply(preview)
    assert service.recovery().status == "uncertain"
    with pytest.raises(ModelPathError, match="pending"):
        service.apply(_preview(service, sdlorafolder="new"))
    restarted = SwarmModelPaths(service.manager)
    assert restarted.reconcile().status == expected
    assert len([call for call in transport.calls if call[0] == "ChangeServerSettings"]) == 1


def test_partial_success_readback_remains_recoverable_conflict(rig):
    service, _, transport = rig
    transport.send_mode = "partial"
    with pytest.raises(ModelPathError, match="uncertain"):
        service.apply(_preview(service, sdmodelfolder="new", sdlorafolder="new-lora"))
    assert service.recovery().status == "uncertain"
    assert SwarmModelPaths(service.manager).reconcile().status == "conflict"
    assert len([call for call in transport.calls if call[0] == "ChangeServerSettings"]) == 1


def test_restore_preserves_unrelated_external_edits_after_restart(rig):
    service, _, transport = rig
    first = service.apply(_preview(service, sdmodelfolder="new-checkpoints"))
    original_baseline = (service.recovery_dir / f"{first.operation_id}.json").read_bytes()
    transport.values["sdlorafolder"] = "external-lora"
    restarted = SwarmModelPaths(service.manager)
    assert restarted.reconcile().status == "applied"
    restore = restarted.preview_restore()
    assert restore.changes == ("sdmodelfolder",)
    assert restore.before["sdlorafolder"] == "external-lora"
    result = restarted.restore(restore)
    assert result.kind == "restore" and result.status == "applied"
    assert transport.values["sdmodelfolder"] == "old-sdmodelfolder"
    assert transport.values["sdlorafolder"] == "external-lora"
    assert len(list(service.recovery_dir.glob("[0-9a-f]*.json"))) == 2
    assert (service.recovery_dir / f"{first.operation_id}.json").read_bytes() == original_baseline


def test_conflict_blocks_restore_and_another_apply(rig):
    service, _, transport = rig
    service.apply(_preview(service, sdmodelfolder="new", sdlorafolder="new-lora"))
    transport.values["sdlorafolder"] = "external-lora"
    assert service.reconcile().status == "conflict"
    with pytest.raises(ModelPathError, match="verified applied"):
        service.preview_restore()
    with pytest.raises(ModelPathError, match="pending"):
        service.apply(_preview(service, sdvaefolder="new-vae"))


def test_restore_preview_tamper_and_stale_live_values_fail(rig):
    service, _, transport = rig
    service.apply(_preview(service, sdmodelfolder="new"))
    restore = service.preview_restore()
    restore.after["sdmodelfolder"] = "forged"
    with pytest.raises(ModelPathError, match="changed or expired"):
        service.restore(restore)
    restore = service.preview_restore()
    transport.values["sdmodelfolder"] = "external"
    with pytest.raises(ModelPathError, match="changed"):
        service.restore(restore)
    assert transport.values["sdmodelfolder"] == "external"


def test_external_reversion_needs_no_restore_and_sends_nothing(rig):
    service, _, transport = rig
    service.apply(_preview(service, sdmodelfolder="new"))
    transport.values["sdmodelfolder"] = "old-sdmodelfolder"
    assert service.reconcile().status == "not_applied"
    with pytest.raises(ModelPathError, match="verified applied"):
        service.preview_restore()
    assert len([call for call in transport.calls if call[0] == "ChangeServerSettings"]) == 1


def test_missing_redacted_and_invalid_values_fail_closed(rig):
    service, _, transport = rig
    transport.missing = "sdclipfolder"
    with pytest.raises(ModelPathError, match="missing"):
        service.read()
    transport.missing = ""
    with pytest.raises(ModelPathError, match="unsupported"):
        service.preview({"sdmodelfolder": "bad\npath"}, expected=service.read())
    with pytest.raises(ModelPathError, match="unsupported"):
        service.preview({"sdmodelfolder": "x" * 4097}, expected=service.read())
    with pytest.raises(ModelPathError, match="Only the seven"):
        service.preview({"modelroot": "D:/elsewhere"}, expected=service.read())


def test_corrupt_journal_and_baseline_block_writes(rig):
    service, _, _ = rig
    service.apply(_preview(service, sdmodelfolder="new"))
    latest = service.recovery_dir / "latest.json"
    latest.write_text("{bad json", encoding="utf-8")
    with pytest.raises(ModelPathError, match="damaged"):
        service.apply(_preview(service, sdlorafolder="new"))
    with pytest.raises(ModelPathError, match="damaged"):
        service.recovery()


def test_tampered_baseline_blocks_no_clobber_followup(rig):
    service, _, transport = rig
    first = service.apply(_preview(service, sdmodelfolder="new"))
    baseline = service.recovery_dir / f"{first.operation_id}.json"
    baseline.write_text(baseline.read_text(encoding="utf-8") + " ", encoding="utf-8")
    with pytest.raises(ModelPathError, match="baseline changed"):
        service.apply(_preview(service, sdlorafolder="new"))
    assert len([call for call in transport.calls if call[0] == "ChangeServerSettings"]) == 1


def test_exclusive_lock_blocks_competing_writer_then_releases(rig):
    service, _, transport = rig
    competing = SwarmModelPaths(service.manager)
    preview = _preview(competing, sdmodelfolder="new")
    with service._exclusive():
        with pytest.raises(ModelPathError, match="Another model-path operation"):
            competing.apply(preview)
    receipt = competing.apply(_preview(competing, sdmodelfolder="new"))
    assert receipt.status == "applied"
    assert len([call for call in transport.calls if call[0] == "ChangeServerSettings"]) == 1


def test_final_post_intent_check_blocks_new_work_without_sending(rig, monkeypatch):
    service, _, transport = rig
    original = service._new_journal

    def started_work(preview):
        state, baseline = original(preview)
        transport.jobs = 1
        return state, baseline

    monkeypatch.setattr(service, "_new_journal", started_work)
    with pytest.raises(ModelPathError, match="No change was sent"):
        service.apply(_preview(service, sdmodelfolder="new"))
    assert service.recovery().status == "not_applied"
    assert not any(method == "ChangeServerSettings" for method, _ in transport.calls)


def test_redirected_recovery_directory_is_rejected(rig, tmp_path):
    service, _, _ = rig
    redirected = tmp_path / "redirected"
    redirected.mkdir()
    try:
        os.symlink(redirected, service.recovery_dir, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Creating directory symlinks is unavailable on this host")
    with pytest.raises(ModelPathError, match="unsafe"):
        service.apply(_preview(service, sdmodelfolder="new"))


class RuntimeTransport(FakeTransport):
    def post(self, method, payload):
        if method == "GetNewSession":
            return {"session_id": "real-manager-session", "server_id": self.server_id}
        if method == "GetGlobalStatus":
            return {"status": {
                "waiting_gens": self.jobs, "loading_models": 0,
                "waiting_backends": 0, "live_gens": 0,
            }}
        return super().post(method, payload)


def test_real_runtime_manager_identity_and_global_idle_contract(tmp_path):
    transport = RuntimeTransport()
    path = tmp_path / "record.json"
    path.write_text(json.dumps({
        "schema_version": 1, "ownership": "adopted",
        "endpoint": "http://127.0.0.1:7801", "server_id": "server-a",
        "install_root": "synthetic-install", "model_root": "synthetic-models",
        "adopted_at": "synthetic-time",
    }), encoding="utf-8")
    manager = SwarmRuntimeManager(record_path=path, transport_factory=lambda endpoint: transport)
    service = SwarmModelPaths(manager)
    preview = _preview(service, sdclipfolder="text_encoders;clip")
    transport.jobs = 1
    with pytest.raises(ModelPathError, match="active"):
        service.apply(preview)
    assert not any(method == "ChangeServerSettings" for method, _ in transport.calls)
    transport.jobs = 0
    preview = _preview(service, sdclipfolder="text_encoders;clip")
    transport.server_id = "server-b"
    with pytest.raises(ModelPathError, match="server changed"):
        service.apply(preview)
    transport.server_id = "server-a"
    receipt = service.apply(_preview(service, sdclipfolder="text_encoders;clip"))
    assert receipt.status == "applied"
    assert transport.values["sdclipfolder"] == "text_encoders;clip"


def test_disconnect_retains_receipt_but_prevents_wrong_runtime_reconcile(rig):
    service, manager, transport = rig
    service.apply(_preview(service, sdmodelfolder="new"))
    manager.record_path.unlink()
    assert service.recovery().status == "applied"
    assert service.reconcile().status == "uncertain"
    assert service.recovery().status == "uncertain"
    manager.record["server_id"] = "server-b"
    manager.save()
    transport.server_id = "server-b"
    assert service.reconcile().status == "uncertain"
