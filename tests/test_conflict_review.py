from __future__ import annotations

import copy
from dataclasses import replace
from time import perf_counter

import pytest

from core.annotation import ImageAnnotation
from core.conflict_review import ConflictReviewService, ConflictReviewStaleError
from core.conflict_rules import ConflictRule, ConflictRuleEngine
from core.image_record import ImageRecord, ImageRecordStaleWriteError
from core.knowledge_relationships import (
    SCOPED_CONSTRAINT,
    KnowledgeRelationship,
    KnowledgeRelationshipRegistry,
    RelationshipEndpoint,
)
from core.operation_journal import OperationJournal
from core.relationship_evaluator import RelationshipEvaluator
from core.tag_database import TagDatabase


def _environment(tmp_path):
    knowledge = TagDatabase(tmp_path / "tags.json")
    safe = knowledge.add_known_tag("safe", category="rating")
    questionable = knowledge.add_known_tag("questionable", category="rating")
    knowledge.save()
    relationship = KnowledgeRelationship(
        "rating.contrary",
        SCOPED_CONSTRAINT,
        (
            RelationshipEndpoint("tag", safe.id, safe.display),
            RelationshipEndpoint("tag", questionable.id, questionable.display),
        ),
        directed=False,
        scope="image",
        label="Contrary Content Ratings",
        source="reviewed_fixture",
        layer="default",
        version=3,
    )
    evaluator = RelationshipEvaluator(
        KnowledgeRelationshipRegistry((relationship,), tags=knowledge)
    )
    rule = ConflictRule(
        "legacy-rating",
        [],
        scope="image",
        label=relationship.label,
        relationship_id=relationship.id,
        legacy_ids=("older-rating",),
    )
    engine = ConflictRuleEngine((rule,), evaluator)
    journal = OperationJournal(tmp_path / "journal.jsonl")
    service = ConflictReviewService(engine, journal, knowledge=knowledge)
    image = tmp_path / "image.png"
    image.write_bytes(b"synthetic image")
    record = ImageRecord(image, auto_load=False)
    record.loaded = True
    record.annotation = ImageAnnotation(image.name)
    record.annotation.sdxl_tags = [safe.display, questionable.display]
    record.modified = True
    record.save_sidecar(force=True, knowledge=knowledge)
    return service, engine, journal, image, relationship


def _copy_conflict_image(service, source, target):
    target.write_bytes(b"second synthetic image")
    record = ImageRecord(target, auto_load=False)
    record.loaded = True
    record.annotation = ImageAnnotation.from_dict(
        ImageRecord(source).annotation.to_dict(), target.name,
    )
    record.modified = True
    record.save_sidecar(force=True, knowledge=service.knowledge)
    return target


def test_queue_explains_canonical_rule_owner_and_provenance(tmp_path):
    service, _engine, _journal, image, relationship = _environment(tmp_path)

    result = service.build_queue((image,))

    assert result.scanned == 1
    assert result.matching == 1
    assert not result.errors
    entry = result.entries[0]
    assert entry.relationship_id == relationship.id
    assert entry.rule_id == "legacy-rating"
    assert entry.scope == "image"
    assert entry.found_tags == ("safe", "questionable")
    assert entry.provenance == "reviewed_fixture / default"
    assert entry.rule_version == 3
    assert entry.allow_when == "No automatic exceptions"
    assert not entry.accepted


def test_reasoned_exception_is_durable_suppresses_queue_and_undoes(tmp_path):
    service, engine, journal, image, relationship = _environment(tmp_path)
    txt = image.with_suffix(".txt")
    txt.write_bytes(b"safe, questionable\n")
    entry = service.build_queue((image,)).entries[0]

    decision = service.accept_exception(
        entry, "Two separate rating references are intentionally preserved."
    )

    saved = ImageRecord(image)
    assert saved.annotation.source["accepted_conflict_rules"] == [relationship.id]
    details = saved.annotation.source["accepted_conflict_rule_details"][relationship.id]
    assert details["reason"].startswith("Two separate")
    assert details["rule_version"] == 3
    assert engine.evaluate(saved) == []
    assert len(engine.evaluate(saved, include_accepted=True)) == 1
    hidden = service.build_queue((image,))
    assert hidden.entries == [] and hidden.existing_exceptions == 1
    shown = service.build_queue((image,), include_accepted=True)
    assert shown.entries[0].accepted
    assert shown.entries[0].accepted_reason == details["reason"]
    assert txt.read_bytes() == b"safe, questionable\n"

    service.undo(decision.operation_id)

    restored = ImageRecord(image)
    assert not restored.annotation.source.get("accepted_conflict_rules")
    assert journal.latest(kind="conflict_review").status == "undone"
    assert txt.read_bytes() == b"safe, questionable\n"


def test_exception_requires_reason_and_stale_queue_cannot_write(tmp_path):
    service, _engine, _journal, image, _relationship = _environment(tmp_path)
    entry = service.build_queue((image,)).entries[0]

    with pytest.raises(ValueError, match="Explain why"):
        service.accept_exception(entry, "  ")

    record = ImageRecord(image)
    record.annotation.source["later_edit"] = True
    record.modified = True
    record.save_sidecar(force=True)
    before = copy.deepcopy(record.annotation.to_dict())

    with pytest.raises(ConflictReviewStaleError, match="changed after"):
        service.defer(entry, "Review later")
    assert ImageRecord(image).annotation.to_dict() == before


def test_defer_is_hidden_by_default_visible_on_request_and_undoable(tmp_path):
    service, _engine, _journal, image, _relationship = _environment(tmp_path)
    entry = service.build_queue((image,)).entries[0]

    decision = service.defer(entry, "Need owner evidence")

    hidden = service.build_queue((image,))
    assert hidden.entries == [] and hidden.deferred == 1
    shown = service.build_queue((image,), include_deferred=True)
    assert shown.entries[0].deferred
    assert shown.entries[0].deferred_reason == "Need owner evidence"

    service.undo(decision.operation_id)
    assert len(service.build_queue((image,)).entries) == 1


def test_legacy_exception_can_be_reopened_without_losing_undo(tmp_path):
    service, _engine, _journal, image, relationship = _environment(tmp_path)
    record = ImageRecord(image)
    record.annotation.source["accepted_conflict_rules"] = ["older-rating"]
    record.annotation.source["accepted_conflict_rule_details"] = {
        "older-rating": {"reason": "Legacy reviewed exception"}
    }
    record.annotation.source["conflict_review"] = {
        "version": 1,
        "deferred": {
            relationship.id: {"reason": "Older overlapping defer"}
        },
    }
    record.modified = True
    record.save_sidecar(force=True)
    entry = service.build_queue(
        (image,), include_accepted=True, include_deferred=True,
    ).entries[0]
    assert entry.accepted and entry.accepted_reason == "Legacy reviewed exception"

    decision = service.clear_exception(entry)

    assert not ImageRecord(image).annotation.source.get("accepted_conflict_rules")
    assert not ImageRecord(image).annotation.source["conflict_review"]["deferred"]
    assert len(service.build_queue((image,)).entries) == 1
    service.undo(decision.operation_id)
    restored = ImageRecord(image)
    assert restored.annotation.source["accepted_conflict_rules"] == [
        "older-rating"
    ]
    assert restored.annotation.source["conflict_review"]["deferred"] == {
        relationship.id: {"reason": "Older overlapping defer"}
    }


def test_failed_journal_append_restores_exact_image_knowledge(
    tmp_path, monkeypatch,
):
    service, _engine, journal, image, _relationship = _environment(tmp_path)
    entry = service.build_queue((image,)).entries[0]
    before = ImageRecord(image).annotation.to_dict()
    monkeypatch.setattr(
        journal,
        "append_change",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(OSError("journal failure")),
    )

    with pytest.raises(OSError, match="journal failure"):
        service.accept_exception(entry, "Intentional synthetic exception")

    assert ImageRecord(image).annotation.to_dict() == before
    assert journal.latest(kind="conflict_review").status == "failed"


def test_compatible_batch_is_one_atomic_operation_and_undoes_every_image(tmp_path):
    service, _engine, journal, image, relationship = _environment(tmp_path)
    second = _copy_conflict_image(service, image, tmp_path / "second.png")
    entries = service.build_queue((image, second)).entries
    before = {
        path: ImageRecord(path).annotation.to_dict()
        for path in (image, second)
    }

    decision = service.accept_exceptions(
        entries, "Both synthetic images intentionally retain both ratings."
    )

    assert decision.images == (image, second)
    operation = journal.latest(kind="conflict_review")
    assert operation.id == decision.operation_id
    assert operation.status == "complete"
    assert len(operation.changes) == 2
    for path in (image, second):
        saved = ImageRecord(path)
        assert saved.annotation.source["accepted_conflict_rules"] == [
            relationship.id
        ]
        assert saved.annotation.source["latest_operation"]["id"] == decision.operation_id

    assert service.undo(decision.operation_id) == (image, second)
    for path in (image, second):
        assert ImageRecord(path).annotation.to_dict() == before[path]


def test_batch_preflights_complete_authority_and_staleness_before_writing(tmp_path):
    service, _engine, _journal, image, _relationship = _environment(tmp_path)
    second = _copy_conflict_image(service, image, tmp_path / "second.png")
    entries = service.build_queue((image, second)).entries
    first_before = ImageRecord(image).annotation.to_dict()

    with pytest.raises(ValueError, match="one canonical rule authority"):
        service.defer_many((entries[0], replace(
            entries[1], relationship_id="another.relationship",
        )))
    assert ImageRecord(image).annotation.to_dict() == first_before

    with pytest.raises(ValueError, match="one accepted or active state"):
        service.defer_many((entries[0], replace(entries[1], accepted=True)))
    assert ImageRecord(image).annotation.to_dict() == first_before

    changed = ImageRecord(second)
    changed.annotation.source["later_edit"] = True
    changed.modified = True
    changed.save_sidecar(force=True)
    with pytest.raises(ConflictReviewStaleError, match="changed after"):
        service.accept_exceptions(entries, "Shared reviewed reason")
    assert ImageRecord(image).annotation.to_dict() == first_before


def test_queue_is_bounded_repeatable_and_cancellable_at_ten_thousand(
    tmp_path, monkeypatch,
):
    service, _engine, _journal, image, _relationship = _environment(tmp_path)
    template = service.build_queue((image,)).entries[0]
    paths = tuple(tmp_path / f"synthetic-{index:05d}.png" for index in range(10_000))
    calls = 0

    def synthetic_entries(path, *, rule_id=""):
        nonlocal calls
        calls += 1
        return (replace(
            template,
            image=path,
            fingerprint=f"synthetic-{calls}",
        ),)

    monkeypatch.setattr(service, "entries_for_image", synthetic_entries)
    progress_updates = []
    started = perf_counter()
    first = service.build_queue(
        paths,
        max_entries=5000,
        progress=lambda *values: progress_updates.append(values),
    )
    cold_elapsed = perf_counter() - started
    started = perf_counter()
    second = service.build_queue(paths, max_entries=5000)
    warm_elapsed = perf_counter() - started

    for result in (first, second):
        assert result.scanned == 10_000
        assert result.matching == 10_000
        assert len(result.entries) == 5000
        assert result.truncated
        assert not result.cancelled
    assert cold_elapsed < 3.0
    assert warm_elapsed < 3.0
    assert progress_updates[0][:2] == (1, 10_000)
    assert progress_updates[-1][:2] == (10_000, 10_000)
    assert len(progress_updates) <= 202

    calls = 0
    cancelled = service.build_queue(
        paths,
        should_cancel=lambda: calls >= 37,
    )
    assert cancelled.cancelled
    assert cancelled.scanned == 37
    assert cancelled.matching == 37


def test_selected_rule_evaluation_skips_unrelated_rules_at_ten_thousand(
    tmp_path, monkeypatch,
):
    image = tmp_path / "targeted.png"
    image.write_bytes(b"synthetic")
    record = ImageRecord(image, auto_load=False)
    record.loaded = True
    record.annotation = ImageAnnotation(image.name)
    record.annotation.sdxl_tags = ["safe", "questionable"]
    target = ConflictRule("target", ["safe", "questionable"])
    unrelated = ConflictRule("unrelated", ["day", "night"])
    engine = ConflictRuleEngine((target, unrelated))
    calls = {"target": 0, "unrelated": 0}
    original = engine.found_tags

    def counted(tags, rule, **kwargs):
        calls[rule.id] += 1
        return original(tags, rule, **kwargs)

    monkeypatch.setattr(engine, "found_tags", counted)
    started = perf_counter()
    for _index in range(10_000):
        matches = engine.evaluate(
            record,
            include_accepted=True,
            rule_ids=("target",),
        )
        assert len(matches) == 1
    elapsed = perf_counter() - started

    assert calls == {"target": 10_000, "unrelated": 0}
    assert elapsed < 5.0


def test_batch_rollback_preserves_concurrent_edit_on_failed_record(
    tmp_path, monkeypatch,
):
    service, _engine, journal, image, _relationship = _environment(tmp_path)
    second = _copy_conflict_image(service, image, tmp_path / "second.png")
    entries = service.build_queue((image, second)).entries
    first_before = ImageRecord(image).annotation.to_dict()
    original_save = ImageRecord.save_sidecar
    injected = False

    def concurrent_after_first_save(
        record, *, force=False, knowledge=None,
    ):
        nonlocal injected
        result = original_save(record, force=force, knowledge=knowledge)
        if record.image_path == image and not injected:
            injected = True
            concurrent = ImageRecord(second)
            concurrent.annotation.source["concurrent_edit"] = "must survive"
            concurrent.modified = True
            original_save(
                concurrent,
                force=True,
                knowledge=service.knowledge,
            )
        return result

    monkeypatch.setattr(ImageRecord, "save_sidecar", concurrent_after_first_save)
    with pytest.raises(ImageRecordStaleWriteError, match="newer sidecar was preserved"):
        service.defer_many(entries, "Synthetic concurrent edit")

    assert ImageRecord(image).annotation.to_dict() == first_before
    assert ImageRecord(second).annotation.source["concurrent_edit"] == "must survive"
    assert journal.latest(kind="conflict_review").status == "failed"


def test_multi_image_undo_recovers_earlier_restore_and_preserves_newer_edit(
    tmp_path, monkeypatch,
):
    service, _engine, journal, image, relationship = _environment(tmp_path)
    second = _copy_conflict_image(service, image, tmp_path / "second.png")
    entries = service.build_queue((image, second)).entries
    decision = service.accept_exceptions(entries, "Reviewed together")
    original_restore = service._restore_snapshot
    injected = False

    def concurrent_during_undo(
        target, snapshot, *, expected_current=None,
    ):
        nonlocal injected
        original_restore(
            target,
            snapshot,
            expected_current=expected_current,
        )
        if target == image and not injected:
            injected = True
            concurrent = ImageRecord(second)
            concurrent.annotation.source["concurrent_edit"] = "must survive"
            concurrent.modified = True
            concurrent.save_sidecar(force=True, knowledge=service.knowledge)

    monkeypatch.setattr(service, "_restore_snapshot", concurrent_during_undo)
    with pytest.raises(ConflictReviewStaleError, match="while undo was running"):
        service.undo(decision.operation_id)

    assert ImageRecord(image).annotation.source["accepted_conflict_rules"] == [
        relationship.id
    ]
    assert ImageRecord(second).annotation.source["concurrent_edit"] == "must survive"
    assert journal.latest(kind="conflict_review").status == "complete"


def test_batch_failure_and_stale_undo_preserve_the_complete_selection(
    tmp_path, monkeypatch,
):
    service, _engine, journal, image, relationship = _environment(tmp_path)
    second = _copy_conflict_image(service, image, tmp_path / "second.png")
    entries = service.build_queue((image, second)).entries
    before = {
        path: ImageRecord(path).annotation.to_dict()
        for path in (image, second)
    }
    original_append = journal.append_change
    appended = 0

    def fail_second_append(*args, **kwargs):
        nonlocal appended
        appended += 1
        if appended == 2:
            raise OSError("second journal append failed")
        return original_append(*args, **kwargs)

    monkeypatch.setattr(journal, "append_change", fail_second_append)
    with pytest.raises(OSError, match="second journal append failed"):
        service.defer_many(entries, "Review together later")
    for path in (image, second):
        assert ImageRecord(path).annotation.to_dict() == before[path]
    assert journal.latest(kind="conflict_review").status == "failed"

    monkeypatch.setattr(journal, "append_change", original_append)
    decision = service.accept_exceptions(entries, "Reviewed together")
    changed = ImageRecord(second)
    changed.annotation.source["later_edit"] = True
    changed.modified = True
    changed.save_sidecar(force=True)
    with pytest.raises(ConflictReviewStaleError, match="selection cannot be undone"):
        service.undo(decision.operation_id)
    assert ImageRecord(image).annotation.source["accepted_conflict_rules"] == [
        relationship.id
    ]
    assert ImageRecord(second).annotation.source["later_edit"] is True
