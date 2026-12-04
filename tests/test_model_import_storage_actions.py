"""Production storage ports with tiny synthetic files and fake Swarm transport."""
from copy import deepcopy
from dataclasses import asdict, replace
import json
import os
from pathlib import Path

import pytest

from core.model_engine_locations import project_swarm_hot_folders, SWARM_PATH_REVISION
from core.model_import_actions import ImportActionEnvironment
from core.model_import_plan import ActionContext, ImportStep, StepResult
from core.model_import_storage_actions import (
    MovePort, ManualCachePort, PathsPort, move_effects, manual_cache_effects,
    paths_effects, proven_relocated_path, storage_ports,
)
from core.model_resource_registry import ModelResourceError, ModelResourceRegistry, inspect_model_resource
from core.model_storage_policy import save_policy
from core.model_use_leases import ModelUseLeaseService, cache_state
from core.swarm_model_paths import SwarmModelPaths
from tests.test_model_workspace import model_bytes
from tests.test_swarm_model_paths import FakeManager, FakeTransport

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Canonical Windows model file operations")


@pytest.fixture
def owner(tmp_path):
    transport = FakeTransport()
    manager = FakeManager(tmp_path, transport)
    manager.record["source_revision"] = SWARM_PATH_REVISION
    manager.save()
    registry = ModelResourceRegistry(tmp_path / "registry" / "models.json")
    paths = SwarmModelPaths(manager)
    env = ImportActionEnvironment(registry, paths)
    source = tmp_path / "archive" / "example.safetensors"
    source.parent.mkdir()
    source.write_bytes(model_bytes())
    identity = registry.register(inspect_model_resource(source), role="checkpoint", family="SDXL", expected_registry=registry.snapshot()[1])
    env.workspace.save_destinations(str(tmp_path / "organized"), {}, expected_registry=registry.snapshot()[1])
    return env, transport, source, identity


def context(env, *, completed=(), prior_receipt=None):
    return ActionContext(env.source_binding_reader(), env.registry.snapshot()[1], tuple(completed), prior_receipt)


def move_step(env, source, identity, *, depends_on=()):
    choices = {"selection": {"resource_id": identity, "source": str(source), "role": "checkpoint",
        "family": "SDXL", "media_type": "Images"},
        "destination": str(env.registry.path.parent.parent / "organized" / source.name)}
    return ImportStep("move", "move", depends_on, choices, move_effects(choices, env.registry.snapshot()[0]))


def cache_step(env, source, identity):
    save_policy(env.registry, {"mode": "tiered", "fast_root": str(source.parent.parent / "fast"),
        "cache_limit_bytes": 1024**3, "minimum_free_bytes": 0}, expected_registry=env.registry.snapshot()[1])
    choices = {"requirements": {"resources": [{"resource_id": identity, "archive_path": str(source),
        "role": "checkpoint", "family": "SDXL", "media_type": "Images"}]}, "approved_cleanup": []}
    return ImportStep("cache", "manual_cache", (), choices, manual_cache_effects(choices, env.registry.snapshot()[0]))


def execute(port, step, ctx):
    preview = port.preview(step, ctx)
    assert preview.status == "ready", preview.message
    refs = []
    result = port.execute(step, preview, ctx, on_started=refs.append)
    assert len(refs) == 1
    return result, refs[0]


def completed(step, outcome, receipt):
    return StepResult(step.step_id, outcome.status, deepcopy(outcome.effects), outcome.registry_token, receipt)


def single_paths_step(env):
    inventory = env.paths.read()
    values = dict(inventory.values, sdmodelfolder="new-model-location")
    choices = {"mode": "single", "inventory": asdict(inventory), "values": values,
        "model_root": inventory.model_root, "prepared_steps": []}
    return ImportStep("paths", "paths", (), choices, paths_effects(choices, env.registry.snapshot()[0]))


def test_real_move_reconciles_and_resolves_missing_registration_path(owner):
    env, _, source, identity = owner
    port, step = MovePort(env), move_step(env, source, identity)
    old_context = context(env)
    outcome, receipt = execute(port, step, old_context)
    assert outcome.status == "completed" and not source.exists()
    result = port.reconcile(step, receipt, old_context)
    assert result.status == "completed" and result.registry_token != old_context.registry_token
    proven = proven_relocated_path(env, context(env, completed=(completed(step, result, receipt),)), identity, source)
    assert proven == Path(step.choices["destination"])
    assert proven.read_bytes() == model_bytes()


def test_move_changed_destination_or_bytes_cannot_be_reported_complete(owner):
    env, _, source, identity = owner
    port, step = MovePort(env), move_step(env, source, identity)
    wrong = replace(step, choices={**step.choices, "destination": str(source.parent / "other.safetensors")})
    with pytest.raises(ModelResourceError, match="consequences"):
        port.preview(wrong, context(env))
    outcome, receipt = execute(port, step, context(env))
    Path(step.choices["destination"]).write_bytes(model_bytes() + b"changed")
    with pytest.raises(ModelResourceError):
        port.reconcile(step, receipt, context(env))


def test_failed_move_binding_keeps_original_and_holds_prepared_attempt(owner):
    env, _, source, identity = owner
    port, step, refs = MovePort(env), move_step(env, source, identity), []
    ctx = context(env)
    preview = port.preview(step, ctx)
    def fail(reference):
        refs.append(reference)
        raise OSError("import journal full")
    result = port.execute(step, preview, ctx, on_started=fail)
    assert result.status == "recoverable" and source.exists()
    held = port.reconcile(step, refs[0], context(env))
    assert held.status == "held" and not Path(step.choices["destination"]).exists()


def test_bound_move_recovery_reuses_exact_operation(owner, monkeypatch):
    env, _, source, identity = owner
    port, step = MovePort(env), move_step(env, source, identity)
    original = env.relocation._save_phase
    fired = []
    def stop(value, token, operation, phase, **fields):
        token = original(value, token, operation, phase, **fields)
        if phase == "verified_staged" and not fired:
            fired.append(True)
            raise OSError("synthetic interruption")
        return token
    monkeypatch.setattr(env.relocation, "_save_phase", stop)
    result, receipt = execute(port, step, context(env))
    assert result.status == "recoverable"
    monkeypatch.setattr(env.relocation, "_save_phase", original)
    assert port.reconcile(step, receipt, context(env)).status == "recoverable"
    final, recovered_receipt = execute(port, step, context(env, prior_receipt=receipt))
    assert final.status == "completed" and recovered_receipt == receipt


def test_waiting_prerequisite_performs_no_model_inspection(owner, monkeypatch):
    env, _, source, identity = owner
    step = move_step(env, source, identity, depends_on=("registration",))
    monkeypatch.setattr(env.relocation, "preview", lambda *_a, **_k: pytest.fail("Unfinished dependency inspected"))
    result = MovePort(env).preview(step, context(env))
    assert result.status == "waiting" and result.effects == step.expected_effects


def test_manual_cache_retains_unknown_qualification_and_original_pin(owner):
    env, _, source, identity = owner
    port, step = ManualCachePort(env), cache_step(env, source, identity)
    outcome, receipt = execute(port, step, context(env))
    assert outcome.status == "completed" and source.exists()
    assert outcome.effects["qualification"] == "unknown"
    assert port.reconcile(step, receipt, context(env)).status == "completed"
    operation = cache_state(env.registry.snapshot()[0])["operations"][receipt.operation_id]
    leases = ModelUseLeaseService(env.registry)
    leases.release(leases.preview_release(operation["manual_pin_id"]), confirmed=True)
    with pytest.raises(ModelResourceError, match="pin"):
        port.reconcile(step, receipt, context(env))


def test_manual_cache_reconciliation_also_verifies_retained_archive(owner):
    env, _, source, identity = owner
    port, step = ManualCachePort(env), cache_step(env, source, identity)
    _, receipt = execute(port, step, context(env))
    source.write_bytes(model_bytes() + b"changed-original")
    with pytest.raises(ModelResourceError):
        port.reconcile(step, receipt, context(env))


def test_move_then_cache_proves_latest_token_before_earlier_move(owner):
    env, _, source, identity = owner
    move = move_step(env, source, identity)
    moved, move_receipt = execute(MovePort(env), move, context(env))
    destination = Path(move.choices["destination"])
    cache = cache_step(env, destination, identity)
    copied, cache_receipt = execute(ManualCachePort(env), cache, context(env))
    latest = ManualCachePort(env).reconcile(cache, cache_receipt, context(env))
    proven_cache = completed(cache, latest, cache_receipt)
    earlier = MovePort(env).reconcile(move, move_receipt, context(env, completed=(proven_cache,)))
    assert latest.status == earlier.status == "completed"
    assert latest.registry_token == earlier.registry_token
    assert proven_relocated_path(env, context(env, completed=(proven_cache, completed(move, earlier, move_receipt))),
        identity, source) == destination


@pytest.mark.parametrize("change", ["qualification", "cleanup", "destination"])
def test_manual_cache_cannot_invent_qualification_cleanup_or_changed_effects(owner, change):
    env, _, source, identity = owner
    step = cache_step(env, source, identity)
    choices = deepcopy(step.choices)
    if change == "qualification": choices["requirements"]["qualification"] = "adapter_qualified"
    if change == "cleanup": choices["approved_cleanup"] = ["unreviewed-victim"]
    if change == "destination": step = replace(step, expected_effects={**step.expected_effects, "destinations": [str(source)]})
    with pytest.raises(ModelResourceError):
        ManualCachePort(env).preview(replace(step, choices=choices), context(env))
    assert not cache_state(env.registry.snapshot()[0])["operations"]


def test_manual_cache_recovery_never_starts_a_second_operation(owner):
    env, _, source, identity = owner
    port, step, refs = ManualCachePort(env), cache_step(env, source, identity), []
    ctx = context(env)
    def fail(reference):
        refs.append(reference)
        raise OSError("could not record import binding")
    result = port.execute(step, port.preview(step, ctx), ctx, on_started=fail)
    assert result.status == "recoverable"
    assert port.reconcile(step, refs[0], context(env)).status == "recoverable"
    final, receipt = execute(port, step, context(env, prior_receipt=refs[0]))
    assert final.status == "completed" and receipt == refs[0]
    assert len(cache_state(env.registry.snapshot()[0])["operations"]) == 1


def test_single_paths_apply_then_reconcile_does_not_resend(owner):
    env, transport, _, _ = owner
    step, port = single_paths_step(env), PathsPort(env)
    result, receipt = execute(port, step, context(env))
    assert result.status == "completed"
    assert port.reconcile(step, receipt, context(env)).status == "completed"
    assert len([call for call in transport.calls if call[0] == "ChangeServerSettings"]) == 1


@pytest.mark.parametrize("mode,status", [("lost_after", "completed"), ("lost_before", "held")])
def test_uncertain_settings_reconciles_without_resend(owner, mode, status):
    env, transport, _, _ = owner
    step, port, refs = single_paths_step(env), PathsPort(env), []
    ctx = context(env)
    preview = port.preview(step, ctx)
    transport.send_mode = mode
    with pytest.raises(RuntimeError, match="uncertain"):
        port.execute(step, preview, ctx, on_started=refs.append)
    assert port.reconcile(step, refs[0], context(env)).status == status
    assert len([call for call in transport.calls if call[0] == "ChangeServerSettings"]) == 1


def tiered_paths(env, source, identity):
    step = cache_step(env, source, identity)
    result, receipt = execute(ManualCachePort(env), step, context(env))
    prior = completed(step, result, receipt)
    value, token = env.registry.snapshot()
    inventory = env.paths.read()
    projection = project_swarm_hot_folders(value, inventory, (receipt.operation_id,), registry_token=token)
    assert not projection.held
    choices = {"mode": "tiered", "inventory": asdict(inventory), "values": projection.values,
        "model_root": projection.after_model_root, "prepared_steps": [step.step_id]}
    entries = cache_state(value)["entries"]
    exposure = [{"resource_id": entries[key]["resource_id"], "path": entries[key]["path"],
        "contexts": entries[key]["contexts"]} for key in projection.entry_ids]
    paths = ImportStep("paths", "paths", (step.step_id,), choices, paths_effects(choices, value, exposed_resources=exposure))
    return paths, prior


def test_tiered_paths_requires_exact_exposure_and_preserves_manual_pin(owner):
    env, transport, source, identity = owner
    step, prior = tiered_paths(env, source, identity)
    ctx = context(env, completed=(prior,))
    wrong = replace(step, expected_effects={**step.expected_effects, "exposed_resources": []})
    with pytest.raises(ModelResourceError, match="consequences"):
        PathsPort(env).preview(wrong, ctx)
    result, receipt = execute(PathsPort(env), step, ctx)
    assert result.status == "completed" and transport.root == step.choices["model_root"]
    assert PathsPort(env).reconcile(step, receipt, ctx).status == "completed"
    # Latest owner must prove its own dependencies before the engine has
    # independently re-established earlier completed steps on reopen.
    assert PathsPort(env).reconcile(step, receipt, context(env)).status == "completed"
    missing = replace(receipt, evidence={"canonical_reference": receipt.evidence["canonical_reference"]})
    with pytest.raises(ModelResourceError, match="dependency references"):
        PathsPort(env).reconcile(step, missing, context(env))
    assert source.exists()
    operation = cache_state(env.registry.snapshot()[0])["operations"][prior.receipt.operation_id]
    pin = cache_state(env.registry.snapshot()[0])["leases"][operation["manual_pin_id"]]
    assert pin["state"] == "active" and pin["kind"] == "manual"


def test_tiered_paths_pin_release_blocks_settings_before_send(owner):
    env, transport, source, identity = owner
    step, prior = tiered_paths(env, source, identity)
    operation = cache_state(env.registry.snapshot()[0])["operations"][prior.receipt.operation_id]
    leases = ModelUseLeaseService(env.registry)
    leases.release(leases.preview_release(operation["manual_pin_id"]), confirmed=True)
    with pytest.raises(ModelResourceError, match="manual"):
        PathsPort(env).preview(step, context(env, completed=(prior,)))
    assert all(call[0] != "ChangeServerSettings" for call in transport.calls)


def test_source_enrollment_drift_prevents_storage_preview(owner):
    env, _, source, identity = owner
    step, ctx = move_step(env, source, identity), context(env)
    env.paths.manager.record["adopted_at"] = "other-enrollment"
    env.paths.manager.save()
    with pytest.raises(ModelResourceError, match="source changed"):
        MovePort(env).preview(step, ctx)
    assert source.exists() and set(storage_ports(env)) == {"move", "manual_cache", "paths"}


def qualified_cache_fixture(tmp_path, monkeypatch, *, cleanup=False):
    from tests.test_model_companion_readiness import rig
    from core.model_cache import CacheResource, ModelRequirementSet
    from test_model_cache_capacity import remember
    registry, request, companions = rig(tmp_path, monkeypatch)
    manager = FakeManager(tmp_path, FakeTransport())
    env = ImportActionEnvironment(registry, SwarmModelPaths(manager))
    env.companions = companions
    save_policy(registry, {"mode": "tiered", "fast_root": str(tmp_path / "fast"),
        "cache_limit_bytes": 1024**3, "minimum_free_bytes": 0}, expected_registry=registry.snapshot()[1])
    victim = None
    if cleanup:
        path = tmp_path / "archive" / "victim.safetensors"
        path.write_bytes(model_bytes())
        identity = registry.register(inspect_model_resource(path), role="lora", family="SDXL", expected_registry=registry.snapshot()[1])
        incoming = ModelRequirementSet((CacheResource(identity, path, "lora", "SDXL"),))
        victim = env.cache.apply_prepare(env.cache.preview_prepare(incoming, expected_registry=registry.snapshot()[1]), confirmed=True)
        assert victim.status == "complete"
        leases = ModelUseLeaseService(registry)
        leases.release(leases.preview_release(victim.manual_pin_id), confirmed=True)
        remember(registry, identity, "storage-port-cleanup-fixture")
        size = sum(Path(choice.path).stat().st_size for choice in request.choices)
        save_policy(registry, {"automatic_cleanup": "least_used", "cache_limit_bytes": size}, expected_registry=registry.snapshot()[1])
    request_data = asdict(request)
    request_data.pop("choices")
    resources = [{"resource_id": row.resource_id, "archive_path": row.path, "role": row.role,
        "family": row.family, "media_type": "Images"} for row in sorted(request.choices, key=lambda item: item.slot)]
    choices = {"requirements": {"resources": resources,
        "companion_request": {"request": request_data, "choices": [asdict(row) for row in request.choices]}},
        "approved_cleanup": []}
    if cleanup:
        report = companions.verify(request, expected_registry=registry.snapshot()[1])
        requirements = companions.requirements(report)
        env.cache.requirement_resolver = companions.resolver()
        preview = env.cache.preview_prepare(requirements, expected_registry=registry.snapshot()[1])
        env.cache.requirement_resolver = None
        assert preview.can_prepare and preview.capacity.victims
        choices["approved_cleanup"] = json.loads(json.dumps([asdict(row) for row in preview.capacity.victims], default=str))
    step = ImportStep("qualified_cache", "manual_cache", (), choices, manual_cache_effects(choices, registry.snapshot()[0]))
    return env, step, victim


def test_qualified_cache_reconstructs_real_companions_and_reopens_without_saved_nonce(tmp_path, monkeypatch):
    from core.model_companion_readiness import CompanionReadinessService
    env, step, _ = qualified_cache_fixture(tmp_path, monkeypatch)
    sentinel = object()
    env.cache.requirement_resolver = sentinel
    port = ManualCachePort(env)
    result, receipt = execute(port, step, context(env))
    assert result.status == "completed" and result.effects["qualification"] == "adapter_qualified"
    assert env.cache.requirement_resolver is sentinel
    assert "request_fingerprint" not in json.dumps(result.effects)
    # Recreate the canonical verifier: no old review nonce can be resolved here.
    env.companions = CompanionReadinessService(env.registry)
    assert port.reconcile(step, receipt, context(env)).status == "completed"
    assert env.cache.requirement_resolver is sentinel


@pytest.mark.parametrize("change", ["missing_slot", "wrong_owner", "resource_order", "saved_report"])
def test_qualified_request_drift_cannot_grant_complete_set_authority(tmp_path, monkeypatch, change):
    env, step, _ = qualified_cache_fixture(tmp_path, monkeypatch)
    choices = deepcopy(step.choices)
    payload = choices["requirements"]["companion_request"]
    if change == "missing_slot": payload["choices"].pop()
    if change == "wrong_owner": payload["request"]["workflow_kind"] = "generation"
    if change == "resource_order": choices["requirements"]["resources"].reverse()
    if change == "saved_report": payload["request"]["review_id"] = "invented"
    with pytest.raises(ModelResourceError):
        effects = manual_cache_effects(choices, env.registry.snapshot()[0])
        ManualCachePort(env).preview(replace(step, choices=choices, expected_effects=effects), context(env))
    assert not cache_state(env.registry.snapshot()[0])["operations"]


def test_qualified_cleanup_requires_exact_reviewed_victims(tmp_path, monkeypatch):
    env, step, victim = qualified_cache_fixture(tmp_path, monkeypatch, cleanup=True)
    choices = {**step.choices, "approved_cleanup": []}
    changed = replace(step, choices=choices, expected_effects=manual_cache_effects(choices, env.registry.snapshot()[0]))
    with pytest.raises(ModelResourceError, match="consequences"):
        ManualCachePort(env).preview(changed, context(env))
    assert victim.bindings[0].path.exists()


def test_qualified_cleanup_recovery_retains_same_parent_and_victims(tmp_path, monkeypatch):
    from core.model_companion_readiness import CompanionReadinessService
    env, step, victim = qualified_cache_fixture(tmp_path, monkeypatch, cleanup=True)
    port, refs, ctx = ManualCachePort(env), [], context(env)
    before = port.preview(step, ctx)
    def fail(receipt):
        refs.append(receipt)
        assert victim.bindings[0].path.exists()
        assert receipt.evidence["canonical_reference"]["evidence"]["related_receipts"]
        raise OSError("synthetic binding failure")
    interrupted = port.execute(step, before, ctx, on_started=fail)
    assert interrupted.status == "recoverable" and victim.bindings[0].path.exists()
    env.companions = CompanionReadinessService(env.registry)
    assert port.reconcile(step, refs[0], context(env)).status == "recoverable"
    result, recovered = execute(port, step, context(env, prior_receipt=refs[0]))
    assert result.status == "completed" and recovered == refs[0]
    assert not victim.bindings[0].path.exists()
    assert port.reconcile(step, recovered, context(env)).status == "completed"
    assert len(cache_state(env.registry.snapshot()[0])["operations"]) == 3  # old prepare + exact parent + linked cleanup
