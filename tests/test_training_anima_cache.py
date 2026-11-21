"""Owner-bound Anima preparation, explicit paths and lifecycle with tiny fixtures."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
import os

import pytest

from core import training_anima as anima
from core.model_resource_registry import ModelResourceRegistry, inspect_model_resource, ModelResourceError
from core.model_storage_policy import save_policy
from core.model_use_leases import cache_state
from core.training_process import TrainingProcessResult, TrainingRunJournal, _bytes
from test_training_anima import _fixture, safetensors

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows Anima/cache owner qualification")


def fixture(tmp_path, monkeypatch, *, tiered=True):
    original, selection, settings, package, models = _fixture(tmp_path, monkeypatch)
    # Three distinct tiny files stand in for exact pinned resource identities.
    models[2] = safetensors(tmp_path / "vae.safetensors", changed=False)
    registry = ModelResourceRegistry(tmp_path / "registry/models.json")
    ids = []
    for path, role, family in zip(models, ("unet", "text_encoder", "vae"), ("Anima", "Qwen3", "Qwen-Image")):
        ids.append(registry.register(inspect_model_resource(path), role=role, family=family,
            expected_registry=registry.snapshot()[1]))
    for key, value in zip(("BASE_ID", "QWEN_ID", "VAE_ID"), ids):
        monkeypatch.setattr(anima, key, value)
    selection = replace(selection, base_id=ids[0], qwen_id=ids[1], vae_id=ids[2])
    original.packages.verify(package).manifest["training_configuration"]["target"]["base_model_id"] = ids[0]
    service = anima.AnimaTrainingService(registry, packages=original.packages)
    monkeypatch.setattr(service, "_read_qualification", lambda *a, **k: "c" * 64)
    if tiered:
        save_policy(registry, {"mode": "tiered", "fast_root": str(tmp_path / "fast"),
            "cache_limit_bytes": 1024**3, "minimum_free_bytes": 0}, expected_registry=registry.snapshot()[1])
    return service, selection, settings


def resources(service, selection, settings):
    review = service.cache_review(selection, settings)
    return service.prepare_resources(review, selection.environment_inventory.parent)


def test_fast_bindings_survive_normal_review_reopen_and_explicit_discard(tmp_path, monkeypatch):
    service, selection, settings = fixture(tmp_path, monkeypatch)
    review = service.cache_review(selection, settings)
    assert review.ready and review.new_bytes > 0 and not (tmp_path / "fast").exists()
    result = service.prepare_resources(review, tmp_path)
    assert result.status == "ready" and result.settings == settings
    bound = result.selection
    assert all(tmp_path / "fast" in Path(path).parents for _, path in bound.resource_bindings)
    preview = service.preview(bound, settings)
    assert preview.ready, preview.issues
    prepared = service.prepare(preview, tmp_path, "ordinary")
    reopened, outcome, _ = service.open_review(prepared.preparation_root / "anima-review.json")
    assert reopened == prepared and outcome is None
    resource_reopen = service.open_resources(result.receipt_path)
    assert resource_reopen.selection == bound and resource_reopen.settings == settings
    assert resource_reopen.phase == "bound" and resource_reopen.review_path == prepared.preparation_root / "anima-review.json"
    assert service.cache_discard(prepared) == "released"
    assert not service.preview(bound, settings).ready
    assert all(Path(path).exists() for _, path in bound.resource_bindings)


def test_single_location_keeps_original_paths_but_owns_normal_intent(tmp_path, monkeypatch):
    service, selection, settings = fixture(tmp_path, monkeypatch, tiered=False)
    result = resources(service, selection, settings)
    assert result.status == "ready" and not result.operation_id
    assert all(Path(path).parent == tmp_path for _, path in result.selection.resource_bindings)
    assert service.cache_discard(result.receipt_path) == "released"


def test_tiered_direct_prepare_and_archive_only_cannot_bypass_policy(tmp_path, monkeypatch):
    service, selection, settings = fixture(tmp_path, monkeypatch)
    with pytest.raises(anima.AnimaError, match="Fast resource"):
        service.prepare(service.preview(selection, settings), tmp_path, "unbound")
    save_policy(service.registry, {"default_policy": "archive_only"}, expected_registry=service.registry.snapshot()[1])
    review = service.cache_review(selection, settings)
    assert not review.ready and all(row.status == "held" for row in review.rows)
    with pytest.raises(anima.AnimaError, match="Review"):
        service.prepare_resources(review, tmp_path)


def test_registry_order_does_not_redirect_bound_inputs_and_deleted_receipt_holds(tmp_path, monkeypatch):
    service, selection, settings = fixture(tmp_path, monkeypatch)
    result = resources(service, selection, settings)
    selected = result.selection
    assert service.preview(selected, settings).resource_paths == tuple(dict(selected.resource_bindings)[key]
        for key in (anima.BASE_ID, anima.QWEN_ID, anima.VAE_ID))
    assert not service.preview(replace(selected, resource_bindings=tuple(reversed(selected.resource_bindings))), settings).ready
    result.receipt_path.unlink()  # Exact disposable synthetic fixture only.
    assert service.cache_discard(result.receipt_path) == "uncertain"
    assert cache_state(service.registry.snapshot()[0])["leases"][selected.execution_id]["state"] == "active"


def test_busy_gpu_retry_protects_inputs_and_proven_stop_keeps_result_consumers(tmp_path, monkeypatch):
    service, selection, settings = fixture(tmp_path, monkeypatch)
    result = resources(service, selection, settings)
    prepared = service.prepare(service.preview(result.selection, settings), tmp_path, "run")
    monkeypatch.setattr(service.process, "execute", lambda plan, *a, **k:
        TrainingProcessResult("held", plan.destination, "synthetic busy"))
    held = service.execute(prepared, prepared.plan.fingerprint, object())
    assert held.status == "held"
    record = cache_state(service.registry.snapshot()[0])["leases"][result.selection.execution_id]
    assert record["state"] == "active" and record["phase"] == "bound"
    def stopped(plan, *a, invocation_observer=None, **k):
        invocation_observer()
        plan.destination.mkdir(); (plan.destination / "events").mkdir()
        journal = TrainingRunJournal(plan.destination)
        receipt = service.process._receipt(plan)
        tip = journal.append("reserved", {"plan": receipt, "fingerprint": anima._digest(receipt)}, "")
        tip = journal.append("cancelled", {"tree_stopped": True, "message": "synthetic stopped"}, tip)
        return TrainingProcessResult("cancelled", plan.destination, "synthetic stopped", tree_stopped=True, journal_tip=tip)
    monkeypatch.setattr(service.process, "execute", stopped)
    outcome = service.execute(prepared, prepared.plan.fingerprint, object())
    record = cache_state(service.registry.snapshot()[0])["leases"][result.selection.execution_id]
    assert record["state"] == "active" and record["phase"] == "stopped"
    assert service.cache_discard(prepared, outcome=outcome) == "released"


def test_uncertain_native_invocation_never_uses_absent_pid_or_directory_as_release(tmp_path, monkeypatch):
    service, selection, settings = fixture(tmp_path, monkeypatch)
    result = resources(service, selection, settings)
    prepared = service.prepare(service.preview(result.selection, settings), tmp_path, "run")
    def uncertain(plan, *a, invocation_observer=None, **k):
        invocation_observer()
        raise RuntimeError("synthetic lost containment observation")
    monkeypatch.setattr(service.process, "execute", uncertain)
    with pytest.raises(RuntimeError):
        service.execute(prepared, prepared.plan.fingerprint, object())
    assert service.cache_discard(prepared) == "uncertain"
    assert cache_state(service.registry.snapshot()[0])["leases"][result.selection.execution_id]["state"] == "active"


def test_success_hook_uses_first_admission_exact_inputs_and_verified_output_only(tmp_path, monkeypatch):
    service, selection, settings = fixture(tmp_path, monkeypatch)
    service.usage.set_enabled(True)
    result = resources(service, selection, settings)
    prepared = service.prepare(service.preview(result.selection, settings), tmp_path, "run")
    monkeypatch.setattr(service.process, "execute", lambda plan, *a, **k:
        TrainingProcessResult("held", plan.destination, "synthetic busy"))
    service.execute(prepared, prepared.plan.fingerprint, object())
    first = cache_state(service.registry.snapshot()[0])["leases"][result.selection.execution_id]["usage_admission"]
    assert first and not service.registry.snapshot()[0]["model_usage"]["observations"]
    service.execute(prepared, prepared.plan.fingerprint, object())
    assert cache_state(service.registry.snapshot()[0])["leases"][result.selection.execution_id]["usage_admission"] == first
    output = safetensors(prepared.plan.destination / "work/output" / anima.OUTPUT_NAME)
    (output.parent.parent / "anima-worker-result.json").write_bytes(_bytes({"schema_version": 1,
        "kind": "anima_worker_result", "contract_sha256": anima.sha256(prepared.contract_path.read_bytes()).hexdigest(),
        "output_name": anima.OUTPUT_NAME, "output_id": inspect_model_resource(output).resource_id,
        "output_bytes": output.stat().st_size, "max_steps": settings.max_steps}))
    # The existing process-evidence boundary is separately tested; replace it
    # with deterministic authority to exercise the new output-to-usage hook.
    monkeypatch.setattr(anima, "_process_evidence", lambda *a: ([], "a" * 64, []))
    outcome = TrainingProcessResult("exited_unverified", prepared.plan.destination, "synthetic", 0, True, "a" * 64)
    service.verify_result(prepared, outcome)
    observations = service.registry.snapshot()[0]["model_usage"]["observations"]
    assert len(observations) == 1
    assert observations[0]["resource_ids"] == sorted((anima.BASE_ID, anima.QWEN_ID, anima.VAE_ID))
    assert not any(key in observations[0] for key in ("prompt", "output_path", "output_id"))
    service.verify_result(prepared, outcome)
    assert len(service.registry.snapshot()[0]["model_usage"]["observations"]) == 1
    service.usage.reset()
    service.verify_result(prepared, outcome)
    assert not service.registry.snapshot()[0]["model_usage"]["observations"]
    assert cache_state(service.registry.snapshot()[0])["leases"][result.selection.execution_id]["usage_admission"] == first


def test_no_admission_marker_cannot_be_rebound_after_later_opt_in(tmp_path, monkeypatch):
    service, selection, settings = fixture(tmp_path, monkeypatch, tiered=False)
    result = resources(service, selection, settings)
    prepared = service.prepare(service.preview(result.selection, settings), tmp_path, "run")
    monkeypatch.setattr(service.process, "execute", lambda plan, *a, **k:
        TrainingProcessResult("held", plan.destination, "synthetic busy"))
    service.execute(prepared, prepared.plan.fingerprint, object())
    service.usage.set_enabled(True)
    service.execute(prepared, prepared.plan.fingerprint, object())
    record = cache_state(service.registry.snapshot()[0])["leases"][result.selection.execution_id]
    assert record["usage_attempted"] and record["usage_admission"] is None
    assert not service.registry.snapshot()[0]["model_usage"]["pending"]


def test_policy_change_holds_new_execution_and_trial_does_not_accept_bound_intent(tmp_path, monkeypatch):
    service, selection, settings = fixture(tmp_path, monkeypatch)
    result = resources(service, selection, settings)
    assert not service.preview_trial(result.selection, settings).ready
    save_policy(service.registry, {"fast_root": str(tmp_path / "new-fast")}, expected_registry=service.registry.snapshot()[1])
    assert not service.preview(result.selection, settings).ready
    assert service.cache_discard(result.receipt_path) == "released"


def test_legacy_unbound_review_cannot_launch_after_enabling_tiered_storage(tmp_path, monkeypatch):
    service, selection, settings = fixture(tmp_path, monkeypatch, tiered=False)
    prepared = service.prepare(service.preview(selection, settings), tmp_path, "legacy")
    save_policy(service.registry, {"mode": "tiered", "fast_root": str(tmp_path / "fast"),
        "cache_limit_bytes": 1024**3, "minimum_free_bytes": 0}, expected_registry=service.registry.snapshot()[1])
    monkeypatch.setattr(service.process, "execute", lambda *a, **k: pytest.fail("Unbound legacy launch"))
    with pytest.raises(anima.AnimaError, match="Fast resource"):
        service.execute(prepared, prepared.plan.fingerprint, object())


def test_keep_fast_survives_execution_discard_and_explicit_cleanup_review(tmp_path, monkeypatch):
    from core.model_cache import ModelCacheService
    service, selection, settings = fixture(tmp_path, monkeypatch)
    save_policy(service.registry, {"default_policy": "keep_fast"}, expected_registry=service.registry.snapshot()[1])
    result = resources(service, selection, settings)
    assert service.cache_discard(result.receipt_path) == "released"
    state = cache_state(service.registry.snapshot()[0])
    ids = state["leases"][result.selection.execution_id]["entry_ids"]
    with pytest.raises(ModelResourceError, match="Keep-on-Fast"):
        ModelCacheService(service.registry).preview_cleanup(ids, expected_registry=service.registry.snapshot()[1])
    assert all(Path(path).exists() for _, path in result.selection.resource_bindings)


@pytest.mark.parametrize("boundary", ["protected_roots", "managed_roots"])
@pytest.mark.parametrize("bound", [False, True])
def test_preview_guards_all_model_paths_before_any_resolve(tmp_path, monkeypatch, boundary, bound):
    service, selection, settings = fixture(tmp_path, monkeypatch)
    if bound:
        selection = resources(service, selection, settings).selection
        forbidden = Path(dict(selection.resource_bindings)[anima.VAE_ID])
    else:
        forbidden = tmp_path / "vae.safetensors"
    guarded = anima.AnimaTrainingService(service.registry, packages=service.packages,
        **{boundary: (forbidden,)})
    monkeypatch.setattr(guarded, "_read_qualification", lambda *a, **k: "c" * 64)
    monkeypatch.setattr(service.registry, "resolve", lambda *a, **k: pytest.fail("Model read before complete boundary preflight"))
    preview = guarded.preview(selection, settings)
    assert not preview.ready and "selected_anima_resource_boundary_held" in preview.issues


def test_guarded_explicit_binding_does_not_read_unselected_archive_alternative(tmp_path, monkeypatch):
    service, selection, settings = fixture(tmp_path, monkeypatch)
    selection = resources(service, selection, settings).selection
    guarded = anima.AnimaTrainingService(service.registry, packages=service.packages,
        protected_roots=(tmp_path / "vae.safetensors",))
    monkeypatch.setattr(guarded, "_read_qualification", lambda *a, **k: "c" * 64)
    original = service.registry.resolve
    calls = []
    def exact(identity, **kwargs):
        assert kwargs["location_path"] == Path(dict(selection.resource_bindings)[identity])
        calls.append(identity)
        return original(identity, **kwargs)
    monkeypatch.setattr(service.registry, "resolve", exact)
    assert guarded.preview(selection, settings).ready
    assert calls == [anima.BASE_ID, anima.QWEN_ID, anima.VAE_ID]
