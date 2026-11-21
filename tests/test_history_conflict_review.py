"""Synthetic per-image conflict decisions and native history interruption boundaries."""
from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from core import ImageRecord
from core.history_workflow import HistoryCaptureOperation
from test_history_workflow import capture_rig
from test_conflict_review import _environment, _copy_conflict_image


@pytest.fixture
def conflict_history(capture_rig, tmp_path, monkeypatch):
    rig = capture_rig
    service, engine, journal, source, relationship = _environment(tmp_path)
    for image in rig.images:
        _copy_conflict_image(service, source, image)
    for method in ("begin", "append_change", "finish", "prune"):
        monkeypatch.setattr(journal, method, lambda *a, **kw: pytest.fail("Native conflict decision used legacy journal"))
    monkeypatch.setattr(service, "_restore_snapshot", lambda *a, **kw: pytest.fail("Native decision blindly restored a snapshot"))
    operation = HistoryCaptureOperation(rig.configuration, rig.images, operation_kind="conflict_review")
    return SimpleNamespace(rig=rig, service=service, operation=operation, relationship=relationship)


@pytest.mark.parametrize("decision", ["accept", "defer", "reopen"])
def test_native_conflict_decisions_keep_exact_saved_versions(conflict_history, decision):
    t = conflict_history
    entries = t.service.build_queue(t.rig.images[:2]).entries
    if decision == "reopen":
        t.service.accept_exceptions(entries, "Synthetic reason", history_operation=t.operation)
        entries = t.service.build_queue(t.rig.images[:2], include_accepted=True).entries
        t.operation = HistoryCaptureOperation(t.rig.configuration, t.rig.images[:2], operation_kind="conflict_review")
        result = t.service.clear_exceptions(entries, history_operation=t.operation)
    elif decision == "defer":
        result = t.service.defer_many(entries, "Later", history_operation=t.operation)
    else:
        result = t.service.accept_exceptions(entries, "Synthetic reason", history_operation=t.operation)
    assert not result.operation_id and result.history_operation_id == t.operation.operation_id
    assert result.images == t.rig.images[:2]
    assert [item.status for item in result.items] == ["complete", "complete"]
    for item in result.items:
        context = t.operation.context_for(item.image)
        head = context.store.current_head(context.entity)
        assert item.version_id == head.version_id and head.operation_id == result.history_operation_id
        assert ImageRecord(item.image).annotation.sdxl_tags == ["safe", "questionable"]


def test_cancel_keeps_completed_version_and_remaining_images_untouched(conflict_history):
    t = conflict_history
    before = [image.with_suffix(".tags.json").read_bytes() for image in t.rig.images]
    cancelled = [False]
    result = t.service.defer_many(t.service.build_queue(t.rig.images).entries,
        history_operation=t.operation, should_cancel=lambda: cancelled[0],
        progress=lambda *a: cancelled.__setitem__(0, True))
    assert result.cancelled and result.images == t.rig.images[:1]
    assert [item.status for item in result.items] == ["complete", "not_processed", "not_processed"]
    assert result.items[0].version_id and not result.items[1].version_id
    assert [image.with_suffix(".tags.json").read_bytes() for image in t.rig.images[1:]] == before[1:]


def test_native_interruption_preserves_written_decision_and_blocks_repeat_load(conflict_history, monkeypatch):
    import core.conflict_review as module
    t = conflict_history
    entries = t.service.build_queue(t.rig.images).entries
    context = t.operation.context_for(t.rig.images[1])
    original = context.store.commit
    def fail_second(intent):
        if intent.entity.entity_id == context.entity.entity_id:
            raise OSError("Synthetic commit interruption")
        return original(intent)
    monkeypatch.setattr(context.store, "commit", fail_second)
    result = t.service.accept_exceptions(entries, "Reviewed", history_operation=t.operation)
    assert result.history_interrupted and result.images == t.rig.images[:1]
    assert [item.status for item in result.items] == ["complete", "interrupted", "not_processed"]
    assert result.items[0].version_id and not result.items[1].version_id
    assert context.store.has_pending(context.entity)
    assert t.relationship.id in ImageRecord(t.rig.images[1]).annotation.source["accepted_conflict_rules"]
    raw = t.rig.images[1].with_suffix(".tags.json").read_bytes()
    journal = context.store.journal.path.read_bytes()
    monkeypatch.setattr(module, "ImageRecord", lambda *a, **kw: pytest.fail("Pending recovery loaded mutable ImageRecord"))
    repeated = t.service.defer_many(entries[1:], history_operation=t.operation)
    assert repeated.history_interrupted and repeated.images == ()
    assert raw == t.rig.images[1].with_suffix(".tags.json").read_bytes()
    assert journal == context.store.journal.path.read_bytes()


def test_retired_capture_holds_before_mutable_image_load(conflict_history, monkeypatch):
    import core.conflict_review as module
    t = conflict_history
    entries = t.service.build_queue(t.rig.images).entries
    payload = t.rig.json.loads(t.rig.settings_path.read_bytes())
    next(iter(payload["history_storage"]["bindings"].values()))["enabled"] = False
    t.rig.settings_path.write_text(t.rig.json.dumps(payload), encoding="utf-8")
    monkeypatch.setattr(module, "ImageRecord", lambda *a, **kw: pytest.fail("Retired configuration loaded a record"))
    result = t.service.defer_many(entries, history_operation=t.operation)
    assert [item.status for item in result.items] == ["held", "not_processed", "not_processed"]


def test_mutable_load_and_stale_validation_are_inside_history_lock(conflict_history, monkeypatch):
    import core.conflict_review as module
    t = conflict_history
    entry = t.service.build_queue(t.rig.images[:1]).entries[0]
    context = t.operation.context_for(entry.image)
    locked = type(context).locked
    active = [False]
    @contextmanager
    def observed_lock(self, image):
        with locked(self, image):
            previous = active[0]
            active[0] = True
            try:
                yield
            finally:
                active[0] = previous
    monkeypatch.setattr(type(context), "locked", observed_lock)
    original = module.ImageRecord
    def checked(*args, **kwargs):
        assert active[0], "Mutable record loaded before native lock"
        return original(*args, **kwargs)
    monkeypatch.setattr(module, "ImageRecord", checked)
    result = t.service.defer(entry, history_operation=t.operation)
    assert result.items[0].status == "complete"


def test_change_after_admission_preserves_newer_facts(conflict_history, monkeypatch):
    t = conflict_history
    entries = t.service.build_queue(t.rig.images).entries
    original = t.operation.context_for
    def changed(path):
        context = original(path)
        record = ImageRecord(path)
        record.annotation.plain_language = ["Newer evidence"]
        record.save_sidecar(force=True)
        return context
    monkeypatch.setattr(t.operation, "context_for", changed)
    result = t.service.defer_many(entries, history_operation=t.operation)
    assert [item.status for item in result.items] == ["stale", "not_processed", "not_processed"]
    assert ImageRecord(t.rig.images[0]).annotation.plain_language == ["Newer evidence"]
