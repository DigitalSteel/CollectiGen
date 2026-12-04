from __future__ import annotations

import json
from pathlib import Path

import pytest
from PIL import Image

from core import (
    CandidateOverride,ImageRecord,LibraryImageIdentity,TagDatabase,
    TrainingCandidateSelectionService,TrainingGoal,TrainingPlanDraftError,
    TrainingPermissionDisposition,TrainingPlanDraftStore,
)
import core.training_plan_drafts as draft_module
from core.export_profile import export_profile_by_id
from core.video_generation import DerivedFrameReference


def _image(path: Path,tag: str="solo") -> Path:
    path.parent.mkdir(parents=True,exist_ok=True)
    Image.new("RGB",(1024,1024),"black").save(path)
    record=ImageRecord(path); record.annotation.sdxl_tags=[tag]
    record.modified=True; record.save_sidecar(force=True)
    return path


def _plan(tmp_path: Path,*,with_identity: bool=True):
    image=_image(tmp_path/"library"/"hero.png","hero")
    identity=LibraryImageIdentity("personal","hero.png")
    service=TrainingCandidateSelectionService(TagDatabase(tmp_path/"tags.json"))
    plan=service.plan(
        (image,),TrainingGoal("Teach the hero",kind="character"),
        export_profile_by_id("collectigen.sdxl.tags-only"),
        identities={image:identity} if with_identity else None,
        overrides={
            identity.key:CandidateOverride(
                "include","Reserve this exact image for evaluation.","validation",
            )
        } if with_identity else None,
        source_label="Explicit Dataset selection",
    )
    return image,identity,service,plan


def _manifest_with_candidates(tmp_path: Path,count: int=4) -> dict:
    images=[_image(tmp_path/"library"/f"hero-{index}.png",f"hero_{index}")
            for index in range(count)]
    identities={
        image:LibraryImageIdentity("personal",image.name) for image in images
    }
    plan=TrainingCandidateSelectionService(TagDatabase(tmp_path/"tags.json")).plan(
        images,TrainingGoal("Teach the heroes",kind="character"),
        export_profile_by_id("collectigen.sdxl.tags-only"),identities=identities,
        source_label="Synthetic cancellation selection",
    )
    return plan.to_manifest_dict()


def _video_frame_plan(tmp_path: Path):
    from hashlib import sha256

    source_sha="a"*64
    images=[]; identities={}
    for index,color in enumerate(("black","red","red")):
        image=tmp_path/"library"/f"frame-{index}.png"
        image.parent.mkdir(parents=True,exist_ok=True)
        Image.new("RGB",(256,256),color).save(image)
        record=ImageRecord(image)
        record.annotation.sdxl_tags=["synthetic",f"frame_{index}"]
        if index<2:
            reference=DerivedFrameReference(
                "synthetic-clip",source_sha,"video:0",index,index,
                "synthetic-decoder","b"*64,sha256(image.read_bytes()).hexdigest())
            record.annotation.extra_fields["derived_frame"]=reference.to_dict()
            record.annotation.source.update({"kind":"verified_video_frame",
                "source_asset_id":"synthetic-clip","source_sha256":source_sha})
        record.modified=True; record.save_sidecar(force=True)
        images.append(image)
        identities[image]=LibraryImageIdentity("synthetic",image.name)
    service=TrainingCandidateSelectionService(TagDatabase(tmp_path/"tags.json"))
    plan=service.plan(tuple(images),TrainingGoal("Teach synthetic frames",kind="concept"),
        export_profile_by_id("collectigen.sdxl.tags-only"),identities=identities)
    return service,plan,images,identities


def _resign_saved_draft(payload):
    record=payload["drafts"][0]
    manifest=record["plan"]
    unsigned=dict(manifest); unsigned.pop("plan_fingerprint")
    manifest["plan_fingerprint"]=draft_module._stable_hash(unsigned)
    unsigned_record=dict(record); unsigned_record.pop("draft_fingerprint")
    record["draft_fingerprint"]=draft_module._stable_hash(unsigned_record)


def test_schema_six_video_frame_bridge_survives_draft_save_and_reload(tmp_path):
    _service,plan,_images,_identities=_video_frame_plan(tmp_path)
    manifest=plan.to_manifest_dict()
    assert manifest["schema_version"]==6
    assert sum(item["derived_frame"] is not None for item in manifest["candidates"])==2
    groups=manifest["dataset_analysis"]["groups"]
    assert len(groups)==1 and groups[0]["evidence_kind"]=="source_video"
    assert len(groups[0]["member_stable_ids"])==3  # The no-reference byte copy bridges.
    path=tmp_path/"user"/"drafts.json"
    saved=TrainingPlanDraftStore(path).save_plan(plan,"Video sibling split")
    loaded=TrainingPlanDraftStore(path)
    assert loaded.writable
    assert loaded.all_drafts()[0].plan_manifest==saved.draft.plan_manifest


@pytest.mark.parametrize("tamper",("output_sha","schema_bool","split_kind","clip_evidence","split_members","rule"))
def test_schema_six_rejects_resigned_frame_or_transitive_group_tamper(tmp_path,tamper):
    _service,plan,_images,_identities=_video_frame_plan(tmp_path)
    path=tmp_path/"user"/"drafts.json"
    TrainingPlanDraftStore(path).save_plan(plan,"Video sibling split")
    payload=json.loads(path.read_text(encoding="utf-8"))
    manifest=payload["drafts"][0]["plan"]
    group=manifest["dataset_analysis"]["groups"][0]
    if tamper=="output_sha":
        manifest["candidates"][0]["derived_frame"]["output_sha256"]="f"*64
    elif tamper=="schema_bool":
        manifest["candidates"][0]["derived_frame"]["schema_version"]=True
    elif tamper=="split_kind":
        group["evidence_kind"]="byte_identical"
    elif tamper=="clip_evidence":
        group["evidence"]=["source_sha256="+"f"*64]
    elif tamper=="split_members":
        removed=group["member_stable_ids"].pop()
        manifest["dataset_analysis"]["groups"].append({
            **group,"group_id":"split.synthetic-extra",
            "member_stable_ids":[removed],"evidence_kind":"independent","evidence":[],
        })
    else:
        manifest["dataset_analysis"]["split_rule"]["version"]="collectigen.grouped-hash-v1"
    _resign_saved_draft(payload)
    path.write_text(json.dumps(payload),encoding="utf-8")
    loaded=TrainingPlanDraftStore(path)
    assert not loaded.writable and loaded.all_drafts()==()
    assert any(word in loaded.issues[0].message for word in
               ("frame","split","video","lineage","clip"))


def test_draft_comparison_reports_frame_lineage_changed_without_knowledge_change(tmp_path):
    service,plan,images,identities=_video_frame_plan(tmp_path)
    path=tmp_path/"user"/"drafts.json"
    saved=TrainingPlanDraftStore(path).save_plan(plan,"Video sibling split").draft
    record=ImageRecord(images[0])
    updated=dict(record.annotation.extra_fields["derived_frame"])
    updated["source_sha256"]="c"*64
    record.annotation.extra_fields["derived_frame"]=updated
    record.annotation.source["source_sha256"]="c"*64
    record.modified=True; record.save_sidecar(force=True)
    rebuilt=service.plan(tuple(images),plan.goal,plan.profile,identities=identities)
    changes=saved.comparison_changes(rebuilt)
    assert any("video-frame lineage" in item for item in changes)
    assert not any("different current Image Knowledge" in item for item in changes)


def test_schema_six_rejects_resigned_source_video_kind_without_frame(tmp_path):
    _image_path,_identity,_service,plan=_plan(tmp_path)
    path=tmp_path/"user"/"drafts.json"
    TrainingPlanDraftStore(path).save_plan(plan,"No video")
    payload=json.loads(path.read_text(encoding="utf-8"))
    manifest=payload["drafts"][0]["plan"]
    assert all(candidate["derived_frame"] is None for candidate in manifest["candidates"])
    manifest["dataset_analysis"]["groups"][0]["evidence_kind"]="source_video"
    _resign_saved_draft(payload)
    path.write_text(json.dumps(payload),encoding="utf-8")

    loaded=TrainingPlanDraftStore(path)
    assert not loaded.writable and loaded.all_drafts()==()
    assert "frame evidence" in loaded.issues[0].message


@pytest.mark.parametrize("phase",("frozen","candidate"))
def test_manifest_validation_cancels_mid_selection_without_mutating_caller(
    tmp_path,monkeypatch,phase,
):
    manifest=_manifest_with_candidates(tmp_path)
    before=json.loads(json.dumps(manifest))
    original=draft_module._validate_source_record
    requested={"value":False}; visited=[]

    def validate_source(record,*,frozen):
        result=original(record,frozen=frozen)
        name=str(record.get("relative_image_path") or "")
        visited.append(("frozen" if frozen else "candidate",name))
        if (
            ("frozen" if frozen else "candidate")==phase
            and name=="hero-1.png"
        ):
            requested["value"]=True
        return result

    monkeypatch.setattr(draft_module,"_validate_source_record",validate_source)

    with pytest.raises(InterruptedError,match="validation was cancelled"):
        draft_module.validate_training_plan_manifest(
            manifest,should_cancel=lambda:requested["value"],
        )

    assert manifest==before
    assert (phase,"hero-1.png") in visited
    assert (phase,"hero-2.png") not in visited


def test_manifest_validation_default_callback_retains_exact_tamper_rejection(tmp_path):
    manifest=_manifest_with_candidates(tmp_path)
    before=json.loads(json.dumps(manifest))

    assert draft_module.validate_training_plan_manifest(manifest)==manifest
    assert draft_module.validate_training_plan_manifest(
        manifest,should_cancel=lambda:False,
    )==manifest
    assert manifest==before

    tampered=json.loads(json.dumps(manifest))
    tampered["candidates"][0]["source"]["relative_image_path"]="other.png"
    unsigned=dict(tampered); unsigned.pop("plan_fingerprint")
    tampered["plan_fingerprint"]=draft_module._stable_hash(unsigned)
    with pytest.raises(TrainingPlanDraftError,match="does not match"):
        draft_module.validate_training_plan_manifest(
            tampered,should_cancel=lambda:False,
        )


def test_source_neutral_scan_cancels_before_late_private_path():
    polls=0

    def should_cancel():
        nonlocal polls
        polls+=1
        return polls>=2

    values=["safe"]*128+["C:/private/source.png"]
    with pytest.raises(InterruptedError,match="validation was cancelled"):
        draft_module._assert_source_neutral(values,should_cancel=should_cancel)
    assert polls==2


def test_training_draft_round_trip_is_source_neutral_and_resolves_exact_identity(
    tmp_path,
):
    image,identity,_service,plan=_plan(tmp_path)
    path=tmp_path/"user"/"training_plan_drafts.json"
    store=TrainingPlanDraftStore(path)

    saved=store.save_plan(plan,"Hero evaluation draft")
    raw=path.read_text(encoding="utf-8")
    loaded=TrainingPlanDraftStore(path).all_drafts()[0]

    assert saved.changed
    assert str(tmp_path) not in raw
    assert loaded.name=="Hero evaluation draft"
    assert loaded.goal.text=="Teach the hero"
    assert loaded.profile.profile_id=="collectigen.sdxl.tags-only"
    assert loaded.overrides()=={
        identity.key:CandidateOverride(
            "include","Reserve this exact image for evaluation.","validation",
        )
    }

    class Dataset:
        @staticmethod
        def path_for_identity(value):
            assert value==identity
            return image

    resolution=loaded.resolve_selection(Dataset())
    assert resolution.ready
    assert resolution.paths==(image,)
    assert resolution.identities=={image:identity}


def test_training_draft_round_trips_permission_disposition_and_rejects_tampering(
    tmp_path,
):
    _image_path,_identity,service,plan=_plan(tmp_path)
    plan=service.apply_permission_disposition(
        plan,TrainingPermissionDisposition(
            "proceed","Reviewed unknown evidence for this exact planned use.",True,
        ),
    )
    path=tmp_path/"user"/"training_plan_drafts.json"
    draft=TrainingPlanDraftStore(path).save_plan(plan,"Permission review").draft

    assert draft.permission_disposition()==plan.permission_disposition
    assert draft.permission_disposition().status=="proceed"
    assert str(tmp_path) not in path.read_text(encoding="utf-8")

    payload=json.loads(path.read_text(encoding="utf-8"))
    record=payload["drafts"][0]; manifest=record["plan"]
    manifest["permission_review"]["legal_permission_adjudicated"]=True
    unsigned=dict(manifest); unsigned.pop("plan_fingerprint")
    manifest["plan_fingerprint"]=draft_module._stable_hash(unsigned)
    unsigned_record=dict(record); unsigned_record.pop("draft_fingerprint")
    record["draft_fingerprint"]=draft_module._stable_hash(unsigned_record)
    path.write_text(json.dumps(payload),encoding="utf-8")

    loaded=TrainingPlanDraftStore(path)
    assert not loaded.writable
    assert "cannot claim" in loaded.issues[0].message


def test_training_draft_allows_reported_web_source_but_not_local_path(tmp_path):
    assert not draft_module._looks_absolute_path(
        "https://example.invalid/art/hero"
    )
    assert draft_module._looks_absolute_path(
        "https://example.invalid/?from=C:/private/source.txt"
    )
    image,identity,_service,_plan_value=_plan(tmp_path)
    record=ImageRecord(image)
    record.annotation.source["training_permission_evidence"]={
        "schema_version":1,
        "source":{
            "status":"reported",
            "value":"https://example.invalid/art/hero",
            "evidence_source":"User-reviewed web citation",
        },
    }
    record.modified=True; record.save_sidecar(force=True)
    plan=TrainingCandidateSelectionService(
        TagDatabase(tmp_path/"tags-web.json")
    ).plan(
        (image,),TrainingGoal("Teach hero"),identities={image:identity},
    )

    path=tmp_path/"user"/"web-source.json"
    saved=TrainingPlanDraftStore(path).save_plan(plan,"Web source").draft

    assert saved.plan_manifest["candidates"][0]["permission_evidence"][
        "source"
    ]["value"]=="https://example.invalid/art/hero"
    assert str(tmp_path) not in path.read_text(encoding="utf-8")


def test_training_draft_preserves_explicit_included_unavailable_candidate(tmp_path):
    image=tmp_path/"library"/"broken.png"
    image.parent.mkdir(parents=True); image.write_bytes(b"not an image")
    service=TrainingCandidateSelectionService(TagDatabase(tmp_path/"tags.json"))
    initial=service.plan((image,),TrainingGoal("Teach a concept"))
    stable_id=initial.candidates[0].stable_id
    plan=service.apply_overrides(initial,{
        stable_id:CandidateOverride(
            "include","Keep the unavailable source visible for later repair.","training",
        ),
    })

    path=tmp_path/"user"/"unavailable.json"
    saved=TrainingPlanDraftStore(path).save_plan(
        plan,"Unavailable source needs repair"
    ).draft

    candidate=saved.plan_manifest["candidates"][0]
    assert candidate["decision"]=="include"
    assert candidate["source_state"] is None
    assert candidate["source"]["kind"]=="unavailable"
    assert saved.plan_manifest["permission_review"][
        "evidence_scope_fingerprint"
    ]==plan.permission_scope_fingerprint


def test_training_draft_never_broadens_unportable_local_selection(tmp_path):
    _image_path,_identity,_service,plan=_plan(tmp_path,with_identity=False)
    path=tmp_path/"user"/"training_plan_drafts.json"
    draft=TrainingPlanDraftStore(path).save_plan(plan,"Local selection").draft

    class Dataset:
        @staticmethod
        def path_for_identity(_identity):
            raise AssertionError("Unportable scope must not be guessed")

    resolution=draft.resolve_selection(Dataset())

    assert not resolution.ready
    assert resolution.paths==()
    assert len(resolution.unresolved)==1
    assert "portable library identity" in resolution.unresolved[0]
    assert str(tmp_path) not in path.read_text(encoding="utf-8")


def test_training_draft_resolution_holds_missing_saved_library_image(tmp_path):
    image,identity,_service,plan=_plan(tmp_path)
    draft=TrainingPlanDraftStore(
        tmp_path/"user"/"drafts.json"
    ).save_plan(plan,"Missing source").draft
    image.unlink()

    class Dataset:
        @staticmethod
        def path_for_identity(value):
            assert value==identity
            return image

    resolution=draft.resolve_selection(Dataset())

    assert not resolution.ready
    assert resolution.paths==()
    assert "not a readable image file" in resolution.unresolved[0]


def test_training_draft_store_detects_stale_writer_and_keeps_recovery_copy(tmp_path):
    _image_path,_identity,_service,plan=_plan(tmp_path)
    path=tmp_path/"user"/"training_plan_drafts.json"
    first=TrainingPlanDraftStore(path)
    initial=first.save_plan(plan,"First")
    stale=TrainingPlanDraftStore(path)
    current=TrainingPlanDraftStore(path)
    updated=current.save_plan(
        plan,"Updated",draft_id=initial.draft.draft_id,
        expected_fingerprint=initial.draft.fingerprint,
    )

    with pytest.raises(TrainingPlanDraftError,match="changed after this view opened"):
        stale.save_plan(plan,"Stale new draft")

    assert updated.backup_directory is not None
    recovery=json.loads(
        (updated.backup_directory/"recovery.json").read_text(encoding="utf-8")
    )
    assert recovery["status"]=="complete"
    assert recovery["target_name"]==path.name
    assert str(tmp_path) not in json.dumps(recovery)


def test_training_draft_store_refuses_newer_schema_without_replacing_bytes(tmp_path):
    path=tmp_path/"training_plan_drafts.json"
    original=b'{"schema_version": 99, "drafts": [], "future": true}\n'
    path.write_bytes(original)
    store=TrainingPlanDraftStore(path)
    _image_path,_identity,_service,plan=_plan(tmp_path/"fixture")

    assert not store.writable
    with pytest.raises(TrainingPlanDraftError,match="newer format"):
        store.save_plan(plan,"Blocked")
    assert path.read_bytes()==original


def test_training_draft_load_rejects_source_identity_field_that_could_leak_path(
    tmp_path,
):
    _image_path,_identity,_service,plan=_plan(tmp_path)
    path=tmp_path/"user"/"training_plan_drafts.json"
    TrainingPlanDraftStore(path).save_plan(plan,"Safe")
    payload=json.loads(path.read_text(encoding="utf-8"))
    payload["drafts"][0]["plan"]["selection_scope"]["frozen_selection"][0][
        "absolute_path"
    ]="C:/private/example.png"
    path.write_text(json.dumps(payload),encoding="utf-8")

    loaded=TrainingPlanDraftStore(path)

    assert loaded.all_drafts()==()
    assert not loaded.writable
    assert "unsupported fields" in loaded.issues[0].message


def test_training_draft_load_rejects_resigned_mismatched_candidate_topology(
    tmp_path,
):
    _image_path,_identity,_service,plan=_plan(tmp_path)
    path=tmp_path/"user"/"training_plan_drafts.json"
    TrainingPlanDraftStore(path).save_plan(plan,"Safe")
    payload=json.loads(path.read_text(encoding="utf-8"))
    record=payload["drafts"][0]
    manifest=record["plan"]
    frozen=manifest["selection_scope"]["frozen_selection"][0]
    frozen["relative_image_path"]="different.png"
    manifest["selection_scope"]["scope_fingerprint"]=draft_module._stable_hash(
        manifest["selection_scope"]["frozen_selection"]
    )
    unsigned=dict(manifest); unsigned.pop("plan_fingerprint")
    manifest["plan_fingerprint"]=draft_module._stable_hash(unsigned)
    unsigned_record=dict(record); unsigned_record.pop("draft_fingerprint")
    record["draft_fingerprint"]=draft_module._stable_hash(unsigned_record)
    path.write_text(json.dumps(payload),encoding="utf-8")

    loaded=TrainingPlanDraftStore(path)

    assert loaded.all_drafts()==()
    assert "ordered library selection" in loaded.issues[0].message


def test_training_draft_load_rejects_absolute_path_outside_identity_fields(
    tmp_path,
):
    _image_path,_identity,_service,plan=_plan(tmp_path)
    path=tmp_path/"user"/"training_plan_drafts.json"
    TrainingPlanDraftStore(path).save_plan(plan,"Safe")
    payload=json.loads(path.read_text(encoding="utf-8"))
    record=payload["drafts"][0]
    manifest=record["plan"]
    manifest["selection_scope"]["source_label"]="Imported from C:/private/images"
    unsigned=dict(manifest); unsigned.pop("plan_fingerprint")
    manifest["plan_fingerprint"]=draft_module._stable_hash(unsigned)
    unsigned_record=dict(record); unsigned_record.pop("draft_fingerprint")
    record["draft_fingerprint"]=draft_module._stable_hash(unsigned_record)
    path.write_text(json.dumps(payload),encoding="utf-8")

    loaded=TrainingPlanDraftStore(path)

    assert loaded.all_drafts()==()
    assert "machine-local absolute path" in loaded.issues[0].message


def test_training_draft_load_rejects_resigned_invalid_goal_and_profile(tmp_path):
    _image_path,_identity,_service,plan=_plan(tmp_path)
    path=tmp_path/"user"/"training_plan_drafts.json"
    TrainingPlanDraftStore(path).save_plan(plan,"Safe")
    payload=json.loads(path.read_text(encoding="utf-8"))
    record=payload["drafts"][0]
    manifest=record["plan"]
    manifest["goal"]["kind"]="unknown"
    manifest["profile"]["version"]="not-a-version"
    unsigned=dict(manifest); unsigned.pop("plan_fingerprint")
    manifest["plan_fingerprint"]=draft_module._stable_hash(unsigned)
    unsigned_record=dict(record); unsigned_record.pop("draft_fingerprint")
    record["draft_fingerprint"]=draft_module._stable_hash(unsigned_record)
    path.write_text(json.dumps(payload),encoding="utf-8")

    loaded=TrainingPlanDraftStore(path)

    assert loaded.all_drafts()==()
    assert "training goal type" in loaded.issues[0].message


def test_training_draft_failed_readback_restores_exact_previous_store(
    tmp_path,monkeypatch,
):
    _image_path,_identity,_service,plan=_plan(tmp_path)
    path=tmp_path/"user"/"training_plan_drafts.json"
    store=TrainingPlanDraftStore(path)
    first=store.save_plan(plan,"First")
    previous=path.read_bytes()
    original=store._atomic_json

    def corrupt_target(target,payload):
        original(target,payload)
        if target==path:
            target.write_text("{}",encoding="utf-8")

    monkeypatch.setattr(store,"_atomic_json",corrupt_target)
    with pytest.raises(TrainingPlanDraftError,match="read-back"):
        store.save_plan(
            plan,"Updated",draft_id=first.draft.draft_id,
            expected_fingerprint=first.draft.fingerprint,
        )

    assert path.read_bytes()==previous
    assert TrainingPlanDraftStore(path).all_drafts()[0].name=="First"


def test_apply_overrides_updates_and_removes_user_decision_without_source_reread(
    tmp_path,monkeypatch,
):
    _image_path,identity,service,plan=_plan(tmp_path)
    monkeypatch.setattr(
        service,"_inspect_image",
        lambda _path:(_ for _ in ()).throw(AssertionError("must not reread")),
    )

    excluded=service.apply_overrides(plan,{
        identity.key:CandidateOverride(
            "exclude","Remove the near-identical pose from this draft.","training",
        )
    })
    restored=service.apply_overrides(excluded,{})

    assert excluded.candidates[0].decision=="exclude"
    assert excluded.candidates[0].decision_reason.startswith("Remove the")
    assert excluded.candidates[0].user_override
    assert restored.candidates[0].decision=="include"
    assert restored.candidates[0].role=="training"
    assert not restored.candidates[0].user_override
    assert excluded.permission_disposition.evidence_scope_fingerprint==(
        excluded.permission_scope_fingerprint
    )
    TrainingPlanDraftStore(
        tmp_path/"user"/"pending-after-override.json"
    ).save_plan(excluded,"Pending permission review")
    assert (
        excluded.to_manifest_dict()["plan_fingerprint"]
        !=restored.to_manifest_dict()["plan_fingerprint"]
    )


def test_rebuilt_draft_names_changed_current_source_evidence(tmp_path):
    image,identity,service,plan=_plan(tmp_path)
    plan=service.apply_permission_disposition(
        plan,TrainingPermissionDisposition(
            "proceed","Reviewed this exact source for the planned use.",True,
        ),
    )
    draft=TrainingPlanDraftStore(
        tmp_path/"user"/"drafts.json"
    ).save_plan(plan,"Source comparison").draft
    Image.new("RGB",(1024,1024),"white").save(image)

    rebuilt=service.plan(
        (image,),draft.goal,draft.profile,identities={image:identity},
        overrides=draft.overrides(),source_label="Explicit Dataset selection",
        permission_disposition=draft.permission_disposition(),
    )

    changes=draft.comparison_changes(rebuilt)
    assert changes==(
        "The source and permission evidence scope or disposition changed.",
        "personal:hero.png has different current source-file evidence.",
    )
    assert rebuilt.permission_disposition.status=="pending"
    assert not rebuilt.permission_ready
    assert "permission_scope_changed" in {issue.code for issue in rebuilt.issues}


def test_training_draft_loads_previous_plan_schema_without_inventing_analysis(
    tmp_path,
):
    _image_path,_identity,_service,plan=_plan(tmp_path)
    path=tmp_path/"user"/"drafts.json"
    TrainingPlanDraftStore(path).save_plan(plan,"Legacy compatible")
    payload=json.loads(path.read_text(encoding="utf-8"))
    record=payload["drafts"][0]; manifest=record["plan"]
    manifest["schema_version"]=1
    manifest.pop("dataset_analysis",None)
    manifest.pop("permission_review",None)
    for candidate in manifest["candidates"]:
        candidate.pop("recommendation",None)
        candidate.pop("split_group",None)
        candidate.pop("permission_evidence",None)
        candidate.pop("derived_frame",None)
    unsigned=dict(manifest); unsigned.pop("plan_fingerprint")
    manifest["plan_fingerprint"]=draft_module._stable_hash(unsigned)
    unsigned_record=dict(record); unsigned_record.pop("draft_fingerprint")
    record["draft_fingerprint"]=draft_module._stable_hash(unsigned_record)
    path.write_text(json.dumps(payload),encoding="utf-8")

    loaded=TrainingPlanDraftStore(path)

    assert loaded.writable
    assert loaded.all_drafts()[0].plan_manifest["schema_version"]==1
    assert "dataset_analysis" not in loaded.all_drafts()[0].plan_manifest
    assert "permission_review" not in loaded.all_drafts()[0].plan_manifest
    assert "derived_frame" not in loaded.all_drafts()[0].plan_manifest["candidates"][0]


def test_training_draft_loads_schema_two_without_inventing_permission_review(
    tmp_path,
):
    _image_path,_identity,_service,plan=_plan(tmp_path)
    path=tmp_path/"user"/"drafts-v2.json"
    TrainingPlanDraftStore(path).save_plan(plan,"Schema two compatible")
    payload=json.loads(path.read_text(encoding="utf-8"))
    record=payload["drafts"][0]; manifest=record["plan"]
    manifest["schema_version"]=2
    manifest.pop("permission_review",None)
    for candidate in manifest["candidates"]:
        candidate.pop("permission_evidence",None)
        candidate.pop("derived_frame",None)
    unsigned=dict(manifest); unsigned.pop("plan_fingerprint")
    manifest["plan_fingerprint"]=draft_module._stable_hash(unsigned)
    unsigned_record=dict(record); unsigned_record.pop("draft_fingerprint")
    record["draft_fingerprint"]=draft_module._stable_hash(unsigned_record)
    path.write_text(json.dumps(payload),encoding="utf-8")

    loaded=TrainingPlanDraftStore(path)

    assert loaded.writable
    assert loaded.all_drafts()[0].plan_manifest["schema_version"]==2
    assert "permission_review" not in loaded.all_drafts()[0].plan_manifest
    assert "derived_frame" not in loaded.all_drafts()[0].plan_manifest["candidates"][0]


def test_schema_five_frame_free_manifest_reloads_exactly_and_detects_new_frame(tmp_path):
    from hashlib import sha256

    image,identity,service,plan=_plan(tmp_path)
    path=tmp_path/"user"/"drafts-v5.json"
    TrainingPlanDraftStore(path).save_plan(plan,"Schema five compatible")
    payload=json.loads(path.read_text(encoding="utf-8"))
    manifest=payload["drafts"][0]["plan"]
    manifest["schema_version"]=5
    for candidate in manifest["candidates"]:
        candidate.pop("derived_frame")
    _resign_saved_draft(payload)
    path.write_text(json.dumps(payload),encoding="utf-8")

    loaded=TrainingPlanDraftStore(path)
    assert loaded.writable
    saved=loaded.all_drafts()[0]
    assert saved.plan_manifest==manifest
    assert "derived_frame" not in saved.plan_manifest["candidates"][0]
    assert saved.plan_manifest["candidates"][0]["role"]=="validation"

    record=ImageRecord(image)
    source_sha="a"*64
    reference=DerivedFrameReference(
        "synthetic-clip",source_sha,"video:0",0,0,
        "synthetic-decoder","b"*64,sha256(image.read_bytes()).hexdigest())
    record.annotation.extra_fields["derived_frame"]=reference.to_dict()
    record.annotation.source.update({"kind":"verified_video_frame",
        "source_asset_id":"synthetic-clip","source_sha256":source_sha})
    record.modified=True; record.save_sidecar(force=True)
    rebuilt=service.plan((image,),plan.goal,plan.profile,identities={image:identity},
                         overrides={identity.key:CandidateOverride(
                             "include","Reserve this exact image for evaluation.","validation")},
                         source_label="Explicit Dataset selection")
    assert any("video-frame lineage" in change
               for change in saved.comparison_changes(rebuilt))


def test_training_draft_rejects_resigned_split_group_membership_mismatch(tmp_path):
    _image_path,_identity,_service,plan=_plan(tmp_path)
    path=tmp_path/"user"/"drafts.json"
    TrainingPlanDraftStore(path).save_plan(plan,"Safe grouped plan")
    payload=json.loads(path.read_text(encoding="utf-8"))
    record=payload["drafts"][0]; manifest=record["plan"]
    manifest["dataset_analysis"]["groups"][0]["member_stable_ids"]=[
        "personal:not-in-scope.png"
    ]
    unsigned=dict(manifest); unsigned.pop("plan_fingerprint")
    manifest["plan_fingerprint"]=draft_module._stable_hash(unsigned)
    unsigned_record=dict(record); unsigned_record.pop("draft_fingerprint")
    record["draft_fingerprint"]=draft_module._stable_hash(unsigned_record)
    path.write_text(json.dumps(payload),encoding="utf-8")

    loaded=TrainingPlanDraftStore(path)

    assert not loaded.writable
    assert "invalid members" in loaded.issues[0].message
