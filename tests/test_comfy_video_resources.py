"""Tiny synthetic resource issuance; no installed models, backend or GPU."""
from dataclasses import replace
import hashlib
from pathlib import Path

import pytest

from core import comfy_video_resources as resources
from core import comfy_video_runtime as runtime
from core.model_cache import ModelCacheService
from core.model_resource_registry import ModelResourceError, ModelResourceRegistry, inspect_model_resource
from core.model_storage_policy import save_policy
from test_comfy_video_runtime import _fixture


def fixture(tmp_path, monkeypatch):
    config = _fixture(tmp_path)
    # Only tests replace the fixed production catalog. There is no caller
    # parameter accepting a hash catalog or a qualification boolean.
    monkeypatch.setattr(resources, "QUALIFIED_MODELS", tuple((slot, getattr(config, slot).sha256)
        for slot in ("transformer", "text_encoder", "vae")))
    monkeypatch.setattr(runtime, "LOADER_SOURCE_HASHES", {p: hashlib.sha256(
        (Path(config.source_root) / p).read_bytes()).hexdigest() for p in runtime.SOURCE_FILES})
    registry = ModelResourceRegistry(tmp_path / "registry" / "models.json")
    for slot, role in (("transformer", "unet"), ("text_encoder", "text_encoder"), ("vae", "vae")):
        registry.register(inspect_model_resource(getattr(config, slot).path), role=role, family="Wan2.2",
            expected_registry=registry.snapshot()[1])
    return resources.WanRuntimeResourceIssuer(registry), config, registry


def issue(issuer, config):
    return issuer.issue(config, expected_registry=issuer.registry.snapshot()[1])


def resolve(issuer, review):
    r = review.requirements
    return issuer.resolver()(r.adapter_id, r.adapter_version, r.request_fingerprint)


def mutate(registry, change):
    with registry._writer():
        value, token = registry.snapshot()
        change(value)
        registry._save(value, token)


def test_constructor_does_not_read_registry_or_files():
    class Untouched:
        def snapshot(self):
            pytest.fail("Construction must not inspect model state")
    issuer = resources.WanRuntimeResourceIssuer(Untouched())
    assert callable(issuer.resolver())


def test_exact_triple_is_verified_without_registry_writes_or_runtime_start(tmp_path, monkeypatch):
    issuer, config, registry = fixture(tmp_path, monkeypatch)
    before = registry.snapshot()
    monkeypatch.setattr(runtime, "start_runtime", lambda *a, **k: pytest.fail("No runtime start"))
    review = issue(issuer, config)
    assert review.source_preview.config.protected_loader
    assert review.recipe_digest and review.registry_token == before[1]
    assert review.requirements.qualification == "adapter_qualified"
    assert {r.media_type for r in review.requirements.resources} == {"Video"}
    assert {r.archive_path for r in resolve(issuer, review)} == {
        Path(config.transformer.path), Path(config.text_encoder.path), Path(config.vae.path)}
    assert registry.snapshot() == before
    assert not Path(config.workspace_root).exists()


def test_caller_flag_hash_name_and_family_do_not_mint_requirements(tmp_path, monkeypatch):
    issuer, config, _ = fixture(tmp_path, monkeypatch)
    with pytest.raises(ModelResourceError, match="in this session"):
        issuer.resolver()(resources.ADAPTER_ID, resources.adapter.ADAPTER_VERSION, "caller-qualified")
    other = replace(config, transformer=replace(config.transformer, sha256="f" * 64), protected_loader=True)
    with pytest.raises(ModelResourceError, match="exact qualified"):
        issue(issuer, other)
    with pytest.raises(TypeError):
        issuer.issue(config, expected_registry=issuer.registry.snapshot()[1], qualified=True)


@pytest.mark.parametrize("slot", ["transformer", "text_encoder", "vae"])
def test_missing_or_wrong_companion_declaration_is_held(tmp_path, monkeypatch, slot):
    issuer, config, registry = fixture(tmp_path, monkeypatch)
    key = "sha256:" + getattr(config, slot).sha256
    mutate(registry, lambda value: value["resources"][key].update(declarations=[{"role": "lora", "family": "Wan2.2"}]))
    with pytest.raises(ModelResourceError, match="role and family"):
        issue(issuer, config)


def test_explicit_second_location_wins_and_added_fast_location_is_not_a_source(tmp_path, monkeypatch):
    issuer, config, registry = fixture(tmp_path, monkeypatch)
    original = Path(config.transformer.path)
    second = tmp_path / "second-archive" / original.name
    second.parent.mkdir(); second.write_bytes(original.read_bytes())
    key = "sha256:" + config.transformer.sha256
    registry.attach_verified_location(key, inspect_model_resource(second), expected_registry=registry.snapshot()[1])
    config = replace(config, transformer=replace(config.transformer, path=second))
    review = issue(issuer, config)
    fast = tmp_path / "fast" / original.name
    fast.parent.mkdir(); fast.write_bytes(original.read_bytes())
    registry.attach_verified_location(key, inspect_model_resource(fast), expected_registry=registry.snapshot()[1])
    def change(value):
        record = value["resources"][key]
        record["locations"][-1]["cache_entry_id"] = "synthetic-fast-entry"
        record["locations"].reverse()
        record.update(notes="Keep my notes", favorite=True)
    mutate(registry, change)
    before = registry.snapshot()
    assert resolve(issuer, review)[0].archive_path == second
    assert registry.snapshot() == before
    with pytest.raises(ModelResourceError, match="Archive original"):
        issue(issuer, replace(config, transformer=replace(config.transformer, path=fast)))


def test_missing_selected_archive_does_not_fall_back_to_another_registered_copy(tmp_path, monkeypatch):
    issuer, config, registry = fixture(tmp_path, monkeypatch)
    review = issue(issuer, config)
    key = "sha256:" + config.transformer.sha256
    mutate(registry, lambda value: value["resources"][key].update(locations=[]))
    with pytest.raises(ModelResourceError, match="Archive original"):
        resolve(issuer, review)


@pytest.mark.parametrize("change", ["model", "source", "version", "template", "declaration"])
def test_source_model_recipe_and_declaration_drift_is_held(tmp_path, monkeypatch, change):
    issuer, config, registry = fixture(tmp_path, monkeypatch)
    review = issue(issuer, config)
    if change == "model":
        path = Path(config.vae.path)
        path.write_bytes(path.read_bytes()[:-1] + b"\x09")
    elif change == "source":
        (Path(config.source_root) / "main.py").write_text("changed", encoding="utf-8")
    elif change == "version":
        monkeypatch.setattr(resources.adapter, "ADAPTER_VERSION", "unsupported")
    elif change == "template":
        monkeypatch.setattr(resources.adapter, "TEMPLATE_SHA256", "a" * 64)
    else:
        key = "sha256:" + config.vae.sha256
        mutate(registry, lambda value: value["resources"][key]["declarations"][0].update(family="Flux.1"))
    with pytest.raises((ModelResourceError, runtime.RuntimeBoundaryError)):
        resolve(issuer, review)


def test_initial_registry_token_and_cache_write_token_remain_strict(tmp_path, monkeypatch):
    issuer, config, registry = fixture(tmp_path, monkeypatch)
    save_policy(registry, {"mode": "tiered", "fast_root": str(tmp_path / "fast"),
        "cache_limit_bytes": 1024**3, "minimum_free_bytes": 0}, expected_registry=registry.snapshot()[1])
    review = issue(issuer, config)
    key = review.requirements.resources[0].resource_id
    mutate(registry, lambda value: value["resources"][key].update(notes="Changed unrelated presentation"))
    with pytest.raises(ModelResourceError, match="registry changed"):
        issuer.issue(config, expected_registry=review.registry_token)
    assert resolve(issuer, review) == review.requirements.resources
    cache = ModelCacheService(registry, requirement_resolver=issuer.resolver())
    with pytest.raises(ModelResourceError, match="settings changed"):
        cache.preview_prepare(review.requirements, expected_registry=review.registry_token)


@pytest.mark.parametrize("alter", ["missing", "extra"])
def test_forged_companion_subset_or_superset_fails_canonical_cache(tmp_path, monkeypatch, alter):
    issuer, config, registry = fixture(tmp_path, monkeypatch)
    review = issue(issuer, config)
    required = review.requirements
    rows = required.resources[:-1] if alter == "missing" else (*required.resources, required.resources[0])
    cache = ModelCacheService(registry, requirement_resolver=issuer.resolver())
    with pytest.raises(ModelResourceError, match="exact complete resource set"):
        cache.preview_prepare(replace(required, resources=rows), expected_registry=review.registry_token)


def test_checkpoint_declaration_is_admitted_but_ambiguous_family_is_held(tmp_path, monkeypatch):
    issuer, config, registry = fixture(tmp_path, monkeypatch)
    key = "sha256:" + config.transformer.sha256
    mutate(registry, lambda value: value["resources"][key]["declarations"][0].update(role="checkpoint"))
    review = issue(issuer, config)
    assert review.requirements.resources[0].role == "checkpoint"
    mutate(registry, lambda value: value["resources"][key]["declarations"].append(
        {"role": "checkpoint", "family": "wan2.2"}))
    with pytest.raises(ModelResourceError, match="role and family"):
        issue(issuer, config)


def test_mutable_report_cannot_rewrite_issued_evidence(tmp_path, monkeypatch):
    issuer, config, _ = fixture(tmp_path, monkeypatch)
    review = issue(issuer, config)
    review.source_preview.model_manifest["vae"]["sha256"] = "e" * 64
    assert resolve(issuer, review) == review.requirements.resources
    other = resources.WanRuntimeResourceIssuer(issuer.registry)
    with pytest.raises(ModelResourceError, match="in this session"):
        resolve(other, review)


def test_cancelled_issue_never_mints_requirements(tmp_path, monkeypatch):
    issuer, config, registry = fixture(tmp_path, monkeypatch)
    before = registry.snapshot()
    with pytest.raises(InterruptedError):
        issuer.issue(config, expected_registry=before[1], should_cancel=lambda: True)
    assert not issuer._issued and registry.snapshot() == before


def test_protected_model_is_rejected_before_inspection(tmp_path, monkeypatch):
    issuer, config, registry = fixture(tmp_path, monkeypatch)
    issuer = resources.WanRuntimeResourceIssuer(registry, protected_roots=(Path(config.vae.path).parent,))
    monkeypatch.setattr(resources, "inspect_model_resource", lambda *a, **k: pytest.fail("Protected file read"))
    with pytest.raises((ValueError, ModelResourceError)):
        issue(issuer, config)


def test_registry_change_during_reads_is_held(tmp_path, monkeypatch):
    issuer, config, registry = fixture(tmp_path, monkeypatch)
    inspect = resources.inspect_model_resource
    changed = False
    def racing(path, **kwargs):
        nonlocal changed
        result = inspect(path, **kwargs)
        if not changed:
            changed = True
            mutate(registry, lambda value: value.update(synthetic_race=True))
        return result
    monkeypatch.setattr(resources, "inspect_model_resource", racing)
    with pytest.raises(ModelResourceError, match="during Wan verification"):
        issue(issuer, config)
    assert not issuer._issued


@pytest.mark.parametrize("tiered", [False, True])
def test_real_issuer_prepares_lifecycle_and_survives_cache_publication(tmp_path, monkeypatch, tiered):
    from core.comfy_video_lifecycle import ComfyVideoLifecycle
    issuer, config, registry = fixture(tmp_path, monkeypatch)
    if tiered:
        save_policy(registry, {"mode": "tiered", "fast_root": str(tmp_path / "fast"),
            "cache_limit_bytes": 1024**3, "minimum_free_bytes": 0}, expected_registry=registry.snapshot()[1])
    reviewed = issue(issuer, config)
    life = ComfyVideoLifecycle(registry, requirement_resolver=issuer.resolver())
    preview = life.preview(reviewed.source_preview.config, reviewed.requirements)
    assert preview.can_prepare
    owner = tmp_path / "owner"; owner.mkdir()
    status = life.prepare(preview, owner, confirmed=True)
    assert status.state == "bound"
    assert resolve(issuer, reviewed) == reviewed.requirements.resources
    assert all(Path(path).is_relative_to(tmp_path / "fast") == tiered for _, path in status.bindings)
    assert life.discard_unstarted(status.locator, confirmed=True).state == "discarded"
