"""Saved location proposals are pure and never grant an engine write."""
import pytest
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

from core.model_engine_locations import propose_swarm_folders, project_swarm_hot_folders, SWARM_PATH_REVISION
from core.swarm_model_paths import ROLE_FIELDS, ModelPathError, ModelPathInventory
from core.model_storage_policy import load_policy, fast_destination, root_generation


def hot_snapshot(tmp_path):
    workspace = {"default_destination": str(tmp_path / "archive"), "storage_policy": {
        "schema_version": 1, "mode": "tiered", "fast_root": str(tmp_path / "fast"),
        "cache_limit_bytes": 1024**3, "minimum_free_bytes": 0}}
    policy = load_policy(workspace)
    generation = root_generation(policy.fast_root)
    context = {"role": "checkpoint", "family": "SDXL", "media_type": "Images"}
    resource_id = "sha256:" + "a" * 64
    path = fast_destination(policy, resource_id=resource_id, **context)
    state = {"schema_version": 1, "root_generations": {generation: {"schema_version": 1, "root": policy.fast_root}},
        "entries": {"entry": {"state": "available", "resource_id": resource_id, "path": str(path),
            "root_generation": generation, "contexts": [context]}},
        "operations": {"prep": {"kind": "prepare", "phase": "complete", "root_generation": generation,
            "entry_ids": ["entry"], "binding_contexts": {"entry": context}, "qualification": "unknown"}},
        "leases": {"pin": {"kind": "manual", "state": "active", "entry_ids": ["entry"]}}}
    inventory = ModelPathInventory("Models;D:/Archive", current(), {"source_revision": SWARM_PATH_REVISION}, "inventory")
    return {"workspace": workspace, "model_cache": state}, inventory


def test_tiered_legacy_append_requires_prepared_handoff(tmp_path):
    snapshot, _ = hot_snapshot(tmp_path)
    with pytest.raises(ModelPathError, match="Prepare for Use"):
        propose_swarm_folders(snapshot["workspace"], current())


def test_hot_projection_exact_roles_removes_fallbacks_without_filesystem_reads(tmp_path, monkeypatch):
    snapshot, inventory = hot_snapshot(tmp_path)
    original = deepcopy(snapshot)
    def forbidden(*args, **kwargs):
        pytest.fail("Pure projection must not inspect any directory")
    monkeypatch.setattr(Path, "stat", forbidden)
    result = project_swarm_hot_folders(snapshot, inventory, ("prep",), registry_token="token")
    assert not result.held and result.qualification == "unknown"
    assert result.after_model_root == snapshot["workspace"]["storage_policy"]["fast_root"]
    assert result.values["sdmodelfolder"] == str(Path(snapshot["model_cache"]["entries"]["entry"]["path"]).parent)
    assert len(result.empty_directories) == 6 and len(result.removals) == 8
    assert all(value for value in result.values.values())
    assert "Unknown" in result.review_text and "not filesystem isolation" in result.review_text
    assert snapshot == original


@pytest.mark.parametrize("change", ["released", "uncertain", "incomplete", "unsupported", "wrong_version"])
def test_hot_projection_holds_unready_preparations(tmp_path, change):
    snapshot, inventory = hot_snapshot(tmp_path)
    state = snapshot["model_cache"]
    if change in ("released", "uncertain"):
        state["leases"]["pin"]["state"] = change
    elif change == "incomplete":
        state["operations"]["prep"]["phase"] = "prepared"
    elif change == "unsupported":
        state["operations"]["prep"]["binding_contexts"]["entry"]["role"] = "upscaler"
    else:
        inventory = replace(inventory, binding={"source_revision": "unknown"})
    assert project_swarm_hot_folders(snapshot, inventory, ("prep",), registry_token="token").held


def test_hot_projection_admits_all_adjacent_owned_files_only_when_pinned(tmp_path):
    snapshot, inventory = hot_snapshot(tmp_path)
    state = snapshot["model_cache"]
    adjacent = deepcopy(state["entries"]["entry"])
    adjacent["path"] = str(Path(adjacent["path"]).with_name("b" * 64 + ".safetensors"))
    adjacent["resource_id"] = "sha256:" + "b" * 64
    state["entries"]["adjacent"] = adjacent
    result = project_swarm_hot_folders(snapshot, inventory, ("prep",), registry_token="token")
    assert result.held and result.entry_ids == ("adjacent", "entry")
    state["leases"]["pin"]["entry_ids"].append("adjacent")
    assert not project_swarm_hot_folders(snapshot, inventory, ("prep",), registry_token="token").held


@pytest.mark.parametrize("kind", ["execution_preparation", "execution", "future_owner", None])
@pytest.mark.parametrize("adjacent", [False, True])
def test_hot_projection_requires_manual_protection_for_selected_and_adjacent_files(tmp_path, kind, adjacent):
    snapshot, inventory = hot_snapshot(tmp_path)
    state = snapshot["model_cache"]
    entry_id = "entry"
    if adjacent:
        entry_id = "adjacent"
        entry = deepcopy(state["entries"]["entry"])
        entry["path"] = str(Path(entry["path"]).with_name("b" * 64 + ".safetensors"))
        entry["resource_id"] = "sha256:" + "b" * 64
        state["entries"][entry_id] = entry
    else:
        state["leases"].clear()
    lease = {"state": "active", "entry_ids": [entry_id], "reserved_entry_ids": [entry_id]}
    if kind is not None:
        lease["kind"] = kind
    state["leases"]["other-runtime"] = lease
    original = deepcopy(snapshot)
    held = project_swarm_hot_folders(snapshot, inventory, ("prep",), registry_token="token").held
    assert any("manual external-use pin" in reason and "Prepare for Use" in reason for reason in held)
    assert snapshot == original
    state["leases"]["external-use"] = {"kind": "manual", "state": "active", "entry_ids": [entry_id]}
    assert not project_swarm_hot_folders(snapshot, inventory, ("prep",), registry_token="token").held
    # An independent uncertain consumer still blocks even with a manual pin.
    state["leases"]["uncertain-owner"] = {"kind": "execution", "state": "uncertain", "entry_ids": [entry_id]}
    assert project_swarm_hot_folders(snapshot, inventory, ("prep",), registry_token="token").held


def current():return {field:"Existing/"+field for field in ROLE_FIELDS}


def test_family_destinations_use_canonical_roles_and_keep_old_entries(tmp_path):
    root=tmp_path/"SDXL"
    original=current()
    result=propose_swarm_folders({"family_destinations":{"Images:SDXL":str(root)}},original)
    assert len(result.additions)==7  # checkpoint/unet share one canonical folder
    assert result.values["sdmodelfolder"]==original["sdmodelfolder"]+";"+str(root/"Main Models")
    assert result.values["sdlorafolder"].endswith(str(root/"LoRAs"))
    assert result.values["sdvaefolder"].endswith(str(root/"VAEs"))
    assert original==current() and not root.exists() and not result.held


def test_exact_override_and_video_destinations_remain_distinct(tmp_path):
    workspace={"family_destinations":{"Images:SDXL":str(tmp_path/"XL"),"Video:Wan2.2":str(tmp_path/"Wan")},
        "destination_overrides":{"lora:SDXL":str(tmp_path/"Special XL LoRAs"),"lora":str(tmp_path/"Legacy LoRAs")}}
    result=propose_swarm_folders(workspace,current())
    folders=result.values["sdlorafolder"].split(";")
    assert str(tmp_path/"Special XL LoRAs") in folders
    assert str(tmp_path/"Wan"/"LoRAs") in folders
    assert str(tmp_path/"Legacy LoRAs") in folders
    assert str(tmp_path/"XL"/"LoRAs") not in folders


def test_proposal_deduplicates_windows_case_and_repeat(tmp_path):
    workspace={"destination_overrides":{"lora":str(tmp_path/"LoRAs")}}
    existing=current();existing["sdlorafolder"]=str(tmp_path/"loras")
    result=propose_swarm_folders(workspace,existing)
    assert not result.additions and result.values==existing
    once=propose_swarm_folders(workspace,current())
    assert not propose_swarm_folders(workspace,once.values).additions


def test_mixed_default_and_unclassified_are_not_shared_under_every_role(tmp_path):
    workspace={"default_destination":str(tmp_path/"Mixed"),"family_destinations":{"Unclassified":str(tmp_path/"Unknown")}}
    result=propose_swarm_folders(workspace,current())
    assert result.values==current() and not result.additions
    assert len(result.held)==2


@pytest.mark.parametrize("path",["relative/models","C:/models;another", "C:/models\nother"])
def test_unsupported_paths_are_held(path):
    result=propose_swarm_folders({"destination_overrides":{"vae":path}},current())
    assert not result.additions and result.held


def test_conflicting_family_aliases_are_held(tmp_path):
    result=propose_swarm_folders({"family_destinations":{"Images:SDXL":str(tmp_path/"A"),"Images:SDXL 1.0":str(tmp_path/"B")}},current())
    assert not result.additions and result.held


def test_unsupported_engine_roles_do_not_gain_path_mappings(tmp_path):
    result=propose_swarm_folders({"family_destinations":{"Analysis":str(tmp_path/"Analysis"),"Upscalers":str(tmp_path/"Upscalers")}},current())
    assert not result.additions and result.values==current()


def test_full_existing_list_is_preserved_without_overflow(tmp_path):
    existing=current();existing["sdlorafolder"]="x"*4096
    result=propose_swarm_folders({"destination_overrides":{"lora":str(tmp_path/"LoRAs")}},existing)
    assert result.values==existing and result.held


@pytest.mark.parametrize("workspace",[{"family_destinations":[]},{"destination_overrides":{1:"bad"}},{"destination_overrides":{"lora":None}}])
def test_malformed_saved_settings_hold(workspace):
    with pytest.raises(ModelPathError):propose_swarm_folders(workspace,current())
