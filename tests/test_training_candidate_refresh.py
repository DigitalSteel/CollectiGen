from dataclasses import replace

import pytest
from PIL import Image

from core.export_profile import ExportProfile
from core.federated_dataset import LibraryImageIdentity
from core.image_record import ImageRecord
from core.tag_database import TagDatabase
from core.training_candidate_selection import (
    CandidateOverride,
    TrainingCandidate,
    TrainingCandidatePlan,
    TrainingCandidateSelectionService,
    TrainingGoal,
    TrainingPermissionDisposition,
)
from core.training_dataset_analysis import TrainingDatasetAnalysis,TrainingSplitGroup


def _image(path,tag,color):
    path.parent.mkdir(parents=True,exist_ok=True)
    Image.new("RGB",(640,768),color).save(path)
    record=ImageRecord(path)
    record.annotation.sdxl_tags=[tag]
    record.modified=True; record.save_sidecar(force=True)
    return path


def _scope(tmp_path,count=3):
    colors=("red","green","blue","yellow","purple")
    images=[
        _image(tmp_path/"library"/f"image-{index}.png",f"hero_pose_{index}",colors[index])
        for index in range(count)
    ]
    identities={
        path:LibraryImageIdentity("personal",path.name) for path in images
    }
    knowledge=TagDatabase(tmp_path/"tags.json")
    service=TrainingCandidateSelectionService(knowledge)
    plan=service.plan(images,TrainingGoal("Teach hero"),identities=identities)
    return images,identities,knowledge,service,plan


def _fingerprint(plan):
    return plan.to_manifest_dict()["plan_fingerprint"]


def test_refresh_reads_only_changed_candidate_and_preserves_plan_decisions(tmp_path,monkeypatch):
    images,identities,_knowledge,service,plan=_scope(tmp_path)
    second_id=identities[images[1]].key
    plan=service.apply_overrides(plan,{
        second_id:CandidateOverride(
            "exclude","Keep this pose outside the reviewed set.","holdout",
        ),
    })
    plan=service.apply_configuration(
        plan,replace(
            plan.configuration,repeats=3,
            override_reason="Increase exposure for this reviewed small set.",
        ),
    )
    plan=service.apply_permission_disposition(
        plan,TrainingPermissionDisposition(
            "proceed","Reviewed this exact source scope.",True,
        ),
    )
    permission_before=plan.permission_scope_fingerprint
    configuration_before=plan.configuration
    manifest_before=plan.to_manifest_dict()
    record=ImageRecord(images[0])
    record.annotation.sdxl_tags.append("new canonical fact")
    record.modified=True; record.save_sidecar(force=True)
    inspected=[]; original=service._inspect_image
    monkeypatch.setattr(
        service,"_inspect_image",
        lambda path:(inspected.append(path),original(path))[1],
    )

    refreshed=service.refresh_candidates(
        plan,(identities[images[0]].key,),
        expected_plan_fingerprint=_fingerprint(plan),
    )

    assert inspected==[images[0].resolve()]
    assert refreshed.frozen_scope==plan.frozen_scope
    assert refreshed.scope_fingerprint==plan.scope_fingerprint
    assert [item.stable_id for item in refreshed.candidates]==[
        item.stable_id for item in plan.candidates
    ]
    assert "new canonical fact" in refreshed.candidates[0].caption
    override=refreshed.candidates[1]
    assert (override.decision,override.role,override.decision_reason)==(
        "exclude","holdout","Keep this pose outside the reviewed set.",
    )
    assert override.user_override
    assert refreshed.configuration==configuration_before
    assert refreshed.permission_scope_fingerprint==permission_before
    assert refreshed.permission_disposition.status=="proceed"
    assert refreshed.permission_ready
    assert "assessment_context_fingerprint" not in refreshed.to_manifest_dict()
    assert plan.to_manifest_dict()==manifest_before
    assert all(
        item.recommendation_reason.count(" rule recommends ")<=1
        for item in refreshed.candidates
    )
    repeated=service.refresh_candidates(
        refreshed,(identities[images[0]].key,),
        expected_plan_fingerprint=_fingerprint(refreshed),
    )
    assert repeated.to_manifest_dict()==refreshed.to_manifest_dict()


def test_refresh_invalidates_permission_only_when_bound_evidence_changes(tmp_path):
    images,identities,_knowledge,service,plan=_scope(tmp_path,1)
    plan=service.apply_permission_disposition(
        plan,TrainingPermissionDisposition(
            "proceed","Reviewed this exact source scope.",True,
        ),
    )
    knowledge_before=plan.candidates[0].knowledge_fingerprint
    record=ImageRecord(images[0])
    record.annotation.source["training_permission_evidence"]={
        "schema_version":1,
        "creator":{
            "status":"reported","value":"Example Creator",
            "evidence_source":"Reviewed source statement",
        },
    }
    record.modified=True; record.save_sidecar(force=True)

    refreshed=service.refresh_candidates(
        plan,(identities[images[0]].key,),
        expected_plan_fingerprint=_fingerprint(plan),
    )

    assert refreshed.candidates[0].knowledge_fingerprint==knowledge_before
    assert refreshed.permission_disposition.status=="pending"
    assert not refreshed.permission_ready
    assert "permission_scope_changed" in {item.code for item in refreshed.issues}


def test_dependency_context_change_rebuilds_the_complete_frozen_scope(tmp_path,monkeypatch):
    images,identities,knowledge,service,plan=_scope(tmp_path)
    inspected=[]; original=service._inspect_image
    monkeypatch.setattr(
        service,"_inspect_image",
        lambda path:(inspected.append(path),original(path))[1],
    )
    knowledge.add_known_tag("new shared knowledge",category="general")
    knowledge.save()

    refreshed=service.refresh_candidates(
        plan,(identities[images[0]].key,),
        expected_plan_fingerprint=_fingerprint(plan),
    )

    assert inspected==[path.resolve() for path in images]
    assert refreshed.frozen_scope==plan.frozen_scope
    assert refreshed.scope_fingerprint==plan.scope_fingerprint
    assert refreshed.assessment_context_fingerprint!=plan.assessment_context_fingerprint


def test_refresh_rejects_stale_base_and_midrun_cancellation_without_result(
    tmp_path,monkeypatch,
):
    images,identities,_knowledge,service,plan=_scope(tmp_path,2)
    inspected=[]; original=service._inspect_image
    monkeypatch.setattr(
        service,"_inspect_image",
        lambda path:(inspected.append(path),original(path))[1],
    )
    with pytest.raises(RuntimeError,match="changed before"):
        service.refresh_candidates(
            plan,(identities[images[0]].key,),
            expected_plan_fingerprint="stale",
        )
    assert inspected==[]

    checks=iter((False,False,True))
    with pytest.raises(InterruptedError,match="cancelled safely"):
        service.refresh_candidates(
            plan,tuple(identity.key for identity in identities.values()),
            expected_plan_fingerprint=_fingerprint(plan),
            should_cancel=lambda:next(checks),
        )
    assert inspected==[images[0].resolve()]
    assert [item.caption for item in plan.candidates]==[
        "hero_pose_0","hero_pose_1",
    ]


def test_refresh_preserves_missing_library_identity_but_refuses_anonymous_retarget(
    tmp_path,
):
    images,identities,_knowledge,service,plan=_scope(tmp_path,1)
    stable_id=identities[images[0]].key
    never_present=tmp_path/"library"/"never-present.png"
    never_identity=LibraryImageIdentity("personal",never_present.name)
    initial_missing=service.plan(
        (never_present,),TrainingGoal("Teach hero"),
        identities={never_present:never_identity},
    ).candidates[0]
    assert initial_missing.stable_id==never_identity.key
    assert initial_missing.source_identity["kind"]=="library_image"
    assert initial_missing.evidence is None
    images[0].unlink()

    missing=service.refresh_candidates(
        plan,(stable_id,),expected_plan_fingerprint=_fingerprint(plan),
    )

    candidate=missing.candidates[0]
    assert candidate.stable_id==stable_id
    assert candidate.source_identity=={
        "kind":"library_image","library_id":"personal",
        "relative_image_path":images[0].name,
    }
    assert candidate.evidence is None
    assert "source_unavailable" in {item.code for item in candidate.blocking}
    repeated_missing=service.refresh_candidates(
        missing,(stable_id,),expected_plan_fingerprint=_fingerprint(missing),
    )
    assert repeated_missing.to_manifest_dict()==missing.to_manifest_dict()

    anonymous_image=_image(tmp_path/"anonymous.png","hero","black")
    anonymous=service.plan((anonymous_image,),TrainingGoal("Teach hero"))
    Image.new("RGB",(640,768),"white").save(anonymous_image)
    with pytest.raises(RuntimeError,match="anonymous candidate identity"):
        service.refresh_candidates(
            anonymous,(anonymous.candidates[0].stable_id,),
            expected_plan_fingerprint=_fingerprint(anonymous),
        )


def test_refresh_refuses_context_that_changes_during_targeted_work(tmp_path,monkeypatch):
    images,identities,_knowledge,service,plan=_scope(tmp_path,1)
    plan=replace(plan,assessment_context_fingerprint="before")
    contexts=iter(("before","after"))
    monkeypatch.setattr(
        service,"assessment_context_fingerprint",lambda:next(contexts),
    )

    with pytest.raises(RuntimeError,match="context changed during"):
        service.refresh_candidates(
            plan,(identities[images[0]].key,),
            expected_plan_fingerprint=_fingerprint(plan),
        )


@pytest.mark.parametrize("count",(10_000,20_000))
def test_large_refresh_reuses_untouched_candidates_with_linear_group_lookup(
    tmp_path,monkeypatch,count,
):
    base_reason=(
        "Included because the source decodes and the selected profile emits an "
        "eligible non-empty caption."
    )
    rule="collectigen.training-split-v1"; seed="seed"
    candidates=[]; groups=[]; frozen=[]
    for index in range(count):
        stable_id=f"personal:image-{index:05d}.png"
        group_id=f"split.{index:05d}"
        suffix=(
            f" The {rule} rule recommends training for split group {group_id} "
            f"using seed {seed}."
        )
        path=tmp_path/f"image-{index:05d}.png"
        candidates.append(TrainingCandidate(
            path,stable_id,{
                "kind":"library_image","library_id":"personal",
                "relative_image_path":path.name,
            },None,"include","training",base_reason+suffix,
            caption="hero",recommended_decision="include",
            recommended_role="training",recommendation_reason=base_reason+suffix,
            split_group=group_id,
        ))
        groups.append(TrainingSplitGroup(
            group_id,"independent",(stable_id,),"training",
        ))
        frozen.append({
            "kind":"library_image","library_id":"personal",
            "relative_image_path":path.name,
        })
    analysis=TrainingDatasetAnalysis(
        rule,seed,(("training",80),("validation",10),("holdout",10)),
        tuple(groups),(),(),
    )
    plan=TrainingCandidatePlan(
        TrainingGoal("Teach hero"),"Explicit image selection","scope",
        ExportProfile(),tuple(candidates),frozen_scope=tuple(frozen),
        analysis=analysis,assessment_context_fingerprint="context",
    )
    service=TrainingCandidateSelectionService()
    monkeypatch.setattr(service,"assessment_context_fingerprint",lambda:"context")
    monkeypatch.setattr(
        TrainingDatasetAnalysis,"group_for",
        lambda *_args:(_ for _ in ()).throw(
            AssertionError("refresh must not scan all groups per candidate")
        ),
    )
    decoded=[]; target=candidates[-1]
    monkeypatch.setattr(
        service,"_candidate",
        lambda path,*_args,**_kwargs:(
            decoded.append(path),replace(
                target,decision_reason=base_reason,recommendation_reason=base_reason,
                split_group="",
            )
        )[1],
    )

    original_finalize=service._finalize_candidates
    def finish(values,**kwargs):
        values=tuple(values)
        assert all(" rule recommends " not in item.recommendation_reason for item in values)
        return original_finalize(values,**kwargs)

    monkeypatch.setattr(service,"_finalize_candidates",finish)

    refreshed=service.refresh_candidates(
        plan,(target.stable_id,),expected_plan_fingerprint=_fingerprint(plan),
    )

    assert decoded==[target.image]
    assert len(refreshed.candidates)==count
    assert tuple(item.stable_id for item in refreshed.candidates)==tuple(
        item.stable_id for item in candidates
    )


def test_refresh_recomputes_exact_duplicate_groups_and_full_analysis(tmp_path):
    images,identities,_knowledge,service,plan=_scope(tmp_path,5)
    assert not plan.candidates[1].exact_duplicate_group
    images[1].write_bytes(images[0].read_bytes())

    refreshed=service.refresh_candidates(
        plan,(identities[images[1]].key,),
        expected_plan_fingerprint=_fingerprint(plan),
    )

    first,second=refreshed.candidates[:2]
    assert first.exact_duplicate_group==second.exact_duplicate_group
    assert first.exact_duplicate_group.startswith("exact:")
    assert first.split_group==second.split_group
    assert refreshed.analysis!=plan.analysis
