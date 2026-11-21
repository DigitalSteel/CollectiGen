"""Real Ingest pre-move projection and managed identity on synthetic images."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PIL import Image

from core.edit_service import MoveHistoryService
from core.history_configuration import stage_binding,source_signature
from core.history_moves import HistoryMoveCoordinator
from core.history_versions import HistoryStore
from core.history_workflow import configured_capture
from core.image_knowledge_reconciliation import ImageKnowledgeReconciliationService
from core.image_record import ImageRecord
from core.library_move_plan import LibraryMovePlanItem
from core.library_profiles import LibraryProfile,LibraryProfileRegistry
from test_history_projection_identity import PNGMetadata
from test_history_workflow import capture_rig


@pytest.fixture
def premove(capture_rig,tmp_path):
    rig=capture_rig;target=tmp_path/"destination";target.mkdir()
    rig.settings.set_library_registry(LibraryProfileRegistry([
        LibraryProfile.create("Synthetic",rig.images[0].parent,stable_id="synthetic-library"),
        LibraryProfile.create("Target",target,stable_id="target")]))
    rig.settings.save(rig.settings_path)
    before=rig.settings.history_storage
    zone=tmp_path/"target-history"
    value=stage_binding(rig.settings,before,"library:target",zone,zone/"history",private_local=True)
    rig.settings.update_history_storage(value,expected=before,expected_sources=source_signature(rig.settings),path=rig.settings_path)
    metadata=PNGMetadata();reconciliation=ImageKnowledgeReconciliationService(metadata)
    moves=MoveHistoryService(tmp_path/"moves.json",history_coordinator=HistoryMoveCoordinator(rig.configuration))
    items=[]
    for image in rig.images[:2]:
        Image.new("RGB",(12,8),(20,40,60)).save(image)
        record=ImageRecord(image);record.annotation.plain_language=["Synthetic Description"]
        record.annotation.extra_fields["future"]={"keep":True};record.save_sidecar(force=True)
        items.append(LibraryMovePlanItem(image,SimpleNamespace(ready=True),target,1.0,
            reconciliation=reconciliation.preview(image),transfer=moves.preview(image,target,collision_policy="error")))
    result={}
    page=SimpleNamespace(settings=rig.settings,state=SimpleNamespace(moves=moves,history_configuration=rig.configuration),
        selected=set(rig.images[:2]),_move_planner=SimpleNamespace(is_current=lambda item:True,
            reconciliation=reconciliation,naming_policy="keep"),
        _run_batch=lambda operation,label,paths:result.update(operation(paths,lambda *args:None)))
    return SimpleNamespace(rig=rig,page=page,items=items,result=result,target=target,metadata=metadata,reconciliation=reconciliation)


def run(t):
    from qt_app.ingest_page import IngestPage
    IngestPage._apply_move_plan(t.page,t.items,("metadata",))


def test_premove_metadata_capture_survives_exact_repreview_and_move(premove):
    t=premove
    context=configured_capture(t.rig.configuration,[t.items[0].image],operation_kind="before_move").context_for(t.items[0].image)
    entity_id=context.entity.entity_id
    original_preview=t.page.state.moves.preview
    t.page.state.moves.preview=Mock(wraps=original_preview)
    run(t)
    assert t.result["processed"]==2 and not t.result["errors"],t.result
    assert t.page.state.moves.preview.call_count==2
    destination=t.target/t.items[0].image.name
    store=HistoryStore(t.rig.configuration.resolve(path=destination).scope())
    entity=store.lookup(destination)
    assert entity.entity_id==entity_id
    assert store.current_head(entity).operation_kind=="ingest_premove_projection"
    record=ImageRecord(destination)
    assert record.annotation.extra_fields["future"]=={"keep":True}
    assert record.annotation.projection_state["metadata"]["status"]=="verified"


def test_premove_interrupted_projection_stops_all_moves_and_later_images(premove,monkeypatch):
    t=premove;first,second=[item.image for item in t.items]
    second_before=second.with_suffix(".tags.json").read_bytes()
    from core.history_versions import HistoryStore
    monkeypatch.setattr(HistoryStore,"commit",lambda *args:(_ for _ in ()).throw(OSError("Synthetic interrupted capture")))
    move=Mock(wraps=t.page.state.moves.move);t.page.state.moves.move=move
    run(t)
    assert t.result["recovery_required"] and t.result["processed"]==0
    assert not move.called and first.exists() and second.exists()
    assert second.with_suffix(".tags.json").read_bytes()==second_before
    assert len(t.metadata.write_calls)==1


def test_premove_pending_history_does_not_project_or_move(premove):
    t=premove;first=t.items[0].image
    context=configured_capture(t.rig.configuration,[first],operation_kind="prior").context_for(first)
    before=first.with_suffix(".tags.json").read_bytes()
    context.store.prepare(context.entity,before,b'{"pending":true}',operation_id="prior")
    run(t)
    assert t.result["recovery_required"] and not t.metadata.write_calls
    assert t.result["processed"]==0 and first.exists()
