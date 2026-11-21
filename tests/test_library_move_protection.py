from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

import core.library_move_protection as protection_module
from core import LibraryMoveProtectionService,MoveHistoryService


def _family(root: Path,name: str) -> Path:
    image=root/f"{name}.png"
    image.parent.mkdir(parents=True,exist_ok=True)
    image.write_bytes((name+"-image").encode("utf-8"))
    image.with_suffix(".tags.json").write_text(
        json.dumps({"schema_version":7,"name":name}),encoding="utf-8",
    )
    image.with_suffix(".txt").write_text(name+" caption",encoding="utf-8")
    return image


def _plans(tmp_path: Path):
    source=tmp_path/"library-a"; destination=tmp_path/"library-b"
    destination.mkdir()
    moves=MoveHistoryService(tmp_path/"user"/"moves.json")
    images=[_family(source,"first"),_family(source,"second")]
    plans=[
        moves.preview(image,destination/image.stem,collision_policy="error")
        for image in images
    ]
    return moves,images,plans


def test_library_move_protection_verifies_all_originals_before_any_move(tmp_path):
    moves,images,transfers=_plans(tmp_path)
    backup=tmp_path/"protected"
    service=LibraryMoveProtectionService(moves._engine)
    plan=service.preview(
        transfers,backup_enabled=True,backup_directory=backup,
        external_policy_fingerprint="policy-a",
    )

    assert plan.source_count==2
    assert plan.file_count==6
    assert plan.space_sufficient

    progress=[]
    session=service.prepare(
        plan,external_policy_fingerprint="policy-a",
        progress=lambda index,total,name:progress.append((index,total,name)),
    )

    assert progress==[(1,2,"first.png"),(2,2,"second.png")]
    assert session.recovery_manifest is not None
    payload=json.loads(session.recovery_manifest.read_text(encoding="utf-8"))
    assert payload["status"]=="ready"
    assert all(entry["state"]=="verified" for entry in payload["entries"])
    assert all(image.exists() for image in images)
    assert all(not member.target.exists() for plan in transfers for member in plan.members)
    for entry in payload["entries"]:
        for member in entry["members"]:
            protected=session.recovery_manifest.parent/member["backup"]
            assert protected.is_file()
            assert protected.stat().st_size==member["size"]
            assert Path(member["source"]).stem not in protected.name

    for image,transfer in zip(images,transfers):
        moves.move(
            image,transfer.destination,preview=transfer,collision_policy="error",
            protected_backup_manifest=session.recovery_manifest,
            protected_scope_fingerprint=plan.scope_fingerprint,
            external_policy_fingerprint="policy-a",
        )
    service.finish(session,status="complete",result={"moved":2})

    payload=json.loads(session.recovery_manifest.read_text(encoding="utf-8"))
    assert payload["status"]=="complete"
    assert payload["result"]=={"moved":2}
    latest=moves.journal.operations()[-1]
    assert latest.metadata["protected_backup_manifest"]==str(session.recovery_manifest)
    assert latest.metadata["protected_scope_fingerprint"]==plan.scope_fingerprint
    assert latest.metadata["external_policy_fingerprint"]=="policy-a"


def test_library_move_protection_copy_failure_stops_before_source_mutation(
    monkeypatch,tmp_path,
):
    moves,images,transfers=_plans(tmp_path)
    service=LibraryMoveProtectionService(moves._engine)
    plan=service.preview(
        transfers,backup_enabled=True,backup_directory=tmp_path/"protected",
        external_policy_fingerprint="policy-a",
    )
    copied=[]
    real_copy=protection_module._copy_verified

    def fail_second(source,destination,expected_hash):
        if copied:
            raise OSError("synthetic protected-copy failure")
        real_copy(source,destination,expected_hash)
        copied.append(destination)

    monkeypatch.setattr(protection_module,"_copy_verified",fail_second)
    with pytest.raises(OSError,match="synthetic protected-copy failure"):
        service.prepare(plan,external_policy_fingerprint="policy-a")

    assert all(image.exists() for image in images)
    assert all(not member.target.exists() for plan in transfers for member in plan.members)
    recovery=next((tmp_path/"protected"/"image-file-moves").glob("operation_*/recovery.json"))
    assert json.loads(recovery.read_text(encoding="utf-8"))["status"]=="failed"


def test_library_move_protection_rejects_changed_policy_before_backup(tmp_path):
    moves,images,transfers=_plans(tmp_path)
    backup=tmp_path/"protected"
    service=LibraryMoveProtectionService(moves._engine)
    plan=service.preview(
        transfers,backup_enabled=True,backup_directory=backup,
        external_policy_fingerprint="policy-a",
    )

    with pytest.raises(ValueError,match="changed after preview"):
        service.prepare(plan,external_policy_fingerprint="policy-b")

    assert all(image.exists() for image in images)
    assert not (backup/"image-file-moves").exists()


def test_library_move_protection_refuses_unconfirmed_privacy_and_low_space(
    monkeypatch,tmp_path,
):
    moves,images,transfers=_plans(tmp_path)
    backup=tmp_path/"protected"
    service=LibraryMoveProtectionService(moves._engine)
    plan=service.preview(
        transfers,backup_enabled=True,backup_directory=backup,
        external_policy_fingerprint="policy-a",
    )
    plan=replace(
        plan,privacy_confirmation_required=True,
        privacy_message="Synthetic exact Local Only boundary.",
    )
    with pytest.raises(PermissionError,match="not confirmed"):
        service.prepare(plan,external_policy_fingerprint="policy-a")
    assert all(image.exists() for image in images)
    assert not (backup/"image-file-moves").exists()

    monkeypatch.setattr(protection_module,"_available_bytes",lambda _path:0)
    with pytest.raises(OSError,match="insufficient"):
        service.prepare(
            plan,privacy_confirmed=True,
            external_policy_fingerprint="policy-a",
        )
    assert all(image.exists() for image in images)
    assert not (backup/"image-file-moves").exists()


def test_library_move_protection_rechecks_every_source_after_copy(
    monkeypatch,tmp_path,
):
    moves,images,transfers=_plans(tmp_path)
    service=LibraryMoveProtectionService(moves._engine)
    plan=service.preview(
        transfers,backup_enabled=True,backup_directory=tmp_path/"protected",
        external_policy_fingerprint="policy-a",
    )
    real_copy=protection_module._copy_verified
    copied=0

    def change_earlier_source(source,destination,expected_hash):
        nonlocal copied
        real_copy(source,destination,expected_hash)
        copied+=1
        if copied==plan.file_count:
            images[0].write_bytes(b"changed-after-protected-copy")

    monkeypatch.setattr(
        protection_module,"_copy_verified",change_earlier_source,
    )
    with pytest.raises(RuntimeError,match="changed"):
        service.prepare(plan,external_policy_fingerprint="policy-a")

    assert images[0].read_bytes()==b"changed-after-protected-copy"
    assert all(not member.target.exists() for transfer in transfers for member in transfer.members)
    recovery=next((tmp_path/"protected"/"image-file-moves").glob("operation_*/recovery.json"))
    assert json.loads(recovery.read_text(encoding="utf-8"))["status"]=="failed"


def test_library_move_protection_cancellation_never_starts_the_move(tmp_path):
    moves,images,transfers=_plans(tmp_path)
    service=LibraryMoveProtectionService(moves._engine)
    plan=service.preview(
        transfers,backup_enabled=True,backup_directory=tmp_path/"protected",
        external_policy_fingerprint="policy-a",
    )
    cancelled={"value":False}

    with pytest.raises(InterruptedError,match="no source or destination changed"):
        service.prepare(
            plan,external_policy_fingerprint="policy-a",
            progress=lambda *_args:cancelled.__setitem__("value",True),
            should_cancel=lambda:cancelled["value"],
        )

    assert all(image.exists() for image in images)
    assert all(not member.target.exists() for transfer in transfers for member in transfer.members)
    recovery=next((tmp_path/"protected"/"image-file-moves").glob("operation_*/recovery.json"))
    assert json.loads(recovery.read_text(encoding="utf-8"))["status"]=="cancelled"


def test_library_move_protection_off_keeps_journal_without_durable_copy(tmp_path):
    moves,images,transfers=_plans(tmp_path)
    service=LibraryMoveProtectionService(moves._engine)
    plan=service.preview(
        transfers,backup_enabled=False,external_policy_fingerprint="policy-off",
    ).subset((images[0],))

    session=service.prepare(plan,external_policy_fingerprint="policy-off")

    assert session.recovery_manifest is None
    record=moves.move(
        images[0],transfers[0].destination,preview=transfers[0],
        collision_policy="error",external_policy_fingerprint="policy-off",
    )
    assert record.operation_id
    operation=next(
        item for item in moves.journal.operations() if item.id==record.operation_id
    )
    assert operation.metadata["protected_backup_manifest"]==""
    assert operation.metadata["external_policy_fingerprint"]=="policy-off"
    assert moves.can_undo()
