"""Synthetic Add Images batch intent and receipt-retention checks."""
from __future__ import annotations

from pathlib import Path
import os
import hashlib
from uuid import uuid4

import pytest

from core.edit_service import MoveHistoryService
from core.ingest_add_batch import AddBatchIntentStore
from core.ingest_import import IngestImportItem, IngestImportPlan


def _batch(tmp_path: Path):
    incoming = tmp_path / "incoming"
    destination = tmp_path / "ingest"
    incoming.mkdir()
    destination.mkdir()
    image = incoming / "synthetic.png"
    image.write_bytes(b"synthetic image")
    moves = MoveHistoryService(tmp_path / "history" / "moves.json", recover=False)
    transfer = moves.preview(image, destination, collision_policy="error",
                             preserve_source=True)
    plan = IngestImportPlan(destination, items=[
        IngestImportItem(image, destination, copy_plan=transfer),
    ])
    store = AddBatchIntentStore(moves.journal)
    group_id = "ingest-add-" + uuid4().hex
    parent_id = store.begin(plan, "copy", group_id)
    return moves, store, plan, group_id, parent_id


def test_intent_reads_exact_remaining_selection_and_survives_prune(tmp_path):
    moves, store, _plan, _group_id, parent_id = _batch(tmp_path)
    state = store.read(parent_id)
    assert (state.remaining, state.completed, state.held) == (1, 0, 0)
    assert state.source_root is None and not state.preserves_subfolders
    assert state.destination_profile_id == ""
    assert store.active() == (parent_id,)
    child = moves.journal.begin("file_copy", metadata={"batch_parent_id": parent_id})
    moves.journal.finish(child)
    # Normal history compaction must retain a live parent's snapshot and its
    # linked receipts even after more than the ordinary retention limit.
    for _ in range(55):
        other = moves.journal.begin("unrelated")
        moves.journal.finish(other)
    moves.journal.prune()
    assert child in {operation.id for operation in moves.journal.operations()}
    with pytest.raises(ValueError, match="unknown Add Images item"):
        store.read(parent_id)  # saved selection still loads; malformed child fails closed


def test_folder_scope_is_saved_with_remaining_batch(tmp_path):
    moves, store, plan, _group_id, _parent_id = _batch(tmp_path)
    moves.journal.finish(_parent_id, "cancelled")
    plan.source_root = plan.items[0].source.parent
    plan.preserves_subfolders = True
    parent_id = store.begin(plan, "copy", "ingest-add-" + uuid4().hex)
    state = store.read(parent_id)
    assert state.source_root == plan.source_root and state.preserves_subfolders


def test_child_receipt_establishes_completion_without_parent_counter(tmp_path):
    moves, store, plan, group_id, parent_id = _batch(tmp_path)
    initial = store.read(parent_id)
    item = initial.items[0]
    attempt = store.reserve(parent_id, item.item_id)
    assert store.read(parent_id).held == 1
    with pytest.raises(ValueError, match="needs exact recovery"):
        store.discard_remaining(parent_id, expected_remaining=())
    with pytest.raises(ValueError, match="held Add Images family"):
        store.reserve(parent_id, item.item_id)
    moves.copy(item.source, item.destination, preview=plan.items[0].copy_plan,
               collision_policy="error", group_id=group_id,
               batch_parent_id=parent_id, batch_item_id=item.item_id,
               batch_attempt_id=attempt.attempt_id,
               batch_item_fingerprint=item.fingerprint)
    state = store.read(parent_id)
    assert (state.remaining, state.completed, state.held) == (0, 1, 0)
    assert state.items[0].operation_id
    assert item.source.exists() and (item.destination / item.source.name).exists()
    moves.journal.finish(state.items[0].operation_id, result={
        "record": {"operation_id": state.items[0].operation_id,
                   "group_id": group_id, "files": []},
    })
    assert store.read(parent_id).held == 1


def test_fully_receipted_batch_can_close_without_replaying(tmp_path):
    moves, store, plan, group_id, parent_id = _batch(tmp_path)
    item = store.read(parent_id).items[0]
    with pytest.raises(ValueError, match="remaining or held"):
        store.close_complete(parent_id)
    attempt = store.reserve(parent_id, item.item_id)
    moves.copy(item.source, item.destination, preview=plan.items[0].copy_plan,
               collision_policy="error", group_id=group_id,
               batch_parent_id=parent_id, batch_item_id=item.item_id,
               batch_attempt_id=attempt.attempt_id,
               batch_item_fingerprint=item.fingerprint)
    closed = store.close_complete(parent_id)
    assert closed.completed == 1 and store.active() == ()
    assert item.source.exists() and (item.destination / item.source.name).exists()


def test_fresh_remaining_review_matches_exact_sealed_source_bytes(tmp_path):
    moves, store, plan, _group_id, parent_id = _batch(tmp_path)
    bound = store.matching_remaining_items(parent_id, plan)
    assert len(bound) == 1 and bound[0].source == plan.items[0].source
    source = plan.items[0].source
    original = source.read_bytes()
    assert dict(bound[0].copy_plan.expected_hashes)[str(source)] == hashlib.sha256(original).hexdigest()
    before = source.stat()
    source.write_bytes(b"changed   image")  # same size and timestamp as the sealed source
    os.utime(source, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert source.stat().st_size == len(original)
    with pytest.raises(ValueError, match="family changed"):
        store.matching_remaining_items(parent_id, plan)
    source.write_bytes(original)
    os.utime(source, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert store.matching_remaining_items(parent_id, plan)[0].source == source
    source.write_bytes(b"changed   image")
    os.utime(source, ns=(before.st_atime_ns, before.st_mtime_ns))
    with pytest.raises(RuntimeError, match="verified output identity"):
        moves.copy(source, plan.ingest_root, preview=bound[0].copy_plan,
                   collision_policy="error")
    assert not (plan.ingest_root / source.name).exists()


def test_completed_child_hash_must_match_sealed_family(tmp_path):
    moves, store, plan, group_id, parent_id = _batch(tmp_path)
    item = store.read(parent_id).items[0]
    attempt = store.reserve(parent_id, item.item_id)
    record = moves.copy(item.source, item.destination,
        preview=plan.items[0].copy_plan, collision_policy="error", group_id=group_id,
        batch_parent_id=parent_id, batch_item_id=item.item_id,
        batch_attempt_id=attempt.attempt_id,
        batch_item_fingerprint=item.fingerprint)
    files = [dict(row, sha256="0" * 64) for row in record.files]
    moves.journal.finish(record.operation_id, result={"record": {
        "operation_id": record.operation_id, "group_id": group_id, "files": files,
    }})
    state = store.read(parent_id)
    assert state.held == 1 and "differs from the saved file family" in state.items[0].reason


def test_remaining_review_refuses_missing_or_reordered_families(tmp_path):
    moves, store, plan, _group_id, parent_id = _batch(tmp_path)
    with pytest.raises(ValueError, match="changed or omitted"):
        store.matching_remaining_items(parent_id, IngestImportPlan(plan.ingest_root))
    plan.ingest_root = tmp_path / "other-ingest"
    with pytest.raises(ValueError, match="differs from the saved"):
        store.matching_remaining_items(parent_id, plan)


def test_sealing_can_stop_before_parent_publication(tmp_path):
    moves, store, plan, _group_id, parent_id = _batch(tmp_path)
    moves.journal.finish(parent_id, "cancelled")
    with pytest.raises(InterruptedError, match="before changing files"):
        store.begin(plan, "copy", "ingest-add-" + uuid4().hex,
                    should_cancel=lambda: True)
    assert store.active() == ()
    assert not list(plan.ingest_root.iterdir())


def test_discard_only_unattempted_selection_keeps_completed_files(tmp_path):
    moves, store, plan, group_id, parent_id = _batch(tmp_path)
    second = plan.items[0].source.parent / "later.png"
    second.write_bytes(b"later synthetic image")
    second_plan = moves.preview(second, plan.ingest_root, collision_policy="error",
                                preserve_source=True)
    # The first parent was sealed already; start a two-item selection instead.
    moves.journal.finish(parent_id, "cancelled")
    plan.items.append(IngestImportItem(second, plan.ingest_root, copy_plan=second_plan))
    parent_id = store.begin(plan, "copy", "ingest-add-" + uuid4().hex)
    first, remaining = store.read(parent_id).items
    attempt = store.reserve(parent_id, first.item_id)
    moves.copy(first.source, first.destination, preview=plan.items[0].copy_plan,
               collision_policy="error", group_id=attempt.group_id,
               batch_parent_id=parent_id, batch_item_id=first.item_id,
               batch_attempt_id=attempt.attempt_id,
               batch_item_fingerprint=first.fingerprint)
    with pytest.raises(ValueError, match="remainder changed"):
        store.discard_remaining(parent_id, expected_remaining=(first.item_id,))
    closed = store.discard_remaining(parent_id,
        expected_remaining=(remaining.item_id,))
    assert (closed.completed, closed.remaining, closed.held) == (1, 1, 0)
    assert store.active() == ()
    assert (plan.ingest_root / first.source.name).exists()
    assert second.exists() and not (plan.ingest_root / second.name).exists()


def test_reserved_attempt_without_receipt_holds_and_damaged_journal_fails_closed(tmp_path):
    moves, store, _plan, _group_id, parent_id = _batch(tmp_path)
    item = store.read(parent_id).items[0]
    moves.journal.append_checkpoint(parent_id, item=item.item_id, metadata={
        "phase": "attempt_reserved", "attempt_id": "attempt_" + uuid4().hex,
        "fingerprint": item.fingerprint,
    })
    state = store.read(parent_id)
    assert (state.remaining, state.completed, state.held) == (0, 0, 1)
    with moves.journal.path.open("ab") as handle:
        handle.write(b'{"broken":')
    before = moves.journal.path.read_bytes()
    with pytest.raises(ValueError, match="incomplete or too large"):
        store.read(parent_id)
    with pytest.raises(ValueError, match="incomplete or too large"):
        moves.journal.prune()
    assert moves.journal.path.read_bytes() == before
