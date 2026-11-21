"""Private native execution/reconciliation, not a visible Remove Everywhere journey."""
from types import SimpleNamespace
import json

import pytest

from core.history_versions import HistoryEntityRef, HistoryError
from core.image_record import ImageRecord
from core.tag_removal_continuation import RemovalContinuationStore
from core.tag_removal_execution import RemovalChildExecutor
from test_history_workflow import capture_rig
from test_history_tag_removal import removal


def prepared(t):
    descriptor = t.rig.configuration.resolve(path=t.rig.images[0])
    store = RemovalContinuationStore(t.rig.configuration, descriptor, t.rig.images[0])
    shard = store.prepare(t.rig.images, [t.target.id], "a" * 64)
    child = store.load(shard)["intent"]["children"][0]["operation_id"]
    executor = RemovalChildExecutor(store, t.service)
    preview = t.service.preview(t.rig.images, [t.target.id])
    return SimpleNamespace(store=store, shard=shard, child=child, executor=executor, preview=preview)


def snapshots(t):
    return {image: image.with_suffix(".tags.json").read_bytes() for image in t.rig.images}


def test_exact_child_executes_native_saves_and_reopens_without_second_apply(removal, monkeypatch):
    t = removal; p = prepared(t)
    reference, outcome, result = p.executor.execute(p.shard, p.child, p.preview)
    assert result.complete and result.changed == 3 and not result.operation_id
    assert result.history_operation_id == p.child
    assert p.store.verify_child_outcome(outcome, t.service) == t.rig.images
    assert p.executor.open_selected(p.shard, p.child) == reference
    before = snapshots(t)
    monkeypatch.setattr(t.service, "apply", lambda *a, **k: pytest.fail("reconciliation replayed image writes"))
    assert p.executor.reconcile(reference) == outcome
    with pytest.raises(HistoryError, match="already exists"):
        p.executor.execute(p.shard, p.child, p.preview)
    assert snapshots(t) == before and t.target.id in t.knowledge.tags
    for image in t.rig.images:
        assert image.read_bytes() == b"image bytes"
        assert image.with_suffix(".txt").read_text() == "blue eyes, smile"
        assert ImageRecord(image).annotation.source["raw_test_evidence"]["observed"] == "blue eyes"


def lose_outcome(p, monkeypatch):
    publish = p.store.record_child_outcome
    monkeypatch.setattr(p.store, "record_child_outcome", lambda *a, **k: (_ for _ in ()).throw(OSError("synthetic outcome publication failure")))
    return publish


def test_lost_outcome_reconstructs_actual_saves_without_another_history_version(removal, monkeypatch):
    t = removal; p = prepared(t)
    publish = lose_outcome(p, monkeypatch)
    with pytest.raises(OSError): p.executor.execute(p.shard, p.child, p.preview)
    reference = p.executor.open_selected(p.shard, p.child)
    heads = {image: p.store.store.current_head(HistoryEntityRef(**member["entity"]))
        for image, member in zip(t.rig.images, p.executor.load(reference)["members"])}
    journal = p.store.store.journal.path.read_bytes()
    monkeypatch.setattr(p.store, "record_child_outcome", publish)
    monkeypatch.setattr(t.service, "apply", lambda *a, **k: pytest.fail("lost outcome replayed"))
    outcome = p.executor.reconcile(reference)
    assert all(item["status"] == "changed" for item in p.store.load_child_outcome(outcome)["items"])
    assert [item["evidence"]["committed_version_id"] for item in p.store.load_child_outcome(outcome)["items"]] == [head.version_id for head in heads.values()]
    assert p.store.store.journal.path.read_bytes() == journal


def test_preexisting_absence_retains_no_fabricated_commit(removal):
    t = removal
    image = t.rig.images[0]
    record = ImageRecord(image); record.annotation.sdxl_tags = [t.other.display]
    record.annotation.global_tags = {}
    record.annotation.tag_identities = {t.other.display: t.other.id}
    record.save_sidecar(force=True, knowledge=t.knowledge)
    p = prepared(t)
    reference, outcome, result = p.executor.execute(p.shard, p.child, p.preview)
    first = p.store.load_child_outcome(outcome)["items"][0]
    assert first["status"] == "already_absent" and first["evidence"]["committed_version_id"] == ""
    assert result.changed == 2 and p.executor.reconcile(reference) == outcome


def test_cancelled_child_retains_completed_members_and_deliberate_remaining_work(removal, monkeypatch):
    t = removal; p = prepared(t); cancelled = [False]
    reference, outcome, result = p.executor.execute(p.shard, p.child, p.preview,
        cancelled=lambda: cancelled[0], progress=lambda *a: cancelled.__setitem__(0, True))
    assert result.cancelled and [item.status for item in result.items] == ["changed", "not_processed", "not_processed"]
    monkeypatch.setattr(t.service, "apply", lambda *a, **k: pytest.fail("cancelled attempt resumed"))
    assert p.executor.reconcile(reference) == outcome
    assert "blue eyes" in ImageRecord(t.rig.images[1]).annotation.all_structured_tags()
    with pytest.raises(HistoryError, match="did not complete"):
        p.store.verify_child_outcome(outcome, t.service)


@pytest.mark.parametrize("change", ["order", "target", "stale", "foreign_child"])
def test_unreviewed_or_changed_membership_never_writes_images(removal, change):
    t = removal; p = prepared(t); before = snapshots(t)
    child = p.child
    if change == "order": p.preview.items.reverse()
    elif change == "target": p.preview.targets = ()
    elif change == "foreign_child": child = "b" * 32
    else:
        record = ImageRecord(t.rig.images[0]); record.annotation.plain_language = ["new draft"]
        record.save_sidecar(force=True, knowledge=t.knowledge); before = snapshots(t)
    with pytest.raises(HistoryError): p.executor.execute(p.shard, child, p.preview)
    assert snapshots(t) == before


@pytest.mark.parametrize("change", ["later_edit", "pending", "baseline_only", "reserved_only", "damaged_claim"])
def test_ambiguous_reopening_holds_without_replay(removal, monkeypatch, change):
    from core.history_versions import HistoryEntityRef
    t = removal; p = prepared(t)
    publish = lose_outcome(p, monkeypatch)
    if change in {"baseline_only", "reserved_only"}:
        if change == "reserved_only":
            monkeypatch.setattr("core.history_workflow.HistoryCaptureOperation.context_for", lambda *a: (_ for _ in ()).throw(HistoryError("synthetic admission interruption")))
        else:
            def baseline(preview, *, history_operation, **kw):
                context = history_operation.context_for(t.rig.images[0])
                raw = t.rig.images[0].with_suffix(".tags.json").read_bytes()
                context.store.prepare(context.entity, raw, raw + b" ", operation_id=p.child, operation_kind="image_tag_removal")
                assert not context.store.has_pending(context.entity)
                assert context.store.current_head(context.entity).origin == "baseline"
                raise OSError("synthetic baseline-only interruption")
            monkeypatch.setattr(t.service, "apply", baseline)
    with pytest.raises((OSError, HistoryError)): p.executor.execute(p.shard, p.child, p.preview)
    monkeypatch.setattr(p.store, "record_child_outcome", publish)
    before = snapshots(t)
    if change == "reserved_only":
        with pytest.raises(HistoryError): p.executor.open_selected(p.shard, p.child)
    else:
        reference = p.executor.open_selected(p.shard, p.child)
        member = p.executor.load(reference)["members"][0]
        if change == "later_edit":
            record = ImageRecord(t.rig.images[0]); record.annotation.plain_language = ["later description"]
            record.save_sidecar(force=True, knowledge=t.knowledge); before = snapshots(t)
        elif change == "pending":
            entity = HistoryEntityRef(**member["entity"])
            raw = t.rig.images[0].with_suffix(".tags.json").read_bytes()
            after = json.loads(raw); after["synthetic_future_field"] = "different"
            assert p.store.store.prepare(entity, raw, json.dumps(after).encode("utf-8"),
                operation_id="c" * 32, operation_kind="manual_edit") is not None
        elif change == "damaged_claim":
            _, path = p.executor._paths(p.shard, p.child)
            value = json.loads(path.read_bytes()); value["future"] = True
            path.write_text(json.dumps(value), encoding="utf-8")
        with pytest.raises(HistoryError): p.executor.reconcile(reference)
    assert snapshots(t) == before and t.target.id in t.knowledge.tags


def test_retained_complete_outcome_still_checks_current_image_authority(removal):
    t = removal; p = prepared(t)
    reference, outcome, _ = p.executor.execute(p.shard, p.child, p.preview)
    record = ImageRecord(t.rig.images[0]); record.annotation.plain_language = ["a later review"]
    record.save_sidecar(force=True, knowledge=t.knowledge)
    before = snapshots(t)
    with pytest.raises(HistoryError, match="changed after removal"):
        p.executor.reconcile(reference)
    assert snapshots(t) == before
    assert p.store.load_child_outcome(outcome)["items"][0]["status"] == "changed"


def test_lost_cancelled_outcome_preserves_commit_and_unfinished_members(removal, monkeypatch):
    t = removal; p = prepared(t); cancelled = [False]
    publish = lose_outcome(p, monkeypatch)
    with pytest.raises(OSError):
        p.executor.execute(p.shard, p.child, p.preview, cancelled=lambda: cancelled[0],
            progress=lambda *a: cancelled.__setitem__(0, True))
    reference = p.executor.open_selected(p.shard, p.child)
    monkeypatch.setattr(p.store, "record_child_outcome", publish)
    before = snapshots(t)
    outcome = p.executor.reconcile(reference)
    assert [row["status"] for row in p.store.load_child_outcome(outcome)["items"]] == ["changed", "not_processed", "not_processed"]
    assert snapshots(t) == before


def test_execution_owns_the_review_snapshot_after_admission(removal, monkeypatch):
    from core.image_tag_removal import ImageTagRemovalTarget
    t = removal; p = prepared(t)
    publish = p.store._publish
    def mutate_caller(path, payload):
        publish(path, payload)
        if path.name == "execution-admitted.json":
            p.preview.targets = (ImageTagRemovalTarget(t.other.id, t.other.display),)
            p.preview.items.reverse()
    monkeypatch.setattr(p.store, "_publish", mutate_caller)
    _, outcome, result = p.executor.execute(p.shard, p.child, p.preview)
    assert result.complete
    assert [item.image for item in result.items] == list(t.rig.images)
    assert p.store.verify_child_outcome(outcome, t.service) == t.rig.images
    for image in t.rig.images:
        assert ImageRecord(image).annotation.all_structured_tags() == [t.other.display]


def test_lost_outcome_observation_refuses_a_mid_read_record_change(removal, monkeypatch):
    t = removal; p = prepared(t)
    publish = lose_outcome(p, monkeypatch)
    with pytest.raises(OSError): p.executor.execute(p.shard, p.child, p.preview)
    reference = p.executor.open_selected(p.shard, p.child)
    monkeypatch.setattr(p.store, "record_child_outcome", publish)
    values = t.service._target_values
    changed = [False]
    def edit_during_read(record, targets):
        result = values(record, targets)
        if not changed[0]:
            changed[0] = True
            newer = ImageRecord(record.image_path)
            newer.annotation.plain_language = ["external edit during observation"]
            newer.save_sidecar(force=True, knowledge=t.knowledge)
        return result
    monkeypatch.setattr(t.service, "_target_values", edit_during_read)
    with pytest.raises(HistoryError, match="during saved-outcome"):
        p.executor.reconcile(reference)
    path = p.store._outcome_path(p.shard, p.child, reference.attempt_id)
    assert not path.exists()
    assert ImageRecord(t.rig.images[0]).annotation.plain_language == ["external edit during observation"]


@pytest.mark.parametrize("external_before_edit", [False, True])
def test_lost_outcome_qualifies_existing_head_or_observed_current_parent(removal, monkeypatch, external_before_edit):
    t = removal
    for image in t.rig.images:
        record = ImageRecord(image, history_context=t.operation.context_for(image))
        record.annotation.plain_language = ["earlier reviewed description"]
        record.save_sidecar(force=True, knowledge=t.knowledge)
        if external_before_edit:
            record = ImageRecord(image); record.annotation.plain_language = ["changed before removal review"]
            record.save_sidecar(force=True, knowledge=t.knowledge)
    p = prepared(t); publish = lose_outcome(p, monkeypatch)
    with pytest.raises(OSError): p.executor.execute(p.shard, p.child, p.preview)
    reference = p.executor.open_selected(p.shard, p.child)
    monkeypatch.setattr(p.store, "record_child_outcome", publish)
    before = snapshots(t)
    outcome = p.executor.reconcile(reference)
    assert p.store.verify_child_outcome(outcome, t.service) == t.rig.images
    assert snapshots(t) == before


def test_1001_member_parent_executes_only_its_selected_bounded_child(removal):
    t = removal
    descriptor = t.rig.configuration.resolve(path=t.rig.images[0])
    store = RemovalContinuationStore(t.rig.configuration, descriptor, t.rig.images[0])
    members = [t.rig.images[0], *(t.rig.images[0].parent / f"unattempted-{i}.png" for i in range(999)), t.rig.images[1]]
    shard = store.prepare(members, [t.target.id], "a" * 64)
    children = store.load(shard)["intent"]["children"]
    assert [len(child["locators"]) for child in children] == [1000, 1]
    before = t.rig.images[0].with_suffix(".tags.json").read_bytes()
    executor = RemovalChildExecutor(store, t.service)
    reference, outcome, result = executor.execute(shard, children[1]["operation_id"],
        t.service.preview([t.rig.images[1]], [t.target.id]))
    assert result.complete and result.changed == 1
    assert store.verify_child_outcome(outcome, t.service) == (t.rig.images[1],)
    assert t.rig.images[0].with_suffix(".tags.json").read_bytes() == before
    assert not executor._paths(shard, children[0]["operation_id"])[0].exists()
    assert t.target.id in t.knowledge.tags
