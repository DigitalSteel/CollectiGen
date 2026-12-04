from __future__ import annotations

from copy import deepcopy
from pathlib import Path

import pytest

from core.model_resource_registry import ModelResourceRegistry
from core.model_training_reference import (
    training_package_reference, resolve_training_package_reference,
    reference_sources_current, reference_anchor_current,
)
from core.training_package import TrainingPackageService
from tests.test_training_package import _ready_plan, _apply
from tests.test_model_workspace import lineage_snapshot


def reference_fixture(tmp_path, *, registry=None, verified=False):
    plan, images = _ready_plan(tmp_path)
    service = TrainingPackageService()
    parent = tmp_path / "exports"; parent.mkdir()
    result = _apply(service, service.preview(plan, parent / "package"))
    assert result.verification.valid, result.issues
    manifest = result.verification.manifest
    registry = registry or ModelResourceRegistry(tmp_path / "registry" / "models.json")
    snapshot, ids = lineage_snapshot()
    model_id = ids[1]
    claim = {"schema_version": 1, "operation": "training", "output_id": model_id,
        "parent_ids": [manifest["lineage"]["base_model_id"]],
        "package_fingerprint": result.verification.package_fingerprint,
        "plan_fingerprint": "e" * 64 if verified else manifest["candidate_plan"]["plan_fingerprint"],
        "training_configuration": deepcopy(manifest["training_configuration"]),
        "authority": "collectigen_verified" if verified else "user_attributed",
        "execution_receipt": "sha256:" + "f" * 64 if verified else "unavailable",
        "unknown_future_field": {"retain": "exactly"}}
    snapshot["resources"][model_id]["lineage"] = [claim]
    registry._save(snapshot, registry.snapshot()[1])
    snapshot, revision = registry.snapshot()
    reference = training_package_reference(snapshot["resources"][model_id], model_id, revision)
    assert reference is not None
    return registry, reference, result, images


@pytest.mark.parametrize("verified", [False, True])
def test_actual_package_resolves_both_producers_without_reading_originals(tmp_path, monkeypatch, verified):
    registry, reference, package, images = reference_fixture(tmp_path, verified=verified)
    before = registry.path.read_bytes()
    original_open = Path.open
    def public_only(path, *args, **kwargs):
        if path in images or path.suffix in {".safetensors", ".tags.json"}:
            pytest.fail("Reference resolution must not open source images or models")
        return original_open(path, *args, **kwargs)
    monkeypatch.setattr(Path, "open", public_only)
    resolved = resolve_training_package_reference(registry, reference, package.destination)
    assert resolved.status == "resolved", resolved.reason
    assert reference_sources_current(resolved) and reference_anchor_current(resolved)
    assert resolved.verification.manifest == package.verification.manifest
    assert registry.path.read_bytes() == before
    if verified:
        assert reference.candidate_fingerprint == ""
        assert package.verification.manifest["candidate_plan"]["plan_fingerprint"] != "e" * 64


@pytest.mark.parametrize("mutation", ["multiple", "future", "output", "parent", "receipt", "manual", "malformed", "plan"])
def test_unavailable_claims_never_offer_navigation(tmp_path, mutation):
    registry, reference, package, _ = reference_fixture(tmp_path)
    snapshot, revision = registry.snapshot()
    record = snapshot["resources"][reference.model_id]
    claim = record["lineage"][0]
    if mutation == "multiple": record["lineage"].append(deepcopy(claim))
    elif mutation == "future": claim["schema_version"] = 2
    elif mutation == "output": claim["output_id"] = "sha256:" + "c" * 64
    elif mutation == "parent": claim["parent_ids"] = []
    elif mutation == "receipt": claim["execution_receipt"] = "unknown"
    elif mutation == "manual":
        record["lineage"] = []
        record["references"] = [{"kind": "training_manifest", "identity": "sha256:" + reference.package_fingerprint}]
    elif mutation == "malformed": claim["training_configuration"] = None
    elif mutation == "plan": claim["plan_fingerprint"] = "unknown"
    assert training_package_reference(record, reference.model_id, revision) is None


@pytest.mark.parametrize("field", ["package_fingerprint", "configuration", "candidate", "base"])
def test_exact_recorded_mismatches_hold_the_package(tmp_path, field):
    registry, reference, package, _ = reference_fixture(tmp_path)
    snapshot, revision = registry.snapshot()
    claim = snapshot["resources"][reference.model_id]["lineage"][0]
    if field == "package_fingerprint": claim[field] = "b" * 64
    elif field == "candidate": claim["plan_fingerprint"] = "b" * 64
    elif field == "configuration": claim["training_configuration"]["unknown"] = "difference"
    else:
        claim["training_configuration"]["target"]["base_model_id"] = "sha256:" + "b" * 64
        claim["parent_ids"] = ["sha256:" + "b" * 64]
    registry._save(snapshot, revision)
    snapshot, revision = registry.snapshot()
    reference = training_package_reference(snapshot["resources"][reference.model_id], reference.model_id, revision)
    resolved = resolve_training_package_reference(registry, reference, package.destination)
    assert resolved.status == "unavailable" and "does not match" in resolved.reason


def test_registry_change_missing_package_and_source_freshness(tmp_path):
    registry, reference, package, _ = reference_fixture(tmp_path)
    resolved = resolve_training_package_reference(registry, reference, package.destination)
    image = next(package.destination.glob("images/*/*.png"))
    image.write_bytes(image.read_bytes() + b"changed")
    assert not reference_sources_current(resolved)
    assert resolve_training_package_reference(registry, reference, package.destination).status == "unavailable"
    assert resolve_training_package_reference(registry, reference, tmp_path / "missing").status == "unavailable"
    snapshot, revision = registry.snapshot()
    snapshot["resources"][reference.model_id]["user"]["notes"] = "new"
    registry._save(snapshot, revision)
    held = resolve_training_package_reference(registry, reference, package.destination)
    assert held.status == "unavailable" and "registry" in held.reason


def test_protected_candidate_is_refused_before_any_path_access(tmp_path, monkeypatch):
    registry, reference, package, _ = reference_fixture(tmp_path)
    import core.model_training_reference as module
    monkeypatch.setattr(module, "_assert_unredirected", lambda *_: pytest.fail("Protected candidate was accessed"))
    for candidate, root in [(package.destination, package.destination.parent),
                            (package.destination.parent, package.destination)]:
        held = resolve_training_package_reference(registry, reference, candidate, protected_roots=(root,))
        assert held.status == "unavailable" and "protected" in held.reason


def test_cancellation_and_registry_change_during_verification(tmp_path, monkeypatch):
    registry, reference, package, _ = reference_fixture(tmp_path)
    with pytest.raises(InterruptedError):
        resolve_training_package_reference(registry, reference, package.destination, should_cancel=lambda: True)
    original = TrainingPackageService.verify
    def changed(service, *args, **kwargs):
        result = original(service, *args, **kwargs)
        snapshot, revision = registry.snapshot()
        del snapshot["resources"][reference.model_id]
        registry._save(snapshot, revision)
        return result
    monkeypatch.setattr(TrainingPackageService, "verify", changed)
    result = resolve_training_package_reference(registry, reference, package.destination)
    assert result.status == "unavailable" and "registry" in result.reason


def test_wrong_package_identity_stops_before_artifact_reads(tmp_path, monkeypatch):
    registry, reference, package, _ = reference_fixture(tmp_path)
    from dataclasses import replace
    snapshot, revision = registry.snapshot()
    snapshot["resources"][reference.model_id]["lineage"][0]["package_fingerprint"] = "b" * 64
    registry._save(snapshot, revision)
    snapshot, revision = registry.snapshot()
    reference = training_package_reference(snapshot["resources"][reference.model_id], reference.model_id, revision)
    original = Path.open
    def guarded(path, *args, **kwargs):
        if path.parent.parent.parent == package.destination and path.suffix in {".png", ".txt"}:
            pytest.fail("Wrong package must be held before artifact reads")
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, "open", guarded)
    result = resolve_training_package_reference(registry, reference, package.destination)
    assert result.status == "unavailable" and "fingerprint" in result.reason


def test_redirected_candidate_and_artifact_changed_before_delivery_are_held(tmp_path, monkeypatch):
    import core.training_source_io as sources
    registry, reference, package, _ = reference_fixture(tmp_path)
    original_redirected = sources._redirected
    monkeypatch.setattr(sources, "_redirected", lambda path: path == package.destination or original_redirected(path))
    held = resolve_training_package_reference(registry, reference, package.destination)
    assert held.status == "unavailable" and "redirected" in held.reason
    monkeypatch.setattr(sources, "_redirected", original_redirected)
    original_verify = TrainingPackageService.verify
    def changed(service, *args, **kwargs):
        result = original_verify(service, *args, **kwargs)
        image = next(package.destination.glob("images/*/*.png"))
        image.write_bytes(image.read_bytes() + b"changed")
        return result
    monkeypatch.setattr(TrainingPackageService, "verify", changed)
    held = resolve_training_package_reference(registry, reference, package.destination)
    assert held.status == "unavailable" and "changed during" in held.reason
