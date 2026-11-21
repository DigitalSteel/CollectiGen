from __future__ import annotations

import json

import pytest

from core.external_write_transaction import ExternalWriteDecision
from core.image_record import ImageRecord
from core.metadata_source_correction import ManagedMetadataCorrectionService


class SyntheticMetadata:
    """Same-format image fixture: pixels and foreign fields survive managed writes."""

    @staticmethod
    def _read(path):
        return json.loads(path.read_text(encoding="utf-8"))

    def read_embedded(self, image):
        raw = self._read(image)
        return {
            "tag_fields": dict(raw["tag_fields"]),
            "description_fields": dict(raw["description_fields"]),
            "raw_generation_fields": dict(raw["raw_generation_fields"]),
            "standard_metadata": dict(raw["standard_metadata"]),
        }

    def pixel_fingerprint(self,image):
        return self._read(image)["pixels"]

    def write_managed_xmp(self, image, *, tags=None, description=None):
        raw = self._read(image)
        if tags is not None:
            raw["tag_fields"]["Subject"] = list(tags)
        if description is not None:
            raw["description_fields"]["Description"] = description
        image.write_text(json.dumps(raw, sort_keys=True), encoding="utf-8")


def _image(tmp_path):
    tmp_path.mkdir(parents=True, exist_ok=True)
    image = tmp_path / "sample.png"
    image.write_text(json.dumps({
        "pixels": "unchanged", "tag_fields": {"Subject": ["red hair", "blue eyes"], "Keywords": ["foreign"]},
        "description_fields": {"Description": "First sentence.\n\nSecond sentence.", "Caption-Abstract": "foreign description"},
        "raw_generation_fields": {"Parameters": "exact generator payload"}, "standard_metadata": {"ImageWidth": 1024},
    }, sort_keys=True), encoding="utf-8")
    image.with_suffix(".tags.json").write_text('{"sdxl_tags":["red hair"]}\n', encoding="utf-8")
    return image


def _decision(tmp_path, *, backup=True):
    return ExternalWriteDecision.from_values(
        policy_fingerprint="policy", backup_enabled=backup,
        backup_directory=tmp_path / "protected" if backup else None,
    )


def test_subject_removal_preserves_foreign_metadata_and_sidecar(tmp_path):
    image = _image(tmp_path); sidecar = image.with_suffix(".tags.json").read_bytes()
    service = ManagedMetadataCorrectionService(SyntheticMetadata())
    plan = service.plan(image, "red hair", value_kind="tag", source_field="XMP:Subject", write_decision=_decision(tmp_path))
    assert plan.will_write and plan.occurrence_count == 1
    result = service.apply(plan, plan.write_decision.execution(current_policy_fingerprint="policy"))
    assert result.status == "complete"
    values = SyntheticMetadata().read_embedded(image)
    assert values["tag_fields"] == {"Subject": ["blue eyes"], "Keywords": ["foreign"]}
    assert values["description_fields"]=={
        "Description":"First sentence.\n\nSecond sentence.",
        "Caption-Abstract":"foreign description",
    }
    assert values["raw_generation_fields"]["Parameters"] == "exact generator payload"
    assert image.with_suffix(".tags.json").read_bytes() == sidecar
    assert service.restore(plan, result.recovery_manifest).status == "restored"


def test_description_removal_is_blank_line_exact_and_holds_unsupported_fields(tmp_path):
    image = _image(tmp_path); service = ManagedMetadataCorrectionService(SyntheticMetadata())
    plan = service.plan(image, "Second sentence.", value_kind="description", source_field="XMP:Description", write_decision=_decision(tmp_path, backup=False))
    assert plan.will_write and plan.updated_text == "First sentence."
    assert service.apply(plan, plan.write_decision.execution(current_policy_fingerprint="policy")).status == "complete"
    assert SyntheticMetadata().read_embedded(image)["description_fields"]["Description"] == "First sentence."
    bad = service.plan(image, "foreign", value_kind="tag", source_field="IPTC:Keywords", write_decision=_decision(tmp_path))
    assert bad.disposition == "unsupported"


def test_scalar_subject_and_last_description_are_supported(tmp_path):
    image=_image(tmp_path)
    raw=SyntheticMetadata._read(image)
    raw["tag_fields"]["Subject"]="red hair"
    raw["description_fields"]["Description"]="First sentence."
    image.write_text(json.dumps(raw,sort_keys=True),encoding="utf-8")
    service=ManagedMetadataCorrectionService(SyntheticMetadata())

    subject=service.plan(
        image,"red hair",value_kind="tag",source_field="XMP:Subject",
        write_decision=_decision(tmp_path,backup=False),
    )
    assert subject.will_write and subject.updated_values==()
    assert service.apply(
        subject,subject.write_decision.execution(current_policy_fingerprint="policy"),
    ).status=="complete"

    description=service.plan(
        image,"First sentence.",value_kind="description",
        source_field="XMP:Description",
        write_decision=_decision(tmp_path,backup=False),
    )
    assert description.will_write and description.updated_text==""
    assert service.apply(
        description,
        description.write_decision.execution(current_policy_fingerprint="policy"),
    ).status=="complete"


def test_stale_failure_rollback_and_newer_restore_hold(monkeypatch, tmp_path):
    image = _image(tmp_path); metadata = SyntheticMetadata(); service = ManagedMetadataCorrectionService(metadata)
    plan = service.plan(image, "red hair", value_kind="tag", source_field="XMP:Subject", write_decision=_decision(tmp_path))
    image.write_text(image.read_text(encoding="utf-8") + " ", encoding="utf-8")
    assert service.apply(plan, plan.write_decision.execution(current_policy_fingerprint="policy")).status == "stale"
    image = _image(tmp_path / "fresh"); service = ManagedMetadataCorrectionService(metadata)
    plan = service.plan(image, "red hair", value_kind="tag", source_field="XMP:Subject", write_decision=_decision(tmp_path / "fresh"))
    original = image.read_bytes()
    import core.metadata_source_correction as module
    real_replace = module.os.replace
    def fail_replace(source, target):
        real_replace(source, target)
        if target == image:
            raise OSError("synthetic replace failure")
    monkeypatch.setattr(module.os, "replace", fail_replace)
    failed = service.apply(plan, plan.write_decision.execution(current_policy_fingerprint="policy"))
    assert failed.status == "failed" and image.read_bytes() == original
    monkeypatch.setattr(module.os, "replace", real_replace)
    # Rollback restores bytes, but its replacement necessarily invalidates the
    # preview timestamp; a new preview is required before retrying.
    plan = service.plan(image, "red hair", value_kind="tag", source_field="XMP:Subject", write_decision=_decision(tmp_path / "fresh"))
    result = service.apply(plan, plan.write_decision.execution(current_policy_fingerprint="policy"))
    assert result.status == "complete"
    image.write_bytes(b"newer external image")
    assert service.restore(plan, result.recovery_manifest).status == "held"


def test_recover_pending_marks_post_replace_interruption_complete(monkeypatch, tmp_path):
    image = _image(tmp_path); service = ManagedMetadataCorrectionService(SyntheticMetadata())
    plan = service.plan(image, "red hair", value_kind="tag", source_field="XMP:Subject", write_decision=_decision(tmp_path))
    import core.metadata_source_correction as module
    real_replace = module.os.replace

    def interrupt_after_replace(source, target):
        real_replace(source, target)
        if target == image:
            raise KeyboardInterrupt("synthetic interruption")

    monkeypatch.setattr(module.os, "replace", interrupt_after_replace)
    with pytest.raises(KeyboardInterrupt):
        service.apply(plan, plan.write_decision.execution(current_policy_fingerprint="policy"))
    monkeypatch.setattr(module.os, "replace", real_replace)
    recovered = service.recover_pending(image, plan.backup_directory)
    assert recovered == (next(plan.backup_directory.glob("source-corrections/*/recovery.json")),)
    assert json.loads(recovered[0].read_text(encoding="utf-8"))["status"] == "complete_after_interruption"


def test_paired_subject_correction_updates_and_restores_both_authorities(tmp_path):
    image=_image(tmp_path)
    original_image=image.read_bytes()
    original_sidecar=image.with_suffix(".tags.json").read_bytes()
    service=ManagedMetadataCorrectionService(SyntheticMetadata())
    plan=service.plan(
        image,"red hair",value_kind="tag",source_field="XMP:Subject",
        write_decision=_decision(tmp_path),
    )

    assert plan.paired_disposition=="change"
    assert plan.choices[1].availability=="available"
    result=service.apply(
        plan,meaning="paired_image_knowledge",
        execution=plan.write_decision.execution(
            current_policy_fingerprint="policy",
        ),
    )

    assert result.status=="complete"
    assert result.meaning=="paired_image_knowledge"
    assert SyntheticMetadata().read_embedded(image)["tag_fields"]["Subject"]==[
        "blue eyes",
    ]
    saved=ImageRecord(image).annotation
    assert saved.sdxl_tags==[]
    assert saved.confirmed_absent==["red hair"]
    assert result.image_knowledge_recovery_manifest is not None
    restored=service.restore_paired(plan,result.recovery_manifest)
    assert restored.status=="restored"
    assert image.read_bytes()==original_image
    assert image.with_suffix(".tags.json").read_bytes()==original_sidecar


def test_paired_description_correction_preserves_evidence_and_other_metadata(
    tmp_path,
):
    image=_image(tmp_path)
    record=ImageRecord(image)
    record.annotation.plain_language=[
        "Second sentence.","An unrelated confirmed description.",
    ]
    record.annotation.source["raw_metadata"]={
        "Description":"First sentence.\n\nSecond sentence.",
    }
    record.modified=True; record.save_sidecar(force=True)
    original_image=image.read_bytes()
    original_sidecar=image.with_suffix(".tags.json").read_bytes()
    service=ManagedMetadataCorrectionService(SyntheticMetadata())
    plan=service.plan(
        image,"Second sentence.",value_kind="description",
        source_field="XMP:Description",write_decision=_decision(tmp_path),
    )

    assert plan.paired_disposition=="change"
    assert "not on this image" in plan.paired_detail
    result=service.apply(
        plan,meaning="paired_image_knowledge",
        execution=plan.write_decision.execution(
            current_policy_fingerprint="policy",
        ),
    )

    assert result.status=="complete"
    embedded=SyntheticMetadata().read_embedded(image)
    assert embedded["description_fields"]["Description"]=="First sentence."
    assert embedded["description_fields"]["Caption-Abstract"]=="foreign description"
    assert embedded["raw_generation_fields"]["Parameters"]=="exact generator payload"
    saved=ImageRecord(image).annotation
    assert saved.plain_language==["An unrelated confirmed description."]
    assert saved.source["rejected_descriptions"]==["Second sentence."]
    assert saved.source["raw_metadata"]["Description"]==(
        "First sentence.\n\nSecond sentence."
    )
    assert service.restore_paired(plan,result.recovery_manifest).status=="restored"
    assert image.read_bytes()==original_image
    assert image.with_suffix(".tags.json").read_bytes()==original_sidecar


def test_next_preview_recovers_interrupted_paired_metadata_before_image_write(
    monkeypatch,tmp_path,
):
    image=_image(tmp_path)
    original_image=image.read_bytes()
    original_sidecar=image.with_suffix(".tags.json").read_bytes()
    service=ManagedMetadataCorrectionService(SyntheticMetadata())
    decision=_decision(tmp_path)
    plan=service.plan(
        image,"red hair",value_kind="tag",source_field="XMP:Subject",
        write_decision=decision,
    )
    import core.metadata_source_correction as module
    real_replace=module.os.replace

    def interrupt_before_image(source,target):
        if target==image:
            raise KeyboardInterrupt("synthetic paired Metadata interruption")
        real_replace(source,target)

    monkeypatch.setattr(module.os,"replace",interrupt_before_image)
    with pytest.raises(KeyboardInterrupt):
        service.apply(
            plan,meaning="paired_image_knowledge",
            execution=plan.write_decision.execution(
                current_policy_fingerprint="policy",
            ),
        )
    assert image.read_bytes()==original_image
    assert image.with_suffix(".tags.json").read_bytes()!=original_sidecar

    monkeypatch.setattr(module.os,"replace",real_replace)
    refreshed=service.plan(
        image,"red hair",value_kind="tag",source_field="XMP:Subject",
        write_decision=decision,
    )

    assert refreshed.paired_disposition=="change"
    assert image.read_bytes()==original_image
    assert image.with_suffix(".tags.json").read_bytes()==original_sidecar
    manifest=next(
        (tmp_path/"protected"/"source-corrections").glob(
            "source_correction_*/recovery.json",
        )
    )
    assert json.loads(manifest.read_text(encoding="utf-8"))["status"]==(
        "restored_after_interruption"
    )


def test_paired_metadata_restore_holds_newer_image_without_touching_sidecar(
    tmp_path,
):
    image=_image(tmp_path)
    service=ManagedMetadataCorrectionService(SyntheticMetadata())
    plan=service.plan(
        image,"red hair",value_kind="tag",source_field="XMP:Subject",
        write_decision=_decision(tmp_path),
    )
    result=service.apply(
        plan,meaning="paired_image_knowledge",
        execution=plan.write_decision.execution(
            current_policy_fingerprint="policy",
        ),
    )
    corrected_sidecar=image.with_suffix(".tags.json").read_bytes()
    image.write_bytes(b"newer image bytes")

    restored=service.restore_paired(plan,result.recovery_manifest)

    assert restored.status=="held"
    assert "managed Metadata changed again" in restored.detail
    assert image.read_bytes()==b"newer image bytes"
    assert image.with_suffix(".tags.json").read_bytes()==corrected_sidecar


def test_paired_metadata_stale_after_staging_preserves_newer_sidecar_and_cleans_stage(
    monkeypatch,tmp_path,
):
    image=_image(tmp_path)
    original_image=image.read_bytes()
    metadata=SyntheticMetadata()
    service=ManagedMetadataCorrectionService(metadata)
    plan=service.plan(
        image,"red hair",value_kind="tag",source_field="XMP:Subject",
        write_decision=_decision(tmp_path),
    )
    real_write=metadata.write_managed_xmp

    def change_sidecar_after_stage(path,**kwargs):
        real_write(path,**kwargs)
        newer=ImageRecord(image)
        newer.annotation.review_status="reviewed"
        newer.modified=True; newer.save_sidecar(force=True)

    monkeypatch.setattr(metadata,"write_managed_xmp",change_sidecar_after_stage)
    result=service.apply(
        plan,meaning="paired_image_knowledge",
        execution=plan.write_decision.execution(
            current_policy_fingerprint="policy",
        ),
    )

    assert result.status=="stale"
    assert image.read_bytes()==original_image
    assert ImageRecord(image).annotation.review_status=="reviewed"
    assert not tuple(tmp_path.glob(".sample.*.metadata-paired-stage.png"))


def test_paired_metadata_detects_sidecar_change_after_image_write(
    monkeypatch,tmp_path,
):
    image=_image(tmp_path)
    original_image=image.read_bytes()
    service=ManagedMetadataCorrectionService(SyntheticMetadata())
    plan=service.plan(
        image,"red hair",value_kind="tag",source_field="XMP:Subject",
        write_decision=_decision(tmp_path),
    )
    import core.metadata_source_correction as module
    real_replace=module.os.replace
    changed={"value":False}

    def change_sidecar_after_image(source,target):
        real_replace(source,target)
        if target==image and not changed["value"]:
            changed["value"]=True
            newer=ImageRecord(image)
            newer.annotation.review_status="reviewed"
            newer.modified=True; newer.save_sidecar(force=True)

    monkeypatch.setattr(module.os,"replace",change_sidecar_after_image)
    result=service.apply(
        plan,meaning="paired_image_knowledge",
        execution=plan.write_decision.execution(
            current_policy_fingerprint="policy",
        ),
    )

    assert result.status=="failed"
    assert "after the paired Metadata write" in result.detail
    assert image.read_bytes()==original_image
    assert ImageRecord(image).annotation.review_status=="reviewed"


def test_paired_metadata_requires_protection_and_rolls_back_both_on_failure(
    monkeypatch,tmp_path,
):
    image=_image(tmp_path)
    service=ManagedMetadataCorrectionService(SyntheticMetadata())
    unprotected=service.plan(
        image,"red hair",value_kind="tag",source_field="XMP:Subject",
        write_decision=_decision(tmp_path,backup=False),
    )
    assert unprotected.paired_disposition=="blocked"
    assert unprotected.choices[1].availability=="unavailable"

    plan=service.plan(
        image,"red hair",value_kind="tag",source_field="XMP:Subject",
        write_decision=_decision(tmp_path),
    )
    original_image=image.read_bytes()
    original_sidecar=image.with_suffix(".tags.json").read_bytes()
    import core.metadata_source_correction as module
    real_replace=module.os.replace
    failed_once={"value":False}

    def fail_after_image_replace(source,target):
        real_replace(source,target)
        if target==image and not failed_once["value"]:
            failed_once["value"]=True
            raise OSError("synthetic paired Metadata failure")

    monkeypatch.setattr(module.os,"replace",fail_after_image_replace)
    result=service.apply(
        plan,meaning="paired_image_knowledge",
        execution=plan.write_decision.execution(
            current_policy_fingerprint="policy",
        ),
    )

    assert result.status=="failed"
    assert "synthetic paired Metadata failure" in result.detail
    assert "Metadata and Image Knowledge were restored" in result.detail
    assert image.read_bytes()==original_image
    assert image.with_suffix(".tags.json").read_bytes()==original_sidecar
