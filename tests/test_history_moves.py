"""Synthetic identity continuity; no user libraries, Qt, or model access."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.history_configuration import HistoryConfigurationService,stage_binding,source_signature
from core.history_workflow import configured_capture
from core.history_moves import HistoryMoveCoordinator
from core.history_versions import HistoryStore,HistoryError
from core.image_record import ImageRecord
from core.settings import AppSettings
from core.library_profiles import LibraryProfile,LibraryProfileRegistry
from core.verified_transfer import VerifiedTransferEngine,TransferRecoveryRequired


@pytest.fixture
def rig(tmp_path):
    source=tmp_path/"source"; target=tmp_path/"target"
    source.mkdir(); target.mkdir()
    problems=tmp_path/"problems"; problems.mkdir()
    settings=AppSettings(ingest_directory=str(source),problems_directory=str(problems))
    settings.set_library_registry(LibraryProfileRegistry([LibraryProfile.create("Synthetic target",target,stable_id="target")]))
    settings_path=tmp_path/"settings.json"; settings.save(settings_path)
    value={}
    for key,name in (("ingest","source-history"),("library:target","target-history")):
        zone=tmp_path/name
        value=stage_binding(settings,value,key,zone,zone/"versions",private_local=True)
    settings.update_history_storage(value,expected={},expected_sources=source_signature(settings),path=settings_path)
    config=HistoryConfigurationService(settings,settings_path=settings_path)
    image=source/"sample.png"; image.write_bytes(b"synthetic image bytes")
    operation=configured_capture(config,(image,),operation_kind="manual_edit")
    context=operation.context_for(image)
    record=ImageRecord(image,history_context=context)
    record.annotation.plain_language=["Original description."]; record.save_sidecar(force=True)
    record.annotation.plain_language=["Later description."]; record.annotation.extra_fields["future"]={"retain":True}; record.save_sidecar(force=True)
    return SimpleNamespace(root=tmp_path,source=source,target=target,problems=problems,settings=settings,
        config=config,settings_path=settings_path,image=image,context=context,operation=operation,
        coordinator=HistoryMoveCoordinator(config),engine=VerifiedTransferEngine())


def move(rig,destination,*,image=None,force_copy=False,preserve_source=False,prior=None):
    image=image or rig.image
    plan=rig.engine.preview(image,destination,force_copy=force_copy,preserve_source=preserve_source)
    hashes=rig.engine.prepare_hashes(plan)
    intent=rig.coordinator.admit(plan,hashes,prior=prior)
    rig.coordinator.execute(intent,lambda observer:rig.engine.execute(plan,hashes,"op_synthetic",identity_observer=observer))
    return plan,intent


@pytest.mark.parametrize("force_copy",[False,True])
def test_cross_source_move_keeps_uuid_versions_raw_fields_and_exact_restore(rig,force_copy):
    from core.image_knowledge_history import ImageKnowledgeHistory,RestoreSelection,RestoreUnit
    old_versions=rig.context.store.query(rig.context.entity).versions
    plan,intent=move(rig,rig.target,force_copy=force_copy)
    destination=plan.members[0].target
    store=HistoryStore(rig.config.resolve(path=destination).scope()); entity=store.lookup(destination)
    assert entity.entity_id==rig.context.entity.entity_id
    versions=store.query(entity).versions
    assert [v.version_id for v in versions]==[v.version_id for v in old_versions]
    assert [v.committed_at for v in versions]==[v.committed_at for v in old_versions]
    assert ImageRecord(destination).annotation.extra_fields["future"]=={"retain":True}
    history=ImageKnowledgeHistory(store,authority_guard=lambda:rig.config.write_guard(rig.config.resolve(path=destination),path=destination))
    preview=history.preview_restore((RestoreSelection(entity,versions[1].version_id,units=(RestoreUnit("descriptions"),)),))
    result=history.apply_restore(preview,choices={entity.entity_id:"historical"})
    assert result[0].status=="complete"
    assert ImageRecord(destination).annotation.plain_language==["Original description."]
    assert ImageRecord(destination).annotation.extra_fields["future"]=={"retain":True}


def test_same_source_rename_and_path_reuse_do_not_merge_equal_bytes(rig):
    folder=rig.source/"nested"
    _plan,intent=move(rig,folder)
    destination=folder/rig.image.name
    current=rig.context.store.lookup(destination)
    assert current.entity_id==rig.context.entity.entity_id
    rig.image.write_bytes(destination.read_bytes())
    new=rig.context.store.bind(rig.image)
    assert new.entity_id!=current.entity_id
    with pytest.raises(HistoryError):rig.context.store.validate_entity(rig.context.entity)


def test_copy_gets_distinct_identity_and_no_inherited_versions(rig):
    plan,intent=move(rig,rig.target,force_copy=True,preserve_source=True)
    store=HistoryStore(rig.config.resolve(path=plan.members[0].target).scope())
    copied=store.lookup(plan.members[0].target)
    assert copied.entity_id!=rig.context.entity.entity_id
    assert store.query(copied).versions==()
    assert rig.context.store.lookup(rig.image).entity_id==rig.context.entity.entity_id


def test_transit_keeps_private_history_and_rebinds_exact_return(rig):
    plan,intent=move(rig,rig.problems,force_copy=True)
    pointer=rig.coordinator.pointer(intent)
    event=rig.context.store.binding(entity_id=rig.context.entity.entity_id)
    assert event["binding_state"]=="transit" and not (rig.problems/"versions").exists()
    back,returned=move(rig,rig.source,image=plan.members[0].target,force_copy=True,prior=pointer)
    assert rig.context.store.lookup(rig.image).entity_id==rig.context.entity.entity_id
    assert len(rig.context.store.query(rig.context.store.lookup(rig.image)).versions)==3


def test_unconfigured_named_target_and_pending_history_hold_before_move(rig):
    unknown=rig.root/"unconfigured"
    plan=rig.engine.preview(rig.image,unknown); hashes=rig.engine.prepare_hashes(plan)
    with pytest.raises(HistoryError,match="Configure"):rig.coordinator.admit(plan,hashes)
    raw=rig.image.with_suffix(".tags.json").read_bytes()
    rig.context.store.prepare(rig.context.entity,raw,b'{"pending":true}',operation_id="pending")
    plan=rig.engine.preview(rig.image,rig.target); hashes=rig.engine.prepare_hashes(plan)
    with pytest.raises(HistoryError,match="pending"):rig.coordinator.admit(plan,hashes)
    assert rig.image.exists() and not (rig.target/rig.image.name).exists()


def test_interruption_after_files_move_restarts_once_without_aliasing_replacement(rig,monkeypatch):
    plan=rig.engine.preview(rig.image,rig.target,force_copy=True); hashes=rig.engine.prepare_hashes(plan)
    intent=rig.coordinator.admit(plan,hashes); pointer=rig.coordinator.pointer(intent)
    original=rig.coordinator._import_versions
    monkeypatch.setattr(rig.coordinator,"_import_versions",lambda *a:(_ for _ in ()).throw(OSError("crash after files")))
    with pytest.raises(TransferRecoveryRequired):
        rig.coordinator.execute(intent,lambda observer:rig.engine.execute(plan,hashes,"op_synthetic",identity_observer=observer))
    target=plan.members[0].target
    with pytest.raises(HistoryError,match="reserved"):
        HistoryStore(rig.config.resolve(path=target).scope()).bind(target)
    monkeypatch.setattr(rig.coordinator,"_import_versions",original)
    payload={**plan.journal_payload(hashes),"history_move":pointer}
    outcome=rig.coordinator.recover(pointer,payload,rig.engine,"op_synthetic")
    assert outcome.status=="completed"
    assert rig.coordinator.recover(pointer,payload,rig.engine,"op_synthetic").status=="completed"
    replacement=rig.target/"replace.tmp"; replacement.write_bytes(target.read_bytes()); replacement.replace(target)
    with pytest.raises(HistoryError,match="replaced"):
        rig.coordinator.recover(pointer,payload,rig.engine,"op_synthetic")


def test_copy_publication_witness_failure_preserves_source_and_history(rig,monkeypatch):
    plan=rig.engine.preview(rig.image,rig.target,force_copy=True); hashes=rig.engine.prepare_hashes(plan)
    intent=rig.coordinator.admit(plan,hashes)
    original=rig.coordinator._observer
    def unavailable(*args):
        observe=original(*args)
        def call(event,*args):
            if event=="publish":raise OSError("witness unavailable")
            return observe(event,*args)
        return call
    monkeypatch.setattr(rig.coordinator,"_observer",unavailable)
    with pytest.raises(OSError,match="witness"):
        rig.coordinator.execute(intent,lambda observer:rig.engine.execute(plan,hashes,"op_synthetic",identity_observer=observer))
    assert rig.image.exists() and rig.context.store.lookup(rig.image).entity_id==rig.context.entity.entity_id


def test_stale_configuration_and_destination_binding_collision_hold(rig):
    plan=rig.engine.preview(rig.image,rig.target); hashes=rig.engine.prepare_hashes(plan)
    intent=rig.coordinator.admit(plan,hashes)
    rig.settings.ingest_directory=str(rig.root/"changed")
    with pytest.raises(ValueError,match="changed"):
        rig.coordinator.execute(intent,lambda observer:pytest.fail("Stale transfer executed"))


def test_bound_history_budget_holds_without_transferring(rig,monkeypatch):
    import core.history_moves as module
    monkeypatch.setattr(module,"MAX_MOVE_VERSIONS",1)
    plan=rig.engine.preview(rig.image,rig.target); hashes=rig.engine.prepare_hashes(plan)
    with pytest.raises(HistoryError,match="budget"):rig.coordinator.admit(plan,hashes)
    assert rig.image.exists()


def test_index_rebuild_retains_moved_identity_and_rejects_original_locator(rig):
    plan,intent=move(rig,rig.target)
    target=plan.members[0].target; store=HistoryStore(rig.config.resolve(path=target).scope())
    assert store.refresh_index(rebuild=True,max_events=10000)
    entity=store.lookup(target)
    assert entity.entity_id==rig.context.entity.entity_id
    assert len(store.query(entity).versions)==3
    with pytest.raises(HistoryError):rig.context.store.validate_entity(rig.context.entity)


def test_replacement_and_new_destination_binding_invalidate_frozen_admission(rig):
    plan=rig.engine.preview(rig.image,rig.target); hashes=rig.engine.prepare_hashes(plan)
    intent=rig.coordinator.admit(plan,hashes)
    target=plan.members[0].target; target.write_bytes(b"other synthetic image")
    store=HistoryStore(rig.config.resolve(path=target).scope()); store.bind(target); target.unlink()
    with pytest.raises(HistoryError,match="binding changed"):
        rig.coordinator.execute(intent,lambda observer:pytest.fail("Stale binding moved"))
    replacement=rig.source/"replacement.tmp"; replacement.write_bytes(rig.image.read_bytes()); replacement.replace(rig.image)
    with pytest.raises(HistoryError,match="instance changed"):
        rig.coordinator.execute(intent,lambda observer:pytest.fail("Replacement moved"))


def test_missing_private_receipt_never_renews_an_identity(rig):
    plan=rig.engine.preview(rig.image,rig.target); hashes=rig.engine.prepare_hashes(plan)
    intent=rig.coordinator.admit(plan,hashes); pointer=rig.coordinator.pointer(intent)
    with pytest.raises(HistoryError,match="Missing native"):
        rig.coordinator.recover(pointer,{**plan.journal_payload(hashes),"history_move":pointer},rig.engine,"missing")
    assert rig.context.store.lookup(rig.image)==rig.context.entity


def test_admission_cancellation_has_no_binding_or_file_changes(rig):
    plan=rig.engine.preview(rig.image,rig.target); hashes=rig.engine.prepare_hashes(plan)
    before=rig.context.store.journal.path.read_bytes()
    with pytest.raises(InterruptedError):rig.coordinator.admit(plan,hashes,should_cancel=lambda:True)
    assert rig.context.store.journal.path.read_bytes()==before and rig.image.exists()


def test_transition_schema_stays_new_after_later_ordinary_save_for_old_reader_hold(rig):
    import json
    plan,intent=move(rig,rig.target)
    target=plan.members[0].target
    operation=configured_capture(rig.config,(target,),operation_kind="manual_edit")
    record=ImageRecord(target,history_context=operation.context_for(target))
    record.annotation.plain_language=["Saved after moving."]; record.save_sidecar(force=True)
    store=operation.context_for(target).store
    events=[json.loads(line) for line in store.journal.path.read_bytes().splitlines()]
    first=next(index for index,event in enumerate(events) if event["event"]=="binding")
    assert all(event["history_schema"]==2 for event in events[first:])
    assert events[-1]["event"]=="version"


@pytest.mark.parametrize("rebuild",[False,True])
def test_schema_one_reader_holds_with_existing_cache_and_during_rebuild(rig,rebuild):
    import json
    class SchemaOneReader(HistoryStore):
        def _decode_event(self,raw):
            # Previous reader's mandatory schema gate, including cached reads.
            if json.loads(raw).get("history_schema")!=1:
                raise HistoryError("Unsupported history schema; read/restore held.")
            return super()._decode_event(raw)
    old=SchemaOneReader(rig.context.store.scope)
    plan,intent=move(rig,rig.source/"nested")
    target=plan.members[0].target
    operation=configured_capture(rig.config,(target,),operation_kind="manual_edit")
    record=ImageRecord(target,history_context=operation.context_for(target))
    record.annotation.plain_language=["Ordinary later save."]; record.save_sidecar(force=True)
    with pytest.raises(HistoryError,match="Unsupported history schema"):
        if rebuild:old.refresh_index(rebuild=True,max_events=10000)
        else:old.lookup(target)
    current=HistoryStore(old.scope)
    assert current.refresh_index(rebuild=True,max_events=10000)
    assert current.lookup(target).entity_id==rig.context.entity.entity_id


def test_native_copy_preserves_preexisting_staging_collision(rig):
    plan=rig.engine.preview(rig.image,rig.target,force_copy=True)
    hashes=rig.engine.prepare_hashes(plan); intent=rig.coordinator.admit(plan,hashes)
    temporary=rig.engine._temporary_target(plan.members[0].target,"fixed-synthetic")
    temporary.write_bytes(b"unowned staging evidence")
    with pytest.raises(FileExistsError,match="staging"):
        rig.coordinator.execute(intent,lambda observer:rig.engine.execute(plan,hashes,"fixed-synthetic",identity_observer=observer))
    assert temporary.read_bytes()==b"unowned staging evidence"
    assert rig.context.store.lookup(rig.image)==rig.context.entity


def test_native_copy_undo_preserves_preexisting_staging_collision(rig):
    plan,intent=move(rig,rig.target,preserve_source=True)
    payload={"mode":"copy_undo","files":[{key:member[key] for key in ("source","target","sha256")} for member in intent["transfer"]["files"]]}
    undo=rig.coordinator.admit_copy_undo(rig.coordinator.pointer(intent),payload)
    temporary=rig.engine._copy_undo_temporary(plan.members[0].target,"fixed-synthetic")
    temporary.write_bytes(b"unowned staging evidence")
    with pytest.raises(HistoryError,match="staging"):
        rig.coordinator.execute_copy_undo(undo,rig.engine,"fixed-synthetic")
    assert temporary.read_bytes()==b"unowned staging evidence"
    assert plan.members[0].target.exists() and rig.image.exists()
