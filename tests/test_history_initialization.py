"""Saved history on synthetic initialization; no live libraries or model work."""
import json
from types import SimpleNamespace

import pytest

from core.automation_rules import AutomationEngine
from core.history_configuration import HistoryConfigurationService,stage_binding,source_signature
from core.history_workflow import configured_capture
from core.image_authority_initialization import ImageAuthorityInitializationService
from core.image_record import ImageRecord
from core.settings import AppSettings


@pytest.fixture
def history_rig(tmp_path):
    source=tmp_path/"source"; source.mkdir()
    images=tuple(source/f"synthetic-{i}.png" for i in range(3))
    for image in images:image.write_bytes(b"synthetic image bytes")
    settings=AppSettings(ingest_directory=str(source))
    settings_path=tmp_path/"settings.json"; settings.save(settings_path)
    zone=tmp_path/"private"
    value=stage_binding(settings,{},"ingest",zone,zone/"history",private_local=True)
    settings.update_history_storage(value,expected={},expected_sources=source_signature(settings),path=settings_path)
    config=HistoryConfigurationService(settings,settings_path=settings_path)
    def capture(paths):
        return configured_capture(config,paths,operation_kind="synthetic_initialization")
    return SimpleNamespace(images=images,settings=settings,config=config,capture=capture,root=tmp_path)


class Metadata:
    READER_VERSION=1
    def __init__(self,after=None):self.calls=[]; self.after=after
    def read_embedded_many(self,images):
        self.calls.extend(images)
        if self.after:self.after()
        return {image:{"tags":["blue eyes"],"plain_language":[],"raw_generation_fields":{"synthetic":"retain"}} for image in images}


def initializer(metadata=None,**kwargs):
    return ImageAuthorityInitializationService(metadata or Metadata(),automation_engine=AutomationEngine({}),**kwargs)


def test_native_initialization_captures_absence_and_exact_first_write(history_rig):
    rig=history_rig; image=rig.images[0]; operation=rig.capture((image,))
    result=initializer().initialize_many((image,),history_operation=operation)
    context=operation.context_for(image)
    versions=context.store.query(context.entity).versions
    assert result.created==1 and not result.failed
    assert len(versions)==2 and {version.origin for version in versions}=={"baseline","save"}
    assert result.history_coverage[0]["version_ids"]==[context.store.current_head(context.entity).version_id]
    record=ImageRecord(image)
    assert record.annotation.review_status!="reviewed" and not record.annotation.sdxl_tags
    assert not rig.images[1].with_suffix(".tags.json").exists()


def test_refresh_preserves_unknown_confirmed_and_raw_evidence(history_rig):
    rig=history_rig; image=rig.images[0]
    record=ImageRecord(image); record.annotation.plain_language=["Confirmed earlier."]
    record.annotation.extra_fields["future_field"]={"retain":True}
    record.annotation.source["future_raw"]={"source":"retain exactly"}
    record.save_sidecar(force=True)
    operation=rig.capture((image,))
    result=initializer(refresh_external_evidence=True).initialize_many((image,),history_operation=operation)
    loaded=ImageRecord(image)
    assert result.refreshed==1 and result.failed==0
    assert loaded.annotation.extra_fields["future_field"]=={"retain":True}
    assert loaded.annotation.source["future_raw"]=={"source":"retain exactly"}
    assert loaded.annotation.plain_language==["Confirmed earlier."]


def test_native_interrupted_commit_retains_new_bytes_and_requires_exact_recovery(history_rig,monkeypatch):
    rig=history_rig; image=rig.images[0]; operation=rig.capture((image,))
    context=operation.context_for(image)
    original=context.store.commit
    monkeypatch.setattr(context.store,"commit",lambda *_:(_ for _ in ()).throw(OSError("synthetic interruption")))
    result=initializer().initialize_many((image,),history_operation=operation)
    assert result.history_interrupted and result.failed==1
    assert image.with_suffix(".tags.json").is_file() and context.store.has_pending(context.entity)
    saved=image.with_suffix(".tags.json").read_bytes()
    metadata=Metadata()
    retry=initializer(metadata).initialize_many((image,),history_operation=operation)
    assert retry.failed==1 and metadata.calls==[]
    assert image.with_suffix(".tags.json").read_bytes()==saved
    monkeypatch.setattr(context.store,"commit",original)
    # Recovery is an explicit editor responsibility; this producer never invokes it.
    assert context.store.has_pending(context.entity)


def test_pending_history_is_held_before_mutable_source_read(history_rig,monkeypatch):
    rig=history_rig; image=rig.images[0]; operation=rig.capture((image,))
    context=operation.context_for(image)
    context.store.prepare(context.entity,None,b'{"synthetic":"pending"}',operation_id=operation.operation_id)
    service=initializer()
    monkeypatch.setattr(service,"_prepare_unlocked",lambda *a:pytest.fail("Pending history read mutable data"))
    result=service.initialize_many((image,),history_operation=operation)
    assert result.failed==1 and result.history_coverage[0]["status"]=="held"
    assert not image.with_suffix(".tags.json").exists()


def test_configuration_change_during_metadata_holds_write(history_rig):
    rig=history_rig; image=rig.images[0]; operation=rig.capture((image,))
    metadata=Metadata(after=lambda:setattr(rig.settings,"ingest_directory",str(rig.root/"other")))
    result=initializer(metadata).initialize_many((image,),history_operation=operation)
    assert result.failed==1 and not image.with_suffix(".tags.json").exists()


def test_bounded_factory_captures_each_exact_batch_and_cancellation(history_rig):
    rig=history_rig; chunks=[]; cancelled=[False]
    def factory(images):
        chunks.append(images)
        return rig.capture(images)
    result=initializer(batch_size=1).initialize_many(rig.images,history_operation_factory=factory,
        on_complete=lambda *_:cancelled.__setitem__(0,True),should_cancel=lambda:cancelled[0])
    assert chunks==[(rig.images[0],)] and result.cancelled and result.created==1
    assert len(result.history_operation_ids)==1


def test_native_refresh_never_rolls_back_after_history_commit_failure(history_rig,monkeypatch):
    rig=history_rig; image=rig.images[0]
    initializer().initialize_many((image,))
    image.with_suffix(".txt").write_text("new external description.",encoding="utf-8")
    before=image.with_suffix(".tags.json").read_bytes()
    operation=rig.capture((image,)); context=operation.context_for(image)
    monkeypatch.setattr(context.store,"commit",lambda *_:(_ for _ in ()).throw(OSError("commit interrupted")))
    result=initializer(refresh_external_evidence=True).initialize_many((image,),history_operation=operation)
    assert result.history_interrupted and image.with_suffix(".tags.json").read_bytes()!=before
    assert context.store.has_pending(context.entity)


def test_noop_refresh_does_not_invent_saved_versions(history_rig):
    rig=history_rig; image=rig.images[0]; operation=rig.capture((image,))
    service=initializer()
    service.initialize_many((image,),history_operation=operation)
    context=operation.context_for(image); head=context.store.current_head(context.entity)
    result=service.initialize_many((image,),history_operation=operation)
    assert result.reused==1 and result.history_coverage[0]["version_ids"]==[]
    assert context.store.current_head(context.entity)==head
