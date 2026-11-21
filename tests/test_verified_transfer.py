from __future__ import annotations

import hashlib
import os
import shutil
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from core import (
    CharacterDatabase,ImageRecord,ImageWorkflowState,LibraryBoundaryDecision,
    LIBRARY_NAMING_IMAGE_HASH,
    LibraryMovePlanningService,LibraryPrivacyPolicy,LibraryProfile,
    LibraryProfileRegistry,LibraryRole,
    MoveHistoryService,VerifiedTransferEngine,
)
from core.verified_transfer import TransferRecoveryRequired


def _family(root: Path, name: str = "sample.png") -> Path:
    root.mkdir(parents=True, exist_ok=True)
    image = root / name
    for path, payload in (
        (image, b"synthetic-image-bytes"),
        (image.with_suffix(".tags.json"), b'{"schema_version":7}'),
        (image.with_suffix(".txt"), b"synthetic caption"),
        (image.with_suffix(".xmp"), b"synthetic metadata"),
    ):
        path.write_bytes(payload)
    return image


def test_rename_rollback_holds_when_source_reappears_before_restore(tmp_path, monkeypatch):
    image = _family(tmp_path / "source")
    destination = tmp_path / "destination"
    destination.mkdir()
    engine = VerifiedTransferEngine()
    plan = engine.preview(image, destination, collision_policy="error")
    assert plan.mode == "rename" and len(plan.members) > 1
    hashes = engine.prepare_hashes(plan)
    original = engine._rename_no_replace

    def concurrent_source(source, target):
        original(source, target)
        if source == plan.members[0].source:
            source.write_bytes(b"synthetic external replacement")

    monkeypatch.setattr(engine, "_rename_no_replace", concurrent_source)
    checks = 0

    def cancel_after_first_member():
        nonlocal checks
        checks += 1
        return checks >= 3

    with pytest.raises(TransferRecoveryRequired, match="rollback needs attention"):
        engine.execute(plan, hashes, "op_synthetic", should_cancel=cancel_after_first_member)
    assert plan.members[0].source.exists() and plan.members[0].target.exists()


def test_copy_rollback_holds_changed_promoted_target(tmp_path, monkeypatch):
    image = _family(tmp_path / "source")
    destination = tmp_path / "destination"
    destination.mkdir()
    engine = VerifiedTransferEngine()
    plan = engine.preview(image, destination, collision_policy="error", preserve_source=True)
    assert plan.mode == "copy"
    hashes = engine.prepare_hashes(plan)
    original = engine._rename_no_replace

    def change_published_target(source, target):
        original(source, target)
        if target == plan.members[0].target:
            target.write_bytes(b"synthetic changed target")

    monkeypatch.setattr(engine, "_rename_no_replace", change_published_target)
    with pytest.raises(TransferRecoveryRequired, match="automatic recovery needs attention"):
        engine.execute(plan, hashes, "op_synthetic")
    assert plan.members[0].source.exists() and plan.members[0].target.exists()


def test_copy_rollback_holds_unremovable_staging_file(tmp_path, monkeypatch):
    image = _family(tmp_path / "source")
    destination = tmp_path / "destination"
    destination.mkdir()
    engine = VerifiedTransferEngine()
    plan = engine.preview(image, destination, collision_policy="error", preserve_source=True)
    hashes = engine.prepare_hashes(plan)
    temporary = engine._temporary_target(plan.members[0].target, "op_synthetic")
    original_copy = engine._copy_verified
    original_unlink = Path.unlink

    def stop_after_first_stage(source, target, expected):
        if target != temporary:
            raise RuntimeError("synthetic staging interruption")
        return original_copy(source, target, expected)

    def refuse_staging_cleanup(path, *args, **kwargs):
        if path == temporary:
            raise PermissionError("synthetic staging file is locked")
        return original_unlink(path, *args, **kwargs)

    monkeypatch.setattr(engine, "_copy_verified", stop_after_first_stage)
    monkeypatch.setattr(Path, "unlink", refuse_staging_cleanup)
    with pytest.raises(TransferRecoveryRequired, match="automatic recovery needs attention"):
        engine.execute(plan, hashes, "op_synthetic")
    assert temporary.exists()


def test_add_copy_rollback_residue_keeps_applying_receipt_for_recovery(tmp_path, monkeypatch):
    image = _family(tmp_path / "source")
    destination = tmp_path / "ingest"
    destination.mkdir()
    service = MoveHistoryService(tmp_path / "history" / "moves.json", recover=False)
    plan = service.preview(image, destination, collision_policy="error", preserve_source=True)
    original = service._engine._rename_no_replace

    def change_published_target(source, target):
        original(source, target)
        if target == plan.members[0].target:
            target.write_bytes(b"synthetic changed target")

    monkeypatch.setattr(service._engine, "_rename_no_replace", change_published_target)
    with pytest.raises(TransferRecoveryRequired) as held:
        service.copy(image, destination, preview=plan, collision_policy="error",
                     group_id="ingest-add-synthetic")
    operation = next(item for item in service.journal.operations()
                     if item.id == held.value.operation_id)
    assert operation.status == "applying" and operation.kind == "file_copy"
    assert image.exists() and plan.members[0].target.exists()


def _pending_add_recovery(service, root, name, *, complete=False, partial=False, move=False):
    image=_family(root/name)
    destination=root/(name+"-target");destination.mkdir()
    plan=service.preview(image,destination,collision_policy="error",preserve_source=not move)
    hashes=service._engine.prepare_hashes(plan)
    operation_id=service.journal.begin("file_move" if move else "file_copy",expected=len(plan.members),metadata={
        "engine_version":2,"timestamp":"2026-09-24T12:00:00",
        "transfer_kind":"move" if move else "copy","group_id":"ingest-add-"+name,
    })
    service.journal.append_change(operation_id,item=str(image),before={"files":[]},
        after=plan.journal_payload(hashes))
    for member in plan.members if complete else plan.members[:1] if partial else ():
        (shutil.move if move else shutil.copy2)(member.source,member.target)
    return operation_id,image,plan


@pytest.mark.parametrize("complete,expected",[(True,"completed"),(False,"rolled_back")])
def test_selected_add_recovery_reconciles_only_checked_family(tmp_path,complete,expected):
    service=MoveHistoryService(tmp_path/"history"/"moves.json",recover=False)
    selected,image,plan=_pending_add_recovery(service,tmp_path,"selected",complete=complete,partial=not complete)
    other,other_image,other_plan=_pending_add_recovery(service,tmp_path,"other",complete=True)
    other_image.write_bytes(b"unrelated held family must not be reconciled")
    unrelated=service.journal.begin("file_move",metadata={"engine_version":2,"group_id":"other-owner"})
    before={item.id:item for item in service.journal.operations()}
    inspection=service.inspect_add_recovery(selected,group_id="ingest-add-selected")
    assert inspection.ready
    assert inspection.source_states==("verified",)*len(plan.members)
    assert service.journal.operations()==list(before.values())
    outcome=service.recover_add(inspection)
    assert outcome.status==expected and outcome.operation_id==selected
    after={item.id:item for item in service.journal.operations()}
    assert after[other]==before[other] and after[unrelated]==before[unrelated]
    assert all(member.target.exists() for member in other_plan.members)
    assert all(member.source.exists() for member in plan.members)
    assert all(member.target.exists()==complete for member in plan.members)
    assert after[selected].status==("complete" if complete else "cancelled")
    assert [item["operation_id"] for item in service._load()]==([selected] if complete else [])


@pytest.mark.parametrize("change",["content","identity","journal"])
def test_selected_add_recovery_refuses_stale_inspection_without_writes(tmp_path,change):
    service=MoveHistoryService(tmp_path/"history"/"moves.json",recover=False)
    operation_id,image,plan=_pending_add_recovery(service,tmp_path,"stale",complete=True)
    inspection=service.inspect_add_recovery(operation_id,group_id="ingest-add-stale")
    if change=="content":image.write_bytes(b"a later deliberate image change")
    elif change=="identity":
        info=image.stat();os.utime(image,ns=(info.st_atime_ns,info.st_mtime_ns+1_000_000_000))
    else:service.journal.append_checkpoint(operation_id,item="another owner updated this receipt")
    journal=service.journal.path.read_bytes()
    originals={member.source:member.source.read_bytes() for member in plan.members}
    copies={member.target:member.target.read_bytes() for member in plan.members}
    outcome=service.recover_add(inspection)
    assert outcome.status=="held" and "changed after inspection" in outcome.reason
    assert service.journal.path.read_bytes()==journal
    assert {path:path.read_bytes() for path in originals}==originals
    assert {path:path.read_bytes() for path in copies}==copies
    assert service._load()==[]


@pytest.mark.parametrize("complete",[True,False])
def test_selected_add_move_recovery_preserves_exact_outcome(tmp_path,complete):
    service=MoveHistoryService(tmp_path/"history"/"moves.json",recover=False)
    operation_id,image,plan=_pending_add_recovery(service,tmp_path,"move",
        complete=complete,partial=not complete,move=True)
    assert plan.mode=="rename"
    inspection=service.inspect_add_recovery(operation_id,group_id="ingest-add-move")
    assert inspection.ready
    outcome=service.recover_add(inspection)
    assert outcome.status==("completed" if complete else "rolled_back")
    assert outcome.mode=="move"
    assert all(member.target.exists()==complete for member in plan.members)
    assert all(member.source.exists()!=complete for member in plan.members)
    reopened=MoveHistoryService(service.history_path)
    assert reopened.startup_add_recovery_results==()
    assert reopened.journal.operations()[0].status==("complete" if complete else "cancelled")


def test_selected_add_check_reports_changed_missing_and_bad_authority_without_writes(tmp_path):
    service=MoveHistoryService(tmp_path/"history"/"moves.json",recover=False)
    operation_id,image,plan=_pending_add_recovery(service,tmp_path,"blocked",partial=True)
    image.write_bytes(b"changed source")
    journal=service.journal.path.read_bytes()
    inspection=service.inspect_add_recovery(operation_id,group_id="ingest-add-blocked")
    assert not inspection.ready and inspection.source_states[0]=="changed"
    assert "changed" in inspection.reason and "missing" in inspection.target_states
    assert service.recover_add(inspection).status=="held"
    with pytest.raises(ValueError,match="does not match"):
        service.inspect_add_recovery(operation_id,group_id="ingest-add-wrong")
    assert service.journal.path.read_bytes()==journal
    assert plan.members[0].target.exists()


def test_selected_add_recovery_cancel_and_publication_failure_stay_recoverable(tmp_path,monkeypatch):
    service=MoveHistoryService(tmp_path/"history"/"moves.json",recover=False)
    operation_id,image,plan=_pending_add_recovery(service,tmp_path,"cancel",complete=True)
    inspection=service.inspect_add_recovery(operation_id,group_id="ingest-add-cancel")
    journal=service.journal.path.read_bytes()
    with pytest.raises(InterruptedError):service.recover_add(inspection,should_cancel=lambda:True)
    assert service.journal.path.read_bytes()==journal
    def fail(_record):raise OSError("synthetic history publication unavailable")
    monkeypatch.setattr(service,"_append_record",fail)
    outcome=service.recover_add(inspection)
    assert outcome.status=="held" and "history could not be saved" in outcome.reason
    assert service.journal.path.read_bytes()==journal
    assert all(member.source.exists() and member.target.exists() for member in plan.members)
    reopened=MoveHistoryService(service.history_path)
    assert reopened.startup_add_recovery_results[0].status=="completed"


def test_selected_add_recovery_keeps_native_admission_and_exact_readback(tmp_path,monkeypatch):
    service=MoveHistoryService(tmp_path/"history"/"moves.json",recover=False)
    operation_id,image,plan=_pending_add_recovery(service,tmp_path,"native",complete=True)
    operation=service.journal.operations()[0]
    payload=service.journal.load_snapshot(operation.changes[-1]["after"])
    payload["history_move"]={"receipt_id":"exact-native-receipt"}
    service.journal.append_change(operation_id,item=str(image),before={},after=payload)
    calls=[]
    def recover(pointer,actual,engine,selected):
        calls.append((pointer,selected))
        raise RuntimeError("native binding changed")
    service.history_coordinator=SimpleNamespace(recover=recover)
    inspection=service.inspect_add_recovery(operation_id,group_id="ingest-add-native")
    journal=service.journal.path.read_bytes()
    outcome=service.recover_add(inspection)
    assert outcome.status=="held" and "native binding changed" in outcome.reason
    assert calls==[(payload["history_move"],operation_id)]
    assert service.journal.path.read_bytes()==journal and service._load()==[]


def test_selected_add_inspection_preserves_changed_staging_and_detects_journal_drift(tmp_path,monkeypatch):
    service=MoveHistoryService(tmp_path/"history"/"moves.json",recover=False)
    operation_id,image,plan=_pending_add_recovery(service,tmp_path,"staging",complete=True)
    temporary=service._engine._temporary_target(plan.members[0].target,operation_id)
    temporary.write_bytes(b"staging changed after interruption")
    journal=service.journal.path.read_bytes()
    inspection=service.inspect_add_recovery(operation_id,group_id="ingest-add-staging")
    assert not inspection.ready and "staging needs attention" in inspection.reason
    assert service.recover_add(inspection).status=="held"
    assert temporary.read_bytes()==b"staging changed after interruption"
    assert service.journal.path.read_bytes()==journal
    original=service._engine._sha256
    changed=[]
    def drift(path,should_cancel=None):
        if not changed:
            service.journal.append_checkpoint(operation_id,item="concurrent journal drift")
            changed.append(True)
        return original(path,should_cancel)
    monkeypatch.setattr(service._engine,"_sha256",drift)
    with pytest.raises(ValueError,match="changed during inspection"):
        service.inspect_add_recovery(operation_id,group_id="ingest-add-staging")
    assert temporary.exists()


def test_selected_add_completion_requires_exact_saved_history_readback(tmp_path,monkeypatch):
    service=MoveHistoryService(tmp_path/"history"/"moves.json",recover=False)
    operation_id,image,plan=_pending_add_recovery(service,tmp_path,"readback",complete=True)
    inspection=service.inspect_add_recovery(operation_id,group_id="ingest-add-readback")
    original=service._append_record
    def hide_readback(record):
        original(record)
        monkeypatch.setattr(service,"_load",lambda:[])
    monkeypatch.setattr(service,"_append_record",hide_readback)
    outcome=service.recover_add(inspection)
    assert outcome.status=="held" and "could not be verified" in outcome.reason
    assert service.journal.operations()[0].status=="complete"
    assert all(member.source.exists() and member.target.exists() for member in plan.members)


def test_selected_add_inspection_refuses_retarget_between_receipt_and_operation_read(tmp_path,monkeypatch):
    import core.edit_service as module
    service=MoveHistoryService(tmp_path/"history"/"moves.json",recover=False)
    operation_id,image,plan=_pending_add_recovery(service,tmp_path,"retarget",complete=True)
    operation=service.journal.operations()[0]
    payload=service.journal.load_snapshot(operation.changes[-1]["after"])
    payload["files"][0]["target"]=str(tmp_path/"unexpected.png")
    original=module.read_interrupted_add_receipt
    def retarget(journal,scope):
        receipt=original(journal,scope)
        service.journal.append_change(operation_id,item=str(image),before={},after=payload)
        return receipt
    monkeypatch.setattr(module,"read_interrupted_add_receipt",retarget)
    with pytest.raises(ValueError,match="family changed during inspection"):
        service.inspect_add_recovery(operation_id,group_id="ingest-add-retarget")
    assert all(member.source.exists() and member.target.exists() for member in plan.members)
    assert not (tmp_path/"unexpected.png").exists()


def test_video_copy_keeps_exact_temporal_family_and_original(tmp_path):
    source = tmp_path / "incoming"
    source.mkdir()
    video = source / "clip.mp4"
    video.write_bytes(b"synthetic transfer bytes, not decoder evidence")
    companion = video.with_name(video.name + ".video.json")
    companion.write_bytes(b'{"schema_id":"collectigen.video-asset.v1","unknown":1}')
    video.with_suffix(".tags.json").write_bytes(b"unrelated image record")
    destination = tmp_path / "ingest"
    destination.mkdir()
    service = MoveHistoryService(tmp_path / "user" / "move_history.json")
    plan = service.preview(video, destination, collision_policy="error", preserve_source=True)
    assert plan.ready
    assert tuple(item.source for item in plan.members) == (video, companion)
    record = service.copy(video, destination, preview=plan, collision_policy="error")
    assert len(record.files) == 2
    assert all(Path(item["from"]).read_bytes() == Path(item["to"]).read_bytes() for item in record.files)
    assert not (destination / "clip.tags.json").exists()
    service.undo_last()
    assert video.exists() and companion.exists()
    assert not (destination / "clip.mp4").exists()


def test_video_transfer_rejects_incomplete_changed_and_colliding_family(tmp_path):
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"synthetic")
    destination = tmp_path / "ingest"
    destination.mkdir()
    engine = VerifiedTransferEngine()
    assert not engine.preview(video, destination, preserve_source=True).ready
    companion = video.with_name(video.name + ".video.json")
    companion.write_bytes(b"{}")
    assert not engine.preview(video, destination, naming_policy="image_hash", collision_policy="error").ready
    plan = engine.preview(video, destination, preserve_source=True, collision_policy="error")
    companion.unlink()
    with pytest.raises(OSError, match="complete video family"):
        engine.prepare_hashes(plan)
    companion.write_bytes(b"{}")
    (destination / companion.name).write_bytes(b"existing temporal facts")
    assert not engine.preview(video, destination, preserve_source=True, collision_policy="error").ready
    assert (destination / companion.name).read_bytes() == b"existing temporal facts"


def test_video_transfer_rechecks_redirected_family_before_hashing(tmp_path, monkeypatch):
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"synthetic")
    companion = video.with_name(video.name + ".video.json")
    companion.write_bytes(b"{}")
    engine = VerifiedTransferEngine()
    plan = engine.preview(video, tmp_path / "ingest", preserve_source=True)
    assert plan.ready
    monkeypatch.setattr(VerifiedTransferEngine, "_redirected", staticmethod(lambda path: path == companion))
    monkeypatch.setattr(engine, "_sha256", lambda *args: pytest.fail("redirected content was read"))
    with pytest.raises(OSError, match="complete video family"):
        engine.prepare_hashes(plan)


def test_transfer_pinned_output_hash_rejects_same_stat_content_change(tmp_path):
    from dataclasses import replace
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"verified")
    video.with_name(video.name + ".video.json").write_bytes(b"{}")
    engine = VerifiedTransferEngine()
    plan = engine.preview(video, tmp_path / "ingest", preserve_source=True)
    plan = replace(plan, expected_hashes=((str(video), hashlib.sha256(b"verified").hexdigest()),))
    before = video.stat()
    video.write_bytes(b"tampered")
    os.utime(video, ns=(before.st_atime_ns, before.st_mtime_ns))
    with pytest.raises(RuntimeError, match="verified output identity"):
        engine.prepare_hashes(plan)
    assert not plan.members[0].target.exists()


def test_verified_same_volume_move_rejects_collisions_and_stale_previews(tmp_path):
    source = tmp_path / "incoming"
    destination = tmp_path / "library"
    destination.mkdir()
    image = _family(source)
    service = MoveHistoryService(tmp_path / "user" / "move_history.json")

    collision = destination / image.name
    collision.write_bytes(b"different")
    blocked = service.preview(image, destination, collision_policy="error")
    assert not blocked.ready
    assert "Destination collision" in " ".join(blocked.errors)
    collision.unlink()

    stale = service.preview(image, destination, collision_policy="error")
    image.with_suffix(".txt").write_text("changed after preview", encoding="utf-8")
    with pytest.raises(RuntimeError, match="changed after the transfer preview"):
        service.move(image, destination, preview=stale, collision_policy="error")
    assert image.exists() and not (destination / image.name).exists()

    current = service.preview(image, destination, collision_policy="error")
    assert current.ready and current.mode == "rename" and current.required_bytes == 0
    record = service.move(image, destination, preview=current, collision_policy="error")
    assert len(record.files) == 4
    assert all("sha256" in item for item in record.files)
    assert all(not Path(item["from"]).exists() for item in record.files)
    assert all(Path(item["to"]).exists() for item in record.files)


def test_verified_copy_remove_and_undo_use_read_back_hashes(tmp_path):
    image = _family(tmp_path / "incoming")
    destination = tmp_path / "shared"
    destination.mkdir()
    service = MoveHistoryService(tmp_path / "user" / "move_history.json")
    preview = service.preview(
        image, destination, collision_policy="error", force_copy=True,
    )
    assert preview.ready and preview.mode == "copy_remove"
    assert preview.required_bytes == preview.total_bytes > 0

    record = service.move(image, destination, preview=preview, force_copy=True)
    assert all(not Path(item["from"]).exists() for item in record.files)
    assert all(Path(item["to"]).exists() for item in record.files)

    restored = service.undo_last()
    assert restored.undone
    assert all(Path(item["from"]).exists() for item in record.files)
    assert all(not Path(item["to"]).exists() for item in record.files)


def test_source_preserving_copy_and_contextual_undo_keep_original_family(tmp_path):
    image = _family(tmp_path / "incoming")
    destination = tmp_path / "ingest"
    destination.mkdir()
    service = MoveHistoryService(tmp_path / "user" / "move_history.json")
    preview = service.preview(
        image,
        destination,
        collision_policy="error",
        preserve_source=True,
    )
    assert preview.ready and preview.mode == "copy"
    assert preview.required_bytes == preview.total_bytes > 0

    record = service.copy(
        image,
        destination,
        preview=preview,
        collision_policy="error",
        reason="Add Images: Copy to Ingest",
    )
    assert record.operation_kind == "copy"
    assert all(Path(item["from"]).exists() for item in record.files)
    assert all(Path(item["to"]).exists() for item in record.files)

    restored = service.restore_path(destination / image.name)
    assert restored.undone and restored.operation_kind == "copy"
    assert all(Path(item["from"]).exists() for item in record.files)
    assert all(not Path(item["to"]).exists() for item in record.files)


@pytest.mark.parametrize("changed_side", ["source", "target"])
def test_copy_undo_refuses_changed_family_member(tmp_path, changed_side):
    image = _family(tmp_path / "incoming")
    destination = tmp_path / "ingest"
    destination.mkdir()
    service = MoveHistoryService(tmp_path / "user" / "move_history.json")
    preview = service.preview(
        image, destination, collision_policy="error", preserve_source=True,
    )
    record = service.copy(
        image, destination, preview=preview, collision_policy="error",
    )
    changed = Path(record.files[0]["from" if changed_side == "source" else "to"])
    changed.write_bytes(b"externally changed")

    with pytest.raises(RuntimeError, match="missing or changed"):
        service.restore_path(destination / image.name)
    assert Path(record.files[0]["from"]).exists()
    assert Path(record.files[0]["to"]).exists()


@pytest.mark.parametrize("action", ["copy", "move"])
def test_transfer_undo_refuses_new_related_files_instead_of_leaving_orphans(
    tmp_path, action,
):
    source = tmp_path / "incoming"
    source.mkdir()
    image = source / f"{action}.png"
    image.write_bytes(b"synthetic image without an initial sidecar")
    destination = tmp_path / "ingest"
    destination.mkdir()
    service = MoveHistoryService(tmp_path / "user" / "move_history.json")
    preview = service.preview(
        image,
        destination,
        collision_policy="error",
        preserve_source=action == "copy",
    )
    if action == "copy":
        service.copy(
            image, destination, preview=preview, collision_policy="error",
        )
    else:
        service.move(
            image, destination, preview=preview, collision_policy="error",
        )
    target = destination / image.name
    added_sidecar = target.with_suffix(".tags.json")
    added_sidecar.write_text('{"schema_version":7}\n', encoding="utf-8")

    with pytest.raises(RuntimeError, match="created after the transfer"):
        service.restore_path(target)
    assert target.exists()
    assert added_sidecar.exists()
    assert image.exists() is (action == "copy")


def test_verified_copy_cancellation_and_copy_failure_preserve_source_family(tmp_path,monkeypatch):
    destination = tmp_path / "shared"
    destination.mkdir()
    first = _family(tmp_path / "incoming-one", "first.png")
    service = MoveHistoryService(tmp_path / "user" / "move_history.json")
    preview = service.preview(first, destination, collision_policy="error", force_copy=True)
    calls = {"count": 0}

    def cancel_after_copy_starts():
        calls["count"] += 1
        return calls["count"] >= 3

    with pytest.raises(InterruptedError, match="cancelled safely"):
        service.move(
            first,destination,preview=preview,force_copy=True,
            should_cancel=cancel_after_copy_starts,
        )
    assert all(path.exists() for path in service._engine.related_files(first))
    assert not any(destination.iterdir())

    second = _family(tmp_path / "incoming-two", "second.png")
    failed_preview = service.preview(
        second,destination,collision_policy="error",force_copy=True,
    )
    original_copy = service._engine._copy_verified
    copied = {"count": 0}

    def fail_during_copy(source,target,expected):
        copied["count"] += 1
        if copied["count"] == 2:
            raise OSError("simulated destination disconnect")
        return original_copy(source,target,expected)

    monkeypatch.setattr(service._engine,"_copy_verified",fail_during_copy)
    with pytest.raises(OSError, match="disconnect"):
        service.move(second,destination,preview=failed_preview,force_copy=True)
    assert all(path.exists() for path in service._engine.related_files(second))
    assert not any(destination.iterdir())


def test_concurrent_destination_creation_is_never_overwritten(tmp_path,monkeypatch):
    image=_family(tmp_path/"incoming")
    destination=tmp_path/"shared"; destination.mkdir()
    service=MoveHistoryService(tmp_path/"user"/"move_history.json")
    preview=service.preview(
        image,destination,collision_policy="error",force_copy=True,
    )
    original_rename=service._engine._rename_no_replace
    injected={"done":False}

    def create_collision_before_promotion(source,target):
        if not injected["done"]:
            injected["done"]=True
            target.write_bytes(b"concurrent external file")
        return original_rename(source,target)

    monkeypatch.setattr(
        service._engine,"_rename_no_replace",create_collision_before_promotion,
    )
    with pytest.raises(FileExistsError,match="now occupied"):
        service.move(image,destination,preview=preview,force_copy=True)
    assert image.exists()
    assert (destination/image.name).read_bytes()==b"concurrent external file"


def test_transfer_preview_fails_closed_for_low_space_and_unconfirmed_privacy_boundary(tmp_path,monkeypatch):
    image = _family(tmp_path / "incoming")
    destination = tmp_path / "shared"
    destination.mkdir()
    service = MoveHistoryService(tmp_path / "user" / "move_history.json")
    monkeypatch.setattr(
        "core.verified_transfer.shutil.disk_usage",
        lambda _path: SimpleNamespace(free=1),
    )
    low_space = service.preview(
        image,destination,collision_policy="error",force_copy=True,
    )
    assert not low_space.ready
    assert "insufficient free space" in " ".join(low_space.errors)

    monkeypatch.undo()
    preview = service.preview(
        image,destination,collision_policy="error",force_copy=True,
    )
    boundary = LibraryBoundaryDecision(True,True,"Synthetic Local Only boundary")
    with pytest.raises(PermissionError, match="Local Only"):
        service.move(
            image,destination,preview=preview,force_copy=True,
            boundary_decision=boundary,
        )
    assert image.exists() and not (destination / image.name).exists()


@pytest.mark.parametrize("media_kind",["image","video"])
def test_restart_finishes_verified_copy_only_after_source_removal_began(tmp_path,media_kind):
    image = _family(tmp_path / "incoming")
    if media_kind=="video":
        image=image.with_suffix(".mp4"); image.write_bytes(b"synthetic video")
        image.with_name(image.name+".video.json").write_bytes(b"synthetic temporal record")
    before={path:path.read_bytes() for path in image.parent.iterdir()}
    destination = tmp_path / "shared"
    destination.mkdir()
    history = tmp_path / "user" / "move_history.json"
    service = MoveHistoryService(history)
    plan = service.preview(image,destination,collision_policy="error",force_copy=True)
    hashes = service._engine.prepare_hashes(plan)
    timestamp = datetime.now().isoformat(timespec="seconds")
    operation_id = service.journal.begin(
        "file_move",expected=len(plan.members),reason="synthetic interrupted move",
        metadata={
            "engine_version":2,"timestamp":timestamp,"mode":"copy_remove",
            "image":str(image),"destination":str(destination),
        },
    )
    payload = plan.journal_payload(hashes)
    service.journal.append_change(
        operation_id,item=str(image),before={"files":[]},after=payload,
        metadata={"stage":"verified_transfer_plan"},
    )
    for member in plan.members:
        member.target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(member.source,member.target)
    plan.members[0].source.unlink()

    recovered = MoveHistoryService(history)
    assert not recovered.recovery_issues
    assert all(not member.source.exists() for member in plan.members)
    assert all(member.target.exists() for member in plan.members)
    record = recovered.last_available()
    assert record is not None and record.operation_id == operation_id

    recovered.undo_last()
    assert all(member.source.exists() for member in plan.members)
    assert all(not member.target.exists() for member in plan.members)
    assert {path:path.read_bytes() for path in image.parent.iterdir()}==before


@pytest.mark.parametrize("media_kind",["image","video"])
def test_restart_rolls_back_duplicate_destinations_when_every_source_remains(tmp_path,media_kind):
    image = _family(tmp_path / "incoming")
    if media_kind=="video":
        image=image.with_suffix(".mp4"); image.write_bytes(b"synthetic video")
        image.with_name(image.name+".video.json").write_bytes(b"synthetic temporal record")
    before={path:path.read_bytes() for path in image.parent.iterdir()}
    destination = tmp_path / "shared"
    destination.mkdir()
    history = tmp_path / "user" / "move_history.json"
    service = MoveHistoryService(history)
    plan = service.preview(image,destination,collision_policy="error",force_copy=True)
    hashes = service._engine.prepare_hashes(plan)
    operation_id = service.journal.begin(
        "file_move",expected=len(plan.members),reason="synthetic copy before commit",
        metadata={"engine_version":2,"timestamp":"2026-08-01T12:00:00"},
    )
    service.journal.append_change(
        operation_id,item=str(image),before={"files":[]},
        after=plan.journal_payload(hashes),
    )
    for member in plan.members:
        shutil.copy2(member.source,member.target)

    recovered = MoveHistoryService(history)
    assert not recovered.recovery_issues
    assert all(member.source.exists() for member in plan.members)
    assert all(not member.target.exists() for member in plan.members)
    assert recovered.last_available() is None
    assert {path:path.read_bytes() for path in image.parent.iterdir()}==before


def test_restart_recovers_complete_source_preserving_copy(tmp_path):
    image = _family(tmp_path / "incoming")
    destination = tmp_path / "ingest"
    destination.mkdir()
    history = tmp_path / "user" / "move_history.json"
    service = MoveHistoryService(history)
    plan = service.preview(
        image, destination, collision_policy="error", preserve_source=True,
    )
    hashes = service._engine.prepare_hashes(plan)
    operation_id = service.journal.begin(
        "file_copy",
        expected=len(plan.members),
        reason="synthetic interrupted Add Images copy",
        metadata={
            "engine_version":2,
            "timestamp":"2026-08-01T12:00:00",
            "transfer_kind":"copy",
            "group_id":"ingest-add-restarted-complete",
        },
    )
    service.journal.append_change(
        operation_id,
        item=str(image),
        before={"files":[]},
        after=plan.journal_payload(hashes),
    )
    for member in plan.members:
        shutil.copy2(member.source, member.target)

    recovered = MoveHistoryService(history)
    assert not recovered.recovery_issues
    assert all(member.source.exists() for member in plan.members)
    assert all(member.target.exists() for member in plan.members)
    record = recovered.last_available()
    assert record is not None
    assert record.operation_id == operation_id
    assert record.operation_kind == "copy"
    assert len(recovered.startup_add_recovery_results) == 1
    outcome = recovered.startup_add_recovery_results[0]
    assert (outcome.operation_id, outcome.group_id, outcome.mode, outcome.status) == (
        operation_id, "ingest-add-restarted-complete", "copy", "completed",
    )
    assert outcome.receipt is not None
    assert {source for source, _target, _digest in outcome.receipt.files} == {
        member.source for member in plan.members
    }

    recovered.restore_path(destination / image.name)
    assert all(member.source.exists() for member in plan.members)
    assert all(not member.target.exists() for member in plan.members)


def test_restart_rolls_back_partial_source_preserving_copy(tmp_path):
    image = _family(tmp_path / "incoming")
    destination = tmp_path / "ingest"
    destination.mkdir()
    history = tmp_path / "user" / "move_history.json"
    service = MoveHistoryService(history)
    plan = service.preview(
        image, destination, collision_policy="error", preserve_source=True,
    )
    hashes = service._engine.prepare_hashes(plan)
    operation_id = service.journal.begin(
        "file_copy",
        expected=len(plan.members),
        reason="synthetic partial Add Images copy",
        metadata={
            "engine_version":2,
            "timestamp":"2026-08-01T12:00:00",
            "transfer_kind":"copy",
            "group_id":"ingest-add-restarted-rollback",
        },
    )
    service.journal.append_change(
        operation_id,
        item=str(image),
        before={"files":[]},
        after=plan.journal_payload(hashes),
    )
    shutil.copy2(plan.members[0].source, plan.members[0].target)

    recovered = MoveHistoryService(history)
    assert not recovered.recovery_issues
    assert all(member.source.exists() for member in plan.members)
    assert all(not member.target.exists() for member in plan.members)
    assert recovered.last_available() is None
    assert len(recovered.startup_add_recovery_results) == 1
    outcome = recovered.startup_add_recovery_results[0]
    assert (outcome.operation_id, outcome.status) == (operation_id, "rolled_back")
    assert outcome.receipt is not None


def test_restart_reports_changed_add_family_as_held_without_replaying(tmp_path):
    image = _family(tmp_path / "incoming")
    destination = tmp_path / "ingest"
    destination.mkdir()
    history = tmp_path / "user" / "move_history.json"
    service = MoveHistoryService(history)
    plan = service.preview(image, destination, collision_policy="error", preserve_source=True)
    hashes = service._engine.prepare_hashes(plan)
    operation_id = service.journal.begin(
        "file_copy", expected=len(plan.members),
        metadata={"engine_version":2, "timestamp":"2026-08-01T12:00:00",
                  "transfer_kind":"copy", "group_id":"ingest-add-restarted-held"},
    )
    service.journal.append_change(
        operation_id, item=str(image), before={"files":[]},
        after=plan.journal_payload(hashes),
    )
    image.write_bytes(b"changed after the recorded transfer plan")

    recovered = MoveHistoryService(history)
    assert recovered.recovery_issues
    assert recovered.journal.operations()[0].status == "applying"
    assert len(recovered.startup_add_recovery_results) == 1
    outcome = recovered.startup_add_recovery_results[0]
    assert (outcome.operation_id, outcome.status) == (operation_id, "held")
    assert outcome.receipt is not None
    assert "changed externally" in outcome.reason
    assert not any(member.target.exists() for member in plan.members)


def test_restart_does_not_infer_add_rollback_without_verified_receipt(tmp_path):
    history=tmp_path/"user"/"move_history.json"
    service=MoveHistoryService(history,recover=False)
    operation_id=service.journal.begin("file_copy",metadata={
        "engine_version":2,"group_id":"ingest-add-missing-receipt",
    })
    recovered=MoveHistoryService(history)
    assert recovered.journal.operations()[0].status=="applying"
    assert len(recovered.startup_add_recovery_results)==1
    result=recovered.startup_add_recovery_results[0]
    assert (result.operation_id,result.status,result.receipt)==(operation_id,"held",None)
    assert "exact recorded family" in result.reason


def test_restart_completes_copy_undo_after_verified_deletion_begins(tmp_path):
    image = _family(tmp_path / "incoming")
    destination = tmp_path / "ingest"
    destination.mkdir()
    history = tmp_path / "user" / "move_history.json"
    service = MoveHistoryService(history)
    preview = service.preview(
        image, destination, collision_policy="error", preserve_source=True,
    )
    record = service.copy(
        image, destination, preview=preview, collision_policy="error",
        reason="Add Images: Copy to Ingest",
    )
    files = [
        {
            "source": entry["from"],
            "target": entry["to"],
            "sha256": entry["sha256"],
        }
        for entry in record.files
    ]
    undo_id = service.journal.begin(
        "file_copy_undo",
        expected=len(files),
        reason="Undo: Add Images copy",
        metadata={
            "engine_version":2,
            "timestamp":"2026-08-01T12:01:00",
            "restores_operation_id":record.operation_id,
        },
    )
    payload = {"mode":"copy_undo", "files":files}
    service.journal.append_change(
        undo_id,
        item=files[0]["target"],
        before={"files":[value["target"] for value in files]},
        after=payload,
    )
    staged = []
    for value in files:
        target = Path(value["target"])
        temporary = service._engine._copy_undo_temporary(target, undo_id)
        service._engine._rename_no_replace(target, temporary)
        staged.append(temporary)
    staged[0].unlink()

    recovered = MoveHistoryService(history)
    assert not recovered.recovery_issues
    assert all(Path(value["source"]).exists() for value in files)
    assert all(not Path(value["target"]).exists() for value in files)
    assert all(not temporary.exists() for temporary in staged)
    assert recovered.last_available() is None


def test_changed_moved_file_blocks_undo_without_overwriting_original_location(tmp_path):
    image = _family(tmp_path / "incoming")
    destination = tmp_path / "library"
    destination.mkdir()
    service = MoveHistoryService(tmp_path / "user" / "move_history.json")
    preview = service.preview(image,destination,collision_policy="error")
    record = service.move(image,destination,preview=preview)
    Path(record.files[0]["to"]).write_bytes(b"externally changed")

    with pytest.raises(RuntimeError,match="changed after the transfer"):
        service.undo_last()
    assert not Path(record.files[0]["from"]).exists()
    assert Path(record.files[0]["to"]).read_bytes()==b"externally changed"


def test_library_move_plan_binds_named_destination_transfer_and_privacy_preview(tmp_path,monkeypatch):
    image=_family(tmp_path/"incoming")
    record=ImageRecord(image); record.modified=True; record.save_sidecar(force=True)
    destination=tmp_path/"team-library"
    destination.mkdir()
    profile=LibraryProfile.create("Team NAS",destination,LibraryRole.NETWORK_SHARED)
    registry=LibraryProfileRegistry((profile,))
    moves=MoveHistoryService(tmp_path/"user"/"move_history.json")
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    planner=LibraryMovePlanningService(
        destination,characters,destination_profile=profile,
        library_registry=registry,transfers=moves,
        reconciliation=SimpleNamespace(preview=lambda *_args,**_kwargs:None),
    )
    monkeypatch.setattr(
        planner.states,"assess",lambda _path:ImageWorkflowState(
            "reviewed","green","Image Knowledge complete","Ready",90,True,
        ),
    )
    route=destination/"general"
    monkeypatch.setattr(
        planner.router,"suggest",lambda _record:SimpleNamespace(
            destination=route,confidence=.99,reasons=("Rating: general",),missing=(),
        ),
    )

    plan=planner.preview([image],include_metadata=False)
    assert plan.destination_profile==profile
    assert plan.boundary_decision is not None
    assert plan.boundary_decision.requires_explicit_confirmation
    assert plan.items[0].transfer is not None and plan.items[0].transfer.ready
    assert plan.items[0].transfer.destination==route
    assert plan.items[0].source_profile is None


@pytest.mark.parametrize(("source_role","destination_role","expected_mode"),(
    (LibraryRole.LOCAL_ONLY,LibraryRole.LOCAL_ONLY,"rename"),
    (LibraryRole.LOCAL_ONLY,LibraryRole.NETWORK_SHARED,"copy_remove"),
    (LibraryRole.NETWORK_SHARED,LibraryRole.LOCAL_ONLY,"copy_remove"),
    (LibraryRole.LOCAL_ONLY,LibraryRole.CLOUD_SYNCED,"copy_remove"),
    (LibraryRole.CLOUD_SYNCED,LibraryRole.LOCAL_ONLY,"copy_remove"),
    (LibraryRole.LOCAL_ONLY,LibraryRole.REMOVABLE_ARCHIVE,"copy_remove"),
    (LibraryRole.REMOVABLE_ARCHIVE,LibraryRole.LOCAL_ONLY,"copy_remove"),
    (LibraryRole.NETWORK_SHARED,LibraryRole.CLOUD_SYNCED,"copy_remove"),
))
def test_cross_role_move_matrix_uses_role_safe_transfer_and_undo(
    tmp_path,monkeypatch,source_role,destination_role,expected_mode,
):
    source_root=tmp_path/"source"; destination_root=tmp_path/"destination"
    source_root.mkdir(); destination_root.mkdir()
    image=_family(source_root)
    source_profile=LibraryProfile.create("Source",source_root,source_role)
    destination_profile=LibraryProfile.create(
        "Destination",destination_root,destination_role,
    )
    registry=LibraryProfileRegistry((source_profile,destination_profile))
    moves=MoveHistoryService(tmp_path/"user"/"move_history.json")
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    planner=LibraryMovePlanningService(
        destination_root,characters,destination_profile=destination_profile,
        library_registry=registry,transfers=moves,
    )
    monkeypatch.setattr(
        planner.states,"assess",lambda _path:ImageWorkflowState(
            "reviewed","green","Image Knowledge complete","Ready",95,True,
        ),
    )
    route=destination_root/"general"
    monkeypatch.setattr(
        planner.router,"suggest",lambda _record:SimpleNamespace(
            destination=route,confidence=.99,reasons=("Rating: general",),missing=(),
        ),
    )

    plan=planner.preview((image,),include_projection_preview=False)
    item=plan.items[0]
    transfer=item.transfer

    assert transfer is not None and transfer.ready
    assert item.source_profile==source_profile
    assert transfer.mode==expected_mode
    assert (
        transfer.mode=="copy_remove"
    ) is LibraryPrivacyPolicy.requires_verified_copy(
        source_profile,destination_profile,
    )

    record=moves.move(
        image,item.destination,preview=transfer,collision_policy="error",
        boundary_decision=plan.boundary_decision,boundary_confirmed=True,
        source_profile_ids=(source_profile.stable_id,),
        destination_profile_id=destination_profile.stable_id,
    )
    assert all(not Path(value["from"]).exists() for value in record.files)
    assert all(Path(value["to"]).exists() for value in record.files)

    restored=moves.undo_last()
    assert restored.undone
    assert all(Path(value["from"]).exists() for value in record.files)
    assert all(not Path(value["to"]).exists() for value in record.files)


def test_hash_named_move_uses_full_digest_for_complete_family_provenance_and_undo(tmp_path):
    image=_family(tmp_path/"incoming","Original Name.PNG")
    destination=tmp_path/"library"
    destination.mkdir()
    digest=hashlib.sha256(image.read_bytes()).hexdigest()
    service=MoveHistoryService(tmp_path/"user"/"move_history.json")

    preview=service.preview(
        image,destination,collision_policy="error",force_copy=True,
        naming_policy=LIBRARY_NAMING_IMAGE_HASH,
    )
    assert preview.ready and preview.image_sha256==digest
    assert [member.target.name for member in preview.members]==[
        f"{digest}.PNG",f"{digest}.txt",f"{digest}.tags.json",f"{digest}.xmp",
    ]

    record=service.move(
        image,destination,preview=preview,collision_policy="error",force_copy=True,
        naming_policy=LIBRARY_NAMING_IMAGE_HASH,
    )
    operation=next(item for item in service.journal.operations() if item.id==record.operation_id)
    assert operation.metadata["naming_policy"]==LIBRARY_NAMING_IMAGE_HASH
    assert operation.metadata["image_sha256"]==digest
    assert operation.metadata["original_image_name"]=="Original Name.PNG"
    assert operation.metadata["original_image_path"]==str(image)
    assert operation.metadata["destination_image_name"]==f"{digest}.PNG"
    assert all(not Path(item["from"]).exists() for item in record.files)
    assert all(Path(item["to"]).exists() for item in record.files)

    restored=service.undo_last()
    assert restored.undone
    assert all(Path(item["from"]).exists() for item in record.files)
    assert all(not Path(item["to"]).exists() for item in record.files)


def test_hash_named_planner_renames_stale_family_inside_current_folder(
    tmp_path,monkeypatch,
):
    root=tmp_path/"library"
    image=_family(root,"old-name.png")
    digest=hashlib.sha256(image.read_bytes()).hexdigest()
    moves=MoveHistoryService(tmp_path/"user"/"move_history.json")
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    planner=LibraryMovePlanningService(
        root,characters,transfers=moves,
        naming_policy=LIBRARY_NAMING_IMAGE_HASH,
    )
    monkeypatch.setattr(
        planner.states,"assess",lambda _path:ImageWorkflowState(
            "reviewed","green","Image Knowledge complete","Ready",95,True,
        ),
    )
    monkeypatch.setattr(
        planner.router,"suggest",lambda _record:SimpleNamespace(
            destination=root,confidence=.99,reasons=(),missing=(),
        ),
    )

    plan=planner.preview([image],include_projection_preview=False)

    assert len(plan.ready)==1
    transfer=plan.ready[0].transfer
    assert transfer is not None and transfer.ready
    assert transfer.mode=="rename"
    assert transfer.members[0].target==root/f"{digest}.png"
    moves.move(
        image,root,preview=transfer,collision_policy="error",
        naming_policy=LIBRARY_NAMING_IMAGE_HASH,
    )
    renamed=root/f"{digest}.png"
    assert renamed.is_file() and not image.exists()

    current=planner.preview([renamed],include_projection_preview=False)
    assert len(current.ready)==1
    assert current.ready[0].transfer is None


def test_hash_named_preview_classifies_exact_duplicate_without_second_authority(tmp_path):
    image=_family(tmp_path/"incoming")
    destination=tmp_path/"library"
    destination.mkdir()
    digest=hashlib.sha256(image.read_bytes()).hexdigest()
    for source in VerifiedTransferEngine.related_files(image):
        suffix=source.name[len(image.stem):]
        shutil.copy2(source,destination/f"{digest}{suffix}")

    service=MoveHistoryService(tmp_path/"user"/"move_history.json")
    preview=service.preview(
        image,destination,collision_policy="error",
        naming_policy=LIBRARY_NAMING_IMAGE_HASH,
    )
    assert not preview.ready and not preview.errors
    assert preview.duplicate_target==destination/f"{digest}{image.suffix}"
    with pytest.raises(ValueError,match="not ready"):
        service.move(image,destination,preview=preview,collision_policy="error")
    assert image.exists()


@pytest.mark.parametrize("conflict",["image_bytes","sidecar_family"])
def test_hash_named_preview_stops_content_and_sidecar_conflicts(tmp_path,conflict):
    image=_family(tmp_path/"incoming")
    destination=tmp_path/"library"
    destination.mkdir()
    digest=hashlib.sha256(image.read_bytes()).hexdigest()
    target=destination/f"{digest}{image.suffix}"
    if conflict=="image_bytes":
        target.write_bytes(b"different-image-bytes")
        expected="Image-hash name collision"
    else:
        shutil.copy2(image,target)
        (destination/f"{digest}.tags.json").write_bytes(b'{"different":true}')
        expected="Conflicting sidecar family"

    service=MoveHistoryService(tmp_path/"user"/"move_history.json")
    preview=service.preview(
        image,destination,collision_policy="error",
        naming_policy=LIBRARY_NAMING_IMAGE_HASH,
    )
    assert not preview.ready and expected in " ".join(preview.errors)
    assert image.exists() and target.exists()


def test_hash_named_execution_rejects_same_signature_byte_change(tmp_path):
    image=_family(tmp_path/"incoming")
    destination=tmp_path/"library"
    destination.mkdir()
    service=MoveHistoryService(tmp_path/"user"/"move_history.json")
    preview=service.preview(
        image,destination,collision_policy="error",
        naming_policy=LIBRARY_NAMING_IMAGE_HASH,
    )
    original_stat=image.stat()
    image.write_bytes(b"changed-image-bytes!!")
    assert image.stat().st_size==original_stat.st_size
    os.utime(image,ns=(original_stat.st_atime_ns,original_stat.st_mtime_ns))

    with pytest.raises(RuntimeError,match="no longer match the previewed hash name"):
        service.move(image,destination,preview=preview,collision_policy="error")
    assert image.exists() and not any(destination.iterdir())


def test_hash_named_planner_classifies_selected_duplicate_and_sidecar_conflict(tmp_path,monkeypatch):
    first=_family(tmp_path/"incoming-a")
    duplicate=_family(tmp_path/"incoming-b")
    conflict=_family(tmp_path/"incoming-c")
    conflict.with_suffix(".txt").write_text("different sidecar",encoding="utf-8")
    destination=tmp_path/"library"
    destination.mkdir()
    moves=MoveHistoryService(tmp_path/"user"/"move_history.json")
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    planner=LibraryMovePlanningService(
        destination,characters,transfers=moves,
        naming_policy=LIBRARY_NAMING_IMAGE_HASH,
    )
    monkeypatch.setattr(
        planner.states,"assess",lambda _path:ImageWorkflowState(
            "reviewed","green","Image Knowledge complete","Ready",95,True,
        ),
    )
    route=destination/"general"
    monkeypatch.setattr(
        planner.router,"suggest",lambda _record:SimpleNamespace(
            destination=route,confidence=.99,reasons=("Rating: general",),missing=(),
        ),
    )

    plan=planner.preview(
        [first,duplicate,conflict],include_projection_preview=False,
    )
    assert len(plan.ready)==1
    assert len(plan.duplicates)==1
    assert plan.duplicates[0].image==duplicate
    assert plan.duplicates[0].transfer.duplicate_target==plan.ready[0].transfer.members[0].target
    assert "Conflicting sidecar family among selected images" in " ".join(plan.items[2].errors)


def test_hash_named_preview_can_cancel_during_digest_calculation(tmp_path):
    image=_family(tmp_path/"incoming")
    destination=tmp_path/"library"
    destination.mkdir()
    service=MoveHistoryService(tmp_path/"user"/"move_history.json")
    with pytest.raises(InterruptedError,match="cancelled safely"):
        service.preview(
            image,destination,collision_policy="error",
            naming_policy=LIBRARY_NAMING_IMAGE_HASH,
            should_cancel=lambda:True,
        )
    assert image.exists() and not any(destination.iterdir())
