from __future__ import annotations

import hashlib
import json
import pytest
from io import BytesIO

from PIL import Image

from core.export_profile import ExportProfile, export_profile_by_id
from core.federated_dataset import LibraryImageIdentity
from core.image_record import ImageRecord
from core.tag_database import TagDatabase
from core.training_candidate_selection import (
    CandidateOverride,
    TrainingCandidateSelectionService,
    TrainingGoal,
    TrainingPermissionDisposition,
)
import core.training_candidate_selection as selection_module
import core.training_dataset_analysis as analysis_module


def _image(path, tags=("solo",), *, size=(1024, 1024), mode="RGB"):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new(mode, size, 0).save(path)
    record = ImageRecord(path)
    record.annotation.sdxl_tags = list(tags)
    record.modified = True
    record.save_sidecar(force=True)
    return path


def _service(tmp_path):
    return TrainingCandidateSelectionService(TagDatabase(tmp_path / "tags.json"))


def _video_frame(path,index,clip_sha="a"*64):
    from core.video_generation import DerivedFrameReference
    _image(path,("hero",),size=(768+index,768))
    record=ImageRecord(path)
    reference=DerivedFrameReference("synthetic-video-"+clip_sha,clip_sha,"0",index,index,
        "synthetic-decoder-v1","b"*64,hashlib.sha256(path.read_bytes()).hexdigest())
    record.annotation.source={"kind":"verified_video_frame",
        "source_asset_id":reference.source_asset_id,"source_sha256":reference.source_sha256}
    record.annotation.extra_fields["derived_frame"]=reference.to_dict()
    record.modified=True; record.save_sidecar(force=True)
    return path


def test_source_video_siblings_with_different_frame_hashes_share_one_split(tmp_path):
    images=tuple(_video_frame(tmp_path/f"frame-{index}.png",index) for index in range(12))
    assert len({hashlib.sha256(path.read_bytes()).hexdigest() for path in images})==12
    plan=_service(tmp_path).plan(images,TrainingGoal("Teach hero"))
    assert len(plan.analysis.groups)==1
    assert plan.analysis.groups[0].evidence_kind=="source_video"
    assert {candidate.role for candidate in plan.candidates}=={"training"}


def test_video_groups_are_transitive_across_byte_copies_and_deterministic(tmp_path):
    first=_video_frame(tmp_path/"first.png",0,"a"*64)
    sibling=_video_frame(tmp_path/"sibling.png",1,"a"*64)
    bridge=_video_frame(tmp_path/"bridge.png",0,"c"*64)
    other_sibling=_video_frame(tmp_path/"other-sibling.png",2,"c"*64)
    copy=_image(tmp_path/"copy.png",("hero",),size=(768,768))
    separate=_video_frame(tmp_path/"separate.png",3,"d"*64)
    images=(first,sibling,bridge,other_sibling,copy,separate)
    identities={image:LibraryImageIdentity("personal",image.name) for image in images}
    service=_service(tmp_path)
    plan=service.plan(images,TrainingGoal("Teach hero"),identities=identities)
    reordered=service.plan(tuple(reversed(images)),TrainingGoal("Teach hero"),identities=identities)
    assert plan.analysis.groups==reordered.analysis.groups
    assert sorted(len(group.member_stable_ids) for group in plan.analysis.groups)==[1,5]
    assert all(group.evidence_kind=="source_video" for group in plan.analysis.groups)
    large=next(group for group in plan.analysis.groups if len(group.member_stable_ids)==5)
    assert large.evidence==("source_sha256="+"a"*64,"source_sha256="+"c"*64)


@pytest.mark.parametrize("mutation",["missing","null","schema","future","bool_version","stale","source","kind"])
def test_invalid_declared_frame_lineage_blocks_review_even_after_override(tmp_path,mutation):
    image=_video_frame(tmp_path/"frame.png",0)
    record=ImageRecord(image)
    raw=record.annotation.extra_fields["derived_frame"]
    if mutation=="missing": del record.annotation.extra_fields["derived_frame"]
    elif mutation=="null": record.annotation.extra_fields["derived_frame"]=None
    elif mutation=="schema": raw["schema_id"]="unrecognized"
    elif mutation=="future": raw["schema_version"]=2
    elif mutation=="bool_version": raw["schema_version"]=True
    elif mutation=="stale": raw["output_sha256"]="f"*64
    elif mutation=="source": record.annotation.source["source_sha256"]="f"*64
    elif mutation=="kind": record.annotation.source["kind"]="unknown"
    record.modified=True; record.save_sidecar(force=True)
    identity=LibraryImageIdentity("personal","frame.png")
    plan=_service(tmp_path).plan((image,),TrainingGoal("Teach hero"),identities={image:identity},
        overrides={identity.key:CandidateOverride("include","Explicit test override.","training")})
    assert not plan.ready
    assert plan.candidates[0].derived_frame is None
    assert "derived_frame_lineage_invalid" in {issue.code for issue in plan.candidates[0].blocking}


def test_video_group_override_is_visible_without_rewriting_user_roles(tmp_path):
    images=tuple(_video_frame(tmp_path/f"frame-{index}.png",index) for index in range(2))
    identities={image:LibraryImageIdentity("personal",image.name) for image in images}
    plan=_service(tmp_path).plan(images,TrainingGoal("Teach hero"),identities=identities,
        overrides={identities[images[1]].key:CandidateOverride("include","Deliberate test split.","validation")})
    assert {candidate.role for candidate in plan.candidates}=={"training","validation"}
    assert "split_group_override" in {finding.code for finding in plan.analysis.findings}


def _reported(value: str,source: str="User-reviewed source record"):
    return {"status":"reported","value":value,"evidence_source":source}


def test_permission_evidence_is_explicit_separate_and_bound_to_exact_scope(tmp_path):
    image=_image(tmp_path/"library"/"reported.png",("hero",))
    record=ImageRecord(image)
    record.annotation.standard_metadata={
        "Copyright":"Must not be inferred as training permission",
    }
    record.annotation.source["training_permission_evidence"]={
        "schema_version":1,
        "creator":_reported("Example Creator"),
        "source":_reported("https://example.invalid/art/42"),
        "license":_reported("Example License"),
        "consent_or_use_restrictions":_reported("Non-commercial training only"),
        "real_person_or_privacy":{"status":"unknown","value":"","evidence_source":""},
    }
    record.modified=True; record.save_sidecar(force=True)

    service=_service(tmp_path)
    plan=service.plan((image,),TrainingGoal("Teach hero"))
    evidence=plan.candidates[0].permission_evidence

    assert evidence.creator.value=="Example Creator"
    assert evidence.source.value=="https://example.invalid/art/42"
    assert evidence.real_person_or_privacy.status=="unknown"
    assert "Copyright" not in json.dumps(evidence.to_dict())
    assert plan.permission_unknown_count==1
    assert not plan.permission_ready
    assert plan.permission_disposition.evidence_scope_fingerprint==(
        plan.permission_scope_fingerprint
    )

    unacknowledged=service.apply_permission_disposition(
        plan,TrainingPermissionDisposition(
            "proceed","Reviewed for this exact non-commercial plan.",False,
        ),
    )
    assert not unacknowledged.permission_ready
    assert "permission_unknown_acknowledgement_required" in {
        issue.code for issue in unacknowledged.issues
    }

    reviewed=service.apply_permission_disposition(
        unacknowledged,TrainingPermissionDisposition(
            "proceed","Reviewed for this exact non-commercial plan.",True,
        ),
    )
    assert reviewed.permission_ready
    manifest=reviewed.to_manifest_dict()
    assert manifest["permission_review"]["legal_permission_adjudicated"] is False
    assert manifest["permission_review"]["evidence_scope_fingerprint"]==(
        reviewed.permission_scope_fingerprint
    )

    changed=service.apply_overrides(reviewed,{
        reviewed.candidates[0].stable_id:CandidateOverride(
            "exclude","Remove this image from the package scope.","training",
        ),
    })
    assert changed.permission_disposition.status=="pending"
    assert not changed.permission_ready
    assert "permission_scope_changed" in {issue.code for issue in changed.issues}


def test_machine_local_permission_evidence_remains_unknown(tmp_path):
    image=_image(tmp_path/"library"/"local.png")
    record=ImageRecord(image)
    record.annotation.source["training_permission_evidence"]={
        "schema_version":1,
        "creator":_reported("C:/private/creator.txt"),
        "source":_reported("https://example.invalid/?from=C:/private/source.txt"),
    }
    record.modified=True; record.save_sidecar(force=True)

    plan=_service(tmp_path).plan((image,),TrainingGoal("Teach solo"))

    assert plan.candidates[0].permission_evidence.creator.status=="unknown"
    assert plan.candidates[0].permission_evidence.source.status=="unknown"
    assert "permission_evidence_invalid" in {
        issue.code for issue in plan.candidates[0].issues
    }
    assert str(tmp_path) not in json.dumps(plan.to_manifest_dict())


def test_candidate_plan_freezes_explicit_order_deduplicates_and_uses_stable_identity(
    tmp_path,
):
    first = _image(tmp_path / "library" / "first.png", ("hero", "solo"))
    second = _image(tmp_path / "library" / "second.png", ("hero", "outdoors"))
    identities = {
        first: LibraryImageIdentity("personal", "first.png"),
        second: LibraryImageIdentity("personal", "second.png"),
    }

    plan = _service(tmp_path).plan(
        (second, first, second),
        TrainingGoal("Teach the hero character", kind="character"),
        export_profile_by_id("collectigen.sdxl.tags-only"),
        identities=identities,
        source_label="Selected Dataset images",
    )

    assert [candidate.stable_id for candidate in plan.candidates] == [
        "personal:second.png",
        "personal:first.png",
    ]
    assert plan.ready
    manifest = plan.to_manifest_dict()
    assert manifest["selection_scope"]["source_label"] == "Selected Dataset images"
    assert manifest["selection_scope"]["candidate_count"] == 2
    assert manifest["profile_provenance"]["profile_id"] == "collectigen.sdxl.tags-only"
    assert all("D:\\" not in str(item["source"]) for item in manifest["candidates"])
    assert manifest["plan_fingerprint"] == plan.to_manifest_dict()["plan_fingerprint"]


def test_candidate_plan_reports_actual_pixels_and_loss_aware_conversion(tmp_path):
    image = _image(
        tmp_path / "library" / "transparent.png",
        ("product",),
        size=(320, 900),
        mode="RGBA",
    )

    plan = _service(tmp_path).plan(
        (image,), TrainingGoal("Teach this product")
    )
    candidate = plan.candidates[0]

    assert candidate.evidence is not None
    assert (candidate.evidence.width, candidate.evidence.height) == (320, 900)
    assert candidate.evidence.format == "PNG"
    assert candidate.evidence.has_alpha
    assert "preserve_or_flatten_alpha" in candidate.evidence.conversion_requirements
    assert {issue.code for issue in candidate.issues} >= {
        "conversion_review",
        "low_resolution",
        "portable_identity_unavailable",
    }


def test_candidate_reuses_one_exact_projection_for_caption_and_readiness(
    tmp_path,monkeypatch,
):
    image=_image(tmp_path/"library"/"projection.png",("hero","blue eyes"))
    service=_service(tmp_path)
    profile=ExportProfile(apply_automation_rules=False)
    record=ImageRecord(image)
    expected_projection=profile.project(
        record.annotation,service.characters,service.knowledge,
    )
    expected_readiness=service.readiness.assess_record(
        record,profile,include_metadata=False,include_output_health=True,
    )
    original=profile.project
    calls=[]

    def counted(*args,**kwargs):
        calls.append((args,kwargs))
        return original(*args,**kwargs)

    monkeypatch.setattr(profile,"project",counted)
    candidate=service.plan(
        (image,),TrainingGoal("Teach hero blue eyes"),profile,
    ).candidates[0]

    assert len(calls)==1
    assert candidate.caption==expected_projection.render(profile.separator)
    assert candidate.projection_decisions==tuple(
        decision.to_dict() for decision in expected_projection.decisions
    )
    assert {
        issue.code for issue in candidate.issues if issue.code.startswith("profile_")
    }=={
        f"profile_{issue.code}" for issue in expected_readiness.issues
    }
    assert expected_readiness.export_preview==candidate.caption


def test_candidate_projection_is_recomputed_for_changed_request_inputs(
    tmp_path,monkeypatch,
):
    knowledge=TagDatabase(tmp_path/"tags.json")
    canonical=knowledge.add_known_tag("blue striped shirt",category="clothing")
    canonical.aliases=["azure striped shirt"]
    knowledge._rebuild_lookup(); knowledge.save()
    service=TrainingCandidateSelectionService(knowledge)
    image=_image(tmp_path/"library"/"changing.png",("azure striped shirt",))
    profile=ExportProfile(apply_automation_rules=False)
    original=profile.project
    calls=[]

    def counted(*args,**kwargs):
        calls.append((args,kwargs))
        return original(*args,**kwargs)

    monkeypatch.setattr(profile,"project",counted)
    goal=TrainingGoal("Teach striped shirt")
    first=service.plan((image,),goal,profile).candidates[0]

    record=ImageRecord(image)
    record.annotation.sdxl_tags=["different source fact"]
    record.modified=True; record.save_sidecar(force=True)
    source_changed=service.plan((image,),goal,profile).candidates[0]

    record=ImageRecord(image)
    record.annotation.sdxl_tags=["azure striped shirt"]
    record.modified=True; record.save_sidecar(force=True)
    canonical.aliases=[]
    knowledge._rebuild_lookup(); knowledge.save()
    knowledge_changed=service.plan((image,),goal,profile).candidates[0]

    canonical.aliases=["azure striped shirt"]
    knowledge._rebuild_lookup(); knowledge.save()
    profile.include_sdxl=False
    profile_changed=service.plan((image,),goal,profile).candidates[0]

    assert len(calls)==4
    assert first.caption=="blue striped shirt"
    assert source_changed.caption=="different source fact"
    assert knowledge_changed.caption=="azure striped shirt"
    assert profile_changed.caption==""


def test_candidate_plan_blocks_blank_goal_without_using_quality_score(tmp_path):
    image = _image(tmp_path / "library" / "sample.png")

    plan = _service(tmp_path).plan((image,), TrainingGoal(""))
    payload = plan.to_manifest_dict()

    assert not plan.ready
    assert [issue.code for issue in plan.issues] == ["goal_required"]
    assert "score" not in payload
    assert all("score" not in candidate for candidate in payload["candidates"])


def test_candidate_plan_blocks_undecodable_and_empty_profile_output(tmp_path):
    broken = tmp_path / "broken.png"
    broken.write_bytes(b"not an image")
    empty = _image(tmp_path / "empty.png", ())
    profile = ExportProfile(
        include_sdxl=False,
        include_plain_language=False,
        apply_automation_rules=False,
    )

    plan = _service(tmp_path).plan(
        (broken, empty), TrainingGoal("Teach a concept"), profile
    )

    assert [candidate.decision for candidate in plan.candidates] == [
        "exclude",
        "exclude",
    ]
    assert "source_unavailable" in {
        issue.code for issue in plan.candidates[0].issues
    }
    assert "profile_empty_export" in {
        issue.code for issue in plan.candidates[1].issues
    }
    assert not plan.ready
    serialized = json.dumps(plan.to_manifest_dict())
    assert str(tmp_path) not in serialized


def test_candidate_plan_groups_only_byte_identical_images(tmp_path):
    first = _image(tmp_path / "a" / "copy.png", ("concept",))
    second = tmp_path / "b" / "copy.png"
    second.parent.mkdir()
    second.write_bytes(first.read_bytes())
    record = ImageRecord(second)
    record.annotation.sdxl_tags = ["concept"]
    record.modified = True
    record.save_sidecar(force=True)

    plan = _service(tmp_path).plan(
        (first, second), TrainingGoal("Teach the concept")
    )

    assert plan.candidates[0].exact_duplicate_group.startswith("exact:")
    assert (
        plan.candidates[0].exact_duplicate_group
        == plan.candidates[1].exact_duplicate_group
    )
    assert all(
        "exact_duplicate" in {issue.code for issue in candidate.issues}
        for candidate in plan.candidates
    )
    assert len({candidate.role for candidate in plan.candidates})==1
    assert len({candidate.split_group for candidate in plan.candidates})==1


def test_candidate_plan_assigns_deterministic_grouped_roles_and_records_rule(tmp_path):
    images=[]; identities={}
    for index in range(12):
        path=tmp_path/"library"/f"image-{index:02}.png"
        path.parent.mkdir(parents=True,exist_ok=True)
        Image.new("RGB",(768+index,768),(index,0,0)).save(path)
        record=ImageRecord(path)
        record.annotation.sdxl_tags=["hero",f"pose_{index:02}"]
        record.modified=True; record.save_sidecar(force=True)
        images.append(path)
        identities[path]=LibraryImageIdentity("personal",path.name)
    service=_service(tmp_path)

    first=service.plan(
        images,TrainingGoal("Teach hero"),identities=identities,
    )
    reordered=service.plan(
        tuple(reversed(images)),TrainingGoal("Teach hero"),identities=identities,
    )

    first_roles={item.stable_id:item.role for item in first.candidates}
    reordered_roles={item.stable_id:item.role for item in reordered.candidates}
    assert first_roles==reordered_roles
    assert set(first_roles.values())=={"training","validation","holdout"}
    assert first.analysis is not None
    assert first.analysis.split_seed==reordered.analysis.split_seed
    manifest=first.to_manifest_dict()
    assert manifest["schema_version"]==6
    assert manifest["dataset_analysis"]["split_rule"]["version"].startswith(
        "collectigen.grouped-hash"
    )
    assert sum(manifest["counts"][role] for role in (
        "training","validation","holdout",
    ))==12


def test_group_weighted_assignment_keeps_large_exact_group_in_training():
    grouped={"exact:large":[object() for _index in range(100)]}
    grouped.update({f"independent:{index}":[object()] for index in range(9)})

    roles=analysis_module._assign_roles(grouped,"0"*24)
    counts={role:0 for role in ("training","validation","holdout")}
    for key,members in grouped.items():
        counts[roles[key]]+=len(members)

    assert roles["exact:large"]=="training"
    assert counts["training"]==100
    assert counts["validation"]+counts["holdout"]==9


def test_small_candidate_plan_does_not_invent_independent_evaluation_set(tmp_path):
    images=[]
    for index,color in enumerate(("red","green","blue","yellow")):
        path=_image(tmp_path/f"{index}.png",("concept",),size=(768+index,768))
        Image.new("RGB",(768+index,768),color).save(path)
        images.append(path)

    plan=_service(tmp_path).plan(images,TrainingGoal("Teach concept"))

    assert {candidate.role for candidate in plan.candidates}=={"training"}
    assert "independent_split_groups_limited" in {
        finding.code for finding in plan.analysis.findings
    }
    assert any("Perceptual similarity was not run" in item for item in plan.analysis.limitations)


def test_explicit_override_can_split_exact_group_but_records_leakage_caution(tmp_path):
    first=_image(tmp_path/"library"/"first.png",("concept",))
    second=tmp_path/"library"/"second.png"
    second.write_bytes(first.read_bytes())
    second_record=ImageRecord(second)
    second_record.annotation.sdxl_tags=["concept"]
    second_record.modified=True; second_record.save_sidecar(force=True)
    identities={
        first:LibraryImageIdentity("personal","first.png"),
        second:LibraryImageIdentity("personal","second.png"),
    }

    plan=_service(tmp_path).plan(
        (first,second),TrainingGoal("Teach concept"),identities=identities,
        overrides={
            identities[second].key:CandidateOverride(
                "include","Deliberately reserve this exact copy for evaluation.",
                "validation",
            )
        },
    )

    assert {candidate.role for candidate in plan.candidates}=={
        "training","validation",
    }
    warning=next(
        finding for finding in plan.analysis.findings
        if finding.code=="split_group_override"
    )
    assert warning.level=="caution"
    assert set(warning.stable_ids)==set(identity.key for identity in identities.values())


def test_dataset_findings_name_measured_dimensions_without_quality_score(tmp_path):
    images=[]
    for index,color in enumerate(("red","green","blue","yellow","purple")):
        path=_image(
            tmp_path/f"sample-{index}.png",("hero","same_background"),
            size=(640+index,896),
        )
        Image.new("RGB",(640+index,896),color).save(path)
        images.append(path)

    plan=_service(tmp_path).plan(images,TrainingGoal("Teach hero"))
    payload=plan.to_manifest_dict()["dataset_analysis"]
    categories={finding["category"] for finding in payload["findings"]}

    assert {"Split integrity","Balance","Diversity","Correlation"}<=categories
    assert '"score":' not in json.dumps(payload).casefold()
    correlation=next(
        finding for finding in payload["findings"]
        if finding["category"]=="Correlation"
    )
    assert correlation["affected_count"]==5
    assert correlation["denominator"]==5
    assert "not proof" in correlation["reason"]


def test_apply_overrides_recomputes_effective_dataset_evidence(tmp_path):
    images=[]; identities={}
    for index,color in enumerate(("red","green","blue","yellow","purple")):
        path=tmp_path/"library"/f"image-{index}.png"
        path.parent.mkdir(parents=True,exist_ok=True)
        Image.new("RGB",(700+index,800),color).save(path)
        record=ImageRecord(path)
        record.annotation.sdxl_tags=["hero",f"pose_{index}"]
        record.modified=True; record.save_sidecar(force=True)
        images.append(path); identities[path]=LibraryImageIdentity("personal",path.name)
    service=_service(tmp_path)
    plan=service.plan(images,TrainingGoal("Teach hero"),identities=identities)
    removed=identities[images[-1]].key

    adjusted=service.apply_overrides(plan,{
        removed:CandidateOverride("exclude","Remove this pose from the current plan.")
    })
    restored=service.apply_overrides(adjusted,{})

    diversity=next(
        item for item in adjusted.analysis.findings
        if item.code=="caption_projection_diversity"
    )
    assert diversity.denominator==4
    assert all(
        removed not in finding.stable_ids
        for finding in adjusted.analysis.findings
    )
    assert restored.analysis==plan.analysis


def test_caption_term_analysis_is_bounded_and_reports_omitted_terms():
    caption=" ".join(f"token{index}" for index in range(600))
    candidate=type("Candidate",(),{
        "stable_id":"library:image.png","decision":"include","role":"training",
        "blocking":(),"exact_duplicate_group":"","caption":caption,
        "caption_sha256":hashlib.sha256(caption.encode()).hexdigest(),
        "evidence":None,"issues":(),
    })()

    analysis=analysis_module.analyze_training_candidates(
        (candidate,),goal={"text":"Teach bounded analysis"},
        scope_fingerprint="scope",profile_provenance={"profile_id":"test"},
    )

    assert any("bounded to 256 tokens" in item for item in analysis.limitations)


def test_candidate_override_requires_reason_and_is_recorded(tmp_path):
    image = _image(tmp_path / "library" / "hero.png", ("hero",))
    identity = LibraryImageIdentity("personal", "hero.png")
    service = _service(tmp_path)

    invalid = service.plan(
        (image,),
        TrainingGoal("Teach hero"),
        identities={image: identity},
        overrides={identity.key: CandidateOverride("exclude", "")},
    )
    valid = service.plan(
        (image,),
        TrainingGoal("Teach hero"),
        identities={image: identity},
        overrides={
            identity.key: CandidateOverride(
                "exclude", "Reserved as a later validation example."
            )
        },
    )

    assert "override_reason_required" in {
        issue.code for issue in invalid.candidates[0].issues
    }
    assert not invalid.ready
    assert valid.candidates[0].decision == "exclude"
    assert valid.candidates[0].user_override
    assert valid.candidates[0].decision_reason == (
        "Reserved as a later validation example."
    )
    assert not valid.ready


def test_candidate_override_accepts_named_role_and_rejects_unknown_role(tmp_path):
    image = _image(tmp_path / "library" / "hero.png", ("hero",))
    identity = LibraryImageIdentity("personal", "hero.png")
    service = _service(tmp_path)

    validation = service.plan(
        (image,),
        TrainingGoal("Teach hero"),
        identities={image: identity},
        overrides={
            identity.key: CandidateOverride(
                "include", "Keep one independent check image.", "validation"
            )
        },
    )
    invalid = service.plan(
        (image,),
        TrainingGoal("Teach hero"),
        identities={image: identity},
        overrides={
            identity.key: CandidateOverride("include", "Custom split.", "other")
        },
    )

    assert validation.candidates[0].role == "validation"
    assert not validation.ready
    assert "invalid_override_role" in {
        issue.code for issue in invalid.candidates[0].issues
    }
    assert not invalid.ready


def test_candidate_plan_cancellation_preserves_exact_unprocessed_scope(tmp_path):
    first = _image(tmp_path / "first.png", ("concept",))
    second = _image(tmp_path / "second.png", ("concept",))
    checks = iter((False, True))

    plan = _service(tmp_path).plan(
        (first, second),
        TrainingGoal("Teach concept"),
        should_cancel=lambda: next(checks),
    )

    assert plan.cancelled
    assert [candidate.image for candidate in plan.candidates] == [first.resolve()]
    assert plan.not_processed == (second.resolve(),)
    assert plan.to_manifest_dict()["selection_scope"]["candidate_count"] == 2
    assert plan.to_manifest_dict()["selection_scope"]["processed_count"] == 1
    assert len(plan.to_manifest_dict()["selection_scope"]["not_processed"]) == 1
    assert not plan.ready


def test_cancelled_scope_fingerprint_includes_unprocessed_selection(tmp_path):
    first = _image(tmp_path / "first.png", ("concept",))
    second = _image(tmp_path / "second.png", ("concept",))
    third = _image(tmp_path / "third.png", ("concept",))

    first_plan = _service(tmp_path).plan(
        (first, second),
        TrainingGoal("Teach concept"),
        should_cancel=lambda: True,
    )
    second_plan = _service(tmp_path).plan(
        (first, third),
        TrainingGoal("Teach concept"),
        should_cancel=lambda: True,
    )

    assert first_plan.scope_fingerprint != second_plan.scope_fingerprint
    assert first_plan.to_manifest_dict()["selection_scope"]["not_processed"] != (
        second_plan.to_manifest_dict()["selection_scope"]["not_processed"]
    )


def test_pixel_evidence_uses_one_snapshot_and_rejects_changed_current_source(
    monkeypatch, tmp_path,
):
    image = _image(tmp_path / "sample.png", ("concept",))
    first_buffer = BytesIO()
    second_buffer = BytesIO()
    Image.new("RGB", (32, 32), "black").save(first_buffer, format="PNG")
    Image.new("RGB", (32, 32), "white").save(second_buffer, format="PNG")
    raw_values = (first_buffer.getvalue(), second_buffer.getvalue())
    calls = iter(raw_values)

    def changing_snapshot(_path):
        raw = next(calls)
        return raw, {
            "size": len(raw),
            "mtime_ns": 7,
            "sha256": hashlib.sha256(raw).hexdigest(),
        }

    monkeypatch.setattr(selection_module, "_read_source_snapshot", changing_snapshot)

    plan = _service(tmp_path).plan((image,), TrainingGoal("Teach concept"))

    assert plan.candidates[0].evidence is None
    assert "source_unavailable" in {
        issue.code for issue in plan.candidates[0].issues
    }


def test_all_animation_frames_must_decode(monkeypatch, tmp_path):
    image = _image(tmp_path / "animated.png", ("concept",))

    class BrokenSecondFrame:
        format = "PNG"
        mode = "RGB"
        size = (1024, 1024)
        n_frames = 2
        info = {}

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def getexif(self):
            return {}

        def getbands(self):
            return ("R", "G", "B")

        def seek(self, frame):
            self.frame = frame

        def load(self):
            if self.frame == 1:
                raise OSError("synthetic damaged second frame")

    monkeypatch.setattr(selection_module.Image, "open", lambda _value: BrokenSecondFrame())

    plan = _service(tmp_path).plan((image,), TrainingGoal("Teach concept"))

    assert plan.candidates[0].evidence is None
    assert "source_unavailable" in {
        issue.code for issue in plan.candidates[0].issues
    }
