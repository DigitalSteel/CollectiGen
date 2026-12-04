"""Native projection bookkeeping never falls back to raw saved-data rollback."""
from types import SimpleNamespace

import pytest

from core.image_record import ImageRecord
from core.history_workflow import HistoryCaptureOperation
from core.image_knowledge_reconciliation import ImageKnowledgeReconciliationService
from test_history_workflow import capture_rig
from test_metadata_backup import SyntheticMetadata


@pytest.fixture
def projection_rig(capture_rig):
    rig=capture_rig;image=rig.images[0]
    record=ImageRecord(image)
    record.annotation.plain_language=["A synthetic landscape."]
    record.annotation.source["raw_generator"]={"exact":"retained"}
    record.save_sidecar(force=True)
    metadata=SyntheticMetadata()
    service=ImageKnowledgeReconciliationService(metadata)
    operation=HistoryCaptureOperation(rig.configuration,[image],operation_kind="image_projection_bookkeeping")
    preview=service.preview(image,include_metadata=True)
    return SimpleNamespace(rig=rig,image=image,service=service,metadata=metadata,operation=operation,preview=preview)


def test_txt_projection_captures_bookkeeping_and_preserves_raw_evidence(projection_rig):
    t=projection_rig
    before=t.image.with_suffix(".tags.json").read_bytes()
    result=t.service.apply(t.preview,targets=("txt",),history_operation=t.operation)
    assert result.success and result.changed_targets==["txt"]
    assert result.recovery_manifest.is_relative_to(t.rig.history)
    assert not (t.image.parent/".tagmanager-backups").exists()
    context=t.operation.context_for(t.image)
    head=context.store.current_head(context.entity)
    base=context.store.version(context.entity,head.parent_id)
    assert context.store.payload(context.entity,base.snapshot)==before
    assert head.operation_id==t.operation.operation_id
    record=ImageRecord(t.image)
    assert record.annotation.projection_state["txt"]["status"]=="verified"
    assert record.annotation.source["raw_generator"]=={"exact":"retained"}


def test_native_projection_interruption_retains_sidecar_txt_and_private_recovery(projection_rig,monkeypatch):
    t=projection_rig;context=t.operation.context_for(t.image)
    monkeypatch.setattr(context.store,"commit",lambda *a:(_ for _ in ()).throw(OSError("Synthetic completion interruption")))
    monkeypatch.setattr(t.service,"restore",lambda *a:pytest.fail("Native projection invoked untracked whole-file rollback"))
    result=t.service.apply(t.preview,targets=("txt",),history_operation=t.operation)
    assert result.history_interrupted and result.errors and not result.recovered
    assert context.store.has_pending(context.entity)
    assert t.image.with_suffix(".txt").read_text(encoding="utf-8")==t.preview.expected_txt
    assert result.recovery_manifest.exists()
    assert ImageRecord(t.image).annotation.projection_state["txt"]["status"]=="verified"


def test_pending_projection_holds_before_backup_load_or_related_write(projection_rig,monkeypatch):
    t=projection_rig;context=t.operation.context_for(t.image)
    before=t.image.with_suffix(".tags.json").read_bytes()
    context.store.prepare(context.entity,before,b'{"pending":true}',operation_id="pending-first")
    monkeypatch.setattr(t.service,"_create_backup",lambda *a:pytest.fail("Pending projection created a backup"))
    result=t.service.apply(t.preview,targets=("txt",),history_operation=t.operation)
    assert result.history_interrupted and result.history_held
    assert not t.image.with_suffix(".txt").exists()
    assert t.image.with_suffix(".tags.json").read_bytes()==before


def test_native_metadata_requires_qualified_identity_transition_before_mutation(projection_rig):
    t=projection_rig
    before=t.image.read_bytes()
    record=ImageRecord(t.image,history_context=t.operation.context_for(t.image))
    result=t.service.apply(t.preview,targets=("txt","metadata"),record=record)
    assert result.history_held and not result.changed_targets and not result.recovered
    assert not t.metadata.write_calls and t.image.read_bytes()==before
    assert not t.image.with_suffix(".txt").exists()
    assert "qualified source-identity receipt" in result.errors[0]


def test_txt_projection_stale_preview_keeps_newer_sidecar(projection_rig):
    t=projection_rig
    record=ImageRecord(t.image);record.annotation.plain_language=["Newer draft saved elsewhere."]
    record.save_sidecar(force=True)
    before=t.image.with_suffix(".tags.json").read_bytes()
    result=t.service.apply(t.preview,targets=("txt",),history_operation=t.operation)
    assert result.errors and not result.changed_targets
    assert t.image.with_suffix(".tags.json").read_bytes()==before
    assert not t.image.with_suffix(".txt").exists()


def test_description_only_preview_preserves_explicit_unsaved_record(projection_rig):
    t=projection_rig
    record=ImageRecord(t.image,history_context=t.operation.context_for(t.image))
    record.annotation.plain_language=["Explicit unsaved Description without Tags."]
    assert not record
    before=record.sidecar_path.read_bytes()
    preview=t.service.preview(t.image,include_metadata=False,record=record)
    assert preview.expected_txt=="Explicit unsaved Description without Tags."
    assert record.sidecar_path.read_bytes()==before
