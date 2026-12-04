"""Native selected Tag batches preserve canonical history and exact partial work."""
from types import SimpleNamespace

import pytest

from core import ConflictRuleEngine, ImageRecord, ImageTagBatchService, OperationJournal, TagDatabase
from core.history_workflow import HistoryCaptureOperation
from test_history_workflow import capture_rig


@pytest.fixture
def tag_history(capture_rig, tmp_path, monkeypatch):
    rig = capture_rig
    knowledge = TagDatabase(tmp_path / "vocabulary.json")
    tag = knowledge.add_known_tag("synthetic tag", category="test")
    journal = OperationJournal(tmp_path / "legacy" / "operation_journal.jsonl")
    service = ImageTagBatchService(knowledge, ConflictRuleEngine([]), journal)
    for method in ("begin", "append_change", "finish", "prune"):
        monkeypatch.setattr(journal, method, lambda *a, **k: pytest.fail("Native batch touched the general legacy journal"))
    operation = HistoryCaptureOperation(rig.configuration, rig.images, operation_kind="tag_batch")
    return SimpleNamespace(rig=rig, service=service, tag=tag, operation=operation, knowledge=knowledge)


def test_native_tag_batch_records_exact_group_versions_without_legacy_history(tag_history):
    t = tag_history
    result = t.service.apply(t.service.preview(t.rig.images[:2], t.tag.id), history_operation=t.operation)
    assert result.changed == 2 and not result.operation_id
    assert result.history_operation_id == t.operation.operation_id
    for item in result.items:
        context = t.operation.context_for(item.image)
        head = context.store.current_head(context.entity)
        assert item.version_id == head.version_id
        assert head.operation_id == t.operation.operation_id
        assert "synthetic tag" in ImageRecord(item.image).annotation.all_structured_tags()
    assert not t.rig.images[2].with_suffix(".tags.json").exists()


def test_native_tag_batch_cancel_keeps_only_completed_receipts(tag_history):
    t = tag_history
    stop = [False]
    result = t.service.apply(t.service.preview(t.rig.images, t.tag.id), history_operation=t.operation,
        should_cancel=lambda: stop[0], progress=lambda *a: stop.__setitem__(0, True))
    assert result.cancelled
    assert [item.status for item in result.items] == ["changed", "not_processed", "not_processed"]
    assert result.items[0].version_id and not result.items[1].version_id
    assert not t.rig.images[1].with_suffix(".tags.json").exists()


def test_history_failure_preserves_written_tags_and_stops_later_images(tag_history, monkeypatch):
    t = tag_history
    failing = t.operation.context_for(t.rig.images[1])
    original_commit = failing.store.commit
    def commit(intent):
        if intent.entity.entity_id == failing.entity.entity_id:
            raise OSError("Synthetic history completion failure")
        return original_commit(intent)
    monkeypatch.setattr(failing.store, "commit", commit)
    result = t.service.apply(t.service.preview(t.rig.images, t.tag.id), history_operation=t.operation)
    assert result.history_interrupted
    assert [item.status for item in result.items] == ["changed", "interrupted", "not_processed"]
    assert "synthetic tag" in ImageRecord(t.rig.images[1]).annotation.all_structured_tags()
    assert failing.store.has_pending(failing.entity)
    assert not t.rig.images[2].with_suffix(".tags.json").exists()
    raw = t.rig.images[1].with_suffix(".tags.json").read_bytes()
    journal = failing.store.journal.path.read_bytes()
    repeated = t.service.apply(t.service.preview([t.rig.images[1]], t.tag.id), history_operation=t.operation)
    assert repeated.history_interrupted and not repeated.changed
    assert t.rig.images[1].with_suffix(".tags.json").read_bytes() == raw
    assert failing.store.journal.path.read_bytes() == journal


def test_native_tag_noop_does_not_claim_an_old_version_as_new(tag_history):
    t = tag_history
    first = t.service.apply(t.service.preview(t.rig.images[:1], t.tag.id), history_operation=t.operation)
    repeated = t.service.apply(t.service.preview(t.rig.images[:1], t.tag.id), history_operation=t.operation)
    assert first.items[0].version_id
    assert repeated.already_present == 1 and repeated.items[0].version_id == ""


def test_retired_history_stops_tag_batch_before_mutable_record_load(tag_history):
    t = tag_history
    preview = t.service.preview(t.rig.images, t.tag.id)
    payload = t.rig.json.loads(t.rig.settings_path.read_bytes())
    next(iter(payload["history_storage"]["bindings"].values()))["enabled"] = False
    t.rig.settings_path.write_text(t.rig.json.dumps(payload), encoding="utf-8")
    result = t.service.apply(preview, history_operation=t.operation)
    assert [item.status for item in result.items] == ["held", "not_processed", "not_processed"]
    assert not any(image.with_suffix(".tags.json").exists() for image in t.rig.images)


def test_change_after_preview_is_rechecked_under_admitted_tag_write(tag_history, monkeypatch):
    t = tag_history
    image = t.rig.images[0]
    preview = t.service.preview([image], t.tag.id)
    original = t.operation.context_for
    def changed(path):
        context = original(path)
        record = ImageRecord(path)
        record.annotation.plain_language = ["Later external description"]
        record.save_sidecar(force=True)
        return context
    monkeypatch.setattr(t.operation, "context_for", changed)
    result = t.service.apply(preview, history_operation=t.operation)
    assert result.stale == 1 and not result.changed
    record = ImageRecord(image)
    assert record.caption == ["Later external description"]
    assert "synthetic tag" not in record.annotation.all_structured_tags()
