"""Completion scopes cannot fall back to latest operations or lose held members."""
from dataclasses import replace
from pathlib import Path

import pytest

from core.organization_history import OrganizationRestoreOutcome
from core.operation_journal import OperationJournal
from core.organization_history_scope import OrganizationHistoryScope, read_interrupted_add_receipt


def test_exact_scope_survives_partial_restore_and_ignores_foreign_outcomes(tmp_path):
    scope = OrganizationHistoryScope.from_result({"organization_group_id": "batch-a",
        "organization_operation_ids": ["one", "two"], "organization_paths": [str(tmp_path / "before.png")]})
    outcomes = (OrganizationRestoreOutcome("one", "identity1", "complete", inverse_operation_id="inverse-one", current_path=tmp_path / "after.png"),
        OrganizationRestoreOutcome("two", "identity2", "held"),
        OrganizationRestoreOutcome("foreign", "identity3", "complete", inverse_operation_id="not-ours", current_path=tmp_path / "foreign.png"))
    advanced = scope.advanced(outcomes)
    assert scope.operation_ids == ("one", "two")
    assert advanced.browser_kwargs() == {"operation_targets": ("inverse-one", "two"), "group_id": "batch-a"}
    assert advanced.paths == (tmp_path / "before.png", tmp_path / "after.png")
    held = advanced.advanced((replace(outcomes[0], operation_id="inverse-one", status="recovery_required"),))
    assert held.operation_ids == advanced.operation_ids and held.recovery_operation_id == "inverse-one"


def test_large_scope_uses_exact_group_without_truncation():
    result = {"organization_operation_ids": [f"op-{i}" for i in range(1001)]}
    with pytest.raises(ValueError, match="batch identity"):
        OrganizationHistoryScope.from_result(result)
    scope = OrganizationHistoryScope.from_result({**result, "organization_group_id": "exact-batch"})
    assert len(scope.operation_ids) == 1001
    assert scope.browser_kwargs() == {"operation_targets": (), "group_id": "exact-batch"}


@pytest.mark.parametrize("result", [{}, {"recycle_record_ids": ["recycle-1"]}, {"recovery_operation_id": "uncertain"}])
def test_no_success_never_becomes_global_history(result):
    scope = OrganizationHistoryScope.from_result(result)
    assert not scope.available
    with pytest.raises(ValueError, match="no completed"):
        scope.browser_kwargs()


def test_scope_refuses_relative_paths_and_invalid_operation_ids():
    with pytest.raises(ValueError):
        OrganizationHistoryScope.from_result({"organization_operation_ids": [""], "organization_group_id": "batch"})
    with pytest.raises(ValueError, match="paths"):
        OrganizationHistoryScope.from_result({"organization_operation_ids": ["op"], "organization_paths": ["relative.png"]})


def test_interrupted_add_receipt_reads_only_exact_verified_held_family(tmp_path):
    journal=OperationJournal(tmp_path / "operation_journal.jsonl")
    group="ingest-add-synthetic"
    operation_id=journal.begin("file_copy",metadata={"group_id":group})
    source=tmp_path / "source.png";target=tmp_path / "incoming.png"
    journal.append_change(operation_id,item="family",before={},after={"files":[
        {"source":str(source),"target":str(target),"sha256":"a"*64}]})
    scope=OrganizationHistoryScope(group,(),(),operation_id)
    receipt=read_interrupted_add_receipt(journal,scope)
    assert (receipt.operation_id,receipt.group_id,receipt.mode)==(operation_id,group,"copy")
    assert receipt.files==((source,target,"a"*64),)
    assert not source.exists() and not target.exists()
    with pytest.raises(ValueError,match="does not match"):
        read_interrupted_add_receipt(journal,replace(scope,group_id="ingest-add-other"))
    journal.finish(operation_id)
    with pytest.raises(ValueError,match="no longer held"):
        read_interrupted_add_receipt(journal,scope)


def test_interrupted_add_receipt_refuses_corrupt_snapshot(tmp_path):
    journal=OperationJournal(tmp_path / "operation_journal.jsonl")
    group="ingest-add-synthetic"
    operation_id=journal.begin("file_move",metadata={"group_id":group})
    journal.append_change(operation_id,item="family",before={},after={"files":[
        {"source":str(tmp_path/"source.png"),"target":str(tmp_path/"incoming.png"),"sha256":"b"*64}]})
    digest=journal.operations()[-1].changes[-1]["after"]
    snapshot=journal.snapshot_root/f"{digest}.json"
    snapshot.write_text("{}",encoding="utf-8")
    with pytest.raises(ValueError,match="cannot be verified"):
        read_interrupted_add_receipt(journal,OrganizationHistoryScope(group,(),(),operation_id))
