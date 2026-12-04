from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
from dataclasses import replace
from pathlib import Path
from threading import Barrier
from types import SimpleNamespace

from PIL import Image
import pytest

import core.training_package as package_module
from core import (
    ExternalWriteDecision,ImageRecord,LibraryImageIdentity,TagDatabase,
    TrainingCandidateSelectionService,TrainingGoal,TrainingPackageService,
    TrainingPermissionDisposition,
)


def _ready_plan(tmp_path: Path,count: int=2):
    images=[]; identities={}
    for index in range(count):
        image=tmp_path/"library"/f"sample-{index}.png"
        image.parent.mkdir(parents=True,exist_ok=True)
        Image.new("RGB",(768+index,896),(index*20,40,80)).save(image)
        record=ImageRecord(image)
        record.annotation.sdxl_tags=["hero",f"pose_{index}"]
        record.modified=True; record.save_sidecar(force=True)
        images.append(image)
        identities[image]=LibraryImageIdentity("personal",image.name)
    selection=TrainingCandidateSelectionService(
        TagDatabase(tmp_path/"tags.json")
    )
    plan=selection.plan(
        images,TrainingGoal(
            "Teach hero",kind="character",
            base_model_id="sha256:"+"a"*64,
        ),identities=identities,
    )
    return selection.apply_permission_disposition(
        plan,TrainingPermissionDisposition(
            "proceed","Reviewed this exact synthetic scope for testing.",True,
        ),
    ),tuple(images)


def _apply(service,plan):
    return service.apply(plan,plan.decision.execution())


@pytest.mark.parametrize("limit,value", [("manifest_bytes", 10), ("artifact_bytes", 10),
    ("total_bytes", 100), ("entries", 1), ("depth", 1), ("artifacts", 1),
    ("candidates", 1), ("image_pixels", 10)])
def test_opt_in_reference_limits_hold_without_changing_default_verification(tmp_path, limit, value):
    plan, _ = _ready_plan(tmp_path)
    service = TrainingPackageService(); (tmp_path / "exports").mkdir()
    result = _apply(service, service.preview(plan, tmp_path / "exports" / "package"))
    limits = replace(package_module.TrainingPackageVerificationLimits(), **{limit: value})
    held = service.verify(result.destination, limits=limits)
    assert not held.valid and "limit" in " ".join(held.issues), held.issues
    assert service.verify(result.destination).valid


def test_bounded_read_rejects_growth_after_stat_and_checks_cancel(tmp_path, monkeypatch):
    path = tmp_path / "growth.bin"; path.write_bytes(b"abc")
    original = Path.open
    def growing(selected, *args, **kwargs):
        if selected == path and args and args[0] == "rb":
            with original(path, "ab") as stream: stream.write(b"more bytes")
        return original(selected, *args, **kwargs)
    monkeypatch.setattr(Path, "open", growing)
    with pytest.raises(ValueError, match="changed before"):
        package_module._inspection_read(path, 3, lambda: False)
    monkeypatch.setattr(Path, "open", original)
    with pytest.raises(InterruptedError):
        package_module._inspection_read(path, 100, lambda: True)


def test_package_inventory_cancels_per_entry_and_bounds_unknown_subtrees(tmp_path):
    root = tmp_path / "inventory"; root.mkdir()
    for index in range(10): (root / str(index)).write_bytes(b"a")
    calls = []
    def cancel():
        calls.append(1); return len(calls) > 3
    with pytest.raises(InterruptedError):
        package_module._package_files(root, limits=package_module.TrainingPackageVerificationLimits(), should_cancel=cancel)
    assert len(calls) == 4


def test_bounded_artifacts_decode_the_same_capped_bytes_and_total_budget(tmp_path, monkeypatch):
    import io
    plan, _ = _ready_plan(tmp_path)
    service = TrainingPackageService(); (tmp_path / "exports").mkdir()
    result = _apply(service, service.preview(plan, tmp_path / "exports" / "package"))
    original = Image.open; decoded = []
    def pinned(source, *args, **kwargs):
        assert isinstance(source, io.BytesIO)
        decoded.append(source.getbuffer().nbytes)
        return original(source, *args, **kwargs)
    monkeypatch.setattr(Image, "open", pinned)
    limits = package_module.TrainingPackageVerificationLimits()
    verified = service.verify(result.destination, limits=limits)
    assert verified.valid and len(decoded) == 2
    exact = sum(signature[2] for _, signature in verified.inspection_sources)
    assert service.verify(result.destination, limits=replace(limits, total_bytes=exact)).valid
    assert not service.verify(result.destination, limits=replace(limits, total_bytes=exact-1)).valid


def test_video_frame_group_survives_package_export_and_lineage_changes_block(tmp_path):
    import hashlib
    from core.video_generation import DerivedFrameReference
    original,images=_ready_plan(tmp_path,count=6)
    for index,image in enumerate(images):
        record=ImageRecord(image)
        reference=DerivedFrameReference("synthetic-clip","c"*64,"0",index,index,
            "synthetic-decoder","d"*64,hashlib.sha256(image.read_bytes()).hexdigest())
        record.annotation.source={"kind":"verified_video_frame","source_asset_id":"synthetic-clip",
                                  "source_sha256":"c"*64}
        record.annotation.extra_fields["derived_frame"]=reference.to_dict()
        record.modified=True; record.save_sidecar(force=True)
    selection=TrainingCandidateSelectionService(TagDatabase(tmp_path/"tags.json"))
    plan=selection.plan(images,original.goal,
        identities={image:LibraryImageIdentity("personal",image.name) for image in images})
    plan=selection.apply_permission_disposition(plan,original.permission_disposition)
    assert len(plan.analysis.groups)==1
    service=TrainingPackageService(TagDatabase(tmp_path/"tags.json"))
    parent=tmp_path/"exports"; parent.mkdir()
    preview=service.preview(plan,parent/"video-frames")
    assert preview.ready,preview.issues
    result=_apply(service,preview)
    assert result.status=="created",result.issues
    assert result.verification.valid
    manifest=json.loads(result.manifest_path.read_text(encoding="utf-8"))
    candidate_manifest=manifest["candidate_plan"]
    assert candidate_manifest["schema_version"]==6
    assert all(candidate["derived_frame"]["source_sha256"]=="c"*64
               for candidate in candidate_manifest["candidates"])
    assert {candidate["role"] for candidate in candidate_manifest["candidates"]}=={"training"}
    record=ImageRecord(images[0])
    record.annotation.extra_fields["derived_frame"]["ordinal"]=999
    record.modified=True; record.save_sidecar(force=True)
    changed=service.preview(plan,parent/"stale-video-frames")
    assert not changed.ready
    assert "candidate_plan_stale" in {issue.code for issue in changed.issues}


def test_package_preview_is_exact_source_neutral_and_blocks_library_overlap(tmp_path):
    candidate_plan,images=_ready_plan(tmp_path)
    service=TrainingPackageService(TagDatabase(tmp_path/"tags.json"))
    destination=tmp_path/"exports"/"hero-package"; destination.parent.mkdir()

    package_plan=service.preview(candidate_plan,destination)
    preview=package_plan.to_preview_dict()

    assert package_plan.ready
    assert package_plan.destination_disposition=="create"
    assert len(package_plan.items)==2
    assert package_module.MANIFEST_NAME in package_plan.generated_files
    assert package_module.CONFIG_PATH in package_plan.generated_files
    assert set(item.role for item in package_plan.items)=={"training"}
    assert all(item.image_path.startswith("images/training/") for item in package_plan.items)
    assert all(Path(item.image_path).stem!=image.stem for item,image in zip(package_plan.items,images))
    assert str(tmp_path) not in json.dumps(preview)
    assert preview["training_configuration"]["adapter"]["named_trainer_configuration_emitted"] is False

    blocked=service.preview(
        candidate_plan,tmp_path/"library"/"nested-package",
        forbidden_roots=(tmp_path/"library",),
    )
    assert not blocked.ready
    assert "destination_library_overlap" in {item.code for item in blocked.issues}


def test_package_apply_verifies_every_artifact_and_preserves_sources(tmp_path):
    candidate_plan,images=_ready_plan(tmp_path)
    service=TrainingPackageService(TagDatabase(tmp_path/"tags.json"))
    parent=tmp_path/"exports"; parent.mkdir()
    before={image:(image.read_bytes(),image.stat().st_mtime_ns) for image in images}
    package_plan=service.preview(candidate_plan,parent/"hero-package")

    result=_apply(service,package_plan)

    assert result.status=="created",result.issues
    assert result.verification is not None and result.verification.valid
    assert result.created_files==len(package_plan.generated_files)-1
    assert result.manifest_path==parent/"hero-package"/package_module.MANIFEST_NAME
    manifest=json.loads(result.manifest_path.read_text(encoding="utf-8"))
    assert manifest["counts"]["included_images"]==2
    assert manifest["counts"]["artifacts"]==result.created_files
    assert manifest["lineage"]["base_model_id"].startswith("sha256:")
    assert manifest["lineage"]["trained_output_created"] is False
    assert manifest["training_configuration"]["adapter"]["compatibility_status"]==(
        "manual_handoff_unverified"
    )
    assert str(tmp_path) not in json.dumps(manifest)
    assert all((image.read_bytes(),image.stat().st_mtime_ns)==before[image] for image in images)


def test_model_identity_edit_exports_verifiable_package_and_keeps_stale_guard(tmp_path):
    candidate_plan,images=_ready_plan(tmp_path,count=8)
    service=TrainingPackageService(TagDatabase(tmp_path/"tags.json"))
    parent=tmp_path/"exports"; parent.mkdir()
    before={path:path.read_bytes() for image in images for path in (image,image.with_suffix(".tags.json"))}
    configured=TrainingCandidateSelectionService.apply_configuration(
        candidate_plan,replace(
            candidate_plan.configuration,target_model_version="1.0",
            base_model_id="sha256:"+"b"*64,
        ),
    )

    preview=service.preview(configured,parent/"updated-target")
    assert preview.ready,preview.issues
    result=_apply(service,preview)
    assert result.status=="created",result.issues
    assert result.verification.valid
    manifest=json.loads(result.manifest_path.read_text(encoding="utf-8"))
    assert manifest["training_configuration"]["target"]["model_version"]=="1.0"
    assert manifest["lineage"]["base_model_id"]=="sha256:"+"b"*64
    assert all(path.read_bytes()==value for path,value in before.items())

    Image.new("RGB",(896,896),"red").save(images[0])
    stale=service.preview(configured,parent/"changed-source")
    assert not stale.ready
    assert "candidate_plan_stale" in {issue.code for issue in stale.issues}
    assert not stale.destination.exists()


def test_repeated_builds_compare_identical_and_current_is_noop(tmp_path):
    candidate_plan,_images=_ready_plan(tmp_path)
    service=TrainingPackageService(TagDatabase(tmp_path/"tags.json"))
    parent=tmp_path/"exports"; parent.mkdir()
    first=service.preview(candidate_plan,parent/"first")
    second=service.preview(candidate_plan,parent/"second")
    first_result=_apply(service,first); second_result=_apply(service,second)

    comparison=service.compare(first_result.destination,second_result.destination)
    assert comparison.identical,comparison.differences
    first_manifest=first_result.manifest_path.read_bytes()
    current_plan=service.preview(candidate_plan,first_result.destination)
    assert current_plan.destination_disposition=="current"
    current=_apply(service,current_plan)
    assert current.status=="current"
    assert first_result.manifest_path.read_bytes()==first_manifest


def test_verify_cancellation_after_package_preflight_propagates(tmp_path,monkeypatch):
    candidate_plan,_images=_ready_plan(tmp_path)
    service=TrainingPackageService(TagDatabase(tmp_path/"tags.json"))
    parent=tmp_path/"exports"; parent.mkdir()
    created=_apply(service,service.preview(candidate_plan,parent/"preflight"))
    before=created.manifest_path.read_bytes()
    original=package_module._assert_source_neutral
    requested={"value":False}

    def checked(*args,**kwargs):
        result=original(*args,**kwargs)
        requested["value"]=True
        return result

    monkeypatch.setattr(package_module,"_assert_source_neutral",checked)
    with pytest.raises(InterruptedError,match="verification was cancelled"):
        service.verify(
            created.destination,should_cancel=lambda:requested["value"],
        )
    assert created.manifest_path.read_bytes()==before


def test_verify_cancellation_during_candidate_validation_propagates(tmp_path,monkeypatch):
    candidate_plan,_images=_ready_plan(tmp_path,count=4)
    service=TrainingPackageService(TagDatabase(tmp_path/"tags.json"))
    parent=tmp_path/"exports"; parent.mkdir()
    created=_apply(service,service.preview(candidate_plan,parent/"validator"))
    before=created.manifest_path.read_bytes()
    from core import training_plan_drafts as draft_module
    original=draft_module._validate_source_record
    requested={"value":False}; visited=[]

    def validate_source(record,*,frozen):
        result=original(record,frozen=frozen)
        name=str(record.get("relative_image_path") or "")
        visited.append((frozen,name))
        if frozen and name=="sample-1.png":
            requested["value"]=True
        return result

    monkeypatch.setattr(draft_module,"_validate_source_record",validate_source)
    with pytest.raises(InterruptedError,match="validation was cancelled"):
        service.verify(
            created.destination,should_cancel=lambda:requested["value"],
        )
    assert (True,"sample-1.png") in visited
    assert (True,"sample-2.png") not in visited
    assert created.manifest_path.read_bytes()==before


def test_current_package_apply_cancellation_returns_result_without_mutation(
    tmp_path,monkeypatch,
):
    candidate_plan,_images=_ready_plan(tmp_path)
    service=TrainingPackageService(TagDatabase(tmp_path/"tags.json"))
    parent=tmp_path/"exports"; parent.mkdir()
    created=_apply(service,service.preview(candidate_plan,parent/"current-cancel"))
    current=service.preview(candidate_plan,created.destination)
    assert current.destination_disposition=="current"
    before={
        path.relative_to(created.destination):path.read_bytes()
        for path in created.destination.rglob("*") if path.is_file()
    }
    original=service._candidate_plan_is_current
    requested={"value":False}

    def revalidate(*args,**kwargs):
        result=original(*args,**kwargs)
        requested["value"]=True
        return result

    monkeypatch.setattr(service,"_candidate_plan_is_current",revalidate)
    result=service.apply(
        current,current.decision.execution(),
        should_cancel=lambda:requested["value"],
    )

    assert result.status=="cancelled"
    assert {
        path.relative_to(created.destination):path.read_bytes()
        for path in created.destination.rglob("*") if path.is_file()
    }==before


def test_verify_and_compare_explain_corrupt_or_changed_artifacts(tmp_path):
    candidate_plan,_images=_ready_plan(tmp_path)
    service=TrainingPackageService(TagDatabase(tmp_path/"tags.json"))
    parent=tmp_path/"exports"; parent.mkdir()
    first=_apply(service,service.preview(candidate_plan,parent/"first"))
    second=_apply(service,service.preview(candidate_plan,parent/"second"))
    caption=next((second.destination/"images").rglob("*.txt"))
    caption.write_text("changed\n",encoding="utf-8")

    verification=service.verify(second.destination)
    comparison=service.compare(first.destination,second.destination)

    assert not verification.valid
    assert any("hash and size" in issue for issue in verification.issues)
    assert not comparison.identical
    assert any("second package is invalid" in item for item in comparison.differences)


def test_apply_refuses_source_or_knowledge_drift_before_writing(tmp_path):
    candidate_plan,images=_ready_plan(tmp_path)
    service=TrainingPackageService(TagDatabase(tmp_path/"tags.json"))
    parent=tmp_path/"exports"; parent.mkdir()
    package_plan=service.preview(candidate_plan,parent/"stale-source")
    Image.new("RGB",(768,896),"white").save(images[0])

    source_result=_apply(service,package_plan)

    assert source_result.status=="failed"
    assert not package_plan.destination.exists()
    assert any("changed after preview" in item or "Current source evidence" in item for item in source_result.issues)

    candidate_plan,images=_ready_plan(tmp_path/"knowledge-case")
    service=TrainingPackageService(TagDatabase(tmp_path/"knowledge-case"/"tags.json"))
    parent=tmp_path/"knowledge-case"/"exports"; parent.mkdir()
    package_plan=service.preview(candidate_plan,parent/"stale-knowledge")
    record=ImageRecord(images[0]); record.annotation.sdxl_tags.append("changed_fact")
    record.modified=True; record.save_sidecar(force=True)
    knowledge_result=_apply(service,package_plan)
    assert knowledge_result.status=="failed"
    assert not package_plan.destination.exists()


def test_privacy_confirmation_and_cancel_fail_before_publication(tmp_path):
    candidate_plan,_images=_ready_plan(tmp_path)
    service=TrainingPackageService(TagDatabase(tmp_path/"tags.json"))
    parent=tmp_path/"exports"; parent.mkdir()
    decision=ExternalWriteDecision.from_values(
        backup_enabled=False,privacy_confirmation_required=True,
        privacy_message="Synthetic Local Only crossing",
    )
    plan=service.preview(candidate_plan,parent/"private-export",decision=decision)

    denied=service.apply(plan,decision.execution(privacy_confirmed=False))
    cancelled=service.apply(
        plan,decision.execution(privacy_confirmed=True),should_cancel=lambda:True,
    )

    assert denied.status=="failed"
    assert "privacy_confirmation_required" in denied.issues[0]
    assert cancelled.status=="cancelled"
    assert not plan.destination.exists()


def test_mid_build_cancel_removes_only_owned_stage_and_keeps_receipt(tmp_path):
    candidate_plan,_images=_ready_plan(tmp_path,3)
    service=TrainingPackageService(TagDatabase(tmp_path/"tags.json"))
    parent=tmp_path/"exports"; parent.mkdir()
    plan=service.preview(candidate_plan,parent/"cancelled")
    cancel={"requested":False}

    result=service.apply(
        plan,plan.decision.execution(),
        progress=lambda *_args:cancel.update(requested=True),
        should_cancel=lambda:cancel["requested"],
    )

    assert result.status=="cancelled"
    assert not plan.destination.exists()
    assert result.recovery_receipt is not None and result.recovery_receipt.is_file()
    receipt=json.loads(result.recovery_receipt.read_text(encoding="utf-8"))
    assert receipt["status"]=="cancelled"
    assert not (parent/receipt["staging_name"]).exists()


def test_failed_promotion_never_overwrites_and_valid_stage_can_recover(
    monkeypatch,tmp_path,
):
    candidate_plan,_images=_ready_plan(tmp_path)
    service=TrainingPackageService(TagDatabase(tmp_path/"tags.json"))
    parent=tmp_path/"exports"; parent.mkdir()
    plan=service.preview(candidate_plan,parent/"recoverable")
    original=package_module._rename_directory_no_replace

    monkeypatch.setattr(
        package_module,"_rename_directory_no_replace",
        lambda *_args:(_ for _ in ()).throw(OSError("synthetic promotion interruption")),
    )
    interrupted=_apply(service,plan)
    assert interrupted.status=="recovery_required"
    assert not plan.destination.exists()
    receipt=json.loads(interrupted.recovery_receipt.read_text(encoding="utf-8"))
    stage=parent/receipt["staging_name"]
    assert stage.is_dir()
    assert service.verify(stage,expected_intent=plan.intent_fingerprint).valid

    monkeypatch.setattr(package_module,"_rename_directory_no_replace",original)
    recovered=service.recover(
        interrupted.recovery_receipt,candidate_plan=candidate_plan,
    )
    assert recovered.status=="recovered",recovered.issues
    assert recovered.verification.valid
    assert plan.destination.is_dir()
    assert not stage.exists()


def test_concurrent_destination_collision_is_never_overwritten(monkeypatch,tmp_path):
    candidate_plan,_images=_ready_plan(tmp_path)
    service=TrainingPackageService(TagDatabase(tmp_path/"tags.json"))
    parent=tmp_path/"exports"; parent.mkdir()
    plan=service.preview(candidate_plan,parent/"occupied")

    def collide(_source,target):
        target.mkdir(); (target/"owner.txt").write_text("external",encoding="utf-8")
        raise FileExistsError("synthetic concurrent collision")

    monkeypatch.setattr(package_module,"_rename_directory_no_replace",collide)
    result=_apply(service,plan)

    assert result.status=="recovery_required"
    assert (plan.destination/"owner.txt").read_text(encoding="utf-8")=="external"
    assert not (plan.destination/package_module.MANIFEST_NAME).exists()


def test_two_real_publishers_leave_one_verified_immutable_package(
    monkeypatch,tmp_path,
):
    candidate_plan,_images=_ready_plan(tmp_path)
    parent=tmp_path/"exports"; parent.mkdir()
    destination=parent/"contended"
    services=(
        TrainingPackageService(TagDatabase(tmp_path/"tags.json")),
        TrainingPackageService(TagDatabase(tmp_path/"tags.json")),
    )
    plans=tuple(service.preview(candidate_plan,destination) for service in services)
    rendezvous=Barrier(2)
    original=package_module._rename_directory_no_replace

    def publish_together(source,target):
        rendezvous.wait(timeout=10)
        original(source,target)

    monkeypatch.setattr(
        package_module,"_rename_directory_no_replace",publish_together,
    )
    with ThreadPoolExecutor(max_workers=2) as executor:
        results=tuple(executor.map(
            lambda pair:_apply(*pair),zip(services,plans),
        ))

    assert sorted(result.status for result in results)==[
        "created","recovery_required",
    ]
    assert destination.is_dir()
    verification=services[0].verify(
        destination,expected_intent=plans[0].intent_fingerprint,
    )
    assert verification.valid,verification.issues
    assert sum(result.status=="created" for result in results)==1


def test_staged_write_rejects_injected_redirected_directory(tmp_path):
    stage=tmp_path/"stage"; stage.mkdir()
    outside=tmp_path/"outside"; outside.mkdir()
    redirected=stage/"images"
    try:
        redirected.symlink_to(outside,target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"Directory symlinks are unavailable: {exc}")

    with pytest.raises(RuntimeError,match="unsafe|redirected"):
        package_module._write_new_package_bytes(
            stage,"images/training/example.txt",b"must not escape\n",
        )
    assert not (outside/"training"/"example.txt").exists()


def test_artifact_casefold_collision_and_low_space_block_preview(monkeypatch,tmp_path):
    candidate_plan,_images=_ready_plan(tmp_path)
    service=TrainingPackageService(TagDatabase(tmp_path/"tags.json"))
    parent=tmp_path/"exports"; parent.mkdir()
    monkeypatch.setattr(service,"_artifact_id",lambda _stable_id:"same")
    collision=service.preview(candidate_plan,parent/"collision")
    assert "artifact_collision" in {item.code for item in collision.issues}
    assert not collision.ready

    monkeypatch.setattr(
        package_module.shutil,"disk_usage",
        lambda _path:SimpleNamespace(total=10,used=9,free=1),
    )
    low_space=TrainingPackageService(TagDatabase(tmp_path/"tags.json")).preview(
        candidate_plan,parent/"low-space",
    )
    assert "insufficient_space" in {item.code for item in low_space.issues}
    assert not low_space.ready


def test_future_or_extra_package_data_fails_closed(tmp_path):
    candidate_plan,_images=_ready_plan(tmp_path)
    service=TrainingPackageService(TagDatabase(tmp_path/"tags.json"))
    parent=tmp_path/"exports"; parent.mkdir()
    result=_apply(service,service.preview(candidate_plan,parent/"future"))
    manifest=json.loads(result.manifest_path.read_text(encoding="utf-8"))
    manifest["schema_version"]=99
    unsigned=dict(manifest); unsigned.pop("package_fingerprint")
    manifest["package_fingerprint"]=package_module._stable_hash(unsigned)
    result.manifest_path.write_text(
        json.dumps(manifest,sort_keys=True,indent=2)+"\n",encoding="utf-8",
    )

    verification=service.verify(result.destination)

    assert not verification.valid
    assert any("schema version" in item for item in verification.issues)


def _interrupted_commit_ready_package(monkeypatch,tmp_path):
    candidate_plan,_images=_ready_plan(tmp_path)
    service=TrainingPackageService(TagDatabase(tmp_path/"tags.json"))
    parent=tmp_path/"exports"; parent.mkdir()
    plan=service.preview(candidate_plan,parent/"recoverable")
    original=package_module._rename_directory_no_replace
    monkeypatch.setattr(
        package_module,"_rename_directory_no_replace",
        lambda *_args:(_ for _ in ()).throw(OSError("synthetic promotion interruption")),
    )
    result=_apply(service,plan)
    monkeypatch.setattr(package_module,"_rename_directory_no_replace",original)
    assert result.status=="recovery_required"
    return service,candidate_plan,plan,result


def test_recovery_requires_live_matching_candidate_plan(monkeypatch,tmp_path):
    service,candidate_plan,plan,result=_interrupted_commit_ready_package(
        monkeypatch,tmp_path,
    )

    missing=service.recover(result.recovery_receipt)
    Image.new("RGB",(768,896),"white").save(candidate_plan.candidates[0].image)
    stale=service.recover(
        result.recovery_receipt,candidate_plan=candidate_plan,
    )

    assert missing.status=="recovery_required"
    assert any("Rebuild the exact candidate plan" in item for item in missing.issues)
    assert stale.status=="recovery_required"
    assert any("differs" in item or "changed" in item for item in stale.issues)
    assert not plan.destination.exists()


@pytest.mark.parametrize("mutation",("intent","candidate","manifest","status","extra"))
def test_recovery_receipt_mutations_fail_closed(monkeypatch,tmp_path,mutation):
    service,candidate_plan,plan,result=_interrupted_commit_ready_package(
        monkeypatch,tmp_path,
    )
    payload=json.loads(result.recovery_receipt.read_text(encoding="utf-8"))
    if mutation=="intent":
        payload["intent_fingerprint"]=""
    elif mutation=="candidate":
        payload["candidate_plan_fingerprint"]="not-a-digest"
    elif mutation=="manifest":
        payload["manifest_sha256"]="0"*64
    elif mutation=="status":
        payload["status"]="unknown-phase"
    else:
        payload["future_field"]=True
    result.recovery_receipt.write_bytes(package_module._json_bytes(payload))

    recovered=service.recover(
        result.recovery_receipt,candidate_plan=candidate_plan,
    )

    assert recovered.status in {"failed","recovery_required"}
    assert not plan.destination.exists()


def test_recovery_rolls_back_only_marker_owned_incomplete_stage(
    monkeypatch,tmp_path,
):
    candidate_plan,_images=_ready_plan(tmp_path)
    service=TrainingPackageService(TagDatabase(tmp_path/"tags.json"))
    parent=tmp_path/"exports"; parent.mkdir()
    plan=service.preview(candidate_plan,parent/"partial")
    operation_id="b"*32
    stage=service._stage_path(plan.destination,operation_id); stage.mkdir()
    package_module.write_verified_json(
        stage/".collectigen-owned-staging.json",
        service._marker_payload(operation_id,plan.destination.name),
    )
    (stage/"partial.bin").write_bytes(b"partial")
    receipt=service._receipt_path(plan.destination,operation_id)
    package_module.write_verified_json(
        receipt,service._recovery_payload(plan,operation_id,stage,"staging"),
    )

    recovered=service.recover(receipt,candidate_plan=candidate_plan)

    assert recovered.status=="rolled_back"
    assert not stage.exists()
    assert not plan.destination.exists()


def test_recovery_phase_change_requires_fresh_review_before_cleanup(monkeypatch,tmp_path):
    candidate_plan,_images=_ready_plan(tmp_path)
    service=TrainingPackageService(TagDatabase(tmp_path/"tags.json"))
    parent=tmp_path/"exports"; parent.mkdir()
    plan=service.preview(candidate_plan,parent/"partial")
    operation_id="c"*32
    stage=service._stage_path(plan.destination,operation_id); stage.mkdir()
    package_module.write_verified_json(stage/".collectigen-owned-staging.json",
        service._marker_payload(operation_id,plan.destination.name))
    (stage/"partial.bin").write_bytes(b"unchanged incomplete file")
    receipt=service._receipt_path(plan.destination,operation_id)
    package_module.write_verified_json(receipt,
        service._recovery_payload(plan,operation_id,stage,"prepared"))
    reviewed=service.preview_recovery(receipt)
    assert reviewed.recovery_phase=="prepared"
    package_module.write_verified_json(receipt,
        service._recovery_payload(plan,operation_id,stage,"staging"))
    before={path:path.read_bytes() for path in parent.rglob("*") if path.is_file()}
    held=service.recover(receipt,expected_phase=reviewed.recovery_phase)
    assert held.status=="recovery_required" and not held.recovery_phase
    assert "changed after review" in " ".join(held.issues)
    assert {path:path.read_bytes() for path in parent.rglob("*") if path.is_file()}==before
    fresh=service.preview_recovery(receipt)
    assert service.recover(receipt,expected_phase=fresh.recovery_phase).status=="rolled_back"


def test_pending_recovery_blocks_preview_and_apply(tmp_path):
    candidate_plan,_images=_ready_plan(tmp_path)
    service=TrainingPackageService(TagDatabase(tmp_path/"tags.json"))
    parent=tmp_path/"exports"; parent.mkdir()
    plan=service.preview(candidate_plan,parent/"reserved")
    operation_id="d"*32
    stage=service._stage_path(plan.destination,operation_id); stage.mkdir()
    package_module.write_verified_json(
        stage/".collectigen-owned-staging.json",
        service._marker_payload(operation_id,plan.destination.name),
    )
    receipt=service._receipt_path(plan.destination,operation_id)
    package_module.write_verified_json(
        receipt,service._recovery_payload(plan,operation_id,stage,"staging"),
    )

    blocked_preview=service.preview(candidate_plan,plan.destination)
    blocked_apply=_apply(service,plan)

    assert not blocked_preview.ready
    assert "recovery_pending" in {issue.code for issue in blocked_preview.issues}
    assert blocked_apply.status=="recovery_required"
    assert blocked_apply.recovery_receipt==receipt


def test_recovery_reports_cleanup_failure_without_escaping(
    monkeypatch,tmp_path,
):
    candidate_plan,_images=_ready_plan(tmp_path)
    service=TrainingPackageService(TagDatabase(tmp_path/"tags.json"))
    parent=tmp_path/"exports"; parent.mkdir()
    plan=service.preview(candidate_plan,parent/"partial")
    operation_id="c"*32
    stage=service._stage_path(plan.destination,operation_id); stage.mkdir()
    package_module.write_verified_json(
        stage/".collectigen-owned-staging.json",
        service._marker_payload(operation_id,plan.destination.name),
    )
    receipt=service._receipt_path(plan.destination,operation_id)
    package_module.write_verified_json(
        receipt,service._recovery_payload(plan,operation_id,stage,"staging"),
    )
    monkeypatch.setattr(
        package_module.shutil,"rmtree",
        lambda *_args,**_kwargs:(_ for _ in ()).throw(OSError("held open")),
    )

    recovered=service.recover(receipt,candidate_plan=candidate_plan)

    assert recovered.status=="recovery_required"
    assert stage.exists()


def test_apply_rechecks_destination_parent_identity_after_preview(tmp_path):
    candidate_plan,_images=_ready_plan(tmp_path)
    service=TrainingPackageService(TagDatabase(tmp_path/"tags.json"))
    parent=tmp_path/"exports"; parent.mkdir()
    plan=service.preview(candidate_plan,parent/"guarded")
    parent.rename(tmp_path/"exports-original")
    parent.mkdir()

    result=_apply(service,plan)

    assert result.status=="failed"
    assert any("parent folder changed" in item for item in result.issues)
    assert not plan.destination.exists()


def test_current_package_must_pass_fresh_verification(tmp_path):
    candidate_plan,_images=_ready_plan(tmp_path)
    service=TrainingPackageService(TagDatabase(tmp_path/"tags.json"))
    parent=tmp_path/"exports"; parent.mkdir()
    created=_apply(service,service.preview(candidate_plan,parent/"current"))
    current=service.preview(candidate_plan,created.destination)
    caption=next((created.destination/"images").rglob("*.txt"))
    caption.write_text("changed\n",encoding="utf-8")

    result=_apply(service,current)

    assert result.status=="failed"
    assert result.verification is not None and not result.verification.valid


@pytest.mark.parametrize("shape",("list","extra","artifact_extra","split_items"))
def test_verification_returns_invalid_for_malformed_or_extra_data(
    tmp_path,shape,
):
    candidate_plan,_images=_ready_plan(tmp_path)
    service=TrainingPackageService(TagDatabase(tmp_path/"tags.json"))
    parent=tmp_path/"exports"; parent.mkdir()
    result=_apply(service,service.preview(candidate_plan,parent/"tampered"))
    manifest_path=result.manifest_path
    manifest=json.loads(manifest_path.read_text(encoding="utf-8"))
    if shape=="list":
        manifest_path.write_bytes(package_module._json_bytes(["not","an","object"]))
    elif shape=="extra":
        manifest["future_field"]={"unexpected":True}
        unsigned=dict(manifest); unsigned.pop("package_fingerprint")
        manifest["package_fingerprint"]=package_module._stable_hash(unsigned)
        manifest_path.write_bytes(package_module._json_bytes(manifest))
    elif shape=="artifact_extra":
        manifest["artifacts"][0]["future_field"]=True
        unsigned=dict(manifest); unsigned.pop("package_fingerprint")
        manifest["package_fingerprint"]=package_module._stable_hash(unsigned)
        manifest_path.write_bytes(package_module._json_bytes(manifest))
    else:
        split=result.destination/"splits"/"training.json"
        payload=json.loads(split.read_text(encoding="utf-8")); payload["items"]=None
        split.write_bytes(package_module._json_bytes(payload))

    verification=service.verify(result.destination)

    assert not verification.valid
    assert verification.issues


def test_invalid_configuration_blocks_preview_without_crashing(tmp_path):
    candidate_plan,_images=_ready_plan(tmp_path)
    invalid=replace(
        candidate_plan,
        configuration=replace(candidate_plan.configuration,batch_size=0),
    )
    parent=tmp_path/"exports"; parent.mkdir()

    plan=TrainingPackageService(TagDatabase(tmp_path/"tags.json")).preview(
        invalid,parent/"invalid-settings",
    )

    assert not plan.ready
    assert any(issue.code.startswith("configuration_") for issue in plan.issues)
