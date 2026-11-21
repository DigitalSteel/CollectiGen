"""Ingest wiring keeps configured writes and history review in exact scope."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from core.image_record import ImageRecord
from core.history_configuration import HistoryConfigurationError
from test_history_initialization import history_rig,Metadata


@pytest.fixture
def module(monkeypatch):
    from qt_app import ingest_page
    for name in ("warning","critical","information"):
        monkeypatch.setattr(ingest_page.QMessageBox,name,Mock())
    return ingest_page


def page_for(rig):
    return SimpleNamespace(settings=rig.settings,state=SimpleNamespace(history_configuration=rig.config,knowledge=None),
        images=list(rig.images),current_path=rig.images[0],selected={rig.images[1]},
        _state_cache={image:"old" for image in rig.images},_editor_prefetch_cache={},
        _refresh_saved_editor_path=Mock(),select_image=Mock(),library_paths_changed=Mock())


def test_history_launcher_freezes_selection_and_completed_callback(module,history_rig,monkeypatch):
    rig=history_rig; page=page_for(rig); captured=[]
    monkeypatch.setattr(module,"open_history",lambda *a,**kw:captured.append((a,kw)))
    selection=[rig.images[0]]
    module.IngestPage._open_image_history(page,selection,"exact-operation")
    selection[:]=[rig.images[2]]
    args,kwargs=captured[0]
    assert args[1]==(rig.images[0],) and kwargs["operation_target"]=="exact-operation"
    kwargs["on_complete"]((rig.images[0],))
    assert page.selected=={rig.images[1]}
    page._refresh_saved_editor_path.assert_called_once_with(rig.images[0])
    page.library_paths_changed.emit.assert_called_once_with((rig.images[0],))
    assert page._state_cache[rig.images[1]]=="old"


def test_preparation_review_uses_original_scope_not_new_selection(module,history_rig,monkeypatch):
    rig=history_rig; page=page_for(rig); captured=[]
    page._unified_preparation_paths=[rig.images[0]]
    page._unified_preparation_history_id="saved-operation"
    page._unified_preparation_service=SimpleNamespace(undo=Mock(side_effect=AssertionError("Blind undo")))
    monkeypatch.setattr(module,"open_history",lambda *a,**kw:captured.append((a,kw)))
    module.IngestPage.undo_preparation(page)
    assert captured[0][0][1]==(rig.images[0],)
    assert captured[0][1]["operation_target"]=="saved-operation"
    page._unified_preparation_service.undo.assert_not_called()


def test_legacy_preparation_never_falls_back_to_latest_history(module,history_rig,monkeypatch):
    page=page_for(history_rig); page._unified_preparation_paths=list(history_rig.images)
    page._unified_preparation_operation_id="old-journal-id"
    page._unified_preparation_history_id=""
    browser=Mock(); monkeypatch.setattr(module,"open_history",browser)
    module.IngestPage.undo_preparation(page)
    browser.assert_not_called()
    assert "not recorded" in module.QMessageBox.information.call_args.args[1]


def test_confirmed_save_captures_history_before_projection(module,history_rig,monkeypatch):
    rig=history_rig; page=page_for(rig); page.characters=None
    page._prepare_confirmed_identities=Mock(return_value=True)
    record=ImageRecord(rig.images[0]); record.annotation.plain_language=["Reviewed description."]
    monkeypatch.setattr(module,"MetadataSyncService",lambda *_:SimpleNamespace(is_available=lambda:False))
    result=module.IngestPage.persist_confirmed(page,record)
    context=record.history_context
    assert "TXT" in result and context is not None
    assert context.store.current_head(context.entity).operation_kind=="confirm_image_data"
    assert record.caption_path.exists()


def test_confirmed_save_holds_misconfigured_source_before_identity_or_output(module,history_rig):
    rig=history_rig; page=page_for(rig); page.characters=None
    page._prepare_confirmed_identities=Mock()
    record=ImageRecord(rig.images[0]); record.annotation.plain_language=["Keep draft."]
    rig.settings.ingest_directory=str(rig.images[0].parent.parent)
    assert module.IngestPage.persist_confirmed(page,record) is None
    page._prepare_confirmed_identities.assert_not_called()
    assert not record.sidecar_path.exists() and not record.caption_path.exists()
    assert record.annotation.plain_language==["Keep draft."]


def test_editor_accepts_pending_context_for_its_explicit_recovery(module,history_rig,monkeypatch):
    rig=history_rig; page=page_for(rig); image=rig.images[0]
    operation=rig.capture((image,)); context=operation.context_for(image)
    context.store.prepare(context.entity,None,b'{"pending":true}',operation_id=operation.operation_id)
    page.current_record=ImageRecord(image)
    page.current_report=None; page.characters=None
    page._schedule_adjacent_editor_prefetch=Mock(); page._editor_queue_index=0; page._editor_queue=[image]
    page._batch_conflict_context={}; page._current_editor_preview=None; page._editor_queue_tab_index=0
    page._current_ingest_image=lambda path:path; page._stage_for=lambda _:"unprepared"
    monkeypatch.setattr(module,"capture_operation",lambda *a,**kw:operation)
    monkeypatch.setattr(module,"content_safety_policy",lambda:None)
    class Opened(Exception):pass
    def editor(record,*args,**kwargs):
        assert record.history_context is context and context.store.has_pending(context.entity)
        raise Opened()
    monkeypatch.setattr(module,"ImageDataEditor",editor)
    with pytest.raises(Opened):module.IngestPage._run_data_editor(page)


def test_busy_history_does_not_open_or_retarget(module,history_rig,monkeypatch):
    page=page_for(history_rig); page._batch_task=object()
    browser=Mock(); monkeypatch.setattr(module,"open_history",browser)
    monkeypatch.setattr(module,"show_operation_in_progress",Mock())
    module.IngestPage._open_image_history(page,(history_rig.images[0],))
    browser.assert_not_called()


def test_recovery_opens_exact_image_without_changing_gallery_selection(module,history_rig):
    page=page_for(history_rig); target=history_rig.images[2]
    page._current_ingest_image=lambda path:path
    module.IngestPage._recover_history_image(page,target)
    assert page._editor_queue==[target] and page.selected=={history_rig.images[1]}
    page.select_image.assert_called_once_with(str(target))


def test_native_external_import_captures_only_preview_and_bypasses_legacy_journal(module,history_rig,monkeypatch):
    from core.external_evidence_import import ExternalEvidenceImportPlanningService
    rig=history_rig; page=page_for(rig); image=rig.images[0]
    plan=ExternalEvidenceImportPlanningService().build((image,),scope_label="Exact incoming selection",mode="all")
    checkpoints=Mock()
    checkpoints.begin.side_effect=AssertionError("Native import used a legacy checkpoint")
    monkeypatch.setattr(module,"ExternalEvidenceImportCheckpointService",lambda *a,**k:checkpoints)
    monkeypatch.setattr("core.image_authority_initialization.MetadataSyncService",Metadata)
    monkeypatch.setattr(module,"LibraryStorageInspector",lambda:SimpleNamespace(inspect_images=lambda *a,**kw:{image:SimpleNamespace(ready_for_write=True,detail="",recovery="")}))
    page._evidence_availability=module.IngestPage._evidence_availability
    outputs=[]
    page._run_batch=lambda fn,_label,paths,**kw:outputs.append(fn(paths,lambda *a:None,lambda:False))
    module.IngestPage._start_external_evidence_import(page,plan)
    assert outputs[0]["processed"]==1 and not outputs[0]["errors"]
    assert image.with_suffix(".tags.json").exists()
    assert not rig.images[1].with_suffix(".tags.json").exists()
    context=rig.capture((image,)).context_for(image)
    assert context.store.current_head(context.entity).operation_kind=="external_evidence_import"
    checkpoints.begin.assert_not_called(); checkpoints.checkpoint.assert_not_called(); checkpoints.finish.assert_not_called()


def test_startup_history_interruption_stops_automatic_ai_and_later_images(module,history_rig,monkeypatch):
    from core.image_authority_initialization import ImageAuthorityInitializationService
    rig=history_rig;page=page_for(rig)
    page._compute_state_from_record=Mock(return_value="current")
    initialized=ImageAuthorityInitializationService(knowledge=None,gather_source_evidence=False)
    monkeypatch.setattr(module,"ImageAuthorityInitializationService",lambda **kw:initialized)
    operation=rig.capture(rig.images)
    context=operation.context_for(rig.images[0])
    monkeypatch.setattr(context.store,"commit",Mock(side_effect=OSError("Synthetic completion failure")))
    monkeypatch.setattr(module,"capture_operation",lambda *a,**kw:operation)
    ai=Mock(side_effect=AssertionError("Automatic AI must not start after interrupted initialization"))
    monkeypatch.setattr(module,"AutomaticAIAnalysisService",ai)
    outcomes=[]
    page._run_batch=lambda fn,label,paths,**kw:outcomes.append(fn(paths,lambda *a:None))
    module.IngestPage._start_managed_ingest(page)
    ai.assert_not_called()
    assert context.store.has_pending(context.entity)
    assert not rig.images[1].with_suffix(".tags.json").exists()
    assert "Automatic AI did not start" in outcomes[0]["summary_lines"][-1]
