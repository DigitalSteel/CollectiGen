"""Automatic AI uses admitted native capture with synthetic backend results."""
from types import SimpleNamespace
import json

import pytest

from core.ai_interrogation import AIInterrogationService,InterrogationResult,TagPrediction
from core.automatic_ai_analysis import AutomaticAIAnalysisService
from core.history_configuration import HistoryConfigurationError
from core.image_record import ImageRecord
from test_history_initialization import history_rig


class Backend:
    batch_size=1
    def __init__(self,kind="sdxl_tags"):
        self.kind=kind; self.model_id="synthetic/"+kind; self.calls=0; self.releases=0
    def evidence_identity(self):
        return {"model_id":self.model_id,"kind":self.kind,"model_revision":"v1","prompt":"","settings":{}}
    def analyze(self,image):
        self.calls+=1
        return InterrogationResult(self.model_id,self.kind,tags=[TagPrediction("blue eyes",.99)] if self.kind=="sdxl_tags" else [],
            plain_language="Synthetic description." if self.kind=="plain_language" else "",model_revision="v1",raw_output={"retain":"raw evidence"})
    def analyze_many(self,images):return [self.analyze(image) for image in images]
    def release(self):self.releases+=1


def service(rig,tags,description=None,batch_size=1):
    for image in rig.images:ImageRecord(image).save_sidecar(force=True)
    rig.settings.auto_run_wd_on_managed_images=bool(tags)
    rig.settings.auto_run_joy_on_managed_images=description is not None
    rig.settings.auto_merge_ai_tags=False
    return AutomaticAIAnalysisService(rig.settings,ai=AIInterrogationService(),tag_backends=tags,
        description_backend=description,batch_size=batch_size)


def test_native_automatic_ai_captures_exact_bounded_batches(history_rig):
    rig=history_rig; backend=Backend(); run=service(rig,[backend],batch_size=2)
    operations=[]; chunks=[]
    def factory(images):
        chunks.append(images); operation=rig.capture(images); operations.append(operation); return operation
    result=run.analyze_many(rig.images,history_operation_factory=factory)
    assert chunks==[rig.images[:2],rig.images[2:]]
    assert result.processed==3 and not result.errors and not result.history_interrupted
    assert backend.calls==3 and backend.releases==1
    assert result.history_operation_ids==[operation.operation_id for operation in operations]
    for operation,images in zip(operations,chunks):
        for image in images:
            context=operation.context_for(image)
            assert context.store.current_head(context.entity).operation_id==operation.operation_id


def test_automatic_pending_history_holds_before_inference_and_description(history_rig):
    rig=history_rig; tags=Backend(); description=Backend("plain_language"); run=service(rig,[tags],description)
    image=rig.images[0]; operation=rig.capture((image,)); context=operation.context_for(image)
    before=image.with_suffix(".tags.json").read_bytes()
    intended=json.loads(before); intended["plain_language"]=["Pending synthetic change."]
    context.store.prepare(context.entity,before,json.dumps(intended).encode(),operation_id=operation.operation_id)
    result=run.analyze_many((image,),history_operation=operation)
    assert result.history_interrupted and result.errors
    assert tags.calls==0 and description.calls==0
    assert image.with_suffix(".tags.json").read_bytes()==before
    assert context.store.has_pending(context.entity)


def test_automatic_factory_hold_and_cancel_do_not_load_models(history_rig):
    rig=history_rig; backend=Backend(); run=service(rig,[backend])
    def held(_images):raise HistoryConfigurationError("Review configured source")
    result=run.analyze_many(rig.images,history_operation_factory=held)
    assert result.history_interrupted and backend.calls==0
    result=run.analyze_many(rig.images,history_operation_factory=lambda _:pytest.fail("Cancelled factory ran"),should_cancel=lambda:True)
    assert result.cancelled and backend.calls==0


def test_automatic_description_interruption_retains_written_record_and_stops(history_rig,monkeypatch):
    rig=history_rig; backend=Backend("plain_language"); run=service(rig,[],backend)
    operation=rig.capture(rig.images); context=operation.context_for(rig.images[0])
    monkeypatch.setattr(context.store,"commit",lambda *_:(_ for _ in ()).throw(OSError("Interrupted native capture")))
    result=run.analyze_many(rig.images,history_operation=operation)
    assert result.history_interrupted and backend.calls==1 and backend.releases==1
    assert context.store.has_pending(context.entity)
    assert ImageRecord(rig.images[0]).annotation.source
