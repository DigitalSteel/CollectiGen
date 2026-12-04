from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import hashlib
import os
from pathlib import Path

import pytest

import core.model_relocation as relocation
from core.model_relocation import ModelRelocationService, RelocationSelection
from core.model_resource_registry import ModelResourceRegistry, ModelResourceError, inspect_model_resource
from core.model_workspace import ModelWorkspace

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows relocation publication")


def model_bytes(payload=b"1234"):
    header = json.dumps({"w": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}).encode()
    return len(header).to_bytes(8, "little") + header + payload


@pytest.fixture
def fixture(tmp_path):
    registry = ModelResourceRegistry(tmp_path / "registry" / "models.json")
    source = tmp_path / "source" / "example.safetensors"
    source.parent.mkdir()
    source.write_bytes(model_bytes())
    identity = registry.register(inspect_model_resource(source), role="lora", family="SDXL", expected_registry=registry.snapshot()[1])
    workspace = ModelWorkspace(registry)
    workspace.save_destinations(str(tmp_path / "destination"), {}, expected_registry=registry.snapshot()[1])
    service = ModelRelocationService(registry)
    selection = RelocationSelection(identity, source, "lora", "SDXL")
    return service, selection, tmp_path / "destination" / source.name


def preview(service, *selections):
    return service.preview(selections, expected_registry=service.registry.snapshot()[1])


def apply(service, plan, **kwargs):
    return service.apply(plan, [r.row_id for r in plan.rows if r.status == "ready"], confirmed=True, **kwargs)


def interrupt_at(service, monkeypatch, phase):
    original = service._save_phase
    fired = []
    def fail(value, token, operation, current, **fields):
        result = original(value, token, operation, current, **fields)
        if current == phase and not fired:
            fired.append(True)
            raise OSError("synthetic interruption after " + phase)
        return result
    monkeypatch.setattr(service, "_save_phase", fail)
    return original


def test_operation_binding_precedes_staging_and_is_detached(fixture):
    service, selection, destination = fixture
    refs = []
    def started(reference):
        refs.append(deepcopy(reference))
        raw = Path(reference["locator"]).read_bytes()
        baseline = json.loads(raw)
        assert reference["fingerprint"] == hashlib.sha256(raw).hexdigest()
        assert reference["owner"] == "model_relocation"
        assert reference["reference_kind"] == "immutable_receipt"
        assert service.registry.snapshot()[0]["model_relocations"][reference["operation_id"]]["phase"] == "prepared"
        assert selection.source.exists() and not destination.exists()
        assert not Path(baseline["stage"]).parent.exists()
        reference["operation_id"] = "mutated"
        reference["evidence"]["kind"] = "mutated"
    result, = apply(service, preview(service, selection), operation_started=started)
    assert result.status == "complete" and refs[0]["operation_id"] == result.operation_id
    service.recover(service.preview_recovery(result.operation_id), confirmed=True,
        operation_started=lambda _: pytest.fail("Settled recovery must not emit"))


@pytest.mark.parametrize("mode", ["failure", "cancel"])
def test_failed_or_cancelled_binding_retains_exact_prepared_relocation(fixture, mode):
    service, selection, destination = fixture
    refs, cancelled = [], []
    def started(reference):
        refs.append(reference)
        if mode == "failure":
            raise LookupError("synthetic binding failure")
        cancelled.append(True)
    result, = apply(service, preview(service, selection), operation_started=started,
        should_cancel=lambda: bool(cancelled))
    assert result.status == "recovery_required" and result.operation_id == refs[0]["operation_id"]
    assert selection.source.exists() and not destination.exists()
    raw = Path(refs[0]["locator"]).read_bytes()
    assert not Path(json.loads(raw)["stage"]).parent.exists()
    recovered_refs = []
    recovered = service.recover(service.preview_recovery(result.operation_id), confirmed=True,
        operation_started=recovered_refs.append)
    assert recovered.status == "abandoned" and recovered_refs == refs
    assert selection.source.exists() and not destination.exists()


def test_recovery_binding_failure_prevents_relocation_publication(fixture, monkeypatch):
    service, selection, destination = fixture
    original = interrupt_at(service, monkeypatch, "verified_staged")
    initial_refs = []
    result, = apply(service, preview(service, selection), operation_started=initial_refs.append)
    monkeypatch.setattr(service, "_save_phase", original)
    refs = []
    def fail(reference):
        refs.append(reference)
        raise RuntimeError("cannot bind")
    held = service.recover(service.preview_recovery(result.operation_id), confirmed=True, operation_started=fail)
    assert held.status == "recovery_required" and refs == initial_refs
    assert selection.source.exists() and not destination.exists()
    final = service.recover(service.preview_recovery(result.operation_id), confirmed=True,
        operation_started=lambda reference: refs.append(reference))
    assert final.status == "complete" and refs[-1] == initial_refs[0]


def test_prestart_cancel_emits_no_relocation_reference(fixture):
    service, selection, _ = fixture
    result, = apply(service, preview(service, selection), should_cancel=lambda: True,
        operation_started=lambda _: pytest.fail("Cancelled before identity"))
    assert result.status == "cancelled" and not result.operation_id


def test_preview_read_only_then_move_preserves_identity_and_unknown_fields(fixture):
    service, selection, destination = fixture
    registry = service.registry
    with registry._writer():
        value, token = registry.snapshot()
        value["resources"][selection.resource_id]["future"] = {"retain": True}
        value["resources"][selection.resource_id]["locations"][0]["custom"] = "keep"
        registry._save(value, token)
    before, token = registry.snapshot()
    plan = preview(service, selection)
    assert plan.rows[0].status == "ready"
    assert registry.snapshot() == (before, token)
    assert not destination.exists()
    result, = apply(service, plan)
    assert result.status == "complete", result.message
    assert not selection.source.exists()
    assert destination.read_bytes() == model_bytes()
    assert destination.stat().st_nlink == 1
    after = registry.snapshot()[0]["resources"][selection.resource_id]
    assert after["identity"] == before["resources"][selection.resource_id]["identity"]
    assert after["future"] == {"retain": True}
    assert len(after["locations"]) == 1
    assert Path(after["locations"][0]["path"]) == destination
    assert after["locations"][0]["custom"] == "keep"
    assert registry.resolve(selection.resource_id).status == "identity_verified"
    recovery = service.preview_recovery(result.operation_id)
    assert service.recover(recovery, confirmed=True).status == "complete"


def test_duplicate_locations_retained(fixture, tmp_path):
    service, selection, destination = fixture
    other = tmp_path / "other.safetensors"
    other.write_bytes(model_bytes())
    service.registry.attach_verified_location(selection.resource_id, inspect_model_resource(other), expected_registry=service.registry.snapshot()[1])
    result, = apply(service, preview(service, selection))
    assert result.status == "complete", result.message
    paths = {Path(row["path"]) for row in service.registry.snapshot()[0]["resources"][selection.resource_id]["locations"]}
    assert paths == {other, destination}
    assert other.read_bytes() == model_bytes()


@pytest.mark.parametrize("phase", ["prepared", "verified_staged", "admitted", "retiring_source", "source_retired", "complete"])
def test_every_durable_phase_recovers(fixture, monkeypatch, phase):
    service, selection, destination = fixture
    original = interrupt_at(service, monkeypatch, phase)
    result, = apply(service, preview(service, selection))
    assert result.status == "recovery_required"
    monkeypatch.setattr(service, "_save_phase", original)
    fresh = ModelRelocationService(service.registry)
    recovery = fresh.preview_recovery(result.operation_id)
    outcome = fresh.recover(recovery, confirmed=True)
    expected = "abandoned" if phase == "prepared" else "complete"
    assert outcome.status == expected, outcome.message
    assert selection.source.exists() == (phase == "prepared")
    assert destination.exists() == (phase != "prepared")
    assert service.registry.resolve(selection.resource_id).status == "identity_verified"


def test_publish_crash_before_destination_admission(fixture, monkeypatch):
    service, selection, destination = fixture
    original = service._admit
    monkeypatch.setattr(service, "_admit", lambda *a: (_ for _ in ()).throw(OSError("after publication")))
    result, = apply(service, preview(service, selection))
    assert result.status == "recovery_required" and destination.exists() and selection.source.exists()
    monkeypatch.setattr(service, "_admit", original)
    outcome = service.recover(service.preview_recovery(result.operation_id), confirmed=True)
    assert outcome.status == "complete", outcome.message


def test_source_retirement_failure_keeps_registered_copies(fixture, monkeypatch):
    from core.model_file_retirement import PinnedModelRetirement
    service, selection, destination = fixture
    original = PinnedModelRetirement.retire
    monkeypatch.setattr(PinnedModelRetirement, "retire", lambda self: (_ for _ in ()).throw(OSError("busy source")))
    result, = apply(service, preview(service, selection))
    assert result.status == "recovery_required" and destination.exists() and selection.source.exists()
    locations = service.registry.snapshot()[0]["resources"][selection.resource_id]["locations"]
    assert len(locations) == 2
    monkeypatch.setattr(PinnedModelRetirement, "retire", original)
    assert service.recover(service.preview_recovery(result.operation_id), confirmed=True).status == "complete"


def test_forged_and_changed_previews_or_selection_are_rejected(fixture):
    service, selection, destination = fixture
    plan = preview(service, selection)
    forged = replace(plan, rows=(replace(plan.rows[0], destination=destination.with_name("foreign.safetensors")),))
    with pytest.raises(ModelResourceError, match="unchanged preview"):
        apply(service, forged)
    with pytest.raises(ModelResourceError, match="ready rows"):
        service.apply(plan, ["invented"], confirmed=True)
    with pytest.raises(ModelResourceError, match="Confirm"):
        service.apply(plan, [plan.rows[0].row_id])
    other = ModelRelocationService(service.registry)
    with pytest.raises(ModelResourceError, match="unchanged preview"):
        apply(other, plan)
    assert selection.source.exists() and not destination.exists()


@pytest.mark.parametrize("change", ["source", "layout", "collision", "ancestor"])
def test_stale_review_never_moves_source(fixture, tmp_path, change):
    service, selection, destination = fixture
    plan = preview(service, selection)
    if change == "source":
        selection.source.write_bytes(model_bytes(b"5678"))
    elif change == "layout":
        ModelWorkspace(service.registry).save_destinations(str(tmp_path / "changed"), {}, expected_registry=service.registry.snapshot()[1])
    elif change == "collision":
        destination.parent.mkdir()
        destination.write_bytes(model_bytes())
    else:
        # The nearest existing ancestor was tmp_path. Creating the future
        # parent changes the exact preview ancestor and must force review.
        destination.parent.mkdir()
    if change == "layout":
        with pytest.raises(ModelResourceError, match="layout changed"):
            apply(service, plan)
    else:
        result, = apply(service, plan)
        assert result.status == "held"
    assert selection.source.exists()


@pytest.mark.parametrize("kind", ["protected", "managed", "hardlink", "bundle", "shard", "package", "busy", "wrong_identity", "declaration", "pack"])
def test_unsupported_placements_hold(fixture, tmp_path, kind):
    service, selection, destination = fixture
    from contextlib import ExitStack
    with ExitStack() as stack:
        if kind == "protected":
            service.protected_roots = (selection.source.parent,)
        elif kind == "managed":
            service.managed_roots = (selection.source.parent,)
        elif kind == "hardlink":
            os.link(selection.source, tmp_path / "linked.safetensors")
        elif kind == "bundle":
            (selection.source.parent / "model.safetensors.index.json").write_text("{}")
        elif kind == "shard":
            renamed = selection.source.with_name("model-00001-of-00002.safetensors")
            renamed.write_bytes(model_bytes())
            service.registry.attach_verified_location(selection.resource_id, inspect_model_resource(renamed), expected_registry=service.registry.snapshot()[1])
            selection = replace(selection, source=renamed)
        elif kind == "package":
            (selection.source.parent / "collectigen-training-manifest.json").write_text("{}")
        elif kind == "busy":
            stack.enter_context(selection.source.open("rb"))
        elif kind == "wrong_identity":
            selection.source.write_bytes(model_bytes(b"5678"))
        elif kind == "declaration":
            selection = replace(selection, role="checkpoint")
        elif kind == "pack":
            selection = replace(selection, resource_id="pack-" + selection.resource_id)
        plan = preview(service, selection)
        assert plan.rows[0].status == "held", kind
        assert plan.rows[0].reason
    assert selection.source.exists()


def test_video_requires_explicit_destination_not_legacy_image_override(fixture, tmp_path):
    service, selection, destination = fixture
    workspace = ModelWorkspace(service.registry)
    workspace.save_destinations(str(tmp_path / "fallback"), {"lora": str(tmp_path / "images")}, expected_registry=service.registry.snapshot()[1],
        family_destinations={"Images:SDXL": str(tmp_path / "SDXL"), "Video:SDXL": str(tmp_path / "Video")})
    image = preview(service, selection).rows[0]
    video = preview(service, replace(selection, media_type="Video")).rows[0]
    assert image.destination == tmp_path / "SDXL" / "LoRAs" / selection.source.name
    assert video.destination == tmp_path / "Video" / "LoRAs" / selection.source.name


def test_source_companions_are_explicitly_retained(fixture):
    service, selection, destination = fixture
    sidecar = selection.source.with_suffix(".txt")
    sidecar.write_text("retained sidecar")
    plan = preview(service, selection)
    assert "sidecars stay in place" in plan.rows[0].companions_notice
    assert apply(service, plan)[0].status == "complete"
    assert sidecar.read_text() == "retained sidecar"


def test_cancel_before_start_and_during_staging(fixture):
    service, selection, destination = fixture
    result, = apply(service, preview(service, selection), should_cancel=lambda: True)
    assert result.status == "cancelled" and not result.operation_id
    assert selection.source.exists()
    cancelled = []
    def progress(*args):
        if "staging" in args[-1]:
            cancelled.append(True)
    result, = apply(service, preview(service, selection), progress=progress, should_cancel=lambda: bool(cancelled))
    assert result.status == "recovery_required"
    assert selection.source.exists() and not destination.exists()
    assert service.recover(service.preview_recovery(result.operation_id), confirmed=True).status == "abandoned"


def test_recovery_rejects_same_byte_foreign_destination(fixture, monkeypatch):
    service, selection, destination = fixture
    original = interrupt_at(service, monkeypatch, "admitted")
    result, = apply(service, preview(service, selection))
    monkeypatch.setattr(service, "_save_phase", original)
    destination.rename(destination.with_suffix(".original"))
    destination.write_bytes(model_bytes())
    with pytest.raises(ModelResourceError, match="replaced"):
        service.preview_recovery(result.operation_id)
    assert selection.source.exists() and destination.read_bytes() == model_bytes()


def test_recovery_preserves_unrelated_registry_changes(fixture, monkeypatch):
    service, selection, destination = fixture
    original = interrupt_at(service, monkeypatch, "verified_staged")
    result, = apply(service, preview(service, selection))
    monkeypatch.setattr(service, "_save_phase", original)
    ModelWorkspace(service.registry).save_notes(selection.resource_id, tags=["keep"], notes="later user note", expected_registry=service.registry.snapshot()[1])
    outcome = service.recover(service.preview_recovery(result.operation_id), confirmed=True)
    assert outcome.status == "complete", outcome.message
    assert service.registry.snapshot()[0]["resources"][selection.resource_id]["user"]["notes"] == "later user note"


def test_recovery_rejects_tampered_receipt_and_forged_operation(fixture, monkeypatch):
    service, selection, destination = fixture
    original = interrupt_at(service, monkeypatch, "verified_staged")
    result, = apply(service, preview(service, selection))
    monkeypatch.setattr(service, "_save_phase", original)
    with pytest.raises(ModelResourceError, match="not recorded"):
        service.preview_recovery("0" * 32)
    receipt = service._directory(result.operation_id) / "baseline.json"
    baseline = json.loads(receipt.read_text())
    baseline["destination"] = str(destination.with_name("forged.safetensors"))
    receipt.write_text(json.dumps(baseline))
    with pytest.raises(ModelResourceError, match="missing or changed"):
        service.preview_recovery(result.operation_id)
    assert selection.source.exists()


def test_batch_partial_outcome_stops_after_recovery(fixture, tmp_path, monkeypatch):
    service, selection, destination = fixture
    second = tmp_path / "source" / "second.safetensors"
    second.write_bytes(model_bytes(b"5678"))
    identity = service.registry.register(inspect_model_resource(second), role="lora", family="SDXL", expected_registry=service.registry.snapshot()[1])
    second_selection = replace(selection, resource_id=identity, source=second)
    interrupt_at(service, monkeypatch, "admitted")
    outcomes = apply(service, preview(service, selection, second_selection))
    assert [row.status for row in outcomes] == ["recovery_required", "held"]
    assert second.exists()


def test_destination_collision_between_selections_rejected(fixture, tmp_path):
    service, selection, destination = fixture
    other = tmp_path / "another" / selection.source.name
    other.parent.mkdir()
    other.write_bytes(model_bytes())
    service.registry.attach_verified_location(selection.resource_id, inspect_model_resource(other), expected_registry=service.registry.snapshot()[1])
    with pytest.raises(ModelResourceError, match="collide"):
        preview(service, selection, replace(selection, source=other))


def test_two_selected_members_share_new_destination_folder(fixture, tmp_path):
    service, selection, destination = fixture
    second = selection.source.with_name("second.safetensors")
    second.write_bytes(model_bytes(b"5678"))
    identity = service.registry.register(inspect_model_resource(second), role="lora", family="SDXL", expected_registry=service.registry.snapshot()[1])
    outcomes = apply(service, preview(service, selection, replace(selection, resource_id=identity, source=second)))
    assert [result.status for result in outcomes] == ["complete", "complete"], outcomes
    assert destination.exists() and destination.with_name(second.name).exists()
    assert not selection.source.exists() and not second.exists()


def test_registry_pending_reconciliation_precedes_relocation_recovery(fixture, monkeypatch):
    from core.model_resource_registry import ResourceRecoveryRequired
    service, selection, destination = fixture
    original = service.registry._finish_recovery
    fired = []
    def fail(receipt):
        if destination.exists() and not fired:
            fired.append(True)
            raise OSError("synthetic registry publication interruption")
        return original(receipt)
    monkeypatch.setattr(service.registry, "_finish_recovery", fail)
    outcome, = apply(service, preview(service, selection))
    assert outcome.status == "recovery_required" and destination.exists() and selection.source.exists()
    with pytest.raises(ResourceRecoveryRequired):
        service.preview_recovery(outcome.operation_id)
    monkeypatch.setattr(service.registry, "_finish_recovery", original)
    assert service.registry.recover() == "committed"
    result = service.recover(service.preview_recovery(outcome.operation_id), confirmed=True)
    assert result.status == "complete", result.message


def test_recovery_twice_after_source_retired_never_downgrades_authority(fixture, monkeypatch):
    service, selection, destination = fixture
    original = interrupt_at(service, monkeypatch, "source_retired")
    outcome, = apply(service, preview(service, selection))
    monkeypatch.setattr(service, "_save_phase", original)
    interrupt_at(service, monkeypatch, "source_retired")
    second = service.recover(service.preview_recovery(outcome.operation_id), confirmed=True)
    assert second.status == "recovery_required"
    monkeypatch.setattr(service, "_save_phase", original)
    result = service.recover(service.preview_recovery(outcome.operation_id), confirmed=True)
    assert result.status == "complete", result.message


def test_destination_created_at_publication_is_never_clobbered(fixture, monkeypatch):
    service, selection, destination = fixture
    original = relocation.os.link
    def collision(source, target, *args, **kwargs):
        if Path(target) == destination:
            destination.write_bytes(b"foreign destination")
        return original(source, target, *args, **kwargs)
    monkeypatch.setattr(relocation.os, "link", collision)
    result, = apply(service, preview(service, selection))
    assert result.status == "recovery_required"
    assert selection.source.read_bytes() == model_bytes()
    assert destination.read_bytes() == b"foreign destination"
    with pytest.raises(ModelResourceError):
        service.preview_recovery(result.operation_id)


def test_mutable_inspection_payload_cannot_bypass_issued_preview(fixture):
    service, selection, destination = fixture
    plan = preview(service, selection)
    plan.rows[0].inspection.container["forged"] = "changed"
    with pytest.raises(ModelResourceError, match="unchanged preview"):
        apply(service, plan)
    assert selection.source.exists() and not destination.exists()


@pytest.mark.parametrize("path_kind", ["source", "stage", "destination"])
def test_recovery_apply_rechecks_files_after_its_preview(fixture, monkeypatch, path_kind):
    service, selection, destination = fixture
    original = interrupt_at(service, monkeypatch, "admitted")
    outcome, = apply(service, preview(service, selection))
    monkeypatch.setattr(service, "_save_phase", original)
    recovery = service.preview_recovery(outcome.operation_id)
    baseline = json.loads((service._directory(outcome.operation_id) / "baseline.json").read_text())
    path = selection.source if path_kind == "source" else Path(baseline["stage"]) if path_kind == "stage" else destination
    path.rename(path.with_suffix(".retained"))
    path.write_bytes(model_bytes())
    recovered = service.recover(recovery, confirmed=True)
    assert recovered.status == "recovery_required"
    assert path.read_bytes() == model_bytes()
    assert selection.source.exists()


@pytest.mark.parametrize("which", ["source", "destination"])
def test_recovery_refuses_changed_owned_registry_projection(fixture, monkeypatch, which):
    service, selection, destination = fixture
    original = interrupt_at(service, monkeypatch, "admitted")
    outcome, = apply(service, preview(service, selection))
    monkeypatch.setattr(service, "_save_phase", original)
    with service.registry._writer():
        value, token = service.registry.snapshot()
        locations = value["resources"][selection.resource_id]["locations"]
        chosen = selection.source if which == "source" else destination
        next(row for row in locations if Path(row["path"]) == chosen)["foreign"] = True
        service.registry._save(value, token)
    with pytest.raises(ModelResourceError, match="registry location changed"):
        service.preview_recovery(outcome.operation_id)
    assert selection.source.exists() and destination.exists()


def test_cleanup_failure_retains_destination_and_exact_recovery(fixture, monkeypatch):
    service, selection, destination = fixture
    original = service._cleanup_stage
    monkeypatch.setattr(service, "_cleanup_stage", lambda *args: (_ for _ in ()).throw(OSError("cleanup interruption")))
    result, = apply(service, preview(service, selection))
    assert result.status == "recovery_required" and not selection.source.exists() and destination.exists()
    monkeypatch.setattr(service, "_cleanup_stage", original)
    recovered = service.recover(service.preview_recovery(result.operation_id), confirmed=True)
    assert recovered.status == "complete", recovered.message
    assert destination.stat().st_nlink == 1


def test_unselected_rows_are_untouched(fixture, tmp_path):
    service, selection, destination = fixture
    second = selection.source.with_name("unselected.safetensors")
    second.write_bytes(model_bytes(b"5678"))
    identity = service.registry.register(inspect_model_resource(second), role="lora", family="SDXL", expected_registry=service.registry.snapshot()[1])
    plan = preview(service, selection, replace(selection, resource_id=identity, source=second))
    result, = service.apply(plan, [plan.rows[0].row_id], confirmed=True)
    assert result.status == "complete"
    assert second.exists() and not destination.with_name(second.name).exists()


def test_registry_writer_contention_does_not_mutate_files(fixture):
    service, selection, destination = fixture
    plan = preview(service, selection)
    with service.registry._writer():
        result, = apply(service, plan)
    assert result.status == "held" and "active" in result.message
    assert selection.source.exists() and not destination.exists()


def test_low_storage_holds_before_move(fixture, monkeypatch):
    from collections import namedtuple
    service, selection, destination = fixture
    usage = namedtuple("Usage", "total used free")
    monkeypatch.setattr(relocation.shutil, "disk_usage", lambda path: usage(100, 100, 0))
    row = preview(service, selection).rows[0]
    assert row.status == "held" and "storage" in row.reason
    assert selection.source.exists() and not destination.exists()


def test_reparse_guard_precedes_model_inspection(fixture, monkeypatch):
    service, selection, destination = fixture
    original = relocation._path
    def guarded(path, *args):
        if Path(path) == selection.source:
            raise ModelResourceError("redirected synthetic source")
        return original(path, *args)
    monkeypatch.setattr(relocation, "_path", guarded)
    monkeypatch.setattr(relocation, "inspect_model_resource", lambda *a, **kw: pytest.fail("No protected bytes read"))
    row = preview(service, selection).rows[0]
    assert row.status == "held" and "redirected" in row.reason


def test_new_layout_before_recovery_preview_allows_exact_original_destination(fixture, tmp_path, monkeypatch):
    service, selection, destination = fixture
    original = interrupt_at(service, monkeypatch, "verified_staged")
    result, = apply(service, preview(service, selection))
    monkeypatch.setattr(service, "_save_phase", original)
    workspace = ModelWorkspace(service.registry)
    workspace.save_destinations(str(tmp_path / "new-layout"), {}, expected_registry=service.registry.snapshot()[1])
    workspace.save_notes(selection.resource_id, tags=["retained"], notes="new note", expected_registry=service.registry.snapshot()[1])
    recovery = service.preview_recovery(result.operation_id)
    assert recovery.layout_changed and "original destination" in recovery.message
    assert recovery.destination == destination
    outcome = service.recover(recovery, confirmed=True)
    assert outcome.status == "complete", outcome.message
    assert destination.exists() and not (tmp_path / "new-layout").exists()
    value, _ = service.registry.snapshot()
    assert value["resources"][selection.resource_id]["user"]["notes"] == "new note"
    assert value["workspace"]["default_destination"] == str(tmp_path / "new-layout")


def test_layout_changed_after_recovery_preview_requires_new_review(fixture, tmp_path, monkeypatch):
    service, selection, destination = fixture
    original = interrupt_at(service, monkeypatch, "verified_staged")
    result, = apply(service, preview(service, selection))
    monkeypatch.setattr(service, "_save_phase", original)
    recovery = service.preview_recovery(result.operation_id)
    ModelWorkspace(service.registry).save_destinations(str(tmp_path / "new-layout"), {}, expected_registry=service.registry.snapshot()[1])
    with pytest.raises(ModelResourceError, match="changed after recovery"):
        service.recover(recovery, confirmed=True)
    assert selection.source.exists() and not destination.exists()


@pytest.mark.parametrize("boundary", ["protected", "managed"])
def test_new_policy_still_blocks_original_recovery_locations(fixture, monkeypatch, boundary):
    service, selection, destination = fixture
    original = interrupt_at(service, monkeypatch, "verified_staged")
    result, = apply(service, preview(service, selection))
    monkeypatch.setattr(service, "_save_phase", original)
    if boundary == "protected":
        service.protected_roots = (selection.source.parent,)
    else:
        service.managed_roots = (selection.source.parent,)
    with pytest.raises(ModelResourceError):
        service.preview_recovery(result.operation_id)
    assert selection.source.exists() and not destination.exists()
