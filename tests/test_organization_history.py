"""H2 relocation through generated local fixtures; no user library access."""
from dataclasses import replace
import json
from pathlib import Path

import pytest

from core.edit_service import MoveHistoryService
from core.history_workflow import configured_capture
from core.image_record import ImageRecord
from core.organization_history import OrganizationHistoryService
from core.verified_transfer import VerifiedTransferEngine
from test_history_moves import rig


@pytest.fixture
def organization(rig):
    rig.moves=MoveHistoryService(rig.root/"moves.json",history_coordinator=rig.coordinator)
    rig.history=OrganizationHistoryService(rig.moves)
    return rig


def transfer(t,*,image=None,group_id=""):
    return t.moves.move(image or t.image,t.target,group_id=group_id)


def current_record(t,path):
    operation=configured_capture(t.config,(path,),operation_kind="manual_edit")
    return ImageRecord(path,history_context=operation.context_for(path))


@pytest.mark.parametrize("copy_mode",[False,True])
def test_older_exact_relocation_keeps_later_facts_and_unrelated_move(organization,copy_mode):
    t=organization
    first=t.moves.move(t.image,t.target,force_copy=copy_mode,group_id="selected-batch")
    image=Path(first.files[0]["to"])
    record=current_record(t,image);record.annotation.plain_language.append("Later unrelated description.");record.save_sidecar(force=True)
    txt=image.with_suffix(".txt");txt.write_bytes(b"newer training projection")
    facts=record.sidecar_path.read_bytes();image_bytes=image.read_bytes();entity=record.history_context.entity.entity_id
    other=t.source/"unrelated.png";other.write_bytes(b"unrelated fixture")
    second=transfer(t,image=other)
    preview=t.history.preview_restore(first.operation_id)
    assert preview.ready,preview.held
    assert preview.member_id==entity and any(item.newer_data for item in preview.family)
    outcome=t.history.apply_restore(preview,boundary_confirmed=True)[0]
    assert outcome.status=="complete",outcome.message
    assert t.image.read_bytes()==image_bytes and t.image.with_suffix(".tags.json").read_bytes()==facts
    assert t.image.with_suffix(".txt").read_bytes()==b"newer training projection"
    assert Path(second.files[0]["to"]).read_bytes()==b"unrelated fixture"
    reopened=current_record(t,t.image)
    assert reopened.history_context.entity.entity_id==entity
    assert reopened.annotation.extra_fields["future"]=={"retain":True}
    rows=t.history.query().rows
    inverse=next(item for item in rows if item.operation_id==outcome.inverse_operation_id)
    assert inverse.restores_operation_id==first.operation_id
    assert next(item for item in rows if item.operation_id==first.operation_id).group_id=="selected-batch"


def test_inverse_is_itself_browsable_and_reversible_after_restart(organization):
    t=organization;first=transfer(t)
    first_restore=t.history.apply_restore(t.history.preview_restore(first.operation_id),boundary_confirmed=True)[0]
    assert first_restore.status=="complete",first_restore.message
    moves=MoveHistoryService(t.moves.history_path,history_coordinator=t.coordinator)
    history=OrganizationHistoryService(moves)
    preview=history.preview_restore(first_restore.inverse_operation_id)
    assert preview.ready,preview.held
    second_restore=history.apply_restore(preview,boundary_confirmed=True)[0]
    assert second_restore.status=="complete",second_restore.message
    assert not t.image.exists() and (t.target/t.image.name).exists()
    rows=history.query().rows
    assert rows[0].restores_operation_id==first_restore.inverse_operation_id
    assert rows[0].operation_id not in {first.operation_id,first_restore.inverse_operation_id}


@pytest.mark.parametrize("change",["head","extra_companion","missing_companion","instance","collision","record","disabled"])
def test_stale_preview_holds_without_moving_current_family(organization,change):
    t=organization;first=transfer(t);image=Path(first.files[0]["to"])
    preview=t.history.preview_restore(first.operation_id);assert preview.ready,preview.held
    if change=="head":
        record=current_record(t,image);record.annotation.plain_language.append("Changed after preview");record.save_sidecar(force=True)
    elif change=="extra_companion":image.with_suffix(".txt").write_bytes(b"later")
    elif change=="missing_companion":image.with_suffix(".tags.json").unlink()
    elif change=="instance":
        replacement=image.with_suffix(".replacement");replacement.write_bytes(image.read_bytes());replacement.replace(image)
    elif change=="collision":t.image.write_bytes(b"do not overwrite")
    elif change=="record":
        raw=json.loads(t.moves.history_path.read_bytes());raw[0]["reason"]="changed evidence";t.moves.history_path.write_text(json.dumps(raw),encoding="utf-8")
    elif change=="disabled":t.settings.history_storage={}
    before=image.read_bytes();outcome=t.history.apply_restore(preview,boundary_confirmed=True)[0]
    assert outcome.status=="held",outcome
    assert image.read_bytes()==before
    if change=="collision":assert t.image.read_bytes()==b"do not overwrite"
    else:assert not t.image.exists()


def test_same_path_other_uuid_does_not_authorize_old_operation(organization):
    t=organization;first=transfer(t);image=Path(first.files[0]["to"])
    t.moves.move(image,t.target/"later")
    replacement=t.source/t.image.name;replacement.write_bytes(b"synthetic image bytes")
    current_record(t,replacement).save_sidecar(force=True)
    second=transfer(t,image=replacement)
    preview=t.history.preview_restore(first.operation_id)
    assert not preview.ready and any("identity" in issue for issue in preview.held)
    assert Path(second.files[0]["to"]).exists()


def test_out_and_back_is_later_placement_even_with_same_uuid_and_bytes(organization):
    t=organization;first=transfer(t);image=Path(first.files[0]["to"])
    later=t.moves.move(image,t.target/"nested")
    t.moves.move(Path(later.files[0]["to"]),t.target)
    preview=t.history.preview_restore(first.operation_id)
    assert not preview.ready and any("Later placement" in issue for issue in preview.held)


def test_changed_family_data_before_preview_is_preserved_but_missing_member_holds(organization):
    t=organization;first=transfer(t);image=Path(first.files[0]["to"])
    image.with_suffix(".tags.json").unlink()
    preview=t.history.preview_restore(first.operation_id)
    assert not preview.ready and "missing" in preview.held[0]


def test_new_background_operation_does_not_retarget_frozen_restore(organization):
    t=organization;first=transfer(t);preview=t.history.preview_restore(first.operation_id)
    other=t.source/"later.png";other.write_bytes(b"later")
    later=transfer(t,image=other)
    outcome=t.history.apply_restore(preview,boundary_confirmed=True)[0]
    assert outcome.status=="complete" and outcome.operation_id==first.operation_id
    assert Path(later.files[0]["to"]).exists()


def test_partial_companion_selection_cannot_split_family(organization):
    t=organization;first=transfer(t)
    preview=t.history.preview_restore(first.operation_id,member_ids=(first.files[1]["to"],))
    assert not preview.ready and "complete image family" in preview.held[0]


def test_copy_default_is_nonexecuting_and_preserves_both_families(organization):
    t=organization;copied=t.moves.copy(t.image,t.target,group_id="copy-group")
    row=t.history.query().rows[0]
    assert row.coverage=="copy_provider_unavailable"
    preview=t.history.preview_restore(copied.operation_id)
    assert not preview.ready and preview.provider=="copy_recycle"
    assert t.history.apply_restore(preview,boundary_confirmed=True)[0].status=="held"
    assert t.image.exists() and Path(copied.files[0]["to"]).exists()


@pytest.mark.parametrize("state,status",[("missing","missing"),("corrupt","corrupt"),("unknown","unsupported"),("large","unavailable")])
def test_bounded_history_reader_distinguishes_unavailable_evidence(organization,monkeypatch,state,status):
    import core.organization_history as module
    t=organization
    if state=="corrupt":t.moves.history_path.write_bytes(b"{broken")
    elif state=="unknown":t.moves.history_path.write_text('{"schema_version":99}',encoding="utf-8")
    elif state=="large":
        t.moves.history_path.write_bytes(b" "*65);monkeypatch.setattr(module,"MAX_HISTORY_BYTES",64)
    page=t.history.query()
    assert page.status==status and page.issues and not page.rows


def test_query_pages_stable_exact_groups_and_refuses_changed_cursor(organization):
    t=organization;first=transfer(t,group_id="chosen")
    for index in range(2):
        image=t.source/f"other{index}.png";image.write_bytes(b"other");transfer(t,image=image,group_id="other")
    page=t.history.query(limit=1)
    assert page.next_cursor and len(page.rows)==1
    next_page=t.history.query(limit=1,cursor=page.next_cursor)
    assert next_page.rows[0].operation_id!=page.rows[0].operation_id
    assert [row.operation_id for row in t.history.query(group_id="chosen").rows]==[first.operation_id]
    t.moves.history_path.write_bytes(t.moves.history_path.read_bytes()+b" ")
    assert t.history.query(cursor=page.next_cursor).status=="stale"


def test_unsupported_legacy_and_missing_native_receipt_never_become_restore_authority(organization):
    t=organization;first=transfer(t)
    raw=json.loads(t.moves.history_path.read_bytes());raw[0]["history_move"]=None
    t.moves.history_path.write_text(json.dumps(raw),encoding="utf-8")
    assert t.history.query().rows[0].coverage=="legacy_identity_unavailable"
    assert not t.history.preview_restore(first.operation_id).ready
    raw[0]["history_move"]=first.history_move;t.moves.history_path.write_text(json.dumps(raw),encoding="utf-8")
    _,_,path=t.coordinator._receipt_path(first.history_move);path.unlink()
    assert t.history.query().rows[0].coverage=="native_receipt_unavailable"
    assert not t.history.preview_restore(first.operation_id).ready


def test_cancellation_before_restore_keeps_all_files(organization):
    t=organization;first=transfer(t);preview=t.history.preview_restore(first.operation_id)
    assert t.history.apply_restore(preview,cancelled=lambda:True)[0].status=="cancelled"
    assert Path(first.files[0]["to"]).exists() and not t.image.exists()


@pytest.mark.parametrize("boundary",["after_files","after_record","after_complete"])
def test_restart_publishes_exact_inverse_once(organization,monkeypatch,boundary):
    t=organization;first=transfer(t);preview=t.history.preview_restore(first.operation_id)
    if boundary=="after_complete":
        outcome=t.history.apply_restore(preview,boundary_confirmed=True)[0];assert outcome.status=="complete",outcome.message
        # Simulate loss of the rebuildable inverse list entry, retaining journal.
        raw=json.loads(t.moves.history_path.read_bytes());t.moves.history_path.write_text(json.dumps(raw[:-1]),encoding="utf-8")
    else:
        def crash(*a,**k):raise KeyboardInterrupt("synthetic publication interruption")
        with monkeypatch.context() as patch:
            if boundary=="after_files":patch.setattr(t.moves,"_append_record",crash)
            else:patch.setattr(t.moves.journal,"finish",crash)
            with pytest.raises(KeyboardInterrupt):t.history.apply_restore(preview,boundary_confirmed=True)
    moves=MoveHistoryService(t.moves.history_path,history_coordinator=t.coordinator)
    assert not moves.recovery_issues,moves.recovery_issues
    history=OrganizationHistoryService(moves)
    inverses=[row for row in history.query().rows if row.restores_operation_id==first.operation_id]
    assert len(inverses)==1 and t.image.exists()
    assert history.preview_restore(inverses[0].operation_id).ready
    moves.recover_pending()
    assert len([row for row in history.query().rows if row.restores_operation_id==first.operation_id])==1


def test_corrupt_legacy_cache_cannot_be_silently_replaced(organization):
    t=organization;t.moves.history_path.write_bytes(b"{damaged cache")
    with pytest.raises(RuntimeError,match="unreadable"):t.moves._load()
    assert not t.moves.can_undo() and t.moves.recovery_issues
    assert t.moves.history_path.read_bytes()==b"{damaged cache"


def test_preview_mutation_is_refused(organization):
    t=organization;first=transfer(t);preview=t.history.preview_restore(first.operation_id)
    changed=replace(preview,record_digest="0"*64)
    assert t.history.apply_restore(changed)[0].status=="held"
    assert Path(first.files[0]["to"]).exists()


@pytest.mark.parametrize("boundary",["first_member","last_member"])
def test_interrupted_inverse_family_recovers_without_partial_success(organization,monkeypatch,boundary):
    t=organization;first=transfer(t);preview=t.history.preview_restore(first.operation_id)
    rename=VerifiedTransferEngine._rename_no_replace
    stop=preview.transfer.members[0 if boundary=="first_member" else -1].target
    def crash(source,target):
        rename(source,target)
        if target==stop:raise KeyboardInterrupt("interrupted family transfer")
    with monkeypatch.context() as patch:
        patch.setattr(VerifiedTransferEngine,"_rename_no_replace",staticmethod(crash))
        with pytest.raises(KeyboardInterrupt):t.history.apply_restore(preview,boundary_confirmed=True)
    moves=MoveHistoryService(t.moves.history_path,history_coordinator=t.coordinator)
    assert not moves.recovery_issues,moves.recovery_issues
    rows=OrganizationHistoryService(moves).query().rows
    inverse=[row for row in rows if row.restores_operation_id==first.operation_id]
    if boundary=="last_member" and preview.transfer.mode=="rename":
        assert len(inverse)==1 and all(Path(item["from"]).exists() and not Path(item["to"]).exists() for item in first.files)
    else:
        assert not inverse and all(Path(item["to"]).exists() and not Path(item["from"]).exists() for item in first.files)
        reopened=OrganizationHistoryService(moves)
        retry=reopened.preview_restore(first.operation_id)
        assert retry.ready,retry.held
        assert reopened.apply_restore(retry,boundary_confirmed=True)[0].status=="complete"


def test_transit_exact_restore_keeps_uuid_and_private_store(organization):
    t=organization
    first=t.moves.move(t.image,t.problems)
    preview=t.history.preview_restore(first.operation_id)
    assert preview.ready,preview.held
    outcome=t.history.apply_restore(preview,boundary_confirmed=True)[0]
    assert outcome.status=="complete",outcome.message
    assert current_record(t,t.image).history_context.entity.entity_id==t.context.entity.entity_id
    assert not (t.problems/"history").exists()
    inverse=t.history.preview_restore(outcome.inverse_operation_id)
    assert inverse.ready,inverse.held
    assert t.history.apply_restore(inverse,boundary_confirmed=True)[0].status=="complete"


def test_metadata_identity_renewal_at_same_location_remains_relocatable(organization):
    from PIL import Image
    from types import SimpleNamespace
    from test_history_projection_identity import PNGMetadata
    from core.history_projection import prepare_projection,publish_projection
    t=organization;image=t.source/"raster.png";Image.new("RGB",(5,4),(10,20,30)).save(image)
    record=current_record(t,image);record.annotation.sdxl_tags=["solo"];record.save_sidecar(force=True)
    first=transfer(t,image=image);target=Path(first.files[0]["to"])
    operation=configured_capture(t.config,(target,),operation_kind="projection")
    context=operation.context_for(target);metadata=PNGMetadata();embedded=metadata.read_embedded(target)
    backup=context.store.scope.history_root/"organization-original.png";backup.write_bytes(target.read_bytes())
    projection=SimpleNamespace(embedded_standard_metadata=embedded["standard_metadata"],
        embedded_generation_fields=embedded["raw_generation_fields"],expected_metadata_tags=["solo"],expected_metadata_descriptions=["Later metadata."])
    prepared=prepare_projection(context,target,metadata,projection,backup)
    renewed=publish_projection(context,target,prepared);operation.replace_context(target,context,renewed)
    changed=target.read_bytes();preview=t.history.preview_restore(first.operation_id)
    assert preview.ready,preview.held
    outcome=t.history.apply_restore(preview,boundary_confirmed=True)[0]
    assert outcome.status=="complete",outcome.message
    assert image.read_bytes()==changed
    assert current_record(t,image).history_context.entity.entity_id==context.entity.entity_id


def test_privacy_crossing_requires_exact_preview_confirmation(organization):
    t=organization;first=transfer(t)
    preview=t.history.preview_restore(first.operation_id)
    assert preview.ready and preview.boundary_decision.requires_explicit_confirmation,preview.held
    assert preview.source_role=="local_only" and preview.destination_role=="unclassified"
    assert preview.transfer.mode=="copy_remove"
    assert t.history.apply_restore(preview,boundary_confirmed=False)[0].status=="held"
    result=t.history.apply_restore(preview,boundary_confirmed=True)[0]
    assert result.status=="complete",result.message


def test_journal_finish_failure_reports_exact_pending_inverse_identity(organization,monkeypatch):
    t=organization;first=transfer(t);preview=t.history.preview_restore(first.operation_id)
    with monkeypatch.context() as patch:
        patch.setattr(t.moves.journal,"finish",lambda *a,**k:(_ for _ in ()).throw(OSError("synthetic journal refusal")))
        outcome=t.history.apply_restore(preview,boundary_confirmed=True)[0]
    assert outcome.status=="recovery_required" and outcome.inverse_operation_id
    moves=MoveHistoryService(t.moves.history_path,history_coordinator=t.coordinator)
    rows=OrganizationHistoryService(moves).query().rows
    assert any(row.operation_id==outcome.inverse_operation_id and row.restores_operation_id==first.operation_id for row in rows)


def test_current_identity_scope_includes_older_locations_and_same_library_inverse(organization):
    t=organization;first=transfer(t);image=Path(first.files[0]["to"])
    second=t.moves.move(image,t.target/"nested")
    current=Path(second.files[0]["to"])
    page=t.history.query(paths=(current,))
    assert {row.operation_id for row in page.rows}=={first.operation_id,second.operation_id}
    preview=t.history.preview_restore(second.operation_id)
    assert preview.ready and preview.transfer.mode=="rename",preview.held
    assert preview.source_role==preview.destination_role=="local_only"
    assert not preview.boundary_decision.requires_explicit_confirmation
    outcome=t.history.apply_restore(preview)[0]
    assert outcome.status=="complete",outcome.message
    assert image.exists() and not current.exists()


def test_query_receipt_scan_is_bounded_and_duplicate_ids_are_unavailable(organization,monkeypatch):
    import core.organization_history as module
    t=organization;first=transfer(t)
    for index in range(2):
        image=t.source/f"scan-{index}.png";image.write_bytes(b"scan");transfer(t,image=image)
    monkeypatch.setattr(module,"MAX_QUERY_SCAN",1)
    page=t.history.query(group_id="absent",limit=50)
    assert not page.rows and page.next_cursor
    raw=json.loads(t.moves.history_path.read_bytes());raw.append(raw[0]);t.moves.history_path.write_text(json.dumps(raw),encoding="utf-8")
    page=t.history.query()
    assert page.status=="partial" and not page.rows and any("Duplicate" in issue for issue in page.issues)
    assert not t.history.preview_restore(first.operation_id).ready


@pytest.mark.parametrize("damage",["malformed","future"])
def test_legacy_status_remains_readable_without_overwriting_unknown_history(organization,damage):
    t=organization;first=transfer(t)
    raw=json.loads(t.moves.history_path.read_bytes())
    if damage=="malformed":raw.append(None)
    else:raw[-1]["future_schema_field"]={"unknown":True}
    t.moves.history_path.write_text(json.dumps(raw),encoding="utf-8")
    before=t.moves.history_path.read_bytes()
    assert not t.moves.can_undo() and t.moves.recovery_issues
    assert t.history.query().status in {"corrupt","partial"}
    assert not t.history.preview_restore(first.operation_id).ready
    assert t.moves.history_path.read_bytes()==before and Path(first.files[0]["to"]).exists()
