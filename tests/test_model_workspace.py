from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from pathlib import Path

import pytest

from core.model_resource_registry import ModelResourceRegistry, ModelResourceError
from core.model_workspace import ModelWorkspace, preview_acquisition, acquire_model, validate_download_url
from core.model_organization import family_destination_template


def test_cache_swarm_publisher_rejects_bare_results_foreign_reviews_and_permanent_bypass(tmp_path):
    from dataclasses import replace
    from tests.test_swarm_model_import import make_fast_source, fast_preview
    from core.model_cache_reference import ModelCacheReferenceService, VerifiedCacheReference
    setup = make_fast_source(tmp_path)
    importer, cache, _, _, _, _, _ = setup
    reviewed = fast_preview(setup)
    before = cache.registry.snapshot()
    bare = VerifiedCacheReference(reviewed.cache_review, reviewed.inspection)
    with pytest.raises(ModelResourceError, match="issued"):
        importer.workspace.attach_swarm_model_evidence_from_cache(bare, build_claim=lambda _: reviewed.proposed,
            expected_registry=before[1])
    foreign = ModelWorkspace(cache.registry, cache_references=ModelCacheReferenceService(cache))
    with pytest.raises(ModelResourceError, match="issued"):
        foreign.attach_swarm_model_evidence_from_cache(reviewed.cache_review, build_claim=lambda _: reviewed.proposed,
            expected_registry=before[1])
    with pytest.raises(ModelResourceError, match="guard"):
        ModelWorkspace(cache.registry).attach_swarm_model_evidence(reviewed.resource_id, reviewed.proposed,
            reviewed.inspection, expected_registry=before[1])
    assert cache.registry.snapshot() == before


def test_cache_swarm_publisher_callback_failure_releases_guard(tmp_path):
    from tests.test_swarm_model_import import make_fast_source, fast_preview
    from core.model_use_leases import cache_lock
    setup = make_fast_source(tmp_path)
    importer, cache, prepared, _, _, _, _ = setup
    reviewed = fast_preview(setup)
    before = cache.registry.snapshot()
    def fail(_): raise RuntimeError("synthetic source failure")
    with pytest.raises(RuntimeError, match="source failure"):
        importer.workspace.attach_swarm_model_evidence_from_cache(reviewed.cache_review, build_claim=fail,
            expected_registry=before[1])
    assert cache.registry.snapshot() == before
    with cache_lock(cache.registry): pass
    with prepared.bindings[0].path.open("r+b"): pass


def test_destinations_and_tier_policy_publish_once_or_not_at_all(tmp_path, monkeypatch):
    from core.model_workspace import ModelWorkspace
    from core.model_resource_registry import ModelResourceRegistry
    registry = ModelResourceRegistry(tmp_path / "atomic-policy.json")
    service = ModelWorkspace(registry)
    original_save = registry._save
    publications = []
    def saved(value, token):
        publications.append(value)
        return original_save(value, token)
    monkeypatch.setattr(registry, "_save", saved)
    archive, fast = tmp_path / "archive", tmp_path / "fast"
    service.save_destinations(str(archive), {}, expected_registry=registry.snapshot()[1],
        storage_policy={"mode": "tiered", "fast_root": str(fast), "cache_limit_bytes": 1000})
    assert len(publications) == 1
    value, token = registry.snapshot()
    assert value["workspace"]["default_destination"] == str(archive)
    assert value["workspace"]["storage_policy"]["fast_root"] == str(fast)
    with pytest.raises(RuntimeError):
        service.save_destinations(str(fast / "overlap"), {}, expected_registry=token)
    assert len(publications) == 1 and registry.snapshot()[0] == value
    with pytest.raises(RuntimeError):
        service.save_destinations(str(tmp_path / "other"), {}, expected_registry=token, storage_policy=[])
    assert registry.snapshot()[0] == value
    assert not archive.exists() and not fast.exists()

def model_bytes():
    header = json.dumps({"w": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}).encode()
    return len(header).to_bytes(8, "little") + header + b"1234"


def exact_copy_fixture(workspace, tmp_path):
    from core.model_resource_registry import inspect_model_resource
    original = tmp_path / "original.safetensors"; original.write_bytes(model_bytes())
    identity = workspace.registry.register(inspect_model_resource(original), role="lora", family="SDXL",
        expected_registry=workspace.registry.snapshot()[1])
    copy = tmp_path / "copy.safetensors"; copy.write_bytes(original.read_bytes())
    return identity, copy, workspace.registry.snapshot()[1]


def test_exact_copy_preview_is_read_only_and_apply_preserves_selected_identity(workspace, tmp_path):
    identity, copy, token = exact_copy_fixture(workspace, tmp_path)
    preview = workspace.preview_exact_location(identity, copy, expected_registry=token)
    assert workspace.registry.snapshot()[1] == token
    assert workspace.attach_exact_location(preview) == identity
    assert len(workspace.registry.snapshot()[0]["resources"]) == 1
    assert len(workspace.registry.snapshot()[0]["resources"][identity]["locations"]) == 2


def test_exact_copy_protected_and_reparse_guard_precedes_model_io(workspace, tmp_path, monkeypatch):
    import core.model_workspace as module
    identity, copy, token = exact_copy_fixture(workspace, tmp_path)
    preview = workspace.preview_exact_location(identity, copy, expected_registry=token)
    monkeypatch.setattr(module, "inspect_model_resource", lambda *args, **kwargs: pytest.fail("Guard must precede inspection"))
    workspace.protected_roots = (tmp_path,)
    with pytest.raises(ModelResourceError, match="separate"):
        workspace.preview_exact_location(identity, copy, expected_registry=token)
    with pytest.raises(ModelResourceError, match="separate"):
        workspace.attach_exact_location(preview)
    workspace.protected_roots = ()
    monkeypatch.setattr(module, "_assert_unredirected", lambda *args: (_ for _ in ()).throw(ValueError("synthetic redirected path")))
    with pytest.raises(ValueError, match="redirected"):
        workspace.preview_exact_location(identity, copy, expected_registry=token)
    assert workspace.registry.snapshot()[1] == token


def test_exact_copy_wrong_file_and_future_pack_are_held(workspace, tmp_path):
    identity, copy, token = exact_copy_fixture(workspace, tmp_path)
    copy.write_bytes(model_bytes()[:-4] + b"5678")
    with pytest.raises(ModelResourceError, match="not an exact copy"):
        workspace.preview_exact_location(identity, copy, expected_registry=token)
    with pytest.raises(ModelResourceError, match="Managed packs"):
        workspace.preview_exact_location("pack-" + identity, copy, expected_registry=token)
    assert workspace.registry.snapshot()[1] == token


def lineage_snapshot(count=3):
    """Registry-shaped synthetic records; no model or library IO."""
    identities = ["sha256:" + f"{number:064x}" for number in range(count)]
    return {"schema_version": 1, "resources": {identity: {
        "identity": {"resource_id": identity}, "locations": [], "declarations": [],
        "lineage": [], "user": {"display_name": f"Synthetic model {number:05d}"},
    } for number, identity in enumerate(identities)}}, identities


def test_lineage_preserves_order_authority_unknown_fields_and_unresolved_references():
    from core.model_workspace import ModelLineageIndex
    snapshot, (parent, child, other) = lineage_snapshot()
    missing = "sha256:" + "f" * 64
    record = snapshot["resources"][child]
    record["lineage"] = [{"operation": "merge", "authority": "user_attributed",
        "parent_ids": [other, parent, missing, parent], "tool": "Example tool", "tool_version": "2",
        "references": [{"kind": "image", "identity": parent}, {"kind": {"future": 1}, "identity": "bad"}]}]
    record["future"] = {"opaque": "x" * 40000}
    index = ModelLineageIndex(snapshot, "snapshot-token")
    parents, total = index.page(child, "parents")
    assert total == 4 and [row.identity for row in parents] == [other, parent, missing, parent]
    assert parents[2].target == "" and "Not registered" in parents[2].detail
    assert "does not prove execution" in parents[0].detail
    assert "repeated parent" in index.summary(child)
    assert index.page(parent, "children")[1] == 2
    references, _ = index.page(child, "references")
    assert not any(row.target for row in references)
    assert "No reference resolver" in references[0].detail
    assert "Unknown reference type" in references[1].detail
    assert "Invalid or unsupported exact identity" in references[1].detail
    record["future"]["opaque"] = "changed after projection"
    raw = json.loads(index.raw_details(child))
    assert raw["record"]["future"]["opaque"] == "x" * 40000
    assert raw["registry_snapshot"] == "snapshot-token"


def test_lineage_future_conflicting_claims_cycles_and_evidence_are_explicit():
    from core.model_workspace import ModelLineageIndex
    snapshot, (a, b, c, independent) = lineage_snapshot(4)
    snapshot["resources"][a]["lineage"] = [{"schema_version": 9, "operation": "future",
        "authority": "collectigen_verified", "execution_receipt": b, "parent_ids": [b], "output_id": c}]
    snapshot["resources"][b]["lineage"] = [{"operation": "training", "parent_ids": [a],
        "authority": "collectigen_verified", "execution_receipt": c}, {"parent_ids": "malformed"}]
    snapshot["resources"][c]["lineage"] = [{"parent_ids": [b]}]
    index = ModelLineageIndex(snapshot, "t")
    assert "unsupported schema 9" in index.summary(a)
    assert "output identity conflicts" in index.summary(a)
    assert "Unknown or incomplete execution authority" in index.page(a, "operations")[0][0].detail
    assert "receipt not revalidated" in index.page(b, "operations")[0][0].detail
    assert "Multiple lineage claims" in index.summary(b)
    assert "unreadable parent list" in index.summary(b)
    for identity in (a, b, c):
        assert "Cycle or dependency on a cycle" in index.summary(identity)
    assert "Cycle" not in index.summary(independent)


def test_lineage_20k_reverse_index_is_built_once_and_pages_without_rescanning(monkeypatch):
    from core.model_workspace import ModelLineageIndex
    snapshot, identities = lineage_snapshot(20000)
    for identity in identities[1:]:
        snapshot["resources"][identity]["lineage"] = [{"operation": "fine_tune", "parent_ids": [identities[0]]}]
    index = ModelLineageIndex(snapshot, "large")
    monkeypatch.setattr(ModelLineageIndex, "__init__", lambda *args, **kwargs: pytest.fail("Rebuilt projection"))
    class NoScan(dict):
        def items(self):
            pytest.fail("Rescanned registry")
        def values(self):
            pytest.fail("Rescanned registry")
        def __iter__(self):
            pytest.fail("Rescanned registry")
    index._records = NoScan(index._records)
    pages = [index.page(identities[0], "children", page)[0] for page in range(400)]
    assert all(len(page) <= 50 for page in pages)
    assert [row.target for page in pages for row in page] == identities[1:]
    assert index.page(identities[0], "children")[1] == 19999
    assert index.complete and index.edge_count == 19999


def test_lineage_limits_and_cancellation_leave_source_unchanged():
    from core.model_workspace import ModelLineageIndex
    snapshot, (a, b, c) = lineage_snapshot()
    snapshot["resources"][a]["lineage"] = [{"parent_ids": [b, c]}]
    original = json.dumps(snapshot)
    index = ModelLineageIndex(snapshot, "t", max_edges=1)
    assert not index.complete and "counts may be incomplete" in index.summary(a)
    assert len(json.loads(index.raw_details(a))["record"]["lineage"][0]["parent_ids"]) == 2
    with pytest.raises(InterruptedError):
        ModelLineageIndex(snapshot, "t", should_cancel=lambda: True)
    assert json.dumps(snapshot) == original


@pytest.mark.parametrize("overrides", [[], {"invalid": "unused"},
    {"lora:": "unused"}, {"lora: SDXL": "unused"}, {"lora:" + "a" * 161: "unused"}])
def test_destination_key_rejection_preserves_registry(workspace, tmp_path, overrides):
    _, token = workspace.registry.snapshot()
    with pytest.raises(ModelResourceError, match="mapping|supported role"):
        workspace.save_destinations(tmp_path / "models", overrides, expected_registry=token)
    assert workspace.registry.snapshot()[1] == token


def test_typed_destinations_preserve_role_and_exact_family(workspace, tmp_path):
    _, token = workspace.registry.snapshot()
    overrides = {"lora": str(tmp_path / "loras"), "checkpoint:SDXL": str(tmp_path / "sdxl")}
    workspace.save_destinations(tmp_path / "models", overrides, expected_registry=token)
    value, _ = workspace.registry.snapshot()
    assert value["workspace"]["destination_overrides"] == overrides


@pytest.fixture
def workspace(tmp_path):
    return ModelWorkspace(ModelResourceRegistry(tmp_path / "private" / "models.json"))


def test_folder_progress_discovers_before_hashing_and_keeps_file_scope(workspace, tmp_path, monkeypatch):
    import core.model_workspace as module
    root = tmp_path / "models"; root.mkdir()
    (root / "one.safetensors").write_bytes(model_bytes())
    (root / "two.safetensors").write_bytes(model_bytes())
    (root / "unsafe.ckpt").write_bytes(b"not loaded")
    events, bytes_seen = [], []
    original = module.inspect_model_resource
    def inspect(path, **kwargs):
        assert any(total == 3 for _, total, _ in events)
        assert not any("complete" in label for _, _, label in events)
        return original(path, **kwargs)
    monkeypatch.setattr(module, "inspect_model_resource", inspect)
    preview = workspace.preview_folder(root, workflow_progress=lambda *value: events.append(value),
        progress=lambda *value: bytes_seen.append(value))
    assert events[0][1] is None and "Discovering" in events[0][2]
    measured = [(done, total) for done, total, _ in events if total is not None]
    assert all(total == 3 for _, total in measured)
    assert [done for done, _ in measured] == sorted(done for done, _ in measured)
    assert measured[-1] == (3, 3)
    assert "2 inspected, 1 held; nothing registered" in events[-1][2]
    assert any("Held model file" in label for _, _, label in events)
    assert bytes_seen and all(total == len(model_bytes()) for _, total, _ in bytes_seen)
    assert len(preview.inspections) == 2 and len(preview.held) == 1
    assert not workspace.registry.path.exists()


@pytest.mark.parametrize("stage", ["discovery", "inspection"])
def test_folder_progress_cancellation_never_reports_complete(workspace, tmp_path, stage):
    root = tmp_path / "models"; root.mkdir()
    (root / "one.safetensors").write_bytes(model_bytes())
    events = []
    def cancelled():
        return bool(events) if stage == "discovery" else any("Inspecting" in label for _, _, label in events)
    with pytest.raises(InterruptedError):
        workspace.preview_folder(root, should_cancel=cancelled, workflow_progress=lambda *value: events.append(value))
    assert not any("complete" in label for _, _, label in events)
    assert not workspace.registry.path.exists()


def test_folder_discovery_limit_precedes_any_hash_and_empty_has_known_zero(workspace, tmp_path, monkeypatch):
    root = tmp_path / "models"; root.mkdir()
    events = []
    workspace.preview_folder(root, workflow_progress=lambda *value: events.append(value))
    assert events[0][1] is None and events[-1][:2] == (0, 0)
    (root / "one.safetensors").write_bytes(model_bytes())
    (root / "two.safetensors").write_bytes(model_bytes())
    monkeypatch.setattr("core.model_workspace.inspect_model_resource", lambda *args, **kwargs: pytest.fail("Hash before completed bounded discovery"))
    with pytest.raises(ModelResourceError, match="model limit"):
        workspace.preview_folder(root, max_files=1)


def test_selected_mixed_registration_is_atomic_and_preserves_unselected_files(workspace, tmp_path, monkeypatch):
    from core.model_workspace import IndexDeclaration
    root = tmp_path / "models"; root.mkdir()
    paths = [root / (name + ".safetensors") for name in ("anima", "sdxl", "unselected")]
    for index, path in enumerate(paths): path.write_bytes(model_bytes()[:-4] + bytes([index]) * 4)
    preview = workspace.preview_folder(root)
    declarations = (IndexDeclaration(paths[0], "checkpoint", "Anima"), IndexDeclaration(paths[1], "lora", "SDXL"))
    original = workspace.registry._save
    saves = []
    def save(value, token):
        saves.append(token); original(value, token)
    monkeypatch.setattr(workspace.registry, "_save", save)
    result = workspace.apply_index_selection(preview, declarations)
    snapshot, token = workspace.registry.snapshot()
    assert result.count == 2 and result.registry_token == token
    assert len(saves) == 1 and len(snapshot["resources"]) == 2
    assert {(claim["role"], claim["family"]) for record in snapshot["resources"].values() for claim in record["declarations"]} == {("checkpoint", "Anima"), ("lora", "SDXL")}
    assert all(path.exists() for path in paths)


@pytest.mark.parametrize("problem", ["unreviewed", "duplicate", "invalid_role", "changed", "cancelled"])
def test_selected_registration_prevalidates_entire_selection_before_save(workspace, tmp_path, monkeypatch, problem):
    from core.model_workspace import IndexDeclaration
    root = tmp_path / "models"; root.mkdir()
    paths = [root / "first.safetensors", root / "second.safetensors"]
    for path in paths: path.write_bytes(model_bytes())
    preview = workspace.preview_folder(root)
    declarations = [IndexDeclaration(path, "lora", "SDXL") for path in paths]
    if problem == "unreviewed": declarations[-1] = IndexDeclaration(root / "outside.safetensors", "lora", "SDXL")
    if problem == "duplicate": declarations[-1] = declarations[0]
    if problem == "invalid_role": declarations[-1] = IndexDeclaration(paths[-1], "not-a-role", "SDXL")
    if problem == "changed": paths[-1].write_bytes(model_bytes() + b"changed")
    monkeypatch.setattr(workspace.registry, "_save", lambda *_: pytest.fail("Partial write"))
    with pytest.raises((ModelResourceError, InterruptedError)):
        workspace.apply_index_selection(preview, declarations, should_cancel=lambda: problem == "cancelled",
            operation_started=lambda _: pytest.fail("Invalid selection cannot emit a reference"))
    assert not workspace.registry.path.exists()


def _registration_selection(workspace, tmp_path):
    from core.model_workspace import IndexDeclaration
    root = tmp_path / "selected-models"
    root.mkdir()
    path = root / "model.safetensors"
    path.write_bytes(model_bytes())
    return workspace.preview_folder(root), (IndexDeclaration(path, "checkpoint", "SDXL"),)


def test_registration_transition_exact_digest_detached_and_noop(workspace, tmp_path):
    from core.model_resource_registry import _bytes
    preview, declarations = _registration_selection(workspace, tmp_path)
    refs = []
    def started(reference):
        refs.append(deepcopy(reference))
        assert reference["owner"] == "model_registration" and reference["reference_kind"] == "registry_transition"
        assert reference["locator"] == str(workspace.registry.path)
        assert reference["evidence"]["before_registry"] == workspace.registry.snapshot()[1]
        assert reference["fingerprint"] == hashlib.sha256(_bytes(reference["evidence"])).hexdigest()
        assert set(reference["evidence"]) == {"kind", "before_registry", "expected_after_registry", "selection_fingerprint"}
        reference["evidence"]["expected_after_registry"] = "mutated"
    result = workspace.apply_index_selection(preview, declarations, operation_started=started)
    assert refs[0]["evidence"]["expected_after_registry"] == result.registry_token
    assert refs[0]["evidence"]["before_registry"] != result.registry_token
    repeated = workspace.apply_index_selection(workspace.preview_folder(preview.root), declarations, operation_started=started)
    assert repeated.registry_token == result.registry_token
    assert refs[1]["evidence"]["before_registry"] == refs[1]["evidence"]["expected_after_registry"]
    assert refs[1]["operation_id"] != refs[0]["operation_id"]
    assert refs[1]["evidence"]["selection_fingerprint"] == refs[0]["evidence"]["selection_fingerprint"]


@pytest.mark.parametrize("fault", ["exception", "cancel", "file_drift", "registry_drift"])
def test_registration_binding_failure_or_drift_prevents_save(workspace, tmp_path, monkeypatch, fault):
    preview, declarations = _registration_selection(workspace, tmp_path)
    cancel = []
    def started(reference):
        if fault == "exception":
            raise LookupError("could not bind")
        if fault == "cancel":
            cancel.append(True)
        if fault == "file_drift":
            declarations[0].path.write_bytes(model_bytes() + b"changed")
        if fault == "registry_drift":
            workspace.registry.path.write_text(json.dumps({"schema_version": 1, "resources": {}, "future": True}), encoding="utf-8")
    monkeypatch.setattr(workspace.registry, "_save", lambda *_: pytest.fail("Save after failed binding/freshness"))
    with pytest.raises((ModelResourceError, InterruptedError)):
        workspace.apply_index_selection(preview, declarations, operation_started=started, should_cancel=lambda: bool(cancel))
    assert workspace.registry.snapshot()[0]["resources"] == {}


def test_registration_receipt_identifies_save_when_reply_is_lost(workspace, tmp_path, monkeypatch):
    preview, declarations = _registration_selection(workspace, tmp_path)
    refs = []
    original = workspace.registry._save
    def lost_reply(value, token):
        original(value, token)
        raise OSError("synthetic crash after registration publication")
    monkeypatch.setattr(workspace.registry, "_save", lost_reply)
    with pytest.raises(OSError):
        workspace.apply_index_selection(preview, declarations, operation_started=refs.append)
    assert len(refs) == 1
    assert refs[0]["evidence"]["expected_after_registry"] == workspace.registry.snapshot()[1]
    assert refs[0]["evidence"]["before_registry"] != workspace.registry.snapshot()[1]


def test_index_preview_is_read_only_and_apply_reconciles_copies_with_unknown_fields(workspace, tmp_path):
    root = tmp_path / "models"; root.mkdir()
    (root / "one.safetensors").write_bytes(model_bytes())
    (root / "duplicate.safetensors").write_bytes(model_bytes())
    (root / "unsafe.ckpt").write_bytes(b"never deserialize")
    preview = workspace.preview_folder(root)
    assert not workspace.registry.path.exists()
    assert len(preview.inspections) == 2 and len(preview.held) == 1
    workspace.apply_index(preview, role="lora", family="SDXL")
    value, token = workspace.registry.snapshot()
    identity, record = next(iter(value["resources"].items()))
    assert len(value["resources"]) == 1 and len(record["locations"]) == 2
    record["future"] = {"keep": True}
    value["future_root"] = [1]
    workspace.registry._save(value, token)
    workspace.save_notes(identity, tags=["style", "style"], notes="User note", expected_registry=workspace.registry.snapshot()[1])
    workspace.apply_index(workspace.preview_folder(root), role="lora", family="SDXL")
    fresh, _ = workspace.registry.snapshot()
    assert fresh["future_root"] == [1]
    assert fresh["resources"][identity]["future"] == {"keep": True}
    assert fresh["resources"][identity]["user"] == {"tags": ["style"], "notes": "User note"}
    assert (root / "one.safetensors").read_bytes() == model_bytes()


def test_scan_cancel_stale_and_bounds_do_not_publish(workspace, tmp_path):
    root = tmp_path / "models"; root.mkdir()
    file = root / "one.safetensors"; file.write_bytes(model_bytes())
    with pytest.raises(InterruptedError): workspace.preview_folder(root, should_cancel=lambda: True)
    with pytest.raises(ModelResourceError): workspace.preview_folder(root, max_entries=0)
    preview = workspace.preview_folder(root)
    file.write_bytes(model_bytes() + b"changed")
    with pytest.raises(ModelResourceError): workspace.apply_index(preview, role="checkpoint", family="SDXL")
    assert not workspace.registry.path.exists()


def test_protected_folder_rejected_before_any_enumeration(tmp_path, monkeypatch):
    import core.model_workspace as module
    protected = tmp_path / "private-library"
    workspace = ModelWorkspace(ModelResourceRegistry(tmp_path / "models.json"), protected_roots=[protected])
    monkeypatch.setattr(module.os, "scandir", lambda _: pytest.fail("Protected folder enumerated"))
    for folder in (protected, protected / "nested", tmp_path, tmp_path / "safe" / ".." / "private-library"):
        with pytest.raises(ModelResourceError, match="separate"):
            workspace.preview_folder(folder)


def test_future_destinations_preserve_index_and_guard_stale_settings(workspace, tmp_path):
    default = tmp_path / "models"; default.mkdir()
    token = workspace.registry.snapshot()[1]
    workspace.save_destinations(default, {"lora:SDXL": str(default / "loras")}, expected_registry=token)
    snapshot, _ = workspace.registry.snapshot()
    assert workspace.destination(snapshot, role="lora", family="SDXL") == str(default / "loras")
    assert not (default / "loras").exists()
    with pytest.raises(ModelResourceError, match="changed"):
        workspace.save_destinations(default, {}, expected_registry=token)
    with pytest.raises(ModelResourceError, match="absolute"):
        workspace.save_destinations("", {}, expected_registry=workspace.registry.snapshot()[1])


def test_family_destinations_preserve_legacy_locations_unknown_fields_and_stale_guard(workspace, tmp_path):
    root = tmp_path / "models"
    workspace.save_destinations(root, {"lora:SDXL": str(tmp_path / "legacy")},
        family_destinations=family_destination_template(root),
        expected_registry=workspace.registry.snapshot()[1])
    snapshot, stale = workspace.registry.snapshot()
    assert workspace.destination(snapshot, role="lora", family="SDXL") == str(tmp_path / "legacy")
    assert workspace.destination_details(snapshot, role="vae", family="Flux.1") == (
        str(root / "Images" / "Flux.1" / "VAEs"), "configured family destination")
    assert not root.exists()
    snapshot["workspace"]["future_setting"] = "keep"
    workspace.registry._save(snapshot, stale)
    with pytest.raises(ModelResourceError, match="changed"):
        workspace.save_destinations(root, {}, family_destinations={}, expected_registry=stale)
    saved, token = workspace.registry.snapshot()
    workspace.save_destinations(root, {}, expected_registry=token)
    after, _ = workspace.registry.snapshot()
    assert after["workspace"]["future_setting"] == "keep"
    assert after["workspace"]["family_destinations"] == family_destination_template(root)


def test_overlapping_family_destinations_are_rejected_without_registry_write(workspace, tmp_path):
    token = workspace.registry.snapshot()[1]
    with pytest.raises(ModelResourceError, match="separate"):
        workspace.save_destinations(tmp_path / "models", {}, expected_registry=token,
            family_destinations={"Images:SDXL": str(tmp_path / "one"),
                                 "Images:Anima": str(tmp_path / "one" / "nested")})
    assert workspace.registry.snapshot()[1] == token


def test_family_alias_roots_cannot_silently_compete(workspace, tmp_path):
    token = workspace.registry.snapshot()[1]
    with pytest.raises(ModelResourceError, match="alias labels"):
        workspace.save_destinations(tmp_path / "models", {}, expected_registry=token,
            family_destinations={"Images:Flux.1": str(tmp_path / "flux-one"),
                                 "Images:flux1": str(tmp_path / "another-flux-one")})
    assert workspace.registry.snapshot()[1] == token


@pytest.mark.parametrize("hostname", ["cas-server.xethub-eu.hf.co", "transfer.xethub-eu.hf.co", "us.aws.cdn.hf.co", "us.gcp.cdn.hf.co"])
def test_documented_hf_redirects_are_bounded_and_do_not_allow_suffix_spoofing(hostname):
    from urllib.request import Request
    from core.model_workspace import _DownloadRedirect
    request = Request("https://huggingface.co/example/model")
    assert _DownloadRedirect("hugging_face").redirect_request(request, None, 302, "", {}, f"https://{hostname}/blob").full_url.endswith("/blob")
    with pytest.raises(ModelResourceError):
        _DownloadRedirect("hugging_face").redirect_request(request, None, 302, "", {}, f"https://{hostname}.evil.test/blob")


def test_acquisition_provider_and_version_must_match_exact_download_url(tmp_path):
    with pytest.raises(ModelResourceError, match="Civitai"):
        plan(tmp_path, provider="civitai", version="22")
    with pytest.raises(ModelResourceError, match="reviewed version"):
        plan(tmp_path, provider="civitai", version="22", url="https://civitai.com/api/download/models/99")
    with pytest.raises(ModelResourceError, match="commit revision"):
        plan(tmp_path, version="main")


@pytest.mark.skipif(__import__("os").name != "nt", reason="Windows directory sharing contract")
def test_windows_parent_is_pinned_during_staging(tmp_path):
    preview = plan(tmp_path)
    def stream(*_):
        with pytest.raises(OSError): tmp_path.rename(tmp_path.with_name(tmp_path.name + "-swapped"))
        yield model_bytes()
    acquire_model(preview, confirmed=True, stream=stream)
    assert preview.destination.read_bytes() == model_bytes()


def plan(tmp_path, **overrides):
    values = dict(provider="hugging_face", version="a" * 40,
                  url="https://huggingface.co/example/model/resolve/" + "a" * 40 + "/model.safetensors",
                  sha256=hashlib.sha256(model_bytes()).hexdigest(), size=len(model_bytes()),
                  destination=tmp_path / "model.safetensors", terms="Synthetic fixture license")
    values.update(overrides)
    return preview_acquisition(**values)


def test_acquisition_callback_has_immutable_receipt_before_stream(tmp_path):
    refs = []
    preview = plan(tmp_path)
    def started(reference):
        refs.append(deepcopy(reference))
        raw = Path(reference["locator"]).read_bytes()
        assert reference["fingerprint"] == hashlib.sha256(raw).hexdigest()
        assert reference["owner"] == "model_acquisition" and reference["reference_kind"] == "immutable_receipt"
        assert json.loads(raw)["operation_id"] == reference["operation_id"]
        assert not (Path(reference["locator"]).parent / preview.destination.name).exists()
        assert not preview.destination.exists()
        reference["evidence"]["kind"] = "mutated"
    def stream(*_):
        assert len(refs) == 1
        yield model_bytes()
    result = acquire_model(preview, confirmed=True, operation_started=started, stream=stream)
    assert result.path == preview.destination
    assert hashlib.sha256(Path(refs[0]["locator"]).read_bytes()).hexdigest() == refs[0]["fingerprint"]
    assert json.loads(Path(refs[0]["locator"]).with_name("receipt.json").read_bytes())["status"] == "complete"


@pytest.mark.parametrize("fault", ["failure", "cancel"])
def test_acquisition_failed_binding_never_opens_stream_or_stage(tmp_path, fault):
    preview = plan(tmp_path)
    refs, cancel = [], []
    def started(reference):
        refs.append(reference)
        if fault == "failure":
            raise LookupError("cannot bind")
        cancel.append(True)
    with pytest.raises((ModelResourceError, InterruptedError)):
        acquire_model(preview, confirmed=True, operation_started=started, should_cancel=lambda: bool(cancel),
            stream=lambda *_: pytest.fail("Stream opened after binding failed"))
    assert len(refs) == 1 and not preview.destination.exists()
    attempt = Path(refs[0]["locator"]).parent
    assert not (attempt / preview.destination.name).exists()
    assert json.loads((attempt / "receipt.json").read_bytes())["status"] == "held_for_review"


@pytest.mark.parametrize("legacy", [False, True])
def test_acquisition_recovery_binding_uses_original_identity_or_refuses_legacy(tmp_path, monkeypatch, legacy):
    import core.model_workspace as module
    preview = plan(tmp_path)
    refs = []
    original = module.os.link
    monkeypatch.setattr(module.os, "link", lambda *_: (_ for _ in ()).throw(OSError("synthetic crash")))
    with pytest.raises(OSError):
        acquire_model(preview, confirmed=True, stream=lambda *_: [model_bytes()], operation_started=refs.append)
    monkeypatch.setattr(module.os, "link", original)
    attempt = Path(refs[0]["locator"]).parent
    if legacy:
        Path(refs[0]["locator"]).unlink()
    recovery = module.preview_acquisition_recovery(attempt)
    emitted = []
    def failed(reference):
        emitted.append(reference)
        raise RuntimeError("could not persist import binding")
    with pytest.raises(ModelResourceError, match="legacy" if legacy else "binding"):
        module.recover_acquisition(recovery, confirmed=True, operation_started=failed)
    assert not preview.destination.exists() and emitted == ([] if legacy else refs)
    if legacy:
        module.recover_acquisition(recovery, confirmed=True)
    else:
        recovered_refs = []
        module.recover_acquisition(recovery, confirmed=True, operation_started=recovered_refs.append)
        assert recovered_refs == refs
    assert preview.destination.read_bytes() == model_bytes()


def test_acquisition_is_explicit_exact_staged_and_not_registered(tmp_path):
    preview = plan(tmp_path)
    assert not preview.destination.exists()
    with pytest.raises(ModelResourceError, match="Confirm"):
        acquire_model(preview, stream=lambda *_: pytest.fail("Unauthorized network"))
    inspection = acquire_model(preview, confirmed=True, stream=lambda *_: [model_bytes()])
    assert inspection.path == preview.destination
    assert inspection.resource_id == "sha256:" + preview.sha256
    receipts = list(tmp_path.glob(".collectigen-acquisition-*/receipt.json"))
    assert json.loads(receipts[0].read_text())["status"] == "complete"
    with pytest.raises(ModelResourceError, match="never replaced"):
        acquire_model(preview, confirmed=True, stream=lambda *_: pytest.fail("Unexpected retry network"))
    assert preview.destination.read_bytes() == model_bytes()


def test_acquisition_creates_only_confirmed_family_subfolders(tmp_path):
    destination = tmp_path / "Images" / "SDXL" / "Main Models" / "model.safetensors"
    preview = plan(tmp_path, destination=destination)
    assert preview.creation_root == tmp_path
    assert not destination.parent.exists()
    with pytest.raises(ModelResourceError, match="Confirm"):
        acquire_model(preview, stream=lambda *_: pytest.fail("Unauthorized network"))
    assert not destination.parent.exists()
    inspection = acquire_model(preview, confirmed=True, stream=lambda *_: [model_bytes()])
    assert inspection.path == destination
    assert destination.read_bytes() == model_bytes()


@pytest.mark.parametrize("payload", [b"truncated", model_bytes() + b"overflow", b"X" * len(model_bytes())])
def test_failed_acquisition_retains_attempt_without_publishing(tmp_path, payload):
    preview = plan(tmp_path)
    with pytest.raises(ModelResourceError):
        acquire_model(preview, confirmed=True, stream=lambda *_: [payload])
    assert not preview.destination.exists()
    receipt = next(tmp_path.glob(".collectigen-acquisition-*/receipt.json"))
    assert json.loads(receipt.read_text())["status"] == "held_for_review"


def test_cancelled_attempt_can_retry_without_appending_partial_bytes(tmp_path):
    preview = plan(tmp_path); cancelled = [False]
    def stream(*_):
        yield model_bytes()[:10]
        cancelled[0] = True
        yield model_bytes()[10:]
    with pytest.raises(InterruptedError):
        acquire_model(preview, confirmed=True, stream=stream, should_cancel=lambda: cancelled[0])
    assert not preview.destination.exists()
    acquire_model(preview, confirmed=True, stream=lambda *_: [model_bytes()])
    assert preview.destination.read_bytes() == model_bytes()
    assert len(list(tmp_path.glob(".collectigen-acquisition-*/receipt.json"))) == 2


def test_collision_at_publish_never_clobbers_new_file(tmp_path):
    preview = plan(tmp_path)
    def stream(*_):
        preview.destination.write_bytes(b"someone else's model")
        yield model_bytes()
    with pytest.raises(FileExistsError): acquire_model(preview, confirmed=True, stream=stream)
    assert preview.destination.read_bytes() == b"someone else's model"


@pytest.mark.parametrize("url", ["http://huggingface.co/model", "https://huggingface.co.evil.test/model", "https://user:secret" + "@" + "huggingface.co/model", "https://127.0.0.1/model", "file:///C:/model"])
def test_download_url_rejects_untrusted_transports(url):
    with pytest.raises(ModelResourceError): validate_download_url(url)


def test_short_hash_low_space_and_query_secret_are_held(tmp_path, monkeypatch):
    import core.model_workspace as module
    with pytest.raises(ModelResourceError): plan(tmp_path, sha256="a" * 10)
    with pytest.raises(ModelResourceError): plan(tmp_path, url="https://civitai.com/api/download/models/1?token=secret")
    monkeypatch.setattr(module.shutil, "disk_usage", lambda _: type("Space", (), {"free": 1})())
    with pytest.raises(ModelResourceError, match="storage"): plan(tmp_path)


def test_interrupted_publication_can_recover_exact_staged_bytes(tmp_path, monkeypatch):
    from core.model_workspace import preview_acquisition_recovery, recover_acquisition
    import core.model_workspace as module
    preview = plan(tmp_path)
    original = module.os.link
    monkeypatch.setattr(module.os, "link", lambda *_: (_ for _ in ()).throw(OSError("synthetic power loss")))
    with pytest.raises(OSError): acquire_model(preview, confirmed=True, stream=lambda *_: [model_bytes()])
    attempt = next(tmp_path.glob(".collectigen-acquisition-*"))
    recovery = preview_acquisition_recovery(attempt)
    assert not preview.destination.exists()
    monkeypatch.setattr(module.os, "link", original)
    with pytest.raises(ModelResourceError, match="Confirm"): recover_acquisition(recovery)
    recover_acquisition(recovery, confirmed=True)
    assert preview.destination.read_bytes() == model_bytes()
    verified = preview_acquisition_recovery(attempt)
    assert verified.destination_present
    recover_acquisition(verified, confirmed=True)
    assert len(list(attempt.glob("recovery-*.json"))) == 2


@pytest.mark.parametrize("recover", [False, True])
@pytest.mark.parametrize("mutation", ["write", "replace", "rename_attempt"])
def test_windows_publication_pins_verified_bytes_and_names(tmp_path, monkeypatch, recover, mutation):
    import core.model_workspace as module
    if module.os.name != "nt": pytest.skip("Qualified Windows sharing boundary")
    preview = plan(tmp_path)
    original = module.os.link
    if recover:
        monkeypatch.setattr(module.os, "link", lambda *_: (_ for _ in ()).throw(OSError("synthetic interruption")))
        with pytest.raises(OSError): acquire_model(preview, confirmed=True, stream=lambda *_: [model_bytes()])
        recovery = module.preview_acquisition_recovery(next(tmp_path.glob(".collectigen-acquisition-*")))
    def racing_link(source, destination):
        source = Path(source)
        if mutation == "write": source.write_bytes(b"changed bytes")
        elif mutation == "replace": source.rename(source.with_suffix(".replaced"))
        else: source.parent.rename(source.parent.with_name("renamed-attempt"))
        original(source, destination)
    monkeypatch.setattr(module.os, "link", racing_link)
    with pytest.raises(OSError):
        if recover: module.recover_acquisition(recovery, confirmed=True)
        else: acquire_model(preview, confirmed=True, stream=lambda *_: [model_bytes()])
    assert not preview.destination.exists()
    assert next(tmp_path.glob(".collectigen-acquisition-*/model.safetensors")).read_bytes() == model_bytes()


@pytest.mark.parametrize("provider,url", [("hugging_face", "https://b2.civitai.com/file"), ("civitai", "https://cdn-lfs.huggingface.co/file")])
def test_download_redirect_stays_with_reviewed_provider(provider, url):
    from urllib.request import Request
    from core.model_workspace import _DownloadRedirect
    with pytest.raises(ModelResourceError, match="reviewed provider"):
        _DownloadRedirect(provider).redirect_request(Request("https://civitai.com/start"), None, 302, "Found", {}, url)


def test_attributed_derivation_verifies_parents_preserves_order_and_refuses_cycles(workspace, tmp_path):
    root = tmp_path / "models"; root.mkdir()
    for index, name in enumerate(("base", "merge", "quantized")):
        (root / (name + ".safetensors")).write_bytes(model_bytes()[:-4] + bytes([index]) * 4)
    workspace.apply_index(workspace.preview_folder(root), role="checkpoint", family="SDXL")
    snapshot, token = workspace.registry.snapshot()
    ids = list(snapshot["resources"])
    workspace.record_derivation(ids[1], parent_ids=[ids[0]], operation="merge", tool="Synthetic", tool_version="1",
        settings={"weight": .5}, references=[], expected_registry=token)
    before_parent = workspace.registry.snapshot()[0]["resources"][ids[0]]
    workspace.record_derivation(ids[2], parent_ids=[ids[1], ids[0]], operation="quantization", tool="Synthetic", tool_version="2",
        settings={"dtype": "int8"}, references=[{"kind": "dataset", "identity": "sha256:" + "a" * 64}], expected_registry=workspace.registry.snapshot()[1])
    snapshot, token = workspace.registry.snapshot()
    claim = snapshot["resources"][ids[2]]["lineage"][0]
    assert claim["parent_ids"] == [ids[1], ids[0]]
    assert claim["execution_receipt"] == "unavailable"
    assert snapshot["resources"][ids[0]] == before_parent
    with pytest.raises(ModelResourceError, match="cycle"):
        workspace.record_derivation(ids[0], parent_ids=[ids[2]], operation="conversion", tool="Synthetic", tool_version="2",
            settings={}, references=[], expected_registry=token)


def test_provider_attachment_requires_one_full_hash_match_and_preserves_user_notes(workspace, tmp_path):
    from copy import deepcopy
    root = tmp_path / "models"; root.mkdir()
    (root / "one.safetensors").write_bytes(model_bytes())
    workspace.apply_index(workspace.preview_folder(root), role="checkpoint", family="SDXL")
    identity = next(iter(workspace.registry.snapshot()[0]["resources"]))
    workspace.save_notes(identity, tags=["favorite"], notes="User authority", expected_registry=workspace.registry.snapshot()[1])
    item = {"version_id": 22, "files": [{"sha256": identity[7:], "hash_scope": "full_file"}], "license": "Synthetic"}
    evidence = {"provider": "civitai", "state": "available", "currentness": "stale",
        "source": {"retrieved_at": "2026-09-14T00:00:00Z"}, "items": [item]}
    token = workspace.registry.snapshot()[1]
    for bad in (dict(evidence, items=[item, item]), dict(evidence, currentness="changed"), dict(evidence, items=[])):
        with pytest.raises(ModelResourceError): workspace.attach_provider_evidence(identity, bad, expected_registry=token)
    wrong_scope = deepcopy(evidence); wrong_scope["items"][0]["files"][0]["hash_scope"] = "tensor_payload"
    with pytest.raises(ModelResourceError): workspace.attach_provider_evidence(identity, wrong_scope, expected_registry=token)
    workspace.attach_provider_evidence(identity, evidence, expected_registry=token)
    record = workspace.registry.snapshot()[0]["resources"][identity]
    assert record["user"] == {"tags": ["favorite"], "notes": "User authority"}
    assert record["provider_evidence"][0]["currentness"] == "stale"
    assert record["provider_evidence"][0]["compatibility"] == "unverified"
