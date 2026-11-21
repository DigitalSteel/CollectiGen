from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from PIL import Image
import pytest

from core import (
    ImageRecord,LibraryImageIdentity,TagDatabase,TrainingCandidateSelectionService,
    TrainingConfiguration,TrainingGoal,TrainingPermissionDisposition,
    estimate_training_resources,package_caption,recommended_training_configuration,
    validate_training_configuration,
)
from core.export_profile import export_profile_by_id
from core.training_candidate_selection import CandidateOverride


def _plan(tmp_path: Path,*,base_model_id: str=""):
    image=tmp_path/"library"/"sample.png"
    image.parent.mkdir(parents=True,exist_ok=True)
    Image.new("RGB",(1024,768),"navy").save(image)
    record=ImageRecord(image); record.annotation.sdxl_tags=["hero","outdoors"]
    record.modified=True; record.save_sidecar(force=True)
    return TrainingCandidateSelectionService(
        TagDatabase(tmp_path/"tags.json")
    ).plan(
        (image,),TrainingGoal("Teach hero",kind="character",base_model_id=base_model_id),
        export_profile_by_id("collectigen.sdxl.tags-only"),
        identities={image:LibraryImageIdentity("personal","sample.png")},
    )


def test_recommended_configuration_is_scoped_portable_and_persisted(tmp_path):
    plan=_plan(tmp_path)
    configuration=plan.configuration

    assert configuration is not None
    assert configuration.target_resolution==1024
    assert configuration.bucket_policy=="aspect_ratio"
    assert configuration.crop_policy=="none"
    assert not configuration.allow_upscale
    assert "1 currently included image" in configuration.recommendation_scope
    assert all(
        item.scope==configuration.recommendation_scope
        for item in configuration.recommendations
    )
    manifest=plan.to_manifest_dict()
    assert manifest["schema_version"]==5
    assert manifest["training_configuration"]==configuration.to_dict()
    assert manifest["training_configuration"]["adapter"]=={
        "id":"collectigen.manual-training-package","version":1,
        "compatibility_status":"manual_handoff_unverified",
        "named_trainer_configuration_emitted":False,
    }
    assert not manifest["package_ready"]
    assert str(tmp_path) not in str(manifest)


def test_anima_beginner_baseline_matches_bounded_native_settings_without_quality_claim():
    configuration = recommended_training_configuration(
        target_model_family="Anima", target_model_version="Base-v1.0")
    assert (configuration.target_resolution, configuration.batch_size,
            configuration.gradient_accumulation, configuration.learning_rate) == (256, 1, 1, 2e-5)
    assert not any(issue.level == "blocking" for issue in validate_training_configuration(configuration))
    assert "quality" in " ".join(item.reason for item in configuration.recommendations)


@pytest.mark.parametrize("count,epochs,accumulation",[
    (201,9,1),(2_001,1,2),(16_000,1,8),(16_001,1,8),
])
def test_new_anima_recommendation_uses_included_roles_as_step_upper_bound(
    count,epochs,accumulation,
):
    from core.training_anima import anima_optimizer_steps
    config=recommended_training_configuration(target_model_family="Anima",
        target_model_version="Base-v1.0",included_count=count)
    assert (config.epochs,config.gradient_accumulation)==(epochs,accumulation)
    assert config.restore_saved_recommendation()==config
    assert "including held-out roles" in next(item.reason for item in config.recommendations
                                                 if item.field=="epochs")
    steps=anima_optimizer_steps(count,config.repeats,config.epochs,
        config.batch_size,config.gradient_accumulation)[1]
    assert (steps<=2_000)==(count<=16_000)


def test_anima_count_advice_does_not_change_sdxl_or_saved_expert_settings():
    assert recommended_training_configuration(target_model_family="SDXL",
        included_count=201).epochs==10
    original=recommended_training_configuration(target_model_family="Anima",
        target_model_version="Base-v1.0",included_count=1)
    edited=replace(original,epochs=20,override_reason="Reviewed manual trainer experiment")
    assert edited.epochs==20 and original.epochs==10
    with pytest.raises(ValueError,match="bounded planned-image"):
        recommended_training_configuration(target_model_family="Anima",included_count=True)


def test_package_gate_requires_base_identity_permission_and_matching_profile(tmp_path):
    service=TrainingCandidateSelectionService(TagDatabase(tmp_path/"tags.json"))
    plan=_plan(tmp_path)
    configuration=replace(
        plan.configuration,base_model_id="sha256:"+"a"*64,
    )
    configured=service.apply_configuration(plan,configuration)
    assert not configured.package_ready

    reviewed=service.apply_permission_disposition(
        configured,TrainingPermissionDisposition(
            "proceed","Reviewed this exact source and permission scope.",True,
        ),
    )
    assert reviewed.package_ready

    mismatch=service.apply_configuration(
        reviewed,replace(configuration,target_model_family="Different family"),
    )
    assert not mismatch.package_ready
    assert "profile_family_mismatch" in {
        issue.code for issue in mismatch.configuration_issues
    }


@pytest.mark.parametrize("changed_identity",[
    {"target_model_version":"1.0"},
    {"base_model_id":"sha256:"+"b"*64},
    {"target_model_family":"Different family"},
])
def test_changed_model_identity_matches_fresh_plan_and_keeps_user_decisions(
    tmp_path,monkeypatch,changed_identity,
):
    images=[]; identities={}
    for index in range(9):
        image=tmp_path/f"sample-{index}.png"
        # The final image intentionally duplicates the first image's bytes.
        Image.new("RGB",(64,64),(index%8*20,40,80)).save(image)
        record=ImageRecord(image); record.annotation.sdxl_tags=["hero",f"pose_{index}"]
        record.modified=True; record.save_sidecar(force=True)
        images.append(image)
        identities[image]=LibraryImageIdentity("synthetic",image.name)
    service=TrainingCandidateSelectionService(TagDatabase(tmp_path/"tags.json"))
    plan=service.plan(images,TrainingGoal("Teach hero"),identities=identities)
    overrides={
        identities[images[0]].key:CandidateOverride("include","Evaluation choice.","validation"),
        identities[images[1]].key:CandidateOverride("include","Training choice.","training"),
        identities[images[2]].key:CandidateOverride("exclude","Keep outside this set.","holdout"),
    }
    plan=service.apply_overrides(plan,overrides)
    plan=service.apply_permission_disposition(
        plan,TrainingPermissionDisposition("proceed","Reviewed this synthetic scope.",True),
    )
    before=plan.to_manifest_dict()
    configuration=replace(plan.configuration,**changed_identity)
    # Model-only edits use the already-inspected evidence; they must not read
    # sources or silently replace the user's exact scope with a fresh selection.
    with monkeypatch.context() as patch:
        patch.setattr(service,"_candidate",lambda *_:pytest.fail("Unexpected source inspection"))
        configured=service.apply_configuration(plan,configuration)
        repeated=service.apply_configuration(configured,configuration)
    rebuilt=service.plan(
        images,configured.goal,plan.profile,identities=identities,overrides=overrides,
        permission_disposition=plan.permission_disposition,configuration=configuration,
    )

    assert configured.to_manifest_dict()==rebuilt.to_manifest_dict()
    assert repeated.to_manifest_dict()==configured.to_manifest_dict()
    assert configured.analysis.split_seed!=plan.analysis.split_seed
    assert configured.frozen_scope==plan.frozen_scope
    assert configured.permission_disposition==plan.permission_disposition
    assert plan.to_manifest_dict()==before
    for candidate in configured.candidates:
        override=overrides.get(candidate.stable_id)
        if override is not None:
            assert (candidate.decision,candidate.role,candidate.decision_reason)==(
                override.decision,override.role,override.reason,
            )
        assert candidate.recommendation_reason.count(" rule recommends ")==1
        assert sum(issue.code=="exact_duplicate" for issue in candidate.issues)<=1
    restored=service.apply_configuration(configured,plan.configuration)
    assert restored.to_manifest_dict()==before


@pytest.mark.parametrize("override,code",[
    (CandidateOverride("invalid","Invalid decision.","training"),"invalid_override_decision"),
    (CandidateOverride("include","Invalid role.","invalid"),"invalid_override_role"),
    (CandidateOverride("exclude"," ","holdout"),"override_reason_required"),
])
def test_model_identity_edit_keeps_invalid_override_blocked(tmp_path,override,code):
    service=TrainingCandidateSelectionService(TagDatabase(tmp_path/"tags.json"))
    plan=_plan(tmp_path,base_model_id="model:synthetic")
    plan=service.apply_overrides(plan,{plan.candidates[0].stable_id:override})
    plan=service.apply_permission_disposition(
        plan,TrainingPermissionDisposition("proceed","Reviewed this synthetic scope.",True),
    )

    configured=service.apply_configuration(plan,replace(plan.configuration,target_model_version="1.0"))

    assert not configured.package_ready
    assert code in {issue.code for issue in configured.candidates[0].blocking}
    assert configured.candidates[0].user_override
    assert configured.candidates[0].decision_reason==configured.candidates[0].recommendation_reason
    assert service.apply_configuration(configured,plan.configuration).to_manifest_dict()==plan.to_manifest_dict()


def test_changed_recommendations_require_reason_and_caption_prefix_is_stable(tmp_path):
    plan=_plan(tmp_path)
    configuration=replace(
        plan.configuration,repeats=3,caption_prefix_policy="trigger_and_class",
        trigger_term="zxhero",class_term="person",
    )
    issues=validate_training_configuration(
        configuration,profile_family="SDXL",
    )
    assert "settings_override_reason" in {item.code for item in issues}

    explained=replace(configuration,override_reason="Increase exposure for the reviewed small set.")
    issues=validate_training_configuration(explained,profile_family="SDXL")
    assert "settings_override_reason" not in {item.code for item in issues}
    assert package_caption("hero, outdoors",explained)==(
        "zxhero, person, hero, outdoors"
    )
    assert explained.overridden_fields==("caption_prefix_policy","repeats")


def test_configuration_round_trip_rejects_machine_local_base_and_unknown_fields():
    configuration=recommended_training_configuration(
        target_model_family="SDXL",base_model_id="model-registry:abc",
        goal_kind="style",included_count=12,
    )
    restored=TrainingConfiguration.from_dict(configuration.to_dict())
    assert restored==configuration

    local=replace(configuration,base_model_id=r"D:\Models\base.safetensors")
    assert "base_model_not_portable" in {
        item.code for item in validate_training_configuration(local)
    }
    payload=configuration.to_dict(); payload["unknown"]="future"
    try:
        TrainingConfiguration.from_dict(payload)
    except ValueError as exc:
        assert "unsupported or inconsistent" in str(exc)
    else:
        raise AssertionError("Unknown configuration fields must fail closed.")


def test_restore_saved_recommendation_uses_persisted_values_and_preserves_identity():
    from core.training_configuration import model_guidance_evidence_json

    original=recommended_training_configuration(
        target_model_family="SDXL",target_model_version="1.0",
        base_model_id="sha256:"+"a"*64,goal_kind="style",included_count=12,
    )
    historical=tuple(
        replace(item,value=512 if item.field=="target_resolution" else
                0.0002 if item.field=="learning_rate" else item.value)
        for item in original.recommendations
    )
    saved=replace(
        original,recommendations=historical,target_resolution=768,
        learning_rate=0.0003,repeats=3,override_reason="Testing an adjustment.",
        output_name="my-output",trigger_term="my-trigger",class_term="person",
        seed=1234,model_guidance_json=model_guidance_evidence_json(_guidance_evidence()),
    )
    persisted=TrainingConfiguration.from_dict(saved.to_dict())
    restored=persisted.restore_saved_recommendation()

    assert restored.target_resolution==512
    assert restored.learning_rate==0.0002
    assert restored.repeats==1
    assert restored.override_reason==""
    assert restored.overridden_fields==()
    assert restored.recommendations is persisted.recommendations
    assert restored.recommendation_scope==persisted.recommendation_scope
    assert restored.recommendation_profile_id==persisted.recommendation_profile_id
    for field in (
        "target_model_family","target_model_version","base_model_id","output_name",
        "trigger_term","class_term","seed","adapter_id","adapter_version",
        "schema_version","image_transform_policy","model_guidance_json",
    ):
        assert getattr(restored,field)==getattr(persisted,field)
    assert persisted.target_resolution==768
    assert persisted.repeats==3
    assert persisted.override_reason=="Testing an adjustment."
    assert TrainingConfiguration.from_dict(restored.to_dict())==restored


@pytest.mark.parametrize("change",[
    {"recommendations":()},
    {"recommendations":None},
    {"recommendation_profile_id":"future-profile"},
    {"recommendation_scope":""},
    {"schema_version":2},
])
def test_restore_saved_recommendation_rejects_missing_or_unsupported_snapshot(change):
    configuration=recommended_training_configuration(target_model_family="SDXL")
    with pytest.raises(ValueError,match="snapshot"):
        replace(configuration,**change).restore_saved_recommendation()


@pytest.mark.parametrize("mutation",["missing","reordered","duplicate","scope","reason"])
def test_restore_saved_recommendation_rejects_malformed_snapshot(mutation):
    configuration=recommended_training_configuration(target_model_family="SDXL")
    items=list(configuration.recommendations)
    if mutation=="missing":
        items.pop()
    elif mutation=="reordered":
        items[0],items[1]=items[1],items[0]
    elif mutation=="duplicate":
        items[1]=items[0]
    elif mutation=="scope":
        items[0]=replace(items[0],scope="different scope")
    else:
        items[0]=replace(items[0],reason=" ")
    with pytest.raises(ValueError,match="snapshot"):
        replace(configuration,recommendations=tuple(items)).restore_saved_recommendation()


@pytest.mark.parametrize("field,value",[
    ("output_kind","future"),("output_kind",None),
    ("target_resolution",True),("target_resolution",255),
    ("bucket_policy","future"),("crop_policy","future"),
    ("allow_upscale",1),("caption_prefix_policy","future"),
    ("max_caption_tokens",0),("repeats",101),("epochs",0),
    ("batch_size",65),("gradient_accumulation",0),
    ("learning_rate",0),("learning_rate",float("nan")),
    ("learning_rate",float("inf")),("learning_rate",0.02),
    ("precision","future"),("regularization_policy","future"),
    ("validation_policy","future"),
])
def test_restore_saved_recommendation_rejects_invalid_stored_value(field,value):
    configuration=recommended_training_configuration(target_model_family="SDXL")
    items=tuple(
        replace(item,value=value) if item.field==field else item
        for item in configuration.recommendations
    )
    with pytest.raises(ValueError,match=field):
        replace(configuration,recommendations=items).restore_saved_recommendation()


def test_restore_saved_recommendation_repairs_invalid_current_override():
    configuration=recommended_training_configuration(target_model_family="SDXL")
    damaged=replace(configuration,repeats=0,override_reason="Experiment.")
    restored=damaged.restore_saved_recommendation()
    assert restored.repeats==1
    assert restored.override_reason==""
    assert not any(
        issue.level=="blocking"
        for issue in validate_training_configuration(restored)
    )


def test_resource_estimate_names_workload_and_uncertainty(tmp_path):
    plan=_plan(tmp_path)
    configuration=replace(plan.configuration,repeats=2,epochs=5)
    estimate=estimate_training_resources(configuration,plan.candidates)

    assert estimate.effective_training_exposures==10
    assert estimate.optimizer_steps is None
    assert estimate.package_bytes_lower_bound>plan.candidates[0].evidence.size
    assert estimate.package_staging_bytes>=2*estimate.package_bytes_lower_bound
    assert "Unmeasured" in estimate.vram_range
    assert "Unmeasured" in estimate.time_range
    assert any("exact bucket counts" in item for item in estimate.assumptions)


def test_anima_resource_estimate_flushes_accumulation_each_epoch():
    from types import SimpleNamespace

    config=recommended_training_configuration(target_model_family="Anima", target_model_version="Base-v1.0")
    config=replace(config,repeats=2,epochs=3,gradient_accumulation=4)
    candidates=[SimpleNamespace(decision="include",role="training",caption="synthetic",
                                evidence=SimpleNamespace(size=10,width=256,height=256)) for _ in range(3)]
    estimate=estimate_training_resources(config,candidates)
    assert estimate.effective_training_exposures==18
    assert estimate.optimizer_steps==6  # ceil(3 images * 2 repeats / 4) per epoch, times 3


def _guidance_evidence():
    return {"schema_version": 1, "catalog_record_id": "synthetic/model", "workflow_kind": "training",
        "recipe_id": "synthetic/recipe", "recipe_version": 1, "bindings": [{"slot": "vae",
            "role": "vae", "family": "SDXL", "variant": "fixture", "revision": "",
            "resource_id": "sha256:" + "c" * 64, "availability": "selected",
            "verification": "recheck_required", "compatibility": "not_assessed"}], "future": {"keep": True}}


def test_companion_evidence_round_trips_package_and_holds_single_checkpoint_adapters(tmp_path):
    from core.training_configuration import model_guidance_evidence_json
    from core.training_package import TrainingPackageService
    from tests.test_training_package import _ready_plan
    plan, _ = _ready_plan(tmp_path, count=1)
    old = plan.configuration.to_dict()
    assert "model_guidance" not in old
    evidence = _guidance_evidence()
    configuration = replace(plan.configuration, model_guidance_json=model_guidance_evidence_json(evidence))
    restored = TrainingConfiguration.from_dict(configuration.to_dict())
    assert restored == configuration
    assert restored.to_dict()["model_guidance"] == evidence
    with pytest.raises(ValueError, match="companion resource sets"):
        restored.require_single_checkpoint_adapter()
    plan = replace(plan, configuration=configuration)
    packages = TrainingPackageService()
    preview = packages.preview(plan, tmp_path / "package")
    assert preview.ready, preview.issues
    result = packages.apply(preview, preview.decision.execution())
    assert result.status == "created", result.issues
    assert result.verification.manifest["training_configuration"]["model_guidance"] == evidence
    assert TrainingConfiguration.from_dict(old).to_dict() == old


def test_companion_evidence_rejects_local_paths_and_duplicate_slots():
    from core.training_configuration import model_guidance_evidence_json
    evidence = _guidance_evidence()
    evidence["future"] = {"path": "C:/private/fixture"}
    with pytest.raises(ValueError, match="machine-local"):
        model_guidance_evidence_json(evidence)
    evidence = _guidance_evidence()
    evidence["bindings"].append(dict(evidence["bindings"][0]))
    with pytest.raises(ValueError, match="duplicate"):
        model_guidance_evidence_json(evidence)


def test_execution_configuration_rejects_bound_companions_before_translation():
    from core.training_configuration import model_guidance_evidence_json
    from core.training_execution_preparation import _runtime_configuration
    config = recommended_training_configuration(target_model_family="SDXL", base_model_id="sha256:" + "a" * 64)
    config = replace(config, model_guidance_json=model_guidance_evidence_json(_guidance_evidence()))
    with pytest.raises(ValueError, match="companion resource sets"):
        _runtime_configuration({"training_configuration": config.to_dict()}, None, None)
