"""Native correction transactions use generated PNG/TXT fixtures only."""
from dataclasses import replace
from types import SimpleNamespace
from pathlib import Path

import pytest
from PIL import Image

from core.external_write_transaction import ExternalWriteDecision
from core.history_workflow import configured_capture
from core.image_record import ImageRecord
from core.source_correction import SourceCorrectionService,SourceCorrectionHistory,SOURCE_ONLY,PAIRED_IMAGE_KNOWLEDGE
from core.metadata_source_correction import ManagedMetadataCorrectionService
from core.projection_exclusion import TrainingProjectionExclusionService
from core.verified_transfer import VerifiedTransferEngine
from test_history_workflow import capture_rig
from test_history_projection_identity import PNGMetadata


class Metadata(PNGMetadata):
    def write_managed_xmp(self,path,*,tags=None,description=None):
        before=self.read_embedded(path)
        self.write_xmp(path,before["tag_fields"]["Subject"] if tags is None else tags,
            before["description_fields"]["Description"] if description is None else description)


@pytest.fixture
def correction(capture_rig,tmp_path):
    rig=capture_rig;image=rig.images[0]
    Image.new("RGB",(8,6),(20,40,60)).save(image)
    metadata=Metadata();metadata.write_xmp(image,["solo","smile"],"Synthetic description.")
    record=ImageRecord(image)
    record.annotation.sdxl_tags=["solo","smile"]
    record.annotation.plain_language=["Synthetic description."]
    record.annotation.extra_fields["unknown_future"]={"keep":[1,None,"exact"]}
    record.save_sidecar(force=True)
    image.with_suffix(".txt").write_bytes(b"solo, smile\r\n")
    state={"enabled":True}
    def factory(images):
        return configured_capture(rig.configuration,images,operation_kind="source_correction") if state["enabled"] else None
    decision=ExternalWriteDecision(backup_directory=tmp_path/"external")
    return SimpleNamespace(rig=rig,image=image,metadata=metadata,factory=factory,decision=decision,state=state)


def service(t,media):
    return (ManagedMetadataCorrectionService(t.metadata,history_operation_factory=t.factory)
        if media=="metadata" else SourceCorrectionService(history_operation_factory=t.factory))


def plan(t,s,media):
    if media=="metadata":return s.plan(t.image,"solo",value_kind="tag",source_field="XMP:Subject",write_decision=t.decision)
    return s.plan_txt_tag_removal(t.image,"solo",write_decision=t.decision)


@pytest.mark.parametrize("media",["txt","metadata"])
@pytest.mark.parametrize("meaning",[SOURCE_ONLY,PAIRED_IMAGE_KNOWLEDGE])
def test_apply_restore_reopen_exact_bytes_and_history(correction,media,meaning):
    t=correction;s=service(t,media);p=plan(t,s,media)
    assert p.will_write,p.detail
    original=p.source_path.read_bytes();facts=t.image.with_suffix(".tags.json").read_bytes()
    before=p.history_operation.context_for(t.image).entity
    result=s.apply(p,meaning=meaning)
    assert result.status=="complete",result.detail
    context=t.factory((t.image,)).context_for(t.image)
    assert context.entity.entity_id==before.entity_id
    assert (context.entity.source_token!=before.source_token)==(media=="metadata")
    saved=ImageRecord(t.image)
    assert ("solo" in saved.annotation.sdxl_tags)==(meaning==SOURCE_ONLY)
    assert saved.annotation.extra_fields["unknown_future"]=={"keep":[1,None,"exact"]}
    head=context.store.current_head(context.entity)
    assert (head is not None)==(meaning==PAIRED_IMAGE_KNOWLEDGE)
    if head:assert head.operation_id==result.operation_id
    restored=s.restore_paired(p,result.recovery_manifest) if meaning==PAIRED_IMAGE_KNOWLEDGE else s.restore(p,result.recovery_manifest)
    assert restored.status=="restored",restored.detail
    assert p.source_path.read_bytes()==original
    assert t.image.with_suffix(".tags.json").read_bytes()==facts
    reopened=t.factory((t.image,)).context_for(t.image)
    if head:
        inverse=reopened.store.current_head(reopened.entity)
        assert inverse.operation_id!=head.operation_id and inverse.restored_from==head.parent_id


@pytest.mark.parametrize("media",["txt","metadata"])
@pytest.mark.parametrize("direction",["apply","restore"])
def test_interrupted_pair_finishes_approved_missing_half(correction,monkeypatch,media,direction):
    t=correction;s=service(t,media);p=plan(t,s,media)
    original=p.source_path.read_bytes();facts=t.image.with_suffix(".tags.json").read_bytes()
    if direction=="restore":
        result=s.apply_paired(p);assert result.status=="complete",result.detail
    def crash(*a,**k):raise KeyboardInterrupt("after source before facts")
    with monkeypatch.context() as patch:
        patch.setattr(SourceCorrectionHistory,"_finish_facts",crash)
        with pytest.raises(KeyboardInterrupt):
            if direction=="restore":s.restore_paired(p,result.recovery_manifest)
            else:s.apply_paired(p)
    renewed=service(t,media);preview=plan(t,renewed,media)
    assert preview.disposition in {"change","current"},preview.detail
    if direction=="restore":
        assert p.source_path.read_bytes()==original
        assert t.image.with_suffix(".tags.json").read_bytes()==facts
    else:assert "solo" not in ImageRecord(t.image).annotation.sdxl_tags
    context=t.factory((t.image,)).context_for(t.image)
    assert not (renewed._history._directory(context)/"pending.json").exists()


@pytest.mark.parametrize("media",["txt","metadata"])
def test_interrupted_pair_holds_independent_saved_facts(correction,monkeypatch,media):
    t=correction;s=service(t,media);p=plan(t,s,media)
    with monkeypatch.context() as patch:
        patch.setattr(SourceCorrectionHistory,"_finish_facts",lambda *a:(_ for _ in ()).throw(KeyboardInterrupt()))
        with pytest.raises(KeyboardInterrupt):s.apply_paired(p)
    record=ImageRecord(t.image);record.annotation.plain_language.append("Independent later fact.");record.save_sidecar(force=True)
    changed=record.sidecar_path.read_bytes();source=p.source_path.read_bytes()
    preview=plan(t,service(t,media),media)
    assert preview.disposition=="held"
    assert record.sidecar_path.read_bytes()==changed and p.source_path.read_bytes()==source


@pytest.mark.parametrize("media",["txt","metadata"])
@pytest.mark.parametrize("enabled",[True,False])
def test_participation_change_never_falls_back(correction,media,enabled):
    t=correction;t.state["enabled"]=enabled;s=service(t,media);p=plan(t,s,media)
    assert p.will_write,p.detail
    before=p.source_path.read_bytes();facts=t.image.with_suffix(".tags.json").read_bytes()
    t.state["enabled"]=not enabled
    result=s.apply(p)
    assert result.status=="held" and "participation" in result.detail
    assert p.source_path.read_bytes()==before and t.image.with_suffix(".tags.json").read_bytes()==facts


@pytest.mark.parametrize("media",["txt","metadata"])
def test_equal_byte_replaced_image_cannot_use_old_preview(correction,media):
    t=correction;s=service(t,media);p=plan(t,s,media)
    copy=t.image.with_suffix(".replacement");copy.write_bytes(t.image.read_bytes());copy.replace(t.image)
    result=s.apply(p)
    assert result.status=="held"
    assert "solo" in ImageRecord(t.image).annotation.sdxl_tags


@pytest.mark.parametrize("media",["txt","metadata"])
def test_privacy_decision_remains_required(correction,media):
    t=correction;t.decision=ExternalWriteDecision.from_values(backup_directory=t.decision.backup_directory,
        privacy_confirmation_required=True,privacy_message="synthetic boundary")
    s=service(t,media);p=plan(t,s,media);before=p.source_path.read_bytes()
    assert s.apply(p).status=="held"
    assert p.source_path.read_bytes()==before
    result=s.apply(p,execution=t.decision.execution(privacy_confirmed=True))
    assert result.status=="complete",result.detail


@pytest.mark.parametrize("media",["txt","metadata"])
@pytest.mark.parametrize("boundary",["before_park","after_park","after_publish"])
def test_source_publication_fault_preserves_instances_and_recovers(correction,monkeypatch,media,boundary):
    t=correction;s=service(t,media);p=plan(t,s,media);source=p.source_path
    original=source.read_bytes();rename=VerifiedTransferEngine._rename_no_replace
    def crash(old,new):
        if boundary=="before_park" and old==source:raise KeyboardInterrupt()
        rename(old,new)
        if boundary=="after_park" and old==source:raise KeyboardInterrupt()
        if boundary=="after_publish" and new==source:raise KeyboardInterrupt()
    with monkeypatch.context() as patch:
        patch.setattr(VerifiedTransferEngine,"_rename_no_replace",staticmethod(crash))
        with pytest.raises(KeyboardInterrupt):s.apply_paired(p)
    preview=plan(t,service(t,media),media)
    assert preview.disposition in {"change","current"},preview.detail
    if boundary=="after_publish":assert "solo" not in ImageRecord(t.image).annotation.sdxl_tags
    else:assert source.read_bytes()==original and "solo" in ImageRecord(t.image).annotation.sdxl_tags


def test_managed_description_preserves_subject_and_unknown_metadata(correction):
    t=correction;s=service(t,"metadata")
    p=s.plan(t.image,"Synthetic description.",value_kind="description",source_field="XMP:Description",write_decision=t.decision)
    result=s.apply_paired(p)
    assert result.status=="complete",result.detail
    assert t.metadata.read_embedded(t.image)["tag_fields"]["Subject"]==["solo","smile"]
    assert ImageRecord(t.image).annotation.plain_language==[]


@pytest.mark.parametrize("native",[True,False])
def test_derived_generation_ids_do_not_stale_exact_metadata_preview(correction,monkeypatch,native):
    from core.generation_metadata import parse_generation_payload
    t=correction;t.state["enabled"]=native
    original_read=t.metadata.read_embedded
    def read_with_derived_record(path):
        value=original_read(path)
        value["raw_generation_fields"]={"Parameters":"Synthetic generator evidence"}
        value["generation_records"]=[parse_generation_payload("Synthetic generator evidence",source="Image metadata",source_field="Parameters").to_dict()]
        return value
    monkeypatch.setattr(t.metadata,"read_embedded",read_with_derived_record)
    first=t.metadata.read_embedded(t.image);second=t.metadata.read_embedded(t.image)
    assert first["generation_records"]!=second["generation_records"]
    assert first["raw_generation_fields"]==second["raw_generation_fields"]
    s=service(t,"metadata");p=plan(t,s,"metadata")
    before=t.image.read_bytes();facts=t.image.with_suffix(".tags.json").read_bytes()
    applied=s.apply_paired(p);assert applied.status=="complete",applied.detail
    assert t.metadata.read_embedded(t.image)["raw_generation_fields"]==first["raw_generation_fields"]
    restored=s.restore_paired(p,applied.recovery_manifest)
    assert restored.status=="restored",restored.detail
    assert t.image.read_bytes()==before and t.image.with_suffix(".tags.json").read_bytes()==facts


@pytest.mark.parametrize("enabled",[True,False])
def test_projection_exclusion_freezes_participation(correction,enabled):
    t=correction;t.state["enabled"]=enabled
    s=TrainingProjectionExclusionService(history_operation_factory=t.factory)
    p=s.plan(t.image,"solo");assert p.will_write,p.detail
    t.state["enabled"]=not enabled
    assert s.apply(p).status=="held"
    assert ImageRecord(t.image).annotation.export_excluded==[]


def test_projection_exclusion_captures_only_projection_decision(correction):
    t=correction;s=TrainingProjectionExclusionService(history_operation_factory=t.factory)
    original=t.image.read_bytes();txt=t.image.with_suffix(".txt").read_bytes()
    p=s.plan(t.image,"solo");result=s.apply(p)
    assert result.status=="complete",result.detail
    record=ImageRecord(t.image)
    assert "solo" in record.annotation.sdxl_tags and "solo" in record.annotation.export_excluded
    context=t.factory((t.image,)).context_for(t.image)
    assert context.store.current_head(context.entity).operation_id==p.history_operation.operation_id
    assert t.image.read_bytes()==original and t.image.with_suffix(".txt").read_bytes()==txt


def test_native_never_uses_general_journal_or_raw_paired_restore(correction,monkeypatch):
    import core.source_correction as module
    t=correction;s=service(t,"txt")
    def forbidden(*a,**k):pytest.fail("Native path entered legacy recovery")
    monkeypatch.setattr(module,"OperationJournal",forbidden)
    monkeypatch.setattr(SourceCorrectionService,"_restore_paired_sidecar",forbidden)
    p=plan(t,s,"txt");r=s.apply_paired(p);assert r.status=="complete",r.detail
    assert s.restore_paired(p,r.recovery_manifest).status=="restored"


def test_native_receipt_without_capture_is_not_legacy_restore_authority(correction):
    t=correction;s=service(t,"txt");p=plan(t,s,"txt");r=s.apply(p)
    assert r.status=="complete",r.detail
    legacy=SourceCorrectionService();result=legacy.restore(replace(p,history_operation=None),r.recovery_manifest)
    assert result.status in {"held","failed"}
    assert t.image.with_suffix(".txt").read_bytes()==p.updated_bytes


@pytest.mark.parametrize("media",["txt","metadata","exclusion"])
def test_unrelated_pending_blocks_planning_before_record_load(correction,monkeypatch,media):
    t=correction;context=t.factory((t.image,)).context_for(t.image)
    before=t.image.with_suffix(".tags.json").read_bytes()
    import json
    after=json.loads(before);after["unknown_future"]={"pending":True}
    context.store.prepare(context.entity,before,json.dumps(after).encode(),operation_id="a"*32)
    def forbidden(*a,**k):pytest.fail("Planner loaded a record with unrelated pending history")
    import core.source_correction as source_module
    import core.metadata_source_correction as metadata_module
    import core.projection_exclusion as exclusion_module
    for module in (source_module,metadata_module,exclusion_module):monkeypatch.setattr(module,"ImageRecord",forbidden)
    p=(TrainingProjectionExclusionService(history_operation_factory=t.factory).plan(t.image,"solo")
        if media=="exclusion" else plan(t,service(t,media),media))
    assert p.disposition=="held" and "interrupted saved history" in p.detail
    assert context.store.has_pending(context.entity)


@pytest.mark.parametrize("media",["txt","metadata"])
@pytest.mark.parametrize("boundary",["before_record","after_record"])
def test_canonical_capture_interruption_preserves_original_operation(correction,monkeypatch,media,boundary):
    from core.history_versions import HistoryStore
    import core.image_record_recovery as recovery
    t=correction;s=service(t,media);p=plan(t,s,media)
    def crash(*a,**k):raise KeyboardInterrupt("canonical capture interruption")
    with monkeypatch.context() as patch:
        if boundary=="after_record":patch.setattr(HistoryStore,"commit",crash)
        else:patch.setattr(recovery,"_atomic_write_text",crash)
        with pytest.raises(KeyboardInterrupt):s.apply_paired(p)
    preview=plan(t,service(t,media),media)
    assert preview.disposition=="current",preview.detail
    context=t.factory((t.image,)).context_for(t.image)
    head=context.store.current_head(context.entity)
    assert head.operation_id==p.history_operation.operation_id
    assert "solo" not in ImageRecord(t.image).annotation.sdxl_tags


def test_equal_byte_replaced_txt_is_not_preview_authority(correction):
    import os
    t=correction;s=service(t,"txt");p=plan(t,s,"txt")
    source=p.source_path;before=source.stat();replacement=source.with_suffix(".replacement")
    replacement.write_bytes(source.read_bytes());os.utime(replacement,ns=(before.st_atime_ns,before.st_mtime_ns));replacement.replace(source)
    result=s.apply(p)
    assert result.status=="held" and "instance" in result.detail
    assert source.read_bytes()==p.original_bytes


@pytest.mark.parametrize("media",["txt","metadata"])
@pytest.mark.parametrize("boundary",["before_record","after_record"])
def test_canonical_restore_interruption_reopens_exact_inverse(correction,monkeypatch,media,boundary):
    from core.history_versions import HistoryStore
    import core.image_record_recovery as recovery
    t=correction;s=service(t,media);p=plan(t,s,media)
    original=p.source_path.read_bytes();facts=t.image.with_suffix(".tags.json").read_bytes()
    applied=s.apply_paired(p);assert applied.status=="complete",applied.detail
    def crash(*a,**k):raise KeyboardInterrupt("canonical inverse interruption")
    with monkeypatch.context() as patch:
        patch.setattr(HistoryStore,"commit",crash) if boundary=="after_record" else patch.setattr(recovery,"_atomic_write_text",crash)
        with pytest.raises(KeyboardInterrupt):s.restore_paired(p,applied.recovery_manifest)
    preview=plan(t,service(t,media),media)
    assert preview.disposition=="change",preview.detail
    assert p.source_path.read_bytes()==original
    assert t.image.with_suffix(".tags.json").read_bytes()==facts
    context=t.factory((t.image,)).context_for(t.image)
    head=context.store.current_head(context.entity)
    assert head.operation_id!=applied.operation_id and head.restored_from
    assert not context.store.has_pending(context.entity)


@pytest.mark.parametrize("media",["txt","metadata"])
def test_changed_restore_source_retains_current_bytes(correction,media):
    t=correction;s=service(t,media);p=plan(t,s,media);result=s.apply_paired(p)
    assert result.status=="complete",result.detail
    replacement=p.source_path.with_suffix(".replacement");replacement.write_bytes(p.source_path.read_bytes());replacement.replace(p.source_path)
    current=p.source_path.read_bytes();facts=t.image.with_suffix(".tags.json").read_bytes()
    restored=s.restore_paired(p,result.recovery_manifest)
    assert restored.status=="held"
    assert p.source_path.read_bytes()==current and t.image.with_suffix(".tags.json").read_bytes()==facts


@pytest.mark.parametrize("media",["txt","metadata","exclusion"])
def test_new_unrelated_pending_blocks_apply_after_preview(correction,media):
    import json
    t=correction
    s=TrainingProjectionExclusionService(history_operation_factory=t.factory) if media=="exclusion" else service(t,media)
    p=s.plan(t.image,"solo") if media=="exclusion" else plan(t,s,media)
    context=p.history_operation.context_for(t.image)
    before=t.image.with_suffix(".tags.json").read_bytes();after=json.loads(before);after["unknown_future"]={"pending":True}
    context.store.prepare(context.entity,before,json.dumps(after).encode(),operation_id="b"*32)
    result=s.apply(p)
    assert result.status=="held" and "interrupted saved history" in result.detail
    assert context.store.has_pending(context.entity)
    assert t.image.with_suffix(".tags.json").read_bytes()==before


@pytest.mark.parametrize("media",["txt","metadata"])
def test_future_schema_pair_holds_before_changing_source(correction,media):
    import json
    t=correction;sidecar=t.image.with_suffix(".tags.json");raw=json.loads(sidecar.read_bytes());raw["schema_version"]=999
    sidecar.write_text(json.dumps(raw),encoding="utf-8")
    s=service(t,media);p=plan(t,s,media);original=p.source_path.read_bytes();facts=sidecar.read_bytes()
    result=s.apply_paired(p)
    assert result.status=="held"
    assert p.source_path.read_bytes()==original and sidecar.read_bytes()==facts


@pytest.mark.parametrize("media",["txt","metadata"])
def test_private_original_backup_damage_blocks_restore(correction,media):
    t=correction;s=service(t,media);p=plan(t,s,media);result=s.apply_paired(p)
    assert result.status=="complete",result.detail
    (result.recovery_manifest.parent/"source.before").write_bytes(b"damaged synthetic backup")
    before=p.source_path.read_bytes();facts=t.image.with_suffix(".tags.json").read_bytes()
    restored=s.restore_paired(p,result.recovery_manifest)
    assert restored.status=="held"
    assert p.source_path.read_bytes()==before and t.image.with_suffix(".tags.json").read_bytes()==facts


@pytest.mark.parametrize("media",["txt","metadata"])
def test_source_only_without_external_backup_retains_private_identity_receipt(correction,media):
    t=correction;t.decision=ExternalWriteDecision(backup_enabled=False)
    s=service(t,media);p=plan(t,s,media);original=p.source_path.read_bytes()
    result=s.apply(p)
    assert result.status=="complete",result.detail
    assert result.recovery_manifest.is_relative_to(t.rig.history)
    assert s.restore(p,result.recovery_manifest).status=="restored"
    assert p.source_path.read_bytes()==original


def test_selective_exclusion_restore_preserves_later_description_tags_and_sources(correction):
    from core.image_knowledge_history import ImageKnowledgeHistory,RestoreSelection,RestoreUnit
    t=correction;s=TrainingProjectionExclusionService(history_operation_factory=t.factory)
    image_bytes=t.image.read_bytes();txt=t.image.with_suffix(".txt").read_bytes()
    p=s.plan(t.image,"solo");result=s.apply(p)
    assert result.status=="complete",result.detail
    context=t.factory((t.image,)).context_for(t.image)
    after=context.store.current_head(context.entity)
    record=ImageRecord(t.image,history_context=context)
    record.annotation.plain_language.append("Later unrelated description.")
    record.save_sidecar(force=True)
    history=ImageKnowledgeHistory(context.store,authority_guard=context.authority_guard)
    selection=RestoreSelection(context.entity,after.parent_id,after.version_id,(RestoreUnit("exclusion"),),"operation")
    preview=history.preview_restore((selection,))
    assert not preview.items[0].held
    outcomes=history.apply_restore(preview,choices={context.entity.entity_id:"historical"})
    assert outcomes[0].status=="complete",outcomes[0].message
    current=ImageRecord(t.image)
    assert current.annotation.export_excluded==[]
    assert current.annotation.sdxl_tags==["solo","smile"]
    assert current.annotation.plain_language==["Synthetic description.","Later unrelated description."]
    assert t.image.read_bytes()==image_bytes and t.image.with_suffix(".txt").read_bytes()==txt
    restored=context.store.current_head(context.entity)
    assert restored.restored_units==("exclusion:solo",)
