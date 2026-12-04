"""Qualified metadata writes on generated tiny PNG fixtures, never user data."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
import xml.etree.ElementTree as ET

import pytest
from PIL import Image,PngImagePlugin

from core.history_versions import HistoryError,_source_token
from core.history_workflow import HistoryCaptureOperation
from core.history_projection import prepare_projection,prepare_projection_from_backup,publish_projection
from core.image_knowledge_history import HistoryWriteInterrupted
from core.image_knowledge_reconciliation import ImageKnowledgeReconciliationService
from core.image_record import ImageRecord
from core.verified_transfer import VerifiedTransferEngine
from test_history_workflow import capture_rig

RDF="{http://www.w3.org/1999/02/22-rdf-syntax-ns#}"
DC="{http://purl.org/dc/elements/1.1/}"


class PNGMetadata:
    def __init__(self):self.damage="";self.write_calls=[]
    def is_available(self):return True
    def read_embedded(self,path):
        with Image.open(path) as image:
            info=dict(image.info); width,height=image.size
        tags=[];description=""
        if info.get("XML:com.adobe.xmp"):
            root=ET.fromstring(info["XML:com.adobe.xmp"])
            tags=[node.text or "" for field in root.iter(DC+"subject") for node in field.iter(RDF+"li")]
            description="\n\n".join(node.text or "" for field in root.iter(DC+"description") for node in field.iter(RDF+"li"))
        return {"tag_fields":{"Subject":tags},"description_fields":{"Description":description},
            "plain_language":[description] if description else [],"generation_records":[],
            "raw_generation_fields":{"Parameters":info.get("parameters","")},
            "standard_metadata":{"ImageWidth":width,"ImageHeight":height,"FileType":"PNG"}}
    def write_xmp(self,path,tags,description):
        self.write_calls.append(Path(path))
        with Image.open(path) as source:image=source.copy();info=dict(source.info)
        root=ET.Element(RDF+"RDF");entry=ET.SubElement(root,RDF+"Description")
        subject=ET.SubElement(ET.SubElement(entry,DC+"subject"),RDF+"Bag")
        for tag in tags:ET.SubElement(subject,RDF+"li").text=tag
        ET.SubElement(ET.SubElement(ET.SubElement(entry,DC+"description"),RDF+"Alt"),RDF+"li").text=description
        if self.damage=="pixels":image.putpixel((0,0),(255,0,0))
        if self.damage=="generator":info["parameters"]="changed generator"
        if self.damage=="unknown":info["unknown-evidence"]="changed unknown evidence"
        info["XML:com.adobe.xmp"]=ET.tostring(root,encoding="unicode")
        png=PngImagePlugin.PngInfo()
        for key,value in info.items():
            if isinstance(value,str):png.add_text(key,value)
        image.save(path,format="PNG",pnginfo=png);image.close()


@pytest.fixture
def projection(capture_rig):
    rig=capture_rig;image=rig.images[0]
    png=PngImagePlugin.PngInfo();png.add_text("parameters","exact unknown generator: raw\\nvalue")
    png.add_text("unknown-evidence","untouched text")
    Image.new("RGB",(12,8),(20,40,60)).save(image,pnginfo=png)
    metadata=PNGMetadata();service=ImageKnowledgeReconciliationService(metadata)
    operation=HistoryCaptureOperation(rig.configuration,(image,),operation_kind="image_projection_bookkeeping")
    context=operation.context_for(image)
    record=ImageRecord(image,history_context=context)
    record.annotation.sdxl_tags=["solo"];record.annotation.plain_language=["Synthetic description."]
    record.annotation.extra_fields["future_unknown"]={"exact":[1,None,"value"]}
    record.save_sidecar(force=True)
    preview=service.preview(image,record=record)
    return SimpleNamespace(rig=rig,image=image,metadata=metadata,service=service,operation=operation,context=context,record=record,preview=preview)


def prepared(t):
    _directory,manifest=t.service._create_backup(t.preview,["metadata"],t.rig.history/"projection-recovery")
    import json
    backup=next(Path(item["backup"]) for item in json.loads(manifest.read_text())["files"] if Path(item["original"])==t.image)
    return prepare_projection(t.context,t.image,t.metadata,t.preview,backup)


def reopened(t):
    return HistoryCaptureOperation(t.rig.configuration,(t.image,),operation_kind="manual_edit").context_for(t.image)


def backup_restore(t):
    import hashlib
    candidate=t.rig.history/"verified-previous.png";candidate.write_bytes(t.image.read_bytes())
    digest=hashlib.sha256(candidate.read_bytes()).hexdigest()
    result=t.service.apply(t.preview,targets=("metadata",),record=t.record,history_operation=t.operation)
    assert result.success
    t.context=t.operation.context_for(t.image)
    current=t.rig.history/"verified-current.png";current.write_bytes(t.image.read_bytes())
    return candidate,digest,current


def prepare_backup(t,values):
    candidate,digest,current=values
    return prepare_projection_from_backup(t.context,t.image,t.metadata,candidate_backup=candidate,
        expected_candidate_sha256=digest,current_backup=current)


def test_native_projection_renews_context_and_followup_save_keeps_uuid_and_versions(projection):
    t=projection;old=t.context.entity;before=t.record.sidecar_path.read_bytes()
    result=t.service.apply(t.preview,targets=("txt","metadata"),record=t.record,history_operation=t.operation)
    assert result.success and set(result.verified_targets)=={"txt","metadata"}
    context=t.operation.context_for(t.image)
    assert context is t.record.history_context and context.entity.entity_id==old.entity_id
    assert context.entity.source_token!=old.source_token
    assert t.metadata.read_embedded(t.image)["description_fields"]["Description"]=="Synthetic description."
    head=context.store.current_head(context.entity)
    assert context.store.payload(context.entity,context.store.version(context.entity,head.parent_id).snapshot)==before
    t.record.annotation.plain_language.append("A follow-up save.");t.record.save_sidecar(force=True)
    assert ImageRecord(t.image).annotation.extra_fields["future_unknown"]=={"exact":[1,None,"value"]}
    with pytest.raises(HistoryError):t.context.store.validate_entity(old)
    assert reopened(t).entity==context.entity


@pytest.mark.parametrize("damage",["pixels","generator","unknown"])
def test_failed_preservation_proof_never_changes_original_related_files(projection,damage):
    t=projection;t.metadata.damage=damage
    before=t.image.read_bytes();record=t.record.sidecar_path.read_bytes()
    result=t.service.apply(t.preview,targets=("txt","metadata"),history_operation=t.operation)
    assert result.history_held and result.errors
    assert t.image.read_bytes()==before and t.record.sidecar_path.read_bytes()==record
    assert not t.record.caption_path.exists()
    assert t.context.store.lookup(t.image)==t.context.entity


@pytest.mark.parametrize("boundary",["before_park","after_park","after_publish"])
@pytest.mark.parametrize("source",["writer","backup"])
def test_restart_recovers_only_witnessed_original_or_published_instance(projection,monkeypatch,boundary,source):
    t=projection;receipt=prepared(t) if source=="writer" else prepare_backup(t,backup_restore(t))
    original=VerifiedTransferEngine._rename_no_replace
    def crash(source,target):
        if boundary=="before_park":raise KeyboardInterrupt("before parking")
        original(source,target)
        if boundary=="after_park" and source==t.image:raise KeyboardInterrupt("after parking")
        if boundary=="after_publish" and target==t.image:raise KeyboardInterrupt("after publication")
    with monkeypatch.context() as patch:
        patch.setattr(VerifiedTransferEngine,"_rename_no_replace",staticmethod(crash))
        with pytest.raises(KeyboardInterrupt):publish_projection(t.context,t.image,receipt)
    context=reopened(t)
    expected=receipt.intent["new_token"] if boundary=="after_publish" else receipt.intent["old_token"]
    assert context.entity.entity_id==t.context.entity.entity_id and context.entity.source_token==expected
    assert not Path(receipt.intent["staged"]).exists() and not Path(receipt.intent["parked"]).exists()
    assert reopened(t).entity==context.entity


@pytest.mark.parametrize("endpoint",["source","stage"])
def test_equal_byte_foreign_instance_blocks_publication(projection,endpoint):
    t=projection;receipt=prepared(t)
    path=t.image if endpoint=="source" else Path(receipt.intent["staged"])
    replacement=path.with_name("foreign.tmp");replacement.write_bytes(path.read_bytes());replacement.replace(path)
    token=_source_token(path)
    with pytest.raises(HistoryError,match="replaced|identity changed"):publish_projection(t.context,t.image,receipt)
    assert _source_token(path)==token


@pytest.mark.parametrize("stale",["head","sidecar","configuration","backup"])
def test_stale_admission_holds_before_original_parking(projection,stale):
    t=projection;receipt=prepared(t);before=t.image.read_bytes()
    if stale=="head":
        t.record.annotation.plain_language.append("Later saved change");t.record.save_sidecar(force=True)
    elif stale=="sidecar":t.record.sidecar_path.write_bytes(t.record.sidecar_path.read_bytes()+b" ")
    elif stale=="configuration":t.rig.settings.ingest_directory=str(t.rig.history/"changed")
    else:Path(receipt.intent["backup"]).write_bytes(b"changed private backup")
    with pytest.raises((HistoryError,ValueError)):publish_projection(t.context,t.image,receipt)
    assert t.image.read_bytes()==before and not Path(receipt.intent["parked"]).exists()


def test_parked_or_current_foreign_occupancy_is_preserved_on_restart(projection,monkeypatch):
    t=projection;receipt=prepared(t);original=VerifiedTransferEngine._rename_no_replace
    def crash(source,target):
        original(source,target)
        if source==t.image:raise KeyboardInterrupt("parked")
    with monkeypatch.context() as patch:
        patch.setattr(VerifiedTransferEngine,"_rename_no_replace",staticmethod(crash))
        with pytest.raises(KeyboardInterrupt):publish_projection(t.context,t.image,receipt)
    t.image.write_bytes(b"foreign current occupant")
    with pytest.raises(HistoryError,match="foreign current"):reopened(t)
    assert t.image.read_bytes()==b"foreign current occupant"
    assert Path(receipt.intent["parked"]).exists()


@pytest.mark.parametrize("budget",["MAX_IMAGE_BYTES","MAX_PIXELS","MAX_DECODED_BYTES"])
def test_proof_budgets_hold_before_metadata_writer(projection,monkeypatch,budget):
    import core.history_projection as module
    t=projection;monkeypatch.setattr(module,budget,1)
    result=t.service.apply(t.preview,targets=("metadata",),history_operation=t.operation)
    assert result.history_held and not t.metadata.write_calls
    assert t.context.store.lookup(t.image)==t.context.entity


def test_unavailable_decoder_holds_before_metadata_write(projection,monkeypatch):
    t=projection
    monkeypatch.setattr(Image,"open",lambda *a,**kw:(_ for _ in ()).throw(OSError("codec unavailable")))
    result=t.service.apply(t.preview,targets=("metadata",),history_operation=t.operation)
    assert result.history_held and not t.metadata.write_calls


def test_context_replacement_refuses_different_operation_and_unqualified_entity(projection):
    t=projection;receipt=prepared(t);renewed=publish_projection(t.context,t.image,receipt)
    with pytest.raises(ValueError):t.operation.replace_context(t.image,t.context,replace(renewed,operation_id="foreign"))
    with pytest.raises(HistoryError):t.operation.replace_context(t.image,t.context,replace(renewed,entity=t.context.entity))
    t.operation.replace_context(t.image,t.context,renewed)
    assert t.operation.context_for(t.image) is renewed


def test_occupied_parking_path_holds_without_moving_original(projection):
    t=projection;receipt=prepared(t);parked=Path(receipt.intent["parked"])
    parked.write_bytes(b"foreign parking occupant")
    with pytest.raises(HistoryError,match="occupied"):publish_projection(t.context,t.image,receipt)
    assert parked.read_bytes()==b"foreign parking occupant" and _source_token(t.image)==t.context.entity.source_token


def test_foreign_current_arriving_after_parking_is_never_overwritten(projection,monkeypatch):
    t=projection;receipt=prepared(t);original=VerifiedTransferEngine._rename_no_replace
    def occupied(source,target):
        original(source,target)
        if source==t.image:t.image.write_bytes(b"foreign publication occupant")
    monkeypatch.setattr(VerifiedTransferEngine,"_rename_no_replace",staticmethod(occupied))
    with pytest.raises(HistoryWriteInterrupted):publish_projection(t.context,t.image,receipt)
    assert t.image.read_bytes()==b"foreign publication occupant"
    assert Path(receipt.intent["parked"]).exists() and Path(receipt.intent["staged"]).exists()


@pytest.mark.parametrize("changed",["backup","parked"])
def test_publication_cleanup_preserves_original_when_recovery_evidence_changes(projection,monkeypatch,changed):
    import core.history_projection as module
    t=projection;receipt=prepared(t);original=module._write_receipt
    def changed_after_publication(path,intent,status):
        original(path,intent,status)
        if status=="published":
            selected=Path(intent[changed]);replacement=selected.with_name("foreign.tmp")
            replacement.write_bytes(b"changed backup" if changed=="backup" else selected.read_bytes());replacement.replace(selected)
    monkeypatch.setattr(module,"_write_receipt",changed_after_publication)
    with pytest.raises(HistoryWriteInterrupted):publish_projection(t.context,t.image,receipt)
    assert Path(receipt.intent["parked"]).exists() and t.image.exists()
    assert t.context.store.binding(entity_id=t.context.entity.entity_id)["binding_state"]=="moving"
    with pytest.raises(HistoryError):reopened(t)


def test_multiframe_media_is_held_before_writer(capture_rig):
    rig=capture_rig;image=rig.images[1]
    frames=[Image.new("RGB",(4,4),color) for color in ("red","blue")]
    frames[0].save(image,format="GIF",save_all=True,append_images=frames[1:],duration=100,loop=0)
    for frame in frames:frame.close()
    record=ImageRecord(image);record.annotation.plain_language=["Synthetic animation."];record.save_sidecar(force=True)
    metadata=PNGMetadata();service=ImageKnowledgeReconciliationService(metadata)
    operation=HistoryCaptureOperation(rig.configuration,(image,),operation_kind="image_projection_bookkeeping")
    before=image.read_bytes();result=service.apply(service.preview(image),targets=("metadata",),history_operation=operation)
    assert result.history_held and not metadata.write_calls and image.read_bytes()==before


def test_move_receipt_is_never_interpreted_as_projection_recovery(projection,monkeypatch):
    import core.history_projection as module
    t=projection
    with t.context.locked(t.image):
        t.context.store.transition_binding(t.context.entity.entity_id,t.context.entity.locator,t.context.entity.source_token,state="moving",receipt_id="1"*32)
    monkeypatch.setattr(module,"_load_receipt",lambda *a:pytest.fail("A move receipt reached metadata recovery"))
    with pytest.raises(HistoryError,match="reserved"):reopened(t)


def test_cancel_before_publication_keeps_original_binding(projection):
    t=projection;receipt=prepared(t)
    with pytest.raises(InterruptedError):publish_projection(t.context,t.image,receipt,cancelled=lambda:True)
    assert t.context.store.lookup(t.image)==t.context.entity
    assert not Path(receipt.intent["parked"]).exists()


def test_cancel_arriving_after_publication_still_adopts_context_and_finishes_current_record(projection,monkeypatch):
    import core.history_projection as module
    t=projection;cancelled=[False];t.operation.cancelled=lambda:cancelled[0]
    original=module.publish_projection
    def publish(*args,**kwargs):
        renewed=original(*args,**kwargs);cancelled[0]=True;return renewed
    monkeypatch.setattr(module,"publish_projection",publish)
    result=t.service.apply(t.preview,targets=("metadata",),record=t.record,history_operation=t.operation)
    assert result.success
    cancelled[0]=False
    assert t.operation.context_for(t.image) is t.record.history_context
    assert ImageRecord(t.image).annotation.projection_state["metadata"]["status"]=="verified"


def test_unmanaged_xmp_properties_and_whitespace_values_are_preserved_in_proof():
    from core.history_projection import _xmp_proof
    before=f'<rdf:RDF xmlns:rdf="{RDF[1:-1]}" xmlns:dc="{DC[1:-1]}" xmlns:future="urn:future"><rdf:Description><future:raw>  </future:raw><dc:description>old</dc:description></rdf:Description></rdf:RDF>'
    assert _xmp_proof(before)==_xmp_proof(before.replace(">old<",">new<"))
    assert _xmp_proof(before)!=_xmp_proof(before.replace(">  <","> <"))
    with pytest.raises(HistoryError):_xmp_proof('<unknown><rdf:RDF xmlns:rdf="'+RDF[1:-1]+'"><rdf:Description/></rdf:RDF></unknown>')


def test_verified_backup_restore_publishes_exact_bytes_and_renews_followup_context(projection):
    t=projection;values=backup_restore(t);candidate,digest,_current=values
    expected=candidate.read_bytes();old=t.context
    writes=list(t.metadata.write_calls)
    receipt=prepare_backup(t,values);renewed=publish_projection(old,t.image,receipt)
    assert t.image.read_bytes()==expected and t.metadata.write_calls==writes
    assert receipt.intent["after_digest"]==digest and renewed.entity.entity_id==old.entity.entity_id
    t.operation.replace_context(t.image,old,renewed)
    record=ImageRecord(t.image,history_context=t.operation.context_for(t.image))
    record.annotation.plain_language.append("Saved after exact restoration.");record.save_sidecar(force=True)
    assert reopened(t).entity==renewed.entity
    assert ImageRecord(t.image).annotation.extra_fields["future_unknown"]=={"exact":[1,None,"value"]}


@pytest.mark.parametrize("invalid",["digest","outside_private","pixels","generator","unknown","stale_after_prepare"])
def test_backup_candidate_holds_preserve_current_image(projection,invalid):
    import hashlib
    t=projection;values=backup_restore(t);candidate,digest,current=values
    before=t.image.read_bytes()
    if invalid=="digest":digest="0"*64
    elif invalid=="outside_private":
        outside=t.image.parent/"candidate.png";outside.write_bytes(candidate.read_bytes());candidate=outside
    elif invalid in {"pixels","generator","unknown"}:
        t.metadata.damage=invalid;t.metadata.write_xmp(candidate,[],"")
        digest=hashlib.sha256(candidate.read_bytes()).hexdigest()
    if invalid=="stale_after_prepare":
        receipt=prepare_backup(t,(candidate,digest,current));candidate.write_bytes(b"changed private candidate")
        with pytest.raises(HistoryError,match="candidate changed"):publish_projection(t.context,t.image,receipt)
    else:
        with pytest.raises(HistoryError):prepare_backup(t,(candidate,digest,current))
    assert t.image.read_bytes()==before and t.context.store.lookup(t.image)==t.context.entity
