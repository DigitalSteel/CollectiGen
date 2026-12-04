from __future__ import annotations

from dataclasses import replace
import json
from pathlib import Path
import sqlite3
import multiprocessing

import pytest

from core.history_versions import (
    HistoryError, HistoryIndexPending, HistoryScope, HistoryStore, MAX_SNAPSHOT_BYTES,
)
from core.image_knowledge_history import ImageKnowledgeHistory
from core.image_record import ImageRecord
from core.operation_journal import OperationJournal


def setup_history(tmp_path):
    library = tmp_path / "library"
    library.mkdir()
    scope = HistoryScope("synthetic-zone", "synthetic-library", tmp_path, library, tmp_path / "history")
    return HistoryStore(scope)


def saved(store, name="image.png", text="initial"):
    image = store.scope.library_root / name
    image.write_bytes(b"synthetic image, not private content")
    context = ImageKnowledgeHistory(store).context(image)
    record = ImageRecord(image, history_context=context)
    record.annotation.plain_language = [text]
    record.modified = True
    record.save_sidecar()
    return record, context.entity


def test_exact_operation_metadata_pages_and_corrupt_cache(tmp_path):
    store = setup_history(tmp_path)
    rec, entity = saved(store)
    service = ImageKnowledgeHistory(store)
    for operation in ("selected", "other", "selected", "other", "selected"):
        rec.history_context = service.context(rec.image_path, operation_id=operation)
        rec.annotation.plain_language.append(operation)
        rec.save_sidecar(force=True)
    page = store.query(entity, operation_id="selected", limit=2)
    assert len(page.versions) == 2 and page.next_cursor
    assert all(version.operation_id == "selected" for version in page.versions)
    tail = store.query(entity, operation_id="selected", cursor=page.next_cursor, limit=2)
    assert len(tail.versions) == 1 and tail.next_cursor is None
    assert not store.query(entity, operation_id="absent").versions
    with sqlite3.connect(store.index_path) as db:
        db.execute("UPDATE events SET operation='selected' WHERE kind='version' AND operation='other'")
    with pytest.raises(HistoryError, match="cache operation"):
        store.query(entity, operation_id="selected")


def test_old_metadata_cache_rebuilds_bounded_operation_index(tmp_path):
    store = setup_history(tmp_path)
    _, entity = saved(store)
    expected = store.query(entity).versions
    with sqlite3.connect(store.index_path) as db:
        db.execute("DROP INDEX operation_events")
        db.execute("ALTER TABLE events DROP COLUMN operation")
    assert not store.refresh_index(max_events=1)
    assert store.refresh_index(max_events=100)
    assert store.query(entity, operation_id=expected[0].operation_id).versions == expected


def test_snapshot_exact_bytes_presence_and_no_auto_prune(tmp_path):
    store = setup_history(tmp_path)
    record, entity = saved(store)
    raw = b'{ "future" : null, "generator": "raw\\nvalue" }\n'
    digest = store.snapshot(entity, raw)
    assert store.payload(entity, digest) == raw
    absent = store.snapshot(entity, None)
    assert store.payload(entity, absent) is None
    for n in range(52):
        record.annotation.plain_language = [f"saved {n}"]
        record.modified = True
        record.save_sidecar()
    assert store.journal.prune() == {"operations_removed": 0, "snapshots_removed": 0}
    assert len(store.query(entity, limit=100).versions) == 54
    assert store.payload(entity, digest) == raw


def test_legacy_retention_is_unchanged(tmp_path):
    journal = OperationJournal(tmp_path / "legacy.jsonl", retention=1)
    for value in (1, 2):
        op = journal.begin("test")
        journal.append_change(op, item="synthetic", before=value, after=value+1)
        journal.finish(op)
    assert journal.prune()["operations_removed"] == 1
    assert len(journal.operations()) == 1


def test_scope_rejects_paths_before_any_payload_read(tmp_path, monkeypatch):
    store = setup_history(tmp_path)
    _, entity = saved(store)
    calls = []
    monkeypatch.setattr(store.journal, "load_verified_snapshot", lambda *a, **k: calls.append(a))
    with pytest.raises(HistoryError):
        store.payload(replace(entity, scope_key="other-zone"), "0" * 64)
    with pytest.raises(HistoryError):
        store.payload(replace(entity, locator="../outside.png"), "0" * 64)
    assert calls == []
    with pytest.raises(HistoryError):
        HistoryScope("zone", "lib", tmp_path / "library", tmp_path / "library", tmp_path / "outside")


def test_foreign_digest_is_rejected_before_payload_read(tmp_path, monkeypatch):
    store = setup_history(tmp_path)
    _, entity = saved(store)
    _, other = saved(store, "other.png")
    foreign = store.query(other).versions[0].snapshot
    monkeypatch.setattr(store.journal, "load_verified_snapshot", lambda *a, **k: pytest.fail("foreign blob was read"))
    with pytest.raises(HistoryError, match="authority"):
        store.payload(entity, foreign)


@pytest.mark.parametrize("digest", ["../secret", "A"*64, "1"*63, "x"*64])
def test_snapshot_reference_validation_precedes_file_open(tmp_path, monkeypatch, digest):
    journal = OperationJournal(tmp_path / "history.jsonl", durable_history=True)
    monkeypatch.setattr(Path, "open", lambda *a, **k: pytest.fail("invalid digest opened a file"))
    with pytest.raises(ValueError):
        journal.load_verified_snapshot(digest, max_bytes=20)


def test_corrupt_oversize_and_foreign_snapshots_are_held(tmp_path):
    store = setup_history(tmp_path)
    _, entity = saved(store)
    digest = store.snapshot(entity, b"exact")
    path = store.journal.snapshot_root / f"{digest}.json"
    path.write_bytes(b"{}\n")
    with pytest.raises(HistoryError, match="integrity"):
        store.payload(entity, digest)
    with pytest.raises(ValueError, match="integrity"):
        store.snapshot(entity, b"exact")
    path.write_bytes(b"x" * (MAX_SNAPSHOT_BYTES + 1))
    with pytest.raises(HistoryError, match="size"):
        store.payload(entity, digest)
    _, other = saved(store, "other.png")
    foreign = store.snapshot(other, b"other payload")
    with pytest.raises(HistoryError, match="authority"):
        store.payload(entity, foreign)


def test_equal_bytes_do_not_merge_entities_and_replaced_sources_are_held(tmp_path):
    store = setup_history(tmp_path)
    record, one = saved(store, "one.png")
    _, two = saved(store, "two.png")
    assert one.entity_id != two.entity_id
    record.image_path.write_bytes(b"changed image source")
    with pytest.raises(HistoryError, match="identity"):
        store.bind(record.image_path)
    with pytest.raises(HistoryError, match="identity"):
        store.query(one)


def test_paging_restart_and_disposable_index_never_load_payloads(tmp_path, monkeypatch):
    store = setup_history(tmp_path)
    record, entity = saved(store)
    for n in range(6):
        record.annotation.plain_language = [str(n)]
        record.save_sidecar(force=True)
    expected = store.query(entity, limit=100).versions
    store.index_path.unlink()
    reopened = HistoryStore(store.scope)
    monkeypatch.setattr(reopened.journal, "load_verified_snapshot", lambda *a, **k: pytest.fail("query loaded payload"))
    assert reopened.refresh_index(max_events=2) is False
    while not reopened.refresh_index(max_events=2):
        pass
    first = reopened.query(entity, limit=3)
    second = reopened.query(entity, cursor=first.next_cursor, limit=100)
    assert first.versions + second.versions == expected


def test_invalid_or_future_events_do_not_silently_disappear(tmp_path):
    store = setup_history(tmp_path)
    _, entity = saved(store)
    with store.journal.path.open("ab") as stream:
        stream.write(b'{"schema_version":99,"history_schema":1}\n')
    with pytest.raises(HistoryError, match="schema"):
        store.query(entity)


def test_cache_cannot_redirect_version_to_another_entity(tmp_path):
    store = setup_history(tmp_path)
    _, one = saved(store, "one.png")
    _, two = saved(store, "two.png")
    with sqlite3.connect(store.index_path) as db:
        db.execute("UPDATE events SET entity=? WHERE entity=? AND kind='version'", (one.entity_id, two.entity_id))
    with pytest.raises(HistoryError, match="entity"):
        store.query(one)


@pytest.mark.parametrize("state,expected", [("before", "abort"), ("after", "save"), ("divergent", "held")])
def test_interrupted_capture_reconciles_exact_states(tmp_path, state, expected):
    store = setup_history(tmp_path)
    record, entity = saved(store)
    before = record.sidecar_path.read_bytes()
    value = json.loads(before)
    value["plain_language"] = ["intended"]
    after = json.dumps(value).encode()
    with store.locked(record.image_path):
        intent = store.prepare(entity, before, after, operation_id="interrupted")
    if state == "after":
        record.sidecar_path.write_bytes(after)
    elif state == "divergent":
        record.sidecar_path.write_bytes(b'{"third_party":"preserve"}')
    current = record.sidecar_path.read_bytes()
    reopened = HistoryStore(store.scope)
    if expected == "held":
        with pytest.raises(HistoryError, match="divergent"):
            reopened.reconcile(entity)
    else:
        assert reopened.reconcile(entity) == (intent.transaction_id,)
        assert reopened.reconcile(entity) == ()
        if state == "after":
            assert reopened.query(entity).versions[0].operation_id == "interrupted"
    assert record.sidecar_path.read_bytes() == current


def _participating_writer(scope, image, tag, attempting, entered, release, errors):
    try:
        attempting.set()
        context = ImageKnowledgeHistory(HistoryStore(scope)).context(image)
        with context.locked(Path(image)):
            entered.set()
            if release is not None and not release.wait(20):
                raise RuntimeError("test release timed out")
            rec = ImageRecord(image, history_context=context)
            rec.annotation.sdxl_tags.append(tag)
            rec.save_sidecar(force=True)
    except BaseException as exc:
        errors.put(repr(exc))
        raise


def test_process_writers_serialize_actual_read_write_commit_scope(tmp_path):
    store = setup_history(tmp_path)
    rec, entity = saved(store)
    process = multiprocessing.get_context("spawn")
    started1, started2, entered1, entered2, release = [process.Event() for _ in range(5)]
    errors = process.Queue()
    one = process.Process(target=_participating_writer, args=(store.scope, str(rec.image_path), "one", started1, entered1, release, errors))
    two = process.Process(target=_participating_writer, args=(store.scope, str(rec.image_path), "two", started2, entered2, None, errors))
    try:
        one.start()
        assert entered1.wait(15)
        two.start()
        assert started2.wait(15)
        assert not entered2.wait(0.3)
        release.set()
        one.join(20)
        two.join(20)
        assert one.exitcode == two.exitcode == 0
        assert entered2.is_set()
        assert ImageRecord(rec.image_path).annotation.sdxl_tags == ["one", "two"]
        versions = store.query(entity).versions
        assert len(versions) == 4
        assert versions[0].parent_id == versions[1].version_id
    finally:
        release.set()
        for worker in (one, two):
            if worker.is_alive():
                worker.terminate()
                worker.join(5)
        errors.close()


@pytest.mark.parametrize("which", ["nested", "ancestor", "equal"])
def test_scope_rejects_overlapping_storage_roots(tmp_path, which):
    library = tmp_path / "library"
    storage = {"nested": library / "history", "ancestor": tmp_path, "equal": library}[which]
    with pytest.raises(HistoryError, match="overlap"):
        HistoryScope("z", "l", tmp_path, library, storage)


def test_raw_reparse_ancestry_is_rejected_before_resolution(tmp_path, monkeypatch):
    from types import SimpleNamespace
    original = Path.lstat
    linked = tmp_path / "junction"

    def simulated_reparse(path, *args, **kwargs):
        if path == linked:
            return SimpleNamespace(st_mode=0o40755, st_file_attributes=0x400)
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "lstat", simulated_reparse)
    with pytest.raises(HistoryError, match="reparse"):
        HistoryScope("z", "l", tmp_path, linked / "images", tmp_path / "history")


def test_cache_cannot_reorder_authoritative_sequence(tmp_path):
    store = setup_history(tmp_path)
    _, entity = saved(store)
    with sqlite3.connect(store.index_path) as db:
        db.execute("UPDATE events SET seq=999 WHERE seq=(SELECT MAX(seq) FROM events)")
    with pytest.raises(HistoryError, match="sequence"):
        store.query(entity)


def test_query_requires_bounded_background_rebuild_for_long_log(tmp_path):
    store = setup_history(tmp_path)
    _, entity = saved(store)
    # Metadata-only synthetic events avoid turning this into a payload/scale gate.
    with store.journal.path.open("ab") as stream:
        for seq in range(5, 310):
            event = {"schema_version": 1, "history_schema": 1, "history_sequence": seq,
                     "scope": store.scope.key, "event": "abort", "entity_id": entity.entity_id,
                     "transaction_id": f"synthetic-{seq}"}
            stream.write(json.dumps(event).encode() + b"\n")
    store.index_path.unlink()
    with pytest.raises(HistoryIndexPending):
        store.query(entity)
    assert store.refresh_index(max_events=100)
    assert len(store.query(entity).versions) == 2


@pytest.mark.parametrize("field", ["operation_id", "parent_id", "version_id", "restored_from", "before", "after", "entity", "transaction_id"])
def test_commit_rejects_fabricated_intent_metadata(tmp_path, field):
    store = setup_history(tmp_path)
    rec, entity = saved(store)
    before = rec.sidecar_path.read_bytes()
    value = json.loads(before)
    value["plain_language"] = ["intended"]
    after = json.dumps(value).encode()
    intent = store.prepare(entity, before, after, operation_id="real-operation")
    rec.sidecar_path.write_bytes(after)
    versions = store.query(entity).versions
    forged_value = replace(entity, entity_id="invented") if field == "entity" else "invented"
    with pytest.raises(HistoryError):
        store.commit(replace(intent, **{field: forged_value}))
    assert store.query(entity).versions == versions
    assert rec.sidecar_path.read_bytes() == after


def test_aborted_capture_cannot_be_resurrected_when_bytes_later_match(tmp_path):
    store = setup_history(tmp_path)
    rec, entity = saved(store)
    before = rec.sidecar_path.read_bytes()
    value = json.loads(before)
    value["plain_language"] = ["intended"]
    after = json.dumps(value).encode()
    intent = store.prepare(entity, before, after, operation_id="aborted-operation")
    assert store.reconcile(entity) == (intent.transaction_id,)
    rec.sidecar_path.write_bytes(after)
    with pytest.raises(HistoryError, match="aborted"):
        store.commit(intent)
    assert store.query(entity).versions[0].operation_id != "aborted-operation"


def test_idempotent_commit_checks_exact_intent_and_preserves_newer_current(tmp_path):
    store = setup_history(tmp_path)
    rec, entity = saved(store)
    before = rec.sidecar_path.read_bytes()
    value = json.loads(before)
    value["plain_language"] = ["intended"]
    after = json.dumps(value).encode()
    intent = store.prepare(entity, before, after, operation_id="idempotent-operation")
    rec.sidecar_path.write_bytes(after)
    store.commit(intent)
    versions = store.query(entity).versions
    with pytest.raises(HistoryError, match="immutable"):
        store.commit(replace(intent, parent_id="invented"))
    newest = b'{"newer_external":"preserved"}'
    rec.sidecar_path.write_bytes(newest)
    store.commit(intent)
    assert store.query(entity).versions == versions
    assert rec.sidecar_path.read_bytes() == newest


def test_explicit_disjoint_source_and_private_storage_scope(tmp_path):
    source = tmp_path / "shared-source"
    private = tmp_path / "private-storage"
    source.mkdir()
    image = source / "image.png"
    image.write_bytes(b"synthetic shared source")
    scope = HistoryScope("private-zone", "shared-library", private, source, private / "history", source_zone_root=source)
    store = HistoryStore(scope)
    context = ImageKnowledgeHistory(store).context(image)
    rec = ImageRecord(image, history_context=context)
    rec.save_sidecar(force=True)
    assert store.query(context.entity).versions
    assert scope.image(image) == image
    with pytest.raises(HistoryError, match="exact library"):
        HistoryScope("private-zone", "shared-library", private, source, private / "history", source_zone_root=tmp_path)


def test_old_scope_keys_preserved_and_explicit_bindings_separate(tmp_path):
    from core.operation_journal import _canonical_bytes
    import hashlib
    library, storage = tmp_path / "images", tmp_path / "history"
    old = HistoryScope("z", "l", tmp_path, library, storage)
    expected = hashlib.sha256(_canonical_bytes({"zone": "z", "library": "l", "root": str(library.resolve()), "storage": str(storage.resolve())})).hexdigest()
    assert old.key == expected
    explicit = HistoryScope("z", "l", tmp_path, library, storage, source_zone_root=library)
    assert explicit.key != old.key
    different_zone = HistoryScope("z", "l", storage, library, storage / "nested", source_zone_root=library)
    assert different_zone.key != explicit.key


def test_version_dates_and_operation_provenance_are_recorded_not_invented(tmp_path):
    store = setup_history(tmp_path)
    image = store.scope.library_root / "provenance.png"
    image.write_bytes(b"synthetic")
    context = ImageKnowledgeHistory(store).context(image, operation_id="known-operation", operation_kind="dataset_batch", reason="User selected these facts", producer="synthetic-test")
    record = ImageRecord(image, history_context=context)
    record.save_sidecar(force=True)
    latest = store.current_head(context.entity)
    assert latest.committed_at and latest.observed_at
    assert latest.operation_kind == "dataset_batch"
    assert latest.reason == "User selected these facts" and latest.producer == "synthetic-test"
    assert latest.source_timestamp == "" and latest.provenance == "native"


def test_lookup_does_not_create_storage_or_enroll_uncaptured_images(tmp_path):
    store = setup_history(tmp_path)
    image = store.scope.library_root / "uncaptured.png"
    image.write_bytes(b"synthetic")
    assert store.lookup(image) is None
    assert not store.scope.history_root.exists()
    rec, entity = saved(store)
    journal, index = store.journal.path.read_bytes(), store.index_path.read_bytes()
    assert store.lookup(rec.image_path) == entity
    assert store.lookup(image) is None
    assert store.journal.path.read_bytes() == journal and store.index_path.read_bytes() == index


def test_lookup_missing_index_requests_background_work_without_rebuilding(tmp_path):
    store = setup_history(tmp_path)
    rec, _ = saved(store)
    store.index_path.unlink()
    with pytest.raises(HistoryIndexPending, match="explicit"):
        store.lookup(rec.image_path)
    assert not store.index_path.exists()
