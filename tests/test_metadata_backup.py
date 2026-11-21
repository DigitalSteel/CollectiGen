from __future__ import annotations

import json
from pathlib import Path

import pytest

from core import (
    ImageKnowledgeReconciliationService,ImageRecord,MetadataBackupService,
)


class SyntheticMetadata:
    def __init__(
        self,values=None,*,available=True,fail_readback=False,
        change_standard_metadata=False,
    ):
        self.values={str(Path(key).resolve()):dict(value) for key,value in (values or {}).items()}
        self.available=available
        self.fail_readback=fail_readback
        self.change_standard_metadata=change_standard_metadata
        self.write_calls=[]

    def is_available(self):
        return self.available

    @staticmethod
    def _value(tags=(),description=""):
        return {
            "tag_fields":{"Subject":list(tags)},
            "plain_language":[description] if description else [],
            "description_fields":{"Description":description},
            "raw_generation_fields":{"Parameters":"exact generator payload"},
            "generation_records":[],
            "standard_metadata":{"ImageWidth":1024,"CreatorTool":"Synthetic"},
        }

    def read_embedded(self,image):
        value=dict(self.values.get(str(Path(image).resolve()),self._value()))
        if self.fail_readback and self.write_calls:
            value["tag_fields"]={"Subject":["wrong read-back value"]}
        if self.change_standard_metadata and self.write_calls:
            value["standard_metadata"]={"ImageWidth":512,"CreatorTool":"Changed"}
        return value

    def write_xmp(self,image,tags,description=None):
        image=Path(image)
        self.write_calls.append((image,list(tags),description))
        image.write_bytes(image.read_bytes()+b"|managed-metadata")
        self.values[str(image.resolve())]=self._value(tags,description or "")


def _image(root: Path,name: str,tags=("solo",)) -> Path:
    image=root/name
    image.write_bytes(("image:"+name).encode("utf-8"))
    record=ImageRecord(image)
    record.annotation.sdxl_tags=list(tags)
    record.modified=True
    record.save_sidecar(force=True)
    return image


def _service(
    metadata: SyntheticMetadata,*,journal_path: Path|None=None,
) -> MetadataBackupService:
    return MetadataBackupService(
        ImageKnowledgeReconciliationService(metadata),journal_path=journal_path,
    )


def test_metadata_backup_plan_apply_and_exact_scope_restore_preserve_txt(tmp_path):
    changed=_image(tmp_path,"changed.png")
    current=_image(tmp_path,"current.png")
    changed_txt=changed.with_suffix(".txt")
    changed_txt.write_text("external caption",encoding="utf-8")
    metadata=SyntheticMetadata({
        changed:SyntheticMetadata._value([]),
        current:SyntheticMetadata._value(["solo"]),
    })
    service=_service(metadata)
    backup=tmp_path/"protected"
    before_image=changed.read_bytes()
    before_sidecar=changed.with_suffix(".tags.json").read_bytes()
    before_txt=changed_txt.read_bytes()
    current_image_mtime=current.stat().st_mtime_ns
    current_sidecar_mtime=current.with_suffix(".tags.json").stat().st_mtime_ns

    plan=service.preview(
        (changed,current),backup_enabled=True,backup_directory=backup,
        external_policy_fingerprint="policy-v1",
    )
    result=service.apply(plan,external_policy_fingerprint="policy-v1")

    assert plan.write_count==1 and plan.count("current")==1
    assert result.changed==1 and result.current==1 and result.failed==0
    assert result.recovery_manifest is not None and result.recovery_manifest.is_file()
    assert result.recovery_manifest.parent.parent==backup/"metadata-backup"
    assert changed_txt.read_bytes()==before_txt
    assert current.stat().st_mtime_ns==current_image_mtime
    assert current.with_suffix(".tags.json").stat().st_mtime_ns==current_sidecar_mtime
    saved=ImageRecord(changed)
    assert saved.annotation.sdxl_tags==["solo"]
    assert saved.annotation.projection_state["metadata"]["status"]=="verified"
    assert metadata.read_embedded(changed)["raw_generation_fields"]=={
        "Parameters":"exact generator payload",
    }
    assert metadata.read_embedded(changed)["standard_metadata"]=={
        "ImageWidth":1024,"CreatorTool":"Synthetic",
    }

    restored=service.restore_latest_for_plan(plan)

    assert restored.restored==[changed]
    assert changed.read_bytes()==before_image
    assert changed.with_suffix(".tags.json").read_bytes()==before_sidecar
    assert changed_txt.read_bytes()==before_txt


def test_required_metadata_backup_failure_stops_before_first_metadata_write(
    monkeypatch,tmp_path,
):
    first=_image(tmp_path,"first.png")
    second=_image(tmp_path,"second.png")
    metadata=SyntheticMetadata()
    service=_service(metadata)
    plan=service.preview(
        (first,second),backup_enabled=True,
        backup_directory=tmp_path/"protected",
        external_policy_fingerprint="policy-v1",
    )
    calls=[0]
    from core import metadata_backup as module
    original=module._copy_verified

    def fail_second_copy(source,destination,expected):
        calls[0]+=1
        if calls[0]==2:
            raise OSError("synthetic backup failure")
        return original(source,destination,expected)

    monkeypatch.setattr(module,"_copy_verified",fail_second_copy)

    with pytest.raises(OSError,match="synthetic backup failure"):
        service.apply(plan,external_policy_fingerprint="policy-v1")

    assert metadata.write_calls==[]
    assert first.read_bytes()==b"image:first.png"
    assert second.read_bytes()==b"image:second.png"


def test_metadata_readback_failure_uses_operation_local_rollback_when_policy_off(
    tmp_path,
):
    image=_image(tmp_path,"rollback.png")
    txt=image.with_suffix(".txt")
    txt.write_text("keep this TXT",encoding="utf-8")
    before_image=image.read_bytes()
    before_sidecar=image.with_suffix(".tags.json").read_bytes()
    metadata=SyntheticMetadata(fail_readback=True)
    service=_service(metadata)
    plan=service.preview(
        (image,),backup_enabled=False,external_policy_fingerprint="off-policy",
    )

    result=service.apply(plan,external_policy_fingerprint="off-policy")

    assert result.failed==1 and result.recovered==1
    assert result.recovery_manifest is None
    assert image.read_bytes()==before_image
    assert image.with_suffix(".tags.json").read_bytes()==before_sidecar
    assert txt.read_text(encoding="utf-8")=="keep this TXT"


def test_metadata_standard_field_change_fails_verification_and_rolls_back(tmp_path):
    image=_image(tmp_path,"standard-metadata.png")
    before_image=image.read_bytes()
    before_sidecar=image.with_suffix(".tags.json").read_bytes()
    service=_service(SyntheticMetadata(change_standard_metadata=True))
    plan=service.preview(
        (image,),backup_enabled=False,external_policy_fingerprint="off-policy",
    )

    result=service.apply(plan,external_policy_fingerprint="off-policy")

    assert result.failed==1 and result.recovered==1
    assert "Standard image Metadata changed" in result.items[0].detail
    assert image.read_bytes()==before_image
    assert image.with_suffix(".tags.json").read_bytes()==before_sidecar


def test_metadata_policy_off_keeps_redacted_operation_journal_without_recovery(
    tmp_path,
):
    image=_image(tmp_path,"private-name.png")
    journal=tmp_path/"user-data"/"metadata-operations.jsonl"
    service=_service(SyntheticMetadata(),journal_path=journal)
    plan=service.preview(
        (image,),backup_enabled=False,external_policy_fingerprint="off-policy",
    )

    result=service.apply(plan,external_policy_fingerprint="off-policy")

    assert result.changed==1 and result.recovery_manifest is None
    text=journal.read_text(encoding="utf-8")
    assert "private-name.png" not in text
    assert str(image) not in text
    assert service.operation_journal.latest(
        kind=service.JOURNAL_KIND,statuses=("complete",),
    ) is not None


def test_metadata_journal_failure_restores_verified_write_from_durable_backup(
    monkeypatch,tmp_path,
):
    image=_image(tmp_path,"journal-failure.png")
    before_image=image.read_bytes()
    before_sidecar=image.with_suffix(".tags.json").read_bytes()
    metadata=SyntheticMetadata()
    service=_service(metadata)
    plan=service.preview(
        (image,),backup_enabled=True,backup_directory=tmp_path/"protected",
        external_policy_fingerprint="policy-v1",
    )
    from core.operation_journal import OperationJournal
    monkeypatch.setattr(
        OperationJournal,"append_change",
        lambda *_args,**_kwargs:(_ for _ in ()).throw(
            OSError("synthetic journal failure")
        ),
    )

    result=service.apply(plan,external_policy_fingerprint="policy-v1")

    assert result.failed==1 and result.recovered==1
    assert image.read_bytes()==before_image
    assert image.with_suffix(".tags.json").read_bytes()==before_sidecar


def test_metadata_backup_refuses_stale_plan_and_changed_policy(tmp_path):
    image=_image(tmp_path,"stale.png")
    metadata=SyntheticMetadata()
    service=_service(metadata)
    backup=tmp_path/"protected"
    plan=service.preview(
        (image,),backup_enabled=True,backup_directory=backup,
        external_policy_fingerprint="policy-v1",
    )

    with pytest.raises(ValueError,match="protection changed"):
        service.apply(plan,external_policy_fingerprint="policy-v2")
    image.write_bytes(b"newer image")
    with pytest.raises(ValueError,match="changed after preview"):
        service.apply(plan,external_policy_fingerprint="policy-v1")

    assert metadata.write_calls==[]

    sidecar_image=_image(tmp_path,"stale-sidecar.png")
    sidecar_plan=service.preview(
        (sidecar_image,),backup_enabled=True,backup_directory=backup,
        external_policy_fingerprint="policy-v1",
    )
    record=ImageRecord(sidecar_image)
    record.annotation.sdxl_tags.append("newer confirmed tag")
    record.modified=True; record.save_sidecar(force=True)
    with pytest.raises(ValueError,match="changed after preview"):
        service.apply(sidecar_plan,external_policy_fingerprint="policy-v1")
    assert metadata.write_calls==[]


def test_metadata_backup_requires_privacy_confirmation_and_verified_space(tmp_path):
    image=_image(tmp_path,"privacy.png")
    metadata=SyntheticMetadata()
    service=_service(metadata)
    plan=service.preview(
        (image,),backup_enabled=True,backup_directory=tmp_path/"protected",
        external_policy_fingerprint="policy-v1",
    )
    plan.privacy_confirmation_required=True
    with pytest.raises(ValueError,match="cross-zone"):
        service.apply(plan,external_policy_fingerprint="policy-v1")

    plan.available_free_bytes=0
    with pytest.raises(OSError,match="insufficient verified free space"):
        service.apply(
            plan,privacy_confirmed=True,
            external_policy_fingerprint="policy-v1",
        )
    assert metadata.write_calls==[]


def test_metadata_backup_cancel_keeps_verified_partial_result_and_restores_it(
    tmp_path,
):
    first=_image(tmp_path,"first.png")
    second=_image(tmp_path,"second.png")
    before_first=first.read_bytes()
    metadata=SyntheticMetadata()
    service=_service(metadata)
    plan=service.preview(
        (first,second),backup_enabled=True,
        backup_directory=tmp_path/"protected",
        external_policy_fingerprint="policy-v1",
    )
    checks=[0]

    def cancel_after_first():
        checks[0]+=1
        return checks[0]>1

    result=service.apply(
        plan,external_policy_fingerprint="policy-v1",
        should_cancel=cancel_after_first,
    )

    assert result.cancelled and result.changed==1
    assert result.count("not_processed")==1
    assert len(metadata.write_calls)==1
    restored=service.restore_latest_for_plan(plan)
    assert restored.restored==[first]
    assert first.read_bytes()==before_first


def test_metadata_restore_is_all_or_nothing_when_any_image_is_newer(tmp_path):
    first=_image(tmp_path,"first.png")
    second=_image(tmp_path,"second.png")
    metadata=SyntheticMetadata()
    service=_service(metadata)
    plan=service.preview(
        (first,second),backup_enabled=True,
        backup_directory=tmp_path/"protected",
        external_policy_fingerprint="policy-v1",
    )
    result=service.apply(plan,external_policy_fingerprint="policy-v1")
    after_first=first.read_bytes()
    second.write_bytes(second.read_bytes()+b"|newer-user-change")

    restored=service.restore_latest_for_plan(plan)

    assert restored.restored==[]
    assert restored.held==[second]
    assert first.read_bytes()==after_first
    assert result.changed==2


def test_metadata_restore_failure_rolls_back_every_staged_target(monkeypatch,tmp_path):
    image=_image(tmp_path,"restore-fault.png")
    service=_service(SyntheticMetadata())
    plan=service.preview(
        (image,),backup_enabled=True,backup_directory=tmp_path/"protected",
        external_policy_fingerprint="policy-v1",
    )
    applied=service.apply(plan,external_policy_fingerprint="policy-v1")
    after_image=image.read_bytes()
    after_sidecar=image.with_suffix(".tags.json").read_bytes()
    from core import metadata_backup as module
    original=module.os.replace
    failed=[False]

    def fail_sidecar_restore(source,target):
        if (
            not failed[0]
            and Path(target)==image.with_suffix(".tags.json")
            and "metadata-restore.tmp" in Path(source).name
        ):
            failed[0]=True
            raise OSError("synthetic restore failure")
        return original(source,target)

    monkeypatch.setattr(module.os,"replace",fail_sidecar_restore)

    with pytest.raises(RuntimeError,match="All staged changes were rolled back"):
        service.restore_latest_for_plan(plan)

    assert image.read_bytes()==after_image
    assert image.with_suffix(".tags.json").read_bytes()==after_sidecar
    assert applied.recovery_manifest is not None


def test_metadata_recovery_rejects_malformed_and_redirected_records(tmp_path):
    image=_image(tmp_path,"untrusted.png")
    service=_service(SyntheticMetadata())
    plan=service.preview(
        (image,),backup_enabled=True,backup_directory=tmp_path/"protected",
        external_policy_fingerprint="policy-v1",
    )
    applied=service.apply(plan,external_policy_fingerprint="policy-v1")
    manifest=applied.recovery_manifest
    payload=json.loads(manifest.read_text(encoding="utf-8"))
    payload["entries"][0]["image_backup"]=str(tmp_path/"redirected-image.png")
    manifest.write_text(json.dumps(payload),encoding="utf-8")

    with pytest.raises(ValueError,match="missing or invalid"):
        service.restore_latest_for_plan(plan)

    payload["schema_version"]=999
    manifest.write_text(json.dumps(payload),encoding="utf-8")
    with pytest.raises(ValueError,match="invalid or mismatched contract"):
        service.latest_recovery_for_plan(plan)


def test_metadata_recovery_selects_only_the_matching_scope(tmp_path):
    first=_image(tmp_path,"first-scope.png")
    second=_image(tmp_path,"second-scope.png")
    backup=tmp_path/"protected"
    service=_service(SyntheticMetadata())
    first_plan=service.preview(
        (first,),backup_enabled=True,backup_directory=backup,
        external_policy_fingerprint="policy-v1",
    )
    first_result=service.apply(
        first_plan,external_policy_fingerprint="policy-v1",
    )
    second_plan=service.preview(
        (second,),backup_enabled=True,backup_directory=backup,
        external_policy_fingerprint="policy-v1",
    )
    second_result=service.apply(
        second_plan,external_policy_fingerprint="policy-v1",
    )

    assert service.latest_recovery_for_plan(first_plan)==first_result.recovery_manifest
    assert service.latest_recovery_for_plan(second_plan)==second_result.recovery_manifest


def test_metadata_preview_separates_unavailable_and_missing_authority(tmp_path):
    unsupported=_image(tmp_path,"unsupported.png")
    missing=tmp_path/"missing.png"
    missing.write_bytes(b"image")
    service=_service(SyntheticMetadata(available=False))

    plan=service.preview(
        (unsupported,missing),backup_enabled=False,
        external_policy_fingerprint="off-policy",
    )

    assert plan.count("unsupported")==1
    assert plan.count("missing")==1
    assert plan.write_count==0
