from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest

from core import training_anima as anima
from core.model_cache import CacheResource, ModelRequirementSet
from core.model_storage_policy import fast_destination, load_policy
from core.model_storage_recommendations import known_placement_requirements, recommend_placements


def synthetic_placement_snapshot(root):
    """Reusable UI fixture; recorded metadata only, no files or model bytes."""
    root = Path(root)
    resources = {}
    for identity, role, family, size in ((anima.BASE_ID, "unet", "Anima", 100),
            (anima.QWEN_ID, "text_encoder", "Qwen3", 30), (anima.VAE_ID, "vae", "Qwen-Image", 20)):
        resources[identity] = {"identity": {"resource_id": identity, "size": size},
            "locations": [{"path": str(root / "archive" / (role + ".safetensors"))}],
            "declarations": [{"role": role, "family": family}], "lineage": [],
            "user": {"display_name": "Synthetic " + role, "favorite": identity == anima.BASE_ID}}
    return {"schema_version": 1, "resources": resources, "workspace": {"storage_policy": {
        "schema_version": 1, "mode": "tiered", "fast_root": str(root / "fast"),
        "cache_limit_bytes": 1000, "minimum_free_bytes": 25}}}


def test_known_contract_is_pure_and_full_set_cost_is_explicit(tmp_path, monkeypatch):
    snapshot = synthetic_placement_snapshot(tmp_path)
    def forbidden(*args, **kwargs):
        raise AssertionError("pure projection attempted filesystem I/O")
    monkeypatch.setattr(Path, "stat", forbidden)
    monkeypatch.setattr(Path, "read_bytes", forbidden)
    requirements = known_placement_requirements(snapshot)
    result = recommend_placements(snapshot, requirements, free_bytes=175)
    row = result["rows"][0]
    assert row["resource_id"] == anima.BASE_ID and row["complete"]
    assert row["status"] == "suggested" and row["total_bytes"] == row["additional_bytes"] == 150
    assert len(row["copies"]) == 3 and result["proposed_new_bytes"] == 150
    assert "registry estimates" in result["message"]
    assert all(row["status"] == "held" for row in result["rows"][1:])


@pytest.mark.parametrize("change", ["missing", "ambiguous_path", "ambiguous_declaration", "fast_only", "cache_only"])
def test_unknown_or_ambiguous_requirements_remain_manual(tmp_path, change):
    snapshot = synthetic_placement_snapshot(tmp_path)
    record = snapshot["resources"][anima.QWEN_ID]
    if change == "missing":
        del snapshot["resources"][anima.QWEN_ID]
    elif change == "ambiguous_path":
        record["locations"].append({"path": str(tmp_path / "other.safetensors")})
    elif change == "ambiguous_declaration":
        record["declarations"].append({"role": "vae", "family": "SDXL"})
    elif change == "fast_only":
        record["locations"] = [{"path": str(tmp_path / "fast" / "encoder.safetensors")}]
    else:
        record["locations"][0]["cache_entry_id"] = "cache-copy"
    assert known_placement_requirements(snapshot) == {}
    row = recommend_placements(snapshot, {}, free_bytes=999)["rows"][0]
    assert row["status"] == "held" and row["additional_bytes"] is None


@pytest.mark.parametrize("cap,free,reason", [(149, 1000, "capacity"), (1000, 174, "reserve"), (1000, None, "unknown")])
def test_entire_companion_set_must_fit_capacity_and_reserve(tmp_path, cap, free, reason):
    snapshot = synthetic_placement_snapshot(tmp_path)
    snapshot["workspace"]["storage_policy"]["cache_limit_bytes"] = cap
    result = recommend_placements(snapshot, known_placement_requirements(snapshot), free_bytes=free)
    assert result["rows"][0]["status"] == "held" and reason in result["rows"][0]["reason"]
    assert result["proposed_new_bytes"] == 0


def test_shared_companion_destinations_charged_once_but_distinct_family_copies_count(tmp_path):
    snapshot = synthetic_placement_snapshot(tmp_path)
    requirements = known_placement_requirements(snapshot)
    base = requirements[anima.BASE_ID]
    second = "sha256:" + "f" * 64
    snapshot["resources"][second] = deepcopy(snapshot["resources"][anima.BASE_ID])
    snapshot["resources"][second]["identity"] = {"resource_id": second, "size": 80}
    snapshot["resources"][second]["user"]["favorite"] = False
    requirements[second] = replace(base, resources=(replace(base.resources[0], resource_id=second), *base.resources[1:]))
    result = recommend_placements(snapshot, requirements, free_bytes=1000)
    row = next(row for row in result["rows"] if row["resource_id"] == second)
    assert row["additional_bytes"] == 80 and result["proposed_new_bytes"] == 230
    requirements[second] = replace(requirements[second], resources=(requirements[second].resources[0],
        replace(base.resources[1], family="SDXL"), base.resources[2]))
    result = recommend_placements(snapshot, requirements, free_bytes=1000)
    row = next(row for row in result["rows"] if row["resource_id"] == second)
    assert row["additional_bytes"] == 110 and result["proposed_new_bytes"] == 260


def test_favorite_is_not_pin_and_archive_policy_is_not_overridden(tmp_path):
    snapshot = synthetic_placement_snapshot(tmp_path)
    requirements = known_placement_requirements(snapshot)
    row = recommend_placements(snapshot, requirements, free_bytes=1000)["rows"][0]
    assert row["favorite"] and not row["protected"] and not row["pinned"]
    snapshot["workspace"]["storage_policy"]["resource_policies"] = {anima.BASE_ID: "keep_fast"}
    row = recommend_placements(snapshot, requirements, free_bytes=1000)["rows"][0]
    assert row["keep_fast"] and row["protected"] and not row["pinned"]
    snapshot["workspace"]["storage_policy"]["resource_policies"] = {anima.QWEN_ID: "archive_only"}
    row = recommend_placements(snapshot, requirements, free_bytes=1000)["rows"][0]
    assert row["status"] == "held" and "Archive" in row["reason"]


def test_existing_actual_copy_dedup_and_pins_remain_separate(tmp_path):
    snapshot = synthetic_placement_snapshot(tmp_path)
    requirements = known_placement_requirements(snapshot)
    member = requirements[anima.BASE_ID].resources[0]
    target = fast_destination(load_policy(snapshot["workspace"]), resource_id=member.resource_id, role=member.role, family=member.family)
    entry = {"state": "available", "resource_id": member.resource_id, "path": str(target), "size": 100}
    snapshot["model_cache"] = {"schema_version": 1, "entries": {"first": entry, "samecopy": deepcopy(entry)},
        "operations": {}, "leases": {"manual": {"state": "active", "entry_ids": ["first"]}}, "root_generations": {}}
    result = recommend_placements(snapshot, requirements, free_bytes=1000)
    assert result["charged_bytes"] == 100 and result["proposed_new_bytes"] == 50
    row = result["rows"][0]
    assert row["pinned"] and row["protected"] and not row["keep_fast"]
    assert row["total_bytes"] == 150 and row["additional_bytes"] == 50


def test_single_location_never_suggests_copy_and_projection_never_mutates(tmp_path):
    snapshot = synthetic_placement_snapshot(tmp_path)
    snapshot["workspace"]["storage_policy"] = {"schema_version": 1, "mode": "single"}
    before = deepcopy(snapshot)
    row = recommend_placements(snapshot, known_placement_requirements(snapshot))["rows"][0]
    assert row["status"] == "in_place" and row["additional_bytes"] == 0
    assert snapshot == before


def test_deterministic_bounded_order_does_not_use_selection_recency(tmp_path):
    snapshot = synthetic_placement_snapshot(tmp_path)
    snapshot["resources"][anima.QWEN_ID]["user"].update(use_count=999, last_used_at="2099-01-01")
    requirements = known_placement_requirements(snapshot)
    result = recommend_placements(snapshot, requirements, free_bytes=1000, limit=1)
    assert result["truncated"] and result["rows"][0]["resource_id"] == anima.BASE_ID
    assert result["rows"][0]["successful_use_count"] == 0
    other = deepcopy(snapshot); other["resources"] = dict(reversed(list(other["resources"].items())))
    assert recommend_placements(other, requirements, free_bytes=1000, limit=1) == result


def test_rank_uses_verified_recency_then_frequency_and_favorites(tmp_path):
    from core.model_usage import usage_state
    snapshot = synthetic_placement_snapshot(tmp_path)
    for record in snapshot["resources"].values():
        record["user"]["favorite"] = False
    state = usage_state({})
    state.update(generation="a" * 32, enabled=True, next_sequence=4, closed_through=3)
    for sequence, identity, completed in ((1, anima.QWEN_ID, "2026-09-17T12:00:00Z"),
            (2, anima.QWEN_ID, "2026-09-17T12:00:00Z"), (3, anima.VAE_ID, "2026-09-18T12:00:00Z")):
        state["observations"].append({"sequence": sequence, "owner_id": "synthetic", "owner_version": "1",
            "execution_id": f"run-{sequence}", "resource_ids": [identity], "required_set_digest": "b" * 64,
            "completed_at": completed})
    snapshot["model_usage"] = state
    result = recommend_placements(snapshot, {}, free_bytes=1000)
    assert [row["resource_id"] for row in result["rows"]] == [anima.VAE_ID, anima.QWEN_ID, anima.BASE_ID]
    state["observations"][2]["completed_at"] = "2026-09-17T12:00:00Z"
    assert recommend_placements(snapshot, {}, free_bytes=1000)["rows"][0]["resource_id"] == anima.QWEN_ID
    snapshot["resources"][anima.BASE_ID]["user"]["favorite"] = True
    assert recommend_placements(snapshot, {}, free_bytes=1000)["rows"][0]["resource_id"] == anima.BASE_ID
