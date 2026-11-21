from __future__ import annotations

import codecs
import json
import os
import stat
from pathlib import Path

import core.source_correction as source_correction
import pytest
from core import (
    ExternalWriteDecision,ImageRecord,SourceCorrectionService,TagDatabase,
)
from core.caption_import import text_sha256
from core.operation_journal import OperationJournal


def _source_fixture(tmp_path,*,caption="blue eyes,  red hair,solo\r\n"):
    image=tmp_path/"sample.png"
    image.write_bytes(b"synthetic image")
    record=ImageRecord(image)
    record.annotation.sdxl_tags=["red hair"]
    record.modified=True
    record.save_sidecar(force=True)
    image.with_suffix(".txt").write_bytes(caption.encode("utf-8"))
    return image,record


def _decision(
    *,policy="",backup_enabled=False,backup_directory=None,
    privacy_required=False,
):
    return ExternalWriteDecision.from_values(
        policy_fingerprint=policy,backup_enabled=backup_enabled,
        backup_directory=backup_directory,
        privacy_confirmation_required=privacy_required,
    )


def test_exact_txt_tag_correction_is_recoverable_and_preserves_image_knowledge(tmp_path):
    image,_record=_source_fixture(tmp_path)
    backup=tmp_path/"protected external writes"
    service=SourceCorrectionService()
    plan=service.plan_txt_tag_removal(
        image,"red hair",write_decision=_decision(
            policy="policy-a",backup_enabled=True,backup_directory=backup,
        ),
    )

    assert plan.disposition=="change" and plan.occurrence_count==1
    assert plan.confirmed_in_image_knowledge
    assert plan.updated_text=="blue eyes,  solo\r\n"
    assert "separately confirmed Image Knowledge fact" in plan.detail

    result=service.apply(plan,execution=plan.write_decision.execution(
        current_policy_fingerprint="policy-a",
    ))

    assert result.status=="complete"
    assert image.with_suffix(".txt").read_bytes()==b"blue eyes,  solo\r\n"
    assert ImageRecord(image).annotation.sdxl_tags==["red hair"]
    assert "future caption export may emit it again" in plan.detail
    assert [choice.key for choice in plan.choices]==[
        "source_only","paired_image_knowledge","projection_exclusion",
    ]
    assert plan.choices[0].availability=="available"
    assert plan.choices[1].availability=="available"
    assert plan.choices[2].availability=="available"
    assert result.recovery_manifest is not None
    recovery=json.loads(result.recovery_manifest.read_text(encoding="utf-8"))
    assert recovery["status"]=="complete"
    journal=OperationJournal(
        backup/"source-corrections"/"operation_journal.jsonl"
    )
    assert journal.latest(kind="source_correction").status=="complete"

    restored=service.restore(plan,result.recovery_manifest)
    assert restored.status=="restored"
    assert image.with_suffix(".txt").read_bytes()==(
        b"blue eyes,  red hair,solo\r\n"
    )
    assert service.restore(plan,result.recovery_manifest).status=="already_restored"
    assert journal.latest(kind="source_correction").status=="undone"


def test_projection_choice_survives_a_missing_external_txt(tmp_path):
    image,_record=_source_fixture(tmp_path)
    image.with_suffix(".txt").unlink()

    plan=SourceCorrectionService().plan_txt_tag_removal(
        image,"red hair",write_decision=_decision(),
    )

    assert plan.disposition=="blocked"
    assert plan.confirmed_in_image_knowledge
    assert plan.choices[2].availability=="available"


def test_app_owned_txt_description_correction_preserves_typed_neighbors_and_restores(
    tmp_path,
):
    description="A person stands beside a blue bicycle."
    caption=f"blue eyes, {description}"
    image,record=_source_fixture(tmp_path,caption=caption)
    record.annotation.plain_language=[description]
    record.annotation.projection_state["txt"]={
        "writer":"tag_manager","status":"verified",
        "content_sha256":text_sha256(caption),
        "sdxl_tags":["blue eyes"],"plain_language":[description],
        "profile":{"separator":", "},
    }
    record.modified=True; record.save_sidecar(force=True)
    backup=tmp_path/"protected"
    service=SourceCorrectionService()
    plan=service.plan_txt_description_removal(
        image,description,write_decision=_decision(
            backup_enabled=True,backup_directory=backup,
        ),
    )

    assert plan.disposition=="change"
    assert plan.value_kind=="description"
    assert plan.app_owned_projection
    assert plan.confirmed_in_image_knowledge
    assert plan.updated_text=="blue eyes"
    assert [choice.key for choice in plan.choices]==[
        "source_only","paired_image_knowledge",
    ]
    result=service.apply(plan)

    assert result.status=="complete"
    assert result.value_kind=="description"
    assert image.with_suffix(".txt").read_text(encoding="utf-8")=="blue eyes"
    assert ImageRecord(image).annotation.plain_language==[description]
    restored=service.restore(plan,result.recovery_manifest)
    assert restored.status=="restored"
    assert image.with_suffix(".txt").read_text(encoding="utf-8")==caption


def test_paired_false_description_correction_records_rejection_and_restores_both(
    tmp_path,
):
    description="A person stands beside a blue bicycle."
    other="Clouds gather over the distant hills."
    caption=f"blue eyes, {description}"
    image,record=_source_fixture(tmp_path,caption=caption)
    record.annotation.plain_language=[description,other]
    record.annotation.source["raw_training_txt"]={
        "value":description,"verbatim":caption,
    }
    record.annotation.projection_state["txt"]={
        "writer":"tag_manager","status":"verified",
        "content_sha256":text_sha256(caption),
        "sdxl_tags":["blue eyes"],"plain_language":[description],
        "profile":{"separator":", "},
    }
    record.modified=True; record.save_sidecar(force=True)
    original_txt=image.with_suffix(".txt").read_bytes()
    original_sidecar=image.with_suffix(".tags.json").read_bytes()
    service=SourceCorrectionService()
    plan=service.plan_txt_description_removal(
        image,description,write_decision=_decision(
            backup_enabled=True,backup_directory=tmp_path/"protected",
        ),
    )

    assert plan.paired_disposition=="change"
    assert plan.choices[1].availability=="available"
    assert "not on this image" in plan.paired_detail
    result=service.apply(plan,meaning="paired_image_knowledge")

    assert result.status=="complete"
    assert result.value_kind=="description"
    assert image.with_suffix(".txt").read_text(encoding="utf-8")=="blue eyes"
    saved=ImageRecord(image).annotation
    assert saved.plain_language==[other]
    assert saved.source["rejected_descriptions"]==[description]
    assert saved.source["raw_training_txt"]["verbatim"]==caption
    restored=service.restore_paired(plan,result.recovery_manifest)
    assert restored.status=="restored"
    assert image.with_suffix(".txt").read_bytes()==original_txt
    assert image.with_suffix(".tags.json").read_bytes()==original_sidecar


def test_description_preview_recovers_interrupted_paired_correction(
    monkeypatch,tmp_path,
):
    description="A person stands beside a blue bicycle."
    caption=f"blue eyes, {description}"
    image,record=_source_fixture(tmp_path,caption=caption)
    record.annotation.plain_language=[description]
    record.annotation.projection_state["txt"]={
        "writer":"tag_manager","status":"verified",
        "content_sha256":text_sha256(caption),
        "sdxl_tags":["blue eyes"],"plain_language":[description],
        "profile":{"separator":", "},
    }
    record.modified=True; record.save_sidecar(force=True)
    source=image.with_suffix(".txt")
    sidecar=image.with_suffix(".tags.json")
    original_txt=source.read_bytes()
    original_sidecar=sidecar.read_bytes()
    decision=_decision(
        backup_enabled=True,backup_directory=tmp_path/"protected",
    )
    service=SourceCorrectionService()
    plan=service.plan_txt_description_removal(
        image,description,write_decision=decision,
    )
    real_atomic=source_correction._atomic_verified_bytes

    def interrupt_before_txt(path,payload,**kwargs):
        if Path(path)==source and kwargs.get("label")=="Paired Training TXT correction":
            raise KeyboardInterrupt("synthetic Description interruption")
        real_atomic(path,payload,**kwargs)

    monkeypatch.setattr(
        source_correction,"_atomic_verified_bytes",interrupt_before_txt,
    )
    with pytest.raises(KeyboardInterrupt):
        service.apply(plan,meaning="paired_image_knowledge")
    assert source.read_bytes()==original_txt
    assert sidecar.read_bytes()!=original_sidecar

    monkeypatch.setattr(source_correction,"_atomic_verified_bytes",real_atomic)
    refreshed=service.plan_txt_description_removal(
        image,description,write_decision=decision,
    )

    assert refreshed.disposition=="change"
    assert refreshed.paired_disposition=="change"
    assert source.read_bytes()==original_txt
    assert sidecar.read_bytes()==original_sidecar
    manifest=next(
        (tmp_path/"protected"/"source-corrections").glob(
            "source_correction_*/recovery.json",
        )
    )
    assert json.loads(manifest.read_text(encoding="utf-8"))["status"]==(
        "restored_after_interruption"
    )


def test_paired_description_detects_sidecar_change_after_txt_write(
    monkeypatch,tmp_path,
):
    description="A person stands beside a blue bicycle."
    image,record=_source_fixture(tmp_path,caption=description)
    record.annotation.plain_language=[description]
    record.modified=True; record.save_sidecar(force=True)
    source=image.with_suffix(".txt")
    original_txt=source.read_bytes()
    service=SourceCorrectionService()
    plan=service.plan_txt_description_removal(
        image,description,write_decision=_decision(
            backup_enabled=True,backup_directory=tmp_path/"protected",
        ),
    )
    real_atomic=source_correction._atomic_verified_bytes

    def change_sidecar_after_txt(path,payload,**kwargs):
        real_atomic(path,payload,**kwargs)
        if Path(path)==source and kwargs.get("label")=="Paired Training TXT correction":
            newer=ImageRecord(image)
            newer.annotation.review_status="reviewed"
            newer.modified=True; newer.save_sidecar(force=True)

    monkeypatch.setattr(
        source_correction,"_atomic_verified_bytes",change_sidecar_after_txt,
    )
    result=service.apply(plan,meaning="paired_image_knowledge")

    assert result.status=="failed"
    assert "after the paired TXT write" in result.detail
    assert source.read_bytes()==original_txt
    assert ImageRecord(image).annotation.review_status=="reviewed"


def test_whole_file_txt_description_correction_retains_utf8_bom(tmp_path):
    description="A person stands beside a blue bicycle."
    image,_record=_source_fixture(tmp_path,caption=description)
    image.with_suffix(".txt").write_bytes(
        codecs.BOM_UTF8+(description+"\r\n").encode("utf-8")
    )
    plan=SourceCorrectionService().plan_txt_description_removal(
        image,description,write_decision=_decision(),
    )

    assert plan.disposition=="change"
    assert not plan.app_owned_projection
    assert plan.utf8_bom
    assert plan.updated_bytes==codecs.BOM_UTF8

    result=SourceCorrectionService().apply(plan)

    assert result.status=="complete"
    assert image.with_suffix(".txt").read_bytes()==codecs.BOM_UTF8


@pytest.mark.parametrize("caption",[
    "blue eyes, A person stands beside a blue bicycle.",
    "A person stands beside a blue bicycle.\nA dog sits nearby.",
])
def test_external_mixed_or_multi_description_txt_is_held(caption,tmp_path):
    description="A person stands beside a blue bicycle."
    image,_record=_source_fixture(tmp_path,caption=caption)

    plan=SourceCorrectionService().plan_txt_description_removal(
        image,description,write_decision=_decision(),
    )

    assert plan.disposition=="unsupported"
    assert "regeneration" in plan.detail


def test_duplicate_app_owned_txt_description_is_held(tmp_path):
    description="A person stands beside a blue bicycle."
    caption=f"{description}, {description}"
    image,record=_source_fixture(tmp_path,caption=caption)
    record.annotation.projection_state["txt"]={
        "writer":"tag_manager","status":"verified",
        "content_sha256":text_sha256(caption),"sdxl_tags":[],
        "plain_language":[description,description],
        "profile":{"separator":", "},
    }
    record.modified=True; record.save_sidecar(force=True)

    plan=SourceCorrectionService().plan_txt_description_removal(
        image,description,write_decision=_decision(),
    )

    assert plan.disposition=="unsupported"
    assert "more than once" in plan.detail


def test_paired_false_fact_correction_records_absence_and_restores_both(tmp_path):
    image,record=_source_fixture(tmp_path)
    record.annotation.scene["environment"]=["night"]
    record.annotation.plain_language=["A person stands outside."]
    record.annotation.export_excluded=["red hair"]
    record.annotation.source["raw_training_txt"]={
        "value":"red hair","verbatim":"red hair, night",
    }
    record.annotation.standard_metadata={"width":1024}
    record.modified=True
    record.save_sidecar(force=True)
    original_sidecar=image.with_suffix(".tags.json").read_bytes()
    original_txt=image.with_suffix(".txt").read_bytes()
    original_image=image.read_bytes()
    service=SourceCorrectionService()
    plan=service.plan_txt_tag_removal(
        image,"red hair",write_decision=_decision(
            policy="policy-a",backup_enabled=True,
            backup_directory=tmp_path/"protected external writes",
        ),
    )

    assert plan.paired_disposition=="change"
    assert plan.paired_present_values==("red hair",)
    assert plan.paired_absent_value=="red hair"
    result=service.apply(
        plan,meaning="paired_image_knowledge",
        execution=plan.write_decision.execution(
            current_policy_fingerprint="policy-a",
        ),
    )

    assert result.status=="complete"
    assert result.meaning=="paired_image_knowledge"
    assert image.with_suffix(".txt").read_bytes()==b"blue eyes,  solo\r\n"
    saved=ImageRecord(image).annotation
    assert "red hair" not in saved.all_structured_tags()
    assert saved.confirmed_absent==["red hair"]
    assert saved.export_excluded==[]
    assert saved.scene["environment"]==["night"]
    assert saved.plain_language==["A person stands outside."]
    assert saved.source["raw_training_txt"]["verbatim"]=="red hair, night"
    assert saved.standard_metadata=={"width":1024}
    assert image.read_bytes()==original_image
    assert result.recovery_manifest is not None
    assert result.image_knowledge_recovery_manifest is not None

    restored=service.restore_paired(plan,result.recovery_manifest)
    assert restored.status=="restored"
    assert image.with_suffix(".txt").read_bytes()==original_txt
    assert image.with_suffix(".tags.json").read_bytes()==original_sidecar
    assert service.restore_paired(
        plan,result.recovery_manifest,
    ).status=="already_restored"


def test_next_preview_finishes_interrupted_paired_restore_after_txt(
    monkeypatch,tmp_path,
):
    image,_record=_source_fixture(tmp_path)
    source=image.with_suffix(".txt")
    sidecar=image.with_suffix(".tags.json")
    original_txt=source.read_bytes()
    original_sidecar=sidecar.read_bytes()
    backup=tmp_path/"protected"
    decision=_decision(backup_enabled=True,backup_directory=backup)
    service=SourceCorrectionService()
    plan=service.plan_txt_tag_removal(
        image,"red hair",write_decision=decision,
    )
    result=service.apply(plan,meaning="paired_image_knowledge")
    corrected_sidecar=sidecar.read_bytes()
    real_atomic=source_correction._atomic_verified_bytes

    def interrupt_after_txt(path,payload,**kwargs):
        real_atomic(path,payload,**kwargs)
        if Path(path)==source and kwargs.get("label")=="Paired Training TXT restore":
            raise KeyboardInterrupt("synthetic inverse interruption")

    monkeypatch.setattr(
        source_correction,"_atomic_verified_bytes",interrupt_after_txt,
    )
    with pytest.raises(KeyboardInterrupt):
        service.restore_paired(plan,result.recovery_manifest)

    assert source.read_bytes()==original_txt
    assert sidecar.read_bytes()==corrected_sidecar
    recovery=json.loads(result.recovery_manifest.read_text(encoding="utf-8"))
    assert recovery["status"]=="restoring"
    assert recovery["recovery_direction"]=="restore"

    monkeypatch.setattr(source_correction,"_atomic_verified_bytes",real_atomic)
    refreshed=SourceCorrectionService().plan_txt_tag_removal(
        image,"red hair",write_decision=decision,
    )

    assert refreshed.disposition=="change"
    assert source.read_bytes()==original_txt
    assert sidecar.read_bytes()==original_sidecar
    recovery=json.loads(result.recovery_manifest.read_text(encoding="utf-8"))
    assert recovery["status"]=="restored_after_interruption"


def test_paired_restore_recovers_failure_after_sidecar_replacement(
    monkeypatch,tmp_path,
):
    image,_record=_source_fixture(tmp_path)
    source=image.with_suffix(".txt")
    sidecar=image.with_suffix(".tags.json")
    original_txt=source.read_bytes()
    original_sidecar=sidecar.read_bytes()
    service=SourceCorrectionService()
    plan=service.plan_txt_tag_removal(
        image,"red hair",write_decision=_decision(
            backup_enabled=True,backup_directory=tmp_path/"protected",
        ),
    )
    result=service.apply(plan,meaning="paired_image_knowledge")
    real_atomic=source_correction._atomic_verified_bytes

    def fail_after_sidecar(path,payload,**kwargs):
        real_atomic(path,payload,**kwargs)
        if (
            Path(path)==sidecar
            and kwargs.get("label")=="Paired Image Knowledge rollback"
        ):
            raise OSError("synthetic inverse sidecar status failure")

    monkeypatch.setattr(
        source_correction,"_atomic_verified_bytes",fail_after_sidecar,
    )
    restored=service.restore_paired(plan,result.recovery_manifest)

    assert restored.status=="restored"
    assert "synthetic inverse sidecar status failure" in restored.detail
    assert source.read_bytes()==original_txt
    assert sidecar.read_bytes()==original_sidecar
    recovery=json.loads(result.recovery_manifest.read_text(encoding="utf-8"))
    assert recovery["status"]=="restored_after_interruption"


def test_paired_false_fact_requires_verified_backup(tmp_path):
    image,_record=_source_fixture(tmp_path)

    plan=SourceCorrectionService().plan_txt_tag_removal(
        image,"red hair",write_decision=_decision(backup_enabled=False),
    )

    assert plan.disposition=="change"
    assert plan.paired_disposition=="blocked"
    assert plan.choices[1].availability=="unavailable"
    assert "requires a verified recovery" in plan.paired_detail


def test_paired_failure_restores_txt_and_image_knowledge(monkeypatch,tmp_path):
    image,_record=_source_fixture(tmp_path)
    source=image.with_suffix(".txt")
    sidecar=image.with_suffix(".tags.json")
    original_txt=source.read_bytes()
    original_sidecar=sidecar.read_bytes()
    service=SourceCorrectionService()
    plan=service.plan_txt_tag_removal(
        image,"red hair",write_decision=_decision(
            backup_enabled=True,
            backup_directory=tmp_path/"protected external writes",
        ),
    )
    real_atomic=source_correction._atomic_verified_bytes

    def fail_txt(path,payload,**kwargs):
        if Path(path)==source and kwargs.get("label")=="Paired Training TXT correction":
            raise OSError("synthetic paired TXT failure")
        real_atomic(path,payload,**kwargs)

    monkeypatch.setattr(source_correction,"_atomic_verified_bytes",fail_txt)
    result=service.apply(plan,meaning="paired_image_knowledge")

    assert result.status=="failed"
    assert "synthetic paired TXT failure" in result.detail
    assert "Both Training TXT and Image Knowledge were restored" in result.detail
    assert source.read_bytes()==original_txt
    assert sidecar.read_bytes()==original_sidecar


def test_paired_correction_holds_changed_image_knowledge(tmp_path):
    image,_record=_source_fixture(tmp_path)
    service=SourceCorrectionService()
    plan=service.plan_txt_tag_removal(
        image,"red hair",write_decision=_decision(
            backup_enabled=True,
            backup_directory=tmp_path/"protected external writes",
        ),
    )
    newer=ImageRecord(image)
    newer.annotation.sdxl_tags.append("newer fact")
    newer.modified=True
    newer.save_sidecar(force=True)

    result=service.apply(plan,meaning="paired_image_knowledge")

    assert result.status=="stale"
    assert "newer fact" in ImageRecord(image).annotation.sdxl_tags
    assert b"red hair" in image.with_suffix(".txt").read_bytes()


def test_next_preview_recovers_interrupted_paired_correction(
    monkeypatch,tmp_path,
):
    image,_record=_source_fixture(tmp_path)
    source=image.with_suffix(".txt")
    sidecar=image.with_suffix(".tags.json")
    original_txt=source.read_bytes()
    original_sidecar=sidecar.read_bytes()
    backup=tmp_path/"protected external writes"
    decision=_decision(backup_enabled=True,backup_directory=backup)
    service=SourceCorrectionService()
    plan=service.plan_txt_tag_removal(
        image,"red hair",write_decision=decision,
    )
    real_atomic=source_correction._atomic_verified_bytes

    def interrupt_before_txt(path,payload,**kwargs):
        if Path(path)==source and kwargs.get("label")=="Paired Training TXT correction":
            raise KeyboardInterrupt("synthetic process interruption")
        real_atomic(path,payload,**kwargs)

    monkeypatch.setattr(
        source_correction,"_atomic_verified_bytes",interrupt_before_txt,
    )
    with pytest.raises(KeyboardInterrupt):
        service.apply(plan,meaning="paired_image_knowledge")
    assert source.read_bytes()==original_txt
    assert sidecar.read_bytes()!=original_sidecar

    monkeypatch.setattr(source_correction,"_atomic_verified_bytes",real_atomic)
    refreshed=SourceCorrectionService().plan_txt_tag_removal(
        image,"red hair",write_decision=decision,
    )

    assert refreshed.disposition=="change"
    assert refreshed.paired_disposition=="change"
    assert source.read_bytes()==original_txt
    assert sidecar.read_bytes()==original_sidecar
    manifests=list((backup/"source-corrections").glob(
        "source_correction_*/recovery.json",
    ))
    assert len(manifests)==1
    assert json.loads(manifests[0].read_text(encoding="utf-8"))[
        "status"
    ]=="restored_after_interruption"


def test_paired_correction_resolves_reviewed_alias_identity(tmp_path):
    image,_record=_source_fixture(tmp_path,caption="blue eyes")
    knowledge=TagDatabase(tmp_path/"tags.json")
    canonical=knowledge.add_known_tag("blue eyes",category="appearance")
    canonical.aliases=["azure eyes"]
    knowledge._rebuild_lookup()
    knowledge.save()
    record=ImageRecord(image)
    record.annotation.sdxl_tags=["azure eyes"]
    record.modified=True
    record.save_sidecar(force=True)
    service=SourceCorrectionService(knowledge=knowledge)
    plan=service.plan_txt_tag_removal(
        image,"blue eyes",write_decision=_decision(
            backup_enabled=True,backup_directory=tmp_path/"protected",
        ),
    )

    result=service.apply(plan,meaning="paired_image_knowledge")

    assert result.status=="complete"
    saved=ImageRecord(image,known_tags=knowledge).annotation
    assert saved.sdxl_tags==[]
    assert saved.confirmed_absent==["azure eyes"]
    assert saved.tag_identities=={}
    assert image.with_suffix(".txt").read_text(encoding="utf-8")==""


def test_paired_restore_holds_newer_image_knowledge_without_touching_txt(tmp_path):
    image,_record=_source_fixture(tmp_path)
    service=SourceCorrectionService()
    plan=service.plan_txt_tag_removal(
        image,"red hair",write_decision=_decision(
            backup_enabled=True,backup_directory=tmp_path/"protected",
        ),
    )
    result=service.apply(plan,meaning="paired_image_knowledge")
    corrected_txt=image.with_suffix(".txt").read_bytes()
    newer=ImageRecord(image)
    newer.annotation.review_status="reviewed"
    newer.modified=True
    newer.save_sidecar(force=True)

    restored=service.restore_paired(plan,result.recovery_manifest)

    assert restored.status=="held"
    assert "Image Knowledge changed again" in restored.detail
    assert image.with_suffix(".txt").read_bytes()==corrected_txt
    assert ImageRecord(image).annotation.review_status=="reviewed"


def test_source_only_restore_rejects_a_paired_recovery_manifest(tmp_path):
    image,_record=_source_fixture(tmp_path)
    service=SourceCorrectionService()
    plan=service.plan_txt_tag_removal(
        image,"red hair",write_decision=_decision(
            backup_enabled=True,backup_directory=tmp_path/"protected",
        ),
    )
    result=service.apply(plan,meaning="paired_image_knowledge")
    corrected_txt=image.with_suffix(".txt").read_bytes()

    restored=service.restore(plan,result.recovery_manifest)

    assert restored.status=="failed"
    assert "must restore Training TXT and Image Knowledge together" in restored.detail
    assert image.with_suffix(".txt").read_bytes()==corrected_txt
    assert ImageRecord(image).annotation.confirmed_absent==["red hair"]


def test_paired_apply_does_not_overwrite_txt_changed_during_sidecar_write(
    monkeypatch,tmp_path,
):
    image,_record=_source_fixture(tmp_path)
    source=image.with_suffix(".txt")
    sidecar=image.with_suffix(".tags.json")
    original_sidecar=sidecar.read_bytes()
    service=SourceCorrectionService()
    plan=service.plan_txt_tag_removal(
        image,"red hair",write_decision=_decision(
            backup_enabled=True,backup_directory=tmp_path/"protected",
        ),
    )
    real_apply=service.recovery_service.apply

    def change_source_after_sidecar(*args,**kwargs):
        result=real_apply(*args,**kwargs)
        source.write_text("newer external source",encoding="utf-8")
        return result

    monkeypatch.setattr(
        service.recovery_service,"apply",change_source_after_sidecar,
    )
    result=service.apply(plan,meaning="paired_image_knowledge")

    assert result.status=="failed"
    assert "newer source was not overwritten" in result.detail
    assert source.read_text(encoding="utf-8")=="newer external source"
    assert sidecar.read_bytes()==original_sidecar


def test_exact_txt_tag_correction_accepts_tag_only_app_projection(tmp_path):
    image,record=_source_fixture(tmp_path)
    caption=image.with_suffix(".txt").read_bytes().decode("utf-8")
    record.annotation.projection_state["txt"]={
        "writer":"tag_manager","status":"verified",
        "content_sha256":text_sha256(caption),
        "sdxl_tags":["blue eyes","red hair","solo"],
        "plain_language":[],
    }
    record.modified=True; record.save_sidecar(force=True)

    plan=SourceCorrectionService().plan_txt_tag_removal(
        image,"red hair",write_decision=_decision(),
    )

    assert plan.disposition=="change"
    assert plan.updated_text=="blue eyes,  solo\r\n"
    assert plan.app_owned_projection
    assert "intentionally out of date" in plan.choices[0].detail


def test_txt_source_correction_rejects_stale_source_authority_and_policy(tmp_path):
    image,record=_source_fixture(tmp_path)
    service=SourceCorrectionService()
    plan=service.plan_txt_tag_removal(
        image,"red hair",write_decision=_decision(policy="policy-a"),
    )
    image.with_suffix(".txt").write_text(
        "blue eyes, red hair, newer tag",encoding="utf-8",
    )
    stale=service.apply(plan,execution=plan.write_decision.execution(
        current_policy_fingerprint="policy-a",
    ))
    assert stale.status=="stale"
    assert "newer tag" in image.with_suffix(".txt").read_text(encoding="utf-8")

    image.with_suffix(".txt").write_text(
        "blue eyes,  red hair,solo\r\n",encoding="utf-8",newline="",
    )
    plan=service.plan_txt_tag_removal(
        image,"red hair",write_decision=_decision(policy="policy-a"),
    )
    record=ImageRecord(image)
    record.annotation.sdxl_tags.append("new confirmed fact")
    record.modified=True; record.save_sidecar(force=True)
    assert service.apply(plan,execution=plan.write_decision.execution(
        current_policy_fingerprint="policy-a",
    )).status=="stale"
    assert service.apply(plan,execution=plan.write_decision.execution(
        current_policy_fingerprint="policy-b",
    )).status=="stale"


def test_txt_source_correction_is_conservative_for_unsupported_or_unprotected_scope(tmp_path):
    image,_record=_source_fixture(
        tmp_path,caption=(
            "blue eyes, red hair, A character stands near the ocean."
        ),
    )
    service=SourceCorrectionService()
    mixed=service.plan_txt_tag_removal(
        image,"red hair",write_decision=_decision(),
    )
    assert mixed.disposition=="unsupported"
    assert "profile-based regeneration" in mixed.detail

    image.with_suffix(".txt").write_text(
        "blue eyes, red hair",encoding="utf-8",
    )
    protected=service.plan_txt_tag_removal(
        image,"red hair",write_decision=_decision(backup_enabled=True),
    )
    assert protected.disposition=="blocked"
    assert "backup folder" in protected.detail
    missing=service.plan_txt_tag_removal(
        image,"not present",write_decision=_decision(),
    )
    assert missing.disposition=="current"


def test_unprotected_txt_correction_requires_exact_privacy_confirmation(tmp_path):
    image,_record=_source_fixture(tmp_path)
    service=SourceCorrectionService()
    plan=service.plan_txt_tag_removal(
        image,"red hair",write_decision=_decision(privacy_required=True),
    )

    blocked=service.apply(plan)
    assert blocked.status=="blocked"
    assert b"red hair" in image.with_suffix(".txt").read_bytes()

    applied=service.apply(
        plan,execution=plan.write_decision.execution(privacy_confirmed=True),
    )
    assert applied.status=="complete"
    assert applied.recovery_manifest is None
    assert image.with_suffix(".txt").read_bytes()==b"blue eyes,  solo\r\n"


def test_source_correction_restore_holds_newer_txt(tmp_path):
    image,_record=_source_fixture(tmp_path)
    backup=tmp_path/"protected external writes"
    service=SourceCorrectionService()
    plan=service.plan_txt_tag_removal(
        image,"red hair",write_decision=_decision(
            backup_enabled=True,backup_directory=backup,
        ),
    )
    result=service.apply(plan)
    assert result.status=="complete"
    image.with_suffix(".txt").write_text(
        "newer external caption",encoding="utf-8",
    )

    restore=service.restore(plan,result.recovery_manifest)
    assert restore.status=="held"
    assert image.with_suffix(".txt").read_text(encoding="utf-8")==(
        "newer external caption"
    )


def test_source_correction_backup_failure_prevents_txt_write(monkeypatch,tmp_path):
    image,_record=_source_fixture(tmp_path)
    original=image.with_suffix(".txt").read_bytes()
    service=SourceCorrectionService()
    plan=service.plan_txt_tag_removal(
        image,"red hair",write_decision=_decision(
            backup_enabled=True,
            backup_directory=tmp_path/"protected external writes",
        ),
    )

    monkeypatch.setattr(
        "core.source_correction._copy_verified",
        lambda *_args,**_kwargs:(_ for _ in ()).throw(OSError("copy failed")),
    )
    result=service.apply(plan)

    assert result.status=="failed" and "copy failed" in result.detail
    assert image.with_suffix(".txt").read_bytes()==original


def test_unprotected_write_failure_attempts_exact_in_memory_restore(monkeypatch,tmp_path):
    image,_record=_source_fixture(tmp_path)
    source=image.with_suffix(".txt")
    original=source.read_bytes()
    service=SourceCorrectionService()
    plan=service.plan_txt_tag_removal(
        image,"red hair",write_decision=_decision(),
    )
    real_atomic=source_correction._atomic_verified_bytes
    writes=0

    def fail_after_first_write(path,payload,**kwargs):
        nonlocal writes
        writes+=1
        if writes==1:
            real_atomic(path,payload,**kwargs)
            raise OSError("simulated verification failure")
        real_atomic(path,payload,**kwargs)

    monkeypatch.setattr(
        source_correction,"_atomic_verified_bytes",fail_after_first_write,
    )
    result=service.apply(plan)

    assert result.status=="failed"
    assert "simulated verification failure" in result.detail
    assert source.read_bytes()==original


def test_recovery_setup_failure_closes_journal_and_removes_partial_backup(
    monkeypatch,tmp_path,
):
    image,_record=_source_fixture(tmp_path)
    source=image.with_suffix(".txt")
    original=source.read_bytes()
    backup=tmp_path/"protected external writes"
    service=SourceCorrectionService()
    plan=service.plan_txt_tag_removal(
        image,"red hair",write_decision=_decision(
            backup_enabled=True,backup_directory=backup,
        ),
    )
    real_atomic=source_correction._atomic_verified_bytes
    writes=0

    def fail_second_manifest_write(path,payload,**kwargs):
        nonlocal writes
        writes+=1
        if writes==2:
            raise OSError("manifest update failed")
        real_atomic(path,payload,**kwargs)

    monkeypatch.setattr(
        source_correction,"_atomic_verified_bytes",fail_second_manifest_write,
    )
    result=service.apply(plan)

    journal=OperationJournal(
        backup/"source-corrections"/"operation_journal.jsonl"
    )
    assert result.status=="failed"
    assert journal.latest(kind="source_correction").status=="failed"
    assert not (backup/"source-corrections"/result.operation_id).exists()
    assert source.read_bytes()==original


def test_restore_rejects_manifest_outside_configured_recovery_root(tmp_path):
    image,_record=_source_fixture(tmp_path)
    backup=tmp_path/"protected external writes"
    service=SourceCorrectionService()
    plan=service.plan_txt_tag_removal(
        image,"red hair",write_decision=_decision(
            backup_enabled=True,backup_directory=backup,
        ),
    )
    result=service.apply(plan)
    assert result.status=="complete"
    forged=tmp_path/result.operation_id/"recovery.json"
    forged.parent.mkdir()
    forged.write_bytes(result.recovery_manifest.read_bytes())

    restore=service.restore(plan,forged)

    assert restore.status=="failed"
    assert "outside the configured protected backup root" in restore.detail


def test_txt_source_correction_preserves_utf8_bom_and_removes_first_tag(tmp_path):
    image,_record=_source_fixture(tmp_path,caption="red hair, blue eyes\r\n")
    source=image.with_suffix(".txt")
    source.write_bytes(b"\xef\xbb\xbfred hair, blue eyes\r\n")
    service=SourceCorrectionService()
    plan=service.plan_txt_tag_removal(
        image,"red hair",write_decision=_decision(),
    )

    assert plan.disposition=="change"
    assert plan.utf8_bom
    assert plan.updated_bytes==b"\xef\xbb\xbfblue eyes\r\n"
    result=service.apply(plan)

    assert result.status=="complete"
    assert source.read_bytes()==b"\xef\xbb\xbfblue eyes\r\n"


def test_txt_source_correction_removes_every_exact_repeated_occurrence(tmp_path):
    image,_record=_source_fixture(
        tmp_path,caption="red hair, blue eyes,red_hair\r\nred hair",
    )
    service=SourceCorrectionService()
    plan=service.plan_txt_tag_removal(
        image,"red hair",write_decision=_decision(),
    )

    assert plan.occurrence_count==3
    assert plan.updated_text=="blue eyes"


def test_txt_source_correction_holds_read_only_and_symbolic_link_sources(tmp_path):
    image,_record=_source_fixture(tmp_path)
    source=image.with_suffix(".txt")
    original_mode=source.stat().st_mode
    try:
        source.chmod(stat.S_IREAD)
        read_only=SourceCorrectionService().plan_txt_tag_removal(
            image,"red hair",write_decision=_decision(),
        )
        assert read_only.disposition=="blocked"
        assert "read only" in read_only.detail
    finally:
        source.chmod(original_mode|stat.S_IWRITE)

    link_image=tmp_path/"linked.png"
    link_image.write_bytes(b"synthetic image")
    link_source=link_image.with_suffix(".txt")
    try:
        os.symlink(source,link_source)
    except OSError:
        pytest.skip("Symbolic links are unavailable for this Windows test user.")
    linked=SourceCorrectionService().plan_txt_tag_removal(
        link_image,"red hair",write_decision=_decision(),
    )
    assert linked.disposition=="blocked"
    assert "symbolic link" in linked.detail


def test_txt_source_correction_replans_after_missing_source(tmp_path):
    image,_record=_source_fixture(tmp_path)
    source=image.with_suffix(".txt")
    service=SourceCorrectionService()
    plan=service.plan_txt_tag_removal(
        image,"red hair",write_decision=_decision(),
    )
    source.unlink()

    result=service.apply(plan)

    assert result.status=="stale"
    assert not source.exists()


def test_txt_source_correction_holds_unavailable_source_authority(monkeypatch,tmp_path):
    image,_record=_source_fixture(tmp_path)
    source=image.with_suffix(".txt")
    real_fingerprint=source_correction._fingerprint

    def unavailable(path):
        if path==source:
            raise PermissionError("synthetic access denied")
        return real_fingerprint(path)

    monkeypatch.setattr(source_correction,"_fingerprint",unavailable)
    plan=SourceCorrectionService().plan_txt_tag_removal(
        image,"red hair",write_decision=_decision(),
    )

    assert plan.disposition=="blocked"
    assert "Training TXT is unavailable" in plan.detail
