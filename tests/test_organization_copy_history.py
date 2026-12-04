"""Synthetic retained-copy lifecycle; no live media or user libraries."""
from dataclasses import replace
import json
from pathlib import Path

import pytest

from core.edit_service import MoveHistoryService
from core.history_versions import HistoryStore
from core.organization_history import OrganizationHistoryService
from core.recycle_bin import RecycleBinService,RecycleRecord
from test_history_moves import rig


@pytest.fixture
def copied(rig):
    t=rig;t.recycle_root=t.root/"recycle";t.recycle_root.mkdir()
    t.settings.recycle_directory=str(t.recycle_root);t.settings.save(t.settings_path)
    t.moves=MoveHistoryService(t.root/"moves.json",history_coordinator=t.coordinator)
    t.recycle=RecycleBinService(t.settings,t.moves,t.root/"recycle-index")
    t.history=OrganizationHistoryService(t.moves)
    t.image.with_suffix(".txt").write_bytes(b"synthetic training caption")
    t.image.with_suffix(".xmp").write_bytes(b"synthetic xmp")
    t.copy=t.moves.copy(t.image,t.target,group_id="copy-batch")
    t.copy_path=Path(t.copy.files[0]["to"])
    t.copy_uuid=HistoryStore(t.config.resolve(path=t.copy_path).scope()).lookup(t.copy_path).entity_id
    return t


def inverse(t,operation_id):
    preview=t.history.preview_restore(operation_id)
    assert preview.ready,preview.held
    outcome=t.history.apply_restore(preview,boundary_confirmed=True)[0]
    assert outcome.status=="complete",outcome
    return outcome


def restart(t):
    t.moves=MoveHistoryService(t.moves.history_path,history_coordinator=t.coordinator)
    t.recycle=RecycleBinService(t.settings,t.moves,t.recycle.store.root)
    t.history=OrganizationHistoryService(t.moves)


def test_complete_family_roundtrip_and_repeated_inverse_preserve_copy_identity(copied):
    t=copied;original={m["from"]:Path(m["from"]).read_bytes() for m in t.copy.files}
    first=inverse(t,t.copy.operation_id)
    assert not t.copy_path.exists() and first.current_path.is_file()
    record=t.recycle.record(first.recycle_record_id)
    assert record.status=="active" and len(record.files)==4
    assert record.to_dict()["schema_version"]==2
    restart(t)
    second=inverse(t,first.inverse_operation_id)
    assert second.current_path==t.copy_path
    assert HistoryStore(t.config.resolve(path=t.copy_path).scope()).lookup(t.copy_path).entity_id==t.copy_uuid
    third=inverse(t,second.inverse_operation_id)
    assert third.recycle_record_id==first.recycle_record_id
    assert t.recycle.record(first.recycle_record_id).status=="active"
    assert {path:Path(path).read_bytes() for path in original}==original
    assert t.copy_uuid!=t.context.entity.entity_id
    rows=t.history.query(entity_ids=(t.copy_uuid,)).rows
    assert len(rows)==4 and all(row.group_id=="copy-batch" for row in rows)
    assert rows[0].restores_operation_id==second.inverse_operation_id
    assert all(row.coverage=="copy_recycle_provider" for row in rows)


@pytest.mark.parametrize("change",["delete_source","change_source","remove_source_configuration"])
def test_later_restore_never_reproves_original_source(copied,change,monkeypatch):
    t=copied;removed=inverse(t,t.copy.operation_id)
    if change=="delete_source":
        for member in t.copy.files:Path(member["from"]).unlink()
    elif change=="change_source":t.image.write_bytes(b"changed original after removal")
    else:t.settings.ingest_directory="";t.settings.save(t.settings_path)
    old_load=t.coordinator._load
    def reject_original(pointer):
        assert pointer!=t.copy.history_move,"Later inverse re-read the original copy receipt"
        return old_load(pointer)
    monkeypatch.setattr(t.coordinator,"_load",reject_original)
    restored=t.recycle.restore(removed.recycle_record_id,boundary_confirmed=True)
    assert restored.status=="restored" and t.copy_path.is_file()
    assert restored.routed_operation_id!=removed.inverse_operation_id


@pytest.mark.parametrize("change",["original_bytes","copy_bytes","original_replaced","copy_replaced",
    "original_extra","copy_extra","original_missing","copy_missing","head"])
def test_initial_source_and_copy_drift_hold(copied,change):
    t=copied;preview=t.history.preview_restore(t.copy.operation_id);assert preview.ready,preview.held
    path=t.image if change.startswith("original") else t.copy_path
    if change.endswith("bytes"):path.write_bytes(b"changed fixture bytes")
    elif change.endswith("replaced"):
        replacement=path.with_suffix(".replacement");replacement.write_bytes(path.read_bytes());replacement.replace(path)
    elif change.endswith("extra"):
        # All four supported members already exist; use removal below then new
        # admitted family coverage in the dedicated shorter-family test.
        path.with_suffix(".txt").write_bytes(b"changed companion")
    elif change.endswith("missing"):path.with_suffix(".txt").unlink()
    else:
        from core.history_workflow import configured_capture
        from core.image_record import ImageRecord
        operation=configured_capture(t.config,(path,),operation_kind="manual_edit")
        record=ImageRecord(path,history_context=operation.context_for(path))
        record.annotation.plain_language.append("Later data");record.save_sidecar(force=True)
    outcome=t.history.apply_restore(preview,boundary_confirmed=True)[0]
    assert outcome.status in {"held","recovery_required"},outcome
    assert t.copy_path.exists() and t.image.exists()
    assert not any(member.proposed_path.exists() for member in preview.family)


@pytest.mark.parametrize("change",["missing_root","overlap_root","changed_record","modified_preview","occupied_slot"])
def test_initial_preview_scope_and_config_drift_hold(copied,change):
    t=copied;preview=t.history.preview_restore(t.copy.operation_id);assert preview.ready,preview.held
    if change=="missing_root":t.settings.recycle_directory=str(t.root/"missing")
    elif change=="overlap_root":t.settings.recycle_directory=str(t.target)
    elif change=="changed_record":
        values=json.loads(t.moves.history_path.read_bytes());values[-1]["reason"]="other evidence"
        t.moves.history_path.write_text(json.dumps(values),encoding="utf-8")
    elif change=="modified_preview":preview=replace(preview,member_id="f"*32)
    else:
        destination=preview.family[0].proposed_path;destination.parent.mkdir(parents=True,exist_ok=True);destination.write_bytes(b"existing data")
    result=t.history.apply_restore(preview,boundary_confirmed=True)[0]
    assert result.status in {"held","recovery_required"}
    assert t.copy_path.exists() and t.image.exists()


def test_wrong_member_and_stale_selected_operation_are_held(copied):
    t=copied
    assert not t.history.preview_restore(t.copy.operation_id,member_ids=(t.context.entity.entity_id,)).ready
    first=inverse(t,t.copy.operation_id);second=inverse(t,first.inverse_operation_id)
    assert not t.history.preview_restore(first.inverse_operation_id).ready
    assert not t.history.preview_restore(t.copy.operation_id).ready
    assert t.history.preview_restore(second.inverse_operation_id).ready


@pytest.mark.parametrize("change",["bytes","instance","companion","record_identity","future_schema","corrupt_backup"])
def test_retained_copy_third_states_never_restore_or_purge(copied,change):
    t=copied;removed=inverse(t,t.copy.operation_id);path=removed.current_path
    record_path=t.recycle.store.path_for(removed.recycle_record_id)
    if change=="bytes":path.write_bytes(b"modified retained file")
    elif change=="instance":
        replacement=path.with_suffix(".replacement");replacement.write_bytes(path.read_bytes());replacement.replace(path)
    elif change=="companion":path.with_suffix(".txt").unlink()
    elif change=="corrupt_backup":
        record_path.with_suffix(".json.bak").write_bytes(record_path.read_bytes());record_path.write_bytes(b"corrupt")
        assert t.recycle.store.load(removed.recycle_record_id)._extra["_recovered_backup"]
    else:
        raw=json.loads(record_path.read_bytes())
        if change=="future_schema":raw["schema_version"]=999
        else:raw["copy_lifecycle"]["member_id"]="f"*32
        record_path.write_text(json.dumps(raw),encoding="utf-8")
    preview=t.history.preview_restore(removed.inverse_operation_id)
    assert not preview.ready
    with pytest.raises(Exception):t.recycle.restore(removed.recycle_record_id,boundary_confirmed=True)
    assert not t.recycle.preview_purge((removed.recycle_record_id,)).ready
    assert not t.copy_path.exists()


def test_explicit_purge_expires_coverage_without_recopied_source(copied):
    t=copied;removed=inverse(t,t.copy.operation_id)
    plan=t.recycle.preview_purge((removed.recycle_record_id,));assert plan.ready,plan.errors
    t.recycle.apply_purge(plan);restart(t)
    preview=t.history.preview_restore(removed.inverse_operation_id)
    assert not preview.ready and "expired" in " ".join(preview.held)
    assert not removed.current_path.exists() and not t.copy_path.exists() and t.image.exists()
    assert t.recycle.record(removed.recycle_record_id)._extra["copy_lifecycle"]["current_operation_id"]==removed.inverse_operation_id
    # Explicit expiration retires only this copied UUID and releases its old
    # locator for a distinct later import, without reviving the expired history.
    replacement=t.moves.copy(t.image,t.target)
    assert Path(replacement.files[0]["to"])==t.copy_path
    new_entity=HistoryStore(t.config.resolve(path=t.copy_path).scope()).lookup(t.copy_path)
    assert new_entity.entity_id!=t.copy_uuid
    restart(t)
    assert not t.recycle.recovery_issues,t.recycle.recovery_issues
    assert HistoryStore(t.config.resolve(path=t.copy_path).scope()).lookup(t.copy_path).entity_id==new_entity.entity_id
    assert not t.history.preview_restore(removed.inverse_operation_id).ready


class Crash(BaseException):pass


@pytest.mark.parametrize("phase",["before_record","after_record","before_transfer","after_transfer","after_history","after_journal","before_completion","after_completion"])
@pytest.mark.parametrize("restoring",[False,True])
def test_restart_at_each_publication_boundary_is_exact_and_idempotent(copied,monkeypatch,phase,restoring):
    t=copied
    selected=inverse(t,t.copy.operation_id).inverse_operation_id if restoring else t.copy.operation_id
    preview=t.history.preview_restore(selected);assert preview.ready,preview.held
    real_save=t.recycle.store.save;real_execute=t.moves._execute_transfer
    real_append=t.moves._append_record;real_finish=t.moves.journal.finish;real_complete=t.recycle.copy_history._complete
    def save(record):
        if phase=="before_record":raise Crash()
        real_save(record)
        if phase=="after_record":raise Crash()
    def execute(*args):
        if phase=="before_transfer":raise Crash()
        real_execute(*args)
        if phase=="after_transfer":raise Crash()
    def append(record):
        real_append(record)
        if phase=="after_history":raise Crash()
    def finish(*args,**kwargs):
        real_finish(*args,**kwargs)
        if phase=="after_journal":raise Crash()
    def complete(*args):
        if phase=="before_completion":raise Crash()
        real_complete(*args)
        if phase=="after_completion":raise Crash()
    with monkeypatch.context() as patch:
        patch.setattr(t.recycle.store,"save",save);patch.setattr(t.moves,"_execute_transfer",execute)
        patch.setattr(t.moves,"_append_record",append);patch.setattr(t.moves.journal,"finish",finish)
        patch.setattr(t.recycle.copy_history,"_complete",complete)
        with pytest.raises(Crash):t.history.apply_restore(preview,boundary_confirmed=True)
    restart(t);count=len(t.moves._load());restart(t);assert len(t.moves._load())==count
    completed=phase in {"after_transfer","after_history","after_journal","before_completion","after_completion"}
    state=json.loads(preview.provider_state_json);record_id=state["record"]["id"]
    if completed:
        record=t.recycle.store.load_strict(record_id)
        assert record.status==("restored" if restoring else "active"),t.recycle.recovery_issues
        assert t.history.preview_restore(record._extra["copy_lifecycle"]["current_operation_id"]).ready
    else:
        if restoring:assert t.recycle.store.load_strict(record_id).status=="active"
        assert t.copy_path.exists()!=restoring
    assert not t.moves.recovery_issues,t.moves.recovery_issues
    assert not t.recycle.recovery_issues,t.recycle.recovery_issues


@pytest.mark.parametrize("member_index",[1,2,3,4])
@pytest.mark.parametrize("mode",["rename","copy_publish","copy_remove"])
@pytest.mark.parametrize("restoring",[False,True])
def test_interrupted_family_transfer_retains_exact_bytes_and_retry(copied,monkeypatch,member_index,mode,restoring):
    t=copied
    selected=inverse(t,t.copy.operation_id).inverse_operation_id if restoring else t.copy.operation_id
    # Model a real cross-volume transfer without weakening any native witness.
    if mode!="rename":monkeypatch.setattr(t.moves._engine,"_same_volume",lambda *args:False)
    preview=t.history.preview_restore(selected);assert preview.ready,preview.held
    before={str(member.current_path):member.current_path.read_bytes() for member in preview.family}
    rename=t.moves._engine._rename_no_replace;unlink=Path.unlink;count=0
    def fail_rename(source,target):
        nonlocal count
        rename(source,target);count+=1
        if count==member_index:raise Crash()
    def fail_unlink(path,*args,**kwargs):
        nonlocal count
        result=unlink(path,*args,**kwargs)
        if str(path) in before:
            count+=1
            if count==member_index:raise Crash()
        return result
    with monkeypatch.context() as patch:
        if mode=="copy_remove":patch.setattr(Path,"unlink",fail_unlink)
        else:patch.setattr(t.moves._engine,"_rename_no_replace",fail_rename)
        with pytest.raises(Crash):t.history.apply_restore(preview,boundary_confirmed=True)
    restart(t)
    assert not t.moves.recovery_issues,t.moves.recovery_issues
    assert not t.recycle.recovery_issues,t.recycle.recovery_issues
    # Canonical verified-copy recovery completes after source removal begins;
    # every destination was already verified before that commit boundary.
    completed=mode=="copy_remove" or (member_index==4 and mode=="rename")
    if completed:
        record=t.recycle.record(json.loads(preview.provider_state_json)["record"]["id"])
        follow=t.history.preview_restore(record._extra["copy_lifecycle"]["current_operation_id"])
        assert follow.ready,follow.held
    else:
        assert {path:Path(path).read_bytes() for path in before}==before
        retry=t.history.preview_restore(selected);assert retry.ready,retry.held
        assert t.history.apply_restore(retry,boundary_confirmed=True)[0].status=="complete"


def test_copy_into_unclassified_ingest_requires_exact_confirmation(copied):
    t=copied
    operation=t.moves.copy(t.copy_path,t.source/"imported")
    preview=t.history.preview_restore(operation.operation_id)
    assert preview.ready,preview.held
    assert preview.source_role=="unclassified" and preview.boundary_decision.requires_explicit_confirmation
    assert preview.transfer.mode=="copy_remove"
    assert t.history.apply_restore(preview)[0].status=="held"
    result=t.history.apply_restore(preview,boundary_confirmed=True)[0]
    assert result.status=="complete",result


@pytest.mark.parametrize("committed",[False,True])
def test_interrupted_linked_purge_retains_or_expires_exact_coverage(copied,monkeypatch,committed):
    t=copied;removed=inverse(t,t.copy.operation_id)
    plan=t.recycle.preview_purge((removed.recycle_record_id,));assert plan.ready
    checkpoint=t.moves.journal.append_checkpoint
    def fail_checkpoint(*args,**kwargs):
        if committed:checkpoint(*args,**kwargs)
        raise Crash()
    with monkeypatch.context() as patch:
        patch.setattr(t.moves.journal,"append_checkpoint",fail_checkpoint)
        with pytest.raises(Crash):t.recycle.apply_purge(plan)
    restart(t);restart(t)
    record=t.recycle.record(removed.recycle_record_id)
    assert record.status==("purged" if committed else "active")
    preview=t.history.preview_restore(removed.inverse_operation_id)
    assert preview.ready!=committed,preview.held
    assert not t.recycle.recovery_issues,t.recycle.recovery_issues


def test_future_native_mode_and_current_record_do_not_fall_back(copied):
    t=copied;removed=inverse(t,t.copy.operation_id)
    record_path=t.recycle.store.path_for(removed.recycle_record_id)
    current=record_path.read_bytes();record_path.with_suffix(".json.bak").write_bytes(current)
    value=json.loads(current);value["schema_version"]=999;record_path.write_text(json.dumps(value),encoding="utf-8")
    with pytest.raises(ValueError,match="newer"):t.recycle.record(removed.recycle_record_id)
    record_path.write_bytes(current)
    moved=t.history._record(removed.inverse_operation_id)
    _,_,path=t.coordinator._receipt_path(moved["history_move"])
    native=json.loads(path.read_bytes());native["schema_version"]=999;path.write_text(json.dumps(native),encoding="utf-8")
    assert not t.history.preview_restore(removed.inverse_operation_id).ready


@pytest.mark.parametrize("after",[False,True])
def test_committed_purge_restarts_exact_native_retirement(copied,monkeypatch,after):
    t=copied;removed=inverse(t,t.copy.operation_id)
    plan=t.recycle.preview_purge((removed.recycle_record_id,));assert plan.ready,plan.errors
    transition=HistoryStore.transition_binding
    def crash_retire(store,*args,**kwargs):
        if kwargs.get("receipt_id","").startswith("copy-purge-"):
            if after:transition(store,*args,**kwargs)
            raise Crash()
        return transition(store,*args,**kwargs)
    with monkeypatch.context() as patch:
        patch.setattr(HistoryStore,"transition_binding",crash_retire)
        with pytest.raises(Crash):t.recycle.apply_purge(plan)
    restart(t);restart(t)
    assert not t.recycle.recovery_issues,t.recycle.recovery_issues
    store=HistoryStore(t.config.resolve(path=t.copy_path).scope())
    binding=store.binding(entity_id=t.copy_uuid)
    assert binding["binding_state"]=="retired" and binding["receipt_id"].startswith("copy-purge-")
    assert not t.history.preview_restore(removed.inverse_operation_id).ready
    assert Path(t.moves.copy(t.image,t.target).files[0]["to"])==t.copy_path


def test_foreign_binding_after_purge_commit_holds_retirement_and_staged_files(copied,monkeypatch):
    t=copied;removed=inverse(t,t.copy.operation_id)
    plan=t.recycle.preview_purge((removed.recycle_record_id,));assert plan.ready
    store=HistoryStore(t.config.resolve(path=t.copy_path).scope());before=store.binding(entity_id=t.copy_uuid)
    checkpoint=t.moves.journal.append_checkpoint
    def foreign_after_commit(*args,**kwargs):
        checkpoint(*args,**kwargs)
        store.transition_binding(t.copy_uuid,before["locator"],before["source_token"],state="transit",
            receipt_id="foreign-placement",transit_path=str(removed.current_path))
        raise Crash()
    with monkeypatch.context() as patch:
        patch.setattr(t.moves.journal,"append_checkpoint",foreign_after_commit)
        with pytest.raises(Crash):t.recycle.apply_purge(plan)
    restart(t)
    assert t.recycle.recovery_issues
    assert store.binding(entity_id=t.copy_uuid)["receipt_id"]=="foreign-placement"
    assert list((t.recycle_root/".collectigen-delete").glob("*/*/*"))
    with pytest.raises(Exception):t.moves.copy(t.image,t.target)


def test_cancellation_after_preparation_reconciles_and_retries(copied,monkeypatch):
    t=copied;preview=t.history.preview_restore(t.copy.operation_id)
    with monkeypatch.context() as patch:
        def cancel(*args,**kwargs):raise InterruptedError("synthetic cancellation before physical transfer")
        patch.setattr(t.moves,"_execute_transfer",cancel)
        result=t.history.apply_restore(preview,boundary_confirmed=True)[0]
    assert result.status=="recovery_required"
    restart(t)
    retry=t.history.preview_restore(t.copy.operation_id);assert retry.ready,retry.held
    assert t.history.apply_restore(retry,boundary_confirmed=True)[0].status=="complete"


def test_initial_removal_holds_pending_original_saved_data(copied,monkeypatch):
    t=copied;pending=HistoryStore.has_pending
    monkeypatch.setattr(HistoryStore,"has_pending",lambda store,entity:entity.entity_id==t.context.entity.entity_id or pending(store,entity))
    preview=t.history.preview_restore(t.copy.operation_id)
    assert not preview.ready and "pending saved-data" in " ".join(preview.held)
    assert t.copy_path.exists() and t.image.exists()


def test_linked_purge_rejects_changed_plan_and_preserves_future_record_fields(copied):
    t=copied;removed=inverse(t,t.copy.operation_id)
    record=t.recycle.store.load_strict(removed.recycle_record_id)
    record._extra["future_display"]={"retained":True};t.recycle.store.save(record)
    plan=t.recycle.preview_purge((record.id,));assert plan.ready,plan.errors
    with pytest.raises(RuntimeError,match="plan changed"):
        t.recycle.apply_purge(replace(plan,linked_witnesses_json=""))
    assert removed.current_path.exists()
    t.recycle.apply_purge(plan)
    assert t.recycle.record(record.id)._extra["future_display"]=={"retained":True}


@pytest.mark.parametrize("future",["schema","fields"])
def test_future_linked_admission_is_held_before_journaling_or_file_mutation(copied,future):
    t=copied;preview=t.history.preview_restore(t.copy.operation_id);assert preview.ready
    intent=json.loads(preview.native_intent_json)
    if future=="schema":intent["copy_recycle"]["schema_version"]=999
    else:intent["copy_recycle"]["future_authority"]=True
    preview=replace(preview,native_intent_json=json.dumps(intent))
    preview=replace(preview,fingerprint=t.history._preview_fingerprint(preview))
    before=len(t.moves.journal.operations())
    result=t.history.apply_restore(preview,boundary_confirmed=True)[0]
    assert result.status=="held" and "Unsupported copied-family lifecycle" in result.message
    assert len(t.moves.journal.operations())==before
    assert t.copy_path.exists() and all(not member.proposed_path.exists() for member in preview.family)


def test_linked_recovery_without_native_pointer_never_uses_unmanaged_recovery(copied,monkeypatch):
    t=copied;preview=t.history.preview_restore(t.copy.operation_id);assert preview.ready
    intent=json.loads(preview.native_intent_json)
    operation=t.moves.journal.begin("file_move_linked",metadata={"engine_version":3,"recycle_link":intent["copy_recycle"]})
    t.moves.journal.append_change(operation,item="synthetic incomplete linked receipt",before={},after=intent["transfer"])
    called=[]
    monkeypatch.setattr(t.moves._engine,"recover",lambda *args,**kwargs:called.append(args))
    t.moves.recover_pending()
    assert not called and t.copy_path.exists()
    assert next(item for item in t.moves.journal.operations() if item.id==operation).status=="applying"
    assert any("exact native receipt" in issue for issue in t.moves.recovery_issues)


def test_linked_native_recovery_rejects_foreign_operation_id(copied):
    t=copied;removed=inverse(t,t.copy.operation_id)
    record=t.history._record(removed.inverse_operation_id);pointer=record["history_move"]
    native=t.coordinator._load(pointer)
    payload={**native["intent"]["transfer"],"history_move":pointer}
    with pytest.raises(Exception,match="exact native operation identity"):
        t.coordinator.recover(pointer,payload,t.moves._engine,"op_"+"f"*32)
    assert removed.current_path.exists() and not t.copy_path.exists()


def test_linked_recycle_record_publication_holds_redirected_backup(copied,monkeypatch):
    from core import history_versions
    t=copied;preview=t.history.preview_restore(t.copy.operation_id);assert preview.ready
    reject=history_versions._reject_reparse
    def reject_backup(path):
        if path.name.startswith("recycle_") and path.name.endswith(".json.bak"):
            raise ValueError("synthetic redirected backup")
        return reject(path)
    with monkeypatch.context() as patch:
        patch.setattr(history_versions,"_reject_reparse",reject_backup)
        result=t.history.apply_restore(preview,boundary_confirmed=True)[0]
    assert result.status=="recovery_required" and t.copy_path.exists()
    assert all(not member.proposed_path.exists() for member in preview.family)
    restart(t)
    assert t.history.preview_restore(t.copy.operation_id).ready


def test_unqualified_copy_reports_held_coverage_without_native_fallback(copied):
    t=copied
    legacy_copy={**t.copy.__dict__,"history_move":None}
    row=t.history._row(legacy_copy)
    assert row.coverage=="copy_identity_unavailable" and not row.member_id
    preview=t.recycle.copy_history.preview_restore(legacy_copy)
    assert not preview.ready and "no verified still-image identity" in " ".join(preview.held)
    assert t.copy_path.exists()


@pytest.mark.parametrize("later_data",[False,True])
def test_fully_restored_copy_can_move_normally_and_supersedes_old_inverse(copied,later_data):
    t=copied;removed=inverse(t,t.copy.operation_id);restored=inverse(t,removed.inverse_operation_id)
    if later_data:
        from core.history_workflow import configured_capture
        from core.image_record import ImageRecord
        operation=configured_capture(t.config,(t.copy_path,),operation_kind="manual_edit")
        record=ImageRecord(t.copy_path,history_context=operation.context_for(t.copy_path))
        record.annotation.plain_language.append("A later retained fact.");record.save_sidecar(force=True)
    facts=t.copy_path.with_suffix(".tags.json").read_bytes()
    moved=t.moves.move(t.copy_path,t.target/"organized",group_id="next-reviewed-move")
    current=Path(moved.files[0]["to"])
    assert current.with_suffix(".tags.json").read_bytes()==facts
    assert HistoryStore(t.config.resolve(path=current).scope()).lookup(current).entity_id==t.copy_uuid
    assert moved.recycle_link is None and moved.group_id=="next-reviewed-move"
    assert not t.history.preview_restore(restored.inverse_operation_id).ready
    assert t.history.preview_restore(moved.operation_id).ready


def test_fully_restored_copy_can_be_copied_without_retiring_source_identity(copied):
    t=copied;removed=inverse(t,t.copy.operation_id);restored=inverse(t,removed.inverse_operation_id)
    copied_again=t.moves.copy(t.copy_path,t.target/"another-copy")
    target=Path(copied_again.files[0]["to"])
    store=HistoryStore(t.config.resolve(path=target).scope())
    assert store.lookup(target).entity_id!=t.copy_uuid
    assert store.lookup(t.copy_path).entity_id==t.copy_uuid
    assert t.history.preview_restore(restored.inverse_operation_id).ready


@pytest.mark.parametrize("cross_volume",[False,True])
def test_rolled_back_ordinary_route_keeps_restored_copy_retryable(copied,monkeypatch,cross_volume):
    t=copied;removed=inverse(t,t.copy.operation_id);restored=inverse(t,removed.inverse_operation_id)
    before={path:path.read_bytes() for path in t.moves._engine.related_files(t.copy_path)}
    rename=t.moves._engine._rename_no_replace;calls=0
    def interrupt(source,target):
        nonlocal calls
        rename(source,target);calls+=1
        if calls==2:raise Crash()
    with monkeypatch.context() as patch:
        if cross_volume:patch.setattr(t.moves._engine,"_same_volume",lambda *args:False)
        patch.setattr(t.moves._engine,"_rename_no_replace",interrupt)
        with pytest.raises(Crash):t.moves.move(t.copy_path,t.target/"next")
    restart(t)
    assert not t.moves.recovery_issues,t.moves.recovery_issues
    assert not t.recycle.recovery_issues,t.recycle.recovery_issues
    assert {path:path.read_bytes() for path in before}==before
    assert t.history.preview_restore(restored.inverse_operation_id).ready
    moved=t.moves.move(t.copy_path,t.target/"next")
    assert Path(moved.files[0]["to"]).exists()


@pytest.mark.parametrize("change",["missing","active","foreign_pointer","foreign_uuid","pending"])
def test_restored_copy_ordinary_route_requires_exact_current_recycle_authority(copied,change):
    t=copied;removed=inverse(t,t.copy.operation_id);inverse(t,removed.inverse_operation_id)
    path=t.recycle.store.path_for(removed.recycle_record_id)
    if change=="missing":path.unlink()
    else:
        raw=json.loads(path.read_bytes());link=raw["copy_lifecycle"]
        if change=="active":raw["status"]="active"
        elif change=="foreign_pointer":link["current_pointer"]=t.copy.history_move
        elif change=="foreign_uuid":link["member_id"]="f"*32
        else:link["pending"]={"operation_id":"op_"+"f"*32}
        path.write_text(json.dumps(raw),encoding="utf-8")
    with pytest.raises(Exception):t.moves.move(t.copy_path,t.target/"must-not-move")
    assert t.copy_path.exists() and not (t.target/"must-not-move"/t.copy_path.name).exists()


def test_ordinary_recycle_history_uses_its_qualified_record_provider(copied):
    t=copied
    record=t.recycle.apply_recycle(t.recycle.preview_recycle(t.image),boundary_confirmed=True)
    preview=t.history.preview_restore(record.move_operation_id)
    assert preview.ready and preview.provider=="recycle",preview.held
    assert Path(record.current_path).exists() and t.recycle.record(record.id).status=="active"


def test_legacy_undo_and_route_cannot_bypass_linked_owner(copied):
    t=copied;removed=inverse(t,t.copy.operation_id)
    with pytest.raises(ValueError,match="linked"):t.moves.undo_last()
    with pytest.raises(ValueError,match="linked"):t.moves.restore_path(removed.current_path)
    with pytest.raises(ValueError,match="Restore this retained copy"):
        t.recycle.preview_route(removed.recycle_record_id,t.source,route="ingest")
    with pytest.raises(ValueError,match="linked"):
        t.moves.move(removed.current_path,t.source)
    assert removed.current_path.exists()
