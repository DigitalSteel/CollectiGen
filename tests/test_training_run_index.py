from dataclasses import replace
import json
from pathlib import Path

import pytest

from core import training_run_index as run_index


def _record(tmp_path, number=1, *, kind="execution", phase="prepared"):
    suffix = f"{number:032x}"
    return run_index.TrainingRunRecord(
        run_id=suffix,
        kind=kind,
        review_path=str(tmp_path / f"review-{number}.json"),
        review_sha256=f"{number:064x}",
        plan_fingerprint=f"{number + 10:064x}",
        destination=str(tmp_path / f"run-{number}"),
        registry_path=str(tmp_path / "registry.json") if kind == "execution" else "",
        registry_revision=f"{number + 20:064x}" if kind == "execution" else "",
        phase=phase,
    )


def _payload(records, *, next_sequence=None, **extra):
    values = []
    for sequence, record in enumerate(records, 1):
        values.append(replace(record, sequence=sequence).payload())
    result = {"schema_version": 1, "kind": "training_run_index",
        "next_sequence": next_sequence or len(values) + 1, "records": values}
    result.update(extra)
    return result


def test_constructor_performs_no_io(tmp_path):
    path = tmp_path / "missing" / "training-runs.json"
    index = run_index.TrainingRunIndex(path)
    assert index.path == path.absolute()
    assert not path.parent.exists()


def test_registered_result_is_bound_to_completed_execution_and_journal(tmp_path):
    path = tmp_path / "training-runs.json"
    index = run_index.TrainingRunIndex(path)
    record = _record(tmp_path)
    revision = index.register(record, run_index.ABSENT_REVISION)
    tip = "c" * 64
    result = run_index.RegisteredTrainingResult("sha256:" + "b" * 64, "a" * 64, tip)
    with pytest.raises(run_index.TrainingRunIndexError):
        index.update_phase(record.run_id, "registration_required", revision,
                           latest_journal_tip=tip, registered_result=result)
    completed = index.update_phase(record.run_id, "completed", revision,
                                   latest_journal_tip=tip, registered_result=result)
    reopened = run_index.TrainingRunIndex(path)
    (saved,), saved_revision = reopened.snapshot()
    assert (saved.registered_result, saved.latest_journal_tip) == (result, tip)
    assert saved_revision == completed
    payload = saved.payload()
    assert payload["registered_result"] == {
        "resource_id": result.resource_id, "receipt_sha256": result.receipt_sha256, "journal_tip": tip}
    payload["registered_result"] = [result.receipt_sha256, result.resource_id]
    assert run_index.TrainingRunRecord.from_dict(payload) == saved
    old_payload = json.loads(path.read_bytes())
    old_payload["records"][0] = payload
    path.write_bytes(run_index._canonical(old_payload))
    assert reopened.snapshot()[0] == (saved,)
    completed = reopened.update_phase(record.run_id, "completed", reopened.snapshot()[1],
                                      latest_journal_tip=tip, registered_result=result)
    assert type(json.loads(path.read_bytes())["records"][0]["registered_result"]) is dict
    assert reopened.update_phase(record.run_id, "completed", completed,
                                 latest_journal_tip=tip, registered_result=result) == completed
    before = path.read_bytes()
    with pytest.raises(run_index.TrainingRunIndexError, match="identity changed"):
        reopened.update_phase(record.run_id, "completed", completed,
                              latest_journal_tip="d" * 64, registered_result=result)
    with pytest.raises(run_index.TrainingRunIndexError, match="identity changed"):
        reopened.update_phase(record.run_id, "completed", completed, latest_journal_tip="d" * 64)
    assert path.read_bytes() == before
    assert not reopened.pending.exists()
    assert reopened.snapshot() == ((saved,), completed)


def test_stored_journal_mismatch_explains_recovery_without_rewriting_index(tmp_path):
    path = tmp_path / "training-runs.json"
    index = run_index.TrainingRunIndex(path)
    record = _record(tmp_path)
    revision = index.register(record, run_index.ABSENT_REVISION)
    tip = "c" * 64
    result = run_index.RegisteredTrainingResult("sha256:" + "b" * 64, "a" * 64, tip)
    index.update_phase(record.run_id, "completed", revision, latest_journal_tip=tip, registered_result=result)
    payload = json.loads(path.read_bytes())
    payload["records"][0]["latest_journal_tip"] = "d" * 64
    saved = run_index._canonical(payload)
    path.write_bytes(saved)

    with pytest.raises(run_index.TrainingRunIndexError, match="verified backup for this profile"):
        index.snapshot()

    assert path.read_bytes() == saved
    assert not index.pending.exists()


def test_scoped_history_verifies_only_the_selected_receipt_bytes(tmp_path, monkeypatch):
    from hashlib import sha256

    root = tmp_path / "manager-training"
    index = run_index.TrainingRunIndex(root / "training-runs.json")
    record = _record(root)
    raw = b'{"untrusted_path":"do not open"}'
    revision = index.register(replace(record, review_sha256=sha256(raw).hexdigest()),
                              run_index.ABSENT_REVISION)
    (selected,), _ = index.snapshot()
    receipt = Path(selected.review_path)
    receipt.write_bytes(raw)
    history = run_index.ScopedTrainingHistory(root)
    assert history.verify_selected(selected, revision) == selected
    receipt.write_bytes(b"changed")
    with pytest.raises(run_index.TrainingRunIndexError, match="changed or is unavailable"):
        history.verify_selected(selected, revision)

    original = run_index._read_optional

    def forbid_receipt_read(path, **kwargs):
        assert path != receipt
        return original(path, **kwargs)

    monkeypatch.setattr(run_index, "_read_optional", forbid_receipt_read)
    with pytest.raises(run_index.TrainingRunIndexError, match="Refresh"):
        history.verify_selected(selected, run_index.ABSENT_REVISION)
    monkeypatch.setattr(run_index, "_redirected", lambda path: path == root)
    with pytest.raises(run_index.TrainingRunIndexError, match="redirected"):
        history.verify_selected(selected, revision)


@pytest.mark.parametrize("field", ["review_path", "destination", "registry_path"])
def test_scoped_history_rejects_foreign_paths_before_inspecting_them(tmp_path, monkeypatch, field):
    root = tmp_path / "manager-training"
    history = run_index.ScopedTrainingHistory(root)
    assert not history.page().records and not root.exists()
    index = run_index.TrainingRunIndex(root / "training-runs.json")
    revision = index.register(_record(root), run_index.ABSENT_REVISION)
    assert history.page().records == history.snapshot()[0]
    foreign = tmp_path / "foreign"
    index.register(replace(_record(root, 2), **{field: str(foreign)}), revision)
    original = run_index._assert_unredirected

    def reject_foreign_inspection(path):
        assert path != foreign
        original(path)

    monkeypatch.setattr(run_index, "_assert_unredirected", reject_foreign_inspection)
    with pytest.raises(run_index.TrainingRunIndexError, match="outside"):
        history.page()
    with pytest.raises(run_index.TrainingRunIndexError, match="outside"):
        history.snapshot()


def test_execution_pointer_is_durable_before_caller_invokes_launch(tmp_path):
    index = run_index.TrainingRunIndex(tmp_path / "state/training-runs.json")
    record = _record(tmp_path)
    revision = index.register(record, run_index.ABSENT_REVISION)
    launched = []

    def synthetic_launch():
        records, current = index.snapshot()
        assert current == revision
        assert records == (replace(record, sequence=1),)
        launched.append(True)

    synthetic_launch()
    assert launched == [True]


def test_failed_registration_never_reaches_caller_launch(tmp_path, monkeypatch):
    index = run_index.TrainingRunIndex(tmp_path / "state/training-runs.json")
    original = run_index.atomic_verified_bytes
    def fail_target(path, raw, *, label):
        if Path(path) == index.path:
            raise OSError("synthetic publication failure")
        return original(path, raw, label=label)
    monkeypatch.setattr(run_index, "atomic_verified_bytes", fail_target)
    launched = False
    with pytest.raises(OSError, match="publication failure"):
        index.register(_record(tmp_path), run_index.ABSENT_REVISION)
        launched = True
    assert launched is False
    with pytest.raises(run_index.TrainingRunIndexRecoveryRequired):
        index.snapshot()


def test_readiness_pointer_cannot_claim_registry_authority(tmp_path):
    readiness = _record(tmp_path, kind="readiness")
    readiness.validate()
    with pytest.raises(run_index.TrainingRunIndexError, match="cannot claim"):
        replace(readiness, registry_path=str(tmp_path / "registry.json"),
            registry_revision="a" * 64).validate()


def test_phase_and_latest_tip_update_atomically_with_stale_guard(tmp_path):
    index = run_index.TrainingRunIndex(tmp_path / "training-runs.json")
    first = index.register(_record(tmp_path), run_index.ABSENT_REVISION)
    tip = "d" * 64
    second = index.update_phase(f"{1:032x}", "running", first,
        latest_journal_tip=tip)
    current, revision = index.snapshot()
    assert revision == second
    assert current[0].phase == "running" and current[0].latest_journal_tip == tip
    with pytest.raises(run_index.TrainingRunIndexError, match="changed after review"):
        index.update_phase(f"{1:032x}", "stopping", first)


def test_paged_snapshot_is_newest_first_and_strictly_bounded(tmp_path):
    index = run_index.TrainingRunIndex(tmp_path / "training-runs.json")
    revision = run_index.ABSENT_REVISION
    for number in range(1, 6):
        revision = index.register(_record(tmp_path, number), revision)
    first = index.page(offset=0, limit=2)
    second = index.page(offset=2, limit=2)
    last = index.page(offset=4, limit=2)
    assert [item.run_id for item in first.records] == [f"{5:032x}", f"{4:032x}"]
    assert first.total == 5 and first.next_offset == 2
    assert [item.run_id for item in second.records] == [f"{3:032x}", f"{2:032x}"]
    assert last.next_offset is None and last.records[0].run_id == f"{1:032x}"
    with pytest.raises(run_index.TrainingRunIndexError, match="bounded"):
        index.page(limit=run_index.MAX_PAGE_SIZE + 1)


def test_record_bound_holds_without_replacing_existing_index(tmp_path, monkeypatch):
    index = run_index.TrainingRunIndex(tmp_path / "training-runs.json")
    monkeypatch.setattr(run_index, "MAX_RECORDS", 2)
    revision = index.register(_record(tmp_path, 1), run_index.ABSENT_REVISION)
    revision = index.register(_record(tmp_path, 2), revision)
    with pytest.raises(run_index.TrainingRunIndexError, match="record bound"):
        index.register(_record(tmp_path, 3), revision)
    assert len(index.snapshot()[0]) == 2


def test_unknown_forward_fields_survive_phase_update(tmp_path):
    path = tmp_path / "training-runs.json"
    record = replace(_record(tmp_path), sequence=1).payload()
    record["future_receipt"] = {"version": 2, "members": ["a", "b"]}
    payload = {"schema_version": 1, "kind": "training_run_index", "next_sequence": 2,
        "records": [record], "future_index_policy": {"keep": True}}
    path.write_bytes(run_index._canonical(payload))
    index = run_index.TrainingRunIndex(path)
    records, revision = index.snapshot()
    assert records[0].payload()["future_receipt"] == record["future_receipt"]
    index.update_phase(records[0].run_id, "running", revision)
    saved = json.loads(path.read_bytes())
    assert saved["future_index_policy"] == {"keep": True}
    assert saved["records"][0]["future_receipt"] == record["future_receipt"]


@pytest.mark.parametrize("fault", ["schema", "duplicate", "run_id", "review_sha"])
def test_unsupported_schema_duplicate_and_tampered_ids_fail_closed(tmp_path, fault):
    path = tmp_path / "training-runs.json"
    payload = _payload([_record(tmp_path)])
    if fault == "schema":
        payload["schema_version"] = 2
    elif fault == "duplicate":
        payload["records"].append(dict(payload["records"][0], sequence=2))
        payload["next_sequence"] = 3
    elif fault == "run_id":
        payload["records"][0]["run_id"] = "not-a-run"
    else:
        payload["records"][0]["review_sha256"] = "claimed"
    path.write_bytes(run_index._canonical(payload))
    with pytest.raises(run_index.TrainingRunIndexError):
        run_index.TrainingRunIndex(path).snapshot()


def test_interrupted_write_recovers_forward_from_exact_retained_evidence(tmp_path, monkeypatch):
    index = run_index.TrainingRunIndex(tmp_path / "state/training-runs.json")
    original = run_index.atomic_verified_bytes
    failed = False
    def interrupt(path, raw, *, label):
        nonlocal failed
        if Path(path) == index.path and not failed:
            failed = True
            raise OSError("synthetic interruption")
        return original(path, raw, label=label)
    monkeypatch.setattr(run_index, "atomic_verified_bytes", interrupt)
    with pytest.raises(OSError, match="interruption"):
        index.register(_record(tmp_path), run_index.ABSENT_REVISION)
    recovery = next(index.recovery_root.iterdir())
    assert {path.name for path in recovery.iterdir()} == {"before.bin", "after.json", "receipt.json"}

    monkeypatch.setattr(run_index, "atomic_verified_bytes", original)
    revision = index.recover()
    records, current = index.snapshot()
    assert current == revision and records[0].run_id == f"{1:032x}"
    assert not recovery.exists()


def test_post_commit_recovery_cleanup_failure_does_not_report_pointer_failure(tmp_path, monkeypatch):
    index = run_index.TrainingRunIndex(tmp_path / "state/training-runs.json")
    monkeypatch.setattr(run_index.TrainingRunIndex, "_remove_recovery", staticmethod(
        lambda _path: (_ for _ in ()).throw(OSError("synthetic cleanup failure"))))
    revision = index.register(_record(tmp_path), run_index.ABSENT_REVISION)
    records, current = index.snapshot()
    assert current == revision and records[0].run_id == f"{1:032x}"
    assert not index.pending.exists()
    assert len(tuple(index.recovery_root.iterdir())) == 1


def test_changed_recovery_evidence_never_replaces_index(tmp_path, monkeypatch):
    index = run_index.TrainingRunIndex(tmp_path / "state/training-runs.json")
    original = run_index.atomic_verified_bytes
    def interrupt(path, raw, *, label):
        if Path(path) == index.path:
            raise OSError("synthetic interruption")
        return original(path, raw, label=label)
    monkeypatch.setattr(run_index, "atomic_verified_bytes", interrupt)
    with pytest.raises(OSError):
        index.register(_record(tmp_path), run_index.ABSENT_REVISION)
    proposal = next(index.recovery_root.glob("*/after.json"))
    proposal.write_bytes(proposal.read_bytes() + b" ")
    monkeypatch.setattr(run_index, "atomic_verified_bytes", original)
    with pytest.raises(run_index.TrainingRunIndexRecoveryRequired, match="evidence changed"):
        index.recover()
    assert not index.path.exists()


def test_forget_removes_only_pointer_and_never_touches_run_or_review(tmp_path):
    destination = tmp_path / "run-1"
    destination.mkdir()
    marker = destination / "checkpoint.bin"
    marker.write_bytes(b"keep")
    review = tmp_path / "review-1.json"
    review.write_bytes(b"keep review")
    index = run_index.TrainingRunIndex(tmp_path / "state/training-runs.json")
    record = replace(_record(tmp_path), destination=str(destination), review_path=str(review))
    revision = index.register(record, run_index.ABSENT_REVISION)
    final = index.forget(record.run_id, revision)
    assert index.snapshot() == ((), final)
    assert marker.read_bytes() == b"keep" and review.read_bytes() == b"keep review"


def test_snapshot_and_paging_do_not_discover_output_directories(tmp_path, monkeypatch):
    path = tmp_path / "training-runs.json"
    path.write_bytes(run_index._canonical(_payload([_record(tmp_path)])))
    monkeypatch.setattr(run_index.os, "scandir",
        lambda *_args, **_kwargs: pytest.fail("index reads must not enumerate directories"))
    index = run_index.TrainingRunIndex(path)
    assert index.snapshot()[0][0].destination == str(tmp_path / "run-1")
    assert index.page(limit=1).total == 1


def test_invalid_phase_or_tip_is_rejected_before_index_write(tmp_path):
    index = run_index.TrainingRunIndex(tmp_path / "training-runs.json")
    revision = index.register(_record(tmp_path), run_index.ABSENT_REVISION)
    with pytest.raises(run_index.TrainingRunIndexError, match="phase"):
        index.update_phase(f"{1:032x}", "mystery", revision)
    with pytest.raises(run_index.TrainingRunIndexError, match="journal"):
        index.update_phase(f"{1:032x}", "running", revision, latest_journal_tip="bad")
