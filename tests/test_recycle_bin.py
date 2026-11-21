from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import patch

import pytest

from core import (
    AppSettings,LibraryProfile,LibraryProfileRegistry,LibraryRole,
    MoveHistoryService,OrphanCompanionAuditor,RecycleBinService,RecycleRecord,
)
from core.onboarding import validate_locations


def _family(root: Path,name: str="sample.png") -> Path:
    root.mkdir(parents=True,exist_ok=True)
    image=root/name
    for path,payload in (
        (image,b"synthetic image"),
        (image.with_suffix(".tags.json"),b'{"schema_version":7}'),
        (image.with_suffix(".txt"),b"synthetic caption"),
        (image.with_suffix(".xmp"),b"synthetic metadata"),
    ):
        path.write_bytes(payload)
    return image


def _service(tmp_path: Path) -> tuple[RecycleBinService,AppSettings,MoveHistoryService]:
    recycle=tmp_path/"recycle"
    recycle.mkdir()
    settings=AppSettings(recycle_directory=str(recycle))
    moves=MoveHistoryService(tmp_path/"user"/"move_history.json")
    return RecycleBinService(settings,moves,tmp_path/"user"/"recycle_records"),settings,moves


def test_recycle_setting_round_trips_and_machine_roles_cannot_overlap(tmp_path):
    recycle=tmp_path/"recycle"; ingest=tmp_path/"ingest"
    recycle.mkdir(); ingest.mkdir()
    path=tmp_path/"settings.json"
    settings=AppSettings(recycle_directory=str(recycle),ingest_directory=str(ingest))
    settings.save(path)
    assert AppSettings.load(path).recycle_directory==str(recycle)

    valid=validate_locations({
        "ingest_directory":str(ingest),"recycle_directory":str(recycle),
    })
    assert valid.valid
    nested=validate_locations({
        "ingest_directory":str(ingest),"recycle_directory":str(ingest/"recycle"),
    })
    assert not nested.valid
    assert any("Recycle Bin" in value and "Incoming images" in value for value in nested.errors)

    with patch("core.onboarding._nearest_existing",return_value=recycle), \
         patch("core.onboarding.shutil.disk_usage") as disk:
        disk.return_value.free=10*1024**3
        network=validate_locations({"recycle_directory":r"\\server\share\recycle"})
    assert not network.valid
    assert any("machine-local" in value for value in network.errors)


def test_recycle_complete_family_restore_and_route_use_verified_history(tmp_path):
    service,settings,moves=_service(tmp_path)
    source=tmp_path/"library"
    image=_family(source)
    profile=LibraryProfile.create(
        "Private",source,LibraryRole.LOCAL_ONLY,stable_id="library-private",
    )
    settings.set_library_registry(
        LibraryProfileRegistry((profile,)),active_library_id=profile.stable_id,
    )

    plan=service.preview_recycle(image,source_root=source,source_profile_id="library-private")
    assert plan.ready and len(plan.transfer.members)==4
    record=service.apply_recycle(plan)
    assert record.status=="active" and record.source_profile_id=="library-private"
    assert record.relative_path==image.name
    assert all(not Path(item.original).exists() for item in record.files)
    assert all(Path(item.current).is_file() and item.sha256 for item in record.files)

    restored=service.restore(record.id)
    assert restored.status=="restored"
    assert all(Path(item.original).is_file() for item in record.files)
    assert all(not Path(item.current).exists() for item in record.files)
    assert moves.record_for_path(Path(record.current_path)) is None

    second=service.apply_recycle(service.preview_recycle(image,source_root=source))
    ingest=tmp_path/"ingest"; ingest.mkdir()
    settings.ingest_directory=str(ingest)
    routed=service.route(second.id,ingest,route="ingest")
    assert routed.status=="routed_ingest"
    assert (ingest/image.name).is_file()
    assert (ingest/image.name).with_suffix(".tags.json").is_file()


def test_nonlocal_recycle_restore_and_route_require_exact_boundary_confirmation(tmp_path):
    service,settings,_=_service(tmp_path)
    shared=LibraryProfile.create(
        "Shared",tmp_path/"shared",LibraryRole.NETWORK_SHARED,
    )
    Path(shared.root).mkdir()
    settings.set_library_registry(
        LibraryProfileRegistry((shared,)),active_library_id=shared.stable_id,
    )
    image=_family(Path(shared.root))
    plan=service.preview_recycle(
        image,source_root=shared.root,source_profile_id=shared.stable_id,
    )
    assert plan.boundary_decision is not None
    assert plan.boundary_decision.requires_explicit_confirmation
    assert plan.force_copy and plan.transfer.mode=="copy_remove"
    with pytest.raises(PermissionError,match="Local Only"):
        service.apply_recycle(plan)
    assert image.is_file()

    record=service.apply_recycle(plan,boundary_confirmed=True)
    settings.set_library_registry(LibraryProfileRegistry(()))
    with pytest.raises(ValueError,match="no longer configured"):
        service.restore(record.id)
    settings.set_library_registry(
        LibraryProfileRegistry((shared,)),active_library_id=shared.stable_id,
    )
    with pytest.raises(PermissionError,match="Local Only"):
        service.restore(record.id)
    assert service.record(record.id).status=="active"
    restored=service.restore(record.id,boundary_confirmed=True)
    assert restored.status=="restored" and image.is_file()
    undo=service.moves.journal.latest(kind="file_move_undo")
    assert undo is not None
    assert undo.metadata["privacy_boundary_confirmed"] is True

    recycled=service.apply_recycle(
        service.preview_recycle(
            image,source_root=shared.root,source_profile_id=shared.stable_id,
        ),
        boundary_confirmed=True,
    )
    route=service.preview_route(
        recycled.id,shared.root,route="library",destination_profile=shared,
    )
    with pytest.raises(ValueError,match="does not match"):
        service.preview_route(
            recycled.id,tmp_path/"different",route="library",
            destination_profile=shared,
        )
    assert route.boundary_decision is not None
    assert route.boundary_decision.requires_explicit_confirmation
    with pytest.raises(PermissionError,match="Local Only"):
        service.route(recycled.id,shared.root,route="library",preview=route)
    assert service.record(recycled.id).status=="active"
    routed=service.route(
        recycled.id,shared.root,route="library",preview=route,
        boundary_confirmed=True,
    )
    assert routed.status=="routed_library" and image.is_file()


def test_recycle_root_fails_closed_for_overlap_unavailable_and_read_only(tmp_path):
    recycle=tmp_path/"library"/"recycle"
    recycle.mkdir(parents=True)
    settings=AppSettings(
        recycle_directory=str(recycle),working_directory=str(tmp_path/"library"),
    )
    service=RecycleBinService(
        settings,MoveHistoryService(tmp_path/"user"/"moves.json"),
        tmp_path/"user"/"records",
    )
    with pytest.raises(ValueError,match="separate"):
        service.validate_root()

    settings.working_directory=""; recycle.rmdir()
    with pytest.raises(ValueError,match="unavailable"):
        service.validate_root()
    recycle.mkdir()
    with patch("core.recycle_bin.os.access",return_value=False):
        with pytest.raises(PermissionError,match="read-only"):
            service.validate_root()
    with patch("core.recycle_bin._is_remote_drive",return_value=True):
        with pytest.raises(ValueError,match="machine-local"):
            service.validate_root()


def test_permanent_delete_requires_fresh_exact_manifest_and_never_touches_origin(tmp_path):
    service,_,_=_service(tmp_path)
    image=_family(tmp_path/"library")
    record=service.apply_recycle(service.preview_recycle(image))
    plan=service.preview_purge((record.id,))
    assert plan.ready and len(plan.members)==4

    Path(record.files[1].current).write_bytes(b"changed")
    with pytest.raises(RuntimeError,match="changed after preview"):
        service.apply_purge(plan)
    assert service.record(record.id).status=="active"
    assert Path(record.current_path).is_file()
    assert not service.preview_purge((record.id,)).ready

    second=service.apply_recycle(service.preview_recycle(_family(
        tmp_path/"library-two","other.png",
    )))
    current=service.preview_purge((second.id,))
    assert current.ready
    purged=service.apply_purge(current)
    assert purged[0].status=="purged"
    assert all(not Path(item.current).exists() for item in second.files)
    assert all(not Path(item.original).exists() for item in second.files)
    assert service.page().total==1


def test_permanent_delete_rolls_back_before_commit_when_staging_fails(tmp_path):
    service,_,_=_service(tmp_path)
    record=service.apply_recycle(service.preview_recycle(_family(tmp_path/"library")))
    plan=service.preview_purge((record.id,))
    real_rename=os.rename
    calls=0

    def fail_second(source,target):
        nonlocal calls
        calls+=1
        if calls==2:
            raise OSError("synthetic staging failure")
        return real_rename(source,target)

    with patch("core.recycle_bin.os.rename",side_effect=fail_second):
        with pytest.raises(OSError,match="synthetic staging failure"):
            service.apply_purge(plan)
    assert service.record(record.id).status=="active"
    assert all(Path(item.current).is_file() for item in record.files)
    operation=service.moves.journal.latest(kind="recycle_permanent_delete")
    assert operation is not None and operation.status=="failed"


def test_orphan_audit_is_report_only_bounded_and_conservative(tmp_path):
    library=tmp_path/"library"; library.mkdir()
    orphan=library/"orphan.tags.json"; orphan.write_text("{}",encoding="utf-8")
    (library/"unknown.heic").write_bytes(b"unsupported")
    unknown=library/"unknown.txt"; unknown.write_text("caption",encoding="utf-8")
    (library/"Photo.PNG").write_bytes(b"supported")
    case_mismatch=library/"photo.txt"; case_mismatch.write_text("caption",encoding="utf-8")
    (library/"shared.png").write_bytes(b"one")
    (library/"shared.jpg").write_bytes(b"two")
    shared=library/"shared.xmp"; shared.write_text("xmp",encoding="utf-8")
    before={path:path.read_bytes() for path in library.iterdir()}

    report=OrphanCompanionAuditor().scan((library,))
    by_path={item.path:item for item in report.items}
    assert by_path[orphan].classification=="image_missing_or_moved"
    assert by_path[orphan].actionable
    assert by_path[unknown].classification=="unsupported_image_present"
    assert by_path[case_mismatch].classification=="case_or_normalization_mismatch"
    assert by_path[shared].classification=="shared_supported_stem"
    assert {path:path.read_bytes() for path in library.iterdir()}==before

    bounded=OrphanCompanionAuditor(max_files=2).scan((library,))
    assert bounded.truncated and bounded.files_scanned==2
    with pytest.raises(InterruptedError,match="no files changed"):
        OrphanCompanionAuditor().scan((library,),should_cancel=lambda:True)

    protected=library/"app-managed-recovery"; protected.mkdir()
    hidden=protected/"do-not-inspect.tags.json"; hidden.write_text("{}",encoding="utf-8")
    protected_report=OrphanCompanionAuditor(
        excluded_roots=(protected,),
    ).scan((library,))
    protected_items=[
        item for item in protected_report.items
        if item.classification=="app_managed_excluded"
    ]
    assert len(protected_items)==1 and protected_items[0].path==protected
    assert not protected_items[0].actionable
    assert hidden not in {item.path for item in protected_report.items}


def test_verified_orphan_companion_moves_through_recycle_and_restores(tmp_path):
    service,_,_=_service(tmp_path)
    library=tmp_path/"library"; library.mkdir()
    companion=library/"missing.tags.json"; companion.write_text("{}",encoding="utf-8")
    item=OrphanCompanionAuditor().scan((library,)).actionable[0]

    record=service.apply_recycle(service.preview_recycle(
        item.path,source_root=library,kind="orphan",
    ))
    assert record.kind=="orphan" and not companion.exists()
    assert len(record.files)==1 and Path(record.current_path).is_file()
    restored=service.restore(record.id)
    assert restored.status=="restored" and companion.is_file()


def test_orphan_audit_holds_video_adjacency_without_treating_temporal_records_as_image_companions(tmp_path):
    library=tmp_path/"mixed"; library.mkdir()
    video=library/"clip.mp4"; video.write_bytes(b"synthetic video")
    temporal=library/"clip.mp4.video.json"; temporal.write_bytes(b'{"unknown":"retained"}')
    stray_temporal=library/"missing.mp4.video.json"; stray_temporal.write_bytes(b"{}")
    companions=[library/f"clip{suffix}" for suffix in (".txt",".xmp",".tags.json")]
    for path in companions:path.write_bytes(b"separately meaningful evidence")
    before={path:path.read_bytes() for path in library.iterdir()}
    report=OrphanCompanionAuditor().scan((library,))
    assert {item.path for item in report.items}==set(companions)
    assert all(item.classification=="video_stem_present" and not item.actionable for item in report.items)
    assert {path:path.read_bytes() for path in library.iterdir()}==before
    # An actual still owns its adjacent image companions, independently of video.
    (library/"clip.png").write_bytes(b"synthetic image")
    assert not OrphanCompanionAuditor().scan((library,)).items


def test_orphan_audit_never_authorizes_cleanup_from_truncated_directory(tmp_path,monkeypatch):
    library=tmp_path/"library"; library.mkdir()
    companion=library/"last.txt"; companion.write_bytes(b"caption")
    image=library/"last.png"; image.write_bytes(b"image")
    with os.scandir(library) as scan:
        entries=sorted(scan,key=lambda item:0 if item.name==companion.name else 1)
    monkeypatch.setattr("core.recycle_bin.os.scandir",lambda path:iter(entries))
    report=OrphanCompanionAuditor(max_files=1).scan((library,))
    assert report.truncated and report.files_scanned==1
    assert len(report.items)==1 and report.items[0].path==companion
    assert report.items[0].classification=="incomplete_directory_inventory"
    assert not report.actionable
    assert companion.read_bytes()==b"caption" and image.read_bytes()==b"image"


@pytest.mark.parametrize("recycle_video",[False,True])
def test_recycle_restore_keeps_same_stem_image_and_video_families_independent(tmp_path,recycle_video):
    service,_,_=_service(tmp_path)
    image=_family(tmp_path/"mixed","clip.png")
    video=image.with_suffix(".mp4"); video.write_bytes(b"synthetic video")
    temporal=video.with_name(video.name+".video.json"); temporal.write_bytes(b'{"unknown":"temporal"}')
    before={path:path.read_bytes() for path in image.parent.iterdir()}
    selected=video if recycle_video else image
    expected={video,temporal} if recycle_video else set(before)-{video,temporal}
    plan=service.preview_recycle(selected)
    assert plan.ready and {item.source for item in plan.transfer.members}==expected
    record=service.apply_recycle(plan)
    assert all(not path.exists() for path in expected)
    assert all(path.read_bytes()==before[path] for path in set(before)-expected)
    assert {Path(item.original) for item in record.files}==expected
    restored=service.restore(record.id)
    assert restored.status=="restored"
    assert {path:path.read_bytes() for path in image.parent.iterdir()}==before


def test_recycle_missing_temporal_companion_is_held_without_borrowing_image_record(tmp_path):
    service,_,_=_service(tmp_path)
    image=_family(tmp_path/"mixed","clip.png")
    video=image.with_suffix(".mp4"); video.write_bytes(b"synthetic video")
    before={path:path.read_bytes() for path in image.parent.iterdir()}
    plan=service.preview_recycle(video)
    assert not plan.ready and not plan.transfer.members
    with pytest.raises(ValueError,match="not ready"):
        service.apply_recycle(plan)
    assert {path:path.read_bytes() for path in image.parent.iterdir()}==before


@pytest.mark.parametrize("media_kind",["image","video"])
def test_interrupted_verified_recycle_move_is_reconciled_from_move_history(tmp_path,media_kind):
    service,settings,moves=_service(tmp_path)
    image=_family(tmp_path/"library")
    if media_kind=="video":
        image=image.with_suffix(".mp4"); image.write_bytes(b"synthetic video")
        image.with_name(image.name+".video.json").write_bytes(b"synthetic temporal record")
    before={path:path.read_bytes() for path in image.parent.iterdir()}
    plan=service.preview_recycle(image)
    plan.record.status="moving"; service.store.save(plan.record)
    moved=moves.move(
        plan.transfer.image,plan.transfer.destination,preview=plan.transfer,
        collision_policy="error",reason="synthetic interrupted recycle move",
    )
    assert moved.files and not image.exists()

    recovered=RecycleBinService(settings,moves,service.store.root)
    record=recovered.record(plan.record.id)
    assert record.status=="active"
    assert record.move_operation_id==moved.operation_id
    assert all(Path(item.current).is_file() and item.sha256 for item in record.files)
    recovered.restore(record.id)
    assert {path:path.read_bytes() for path in image.parent.iterdir()}==before


@pytest.mark.parametrize("committed",[False,True])
def test_interrupted_permanent_delete_rolls_back_or_finishes_from_journal(
    tmp_path,committed,
):
    service,settings,moves=_service(tmp_path)
    record=service.apply_recycle(service.preview_recycle(_family(tmp_path/"library")))
    plan=service.preview_purge((record.id,))
    operation_id=moves.journal.begin(
        "recycle_permanent_delete",expected=len(plan.members),
        reason="synthetic interrupted purge",metadata={"engine_version":1},
    )
    payload=service._purge_payload(plan,operation_id,service.validate_root())
    moves.journal.append_change(
        operation_id,item="recycle permanent delete",before={},after=payload,
    )
    for value in payload["files"]:
        source=Path(value["source"]); staged=Path(value["staged"])
        staged.parent.mkdir(parents=True,exist_ok=True); os.rename(source,staged)
    if committed:
        moves.journal.append_checkpoint(operation_id,item="deletion_committed")

    recovered_moves=MoveHistoryService(moves.history_path)
    recovered=RecycleBinService(
        settings,recovered_moves,service.store.root,
    )
    current=recovered.record(record.id)
    if committed:
        assert current.status=="purged"
        assert all(not Path(item.current).exists() for item in record.files)
        assert recovered_moves.journal.latest(kind="recycle_permanent_delete").status=="complete"
    else:
        assert current.status=="active"
        assert all(Path(item.current).is_file() for item in record.files)
        assert recovered_moves.journal.latest(kind="recycle_permanent_delete").status=="cancelled"


def test_recycle_paging_filters_a_ten_thousand_item_inventory_without_path_probes(tmp_path):
    service,_,_=_service(tmp_path)
    records=tuple(
        RecycleRecord(
            f"recycle_{index:05d}","active","image",
            str(tmp_path/"library"/f"image_{index:05d}.png"),
            str(tmp_path/"recycle"/"items"/f"image_{index:05d}.png"),
            recycled_at=f"2026-08-29T00:{index%60:02d}:00+00:00",
        )
        for index in range(10_000)
    )
    with patch.object(service.store,"records",return_value=records):
        page=service.page(page=99,page_size=100)
        filtered=service.page(query="image_09999",page_size=24)
    assert page.total==10_000 and page.page==99 and len(page.items)==100
    assert filtered.total==1 and filtered.items[0].id=="recycle_09999"


def test_recycle_record_uses_verified_backup_when_current_json_is_damaged(tmp_path):
    service,_,_=_service(tmp_path)
    record=service.apply_recycle(service.preview_recycle(_family(tmp_path/"library")))
    record.recovery="second verified write"; service.store.save(record)
    service.store.path_for(record.id).write_text("not json",encoding="utf-8")

    recovered=service.store.load(record.id)
    assert recovered.id==record.id and recovered.status=="active"
    assert service.store.issues and "verified backup" in service.store.issues[-1]
