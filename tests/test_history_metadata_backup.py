"""Connected native Metadata backup/restore on generated PNG fixtures only."""
import json
from types import SimpleNamespace

import pytest

from core.history_workflow import HistoryCaptureOperation
from core.image_record import ImageRecord
from core.metadata_backup import MetadataBackupService
from test_history_projection_identity import projection
from test_history_workflow import capture_rig


@pytest.fixture
def backup(projection,tmp_path):
    t=projection
    service=MetadataBackupService(t.service,journal_path=tmp_path/"legacy.jsonl",
        history_operation_factory=lambda images:HistoryCaptureOperation(
            t.rig.configuration,images,operation_kind="managed_metadata_backup"))
    plan=service.preview([t.image],backup_enabled=True,backup_directory=tmp_path/"protected",
        external_policy_fingerprint="synthetic-policy")
    return SimpleNamespace(t=t,service=service,plan=plan,tmp=tmp_path,
        image_before=t.image.read_bytes(),record_before=t.image.with_suffix(".tags.json").read_bytes())


def apply(b):
    return b.service.apply(b.plan,external_policy_fingerprint="synthetic-policy")


def test_native_backup_restore_exact_bytes_uuid_and_separate_operations(backup):
    b=backup;t=b.t
    result=apply(b)
    assert result.changed==1 and not result.failed
    assert not (b.tmp/"legacy.jsonl").exists()
    assert not (b.plan.backup_directory/"metadata-backup"/"operations.jsonl").exists()
    payload=json.loads(result.recovery_manifest.read_text())
    assert payload["schema_version"]==2 and payload["native_history"]
    assert payload["entries"][0]["history"]["entity_id"]==t.context.entity.entity_id
    changed=ImageRecord(t.image)
    assert changed.annotation.projection_state["metadata"]["status"]=="verified"
    restored=b.service.restore_latest_for_plan(b.plan)
    assert restored.restored==[t.image] and not restored.held
    assert t.image.read_bytes()==b.image_before
    current=ImageRecord(t.image)
    assert current.annotation.to_dict()==json.loads(b.record_before)
    reopened=HistoryCaptureOperation(t.rig.configuration,[t.image],operation_kind="followup")
    context=reopened.context_for(t.image)
    assert context.entity.entity_id==t.context.entity.entity_id
    head=context.store.current_head(context.entity)
    assert head.operation_kind=="managed_metadata_restore"
    assert head.operation_id!=b.plan.history_operations[t.image].operation_id
    record=ImageRecord(t.image,history_context=context)
    record.annotation.plain_language=["A later saved Description."]
    record.save_sidecar(force=True)
    assert context.store.current_head(context.entity).parent_id==head.version_id


def test_native_backup_off_still_captures_private_recovery(backup):
    b=backup
    plan=b.service.preview([b.t.image],backup_enabled=False)
    result=b.service.apply(plan)
    assert result.changed==1 and result.recovery_manifest is None
    assert not (b.tmp/"legacy.jsonl").exists()
    context=plan.history_operations[b.t.image].context_for(b.t.image)
    assert context.store.current_head(context.entity).operation_id==context.operation_id
    assert list(b.t.rig.history.rglob("recovery.json"))


@pytest.mark.parametrize("mutation",["sidecar","same_bytes_replacement","history_head","backup"])
def test_native_restore_holds_foreign_or_newer_authority(backup,mutation):
    b=backup;t=b.t;result=apply(b)
    if mutation=="sidecar":
        record=ImageRecord(t.image);record.annotation.plain_language=["Newer"]
        record.save_sidecar(force=True)
    elif mutation=="same_bytes_replacement":
        other=t.image.with_name("replacement.png");other.write_bytes(t.image.read_bytes())
        other.replace(t.image)
    elif mutation=="history_head":
        context=b.plan.history_operations[t.image].context_for(t.image)
        record=ImageRecord(t.image,history_context=context)
        record.annotation.plain_language=["Later native change"];record.save_sidecar(force=True)
    else:
        payload=json.loads(result.recovery_manifest.read_text())
        (result.recovery_manifest.parent/payload["entries"][0]["image_backup"]).write_bytes(b"changed")
    image=t.image.read_bytes();sidecar=t.image.with_suffix(".tags.json").read_bytes()
    restored=b.service.restore_latest_for_plan(b.plan)
    assert restored.held==[t.image] and not restored.restored
    assert t.image.read_bytes()==image and t.image.with_suffix(".tags.json").read_bytes()==sidecar


def test_native_apply_pending_holds_before_external_backup(backup):
    b=backup;t=b.t
    context=b.plan.history_operations[t.image].context_for(t.image)
    context.store.prepare(context.entity,b.record_before,b'{"pending":true}',operation_id="pending")
    with pytest.raises(ValueError,match="interrupted"):
        apply(b)
    assert not b.plan.backup_directory.exists()
    assert t.image.read_bytes()==b.image_before


def test_native_plan_rejects_disabled_storage_before_any_backup(backup):
    b=backup;t=b.t
    settings=json.loads(t.rig.settings_path.read_bytes())
    next(iter(settings["history_storage"]["bindings"].values()))["enabled"]=False
    t.rig.settings_path.write_text(json.dumps(settings),encoding="utf-8")
    with pytest.raises(Exception,match="changed|disabled|configuration|storage"):
        apply(b)
    assert t.image.read_bytes()==b.image_before and not b.plan.backup_directory.exists()


def test_native_cancel_retains_completed_image_and_exact_remaining_scope(backup):
    b=backup;t=b.t
    second=t.rig.images[1]
    second.write_bytes(b.image_before)
    record=ImageRecord(second);record.annotation.sdxl_tags=["solo"]
    record.annotation.plain_language=["Second synthetic image."];record.save_sidecar(force=True)
    before=record.sidecar_path.read_bytes()
    plan=b.service.preview([t.image,second],backup_enabled=True,backup_directory=b.plan.backup_directory)
    cancelled=[False]
    result=b.service.apply(plan,should_cancel=lambda:cancelled[0],
        progress=lambda *args:cancelled.__setitem__(0,True))
    assert result.cancelled and [item.disposition for item in result.items]==["verified","not_processed"]
    assert second.read_bytes()==b.image_before and record.sidecar_path.read_bytes()==before
    restored=b.service.restore_latest_for_plan(plan)
    assert restored.restored==[t.image] and not restored.held
    assert second.read_bytes()==b.image_before and record.sidecar_path.read_bytes()==before


def test_native_manifest_failure_never_raw_rolls_back(backup,monkeypatch):
    b=backup;t=b.t
    from core import metadata_backup as module
    original=module._write_manifest
    def fail_written(path,payload):
        if any(entry.get("state")=="written" for entry in payload.get("entries",())):
            raise OSError("Synthetic external recovery record interruption")
        return original(path,payload)
    monkeypatch.setattr(module,"_write_manifest",fail_written)
    monkeypatch.setattr(b.service,"_restore_entry",lambda *a:pytest.fail("Unqualified native rollback"))
    with pytest.raises(OSError,match="Synthetic"):
        apply(b)
    assert t.image.read_bytes()!=b.image_before
    context=b.plan.history_operations[t.image].context_for(t.image)
    assert context.store.current_head(context.entity).operation_id==context.operation_id


@pytest.mark.parametrize("point",["published_before_sidecar","sidecar_committed_before_manifest"])
def test_native_restore_restart_finishes_exact_receipt(backup,monkeypatch,point):
    b=backup;t=b.t;result=apply(b)
    if point=="published_before_sidecar":
        from core.image_record_recovery import ImageRecordRecoveryService
        def fail(*args,**kwargs):
            raise OSError("Synthetic crash after image publication")
        monkeypatch.setattr(ImageRecordRecoveryService,"restore_saved_record",fail)
    else:
        from core import metadata_backup as module
        original=module._write_manifest
        def fail(path,payload):
            if any(entry.get("state")=="restored" for entry in payload.get("entries",())):
                raise OSError("Synthetic crash after canonical completion")
            return original(path,payload)
        monkeypatch.setattr(module,"_write_manifest",fail)
    try:
        first=b.service.restore_latest_for_plan(b.plan)
        assert first.held==[t.image]
    except OSError as exc:
        assert "Synthetic crash" in str(exc)
    assert t.image.read_bytes()==b.image_before
    monkeypatch.undo()
    # A newly opened preview freezes configuration again; no cached context is
    # needed to recognize the persisted publication and exact native head.
    fresh=b.service.preview([t.image],backup_enabled=True,backup_directory=b.plan.backup_directory)
    restored=b.service.restore_latest_for_plan(fresh)
    assert restored.restored==[t.image] and not restored.held
    assert ImageRecord(t.image).annotation.to_dict()==json.loads(b.record_before)


def test_legacy_receipt_cannot_replace_newly_enrolled_image(backup):
    b=backup;t=b.t
    legacy=MetadataBackupService(t.service)
    plan=legacy.preview([t.image],backup_enabled=True,backup_directory=b.plan.backup_directory)
    # Use the legacy writer only on this generated fixture, before native
    # identity admission. Its receipt deliberately lacks native authority.
    result=legacy.apply(plan)
    assert result.changed==1
    fresh=b.service.preview([t.image],backup_enabled=True,backup_directory=b.plan.backup_directory)
    with pytest.raises(ValueError,match="older Metadata backup"):
        b.service.restore_latest_for_plan(fresh)
