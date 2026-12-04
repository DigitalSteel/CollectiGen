"""Tiny synthetic model copies and fake supervisor receipts; no model execution."""
from dataclasses import replace
import hashlib
import json
from pathlib import Path

import pytest

from core import comfy_video_runtime as runtime
from core import comfy_video_supervisor as supervisor
from core.comfy_video_lifecycle import ComfyVideoLifecycle, ADAPTER_VERSION, INTENT_NAME
from core.model_cache import CacheResource, ModelRequirementSet, ModelCacheService
from core.model_resource_registry import ModelResourceRegistry, inspect_model_resource
from core.model_storage_policy import save_policy
from core.model_use_leases import cache_state, pinned_entries
from test_comfy_video_runtime import _fixture, FakeProcess


@pytest.fixture(autouse=True)
def isolate_claim():
    runtime._active_process = runtime._recovery_receipt = None
    yield
    runtime._active_process = runtime._recovery_receipt = None


def fixture(tmp_path, monkeypatch, tiered=True):
    config = _fixture(tmp_path)
    # This synthetic catalog is injected only by the test. Production accepts
    # the immutable official source catalog, not caller-supplied hashes.
    hashes = {p: hashlib.sha256((Path(config.source_root) / p).read_bytes()).hexdigest() for p in runtime.SOURCE_FILES}
    monkeypatch.setattr(runtime, "LOADER_SOURCE_HASHES", hashes)
    registry = ModelResourceRegistry(tmp_path / "registry" / "models.json")
    resources = []
    for slot, role in (("transformer", "unet"), ("text_encoder", "text_encoder"), ("vae", "vae")):
        path = Path(getattr(config, slot).path)
        identity = registry.register(inspect_model_resource(path), role=role, family="wan2.2", expected_registry=registry.snapshot()[1])
        resources.append(CacheResource(identity, path, role, "wan2.2", "Video"))
    if tiered:
        save_policy(registry, {"mode": "tiered", "fast_root": str(tmp_path / "fast"),
            "cache_limit_bytes": 1024**3, "minimum_free_bytes": 0}, expected_registry=registry.snapshot()[1])
    required = ModelRequirementSet(tuple(resources), "adapter_qualified", "wan-native", ADAPTER_VERSION, "synthetic-request")
    resolver = lambda *args: required.resources
    lifecycle = ComfyVideoLifecycle(registry, requirement_resolver=resolver)
    owner_root = tmp_path / "owner"; owner_root.mkdir()
    return lifecycle, config, required, owner_root


def prepared(tmp_path, monkeypatch, tiered=True):
    lifecycle, config, required, owner_root = fixture(tmp_path, monkeypatch, tiered)
    review = lifecycle.preview(config, required)
    assert review.can_prepare, [(row.status, row.reason) for row in review.cache_preview.rows]
    status = lifecycle.prepare(review, owner_root, confirmed=True)
    return lifecycle, config, required, status


def launch_fake(lifecycle, status):
    process = FakeProcess()
    def popen(argv, **kwargs):
        launch = Path(argv[-2]); value = supervisor.load_contract(launch)
        supervisor.publish(launch.parent / "supervisor-started.json", {
            "schema": supervisor.SCHEMA, "launch_digest": supervisor.digest(value), "nonce": value["nonce"],
            "run_id": value["run_id"], "supervisor_pid": process.pid, "child_pid": 42000})
        return process
    receipt = lifecycle.start(status.locator, confirmed=True, popen=popen)
    return receipt, process


def stopped_witness(lifecycle, locator):
    _, intent, _, _, state = lifecycle._read(locator)
    workspace, contract = lifecycle._launch_contract(intent, state)
    started = json.loads(supervisor.read(workspace / "supervisor-started.json"))
    supervisor.publish(workspace / "supervisor-terminal.json", {**started, "tree_empty": True, "reason": "stopped"})
    return workspace, contract


def test_complete_set_preparation_uses_explicit_fast_mapping_and_preserves_archive(tmp_path, monkeypatch):
    life, config, required, status = prepared(tmp_path, monkeypatch)
    assert status.state == "bound" and len(status.bindings) == 3
    state = cache_state(life.registry.snapshot()[0])
    assert len(pinned_entries(state)) == 3
    assert all(Path(path).is_relative_to(tmp_path / "fast") for _, path in status.bindings)
    assert all(item.archive_path.exists() for item in required.resources)
    assert not Path(config.workspace_root).exists()
    with pytest.raises(ValueError, match="Confirm"):
        life.start(status.locator)
    with pytest.raises(ValueError, match="Confirm"):
        life.discard_unstarted(status.locator)
    assert life.discard_unstarted(status.locator, confirmed=True).state == "discarded"
    assert not pinned_entries(cache_state(life.registry.snapshot()[0]))
    assert life.discard_unstarted(status.locator, confirmed=True).state == "discarded"


def test_single_location_stays_in_place(tmp_path, monkeypatch):
    life, _, required, status = prepared(tmp_path, monkeypatch, tiered=False)
    assert dict(status.bindings) == {r.resource_id: str(r.archive_path) for r in required.resources}
    assert not (tmp_path / "fast").exists()
    life.discard_unstarted(status.locator, confirmed=True)


def test_submitted_runtime_retains_pins_until_positive_terminal_recovery(tmp_path, monkeypatch):
    life, _, _, status = prepared(tmp_path, monkeypatch)
    held, process = launch_fake(life, status)
    assert life.status(status.locator).state == "submitted"
    with pytest.raises(ValueError, match="cannot be discarded"):
        life.discard_unstarted(status.locator, confirmed=True)
    with pytest.raises(FileNotFoundError): life.recover(status.locator, confirmed=True)
    process.alive = False  # Parent disappearance is not the retained tree witness.
    with pytest.raises(FileNotFoundError): life.recover(status.locator, confirmed=True)
    assert len(pinned_entries(cache_state(life.registry.snapshot()[0]))) == 3
    stopped_witness(life, status.locator)
    reopened = ComfyVideoLifecycle(life.registry, requirement_resolver=life.requirement_resolver)
    assert reopened.recover(status.locator, confirmed=True).state == "stopped"
    assert reopened.recover(status.locator, confirmed=True).state == "stopped"
    assert not pinned_entries(cache_state(life.registry.snapshot()[0]))
    with pytest.raises(ValueError): reopened.start(status.locator, confirmed=True)


def test_owned_endpoint_identity_cannot_be_replaced_by_same_port_server(tmp_path, monkeypatch):
    life, _, _, status = prepared(tmp_path, monkeypatch)
    held, _ = launch_fake(life, status)
    _, intent, _, _, state = life._read(status.locator)
    expected = {"contract": runtime.LOADER_CONTRACT, "binding_digest": state["binding_digest"], "nonce": intent["nonce"], "pid": 42000}
    identity = life.verify(status.locator, held, identity_reader=lambda route: expected)
    assert identity["execution_id"] == status.execution_id and len(identity["resource_ids"]) == 3
    with pytest.raises(ValueError, match="loopback"):
        life.verify(status.locator, held, identity_reader=lambda route: {**expected, "pid": 1})
    assert len(pinned_entries(cache_state(life.registry.snapshot()[0]))) == 3


def test_protected_launch_does_not_persist_or_pass_inherited_credentials(tmp_path, monkeypatch):
    monkeypatch.setenv('UNRELATED_API_TOKEN', 'synthetic-secret')
    life, _, _, status = prepared(tmp_path, monkeypatch)
    launch_fake(life, status)
    _, intent, _, _, state = life._read(status.locator)
    _, contract = life._launch_contract(intent, state)
    assert 'UNRELATED_API_TOKEN' not in contract['environment']
    assert 'synthetic-secret' not in supervisor.encoded(contract).decode()


def test_mutated_supervisor_command_cannot_authorize_stop_or_release(tmp_path, monkeypatch):
    life, _, _, status = prepared(tmp_path, monkeypatch)
    launch_fake(life, status)
    _, intent, _, _, state = life._read(status.locator)
    workspace, contract = life._launch_contract(intent, state)
    contract["command"][-1] = "foreign"
    (workspace / "supervisor-launch.json").write_bytes(supervisor.encoded(contract))
    with pytest.raises(ValueError, match="reserved runtime"):
        life.stop(status.locator, confirmed=True, timeout_seconds=0)
    assert len(pinned_entries(cache_state(life.registry.snapshot()[0]))) == 3


def test_stale_review_and_changed_binding_never_launch(tmp_path, monkeypatch):
    life, config, required, root = fixture(tmp_path, monkeypatch)
    review = life.preview(config, required)
    with pytest.raises(ValueError, match="controller"):
        life.prepare(replace(review, message="tampered"), root, confirmed=True)
    status = life.prepare(review, root, confirmed=True)
    Path(status.bindings[0][1]).write_bytes(b"changed")
    with pytest.raises((ValueError, RuntimeError)):
        life.start(status.locator, confirmed=True, popen=lambda *a, **k: pytest.fail("must not launch"))
    assert life.status(status.locator).state == "bound"


def test_stale_intent_and_foreign_locator_are_held(tmp_path, monkeypatch):
    life, _, _, status = prepared(tmp_path, monkeypatch)
    altered = json.loads(status.locator.read_bytes()); altered["nonce"] = "f" * 32
    status.locator.write_bytes(supervisor.encoded(altered))
    with pytest.raises(ValueError, match="canonical reservation"):
        life.discard_unstarted(status.locator, confirmed=True)
    with pytest.raises(ValueError, match="locator"):
        life.status(status.locator.with_name("foreign.json"))
    assert len(pinned_entries(cache_state(life.registry.snapshot()[0]))) == 3


def test_source_and_requirement_qualification_cannot_be_caller_booleans(tmp_path, monkeypatch):
    life, config, required, _ = fixture(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match="qualified"):
        life.preview(config, replace(required, qualification="unknown"))
    with pytest.raises(ValueError, match="identities"):
        life.preview(replace(config, vae=replace(config.vae, sha256="e" * 64)), required)
    monkeypatch.setattr(runtime, "LOADER_SOURCE_HASHES", {**runtime.LOADER_SOURCE_HASHES, "nodes.py": "f" * 64})
    with pytest.raises(ValueError, match="pinned qualified"):
        life.preview(config, required)


def test_failed_native_start_remains_submitted_and_cannot_unpin_by_discard(tmp_path, monkeypatch):
    life, _, _, status = prepared(tmp_path, monkeypatch)
    def fail(*args, **kwargs): raise OSError("synthetic spawn failure")
    with pytest.raises(OSError): life.start(status.locator, confirmed=True, popen=fail)
    assert life.status(status.locator).state == "submitted"
    with pytest.raises(ValueError): life.discard_unstarted(status.locator, confirmed=True)
    assert len(pinned_entries(cache_state(life.registry.snapshot()[0]))) == 3


def test_stop_timeout_retains_owner_and_exact_replayed_command(tmp_path, monkeypatch):
    life, _, _, status = prepared(tmp_path, monkeypatch)
    launch_fake(life, status)
    with pytest.raises(ValueError, match="not yet proven"):
        life.stop(status.locator, confirmed=True, timeout_seconds=0)
    stopped_witness(life, status.locator)
    assert life.stop(status.locator, confirmed=True).state == "stopped"


def test_terminal_claim_cannot_release_a_still_active_contained_tree(tmp_path, monkeypatch):
    from core.training_process_windows import WindowsTrainingJob
    life, _, _, status = prepared(tmp_path, monkeypatch)
    launch_fake(life, status)
    stopped_witness(life, status.locator)
    monkeypatch.setattr(WindowsTrainingJob, 'active_named', staticmethod(lambda name: 1))
    with pytest.raises(ValueError, match='still has consumers'):
        life.recover(status.locator, confirmed=True)
    assert len(pinned_entries(cache_state(life.registry.snapshot()[0]))) == 3


def test_foreign_journal_path_is_rejected_before_filesystem_probe(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(supervisor, 'checked_path', lambda path: calls.append(path))
    with pytest.raises(ValueError, match='escaped'):
        ComfyVideoLifecycle._guard_event(tmp_path / INTENT_NAME, tmp_path.parent / 'foreign' / 'runtime-event-secret.json')
    assert calls == []


def test_archive_only_never_copies_or_launches(tmp_path, monkeypatch):
    life, config, required, root = fixture(tmp_path, monkeypatch)
    save_policy(life.registry, {"mode": "tiered", "fast_root": str(tmp_path / "fast"),
        "cache_limit_bytes": 1024**3, "minimum_free_bytes": 0, "default_policy": "archive_only"},
        expected_registry=life.registry.snapshot()[1])
    review = life.preview(config, required)
    assert not review.can_prepare
    with pytest.raises(ValueError, match='whole runtime set'):
        life.prepare(review, root, confirmed=True)
    assert not (tmp_path / 'fast').exists() and not Path(config.workspace_root).exists()


def test_interrupted_copy_reopens_exact_protected_preparation(tmp_path, monkeypatch):
    life, config, required, root = fixture(tmp_path, monkeypatch)
    original = ModelCacheService._save
    fired = []
    def fail_after_save(service, value, token):
        result = original(service, value, token)
        if not fired and any(any(row.get('phase') == 'copying' for row in op.get('members', []))
                             for op in cache_state(value)['operations'].values()):
            fired.append(True)
            raise OSError('synthetic interrupted copy')
        return result
    monkeypatch.setattr(ModelCacheService, '_save', fail_after_save)
    status = life.prepare(life.preview(config, required), root, confirmed=True)
    assert fired and status.state == 'recovery_required'
    assert len(pinned_entries(cache_state(life.registry.snapshot()[0]))) == 3
    monkeypatch.setattr(ModelCacheService, '_save', original)
    reopened = ComfyVideoLifecycle(life.registry, requirement_resolver=life.requirement_resolver)
    assert reopened.recover(status.locator, confirmed=True).state == 'bound'
    assert not Path(config.workspace_root).exists()


def test_another_retained_runtime_cannot_be_bypassed_after_controller_restart(tmp_path, monkeypatch):
    life, config, required, status = prepared(tmp_path, monkeypatch)
    launch_fake(life, status)
    reopened = ComfyVideoLifecycle(life.registry, requirement_resolver=life.requirement_resolver)
    other = tmp_path / 'owner-two'; other.mkdir()
    alternate = replace(config, workspace_root=tmp_path / 'runtime-two', port=8190)
    second = reopened.prepare(reopened.preview(alternate, required), other, confirmed=True)
    with pytest.raises(ValueError, match='Another retained'):
        reopened.start(second.locator, confirmed=True, popen=lambda *a, **k: pytest.fail('foreign active owner'))
    assert not Path(alternate.workspace_root).exists()


def orphaned_intent(tmp_path, monkeypatch):
    life, config, required, root = fixture(tmp_path, monkeypatch)
    review = life.preview(config, required)
    def cancel(*args):
        raise InterruptedError("Synthetic cancellation during issuer reconstruction")
    life.requirement_resolver = cancel
    with pytest.raises(InterruptedError):
        life.prepare(review, root, confirmed=True)
    return life, config, required, root / INTENT_NAME


def test_cancelled_issuer_before_cache_receipt_can_be_reopened_and_discarded(tmp_path, monkeypatch):
    from core.model_execution_cache import RECEIPT_NAME
    life, config, _, locator = orphaned_intent(tmp_path, monkeypatch)
    assert locator.is_file() and not (locator.parent / RECEIPT_NAME).exists()
    before = life.registry.snapshot()
    reopened = ComfyVideoLifecycle(life.registry, requirement_resolver=life.requirement_resolver)
    assert reopened.status(locator).state == "unreserved"
    assert reopened.recover(locator, confirmed=True).state == "unreserved"
    closed = reopened.discard_unstarted(locator, confirmed=True)
    assert closed.state == "discarded" and closed.protected_mode is False
    assert not closed.bindings and not closed.execution_id
    assert reopened.discard_unstarted(locator, confirmed=True) == closed
    assert reopened.status(locator) == closed
    assert life.registry.snapshot() == before
    assert not Path(config.workspace_root).exists()
    with pytest.raises(ValueError, match="closed"):
        reopened.start(locator, confirmed=True)


def test_precreation_locator_can_be_closed_without_inventing_a_reservation(tmp_path, monkeypatch):
    life, config, required, _ = fixture(tmp_path, monkeypatch)
    locator = tmp_path / "worker-never-created-this" / INTENT_NAME
    before = life.registry.snapshot()
    assert life.status(locator).state == "unreserved"
    assert not locator.parent.exists()
    assert life.recover(locator, confirmed=True).state == "unreserved"
    assert not locator.parent.exists()
    assert life.discard_unstarted(locator, confirmed=True).state == "discarded"
    assert not locator.exists() and life.registry.snapshot() == before
    review = life.preview(config, required)
    with pytest.raises(ValueError, match="closed"):
        life.prepare(review, locator.parent, confirmed=True)


@pytest.mark.parametrize("submitted", [False, True])
@pytest.mark.parametrize("remove_intent", [False, True])
def test_missing_reserved_receipt_never_authorizes_orphan_discard(tmp_path, monkeypatch, submitted, remove_intent):
    from core.model_execution_cache import RECEIPT_NAME
    life, _, _, status = prepared(tmp_path, monkeypatch)
    if submitted:
        launch_fake(life, status)
    (status.locator.parent / RECEIPT_NAME).unlink()
    if remove_intent:
        status.locator.unlink()
    before = life.registry.snapshot()
    for operation in (lambda: life.status(status.locator),
                      lambda: life.recover(status.locator, confirmed=True),
                      lambda: life.discard_unstarted(status.locator, confirmed=True)):
        with pytest.raises(ValueError, match="missing its original receipt"):
            operation()
    assert life.registry.snapshot() == before
    assert len(pinned_entries(cache_state(before[0]))) == 3


def test_closed_unreserved_intent_and_marker_cannot_be_changed(tmp_path, monkeypatch):
    from core.comfy_video_lifecycle import UNRESERVED_CLOSE_NAME
    life, _, _, locator = orphaned_intent(tmp_path, monkeypatch)
    life.discard_unstarted(locator, confirmed=True)
    original = locator.read_bytes()
    changed = json.loads(original); changed["nonce"] = "e" * 32
    locator.write_text(json.dumps(changed), encoding="utf-8")
    with pytest.raises(ValueError, match="closure no longer matches"):
        life.status(locator)
    locator.write_bytes(original)
    marker = locator.parent / UNRESERVED_CLOSE_NAME
    value = json.loads(marker.read_bytes()); value["intent_digest"] = None
    marker.write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(ValueError, match="closure no longer matches"):
        life.discard_unstarted(locator, confirmed=True)


def test_unreserved_classification_rechecks_when_cache_receipt_appears(tmp_path, monkeypatch):
    from core.model_execution_cache import RECEIPT_NAME
    life, _, _, locator = orphaned_intent(tmp_path, monkeypatch)
    snapshot = life.registry.snapshot
    def publication_race():
        result = snapshot()
        (locator.parent / RECEIPT_NAME).write_bytes(b"incomplete publication remains held")
        return result
    monkeypatch.setattr(life.registry, "snapshot", publication_race)
    with pytest.raises((ValueError, RuntimeError)):
        life.discard_unstarted(locator, confirmed=True)
    from core.comfy_video_lifecycle import UNRESERVED_CLOSE_NAME
    assert not (locator.parent / UNRESERVED_CLOSE_NAME).exists()


@pytest.mark.parametrize("tiered", [False, True])
def test_bound_config_restores_exact_setup_without_probing_models_or_source(tmp_path, monkeypatch, tiered):
    life, config, _, status = prepared(tmp_path, monkeypatch, tiered=tiered)
    reopened = ComfyVideoLifecycle(life.registry, requirement_resolver=life.requirement_resolver)
    before = life.registry.snapshot()
    source_stat = Path.stat
    blocked = (Path(config.source_root), Path(config.python_runtime_root), Path(config.workspace_root),
               *(Path(path) for _, path in status.bindings))
    def metadata_only(path, *args, **kwargs):
        if any(path == root or root in path.parents for root in blocked):
            pytest.fail("Display projection probed a runtime/model path")
        return source_stat(path, *args, **kwargs)
    monkeypatch.setattr(Path, "stat", metadata_only)
    monkeypatch.setattr(runtime, "preview_runtime", lambda *a, **k: pytest.fail("Display preview must not rehash"))
    projected = reopened.bound_config(status.locator)
    assert projected.protected_loader is True
    assert projected.source_root == str(config.source_root)
    assert projected.python_executable == str(config.python_executable)
    assert projected.workspace_root == str(config.workspace_root)
    assert projected.port == config.port and projected.required_free_bytes == config.required_free_bytes
    assert {"sha256:" + getattr(projected, role).sha256: getattr(projected, role).path
        for role in ("transformer", "text_encoder", "vae")} == dict(status.bindings)
    assert reopened.bound_config(status.locator) == projected
    assert reopened.bound_config(status.locator) is not projected
    assert life.registry.snapshot() == before


@pytest.mark.parametrize("state", ["submitted", "discarded", "prepared"])
def test_bound_config_refuses_other_lifecycle_phases(tmp_path, monkeypatch, state):
    life, _, _, status = prepared(tmp_path, monkeypatch)
    if state == "submitted":
        launch_fake(life, status)
    elif state == "discarded":
        life.discard_unstarted(status.locator, confirmed=True)
    else:
        locator, intent, receipt, record, _ = life._read(status.locator)
        life._event(locator, intent, receipt, record, "prepared")
    with pytest.raises(ValueError, match="active, completely bound unstarted"):
        life.bound_config(status.locator)


@pytest.mark.parametrize("change", ["setup", "model", "identity", "binding", "fingerprint", "journal", "cache_incomplete"])
def test_bound_config_rejects_mismatched_or_stale_retained_evidence(tmp_path, monkeypatch, change):
    life, _, _, status = prepared(tmp_path, monkeypatch)
    locator, intent, receipt, record, state = life._read(status.locator)
    if change in {"setup", "model", "identity"}:
        if change == "setup": state["config"]["source_root"] = str(tmp_path / "foreign-source")
        elif change == "model": state["config"]["vae"]["path"] = str(tmp_path / "foreign-vae.safetensors")
        else: state["config"]["vae"]["sha256"] = "e" * 64
        life._event(locator, intent, receipt, record, "bound", config=state["config"],
            runtime_fingerprint=state["runtime_fingerprint"], binding_digest=state["binding_digest"])
    elif change == "journal":
        Path(record["review_path"]).write_bytes(b"{}")
    else:
        with life.registry._writer():
            value, token = life.registry.snapshot()
            changed = cache_state(value)["leases"][receipt["execution_id"]]
            if change == "cache_incomplete": cache_state(value)["operations"][changed["operation_id"]]["phase"] = "copying"
            elif change == "binding": changed["bindings"][0][1] = str(tmp_path / "foreign.safetensors")
            else: changed["plan_fingerprint"] = "a" * 64
            life.registry._save(value, token)
    with pytest.raises(ValueError):
        life.bound_config(status.locator)


def test_bound_config_detects_replacement_during_projection(tmp_path, monkeypatch):
    life, _, _, status = prepared(tmp_path, monkeypatch)
    read = life._read
    reads = 0
    def changed(locator):
        nonlocal reads
        result = read(locator)
        reads += 1
        if reads == 2:
            result[3]["updated_at"] = "synthetic concurrent change"
        return result
    monkeypatch.setattr(life, "_read", changed)
    with pytest.raises(ValueError, match="changed while restoring"):
        life.bound_config(status.locator)


def test_bound_config_honors_new_protected_boundaries_without_probing_them(tmp_path, monkeypatch):
    life, config, _, status = prepared(tmp_path, monkeypatch)
    reopened = ComfyVideoLifecycle(life.registry, requirement_resolver=life.requirement_resolver,
        protected_roots=(config.source_root,))
    with pytest.raises(ValueError, match="protected location"):
        reopened.bound_config(status.locator)
