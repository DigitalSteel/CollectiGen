"""Synthetic managed move/restart integration; no application or user data."""
from pathlib import Path

import pytest

from core.edit_service import MoveHistoryService
from core.history_versions import HistoryStore, HistoryError, _source_token
from core.verified_transfer import TransferRecoveryRequired
from test_history_moves import rig


def service(rig):
    return MoveHistoryService(rig.root/"operations"/"moves.json",history_coordinator=rig.coordinator)


def test_app_state_installs_history_authority_before_startup_recovery(rig,monkeypatch):
    from core import AppState,TagDatabase
    from core.history_moves import HistoryMoveCoordinator
    calls=[]
    def recover(moves):
        assert isinstance(moves.history_coordinator,HistoryMoveCoordinator)
        assert moves.history_coordinator.configuration.settings is rig.settings
        calls.append(moves)
    monkeypatch.setattr(MoveHistoryService,'recover_pending',recover)
    state=AppState(settings=rig.settings,knowledge=TagDatabase(rig.root/'startup-tags.json'))
    try:
        assert calls==[state.moves]
    finally:
        state.jobs.shutdown()


@pytest.mark.parametrize("destination",["target","problems"])
def test_managed_move_reopen_and_undo_preserves_uuid_and_all_versions(rig,destination):
    moves=service(rig)
    record=moves.move(rig.image,getattr(rig,destination),force_copy=True)
    assert record.history_move
    reopened=service(rig)
    assert not reopened.recovery_issues
    reopened.restore_path(Path(record.files[0]["to"]),force_copy=True)
    entity=rig.context.store.lookup(rig.image)
    assert entity.entity_id==rig.context.entity.entity_id
    assert len(rig.context.store.query(entity).versions)==3
    assert not service(rig).recovery_issues


def test_copy_undo_retires_only_copy_and_path_reuse_gets_another_uuid(rig):
    moves=service(rig)
    record=moves.copy(rig.image,rig.target)
    target=Path(record.files[0]["to"])
    store=HistoryStore(rig.config.resolve(path=target).scope())
    copied=store.lookup(target)
    assert copied.entity_id!=rig.context.entity.entity_id
    service(rig).restore_path(target)
    assert not target.exists()
    assert rig.context.store.lookup(rig.image)==rig.context.entity
    record=service(rig).copy(rig.image,rig.target)
    assert store.lookup(Path(record.files[0]["to"])).entity_id!=copied.entity_id


def test_restart_completes_native_history_after_files_and_before_global_commit(rig,monkeypatch):
    moves=service(rig)
    original=rig.coordinator._import_versions
    monkeypatch.setattr(rig.coordinator,"_import_versions",lambda *args:(_ for _ in ()).throw(OSError("history storage offline")))
    with pytest.raises(TransferRecoveryRequired):moves.move(rig.image,rig.target,force_copy=True)
    assert moves.journal.operations()[0].status=="applying"
    monkeypatch.setattr(rig.coordinator,"_import_versions",original)
    reopened=service(rig)
    assert not reopened.recovery_issues
    assert reopened.last_available().history_move
    target=rig.target/rig.image.name
    store=HistoryStore(rig.config.resolve(path=target).scope())
    assert len(store.query(store.lookup(target)).versions)==3
    assert not service(rig).recovery_issues


def test_native_recovery_without_configuration_never_runs_legacy_recovery(rig,monkeypatch):
    moves=service(rig)
    monkeypatch.setattr(moves,"_append_record",lambda *a:(_ for _ in ()).throw(OSError("global history offline")))
    with pytest.raises(TransferRecoveryRequired):moves.move(rig.image,rig.target)
    reopened=MoveHistoryService(moves.history_path)
    assert reopened.recovery_issues and reopened.journal.operations()[0].status=="applying"
    assert (rig.target/rig.image.name).exists()
    assert not service(rig).recovery_issues


def test_cross_volume_failed_source_removal_renews_only_witnessed_rollback_instance(rig,monkeypatch):
    moves=service(rig)
    original=Path.unlink; before=_source_token(rig.image)
    sidecar=rig.image.with_suffix(".tags.json")
    def fail_source_sidecar(path,*a,**kw):
        if path==sidecar:raise OSError("simulated remove failure")
        return original(path,*a,**kw)
    with monkeypatch.context() as patch:
        patch.setattr(Path,"unlink",fail_source_sidecar)
        with pytest.raises(OSError,match="remove failure"):
            moves.move(rig.image,rig.target,force_copy=True)
    entity=rig.context.store.lookup(rig.image)
    assert entity.entity_id==rig.context.entity.entity_id
    assert entity.source_token!=before
    assert len(rig.context.store.query(entity).versions)==3
    assert not (rig.target/rig.image.name).exists()


def test_copy_undo_crash_after_partial_deletion_restarts_with_exact_tombstone(rig,monkeypatch):
    moves=service(rig); copied=moves.copy(rig.image,rig.target)
    target=Path(copied.files[0]["to"])
    original=Path.unlink
    def fail_staged_sidecar(path,*a,**kw):
        if ".tags.json.collectigen-copy-undo-" in path.name and path.exists():raise OSError("cleanup interrupted")
        return original(path,*a,**kw)
    with monkeypatch.context() as patch:
        patch.setattr(Path,"unlink",fail_staged_sidecar)
        with pytest.raises(TransferRecoveryRequired):moves.restore_path(target)
    reopened=service(rig)
    assert not reopened.recovery_issues
    assert not target.exists() and rig.image.exists()
    assert reopened.last_available() is None
    assert rig.context.store.lookup(rig.image)==rig.context.entity


def test_wrong_instance_in_copy_undo_staging_is_held_without_deletion(rig,monkeypatch):
    moves=service(rig); copied=moves.copy(rig.image,rig.target)
    target=Path(copied.files[0]["to"])
    def crash(payload,operation_id,**kwargs):
        temporary=moves._engine._copy_undo_temporary(target,operation_id)
        target.rename(temporary)
        raise KeyboardInterrupt("process stopped after staging")
    monkeypatch.setattr(moves._engine,"execute_copy_undo",crash)
    with pytest.raises(KeyboardInterrupt):moves.restore_path(target)
    pending=next(op for op in moves.journal.operations() if op.status=="applying")
    temporary=moves._engine._copy_undo_temporary(target,pending.id)
    replacement=rig.target/"replacement.tmp"; replacement.write_bytes(temporary.read_bytes()); replacement.replace(temporary)
    reopened=service(rig)
    assert reopened.recovery_issues and temporary.exists()
    assert not target.exists()


def test_legacy_unconfigured_service_does_not_enroll_or_invent_receipts(rig):
    moves=MoveHistoryService(rig.root/"legacy"/"moves.json")
    image=rig.root/"plain.png"; image.write_bytes(b"synthetic unconfigured")
    record=moves.move(image,rig.root/"plain-destination")
    assert record.history_move is None
    moves.undo_last()
    assert image.exists()


def test_global_history_retention_keeps_native_transit_return_receipt(rig):
    from core.edit_service import MoveRecord
    moves=service(rig); original=moves.move(rig.image,rig.problems)
    legacy=[MoveRecord([],"synthetic terminal history","",operation_id=f"old-{n}").__dict__ for n in range(1000)]
    moves._save([original.__dict__,*legacy])
    moves._append_record(MoveRecord([],"last synthetic history","",operation_id="last"))
    moves.journal.retention=1
    terminal=moves.journal.begin("synthetic_terminal")
    moves.journal.finish(terminal)
    assert moves.journal.prune()["operations_removed"]==1
    target=Path(original.files[0]["to"])
    assert moves.record_for_path(target).history_move==original.history_move
    moves.restore_path(target)
    assert rig.context.store.lookup(rig.image).entity_id==rig.context.entity.entity_id


def test_restart_finishes_one_store_committed_transition(rig,monkeypatch):
    moves=service(rig); original=rig.coordinator._transition
    def fail_destination(store,intent,locator,state,token,**kwargs):
        if state=="active" and store.scope.key==intent["target_scope"]:
            raise OSError("second store offline")
        return original(store,intent,locator,state,token,**kwargs)
    with monkeypatch.context() as patch:
        patch.setattr(rig.coordinator,"_transition",fail_destination)
        with pytest.raises(TransferRecoveryRequired):moves.move(rig.image,rig.target,force_copy=True)
    assert rig.context.store.binding(entity_id=rig.context.entity.entity_id)["binding_state"]=="retired"
    reopened=service(rig)
    assert not reopened.recovery_issues
    target=rig.target/rig.image.name; store=HistoryStore(rig.config.resolve(path=target).scope())
    assert store.lookup(target).entity_id==rig.context.entity.entity_id
    assert len(store.query(store.lookup(target)).versions)==3


def test_rename_crash_after_witness_before_publication_rolls_back_once(rig,monkeypatch):
    moves=service(rig)
    monkeypatch.setattr(moves._engine,"_rename_no_replace",lambda *a:(_ for _ in ()).throw(KeyboardInterrupt("power loss")))
    with pytest.raises(KeyboardInterrupt):moves.move(rig.image,rig.target)
    assert rig.context.store.binding(entity_id=rig.context.entity.entity_id)["binding_state"]=="moving"
    reopened=service(rig)
    assert not reopened.recovery_issues
    assert rig.context.store.lookup(rig.image).entity_id==rig.context.entity.entity_id
    assert not service(rig).recovery_issues


def test_failed_transit_return_preserves_prior_receipt_for_retry(rig,monkeypatch):
    moves=service(rig); first=moves.move(rig.image,rig.problems,force_copy=True)
    original=rig.coordinator._observer
    with monkeypatch.context() as patch:
        def unavailable(*args):
            observe=original(*args)
            def call(event,*args):
                if event=="publish":raise OSError("no witness")
                return observe(event,*args)
            return call
        patch.setattr(rig.coordinator,"_observer",unavailable)
        with pytest.raises(OSError,match="witness"):
            moves.restore_path(Path(first.files[0]["to"]),force_copy=True)
    moves.restore_path(Path(first.files[0]["to"]),force_copy=True)
    assert rig.context.store.lookup(rig.image).entity_id==rig.context.entity.entity_id


def test_cancelled_copy_undo_keeps_receipt_reusable(rig,monkeypatch):
    moves=service(rig); copied=moves.copy(rig.image,rig.target)
    target=Path(copied.files[0]["to"])
    with monkeypatch.context() as patch:
        patch.setattr(moves._engine,"execute_copy_undo",lambda *a,**kw:(_ for _ in ()).throw(InterruptedError("cancelled")))
        with pytest.raises(InterruptedError):moves.restore_path(target)
    moves.restore_path(target)
    assert not target.exists() and rig.image.exists()


@pytest.mark.parametrize("after_source_removal",[False,True])
def test_equal_byte_replacement_during_copy_rollback_is_neither_rebound_nor_deleted(rig,monkeypatch,after_source_removal):
    moves=service(rig); original=Path.unlink
    target=rig.target/rig.image.name
    sidecar=rig.image.with_suffix(".tags.json")
    replaced=False
    def interrupted(path,*args,**kwargs):
        nonlocal replaced
        trigger=sidecar if after_source_removal else rig.image
        if path==trigger and not replaced:
            replaced=True
            replacement=rig.target/"replacement.tmp"
            replacement.write_bytes(target.read_bytes()); replacement.replace(target)
            raise OSError("source removal interrupted after external replacement")
        return original(path,*args,**kwargs)
    with monkeypatch.context() as patch:
        patch.setattr(Path,"unlink",interrupted)
        with pytest.raises(TransferRecoveryRequired):moves.move(rig.image,rig.target,force_copy=True)
    assert target.exists()
    if after_source_removal:assert not rig.image.exists()
    reopened=service(rig)
    assert reopened.recovery_issues and target.exists()
    with pytest.raises(HistoryError):rig.context.store.lookup(rig.image)


@pytest.mark.parametrize("when",["before_witness","after_witness","later_occupancy"])
def test_native_copy_preserves_staging_changed_after_admission(rig,monkeypatch,when):
    moves=service(rig); original=moves._engine._copy_verified
    stage=None; protected=None
    def copy(source,target,digest):
        nonlocal stage,protected
        if stage is None:
            identity=original(source,target,digest); stage=target
            if when=="before_witness":
                replacement=target.with_name("foreign.tmp"); replacement.write_bytes(target.read_bytes()); replacement.replace(target)
                protected=target
            elif when=="later_occupancy":
                protected=target.with_name(target.name.replace("sample.png","sample.tags.json"))
                protected.write_bytes(b"foreign staging occupant")
            return identity
        if when=="after_witness":
            replacement=stage.with_name("foreign.tmp"); replacement.write_bytes(stage.read_bytes()); replacement.replace(stage)
            protected=stage
            raise OSError("copy interrupted after stage replacement")
        return original(source,target,digest)
    monkeypatch.setattr(moves._engine,"_copy_verified",copy)
    with pytest.raises(TransferRecoveryRequired):moves.move(rig.image,rig.target,force_copy=True)
    assert protected.exists() and rig.image.exists()
    assert service(rig).recovery_issues and protected.exists()


def test_native_rollback_preserves_restore_staging_occupied_after_source_removal(rig,monkeypatch):
    moves=service(rig); original=Path.unlink; protected=None
    def unlink(path,*args,**kwargs):
        nonlocal protected
        if path==rig.image.with_suffix(".tags.json"):
            operation=next(op for op in moves.journal.operations() if op.status=="applying")
            protected=rig.image.with_name(f".{rig.image.name}.collectigen-restore-{operation.id}.tmp")
            protected.write_bytes(b"foreign rollback evidence")
            raise OSError("source sidecar removal interrupted")
        return original(path,*args,**kwargs)
    with monkeypatch.context() as patch:
        patch.setattr(Path,"unlink",unlink)
        with pytest.raises(TransferRecoveryRequired):moves.move(rig.image,rig.target,force_copy=True)
    assert protected.read_bytes()==b"foreign rollback evidence" and not rig.image.exists()
    assert service(rig).recovery_issues
    assert protected.read_bytes()==b"foreign rollback evidence"


def test_copy_undo_preserves_equal_byte_staged_replacement_before_delete(rig,monkeypatch):
    moves=service(rig); copied=moves.copy(rig.image,rig.target)
    target=Path(copied.files[0]["to"]); original=moves._engine._rename_no_replace
    first=None
    def rename(source,destination):
        nonlocal first
        original(source,destination)
        if first is None:first=destination
        else:
            replacement=first.with_name("foreign.tmp"); replacement.write_bytes(first.read_bytes()); replacement.replace(first)
    monkeypatch.setattr(moves._engine,"_rename_no_replace",rename)
    with pytest.raises(TransferRecoveryRequired):moves.restore_path(target)
    assert first.exists() and not target.exists()
    assert service(rig).recovery_issues and first.exists()


def test_copy_undo_preserves_staging_occupied_after_preflight(rig,monkeypatch):
    moves=service(rig); copied=moves.copy(rig.image,rig.target)
    target=Path(copied.files[0]["to"]); original=moves._engine._sha256
    protected=None
    def digest(path,*args):
        nonlocal protected
        value=original(path,*args)
        if protected is None:
            operation=next(op for op in moves.journal.operations() if op.status=="applying")
            protected=moves._engine._copy_undo_temporary(target,operation.id)
            protected.write_bytes(b"foreign copy undo evidence")
        return value
    monkeypatch.setattr(moves._engine,"_sha256",digest)
    with pytest.raises(TransferRecoveryRequired):moves.restore_path(target)
    assert protected.read_bytes()==b"foreign copy undo evidence" and target.exists()
    assert service(rig).recovery_issues


@pytest.mark.parametrize("deletion_began",[False,True])
def test_copy_undo_recovery_rechecks_staged_instance_at_restore_or_discard(rig,monkeypatch,deletion_began):
    moves=service(rig); copied=moves.copy(rig.image,rig.target)
    target=Path(copied.files[0]["to"]); temporary=None
    def crash(payload,operation_id,**kwargs):
        nonlocal temporary
        for member in payload["files"]:
            path=Path(member["target"]); stage=moves._engine._copy_undo_temporary(path,operation_id)
            path.rename(stage)
            if temporary is None:temporary=stage
            elif deletion_began:stage.unlink()
        raise KeyboardInterrupt("crash during copy undo")
    monkeypatch.setattr(moves._engine,"execute_copy_undo",crash)
    with pytest.raises(KeyboardInterrupt):moves.restore_path(target)
    pending=next(op for op in moves.journal.operations() if op.status=="applying")
    payload=moves._payload_for_operation(pending)
    original=moves._engine.recover_copy_undo
    def replace_after_preflight(*args,**kwargs):
        replacement=temporary.with_name("foreign.tmp"); replacement.write_bytes(temporary.read_bytes()); replacement.replace(temporary)
        return original(*args,**kwargs)
    monkeypatch.setattr(moves._engine,"recover_copy_undo",replace_after_preflight)
    with pytest.raises(HistoryError,match="cleanup instance"):
        rig.coordinator.recover(payload["history_move"],payload,moves._engine,pending.id)
    assert temporary.exists() and not target.exists()
