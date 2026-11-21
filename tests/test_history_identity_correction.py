"""Native exact identity corrections retain data and scoped recovery evidence."""
from types import SimpleNamespace

import pytest

from core import ImageRecord
from core.history_workflow import HistoryCaptureOperation
from core.image_knowledge_history import ImageKnowledgeHistory
from test_history_workflow import capture_rig
from test_image_identity_correction import _knowledge, _save_record, _service


@pytest.fixture
def correction_history(capture_rig, tmp_path, monkeypatch):
    knowledge, tag = _knowledge(tmp_path)
    rig = capture_rig
    for image in rig.images:
        _save_record(image, values=("azure eyes",), identities={"azure eyes": "retired_blue_eyes"})
    service = _service(tmp_path, knowledge)
    for name in ("begin", "append_change", "finish", "store_snapshot", "prune"):
        monkeypatch.setattr(service.journal, name, lambda *a, **k: pytest.fail("Native correction touched the general legacy journal"))
    monkeypatch.setattr(service, "_restore_snapshot", lambda *a: pytest.fail("Native correction rolled back through an untracked writer"))
    operation = HistoryCaptureOperation(rig.configuration, rig.images, operation_kind="image_identity_correction")
    return SimpleNamespace(rig=rig, service=service, tag=tag, operation=operation, knowledge=knowledge)


def test_native_correction_captures_exact_raw_before_after_and_preserves_evidence(correction_history):
    t = correction_history
    preview = t.service.preview(t.rig.images)
    before = [image.with_suffix(".tags.json").read_bytes() for image in t.rig.images]
    result = t.service.apply(preview, selected_images=t.rig.images[:2], history_operation=t.operation)
    assert result.changed == 2 and result.history_operation_id == t.operation.operation_id and not result.operation_id
    assert not t.service.checkpoint_path.exists()
    for item in result.items:
        context = t.operation.context_for(item.image)
        head = context.store.current_head(context.entity)
        assert item.version_id == head.version_id
        assert context.store.payload(context.entity, head.snapshot) == item.image.with_suffix(".tags.json").read_bytes()
        base = context.store.version(context.entity, head.parent_id)
        assert context.store.payload(context.entity, base.snapshot) == before[t.rig.images.index(item.image)]
        record = ImageRecord(item.image)
        assert record.annotation.source["raw_metadata"] == {"prompt": "azure eyes, exact source"}
        assert record.annotation.extra_fields["future_field"] == {"nested": ["preserve", 7]}
    assert t.rig.images[2].with_suffix(".tags.json").read_bytes() == before[2]


def test_correction_interruption_keeps_written_record_and_requires_explicit_recovery(correction_history, monkeypatch):
    t = correction_history
    preview = t.service.preview(t.rig.images)
    context = t.operation.context_for(t.rig.images[1])
    commit = context.store.commit
    def fail_second(intent):
        if intent.entity == context.entity:
            raise OSError("Synthetic correction history completion failure")
        return commit(intent)
    monkeypatch.setattr(context.store, "commit", fail_second)
    untouched = t.rig.images[2].with_suffix(".tags.json").read_bytes()
    result = t.service.apply(preview, history_operation=t.operation)
    assert [item.status for item in result.items] == ["changed", "interrupted", "not_processed"]
    assert result.history_interrupted and context.store.has_pending(context.entity)
    assert ImageRecord(t.rig.images[1]).annotation.tag_identities.get("bright blue eyes") == t.tag.id
    assert t.rig.images[2].with_suffix(".tags.json").read_bytes() == untouched
    monkeypatch.setattr(context.store, "commit", commit)
    ImageKnowledgeHistory(context.store, authority_guard=context.authority_guard).reconcile(context.entity)
    assert not context.store.has_pending(context.entity)
    assert context.store.current_head(context.entity).operation_id == t.operation.operation_id


def test_correction_cancel_and_stale_preview_never_retarget(correction_history):
    t = correction_history
    preview = t.service.preview(t.rig.images)
    stale = ImageRecord(t.rig.images[0])
    stale.annotation.plain_language = ["A later description"]
    stale.save_sidecar(force=True)
    stop = [False]
    result = t.service.apply(preview, history_operation=t.operation, should_cancel=lambda: stop[0],
        progress=lambda index, total, name: stop.__setitem__(0, index == 2))
    assert [item.status for item in result.items] == ["stale", "changed", "not_processed"]
    assert result.cancelled
    assert ImageRecord(t.rig.images[0]).caption == ["A later description"]


def test_correction_refuses_existing_pending_and_retired_configuration(correction_history):
    t = correction_history
    preview = t.service.preview(t.rig.images[:1])
    context = t.operation.context_for(t.rig.images[0])
    raw = t.rig.images[0].with_suffix(".tags.json").read_bytes()
    intended = raw.replace(b"exact source", b"other source")
    context.store.prepare(context.entity, raw, intended, operation_id="pending-existing")
    journal = context.store.journal.path.read_bytes()
    result = t.service.apply(preview, history_operation=t.operation)
    assert result.history_interrupted and result.items[0].status == "interrupted"
    assert context.store.journal.path.read_bytes() == journal
    payload = t.rig.json.loads(t.rig.settings_path.read_bytes())
    next(iter(payload["history_storage"]["bindings"].values()))["enabled"] = False
    t.rig.settings_path.write_text(t.rig.json.dumps(payload), encoding="utf-8")
    retired = t.service.apply(preview, history_operation=t.operation)
    assert retired.items[0].status == "held"
    assert t.rig.images[0].with_suffix(".tags.json").read_bytes() == raw
