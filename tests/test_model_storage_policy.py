from __future__ import annotations

from dataclasses import replace

import pytest

from core.model_resource_registry import ModelResourceRegistry, ModelResourceError
from core.model_storage_policy import load_policy, save_policy, effective_policy, fast_destination, validate_policy_roots, model_storage_roots, prepare_policy_update, retained_fast_roots
from core.model_cache import _policy_digest


def test_absent_policy_preserves_single_location_behavior():
    policy = load_policy({})
    assert policy.mode == "single" and policy.fast_root == ""
    with pytest.raises(ModelResourceError, match="tiered"):
        fast_destination(policy, resource_id="sha256:" + "a" * 64, role="lora", family="SDXL")


def test_legacy_cleanup_default_does_not_backfill_or_change_policy_digest():
    value = {"resources": {}, "workspace": {"storage_policy": {"schema_version": 1}}}
    before = _policy_digest(value)

    assert load_policy(value["workspace"]).automatic_cleanup == "off"
    assert value["workspace"]["storage_policy"] == {"schema_version": 1}
    assert _policy_digest(value) == before


@pytest.mark.parametrize("automatic_cleanup", ("off", "least_used"))
def test_cleanup_policy_round_trips_through_canonical_update_and_preserves_unknown_fields(tmp_path, automatic_cleanup):
    registry = ModelResourceRegistry(tmp_path / "registry" / "models.json")
    with registry._writer():
        value, token = registry.snapshot()
        value["workspace"] = {"storage_policy": {"schema_version": 1, "future_policy": {"keep": True}}}
        registry._save(value, token)

    token = registry.snapshot()[1]
    save_policy(registry, {"automatic_cleanup": automatic_cleanup}, expected_registry=token)
    raw = registry.snapshot()[0]["workspace"]["storage_policy"]
    assert raw["automatic_cleanup"] == automatic_cleanup
    assert raw["future_policy"] == {"keep": True}
    assert load_policy({"storage_policy": raw}).automatic_cleanup == automatic_cleanup


@pytest.mark.parametrize("automatic_cleanup", (None, True, False, 0, [], {}, "future_cleanup"))
def test_cleanup_policy_rejects_invalid_shapes_and_unknown_values(automatic_cleanup):
    with pytest.raises(ModelResourceError, match="automatic Fast"):
        load_policy({"storage_policy": {"schema_version": 1, "automatic_cleanup": automatic_cleanup}})


def test_explicit_cleanup_change_invalidates_policy_digest():
    value = {"resources": {}, "workspace": {"storage_policy": {"schema_version": 1}}}
    before = _policy_digest(value)

    changed = prepare_policy_update(value, {"automatic_cleanup": "least_used"})

    assert _policy_digest(changed) != before


def test_precedence_is_resource_then_media_family_then_role_then_default(tmp_path):
    identity = "sha256:" + "a" * 64
    raw = {"schema_version": 1, "mode": "tiered", "fast_root": str(tmp_path / "fast"), "cache_limit_bytes": 100,
        "default_policy": "on_demand", "role_policies": {"lora": "archive_only"},
        "family_policies": {"Images:SDXL": "keep_fast"}, "resource_policies": {identity: "on_demand"}}
    policy = load_policy({"storage_policy": raw})
    query = dict(resource_id=identity, role="lora", family="SDXL", media_type="Images")
    assert effective_policy(policy, **query).origin == "exact resource"
    policy = replace(policy, resource_policies=())
    assert effective_policy(policy, **query).policy == "keep_fast"
    assert effective_policy(policy, **{**query, "media_type": "Video"}).origin == "model role"
    policy = replace(policy, role_policies=(), family_policies=())
    assert effective_policy(policy, **query).origin == "global default"


def test_fast_layout_reuses_existing_family_role_helpers(tmp_path):
    identity = "sha256:" + "b" * 64
    policy = load_policy({"storage_policy": {"schema_version": 1, "mode": "tiered", "fast_root": str(tmp_path), "cache_limit_bytes": 100}})
    image = fast_destination(policy, resource_id=identity, role="lora", family="SDXL")
    video = fast_destination(policy, resource_id=identity, role="unet", family="Wan2.2", media_type="Video")
    assert image == tmp_path / "Images" / "SDXL" / "LoRAs" / ("b" * 64 + ".safetensors")
    assert video == tmp_path / "Video" / "Wan2.2" / "Main Models" / ("b" * 64 + ".safetensors")


@pytest.mark.parametrize("overrides", [
    {"schema_version": 3}, {"mode": "tiered", "fast_root": "relative", "cache_limit_bytes": 12},
    {"cache_limit_bytes": True}, {"default_policy": "evict_everything"},
    {"family_policies": {"Images:SDXL": "on_demand", "Images:sd_xl": "keep_fast"}},
    {"role_policies": {"../escape": "on_demand"}}, {"resource_policies": {"filename": "keep_fast"}},
])
def test_invalid_and_future_settings_hold(overrides):
    with pytest.raises(ModelResourceError):
        load_policy({"storage_policy": {"schema_version": 1, **overrides}})


def test_explicit_no_fixed_cap_v2_preserves_positive_fixed_value_and_legacy_v1_meaning(tmp_path):
    raw = {"schema_version": 2, "mode": "tiered", "fast_root": str(tmp_path / "fast"),
        "cache_limit_bytes": 100 * 2**30, "minimum_free_bytes": 20 * 2**30,
        "cache_limit_mode": "unlimited"}
    policy = load_policy({"storage_policy": raw})
    assert policy.cache_limit_mode == "unlimited"
    assert policy.cache_limit_bytes == 100 * 2**30
    assert policy.minimum_free_bytes == 20 * 2**30
    legacy = {key: value for key, value in raw.items() if key != "cache_limit_mode"}
    legacy["schema_version"] = 1
    assert load_policy({"storage_policy": legacy}).cache_limit_mode == "fixed"
    with pytest.raises(ModelResourceError):
        load_policy({"storage_policy": {**raw, "schema_version": 1}})
    with pytest.raises(ModelResourceError, match="positive cache limit"):
        load_policy({"storage_policy": {**raw, "cache_limit_bytes": 0}})


@pytest.mark.parametrize("permanent_key", ["default_destination", "family_destinations", "destination_overrides"])
def test_fast_permanent_overlap_is_held(tmp_path, permanent_key):
    root = str(tmp_path / "archive")
    workspace = {"storage_policy": {"schema_version": 1, "mode": "tiered", "fast_root": str(tmp_path / "archive" / "nested"), "cache_limit_bytes": 10}}
    workspace[permanent_key] = root if permanent_key == "default_destination" else {"Images:SDXL" if permanent_key == "family_destinations" else "lora": root}
    with pytest.raises(ModelResourceError, match="separate"):
        validate_policy_roots(workspace)


def test_save_preserves_unknown_fields_and_never_creates_model_folders(tmp_path):
    registry = ModelResourceRegistry(tmp_path / "registry" / "models.json")
    with registry._writer():
        value, token = registry.snapshot()
        value["workspace"] = {"default_destination": str(tmp_path / "archive"), "future": {"keep": True},
            "storage_policy": {"schema_version": 1, "future_policy": {"keep": True}}}
        registry._save(value, token)
    token = registry.snapshot()[1]
    save_policy(registry, {"mode": "tiered", "fast_root": str(tmp_path / "fast"), "cache_limit_bytes": 100}, expected_registry=token)
    workspace = registry.snapshot()[0]["workspace"]
    assert workspace["future"] == {"keep": True} and workspace["storage_policy"]["future_policy"] == {"keep": True}
    assert not (tmp_path / "fast").exists() and not (tmp_path / "archive").exists()
    with pytest.raises(ModelResourceError, match="changed"):
        save_policy(registry, {"mode": "single"}, expected_registry=token)


def test_disabling_retains_old_fast_root_for_receipt_owned_recovery(tmp_path):
    registry = ModelResourceRegistry(tmp_path / "registry" / "models.json")
    save_policy(registry, {"mode": "tiered", "fast_root": str(tmp_path / "fast"), "cache_limit_bytes": 100}, expected_registry=registry.snapshot()[1])
    save_policy(registry, {"mode": "single"}, expected_registry=registry.snapshot()[1])
    policy = load_policy(registry.snapshot()[0]["workspace"])
    assert policy.mode == "single" and policy.fast_root == str(tmp_path / "fast")


def test_roots_projection_is_pure_and_retains_every_fast_generation(tmp_path, monkeypatch):
    from pathlib import Path
    registry = ModelResourceRegistry(tmp_path / "registry" / "models.json")
    save_policy(registry, {"mode": "tiered", "fast_root": str(tmp_path / "first"), "cache_limit_bytes": 100}, expected_registry=registry.snapshot()[1])
    save_policy(registry, {"fast_root": str(tmp_path / "second")}, expected_registry=registry.snapshot()[1])
    value = registry.snapshot()[0]
    monkeypatch.setattr(Path, "stat", lambda *a, **kw: pytest.fail("Pure roots projection must not stat"))
    monkeypatch.setattr(Path, "open", lambda *a, **kw: pytest.fail("Pure roots projection must not read"))
    roots = model_storage_roots(value)
    assert str(tmp_path / "first") in roots and str(tmp_path / "second") in roots


def test_atomic_update_protects_retired_fast_root_from_new_archive_overlap(tmp_path):
    registry = ModelResourceRegistry(tmp_path / "registry" / "models.json")
    save_policy(registry, {"mode": "tiered", "fast_root": str(tmp_path / "first"), "cache_limit_bytes": 100}, expected_registry=registry.snapshot()[1])
    save_policy(registry, {"fast_root": str(tmp_path / "second")}, expected_registry=registry.snapshot()[1])
    value = registry.snapshot()[0]
    value["workspace"]["default_destination"] = str(tmp_path / "first" / "archive")
    with pytest.raises(ModelResourceError, match="separate"):
        prepare_policy_update(value, {})


@pytest.mark.parametrize("state", [
    {"schema_version": 2},
    {"schema_version": 1, "root_generations": {"bad": {"schema_version": 1, "root": "relative"}}, "entries": {}, "operations": {}, "leases": {}},
    {"schema_version": 1, "root_generations": {}, "entries": {"lost": {"root_generation": "missing"}}, "operations": {}, "leases": {}},
    {"schema_version": 1, "root_generations": {}, "entries": {}, "operations": {}, "leases": {"pin": {"entry_ids": ["missing"]}}},
])
def test_malformed_cache_boundaries_are_not_silently_dropped(state):
    with pytest.raises(ModelResourceError):
        model_storage_roots({"resources": {}, "model_cache": state})
    with pytest.raises(ModelResourceError):
        retained_fast_roots({"resources": {}, "model_cache": state})


def test_retained_fast_projection_excludes_permanent_folders(tmp_path):
    registry = ModelResourceRegistry(tmp_path / "registry" / "models.json")
    with registry._writer():
        value, token = registry.snapshot()
        value["workspace"] = {"default_destination": str(tmp_path / "archive")}
        registry._save(value, token)
    save_policy(registry, {"mode": "tiered", "fast_root": str(tmp_path / "first"), "cache_limit_bytes": 100}, expected_registry=registry.snapshot()[1])
    save_policy(registry, {"mode": "single", "fast_root": str(tmp_path / "second")}, expected_registry=registry.snapshot()[1])
    roots = retained_fast_roots(registry.snapshot()[0])
    assert set(roots) == {str(tmp_path / "first"), str(tmp_path / "second")}
