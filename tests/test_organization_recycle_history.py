"""Synthetic ordinary Recycle lifecycle; no real media or user storage."""
from dataclasses import replace
import json
from pathlib import Path

import pytest

from core.edit_service import MoveHistoryService
from core.history_versions import HistoryStore
from core.organization_history import OrganizationHistoryService
from core.recycle_bin import RecycleBinService, RecycleRecord, RecycleFile
from core.verified_transfer import TransferRecoveryRequired
from test_history_moves import rig


class Crash(BaseException):pass


@pytest.fixture
def ordinary(rig):
    t=rig;t.recycle_root=t.root/"recycle";t.recycle_root.mkdir()
    t.settings.recycle_directory=str(t.recycle_root);t.settings.save(t.settings_path)
    t.image.with_suffix(".txt").write_bytes(b"synthetic caption")
    t.image.with_suffix(".xmp").write_bytes(b"synthetic xmp")
    t.moves=MoveHistoryService(t.root/"moves.json",history_coordinator=t.coordinator)
    t.recycle=RecycleBinService(t.settings,t.moves,t.root/"recycle-index")
    t.history=OrganizationHistoryService(t.moves)
    return t


def restart(t):
    t.moves=MoveHistoryService(t.moves.history_path,history_coordinator=t.coordinator)
    t.recycle=RecycleBinService(t.settings,t.moves,t.recycle.store.root)
    t.history=OrganizationHistoryService(t.moves)


def enter(t):
    return t.recycle.apply_recycle(t.recycle.preview_recycle(t.image),boundary_confirmed=True)


def apply(t,record,action="restore_origin",**kwargs):
    preview=t.recycle.preview_history(record.id,action=action,**kwargs)
    assert preview is not None and preview.ready,preview.held if preview else None
    result=t.recycle.apply_history(preview,boundary_confirmed=True)[0]
    assert result.status=="complete",result
    return t.recycle.store.load_strict(record.id),result


def test_entry_restore_repeated_inverse_preserves_exact_identity_and_origin(ordinary):
    t=ordinary;before={p:p.read_bytes() for p in t.moves._engine.related_files(t.image)}
    record=enter(t);assert record.to_dict()["schema_version"]==3
    entry=t.history._record(record.move_operation_id)
    assert entry["operation_kind"]=="recycle" and entry["recycle_lifecycle"]["record_id"]==record.id
    assert t.coordinator._load(entry["history_move"])["intent"]["entity_id"]==t.context.entity.entity_id
    assert not t.image.exists()
    restored,first=apply(t,record)
    assert restored.routed_operation_id==first.inverse_operation_id!=entry["operation_id"]
    assert t.context.store.lookup(t.image).entity_id==t.context.entity.entity_id
    for _ in range(2):
        preview=t.history.preview_restore(first.inverse_operation_id);assert preview.ready,preview.held
        first=t.history.apply_restore(preview,boundary_confirmed=True)[0];assert first.status=="complete",first
    assert {p:p.read_bytes() for p in before}==before
    assert t.recycle.store.load_strict(record.id).original_path==str(t.image)
    restart(t);assert not t.recycle.recovery_issues and not t.moves.recovery_issues


@pytest.mark.parametrize("route",["ingest","library"])
def test_exact_route_returns_to_same_retained_slot_then_same_outside_placement(ordinary,route):
    t=ordinary;record=enter(t);slot=record.current_path
    profile=t.settings.library_registry().get("target") if route=="library" else None
    destination=t.target if profile else t.source
    routed,outcome=apply(t,record,"route_"+route,destination=destination,destination_profile=profile)
    assert routed.status=="routed_"+route and Path(routed.current_path)==destination/t.image.name
    retained,_=apply(t,routed,"return_to_recycle")
    assert retained.current_path==slot and retained.status=="active"
    outside,_=apply(t,retained,"restore_placement")
    assert outside.current_path==routed.current_path and outside.original_path==str(t.image)


def test_current_saved_facts_and_supported_new_companion_survive_return(ordinary):
    from core.history_workflow import configured_capture
    from core.image_record import ImageRecord
    t=ordinary;t.image.with_suffix(".txt").unlink()
    record=enter(t);record,_=apply(t,record)
    t.image.with_suffix(".txt").write_bytes(b"new current caption")
    operation=configured_capture(t.config,(t.image,),operation_kind="manual_edit")
    data=ImageRecord(t.image,history_context=operation.context_for(t.image))
    data.annotation.plain_language.append("A current retained fact.");data.save_sidecar(force=True)
    current=t.image.with_suffix(".tags.json").read_bytes()
    record,_=apply(t,record,"return_to_recycle")
    record,_=apply(t,record,"restore_placement")
    assert t.image.with_suffix(".tags.json").read_bytes()==current
    assert t.image.with_suffix(".txt").read_bytes()==b"new current caption"


@pytest.mark.parametrize("drift",["record","pointer","missing","replacement","extra","root","occupied"])
def test_compared_authority_drift_holds_without_mutation(ordinary,drift):
    t=ordinary;record=enter(t);preview=t.recycle.preview_history(record.id);assert preview.ready,preview.held
    retained=Path(record.current_path)
    if drift in {"record","pointer"}:
        raw=record.to_dict()
        if drift=="record":raw["recycle_lifecycle"]["member_id"]="f"*32
        else:raw["recycle_lifecycle"]["current_pointer"]["digest"]="0"*64
        t.recycle.store.path_for(record.id).write_text(json.dumps(raw),encoding="utf-8")
    elif drift=="missing":t.recycle.store.path_for(record.id).unlink()
    elif drift=="replacement":
        replacement=retained.with_suffix(".swap");replacement.write_bytes(retained.read_bytes());replacement.replace(retained)
    elif drift=="extra":retained.with_suffix(".txt").write_bytes(b"changed retained companion")
    elif drift=="root":
        other=t.root/"new-recycle";other.mkdir();t.settings.recycle_directory=str(other);t.settings.save(t.settings_path)
    else:t.image.write_bytes(b"foreign occupant")
    result=t.recycle.apply_history(preview,boundary_confirmed=True)[0]
    assert result.status=="held",result
    assert retained.exists()


def test_exact_legacy_active_record_qualifies_but_no_path_lookup_is_used(ordinary,monkeypatch):
    t=ordinary
    plan=t.recycle.preview_recycle(t.image);moved=t.moves.move(t.image,plan.transfer.destination,preview=plan.transfer)
    record=plan.record;record.status="active";record.move_operation_id=moved.operation_id
    record.files=tuple(RecycleFile(f["from"],f["to"],f["sha256"]) for f in moved.files);t.recycle.store.save(record)
    monkeypatch.setattr(t.moves,"record_for_path",lambda *a:pytest.fail("path authority"))
    record,result=apply(t,record)
    assert record.to_dict()["schema_version"]==3 and result.inverse_operation_id!=moved.operation_id
    record,_=apply(t,record,"return_to_recycle");assert record.status=="active"


def test_legacy_terminal_record_does_not_gain_implicit_native_coverage(ordinary):
    t=ordinary;plan=t.recycle.preview_recycle(t.image)
    moved=t.moves.move(t.image,plan.transfer.destination,preview=plan.transfer)
    record=plan.record;record.status="restored";record.move_operation_id=moved.operation_id;t.recycle.store.save(record)
    preview=t.recycle.preview_history(record.id)
    assert preview is not None and not preview.ready


@pytest.mark.parametrize("restoring",[False,True])
@pytest.mark.parametrize("phase",["pending","transfer","history","journal","completion"])
def test_publication_crash_restart_reconciles_only_exact_pending_operation(ordinary,monkeypatch,restoring,phase):
    t=ordinary
    record=enter(t) if restoring else None
    preview=t.recycle.preview_history(record.id) if restoring else t.recycle.organization_history.preview_entry(t.recycle.preview_recycle(t.image))
    assert preview.ready,preview.held
    state=json.loads(preview.provider_state_json);record_id=state["record"]["id"]
    saved=t.recycle.store.save;execute=t.moves._execute_transfer;append=t.moves._append_record
    finish=t.moves.journal.finish;complete=t.recycle.organization_history._complete
    def save(value):
        saved(value)
        if phase=="pending" and value._extra.get("recycle_lifecycle",{}).get("pending"):raise Crash()
    def transfer(*args,**kwargs):
        execute(*args,**kwargs)
        if phase=="transfer":raise Crash()
    def history(*args,**kwargs):
        append(*args,**kwargs)
        if phase=="history":raise Crash()
    def journal(*args,**kwargs):
        finish(*args,**kwargs)
        if phase=="journal":raise Crash()
    def completion(*args,**kwargs):
        complete(*args,**kwargs)
        if phase=="completion":raise Crash()
    with monkeypatch.context() as patch:
        patch.setattr(t.recycle.store,"save",save);patch.setattr(t.moves,"_execute_transfer",transfer)
        patch.setattr(t.moves,"_append_record",history);patch.setattr(t.moves.journal,"finish",journal)
        patch.setattr(t.recycle.organization_history,"_complete",completion)
        with pytest.raises(Crash):t.recycle.apply_history(preview,boundary_confirmed=True)
    restart(t);restart(t)
    assert not t.moves.recovery_issues,t.moves.recovery_issues
    assert not t.recycle.recovery_issues,t.recycle.recovery_issues
    record=t.recycle.store.load_strict(record_id)
    assert record.status==("active" if restoring else "cancelled") if phase=="pending" else record.status==("restored" if restoring else "active")


@pytest.mark.parametrize("cross_volume",[False,True])
def test_interrupted_restore_rolls_back_and_retries_exactly(ordinary,monkeypatch,cross_volume):
    t=ordinary;record=enter(t)
    if cross_volume:monkeypatch.setattr(t.moves._engine,"_same_volume",lambda *a:False)
    preview=t.recycle.preview_history(record.id);assert preview.ready,preview.held
    rename=t.moves._engine._rename_no_replace;count=0
    def interrupted(source,target):
        nonlocal count
        rename(source,target);count+=1
        if count==2:raise Crash()
    with monkeypatch.context() as patch:
        patch.setattr(t.moves._engine,"_rename_no_replace",interrupted)
        with pytest.raises(Crash):t.recycle.apply_history(preview,boundary_confirmed=True)
    restart(t)
    assert not t.recycle.recovery_issues,t.recycle.recovery_issues
    assert t.recycle.store.load_strict(record.id).status=="active"
    restored,_=apply(t,record);assert restored.status=="restored"


def test_typed_purge_retires_only_exact_uuid_and_expires_history(ordinary):
    t=ordinary;record=enter(t);operation=record.move_operation_id
    plan=t.recycle.preview_purge((record.id,));assert plan.ready,plan.errors
    wrappers=json.loads(plan.linked_witnesses_json);assert wrappers[0]["provider"]=="recycle"
    t.recycle.apply_purge(plan)
    binding=t.context.store.binding(entity_id=t.context.entity.entity_id)
    assert binding["binding_state"]=="retired" and binding["receipt_id"].startswith("recycle-purge-")
    assert not t.history.preview_restore(operation).ready
    restart(t);assert not t.recycle.recovery_issues,t.recycle.recovery_issues


@pytest.mark.parametrize("committed",[False,True])
def test_purge_crash_recovery_obeys_commit_boundary(ordinary,monkeypatch,committed):
    import core.recycle_bin as module
    t=ordinary;record=enter(t);plan=t.recycle.preview_purge((record.id,));assert plan.ready,plan.errors
    checkpoint=t.moves.journal.append_checkpoint;rename=module.os.rename
    def commit(*args,**kwargs):
        checkpoint(*args,**kwargs)
        if kwargs.get("item")=="deletion_committed":raise Crash()
    def stage(*args,**kwargs):rename(*args,**kwargs);raise Crash()
    with monkeypatch.context() as patch:
        patch.setattr(t.moves.journal,"append_checkpoint",commit) if committed else patch.setattr(module.os,"rename",stage)
        with pytest.raises(Crash):t.recycle.apply_purge(plan)
    restart(t);restart(t)
    assert not t.recycle.recovery_issues,t.recycle.recovery_issues
    recovered=t.recycle.store.load_strict(record.id)
    assert recovered.status==("purged" if committed else "active")
    assert Path(record.current_path).exists() is not committed


def test_mixed_copy_and_ordinary_purge_keeps_typed_authorities_separate(ordinary):
    t=ordinary;copy=t.moves.copy(t.image,t.target)
    comparison=t.history.preview_restore(copy.operation_id);assert comparison.ready,comparison.held
    removed=t.history.apply_restore(comparison,boundary_confirmed=True)[0];assert removed.status=="complete",removed
    record=enter(t);plan=t.recycle.preview_purge((record.id,removed.recycle_record_id));assert plan.ready,plan.errors
    assert {value["provider"] for value in json.loads(plan.linked_witnesses_json)}=={"recycle","copy_recycle"}
    t.recycle.apply_purge(plan);restart(t)
    assert not t.recycle.recovery_issues,t.recycle.recovery_issues


def test_qualified_lifecycle_cannot_use_legacy_undo_or_untyped_purge(ordinary):
    t=ordinary;record=enter(t)
    with pytest.raises(ValueError,match="linked"):t.moves.undo_last()
    with pytest.raises(ValueError,match="linked"):t.moves.restore_path(Path(record.current_path))
    plan=t.recycle.preview_purge((record.id,));assert plan.ready,plan.errors
    with pytest.raises(RuntimeError):t.recycle.apply_purge(replace(plan,linked_witnesses_json=""))
    assert Path(record.current_path).exists()


def test_outside_normal_route_keeps_facts_and_supersedes_old_lifecycle(ordinary):
    t=ordinary;record=enter(t);record,outcome=apply(t,record)
    moved=t.moves.move(t.image,t.target)
    assert moved.recycle_lifecycle is None
    assert not t.history.preview_restore(outcome.inverse_operation_id).ready
    assert t.history.preview_restore(moved.operation_id).ready


def test_future_lifecycle_preview_and_receipt_do_not_fall_back(ordinary):
    t=ordinary;record=enter(t)
    record._extra["recycle_lifecycle"]["schema_version"]=999;t.recycle.store.save(record)
    preview=t.recycle.preview_history(record.id);assert preview is not None and not preview.ready
    assert not t.recycle.preview_purge((record.id,)).ready


def test_plain_move_into_recycle_without_record_stays_held(ordinary):
    t=ordinary;moved=t.moves.move(t.image,t.recycle_root/"unlinked")
    preview=t.history.preview_restore(moved.operation_id)
    assert not preview.ready and "exact Recycle record" in " ".join(preview.held)


@pytest.mark.parametrize("action",["enter","restore"])
@pytest.mark.parametrize("mode",["rename","copy_publish","copy_remove"])
@pytest.mark.parametrize("member_index",[2,4])
def test_partial_family_crash_preserves_verified_transfer_commit_boundary(ordinary,monkeypatch,action,mode,member_index):
    t=ordinary
    if mode=="rename":
        # Ingest is intentionally unclassified and requires verified copying.
        # Use the configured Local Only library for a real rename admission.
        t.image=Path(t.moves.move(t.image,t.target).files[0]["to"])
    record=enter(t) if action=="restore" else None
    if mode!="rename":monkeypatch.setattr(t.moves._engine,"_same_volume",lambda *a:False)
    preview=t.recycle.preview_history(record.id) if record else t.recycle.organization_history.preview_entry(t.recycle.preview_recycle(t.image))
    assert preview.ready,preview.held
    assert preview.transfer.mode==("rename" if mode=="rename" else "copy_remove")
    before={m.current_path:m.current_path.read_bytes() for m in preview.family}
    record_id=json.loads(preview.provider_state_json)["record"]["id"]
    rename=t.moves._engine._rename_no_replace;unlink=Path.unlink;count=0
    def moved(source,target):
        nonlocal count
        rename(source,target);count+=1
        if count==member_index:raise Crash()
    def removed(path,*args,**kwargs):
        nonlocal count
        result=unlink(path,*args,**kwargs)
        if path in before:
            count+=1
            if count==member_index:raise Crash()
        return result
    with monkeypatch.context() as patch:
        if mode=="copy_remove":patch.setattr(Path,"unlink",removed)
        else:patch.setattr(t.moves._engine,"_rename_no_replace",moved)
        with pytest.raises(Crash):t.recycle.apply_history(preview,boundary_confirmed=True)
    restart(t);restart(t)
    assert not t.moves.recovery_issues,t.moves.recovery_issues
    assert not t.recycle.recovery_issues,t.recycle.recovery_issues
    complete=mode=="copy_remove" or (mode=="rename" and member_index==4)
    record=t.recycle.store.load_strict(record_id)
    if complete:
        assert record.status==("restored" if action=="restore" else "active")
        assert all(m.proposed_path.read_bytes()==before[m.current_path] for m in preview.family)
    else:
        assert {path:path.read_bytes() for path in before}==before
        if action=="restore":assert t.recycle.preview_history(record.id).ready
        else:assert t.recycle.organization_history.preview_entry(t.recycle.preview_recycle(t.image)).ready


def test_collision_held_preview_retains_only_proven_operation_and_member(ordinary):
    t=ordinary;record=enter(t);ready=t.recycle.preview_history(record.id);assert ready.ready
    t.image.write_bytes(b"occupied origin")
    held=t.recycle.preview_history(record.id)
    assert not held.ready and held.held
    assert (held.operation_id,held.member_id,held.group_id)==(ready.operation_id,ready.member_id,ready.group_id)
    record._extra["recycle_lifecycle"]["member_id"]="f"*32;t.recycle.store.save(record)
    unproven=t.recycle.preview_history(record.id)
    assert not unproven.ready and not unproven.member_id


def test_initial_entry_requires_no_prior_move_document_or_path_lookup(ordinary,monkeypatch):
    t=ordinary;assert not t.moves.history_path.exists()
    monkeypatch.setattr(t.moves,"record_for_path",lambda *args:pytest.fail("Path lookup is not entry authority"))
    record=enter(t);assert record.status=="active"


def test_declined_initial_native_boundary_writes_nothing(ordinary):
    t=ordinary;preview=t.recycle.organization_history.preview_entry(t.recycle.preview_recycle(t.image))
    assert preview.ready and preview.boundary_decision.requires_explicit_confirmation
    result=t.recycle.apply_history(preview,boundary_confirmed=False)[0]
    assert result.status=="held" and t.image.exists()
    assert not t.moves.history_path.exists() and not t.recycle.store.records()


def test_legacy_native_purge_has_exact_binding_witness_and_retirement(ordinary):
    t=ordinary;plan=t.recycle.preview_recycle(t.image)
    moved=t.moves.move(t.image,plan.transfer.destination,preview=plan.transfer)
    record=plan.record;record.status="active";record.move_operation_id=moved.operation_id
    record.files=tuple(RecycleFile(f["from"],f["to"],f["sha256"]) for f in moved.files);t.recycle.store.save(record)
    purge=t.recycle.preview_purge((record.id,));assert purge.ready,purge.errors
    assert json.loads(purge.linked_witnesses_json)[0]["provider"]=="recycle"
    t.recycle.apply_purge(purge);restart(t);restart(t)
    assert not t.recycle.recovery_issues,t.recycle.recovery_issues
    assert t.context.store.binding(entity_id=t.context.entity.entity_id)["binding_state"]=="retired"


def test_foreign_binding_after_purge_commit_holds_remaining_cleanup(ordinary,monkeypatch):
    t=ordinary;record=enter(t);plan=t.recycle.preview_purge((record.id,));assert plan.ready,plan.errors
    store=t.context.store;before=store.binding(entity_id=t.context.entity.entity_id)
    checkpoint=t.moves.journal.append_checkpoint
    def foreign(*args,**kwargs):
        checkpoint(*args,**kwargs)
        if kwargs.get("item")=="deletion_committed":
            store.transition_binding(t.context.entity.entity_id,before["locator"],before["source_token"],state="transit",
                receipt_id="foreign-placement",transit_path=record.current_path)
            raise Crash()
    with monkeypatch.context() as patch:
        patch.setattr(t.moves.journal,"append_checkpoint",foreign)
        with pytest.raises(Crash):t.recycle.apply_purge(plan)
    restart(t)
    assert t.recycle.recovery_issues
    assert store.binding(entity_id=t.context.entity.entity_id)["receipt_id"]=="foreign-placement"
    assert list((t.recycle_root/".collectigen-delete").glob("*/*/*"))


def test_untyped_purge_replay_cannot_claim_qualified_record(ordinary):
    t=ordinary;record=enter(t)
    operation=t.moves.journal.begin("recycle_permanent_delete",metadata={"engine_version":1})
    t.moves.journal.finish(operation,result={"entry_ids":[record.id]})
    restart(t)
    assert any("untyped purge authority" in issue for issue in t.recycle.recovery_issues)
    assert t.recycle.store.load_strict(record.id).status=="active" and Path(record.current_path).exists()
