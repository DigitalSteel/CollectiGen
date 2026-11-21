from __future__ import annotations

import json

import pytest

from core import (
    CharacterDatabase,
    ConflictRule,
    ConflictRuleEngine,
    ImageRecord,
    ImageTagBatchService,
    ImageTagBatchStaleError,
    OperationJournal,
    TagDatabase,
)


def _knowledge(tmp_path, *names):
    knowledge = TagDatabase(tmp_path / "tags.json")
    records = {
        name: knowledge.add_known_tag(name, category="test")
        for name in names
    }
    return knowledge, records


def _image(tmp_path, name, tags=()):
    image = tmp_path / name
    image.write_bytes(b"synthetic image fixture")
    record = ImageRecord(image)
    record.annotation.sdxl_tags = list(tags)
    record.modified = True
    record.save_sidecar(force=True)
    return image


def _service(
    tmp_path,
    knowledge,
    rules=(),
    *,
    characters=None,
    constraint_resolver=None,
):
    return ImageTagBatchService(
        knowledge,
        ConflictRuleEngine(list(rules)),
        OperationJournal(tmp_path / "operations.jsonl"),
        characters=characters,
        constraint_resolver=constraint_resolver,
    )


def test_preview_partitions_images_and_explains_related_tags(tmp_path):
    knowledge, records = _knowledge(
        tmp_path,
        "blue striped shirt",
        "shirt",
        "blue",
        "red shirt",
    )
    records["blue striped shirt"].parent_id = records["shirt"].id
    records["blue striped shirt"].attributes = [records["blue"].id]
    rules = [
        ConflictRule(
            "shirt_color",
            ["blue striped shirt", "red shirt"],
            label="Shirt color conflict",
        )
    ]
    clean = _image(tmp_path, "clean.png")
    present = _image(tmp_path, "present.png", ["blue striped shirt"])
    conflict = _image(tmp_path, "conflict.png", ["red shirt"])
    failed = _image(tmp_path, "failed.png")
    failed.with_suffix(".tags.json").write_text("{", encoding="utf-8")
    missing = tmp_path / "missing.png"

    preview = _service(tmp_path, knowledge, rules).preview(
        [clean, present, conflict, missing, failed],
        records["blue striped shirt"].id,
    )

    assert preview.will_add == 1
    assert preview.already_present == 1
    assert preview.conflicts == 1
    assert preview.unavailable_or_stale == 1
    assert preview.failed == 1
    assert preview.conflict_images == (conflict,)
    assert preview.images[2].conflicts[0].rule_id == "shirt_color"
    related = {item.display: item for item in preview.related}
    assert related["shirt"].relationship == "Broader Tag"
    assert "blue" not in related
    assert related["shirt"].eligible_images == 2
    assert related["shirt"].path == "blue striped shirt \u2192 shirt"


def test_preview_limits_related_paths_to_the_selected_tag(tmp_path):
    knowledge, records = _knowledge(
        tmp_path,
        "blue striped shirt",
        "shirt",
        "winter coat",
        "coat",
    )
    records["blue striped shirt"].parent_id = records["shirt"].id
    records["winter coat"].parent_id = records["coat"].id
    image = _image(tmp_path, "sample.png", ["winter coat"])

    preview = _service(tmp_path, knowledge).preview(
        [image],
        records["blue striped shirt"].id,
    )

    assert {item.display for item in preview.related} == {"shirt"}


@pytest.mark.parametrize(
    ("decision_field", "expected_kind"),
    [
        ("confirmed_absent", "confirmed_absent"),
        ("rejected_tags", "per_image_rejection"),
    ],
)
def test_preview_blocks_reviewed_negative_decisions(
    tmp_path, decision_field, expected_kind,
):
    knowledge, records = _knowledge(tmp_path, "blue eyes")
    image = _image(tmp_path, f"{decision_field}.png")
    record = ImageRecord(image)
    if decision_field == "confirmed_absent":
        record.annotation.confirmed_absent = ["blue eyes"]
    else:
        record.annotation.source["rejected_tags"] = ["blue eyes"]
    record.modified = True
    record.save_sidecar(force=True)

    service = _service(tmp_path, knowledge)
    preview = service.preview([image], records["blue eyes"].id)

    assert preview.conflicts == 1
    assert preview.will_add == 0
    assert expected_kind in preview.images[0].conflicts[0].rule_id
    result = service.apply(preview)
    assert result.changed == 0
    saved = ImageRecord(image).annotation
    assert saved.sdxl_tags == []
    if decision_field == "confirmed_absent":
        assert saved.confirmed_absent == ["blue eyes"]
    else:
        assert saved.source["rejected_tags"] == ["blue eyes"]


def test_preview_blocks_active_global_evidence_rejection(tmp_path, monkeypatch):
    import core.image_tag_batch as batch_module

    class RejectBlueEyes:
        @staticmethod
        def is_evidence_rejected(value):
            return value.casefold() == "blue eyes"

    monkeypatch.setattr(
        batch_module,
        "active_automation_engine",
        lambda _knowledge=None: RejectBlueEyes(),
    )
    knowledge, records = _knowledge(tmp_path, "blue eyes")
    image = _image(tmp_path, "global-rejection.png")

    preview = _service(tmp_path, knowledge).preview(
        [image], records["blue eyes"].id
    )

    assert preview.conflicts == 1
    assert "global_evidence_rejection" in preview.images[0].conflicts[0].rule_id
    assert _service(tmp_path, knowledge).apply(preview).changed == 0
    assert ImageRecord(image).annotation.sdxl_tags == []


def test_preview_surfaces_existing_present_absent_contradiction(tmp_path):
    knowledge, records = _knowledge(tmp_path, "blue eyes")
    image = _image(tmp_path, "contradiction.png", ["blue eyes"])
    record = ImageRecord(image)
    record.annotation.confirmed_absent = ["blue eyes"]
    record.modified = True
    record.save_sidecar(force=True)

    preview = _service(tmp_path, knowledge).preview(
        [image], records["blue eyes"].id
    )

    assert preview.conflicts == 1
    assert preview.already_present == 0
    assert "confirmed_absent" in preview.images[0].conflicts[0].rule_id


def test_character_related_tags_keep_their_exact_owner_scope(tmp_path):
    knowledge, records = _knowledge(
        tmp_path,
        "Example Hero",
        "Example Work",
        "Example Hero (winter)",
    )
    characters = CharacterDatabase(tmp_path / "characters")
    characters.load()
    source = characters.add_series("Example Work")
    hero = characters.add_character("Example Hero", series_id=source.id)
    outfit = characters.add_outfit(
        "Example Hero (winter)",
        character_ids=[hero.id],
        series_id=source.id,
    )
    source.knowledge_tag = {
        "tag_id": records["Example Work"].id,
        "status": "reviewed",
    }
    hero.knowledge_tag = {
        "tag_id": records["Example Hero"].id,
        "status": "reviewed",
    }
    outfit.knowledge_tag = {
        "tag_id": records["Example Hero (winter)"].id,
        "status": "reviewed",
    }
    image = _image(tmp_path, "sample.png")
    image_record = ImageRecord(image)
    assignment = image_record.annotation.add_character(character_id=hero.id)
    assignment.outfit_ids = [outfit.id]
    image_record.modified = True
    image_record.save_sidecar(force=True)
    service = _service(tmp_path, knowledge, characters=characters)

    preview = service.preview([image], records["Example Hero"].id)

    by_name = {item.display: item for item in preview.related}
    assert set(by_name) == {"Example Work", "Example Hero (winter)"}
    assert all(item.scope.startswith("Character 1") for item in preview.related)

    result = service.apply(
        preview,
        related_keys=[item.key for item in preview.related],
    )

    assert result.changed == 1
    saved = ImageRecord(image).annotation
    assert saved.sdxl_tags == ["Example Hero"]
    saved_assignment = saved.characters[0]
    assert saved_assignment.tags["other"] == ["Example Work"]
    assert saved_assignment.tags["clothing"] == ["Example Hero (winter)"]


def test_object_related_tags_keep_their_exact_owner_scope_in_batch(tmp_path):
    knowledge, records = _knowledge(
        tmp_path,
        "blue striped shirt",
        "shirt",
    )
    records["blue striped shirt"].parent_id = records["shirt"].id
    image = _image(tmp_path, "object.png")
    image_record = ImageRecord(image)
    assignment = image_record.annotation.add_object(
        identity_tag_id=records["blue striped shirt"].id,
        identity_tag=records["blue striped shirt"].display,
    )
    image_record.modified = True
    image_record.save_sidecar(force=True)
    service = _service(tmp_path, knowledge)

    preview = service.preview([image], records["blue striped shirt"].id)

    assert preview.already_present == 1
    related = {item.display: item for item in preview.related}
    assert related["shirt"].scope == "Object 1 \u2014 blue striped shirt"

    result = service.apply(
        preview,
        related_keys=[related["shirt"].key],
    )

    assert result.changed == 1
    saved = ImageRecord(image).annotation
    assert saved.sdxl_tags == []
    assert saved.objects[0].id == assignment.id
    assert saved.objects[0].tags == ["shirt"]


def test_character_group_relationships_remain_scoped_in_batch_preview_and_apply(
    tmp_path,
):
    knowledge, records = _knowledge(
        tmp_path,
        "large breasts",
        "breasts",
    )
    records["large breasts"].parent_id = records["breasts"].id
    characters = CharacterDatabase(tmp_path / "characters")
    characters.load()
    image = _image(tmp_path, "character-group.png")
    image_record = ImageRecord(image)
    assignment = image_record.annotation.add_character(role="subject")
    assignment.tags["appearance"] = ["large breasts"]
    image_record.modified = True
    image_record.save_sidecar(force=True)
    service = _service(tmp_path, knowledge, characters=characters)

    preview = service.preview([image], records["large breasts"].id)

    assert preview.already_present == 1
    assert len(preview.related) == 1
    related = preview.related[0]
    assert related.display == "breasts"
    assert related.scope == "Character 1 \u2014 Subject \u2014 Appearance"
    scoped = preview.images[0].related_suggestions[related.key]
    assert scoped.owner_id == assignment.id
    assert scoped.owner_group == "appearance"

    result = service.apply(preview, related_keys=[related.key])

    assert result.changed == 1
    saved = ImageRecord(image).annotation
    assert not saved.sdxl_tags
    assert saved.characters[0].tags["appearance"] == [
        "large breasts",
        "breasts",
    ]


def test_structured_image_relationships_remain_scoped_in_batch_preview_and_apply(
    tmp_path,
):
    knowledge, records = _knowledge(
        tmp_path,
        "city street",
        "street",
    )
    records["city street"].parent_id = records["street"].id
    image = _image(tmp_path, "scene-group.png")
    image_record = ImageRecord(image)
    image_record.annotation.scene["location"] = ["city street"]
    image_record.modified = True
    image_record.save_sidecar(force=True)
    service = _service(tmp_path, knowledge)

    preview = service.preview([image], records["city street"].id)

    assert preview.already_present == 1
    assert len(preview.related) == 1
    related = preview.related[0]
    assert related.display == "street"
    assert related.scope == "Image \u2014 Scene \u2014 Location"
    scoped = preview.images[0].related_suggestions[related.key]
    assert scoped.owner_kind == "scene"
    assert scoped.owner_group == "location"
    assert not scoped.owner_id

    result = service.apply(preview, related_keys=[related.key])

    assert result.changed == 1
    saved = ImageRecord(image).annotation
    assert not saved.sdxl_tags
    assert saved.scene["location"] == ["city street", "street"]


def test_apply_writes_only_image_knowledge_and_whole_batch_undo(tmp_path):
    knowledge, records = _knowledge(
        tmp_path,
        "blue striped shirt",
        "shirt",
    )
    records["blue striped shirt"].parent_id = records["shirt"].id
    first = _image(tmp_path, "first.png")
    second = _image(tmp_path, "second.png", ["blue striped shirt"])
    first_txt = first.with_suffix(".txt")
    second_txt = second.with_suffix(".txt")
    first_txt.write_bytes(b"original first training data")
    second_txt.write_bytes(b"original second training data")
    first_txt_stamp = first_txt.stat().st_mtime_ns
    second_txt_stamp = second_txt.stat().st_mtime_ns
    service = _service(tmp_path, knowledge)
    preview = service.preview(
        [first, second],
        records["blue striped shirt"].id,
    )
    related_key = next(
        item.key for item in preview.related if item.display == "shirt"
    )

    result = service.apply(preview, related_keys=[related_key])

    assert result.changed == 2
    assert result.operation_id
    assert ImageRecord(first).annotation.sdxl_tags == [
        "blue striped shirt",
        "shirt",
    ]
    assert ImageRecord(second).annotation.sdxl_tags == [
        "blue striped shirt",
        "shirt",
    ]
    assert first_txt.read_bytes() == b"original first training data"
    assert second_txt.read_bytes() == b"original second training data"
    assert first_txt.stat().st_mtime_ns == first_txt_stamp
    assert second_txt.stat().st_mtime_ns == second_txt_stamp

    undone = service.undo(result.operation_id)

    assert undone.changed == 2
    assert ImageRecord(first).annotation.sdxl_tags == []
    assert ImageRecord(second).annotation.sdxl_tags == ["blue striped shirt"]
    assert first_txt.read_bytes() == b"original first training data"
    assert second_txt.read_bytes() == b"original second training data"


def test_apply_skips_conflicts_and_refuses_stale_preview(tmp_path):
    knowledge, records = _knowledge(tmp_path, "general", "explicit")
    records["explicit"].conflicts = [records["general"].id]
    clean = _image(tmp_path, "clean.png")
    conflict = _image(tmp_path, "conflict.png", ["general"])
    service = _service(tmp_path, knowledge)
    preview = service.preview([clean, conflict], records["explicit"].id)
    changed = ImageRecord(clean)
    changed.annotation.sdxl_tags = ["unrelated later edit"]
    changed.modified = True
    changed.save_sidecar(force=True)

    result = service.apply(preview)

    assert result.stale == 1
    assert result.conflicts_skipped == 1
    assert ImageRecord(clean).annotation.sdxl_tags == ["unrelated later edit"]
    assert ImageRecord(conflict).annotation.sdxl_tags == ["general"]


def test_preview_uses_canonical_constraint_without_inline_pair(tmp_path):
    from core.constraint_resolver import EffectiveConstraintResolver
    from core.knowledge_relationships import (
        SCOPED_CONSTRAINT,
        KnowledgeRelationship,
        KnowledgeRelationshipRegistry,
        RelationshipEndpoint,
    )
    from core.relationship_evaluator import RelationshipEvaluator

    knowledge, records = _knowledge(tmp_path, "general", "explicit")
    relationship = KnowledgeRelationship(
        id="rating.contrary",
        kind=SCOPED_CONSTRAINT,
        endpoints=(
            RelationshipEndpoint("tag", records["general"].id, "general"),
            RelationshipEndpoint("tag", records["explicit"].id, "explicit"),
        ),
        directed=False,
        scope="image",
        label="Contrary Ratings",
    )
    resolver = EffectiveConstraintResolver(
        knowledge,
        RelationshipEvaluator(
            KnowledgeRelationshipRegistry([relationship],tags=knowledge)
        ),
    )
    image = _image(tmp_path, "conflict.png", ["general"])

    preview = _service(
        tmp_path,
        knowledge,
        constraint_resolver=resolver,
    ).preview([image],records["explicit"].id)

    assert preview.conflicts == 1
    assert preview.images[0].conflicts[0].rule_id == "rating.contrary"


def test_typed_rule_exception_is_not_reintroduced_by_canonical_resolver(tmp_path):
    from core.constraint_resolver import EffectiveConstraintResolver
    from core.knowledge_relationships import (
        SCOPED_CONSTRAINT,
        KnowledgeRelationship,
        KnowledgeRelationshipRegistry,
        RelationshipEndpoint,
    )
    from core.relationship_evaluator import RelationshipEvaluator

    knowledge, records = _knowledge(tmp_path, "general", "explicit")
    relationship = KnowledgeRelationship(
        id="rating.contrary",
        kind=SCOPED_CONSTRAINT,
        endpoints=(
            RelationshipEndpoint("tag", records["general"].id, "general"),
            RelationshipEndpoint("tag", records["explicit"].id, "explicit"),
        ),
        directed=False,
        scope="image",
    )
    evaluator = RelationshipEvaluator(
        KnowledgeRelationshipRegistry([relationship],tags=knowledge)
    )
    resolver = EffectiveConstraintResolver(knowledge, evaluator)
    rule = ConflictRule(
        "rating_rule",
        ["general", "explicit"],
        relationship_id=relationship.id,
    )
    engine = ConflictRuleEngine([rule],evaluator)
    image = _image(tmp_path, "accepted.png", ["general"])
    record = ImageRecord(image)
    record.annotation.source["accepted_conflict_rules"] = [rule.id]
    record.modified = True
    record.save_sidecar(force=True)
    service = ImageTagBatchService(
        knowledge,
        engine,
        OperationJournal(tmp_path / "accepted-operations.jsonl"),
        constraint_resolver=resolver,
    )

    preview = service.preview([image],records["explicit"].id)

    assert preview.will_add == 1
    assert not preview.images[0].conflicts


def test_related_tag_conflicts_use_the_same_per_image_partition(tmp_path):
    knowledge, records = _knowledge(
        tmp_path,
        "blue striped shirt",
        "shirt",
        "no shirt",
    )
    records["blue striped shirt"].parent_id = records["shirt"].id
    records["shirt"].conflicts = [records["no shirt"].id]
    clean = _image(tmp_path, "clean.png")
    conflict = _image(tmp_path, "conflict.png", ["no shirt"])
    service = _service(tmp_path, knowledge)

    preview = service.preview(
        [clean, conflict],
        records["blue striped shirt"].id,
    )

    related = next(item for item in preview.related if item.display == "shirt")
    assert related.eligible_images == 1
    assert related.blocked_images == 1
    assert related.conflict_images == 1
    assert related.key in preview.images[1].related_conflicts

    result = service.apply(preview, related_keys=[related.key])

    assert result.changed == 2
    assert result.conflicts_skipped == 1
    assert ImageRecord(clean).annotation.sdxl_tags == [
        "blue striped shirt",
        "shirt",
    ]
    assert ImageRecord(conflict).annotation.sdxl_tags == [
        "no shirt",
        "blue striped shirt",
    ]


def test_undo_refuses_to_overwrite_later_image_knowledge(tmp_path):
    knowledge, records = _knowledge(tmp_path, "shirt")
    image = _image(tmp_path, "sample.png")
    service = _service(tmp_path, knowledge)
    result = service.apply(service.preview([image], records["shirt"].id))
    later = ImageRecord(image)
    later.annotation.sdxl_tags.append("later reviewed fact")
    later.modified = True
    later.save_sidecar(force=True)

    with pytest.raises(ImageTagBatchStaleError):
        service.undo(result.operation_id)

    assert ImageRecord(image).annotation.sdxl_tags == [
        "shirt",
        "later reviewed fact",
    ]


def test_preview_and_apply_are_cancellable_between_images(tmp_path):
    knowledge, records = _knowledge(tmp_path, "shirt")
    images = [_image(tmp_path, f"{index}.png") for index in range(3)]
    service = _service(tmp_path, knowledge)
    preview_checks = 0

    def cancel_preview():
        nonlocal preview_checks
        preview_checks += 1
        return preview_checks > 1

    partial = service.preview(
        images,
        records["shirt"].id,
        should_cancel=cancel_preview,
    )
    assert partial.cancelled
    assert len(partial.images) == 1

    preview = service.preview(images, records["shirt"].id)
    apply_checks = 0

    def cancel_apply():
        nonlocal apply_checks
        apply_checks += 1
        return apply_checks > 1

    result = service.apply(preview, should_cancel=cancel_apply)

    assert result.cancelled
    assert result.changed == 1
    assert result.not_processed == 2
    assert len(result.items) == 3
    assert ImageRecord(images[0]).annotation.sdxl_tags == ["shirt"]
    assert ImageRecord(images[1]).annotation.sdxl_tags == []
    operation = service.journal.latest(kind=service.OPERATION_KIND)
    assert operation is not None and operation.status == "cancelled"
    assert service.undo(result.operation_id).changed == 1
    assert ImageRecord(images[0]).annotation.sdxl_tags == []


def test_apply_records_per_image_failure_without_losing_prior_changes(
    tmp_path, monkeypatch
):
    knowledge, records = _knowledge(tmp_path, "shirt")
    first = _image(tmp_path, "first.png")
    second = _image(tmp_path, "second.png")
    service = _service(tmp_path, knowledge)
    preview = service.preview([first, second], records["shirt"].id)
    original_save = ImageRecord.save_sidecar

    def fail_second(record, *, force=False):
        if record.image_path == second:
            raise OSError("simulated write failure")
        return original_save(record, force=force)

    monkeypatch.setattr(ImageRecord, "save_sidecar", fail_second)

    result = service.apply(preview)

    assert result.changed == 1
    assert result.failed == 1
    assert ImageRecord(first).annotation.sdxl_tags == ["shirt"]
    assert ImageRecord(second).annotation.sdxl_tags == []
    operation = service.journal.latest(kind=service.OPERATION_KIND)
    assert operation is not None
    assert operation.completed == 1
    assert json.loads(second.with_suffix(".tags.json").read_text(encoding="utf-8"))[
        "sdxl_tags"
    ] == []
