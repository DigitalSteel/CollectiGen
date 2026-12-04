"""Synthetic selected-model SwarmUI metadata import; no live source or user data."""
from __future__ import annotations

from contextlib import contextmanager
from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from core.model_resource_registry import ModelResourceRegistry, inspect_model_resource
from core.model_workspace import ModelWorkspace
from core.swarm_model_import import (
    PINNED_SWARM_REVISION, SwarmModelImport, SwarmModelImportError,
    parse_describe_model, project_swarm_model_evidence,
)
from core.swarm_model_paths import ModelPathInventory, ROLE_FIELDS


def make_fast_source(tmp_path):
    """Real synthetic cache owner; transport/folder inventory are inert fixtures."""
    if os.name != "nt": pytest.skip("Windows cache/file pin qualification")
    from tests.test_model_cache import make_cache, prepare
    from core.model_cache_reference import ModelCacheReferenceService
    from core.model_engine_locations import project_swarm_hot_folders
    from core.swarm_model_import import CacheSourceSelection
    cache, requirements = make_cache(tmp_path)
    prepared = prepare(cache, requirements)
    assert prepared.status == "complete", prepared.message
    references = ModelCacheReferenceService(cache)
    binding = prepared.bindings[0]
    snapshot, token = cache.registry.snapshot()
    fast_root = snapshot["workspace"]["storage_policy"]["fast_root"]
    workspace = ModelWorkspace(cache.registry, protected_roots=(fast_root,), cache_references=references)
    transport = _Transport(binding.path.name)
    paths = _Paths(tmp_path / "Swarm", transport)
    projected = project_swarm_hot_folders(snapshot, paths.inventory, (prepared.operation_id,), registry_token=token)
    assert not projected.held
    paths.inventory = ModelPathInventory(fast_root, projected.values, paths.binding, "fast-folders")
    importer = SwarmModelImport(workspace, paths, cache_references=references)
    selection = CacheSourceSelection(binding.entry_id, prepared.manual_pin_id, binding.role, binding.family)
    return importer, cache, prepared, paths, transport, selection, requirements


@pytest.fixture
def fast_setup(tmp_path):
    return make_fast_source(tmp_path)


def fast_preview(setup):
    importer, cache, prepared, _, _, selection, _ = setup
    binding = prepared.bindings[0]
    return importer.preview(binding.resource_id, binding.path, subtype="Stable-Diffusion", model_name=binding.path.name,
        expected_registry=cache.registry.snapshot()[1], cache_selection=selection)


def test_fast_candidates_do_not_hash_or_describe_and_permanent_fallback_is_held(fast_setup, monkeypatch):
    importer, cache, prepared, paths, transport, selection, _ = fast_setup
    monkeypatch.setattr("core.model_cache.inspect_model_resource", lambda *a, **k: pytest.fail("Candidates hashed Fast bytes"))
    monkeypatch.setattr("core.swarm_model_import.inspect_model_resource", lambda *a, **k: pytest.fail("Candidates hashed permanent bytes"))
    binding = prepared.bindings[0]
    choices = importer.candidates(binding.resource_id, binding.path, expected_registry=cache.registry.snapshot()[1], cache_selection=selection)
    assert choices[0].model_name == binding.path.name and not transport.calls
    unguarded = SwarmModelImport(ModelWorkspace(cache.registry), paths)
    with pytest.raises(SwarmModelImportError, match="Fast source"):
        unguarded.candidates(binding.resource_id, binding.path, expected_registry=cache.registry.snapshot()[1])


def test_fast_metadata_preview_apply_hash_once_and_hold_publication(fast_setup, monkeypatch):
    import core.model_cache as cache_module
    from core.model_use_leases import cache_lock
    from core.model_resource_registry import ModelResourceError
    importer, cache, prepared, _, _, _, requirements = fast_setup
    reads = []
    original_inspect = cache_module.inspect_model_resource
    def inspected(path, **kwargs):
        reads.append(Path(path)); return original_inspect(path, **kwargs)
    monkeypatch.setattr(cache_module, "inspect_model_resource", inspected)
    monkeypatch.setattr("core.swarm_model_import.inspect_model_resource", lambda *a, **k: pytest.fail("Extra importer hash"))
    reviewed = fast_preview(fast_setup)
    assert reads == [prepared.bindings[0].path]
    before = cache.registry.snapshot()[0]
    original_save = cache.registry._save
    writes = []
    def saved(value, token):
        with pytest.raises(ModelResourceError):
            with cache_lock(cache.registry): pass
        with pytest.raises(OSError):
            with prepared.bindings[0].path.open("r+b"): pass
        writes.append(True)
        return original_save(value, token)
    monkeypatch.setattr(cache.registry, "_save", saved)
    importer.apply(reviewed, confirmed=True)
    assert writes == [True] and reads == [prepared.bindings[0].path] * 2
    after = ModelResourceRegistry(cache.registry.path).snapshot()[0]
    record = after["resources"][reviewed.resource_id]
    assert record["swarm_model_evidence"][0]["metadata"]["title"] == "Swarm title"
    assert record["locations"] == before["resources"][reviewed.resource_id]["locations"]
    assert after["model_cache"] == before["model_cache"]
    assert requirements.resources[0].archive_path not in reads


@pytest.mark.parametrize("change", ["payload", "root", "folder", "duplicate", "revision", "enrollment", "pin", "forged"])
def test_fast_metadata_stale_source_or_authority_never_publishes(fast_setup, change):
    from core.model_resource_registry import ModelResourceError
    from tests.test_model_cache import release
    importer, cache, prepared, paths, transport, _, _ = fast_setup
    reviewed = fast_preview(fast_setup)
    if change == "payload": transport.model["title"] = "changed"
    elif change == "root": paths.inventory = replace(paths.inventory, model_root=paths.inventory.model_root + "-old")
    elif change == "folder": paths.inventory.values["sdmodelfolder"] = paths.inventory.model_root
    elif change == "duplicate": paths.inventory.values["sdmodelfolder"] += ";" + paths.inventory.values["sdmodelfolder"]
    elif change == "revision": paths.record["source_revision"] = "new-version"
    elif change == "enrollment": paths.binding["server_id"] = "changed"
    elif change == "pin": release(cache, prepared)
    else: reviewed = replace(reviewed, cache_review=replace(reviewed.cache_review, review_id="forged"))
    with pytest.raises(ModelResourceError): importer.apply(reviewed, confirmed=True)
    assert not cache.registry.snapshot()[0]["resources"][reviewed.resource_id].get("swarm_model_evidence")


def test_fast_metadata_cancellation_releases_owner_without_writes(fast_setup, monkeypatch):
    from core.model_use_leases import cache_lock
    importer, cache, prepared, _, transport, _, _ = fast_setup
    reviewed = fast_preview(fast_setup)
    before = cache.registry.snapshot()
    original_post = transport.post
    def cancelled(*args, **kwargs):
        original_post(*args, **kwargs)
        raise InterruptedError("synthetic source cancellation")
    monkeypatch.setattr(transport, "post", cancelled)
    with pytest.raises((InterruptedError, SwarmModelImportError)): importer.apply(reviewed, confirmed=True)
    assert cache.registry.snapshot() == before
    with cache_lock(cache.registry): pass
    with prepared.bindings[0].path.open("r+b"): pass


def test_fast_source_ignores_more_than_64_unrelated_preparation_records(fast_setup):
    importer, cache, prepared, _, _, selection, _ = fast_setup
    from core.model_use_leases import cache_state
    with cache.registry._writer():
        value, token = cache.registry.snapshot()
        state = cache_state(value)
        generation = state["entries"][selection.entry_id]["root_generation"]
        for index in range(70):
            operation_id = f"{index + 1000:032x}"
            pin_id = f"{index + 2000:032x}"
            state["operations"][operation_id] = {"kind": "prepare", "phase": "complete" if index % 2 else "recovery_required",
                "root_generation": generation, "entry_ids": [], "members": [], "manual_pin_id": pin_id,
                "binding_contexts": {}, "qualification": "unknown"}
            state["leases"][pin_id] = {"kind": "manual", "state": "active", "entry_ids": [], "operation_id": operation_id}
        cache.registry._save(value, token)
    reviewed = fast_preview(fast_setup)
    importer.apply(reviewed, confirmed=True)
    assert cache.registry.snapshot()[0]["resources"][prepared.bindings[0].resource_id]["swarm_model_evidence"]


@pytest.mark.parametrize("when", ["before", "during_read"])
def test_fast_compound_folder_name_shadow_is_held_without_namespace_hashing(fast_setup, tmp_path, monkeypatch, when):
    from core.model_cache import CacheResource, ModelRequirementSet
    from tests.test_model_cache import prepare
    importer, cache, prepared, paths, transport, selection, requirements = fast_setup
    other = requirements.resources[0].archive_path.parent / "other.safetensors"
    other.write_bytes(_model_bytes(b"5678"))
    identity = cache.registry.register(inspect_model_resource(other), role="checkpoint", family="Flux",
        expected_registry=cache.registry.snapshot()[1])
    second = prepare(cache, ModelRequirementSet((CacheResource(identity, other, "checkpoint", "Flux"),)))
    assert second.status == "complete", second.message
    alternate = second.bindings[0].path.parent
    paths.inventory.values["sdmodelfolder"] += ";" + str(alternate)
    binding = prepared.bindings[0]
    assert importer.candidates(binding.resource_id, binding.path, expected_registry=cache.registry.snapshot()[1],
        cache_selection=selection)[0].model_name == binding.path.name
    def shadow(): (alternate / binding.path.name).write_bytes(_model_bytes(b"xxxx"))
    if when == "before": shadow()
    else:
        original = transport.post
        def post(*args, **kwargs):
            result = original(*args, **kwargs); shadow(); return result
        monkeypatch.setattr(transport, "post", post)
    with pytest.raises(SwarmModelImportError, match="shadowed"):
        fast_preview(fast_setup)
    assert not cache.registry.snapshot()[0]["resources"][binding.resource_id].get("swarm_model_evidence")


def _model_bytes(data=b"1234"):
    header = json.dumps({"w": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}).encode()
    return len(header).to_bytes(8, "little") + header + data


class _Transport:
    def __init__(self, name):
        self.calls = []
        self.model = {"name": name, "local": True, "title": "Swarm title",
                      "author": "Source author", "architecture": "sdxl/synthetic",
                      "trigger_phrase": "synthetic trigger", "hash_sha256": "tensor-only",
                      "future_hint": {"kept": "inert"}}

    def post(self, route, payload, *, max_bytes):
        self.calls.append((route, deepcopy(payload)))
        assert route == "DescribeModel"
        assert max_bytes == 1024 * 1024
        return {"model": deepcopy(self.model)}


class _Manager:
    def __init__(self, transport):
        self.transport = transport

    def _server_session(self, record):
        return self.transport, "synthetic-session"


class _Paths:
    def __init__(self, install_root, transport):
        self.manager = _Manager(transport)
        self.record = {"install_root": str(install_root), "source_revision": PINNED_SWARM_REVISION}
        self.binding = {"endpoint": "http://127.0.0.1:9999", "server_id": "synthetic-server",
                        "source_revision": PINNED_SWARM_REVISION, "record_sha256": "synthetic"}
        values = {field: field for field in ROLE_FIELDS}
        self.inventory = ModelPathInventory("Models", values, self.binding, "synthetic-folders")

    def _record(self):
        return deepcopy(self.record)

    def _binding(self, record):
        return deepcopy(self.binding)

    def read(self):
        return deepcopy(self.inventory)


@pytest.fixture
def setup(tmp_path):
    install = tmp_path / "Swarm"
    selected = install / "Models" / "sdlorafolder" / "nested" / "chosen.safetensors"
    selected.parent.mkdir(parents=True)
    selected.write_bytes(_model_bytes())
    registry = ModelResourceRegistry(tmp_path / "private" / "resources.json")
    workspace = ModelWorkspace(registry)
    inspection = inspect_model_resource(selected)
    identity = registry.register(inspection, role="lora", family="SDXL",
        expected_registry=registry.snapshot()[1])
    transport = _Transport("nested/chosen.safetensors")
    paths = _Paths(install, transport)
    importer = SwarmModelImport(workspace, paths)
    return importer, registry, paths, transport, identity, selected


def _preview(setup):
    importer, registry, _, _, identity, selected = setup
    token = registry.snapshot()[1]
    choices = importer.candidates(identity, selected, expected_registry=token)
    assert len(choices) == 1
    choice = choices[0]
    assert (choice.subtype, choice.model_name, choice.role_field) == (
        "LoRA", "nested/chosen.safetensors", "sdlorafolder")
    return importer.preview(identity, selected, subtype=choice.subtype,
        model_name=choice.model_name, expected_registry=token)


def test_parser_bounded_selected_local_schema_and_unknown_inert():
    model = {"name": "nested/chosen.safetensors", "local": True, "title": "Source title",
             "future": {"unknown": [1, 2]}}
    parsed = parse_describe_model({"model": model}, subtype="LoRA", model_name=model["name"])
    assert parsed == model and parsed is not model
    with_artwork = parse_describe_model({"model": {**model, "preview_image": "data:image/png;base64,opaque"}},
        subtype="LoRA", model_name=model["name"])
    assert with_artwork == model
    for invalid in ({"model": {**model, "local": False}},
                    {"model": {**model, "name": "another.safetensors"}},
                    {"model": {**model, "title": 5}},
                    {"model": {**model, "future": "x" * (129 * 1024)}},
                    {"model": {**model, "preview_image": "x" * (1024 * 1024)}},
                    {"models": [model]}):
        with pytest.raises(SwarmModelImportError):
            parse_describe_model(invalid, subtype="LoRA", model_name=model["name"])
    with pytest.raises(SwarmModelImportError):
        parse_describe_model({"model": model}, subtype="LoRA", model_name="../chosen.safetensors")


def test_candidates_are_exact_and_do_not_read_model_bytes(setup, monkeypatch):
    importer, registry, paths, transport, identity, selected = setup
    monkeypatch.setattr("core.swarm_model_import.inspect_model_resource",
        lambda *a, **k: pytest.fail("candidate selection must not hash model bytes"))
    choices = importer.candidates(identity, selected, expected_registry=registry.snapshot()[1])
    assert choices[0].model_name == "nested/chosen.safetensors"
    assert transport.calls == []
    paths.inventory = ModelPathInventory("Models;Another", paths.inventory.values,
        paths.binding, "compound-folders")
    with pytest.raises(SwarmModelImportError, match="Compound"):
        importer.candidates(identity, selected, expected_registry=registry.snapshot()[1])
    paths.inventory = ModelPathInventory("Models", paths.inventory.values, paths.binding, "folders")
    paths.record["source_revision"] = "unqualified"
    with pytest.raises(SwarmModelImportError, match="revision"):
        importer.candidates(identity, selected, expected_registry=registry.snapshot()[1])


def test_correspondence_helper_is_detached_and_cannot_adopt_changed_enrollment(setup, monkeypatch):
    importer, registry, paths, transport, identity, selected = setup
    monkeypatch.setattr("core.swarm_model_import.inspect_model_resource",
        lambda *_a, **_k: pytest.fail("Correspondence is not a model-byte proof"))
    token = registry.snapshot()[1]
    result = importer.correspondence(identity, selected, expected_registry=token)
    assert result.resource_id == identity and result.selected_path == selected
    assert result.choice.model_name == "nested/chosen.safetensors"
    assert len(result.folder_fingerprint) == 64 and result.registry_token == token
    result.record["identity"]["size"] = 0
    result.source_binding["server_id"] = "modified detached result"
    assert registry.snapshot()[0]["resources"][identity]["identity"]["size"] > 0
    assert paths.binding["server_id"] == "synthetic-server" and transport.calls == []
    original_read = paths.read
    def change_during_read():
        inventory = original_read()
        paths.binding["server_id"] = "changed"
        return inventory
    monkeypatch.setattr(paths, "read", change_during_read)
    with pytest.raises(SwarmModelImportError, match="enrollment changed"):
        importer.correspondence(identity, selected, expected_registry=token)


def test_review_apply_reopen_projection_and_repeat_is_noop(setup, monkeypatch):
    importer, registry, _, transport, identity, selected = setup
    preview = _preview(setup)
    assert preview.action == "append" and preview.before == ()
    assert preview.proposed["hash_scope"] == "swarm_tensor_only_unverified"
    assert transport.calls and all(route == "DescribeModel" for route, _ in transport.calls)
    before, token = registry.snapshot()
    with pytest.raises(SwarmModelImportError, match="Confirm"):
        importer.apply(preview)
    assert registry.snapshot()[1] == token
    pinned = []
    @contextmanager
    def held(path, roots):
        pinned.append(True)
        try:
            yield
        finally:
            pinned.pop()
    original_writer = importer.workspace.attach_swarm_model_evidence
    def checked_writer(*args, **kwargs):
        assert pinned == [True]
        return original_writer(*args, **kwargs)
    monkeypatch.setattr("core.swarm_model_import._pinned_model_file", held)
    monkeypatch.setattr(importer.workspace, "attach_swarm_model_evidence", checked_writer)
    updated = importer.apply(preview, confirmed=True)
    assert not pinned and updated != token
    reopened, token = ModelResourceRegistry(registry.path).snapshot()
    record = reopened["resources"][identity]
    assert record["declarations"] == before["resources"][identity]["declarations"]
    assert record.get("user") == before["resources"][identity].get("user")
    rows = project_swarm_model_evidence(record)
    assert len(rows) == 1 and rows[0]["status"] == "attributed"
    assert rows[0]["known"]["title"] == "Swarm title"
    assert rows[0]["unknown_fields"] == ("future_hint", "hash_sha256")
    assert rows[0]["raw"]["metadata"]["future_hint"] == {"kept": "inert"}
    again = _preview(setup)
    assert again.action == "unchanged"
    assert importer.apply(again, confirmed=True) == token
    assert registry.snapshot()[1] == token


def test_preview_and_apply_hold_remote_source_drift_file_drift_and_registry_drift(setup, monkeypatch):
    importer, registry, paths, transport, identity, selected = setup
    transport.model["local"] = False
    with pytest.raises(SwarmModelImportError, match="Remote"):
        _preview(setup)
    transport.model["local"] = True
    preview = _preview(setup)
    monkeypatch.setattr("core.swarm_model_import._pinned_model_file",
        lambda *a, **k: _null_context())
    transport.model["title"] = "Changed source title"
    with pytest.raises(SwarmModelImportError, match="changed after review"):
        importer.apply(preview, confirmed=True)
    transport.model["title"] = "Swarm title"
    paths.inventory = ModelPathInventory("Models", paths.inventory.values,
        paths.binding, "changed-folder-projection")
    with pytest.raises(SwarmModelImportError, match="changed after review"):
        importer.apply(preview, confirmed=True)
    paths.inventory = ModelPathInventory("Models", paths.inventory.values,
        paths.binding, "synthetic-folders")
    selected.write_bytes(_model_bytes(b"5678"))
    with pytest.raises(SwarmModelImportError, match="selected bytes"):
        importer.apply(preview, confirmed=True)
    selected.write_bytes(_model_bytes())
    value, token = registry.snapshot()
    importer.workspace.save_notes(identity, tags=["user-owned"], notes="kept",
        expected_registry=token)
    with pytest.raises(SwarmModelImportError, match="changed"):
        importer.apply(preview, confirmed=True)
    assert registry.snapshot()[0]["resources"][identity]["user"]["notes"] == "kept"


@contextmanager
def _null_context():
    yield


def test_projection_holds_future_malformed_and_cross_identity_claims(setup):
    preview = _preview(setup)
    identity = preview.resource_id
    valid = preview.proposed
    for row in ({**valid, "schema_version": 2},
                {**valid, "source_digest": "wrong"},
                {**valid, "resource_id": "sha256:" + "0" * 64},
                {**valid, "authority": "verified"},
                {**valid, "metadata": {**valid["metadata"], "preview_image": "opaque"}},
                {"broken": True}):
        result = project_swarm_model_evidence({"identity": {"resource_id": identity},
                                                "swarm_model_evidence": [row]})
        assert result == ({"status": "held", "summary": "Unreadable SwarmUI evidence; inspect Raw Details."},)
    assert project_swarm_model_evidence({"identity": {"resource_id": identity},
        "swarm_model_evidence": [valid]})[0]["status"] == "attributed"


def test_apply_rejects_changed_review_before_source_read(setup):
    importer, _, _, transport, _, _ = setup
    preview = _preview(setup)
    prior_reads = len(transport.calls)
    preview.proposed["metadata"]["title"] = "Changed displayed proposal"
    with pytest.raises(SwarmModelImportError, match="digest"):
        importer.apply(preview, confirmed=True)
    assert len(transport.calls) == prior_reads


def test_reenrollment_bookkeeping_does_not_duplicate_same_source_claim(setup):
    importer, registry, paths, _, _, _ = setup
    first = _preview(setup)
    importer.apply(first, confirmed=True)
    token = registry.snapshot()[1]
    paths.binding["record_sha256"] = "refreshed-enrollment-bookkeeping"
    paths.inventory = ModelPathInventory("Models", paths.inventory.values,
        deepcopy(paths.binding), "refreshed-inventory-fingerprint")
    again = _preview(setup)
    assert again.source_digest == first.source_digest and again.action == "unchanged"
    assert importer.apply(again, confirmed=True) == token
